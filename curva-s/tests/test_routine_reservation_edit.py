import unittest
from datetime import datetime
from box_release import OFFICE_TZ
import routine_preview
import test_routine_maintenance as fixtures

class ReservationEdits(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.Routine()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)

    def test_edit_and_remove_from_schedule(self):
        for modality in ('Preventiva', 'Corretiva'):
            with self.subTest(modality=modality):
                order = self.f.save(self.f.payload() | {'type':modality})
                fields = dict(start='2026-12-02T07:30', end='2026-12-02T10:30',
                              people=['Q'], backlog_hours=3)
                payload = dict(operation='rebook_stage', id=order['id'], version=order['version'],
                               database_id=self.f.identity, stage=0, **fields)
                with self.f.store.db(True) as db:
                    result = routine_preview.rebook(self.f.store,db,payload,'QA',lambda *a:None,
                                                    self.f.grants,self.f.clock)
                self.assertTrue(result['preview_token'])
                updated = self.f.action(order, 'rebook_stage', **fields)
                stage = updated['stages'][0]
                self.assertEqual((stage['people'],stage['backlog_hours'],stage['end']), (['Q'],3,fields['end']))
                self.assertEqual(stage['booking_history'][-1]['people'], ['P'])
                with self.assertRaises(ValueError):
                    self.f.action(updated,'rebook_stage',**{**fields,'people':['R']})
                cancelled = self.f.action(updated,'cancel_stage',reason='Mudança de escopo')
                self.assertEqual(cancelled['stages'][0]['status'],'Cancelada')

    def test_edit_balance_then_resume(self):
        order = self.f.action(self.f.save(self.f.payload()),'start')
        order = self.f.action(order,'progress',pct=30)
        order = self.f.action(order,'suspend',reason='Peça',remove_box=True)
        order = self.f.action(order,'rebook_balance',start='2026-12-02T07:30',
                              end='2026-12-02T09:30',people=['Q'],backlog_hours=4)
        self.f.clock = datetime(2026,12,2,8,tzinfo=OFFICE_TZ)
        with self.assertRaisesRegex(ValueError,'Resolva o impedimento'):
            self.f.action(order,'resume',confirmed_entry=True)
        order = self.f.action(order,'ready_return')
        stage = self.f.action(order,'resume',confirmed_entry=True)['stages'][0]
        self.assertEqual((stage['pct'],stage['people'],stage['remaining_hours']), (30,['Q'],2))
