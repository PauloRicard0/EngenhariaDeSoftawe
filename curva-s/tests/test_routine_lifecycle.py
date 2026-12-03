import unittest
from datetime import datetime
import routine_maintenance as r
from box_release import OFFICE_TZ
from test_routine_maintenance import Routine

class RoutineLifecycle(unittest.TestCase):
    def setUp(self):
        self.f=Routine();self.f.setUp();self.addCleanup(self.f.doCleanups)
    def test_suspend_exit_and_resume(self):
        f=self.f;o=f.action(f.save(f.payload()),'start');o=f.action(o,'progress',pct=50)
        o=f.action(o,'suspend',reason='Material',remove_box=True)
        self.assertEqual(o['stages'][0]['pct'],50)
        with f.store.db() as db:
            self.assertEqual(r.physical_positions(db),{}); self.assertEqual(r.active(db),[])
            self.assertEqual(list(r.reservations(r.effective_orders(db,f.config,f.clock))),[])
        f.save(f.payload(fleet='B'))
        with self.assertRaises(ValueError):f.action(o,'rebook_balance',start='2026-11-30T08:00',end='2026-11-30T10:00')
        o=f.action(o,'rebook_balance',start='2026-12-02T07:30',end='2026-12-02T09:30')
        self.assertEqual(o['stages'][0]['original_minutes'],240)
        f.clock=datetime(2026,12,2,8,tzinfo=OFFICE_TZ)
        with self.assertRaisesRegex(ValueError,'impedimento'):f.action(o,'resume',confirmed_entry=True)
        o=f.action(o,'ready_return')
        o=f.action(o,'resume',confirmed_entry=True);self.assertFalse(o['stages'][0]['paused']);self.assertEqual(o['stages'][0]['pct'],50)
        with f.store.db() as db:self.assertEqual(r.physical_positions(db)['A']['box'],'M')
    def test_suspend_keep_box_and_stage_cancel(self):
        f=self.f;o=f.action(f.save(f.payload()),'start');o=f.action(o,'suspend',reason='Peças',remove_box=False)
        with f.store.db() as db:
            self.assertEqual(r.physical_positions(db)['A']['box'],'M');self.assertEqual(r.active(db),[])
        with self.assertRaises(ValueError):f.save(f.payload(fleet='B',people=['Q']))
        o=f.action(o,'suspend',reason='Removida',remove_box=True)
        b=f.save(f.payload(fleet='B',people=['Q']));b=f.action(b,'cancel_stage',reason='Não necessário')
        self.assertEqual(b['stages'][0]['status'],'Cancelada')
    def test_rebook_stage_preserves_original_commitment(self):
        f=self.f;o=f.save(f.payload());o=f.action(o,'rebook_stage',start='2026-12-02T07:30',end='2026-12-02T11:30')
        self.assertEqual(o['stages'][0]['booking_history'][0]['start'],'2026-11-30T07:30')
        self.assertEqual(o['stages'][0]['start'],'2026-12-02T07:30')
    def test_predecessor_actual_completion_only_when_closed(self):
        from routine_lifecycle import predecessor_end
        for status,expected in [('Encerrada','2026-11-30T09:30'),('Em andamento','2026-11-30T11:30')]:
            stage=dict(status=status,end='2026-11-30T11:30',actual_end='2026-11-30T09:30')
            self.assertEqual(predecessor_end(stage).isoformat(timespec='minutes'),expected)

    def test_bad_permissions(self):
        f=self.f;o=f.action(f.save(f.payload()),'start')
        with self.assertRaises(PermissionError):f.save(dict(id=o['id'],version=o['version'],database_id=f.identity,action='suspend',stage=0,reason='x',remove_box=True),grants=['plan'])
    def test_future_routine_displaced_by_active_routine(self):
        f=self.f;a=f.action(f.save(f.payload()),'start');f.action(a,'progress',pct=50)
        b=f.save(f.payload(fleet='B',start='2026-12-02T07:30',end='2026-12-02T11:30'))
        at=datetime(2026,12,2,7,tzinfo=OFFICE_TZ)
        with f.store.db() as db:
            original=r.listing(db);projected=r.effective_orders(db,f.config,at);s=next(o for o in projected if o['id']==b['id'])['stages'][0]
            self.assertTrue(s['auto_shifted']);self.assertGreaterEqual(s['start'],'2026-12-02T09:30');self.assertEqual(s['original_start'],'2026-12-02T07:30')
            self.assertEqual(r.listing(db),original)
    def test_suspended_predecessor_releases_successor(self):
        f=self.f;p=f.payload();p['stages'].append(dict(p['stages'][0],name='Etapa 2',start='2026-12-02T07:30',end='2026-12-02T11:30'))
        a=f.action(f.save(p),'start');f.action(a,'suspend',reason='Peças',remove_box=True)
        with f.store.db() as db:
            o=r.effective_orders(db,f.config,f.clock)[0];self.assertTrue(o['stages'][1]['dependency_hold']);self.assertEqual(list(r.reservations([o])),[])
    def test_stage_identity_after_removing_earlier_stage(self):
        import agenda_adherence
        f=self.f;p=f.payload();p['stages'].append(dict(p['stages'][0],name='Etapa 2',start='2026-12-02T07:30',end='2026-12-02T11:30'))
        o=f.save(p);first,second=[s['stage_id'] for s in o['stages']];saved=f.save({**p,'version':o['version'],'stages':[o['stages'][1]]})
        self.assertEqual(saved['stages'][0]['stage_id'],second)
        with f.store.db() as db:
            history=agenda_adherence.history(db,f.config,{},None);by={r['id']:r for r in history}
            self.assertTrue(by[o['id']+':'+first]['cancelled']);self.assertFalse(by[o['id']+':'+second]['cancelled'])
