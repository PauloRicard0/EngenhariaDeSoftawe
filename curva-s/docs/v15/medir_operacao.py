import tempfile,threading,time,statistics,concurrent.futures,json,http.cookiejar
from datetime import date,timedelta
from urllib.request import build_opener,ProxyHandler,HTTPCookieProcessor,Request
from pathlib import Path
from app import Store,task_data,API,BoundedServer
from motor import annual_calendar,schedule,group_progress
import planning,report,pdf_report
class Quiet(API):
 def log_message(self,*args): pass
def timed(fn,n):
 times=[]
 for _ in range(n):
  t=time.perf_counter();fn();times.append((time.perf_counter()-t)*1000)
 return round(statistics.median(times),2)
start=date(2026,11,16)
jobs=[task_data(dict(fleet=str(i),stage='1',equipment=str(i),group='G',sector='Mecânica',backlog=8,duration=4,crew=1,**{'class':'Trator'})) for i in range(30)]
res=dict(people=[dict(id='Ana',team='M')],teams=[dict(id='M',skills=['Mecânica'],origin='Oficina',capacity=1)],boxes=[dict(id='01',kind='Principal',classes=[],capacity=1)],loans=[])
def plan():return schedule(jobs,res,annual_calendar(),start,start+timedelta(days=90))
p=plan();assert len(p['rows'])==30 and not p['errors']
print('planejamento',timed(plan,9),'indicadores',timed(lambda:group_progress(p['rows'],jobs,{},start,annual_calendar()),9))
with tempfile.TemporaryDirectory() as tmp:
 store=Store(Path(tmp)/'test.sqlite3');store.user('leitor','acesso-local-teste','administrador')
 with store.db(True) as db:
  config,_=store.config(db);config['resources']=res;db.execute('update settings set data=?',(json.dumps(config),))
  for row in jobs:db.execute('insert into activity values(?,?,?,?)',(row['id'],row['fleet'],row['stage'],json.dumps(row)))
  planning.add_plan_version(db,p,'Teste','2026-11-16T10:00:00Z')
 server=BoundedServer(('127.0.0.1',0),Quiet);server.store=store;server.secure=False;server.planning=planning.SimulationWorker(store);server.login_lock=threading.Lock();server.attempts={};threading.Thread(target=server.serve_forever,daemon=True).start()
 url=f'http://127.0.0.1:{server.server_port}'
 clients=[]
 for i in range(4):
  c=build_opener(ProxyHandler({}),HTTPCookieProcessor(http.cookiejar.CookieJar()))
  c.open(Request(url+'/api/login',data=json.dumps(dict(user='leitor',password='acesso-local-teste')).encode(),headers={'Content-Type':'application/json','Origin':url})).read();clients.append(c)
 def read(k,path):
  with clients[k].open(url+path,timeout=12) as response:return response.read()
 read(0,'/api/state')
 print('pdf',timed(lambda:pdf_report.render(report.build(store)),9))
 print('html',timed(lambda:read(0,'/'),15),'state',timed(lambda:read(0,'/api/state'),15))
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:print('lote4',timed(lambda:list(pool.map(lambda k:read(k,'/api/state'),range(4))),9))
 server.shutdown();server.server_close()
