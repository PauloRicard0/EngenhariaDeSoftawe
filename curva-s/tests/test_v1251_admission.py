"""Regression checks for mixed admission and transactional preview."""
import unittest
from test_admission_staff import Staff, queue
from test_routine_maintenance import Routine
import routine_preview, routine_maintenance as routine, unified_admission

class UnifiedAdmission(unittest.TestCase):
    def test_priority_and_shared_crew(self):
        q=queue()
        q['B2']['operational'][0].update(routine_order='o',routine_people=['P1'],priority=100)
        result=Staff().setup_staff().decorate(q)
        self.assertTrue(result['B2']['operational'][0]['can_enter'])
        self.assertFalse(result['B1']['operational'][0]['can_enter'])
    def test_blocked_routine_does_not_reserve_crew(self):
        q=queue()
        q['B2']['operational'][0].update(routine_order='o',routine_people=['P1'],priority=100,routine_block='Impedimento')
        result=Staff().setup_staff().decorate(q)
        self.assertFalse(result['B2']['operational'][0]['can_enter'])
        self.assertTrue(result['B1']['operational'][0]['can_enter'])
    def test_preview_rolls_back_and_queue_includes_both_types(self):
        f=Routine();f.setUp();self.addCleanup(f.doCleanups)
        p=f.payload()
        with f.store.db(True) as db:
            before=db.execute('SELECT count(*) FROM audit_event').fetchone()[0]
            result=routine_preview.preview(f.store,db,p,'tester',lambda *x:None,f.grants,f.clock)
            self.assertTrue(result['validated'])
            self.assertEqual(routine.listing(db),[])
            self.assertEqual(before,db.execute('SELECT count(*) FROM audit_event').fetchone()[0])
        o=f.save(p)
        f.save(f.payload(fleet='B',box='E',people=['R'])|{'type':'Preventiva'})
        with f.store.db() as db:
            q,_=unified_admission.build(db,[],None,{}, {}, {},f.config,f.clock)
            self.assertEqual(q['M']['operational'][0]['routine_order'],o['id'])
            self.assertTrue(q['M']['operational'][0]['can_enter'])
            self.assertEqual(q['E']['operational'][0]['type'],'Preventiva')
            self.assertIsNone(f.store.baselines(db)[0])
