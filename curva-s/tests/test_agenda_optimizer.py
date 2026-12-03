import unittest,json
import storage,operational_agenda as agenda
from planning import Conflict
from test_operational_agenda import Agenda

class Optimizer(unittest.TestCase):
    def setUp(self):
        self.fixture=Agenda();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.store=self.fixture.store;self.call=self.fixture.call
        with self.store.db(True) as db:
            row=db.execute('SELECT id,data FROM baseline').fetchone();p=json.loads(row['data'])
            for r in p['rows']:
                r.update(equipment='Trator',resource='Principal',required_box='M',deps=[r['fleet']+'|0'] if r['stage']=='1' else [],backlog=4,duration=4,crew=1,priority=0,earliest=None,latest=None)
            self.original=storage.encode(p);db.execute("INSERT INTO baseline(approved,author,data) VALUES('2026-11-02','admin',?)",(self.original,))
        self.call('agenda_enable',confirmed=True)
    def test_compact_and_confirmation(self):
        result=self.call('agenda_optimize',fleet='A',date='2026-11-30');e=result['entry'];self.assertEqual(e['work_hours'],8);self.assertEqual(e['work_days'],1);self.assertEqual(e['end'],'2026-11-30T16:30:00')
        with self.assertRaises(Conflict):self.call('agenda_save_optimized',fleet='A',date='2026-11-30',preview_token='wrong')
        self.call('agenda_save_optimized',fleet='A',date='2026-11-30',preview_token=result['preview_token'])
        with self.store.db() as db:
            self.assertEqual(db.execute('SELECT data FROM baseline ORDER BY id DESC').fetchone()[0],self.original);self.assertEqual(self.store.actual(db),{})
        b=self.call('agenda_optimize',fleet='B',date='2026-11-30')['entry'];self.assertEqual(b['start'][:10],'2026-12-02')
    def test_custom_hours_include_early_start_and_break(self):
        with self.store.db(True) as db:
            c,_=self.store.config(db)
            for person in c['resources']['people']:
                person.update(shifts=[['06:00','09:00'],['09:15','12:00'],['13:00','18:00']])
            db.execute('UPDATE settings SET data=?',(storage.encode(c),))
        result=self.call('agenda_optimize',fleet='A',date='2026-11-30')
        self.assertEqual(result['entry']['start'],'2026-11-30T06:00:00')
        self.assertEqual(result['entry']['end'],'2026-11-30T15:15:00')
        self.call('agenda_save_optimized',fleet='A',date='2026-11-30',preview_token=result['preview_token'])

    def test_pin(self):
        self.call('agenda_save',fleet='A',date='2026-11-30');self.call('agenda_pin',fleet='A',pinned=True)
        for action in ('agenda_save','agenda_remove','agenda_optimize'):
            with self.assertRaisesRegex(ValueError,'Desafixe'):self.call(action,fleet='A',date='2026-12-03')
        self.call('agenda_pin',fleet='A',pinned=False);self.call('agenda_remove',fleet='A')
    def test_substitute_absence(self):
        with self.store.db(True) as db:
            c,_=self.store.config(db);c['resources']['absences']=[dict(person='P',start='2026-11-30',end='2026-11-30',kind='Férias')];db.execute('UPDATE settings SET data=?',(storage.encode(c),))
        e=self.call('agenda_optimize',fleet='A',date='2026-11-30')['entry'];self.assertEqual(e['changed_crews'],2);self.assertTrue(all(r['people']==['Q'] for r in e['rows']))
    def test_batch_atomic(self):
        with self.assertRaises(ValueError):self.call('agenda_batch_preview',fleets=['A','missing'],date='2026-11-30')
        with self.store.db() as db:self.assertFalse(agenda.get(self.store.config(db)[0])['entries'])
        p=self.call('agenda_batch_preview',fleets=['A','B'],date='2026-11-30')
        self.assertEqual([e['start'][:10] for e in p['entries']],['2026-11-30','2026-12-02'])
        with self.assertRaises(Conflict):self.call('agenda_batch_save',fleets=['A','B'],date='2026-11-30',preview_token='bad')
        self.call('agenda_batch_save',fleets=['A','B'],date='2026-11-30',preview_token=p['preview_token'])
        with self.store.db() as db:self.assertEqual(set(agenda.get(self.store.config(db)[0])['entries']),{'A','B'})
    def test_active_reform_block(self):
        with self.store.db(True) as db:
            b,_=self.store.baselines(db);row=next(r for r in b['plan']['rows'] if r['id']=='A|0')
            db.execute('INSERT INTO activity(id,fleet,stage,data) VALUES(?,?,?,?)',(row['id'],row['fleet'],row['stage'],storage.encode(row)))
            db.execute('INSERT INTO actual(id,version,data) VALUES(?,?,?)',(row['id'],1,storage.encode(dict(status='Em andamento',pct=25,actual_start='2026-11-27T07:30'))))
        with self.assertRaisesRegex(ValueError,'antes do início'):self.call('agenda_optimize',fleet='A',date='2026-11-30')
