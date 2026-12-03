import order_review
import planning
import unittest, json
from operational_integrity import state, require_transition, order_change
from executor_exclusivity import busy_roster
import test_routine_maintenance
import test_cc_execution

class Integrity(unittest.TestCase):
    def test_state_distinguishes_physical_and_productive(self):
        s=dict(status='Em andamento',actual_start='2026-11-30T07:30',physical_start='2026-11-30T07:30',paused=True,people=['P'])
        self.assertTrue(state(s)['physical']);self.assertFalse(state(s)['productive'])
        self.assertEqual(busy_roster(s),set());s['paused']=False;s['block']='Peça';s['block_scope']='partial'
        self.assertEqual(busy_roster(s),{'P'});s['block_scope']='total';self.assertEqual(busy_roster(s),set())
    def test_future_closure(self):
        r=dict(status='Encerrada',actual_start='2026-11-30T07:30',actual_end='2026-11-30T09:00',people=['P'])
        self.assertEqual(busy_roster(r,clock='2026-11-30T08:00'),{'P'});self.assertFalse(busy_roster(r,clock='2026-11-30T09:00'))
    def test_dependency_and_pause(self):
        with self.assertRaises(ValueError):require_transition({'status':'Programada'},'start',predecessors=[{'status':'Em andamento'}])
        with self.assertRaises(ValueError):require_transition({'status':'Em andamento','paused':True},'finish')
    def test_order_authorization(self):
        with self.assertRaises(PermissionError):order_change('100','200',started=True,grants=['edit'],reason='Correção',explicit=True)
        with self.assertRaises(ValueError):order_change('100','200',started=True,grants=['edit','approve'],reason='',explicit=True)
        self.assertEqual(order_change('A DEFINIR','00020',started=True,grants=['edit'],reason='Regularização',explicit=True)['current'],'00020')
    def test_routine_correct_and_audit(self):
        f=test_routine_maintenance.Routine();f.setUp();self.addCleanup(f.doCleanups)
        o=f.action(f.save(f.payload()),'start');before=o['stages'][0]['actual_start']
        payload=dict(action='correct_os',id=o['id'],version=o['version'],database_id=f.identity,os_before=o['os'],os='998',reason='Erro de digitação')
        with self.assertRaises(PermissionError):f.save(payload)
        with self.assertRaises(PermissionError):f.save(payload,grants=['edit','approve'],own=lambda *x:(_ for _ in ()).throw(PermissionError('grupo')))
        with self.assertRaises(planning.Conflict):f.save(payload,grants=['edit','approve'])
        with f.store.db() as db:
            payload['impact_token']=order_review.preview(f.store,db,dict(payload,mode='routine'),['edit','approve'],None,False)['token']
        new=f.save(payload,grants=['edit','approve']);self.assertEqual(new['os'],'998');self.assertEqual(new['stages'][0]['actual_start'],before)
        self.assertEqual(new['os_history'][0]['previous'],'1001')
        with f.store.db() as db:self.assertEqual(db.execute("SELECT COUNT(*) FROM audit_event WHERE entity='Vínculo de O.S.'").fetchone()[0],1)
        with self.assertRaises(Exception):f.save(payload,grants=['edit','approve'])
    def test_cc_correct(self):
        f=test_cc_execution.Execution();f.setUp();self.addCleanup(f.doCleanups)
        o=f.action(f.order(),'cc_start',0);f.f.grants=['edit','approve']
        payload=dict(action='cc_correct_os',id=o['id'],database_id=f.f.identity,version=o['version'],os_before=o['os'],os='999',reason='Correção')
        with f.f.store.db() as db:
            payload['impact_token']=order_review.preview(f.f.store,db,dict(payload,mode='cc'),f.f.grants,None,False)['token']
        new=f.send(payload)['service']
        self.assertEqual(new['stages'][0]['os'],'999');self.assertEqual(new['os_history'][0]['previous'],'41001')

    def test_movement_audit_and_same_box_continuity(self):
        f=test_routine_maintenance.Routine();f.setUp();self.addCleanup(f.doCleanups)
        o=f.action(f.save(f.payload()),'start')
        o=f.action(o,'progress',pct=12)
        o=f.action(o,'finish',keep_box=True)
        with f.store.db() as db:
            self.assertEqual([r[0] for r in db.execute("SELECT action FROM audit_event WHERE entity='Movimento de box'")],['Entrou'])
        f.action(o,'exit',confirmed_exit=True)
        with f.store.db() as db:
            self.assertEqual([r[0] for r in db.execute("SELECT action FROM audit_event WHERE entity='Movimento de box' ORDER BY id")],['Entrou','Saiu'])
    def test_crew_suggestion_excludes_live_and_reserved(self):
        from operational_execution import crew_options
        f=test_routine_maintenance.Routine();f.setUp();self.addCleanup(f.doCleanups)
        f.action(f.save(f.payload()),'start')
        task=dict(id='B|1',fleet='B',sector='Mecânica',group='Máquinas',crew=1,**{'class':'Trator'})
        with f.store.db() as db:
            self.assertEqual(crew_options(f.store,db,f.config,None,f.clock,task),[['Q']])
            self.assertEqual(crew_options(f.store,db,f.config,None,f.clock,task,reserved=['Q']),[])
    def test_reform_os_correction_without_changing_execution(self):
        from app import API
        import storage
        f=test_routine_maintenance.Routine();f.setUp();self.addCleanup(f.doCleanups)
        task={'id':'A|1','fleet':'A','stage':'1','os':'1001'}
        record=dict(status='Em andamento',pct=30,actual_start='2026-11-30T07:30',os='1001')
        with f.store.db(True,actor='tester') as db:
            db.execute('INSERT INTO activity VALUES(?,?,?,?)',('A|1','A','1',storage.encode(task)))
            db.execute('INSERT INTO actual VALUES(?,?,?)',('A|1',1,storage.encode(record)))
        with f.store.db(True,actor='tester') as db:
            p=dict(id='A|1',version=1,action='correct_os',os_before='1001',os='1002',reason='Digitação')
            p['impact_token']=order_review.preview(f.store,db,dict(p,mode='reform'),['edit','approve'],None,False)['token']
            ctx=(f.store,'/api/actual','tester',None,p,None,db,f.config,0,None,['edit','approve'],None,lambda *x:None)
            self.assertTrue(API._write_actual(None,ctx)[1]['ok'])
            a=f.store.actual(db)['A|1'];self.assertEqual(a['pct'],30);self.assertEqual(a['actual_start'],record['actual_start']);self.assertEqual(a['os'],'1002');self.assertEqual(a['os_history'][0]['previous'],'1001')

    def test_operational_route_from_authorized_office(self):
        from access import authorize
        u=dict(role='encarregado',permissions='["edit"]',access=json.dumps({'pages':['office'],'utilities':[]}),scope='')
        self.assertEqual(authorize('POST','/api/routine',u,{'action':'resume'}),['edit'])
        with self.assertRaises(PermissionError):authorize('POST','/api/routine',u,{'action':'save'})
        with self.assertRaises(PermissionError):authorize('POST','/api/routine',{**u,'permissions':'["plan"]'},{'action':'resume'})
    def test_conflict_has_scope_safe_message(self):
        from operational_execution import require_free, ResourceConflict
        with self.assertRaises(ResourceConflict) as cm:require_free([('P','Reforma','SECRET|1','SECRET')],['P'])
        self.assertNotIn('SECRET',cm.exception.public_message)
