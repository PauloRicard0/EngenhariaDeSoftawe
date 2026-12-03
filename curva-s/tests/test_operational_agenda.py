import unittest
from datetime import datetime
import storage,operational_agenda as agenda,routine_maintenance as routine
from box_release import OFFICE_TZ
from planning import Conflict
import test_routine_maintenance

class Agenda(unittest.TestCase):
    def setUp(self):
        self.fixture=test_routine_maintenance.Routine();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.store=self.fixture.store;self.config=self.fixture.config
        self.clock=datetime(2026,11,27,8,tzinfo=OFFICE_TZ)
        oldcal={**self.config['calendar'],'holidays':[]}
        rows=[]
        for fleet,person in [('A','P'),('B','Q')]:
            for i,day in enumerate(['2027-01-04','2027-01-05']):
                a=day+'T07:30:00';b=day+'T11:30:00'
                rows.append(dict(id=f'{fleet}|{i}',fleet=fleet,stage=str(i),activity='Revisão',sector='Mecânica',box='M',people=[person],group='Máquinas',**{'class':'Trator'},start=a,end=b,slots=[dict(start=a,end=b,minutes=240,weight=4)]))
        self.original=storage.encode(dict(rows=rows,calendar=oldcal,resources=self.config['resources'],stays=[dict(fleet=f,box='M',start='2027-01-04T07:30:00',end='2027-01-05T11:30:00') for f in ['A','B']]))
        with self.store.db(True) as db:db.execute("INSERT INTO baseline(approved,author,data) VALUES('2026-11-01','admin',?)",(self.original,))
    def call(self,action,**kw):
        if action=='agenda_save' and 'preview_token' not in kw:
            kw['preview_token']=self.call('agenda_preview',**kw)['preview_token']
        with self.store.db(action!='agenda_preview',actor='tester') as db:
            config,rev=self.store.config(db);payload=dict(action=action,revision=rev,database_id=self.store.identity(db),**kw)
            return agenda.handle(self.store,db,payload,'tester',lambda f:None,['plan'],self.clock,unrestricted=True)
    def test_requires_confirmed_preview(self):
        self.call('agenda_enable',confirmed=True)
        for token in (None,'wrong'):
            with self.assertRaises(Conflict):self.call('agenda_save',fleet='A',date='2026-11-30',preview_token=token)
        with self.store.db() as db:self.assertFalse(agenda.get(self.store.config(db)[0])['entries'])
        self.call('agenda_save',fleet='A',date='2026-11-30')
        with self.store.db() as db:self.assertIn('A',agenda.get(self.store.config(db)[0])['entries'])

    def test_physical_conflict_on_multiday_booking(self):
        import physical_registry
        self.call('agenda_enable',confirmed=True)
        entry=self.call('agenda_preview',fleet='A',date='2026-11-30')['entry']
        clock=datetime(2026,12,2,8,tzinfo=OFFICE_TZ)
        with self.store.db(True) as db:
            physical_registry.append_order(db,{'id':'ordine-B','fleet':'B'},'position',
                clock.isoformat(),'Teste',[dict(box='M',stage='etapa',stamp=clock.isoformat(),uncertain=False)])
        with self.store.db() as db:
            conf,_=self.store.config(db)
            with self.assertRaisesRegex(ValueError,'ocupado'):agenda.validate(self.store,db,conf,entry,clock)

    def test_independent_and_holiday(self):
        self.call('agenda_enable',confirmed=True)
        e=self.call('agenda_preview',fleet='A',date='2026-11-30')['entry'];self.assertEqual(e['start'],'2026-11-30T07:30:00');self.assertEqual(e['end'],'2026-12-02T11:30:00')
        self.call('agenda_save',fleet='A',date='2026-11-30')
        with self.store.db() as db:
            self.assertEqual(db.execute('SELECT data FROM baseline').fetchone()[0],self.original);self.assertEqual(self.store.actual(db),{});self.assertEqual(routine.listing(db),[]);self.assertEqual(len(routine.reservation_plan(self.store,db)['rows']),2)
        with self.assertRaisesRegex(ValueError,'Capacidade'):self.call('agenda_save',fleet='B',date='2026-11-30')
        self.call('agenda_remove',fleet='A');self.call('agenda_save',fleet='B',date='2026-11-30')
    def test_routine_conflict(self):
        self.call('agenda_enable',confirmed=True);self.call('agenda_save',fleet='A',date='2026-11-30')
        with self.assertRaises(ValueError):self.fixture.save(self.fixture.payload(fleet='B',people=['Q']))
    def test_revision_and_scope(self):
        self.call('agenda_enable',confirmed=True)
        with self.store.db(True) as db:
            with self.assertRaises(Conflict):agenda.handle(self.store,db,dict(action='agenda_save',revision=-1,database_id=self.store.identity(db),fleet='A',date='2026-11-30'),'tester',lambda f:None,['plan'],self.clock)
        self.call('agenda_save',fleet='A',date='2026-11-30')
        with self.store.db() as db:self.assertEqual(agenda.public(self.store.config(db)[0],lambda f:f=='B')['entries'],{})
    def test_absence(self):
        self.call('agenda_enable',confirmed=True)
        with self.store.db(True) as db:
            conf,_=self.store.config(db);conf['resources']['absences']=[dict(person='P',start='2026-11-30',end='2026-11-30',kind='Férias')];db.execute('UPDATE settings SET data=?',(storage.encode(conf),))
        with self.assertRaisesRegex(ValueError,'ausente'):self.call('agenda_save',fleet='A',date='2026-11-30')
    def test_find_window_and_freeze(self):
        self.call('agenda_enable',confirmed=True)
        self.call('agenda_save',fleet='A',date='2026-11-30')
        r=self.call('agenda_search',fleet='B',date='2026-11-30')['entry']
        self.assertEqual(r['requested_date'],'2026-12-03')
        self.call('agenda_freeze',week='2026-11-30')
        self.call('agenda_remove',fleet='A')
        with self.store.db() as db:
            config,_=self.store.config(db);snap=agenda.public(config)['weeks']['2026-11-30'];self.assertEqual(len(snap['items']),2)
            self.assertEqual(agenda.public(config,lambda f:f=='B')['weeks']['2026-11-30']['items'],[])
            self.assertEqual(db.execute('SELECT data FROM baseline').fetchone()[0],self.original)
        with self.assertRaisesRegex(ValueError,'congelada'): self.call('agenda_freeze',week='2026-11-30')
