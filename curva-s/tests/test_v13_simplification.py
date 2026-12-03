"""Regression for simplified operational commands. No production DB is mutated."""
import unittest
from datetime import datetime
from box_release import OFFICE_TZ
import routine_maintenance as routine
import operational_agenda as agenda

class Simplification(unittest.TestCase):
    def routine(self):
        from test_routine_maintenance import Routine
        f=Routine();f.setUp();self.addCleanup(f.doCleanups);return f
    def suspended(self, f, remove_box=True):
        order=f.action(f.save(f.payload()),'start')
        order=f.action(order,'progress',pct=50)
        return f.action(order,'suspend',reason='Peças',remove_box=remove_box)
    def test_resume_without_rebooking_after_expiry(self):
        f=self.routine();o=self.suspended(f)
        f.clock=datetime(2026,12,2,8,tzinfo=OFFICE_TZ)
        with self.assertRaisesRegex(ValueError,'impedimento'):f.action(o,'resume',confirmed_entry=True)
        o=f.action(o,'ready_return')
        resumed=f.action(o,'resume',confirmed_entry=True)
        s=resumed['stages'][0];self.assertFalse(s['paused']);self.assertEqual(s['pct'],50)
        original=o['stages'][0]
        self.assertEqual((s['start'],s['end'],s['actual_start']),(original['start'],original['end'],original['actual_start']))
        self.assertEqual(s['actual_start'],'2026-11-30T08:00')
        with f.store.db() as db:
            self.assertEqual(routine.physical_positions(db)['A']['box'],'M')
            projection=routine.effective_orders(db,f.config,f.clock)[0]['stages'][0]
            self.assertEqual(projection['operational_end'],'2026-12-02T10:00')
    def test_resume_does_not_bypass_holiday(self):
        f=self.routine();o=self.suspended(f)
        o=f.action(o,'ready_return')
        f.clock=datetime(2026,12,1,8,tzinfo=OFFICE_TZ)
        with self.assertRaises(ValueError):f.action(o,'resume',confirmed_entry=True)
        with f.store.db() as db:self.assertTrue(next(a for a in routine.listing(db) if a['id']==o['id'])['stages'][0]['paused'])
    def test_resume_does_not_bypass_physical_capacity(self):
        f=self.routine();o=self.suspended(f)
        f.clock=datetime(2026,12,2,8,tzinfo=OFFICE_TZ)
        b=f.save(f.payload(fleet='B',people=['Q'],start='2026-12-02T07:30',end='2026-12-02T11:30'))
        f.action(b,'start')
        o=f.action(o,'ready_return')
        with self.assertRaises(ValueError):f.action(o,'resume',confirmed_entry=True)
        with f.store.db() as db:self.assertTrue(next(a for a in routine.listing(db) if a['id']==o['id'])['stages'][0]['paused'])
    def test_resume_in_place(self):
        f=self.routine();o=self.suspended(f,False)
        f.clock=datetime(2026,12,2,8,tzinfo=OFFICE_TZ)
        with self.assertRaisesRegex(ValueError,'resolução'):f.action(o,'resume',confirmed_entry=True)
        self.assertFalse(f.action(o,'resume',confirmed_entry=True,resolved=True)['stages'][0]['paused'])
    def test_auto_end_cascade_preserves_duration_and_history(self):
        f=self.routine();p=f.payload();p['stages'].append(dict(p['stages'][0],name='Etapa 2',start='2026-12-02T07:30',end='2026-12-02T11:30'))
        o=f.save(p)
        with self.assertRaisesRegex(ValueError,'cascata'):f.action(o,'rebook_stage',start='2026-12-02T09:30')
        updated=f.action(o,'rebook_stage',start='2026-12-02T09:30',cascade=True)
        a,b=updated['stages'];self.assertEqual(a['end'],'2026-12-02T14:30');self.assertEqual(b['start'],a['end']);self.assertEqual(b['end'],'2026-12-03T09:30')
        self.assertEqual(a['booking_history'][0]['start'],'2026-11-30T07:30');self.assertEqual(b['booking_history'][0]['start'],'2026-12-02T07:30')
        self.assertEqual([sum(w['minutes'] for w in x['planned_slots']) for x in (a,b)],[240,240])
    def test_pinned_removal_requires_confirmation(self):
        from test_agenda_optimizer import Optimizer
        f=Optimizer();f.setUp();self.addCleanup(f.doCleanups)
        f.call('agenda_save',fleet='A',date='2026-11-30');f.call('agenda_pin',fleet='A',pinned=True)
        with self.assertRaises(ValueError):f.call('agenda_remove',fleet='A')
        f.call('agenda_remove',fleet='A',confirm_pinned=True,reason='Operação')
        with f.store.db() as db:self.assertNotIn('A',agenda.get(f.store.config(db)[0])['entries'])
    def test_reform_resume_without_rebooking(self):
        from test_agenda_lifecycle import Lifecycle
        f=Lifecycle();f.setUp();self.addCleanup(f.doCleanups)
        f.call('agenda_suspend',fleet='A',reason='Peça',remove_box=True)
        f.clock=datetime(2026,12,3,8,tzinfo=OFFICE_TZ)
        with f.store.db() as db:base=f.store.baselines(db)[0]
        f.call('agenda_reactivate',fleet='A',confirmed=True)
        f.call('agenda_resume',fleet='A',confirmed_entry=True)
        with f.store.db() as db:
            self.assertFalse(f.store.actual(db)['A|0']['paused']);self.assertEqual(f.store.baselines(db)[0],base)
            self.assertNotIn('A',agenda.get(f.store.config(db)[0]).get('withdrawn',{}))
