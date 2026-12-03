"""HTTP integrated, authentication, scope and state delivery, no production data."""
import json,tempfile,threading,unittest,http.cookiejar,uuid
from pathlib import Path
from urllib.request import build_opener,ProxyHandler,HTTPCookieProcessor,Request
from urllib.error import HTTPError
from app import BoundedServer,API,Store
import planning,storage
from datetime import datetime,timedelta
from box_release import OFFICE_TZ

class Quiet(API):
    def log_message(self,*args):pass

class HTTPRoutine(unittest.TestCase):
    def test_orders_through_http(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/'test.sqlite3')
            for name,role in [('admin','administrador'),('viewer','tv'),('operator','encarregado')]:store.user(name,'password-test-2026',role)
            store.user('auditor','password-test-2026','administrador',permissions=['config','plan','edit'])
            store.user('limited','password-test-2026','gestor',permissions=['plan'])
            conf=storage.default_config();conf['equipment']=[dict(fleet=f,equipment='Trator '+f,group='Máquinas',**{'class':'Trator'}) for f in ('A','B')]
            conf['resources']={'boxes':[dict(id='M',name='Mecânica',kind='Principal',classes=['Trator'],capacity=1)],'people':[dict(id='P',name='Mecânico',team='T')],'teams':[dict(id='T',origin='Mecânica',skills=['Mecânica'],capacity=1)],'absences':[]}
            with store.db(True) as db:
                db.execute('UPDATE settings SET data=?',(storage.encode(conf),)); db.execute('UPDATE users SET scope=? WHERE name=?',(json.dumps({'fleets':['B'],'groups':[],'classes':[]}), 'operator'))
                db.execute('UPDATE users SET scope=? WHERE name=?',(json.dumps({'fleets':['B'],'groups':[],'classes':[]}), 'limited'))
            server=BoundedServer(('127.0.0.1',0),Quiet);server.store=store;server.secure=False;server.planning=planning.SimulationWorker(store);server.login_lock=threading.Lock();server.attempts={}
            worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start();url=f'http://127.0.0.1:{server.server_port}'
            def req(client,route,payload=None):
                r=Request(url+'/api/'+route,data=None if payload is None else json.dumps(payload).encode(),headers={'Content-Type':'application/json','Origin':url})
                try:
                    with client.open(r,timeout=10) as response:return response.status,json.load(response)
                except HTTPError as e:return e.code,json.load(e)
            def login(name):
                c=build_opener(ProxyHandler({}),HTTPCookieProcessor(http.cookiejar.CookieJar()));self.assertEqual(req(c,'login',{'user':name,'password':'password-test-2026'})[0],200);return c
            try:
                anon=build_opener(ProxyHandler({}));self.assertEqual(req(anon,'routine')[0],401)
                admin,viewer,operator=map(login,['admin','viewer','operator']);code,state=req(admin,'state');self.assertEqual(code,200,state)
                day=datetime.now(OFFICE_TZ).date()+timedelta(days=7)
                while day.weekday() not in conf['calendar']['weekdays']:day+=timedelta(days=1)
                start=str(day)+'T07:30';end=str(day)+'T11:30'
                body=dict(action='save',id=str(uuid.uuid4()),version=0,database_id=state['database_id'],fleet='A',type='Preventiva',description='Teste',os='A DEFINIR',priority='Normal',stages=[dict(name='Revisão',sector='Mecânica',box='M',people=['P'],start=start,end=end)])
                crew=dict(action='eligible_crew',fleet='A',stage=dict(sector='Mecânica',box='M',start=start,end=end))
                self.assertEqual(req(admin,'routine',crew),(200,{'people':['P'],'reason':''}))
                self.assertEqual(req(viewer,'routine',crew)[0],403)
                self.assertEqual(req(operator,'routine',crew)[0],403)
                code,wrong=req(admin,'routine',{**crew,'stage':{**crew['stage'],'sector':'Elétrica'}})
                self.assertEqual(code,200);self.assertEqual(wrong['people'],[])
                self.assertEqual(req(viewer,'approved-schedule',{'id':1})[0],403)
                self.assertEqual(req(operator,'approved-schedule',{'id':1})[0],403)
                self.assertEqual(req(admin,'approved-schedule',{'id':1})[0],422)
                self.assertEqual(req(viewer,'routine',body)[0],403)
                code,response=req(admin,'routine',body);self.assertEqual(code,200,response)
                self.assertEqual(req(admin,'routine',body)[0],409)
                limited=login('limited')
                hint=dict(action='backlog_hint',fleet='A',name='Revisão')
                self.assertEqual(req(admin,'routine',hint)[1]['count'],1)
                self.assertEqual(req(limited,'routine',hint)[0],403)
                for fleet in ('B',''):
                    self.assertEqual(req(limited,'routine',{**hint,'fleet':fleet}),(200,{'hours':None,'count':0,'source':''}))
                rebook=dict(action='rebook_stage',id=body['id'],version=1,database_id=state['database_id'],stage=0,start=start,cascade=True)
                self.assertEqual(req(admin,'routine',rebook)[0],409)
                self.assertEqual(req(admin,'routine',{**rebook,'preview_token':'invalid'})[0],409)
                self.assertEqual(req(admin,'routine',{**rebook,'action':'preview_rebook','operation':'rebook_stage'})[0],200)
                code,state=req(admin,'state');self.assertEqual(code,200,state);self.assertEqual(len(state['routine_orders']),1);self.assertEqual(state['tasks'],[])
                self.assertEqual(len(req(viewer,'routine')[1]['orders']),1)
                self.assertEqual(req(operator,'routine')[1]['orders'],[]);self.assertEqual(req(operator,'state')[1]['routine_orders'],[])
                self.assertEqual(req(operator,'routine',{**body,'action':'start','version':1,'stage':0})[0],403)
                costs={k:'10.25' for k in ('planned_labor','planned_material','planned_service','actual_labor','actual_material','actual_service')}
                costbody=dict(action='cost',id=body['id'],version=1,database_id=state['database_id'],costs=costs)
                self.assertEqual(req(viewer,'routine',costbody)[0],403)
                code,response=req(admin,'routine',costbody);self.assertEqual(code,200,response);self.assertEqual(response['order']['costs_cents']['actual_labor'],1025)
                self.assertNotIn('costs_cents',req(viewer,'routine')[1]['orders'][0]);self.assertNotIn('costs_cents',req(viewer,'state')[1]['routine_orders'][0])
                code,summary=req(admin,'costs');self.assertEqual(code,200,summary)
                self.assertEqual(summary['routine_costs']['Preventiva']['planned_cents'],3075)
                self.assertEqual(summary['routine_costs']['Preventiva']['actual_cents'],3075)
                self.assertEqual(req(viewer,'costs')[0],403)
                auditor=login('auditor')
                events=req(auditor,'history')[1]['events']; event=next(e for e in events if e['entity']=='Ordem de manutenção de rotina')
                code,detail=req(auditor,'history/detail?id='+str(event['id']));self.assertEqual(code,200,detail);self.assertNotIn('costs_cents',detail['after_data'])
                self.assertIn('costs_cents',req(admin,'history/detail?id='+str(event['id']))[1]['after_data'])
                # A resource change requires confirmation, marks existing order, does not rewrite it.
                state=req(admin,'state')[1];cfg=state['config'];cfg['resources']['absences']=[dict(person='P',start=str(day),end=str(day),kind='Férias')]
                change=dict(config={k:cfg[k] for k in ('organization','season','accent','attention','calendar','resources')},revision=state['revision'])
                code,response=req(admin,'config',change);self.assertEqual(code,422,response);self.assertIn('REVISÃO DE ROTINA',response['error'])
                code,response=req(admin,'config',{**change,'confirm_resource_review':True});self.assertEqual(code,200,response)
                new=req(admin,'state')[1]['routine_orders'][0];self.assertEqual(new['version'],2);self.assertIn('resource_warning',new['stages'][0]);self.assertEqual(new['stages'][0]['start'],start)

                with store.db() as db:self.assertEqual(db.execute('SELECT count(*) FROM activity').fetchone()[0],0)
                state=req(admin,'state')[1];body=dict(action='agenda_enable',revision=state['revision'],database_id=state['database_id'],confirmed=True)
                crew=dict(action='eligible_crew',fleet='A',stage=dict(sector='Mecânica',box='M',start=start,end=end))
                self.assertEqual(req(admin,'routine',crew),(200,{'people':['P'],'reason':''}))
                self.assertEqual(req(viewer,'routine',crew)[0],403)
                self.assertEqual(req(operator,'routine',crew)[0],403)
                code,wrong=req(admin,'routine',{**crew,'stage':{**crew['stage'],'sector':'Elétrica'}})
                self.assertEqual(code,200);self.assertEqual(wrong['people'],[])
                self.assertEqual(req(viewer,'approved-schedule',{'id':1})[0],403)
                self.assertEqual(req(operator,'approved-schedule',{'id':1})[0],403)
                self.assertEqual(req(admin,'approved-schedule',{'id':1})[0],422)
                self.assertEqual(req(viewer,'routine',body)[0],403)
                code,response=req(admin,'routine',body);self.assertEqual(code,200,response)
                enabled=req(admin,'state')[1];self.assertTrue(enabled['operational_agenda']['enabled']);self.assertNotIn('operational_agenda',enabled['config'])
                self.assertEqual(req(admin,'routine',{**body,'action':'agenda_preview','fleet':'A','date':str(day)})[0],409)
                self.assertEqual(req(admin,'routine',{**body,'revision':enabled['revision'],'action':'agenda_preview','fleet':'A','date':str(day)})[0],422)
                freeze=dict(action='agenda_freeze',revision=enabled['revision'],database_id=state['database_id'],week=str(day-timedelta(days=day.weekday())))
                self.assertEqual(req(viewer,'routine',freeze)[0],403)
                self.assertEqual(req(admin,'routine',freeze)[0],200)
                frozen=req(admin,'state')[1]['operational_agenda']['weeks'][freeze['week']]
                self.assertEqual(len(frozen['items']),1)
                self.assertEqual(req(operator,'state')[1]['operational_agenda']['weeks'][freeze['week']]['items'],[])


            finally:server.shutdown();worker.join();server.server_close()
