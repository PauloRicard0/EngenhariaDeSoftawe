import unittest
import test_routine_maintenance as fixtures
import routine_maintenance as routine
from planning import Conflict

class Reopen(unittest.TestCase):
    def test_reopen_with_and_without_physical_exit(self):
        for held in (False,True):
            f=fixtures.Routine();f.setUp();self.addCleanup(f.doCleanups)
            o=f.action(f.save(f.payload()),'start')
            o=f.action(o,'progress',pct=37,remaining_hours=2)
            o=f.action(o,'finish',keep_box=held,confirmed_exit=not held)
            o=f.action(o,'edit_details',name='Reparo corrigido',os=o['os'])
            last=o
            o=f.action(o,'reopen',reason='Baixa por engano')
            stage=o['stages'][0]
            self.assertEqual((stage['pct'],stage['remaining_hours'],stage['paused'],stage['name']),(37,2,True,'Reparo corrigido'))
            with f.store.db() as db:
                self.assertFalse(routine.active(db))
                self.assertEqual('A' in routine.physical_positions(db),held)
            with self.assertRaises(Conflict):f.action(last,'reopen',reason='Reenvio')
            o=f.action(o,'resume',confirmed_entry=True)
            self.assertFalse(o['stages'][0]['paused'])
