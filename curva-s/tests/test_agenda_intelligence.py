import unittest
import storage
from test_agenda_optimizer import Optimizer

class Intelligence(unittest.TestCase):
    def setUp(self):
        self.fixture=Optimizer();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.call=self.fixture.call;self.store=self.fixture.store
    def test_alternatives_distinct_and_confirm(self):
        opts=self.call('agenda_alternatives',fleet='A',date='2026-11-30')['alternatives']
        self.assertGreaterEqual(len(opts),2)
        self.assertEqual(len({o['preview_token'] for o in opts}),len(opts))
        o=opts[0]; self.call('agenda_save_optimized' if o['strategy']=='compact' else 'agenda_save',fleet='A',date=o['entry']['requested_date'],preview_token=o['preview_token'])
    def test_residual(self):
        with self.store.db(True) as db:
            b,_=self.store.baselines(db);row=next(r for r in b['plan']['rows'] if r['id']=='A|0')
            db.execute('INSERT INTO activity(id,fleet,stage,data) VALUES(?,?,?,?)',(row['id'],row['fleet'],row['stage'],storage.encode(row)))
            db.execute('INSERT INTO actual(id,version,data) VALUES(?,?,?)',(row['id'],1,storage.encode(dict(status='Em andamento',pct=25,actual_start='2026-11-27T07:30',people=['P']))))
        p=self.call('agenda_residual',fleet='A',date='2026-11-30');self.assertEqual(p['entry']['work_hours'],7)
        self.call('agenda_save_residual',fleet='A',date='2026-11-30',preview_token=p['preview_token'])
        with self.store.db() as db:self.assertEqual(self.store.actual(db)['A|0']['pct'],25)
    def test_residual_completed_predecessor(self):
        with self.store.db(True) as db:
            b,_=self.store.baselines(db);row=next(r for r in b['plan']['rows'] if r['id']=='A|0')
            db.execute('INSERT INTO activity(id,fleet,stage,data) VALUES(?,?,?,?)',(row['id'],row['fleet'],row['stage'],storage.encode(row)))
            db.execute('INSERT INTO actual(id,version,data) VALUES(?,?,?)',(row['id'],1,storage.encode(dict(status='Encerrada',pct=100,actual_start='2026-11-26T07:30',actual_end='2026-11-26T11:30',people=['P']))))
        p=self.call('agenda_residual',fleet='A',date='2026-11-30');self.assertEqual(p['entry']['work_hours'],4);self.assertEqual(len(p['entry']['rows']),1)
