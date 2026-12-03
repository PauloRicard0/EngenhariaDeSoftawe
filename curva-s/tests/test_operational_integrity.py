import unittest
from test_admission_staff import Staff, config, queue, task
from test_routine_maintenance import Routine
from operational_policy import capacity_reason, policy, validate
import unified_admission

class Integrity(unittest.TestCase):
    def test_accumulated_team_capacity_across_boxes(self):
        cfg=config([dict(id='P1',team='EQ'),dict(id='P2',team='EQ')]);cfg['resources']['teams'][0]['capacity']=1
        q=Staff().setup_staff(cfg=cfg).decorate(queue())
        self.assertTrue(q['B1']['operational'][0]['can_enter']);self.assertFalse(q['B2']['operational'][0]['can_enter'])
    def test_class_capacity_and_policy(self):
        cfg=config([dict(id='P1',team='EQ'),dict(id='P2',team='EQ')]);cfg['resources']['teams'][0]['class_capacity']={'C':1}
        self.assertTrue(capacity_reason(cfg['resources'],['P2'],'C',{'P1'},{'P1':'C'}))
        self.assertFalse(capacity_reason(cfg['resources'],['P2'],'D',{'P1'},{'P1':'C'}))
        self.assertEqual(validate(policy({})),policy({}))
        with self.assertRaises(ValueError):validate(dict(policy({}),reservation_minutes=0))
    def test_first_entry_without_weekly_booking(self):
        f=Routine();f.setUp();self.addCleanup(f.doCleanups)
        t=dict(task('A|1'),resource='Principal',required_box='M',**{'class':f.config['equipment'][0]['class']})
        t['group']=f.config['equipment'][0]['group'];t['sector']=f.config['resources']['teams'][0]['skills'][0]
        plan={'rows':[dict(t,box='M',start='2026-12-03T08:00',end='2026-12-03T10:00',people=['P'],deps=[])]}
        f.config['operational_agenda']={'enabled':True,'entries':{}}
        with f.store.db() as db:
            q,_=unified_admission.build(db,[t],{'rows':[],'independent_agenda':True},{},{},{},f.config,f.clock,execution_plan=plan)
            self.assertTrue(q['M']['operational'][0]['can_enter']);self.assertTrue(q['M']['operational'][0]['direct_first_entry'])
            self.assertEqual(unified_admission.pressure_view({}, q, {}), {})
            self.assertTrue(q['M']['operational'][0]['can_enter'])
            self.assertIsNone(f.store.baselines(db)[0])
            f.config['operational_policy']={'first_entry':False}
            q,_=unified_admission.build(db,[t],{'rows':[],'independent_agenda':True},{},{},{},f.config,f.clock,execution_plan=plan)
            self.assertFalse(q['M']['operational'])
    def test_waiting_preserves_clock_and_independent_demand(self):
        prior = dict(fleet='A', planned_id='A|1', released_at='2026-12-01T08:00', awaiting_entry=True)
        actual_queue = dict(capacity=2, occupants=[], waiting=[prior])
        candidate = dict(fleet='B', planned_id='B|1', direct_first_entry=True, can_enter=True)
        routine = dict(fleet='C', planned_id='C:1', routine_order='C', can_enter=False)
        admission = {'M': dict(used=0, free=2, operational=[candidate, routine])}
        result = unified_admission.pressure_view({'M': actual_queue}, admission, {})
        self.assertEqual(result['M']['waiting'], [routine, prior])
        self.assertEqual(admission['M']['operational'], [candidate, routine])

    def test_removed_routine_with_impediment_not_admitted(self):
        f=Routine();f.setUp();self.addCleanup(f.doCleanups)
        order=f.action(f.save(f.payload()),'start');order=f.action(order,'suspend',reason='Material',remove_box=True)
        with f.store.db() as db:
            q,_=unified_admission.build(db,[],None,{},{},{},f.config,f.clock)
            self.assertFalse(q['M']['operational'][0]['can_enter'])
        order=f.action(order,'ready_return')
        with f.store.db() as db:
            q,_=unified_admission.build(db,[],None,{},{},{},f.config,f.clock)
            self.assertTrue(q['M']['operational'][0]['can_enter'])

    def test_edit_only_can_release_and_resume(self):
        f=Routine();f.setUp();self.addCleanup(f.doCleanups)
        o=f.action(f.save(f.payload()),'start');f.grants=['edit']
        o=f.action(o,'suspend',reason='Material',remove_box=True)
        o=f.action(o,'ready_return')
        o=f.action(o,'resume',confirmed_entry=True)
        self.assertFalse(o['stages'][0]['paused'])
