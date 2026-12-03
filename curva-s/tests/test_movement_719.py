import unittest
from box_release import operational_admission
from test_movement_audit import MovementAudit

class QueueOrder(unittest.TestCase):
    def test_mixed_queue_global_fifo_and_compatible(self):
        a={'B':{'free':1,'used':1,'automatic':[dict(fleet='20',activity='20|2',released_at='2026-11-24T08:00',planned_start='2026-11-25T08:00',can_enter=True)]}}
        p={'B':{'waiting':[dict(fleet='10',planned_id='10|1',released_at='',planned_start='2026-11-23T08:00'),dict(fleet='30',planned_id='30|1',released_at='',planned_start='2026-11-22T08:00')]}}
        r=operational_admission(a,p,[dict(fleet='10',**{'class':'R'}),dict(fleet='20',**{'class':'R'}),dict(fleet='30',**{'class':'X'})],[dict(id='B',classes=['R'])])['B']['operational']
        self.assertEqual([(e['fleet'],e['rank'],e['can_enter']) for e in r],[('10',1,True),('20',2,False)])

class Restore(MovementAudit):
    def test_restore_original_visit_and_exit(self):
        with self.store.db(True) as db:
            self.apply(db,'invalidate',[3]); self.assertEqual(self.apply(db,'restore',[3]),2)
            self.assertEqual([r['id'] for r in db.execute('SELECT id FROM location_effective ORDER BY id')],[1,2,3,4,5])
            self.assertEqual(db.execute('SELECT count(*) FROM location').fetchone()[0],5)
            self.assertEqual(db.execute('SELECT count(*) FROM location_correction').fetchone()[0],4)
    def test_restore_noninvalid_rejected(self):
        with self.store.db(True) as db:
            with self.assertRaises(ValueError): self.apply(db,'restore',[3])
