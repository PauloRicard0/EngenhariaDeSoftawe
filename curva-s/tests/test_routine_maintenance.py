import tempfile, unittest, sqlite3, uuid
from pathlib import Path
from datetime import datetime
from contextlib import closing
import storage, routine_maintenance as routine, recovery_check, planning
from box_release import OFFICE_TZ
from access import authorize

class Routine(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'test.sqlite3'; self.store=storage.Store(self.path)
        self.clock=datetime(2026,11,30,8,0,tzinfo=OFFICE_TZ)
        self.grants=['plan','edit']; self.config=storage.default_config()
        self.config['calendar']['holidays']=['2026-12-01']
        self.config['equipment']=[dict(fleet=f,equipment='Trator '+f,group='Máquinas',**{'class':'Trator'}) for f in ('A','B','C')]
        self.config['resources']={'boxes':[dict(id='M',name='Mecânica',kind='Principal',classes=['Trator'],capacity=1),dict(id='E',name='Elétrica',kind='Elétrica',classes=[],capacity=1)],'people':[dict(id='P',name='Mecânico',team='T'),dict(id='Q',name='Mecânico 2',team='T'),dict(id='R',name='Eletricista',team='U')],'teams':[dict(id='T',origin='Mecânica',skills=['Mecânica'],capacity=2),dict(id='U',origin='Elétrica',skills=['Elétrica'],capacity=1)],'absences':[]}
        with self.store.db(True) as db:
            self.identity=self.store.identity(db);db.execute('UPDATE settings SET data=?',(storage.encode(self.config),))
    def payload(self,fleet='A',box='M',people=None,start='2026-11-30T07:30',end='2026-11-30T11:30',**kw):
        return dict(action='save',id=str(uuid.uuid4()),version=0,database_id=self.identity,fleet=fleet,type='Corretiva',description='Teste',os='1001',priority='Normal',stages=[dict(name='Reparo',sector='Elétrica' if box=='E' else 'Mecânica',box=box,people=people or ['P'],start=start,end=end)],**kw)
    def save(self,p,grants=None,own=lambda *x:None):
        with self.store.db(True,actor='tester') as db:return routine.save(self.store,db,p,'tester',own,self.grants if grants is None else grants,self.clock)['order']
    def action(self,o,action,**extra):
        if action=='start':extra.setdefault('confirmed_entry',True)
        return self.save(dict(id=o['id'],version=o['version'],database_id=self.identity,action=action,stage=0,**extra))
    def test_create_and_reform_isolation(self):
        o=self.save(self.payload()); self.assertEqual(o['version'],1)
        with self.store.db() as db:
            self.assertEqual(self.store.tasks(db),[]); self.assertEqual(self.store.actual(db),{});self.assertEqual(self.store.baselines(db)[0],None)
            self.assertEqual(len(routine.listing(db)),1)
            self.assertEqual(db.execute("SELECT count(*) FROM audit_event WHERE entity='Ordem de manutenção de rotina'").fetchone()[0],1)
    def test_individual_calendar_and_shared_windows(self):
        import motor, standards
        custom='06:00-09:00\n09:15-12:00\n13:00-15:00\n15:15-18:00'
        self.config['resources']['people'][0].update(shifts=custom,scale='5x1',cycle_start='2026-11-30')
        self.config['resources']=standards.normalize_resources(self.config['resources'])
        with self.store.db(True) as db:
            db.execute('UPDATE settings SET data=?',(storage.encode(self.config),))
        def save_stage(people,start,end):
            p=self.payload(people=people,start='2026-12-02T'+start,end='2026-12-02T'+end)
            p['stages'][0]['multi_shift']=True
            return self.save(p)['stages'][0]
        with self.assertRaises(ValueError):save_stage(['P'],'09:05','10:00')
        with self.assertRaises(ValueError):save_stage(['P','Q'],'06:00','08:00')
        s=save_stage(['P','Q'],'07:30','16:30')
        self.assertEqual(sum(x['minutes'] for x in s['planned_slots']),420)
        cal=motor.crew_calendar(self.config,['P'])
        projection=routine.backlog_window(cal,'2026-12-02T06:00',10.5)
        self.assertEqual(projection['end'],'2026-12-02T18:00')

    def test_box_capacity(self):
        self.save(self.payload());
        with self.assertRaisesRegex(ValueError,'Capacidade programada'): self.save(self.payload(fleet='B',people=['Q']))
    def test_same_person(self):
        self.config['resources']['boxes'].append(dict(id='M2',name='M2',kind='Principal',classes=[],capacity=1))
        with self.store.db(True) as db:db.execute('UPDATE settings SET data=?',(storage.encode(self.config),))
        self.save(self.payload());
        with self.assertRaisesRegex(ValueError,'Conflito de agenda'):self.save(self.payload(fleet='B',box='M2'))
    def test_approved_plan_slots_and_stays(self):
        p=self.payload(fleet='B',people=['Q']);a=p['stages'][0]['start'];b=p['stages'][0]['end'];r={'fleet':'A','box':'M','start':a,'end':b,'people':['P'],'slots':[{'start':a,'end':b}]}
        with self.assertRaisesRegex(ValueError,'Capacidade programada'):routine.check_reservation(self.config,self.config['equipment'][1],p['stages'][0],{'rows':[r]},[])
        with self.assertRaisesRegex(ValueError,'Capacidade programada'):routine.check_reservation(self.config,self.config['equipment'][1],p['stages'][0],{'stays':[r]},[])
        routine.check_reservation(self.config,self.config['equipment'][1],p['stages'][0],{'stays':[{**r,'box':'E'}]},[])
        self.save(p)
        with self.store.db() as db:
            with self.assertRaisesRegex(ValueError,'Capacidade programada'):routine.check_plan(db,self.config,{'stays':[r]})
    def test_holiday_lunch_skill(self):
        for p in (self.payload(start='2026-12-01T07:30',end='2026-12-01T10:00'),self.payload(end='2026-11-30T13:30'),self.payload(people=['R'])):
            with self.assertRaises(ValueError):self.save(p)
    def test_lifecycle(self):
        p=self.payload();o=self.save(p);o=self.action(o,'start');self.assertEqual(o['stages'][0]['status'],'Em andamento')
        with self.store.db() as db:
            self.assertEqual(routine.physical_positions(db)['A']['box'],'M')
            with self.assertRaises(ValueError):routine.guard_reform(db,'B',['P'])
            self.assertEqual(routine.public_orders(db,self.config,self.clock)[0]['stages'][0]['planned_days'],0.5)
        o=self.action(o,'progress',pct=50,impediment='Falta de peças');self.assertEqual(o['stages'][0]['pct'],50)
        with self.assertRaises(ValueError):self.action(o,'finish')
        o=self.action(o,'finish',confirmed_exit=True);self.assertEqual(o['stages'][0]['pct'],100)
        with self.store.db() as db:self.assertEqual(routine.physical_positions(db),{})
    def test_stale_scope_and_permissions(self):
        p=self.payload()
        with self.assertRaises(PermissionError):self.save(p,grants=['edit'])
        with self.assertRaises(PermissionError):self.save(p,own=lambda *x: (_ for _ in ()).throw(PermissionError('fora do escopo')))
        o=self.save(p)
        with self.assertRaises(planning.Conflict):self.save(p)
        with self.assertRaises(ValueError):self.save({**p,'version':o['version'],'database_id':'other'})
        with self.assertRaises(PermissionError):authorize('POST','/api/routine',{'role':'tv','permissions':'[]','access':''},{})
    def test_migrate13(self):
        target=Path(self.tmp.name)/'old.sqlite3';self.store.backup(target)
        with closing(sqlite3.connect(target)) as db:db.execute('DROP TABLE routine_order');db.execute('PRAGMA user_version=13');db.commit()
        result=recovery_check.check(target);self.assertEqual(result['target_schema'],storage.SCHEMA_VERSION);self.assertEqual(result['source_schema'],13)
    def test_cancel_and_adjacent(self):
        o=self.save(self.payload());o=self.action(o,'cancel');self.assertEqual(o['stages'][0]['status'],'Cancelada');self.save(self.payload(fleet='B'))
        self.save(self.payload(fleet='C',start='2026-11-30T12:30',end='2026-11-30T16:30'))

    def test_class_capacity_across_orders(self):
        self.config['resources']['boxes'][0]['capacity']=2
        self.config['resources']['teams'][0]['class_capacity']={'Trator':1}
        with self.store.db(True) as db:db.execute('UPDATE settings SET data=?',(storage.encode(self.config),))
        self.save(self.payload())
        with self.assertRaisesRegex(ValueError,'Limite simultâneo'):self.save(self.payload(fleet='B',people=['Q']))
    def test_suggestion_no_write_and_respects_scale(self):
        self.config['resources']['people'][0].update(scale='5x2',cycle_start='2026-11-25',classes=['Trator'])
        with self.store.db(True) as db:db.execute('UPDATE settings SET data=?',(storage.encode(self.config),))
        p=self.payload();stage=p['stages'][0];stage['people']=[]
        with self.store.db() as db:
            result=routine.suggest(self.store,db,dict(action='suggest',fleet='A',database_id=self.identity,stage=stage,crew=1),lambda f:None,self.grants,self.clock)
            self.assertTrue(result['alternatives']);self.assertEqual(result['alternatives'][0]['people'],['Q']);self.assertEqual(routine.listing(db),[])
    def test_continuity_reserves_crew_between_stages(self):
        p=self.payload(fleet='B',start='2026-11-30T09:00',end='2026-11-30T10:00');stage=p['stages'][0]
        rows=[dict(fleet='A',sector='Mecânica',box='M2',people=['P'],start='2026-11-30T07:30',end='2026-11-30T08:30'),dict(fleet='A',sector='Mecânica',box='M2',people=['P'],start='2026-11-30T10:30',end='2026-11-30T11:30')]
        with self.assertRaisesRegex(ValueError,'Conflito'):routine.check_reservation(self.config,self.config['equipment'][1],stage,dict(rows=rows),[])
    def test_resource_warning_keeps_order(self):
        o=self.save(self.payload());self.config['resources']['absences']=[dict(person='P',start='2026-11-30',end='2026-11-30')]
        with self.store.db(True) as db:db.execute('UPDATE settings SET data=?',(storage.encode(self.config),))
        with self.store.db() as db:
            warnings=routine.order_conflicts(db,self.config,{})
            self.assertEqual(warnings[0]['fleet'],'A');self.assertIn('resource_warning',routine.public_orders(db,self.config,self.clock,{})[0]['stages'][0]);self.assertEqual(routine.listing(db)[0]['version'],o['version'])
        with self.assertRaisesRegex(ValueError,'ausente'):self.action(o,'start')
    def test_impediment_history(self):
        from datetime import timedelta
        o=self.action(self.save(self.payload()),'start');o=self.action(o,'progress',pct=10,impediment='Peças')
        self.clock+=timedelta(hours=1);o=self.action(o,'progress',pct=20,impediment='Peças')
        self.clock+=timedelta(hours=1);o=self.action(o,'progress',pct=30,impediment='Ferramenta')
        self.clock+=timedelta(minutes=30);o=self.action(o,'finish',confirmed_exit=True)
        with self.store.db() as db:
            hist=routine.public_orders(db,self.config,self.clock)[0]['stages'][0]['impediment_history']
            self.assertEqual([x['hours'] for x in hist],[2,.5]);self.assertTrue(all(x['end'] for x in hist))

if __name__=='__main__':unittest.main()
