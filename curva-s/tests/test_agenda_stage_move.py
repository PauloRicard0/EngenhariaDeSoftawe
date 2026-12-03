import unittest
from test_agenda_optimizer import Optimizer
import operational_agenda as agenda

class StageMove(unittest.TestCase):
    def test_move_only_selected_suffix(self):
        f=Optimizer();f.setUp();self.addCleanup(f.doCleanups)
        p=f.call('agenda_optimize',fleet='A',date='2026-11-30');f.call('agenda_save_optimized',fleet='A',date='2026-11-30',preview_token=p['preview_token'])
        with f.store.db() as db:base=f.store.baselines(db)[0]
        p=f.call('agenda_stage_preview',fleet='A',activity='A|1',date='2026-12-02')
        self.assertEqual(p['entry']['rows'][0]['start'],'2026-11-30T07:30:00');self.assertEqual(p['entry']['rows'][1]['start'],'2026-12-02T12:30:00')
        f.call('agenda_stage_save',fleet='A',activity='A|1',date='2026-12-02',preview_token=p['preview_token'])
        with f.store.db() as db:
            self.assertEqual(f.store.baselines(db)[0],base);self.assertEqual(agenda.get(f.store.config(db)[0])['entries']['A']['rows'][1]['start'],'2026-12-02T12:30:00')
    def test_active_reform_displaces_routine(self):
        from datetime import datetime
        import routine_maintenance as routine, live_agenda, storage
        from box_release import OFFICE_TZ
        f=Optimizer();f.setUp();self.addCleanup(f.doCleanups)
        p=f.call('agenda_optimize',fleet='A',date='2026-11-30');f.call('agenda_save_optimized',fleet='A',date='2026-11-30',preview_token=p['preview_token'])
        f.fixture.fixture.save(f.fixture.fixture.payload(fleet='C',start='2026-12-02T07:30',end='2026-12-02T11:30'))
        with f.store.db(True) as db:
            b,_=f.store.baselines(db)
            for r in b['plan']['rows']:db.execute('INSERT INTO activity(id,fleet,stage,data) VALUES(?,?,?,?)',(r['id'],r['fleet'],r['stage'],storage.encode(r)))
            db.execute('INSERT INTO actual(id,version,data) VALUES(?,?,?)',('A|0',1,storage.encode(dict(status='Em andamento',pct=50,actual_start='2026-11-30T07:30',people=['P']))))
        at=datetime(2026,12,2,7,tzinfo=OFFICE_TZ)
        with f.store.db() as db:
            raw,_=f.store.config(db);cfg=live_agenda.project(f.store,db,raw,at)
            self.assertEqual(agenda.get(cfg)['entries']['A']['start'][:10],'2026-12-02')
            projected=routine.effective_orders(db,cfg,at)[0]['stages'][0]
            self.assertTrue(projected['auto_shifted']);self.assertGreaterEqual(projected['start'],agenda.get(cfg)['entries']['A']['end'][:16])
            self.assertEqual(routine.listing(db)[0]['stages'][0]['start'],'2026-12-02T07:30')
            self.assertEqual(routine.effective_orders(db,raw,at,reform_plan=agenda.operation_plan(cfg,b['plan']))[0]['stages'][0]['start'],projected['start'])
