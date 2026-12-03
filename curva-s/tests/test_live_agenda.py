"""Regression: operational saldo moves reservations, never the approved plan or actual history."""
import unittest
from datetime import datetime
import storage, live_agenda, operational_agenda as agenda, routine_maintenance as routine
from box_release import OFFICE_TZ, entry_queue
from test_agenda_optimizer import Optimizer
from test_routine_maintenance import Routine

class LiveAgenda(unittest.TestCase):
    def setUp(self):
        self.fixture=Optimizer(); self.fixture.setUp(); self.addCleanup(self.fixture.doCleanups)
        self.store=self.fixture.store
        for fleet, day in [('A','2026-11-30'),('B','2026-12-02')]:
            p=self.fixture.call('agenda_optimize',fleet=fleet,date=day)
            self.fixture.call('agenda_save_optimized',fleet=fleet,date=day,preview_token=p['preview_token'])
        with self.store.db(True) as db:
            base,_=self.store.baselines(db)
            for r in base['plan']['rows']:
                db.execute('INSERT INTO activity(id,fleet,stage,data) VALUES(?,?,?,?)',(r['id'],r['fleet'],r['stage'],storage.encode({**r,'os':'1001'})))
            db.execute('INSERT INTO actual(id,version,data) VALUES(?,?,?)',('A|0',1,storage.encode(dict(status='Em andamento',pct=50,actual_start='2026-11-30T07:30',people=['P']))))
        self.clock=datetime(2026,12,2,7,tzinfo=OFFICE_TZ)
    def test_overdue_rolls_and_displaces_only_conflict(self):
        with self.store.db() as db:
            raw,rev=self.store.config(db); actual=self.store.actual(db); base,_=self.store.baselines(db)
            projected=live_agenda.project(self.store,db,raw,self.clock,base['plan'])
            entries=agenda.get(projected)['entries']
            self.assertEqual(entries['A']['start'][:10],'2026-12-02')
            self.assertEqual(entries['B']['start'][:10],'2026-12-03')
            self.assertEqual(entries['A']['rows'][0]['people'],['P'])
            self.assertEqual(sum(w['minutes'] for w in entries['A']['rows'][0]['slots']),120)
            self.assertTrue(entries['A']['history_rows'])
            self.assertFalse(agenda.get(projected)['live_issues'])
            self.assertEqual(self.store.config(db),(raw,rev))
            self.assertEqual(self.store.actual(db),actual)
            self.assertEqual(self.store.baselines(db)[0],base)
    def test_queue_keeps_original_due_demand(self):
        at=datetime(2026,12,2,8,tzinfo=OFFICE_TZ)
        with self.store.db() as db:
            raw,_=self.store.config(db);base,_=self.store.baselines(db);actual=self.store.actual(db)
            effective=agenda.operation_plan(live_agenda.project(self.store,db,raw,at),base['plan'])
            display=live_agenda.display_queue_plan(raw,base['plan'],actual,{'A':{'box':'M'}},at,effective)
            waiting=entry_queue(display,self.store.tasks(db),actual,{'A':{'box':'M'}},at,limit=None)['M']
            self.assertTrue(any(r['fleet']=='B' and r['late'] and r['ready'] for r in waiting))
    def test_total_impediment_keeps_box_without_booking_crew(self):
        with self.store.db(True) as db:
            actual=self.store.actual(db)['A|0'];actual['block']='Peças';actual['block_scope']='total'
            db.execute('UPDATE actual SET data=?,version=2 WHERE id=?',(storage.encode(actual),'A|0'))
        with self.store.db() as db:
            raw,_=self.store.config(db);cfg=live_agenda.project(self.store,db,raw,self.clock)
            state=agenda.get(cfg)
            self.assertTrue(state['entries']['A']['unresolved'])
            self.assertTrue(any(h['fleet']=='A' and h['box']=='M' for h in state['unknown_holds']))
            self.assertFalse(any(r['fleet']=='A' for r in agenda.plan(cfg)['rows']))

class LiveRoutine(unittest.TestCase):
    def test_routine_balance_rolls_without_order_write(self):
        f=Routine();f.setUp();self.addCleanup(f.doCleanups)
        order=f.action(f.save(f.payload()),'start');order=f.action(order,'progress',pct=50)
        at=datetime(2026,12,2,7,tzinfo=OFFICE_TZ)
        with f.store.db() as db:
            raw=routine.listing(db)
            cfg,_=f.store.config(db);projected=routine.effective_orders(db,cfg,at)[0]['stages'][0]
            self.assertEqual(projected['operational_start'],'2026-12-02T07:30')
            self.assertEqual(projected['operational_end'],'2026-12-02T09:30')
            self.assertEqual(routine.listing(db),raw)
            self.assertTrue(any(fleet=='A' and 'P' in people for _,_,fleet,_,people in routine.reservations(routine.effective_orders(db,cfg,at))))
