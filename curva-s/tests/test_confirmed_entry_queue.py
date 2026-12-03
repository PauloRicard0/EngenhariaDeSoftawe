"""Só a entrada confirmada tira a frota da fila do box.

Iniciar a etapa sem registrar a entrada deixa a frota na fila desse box, marcada `awaiting_entry`, reservando a vaga
pela posição sugerida e sem disputar a admissão de novo. Serviço paralelo (frota confirmada em outro box) não muda.
"""
import unittest
from datetime import datetime

from box_release import (OFFICE_TZ, box_admission, box_pressure, displayed_positions, entry_queue,
                         operational_admission)
from motor import STATES

NOW = datetime(2026, 11, 26, 10, 0, tzinfo=OFFICE_TZ)
BOXES = [dict(id='LUB', kind='Lubrificação', classes=[], capacity=1),
         dict(id='PRI', kind='Principal', classes=[], capacity=1)]
TASKS = [dict(id='A|1', fleet='A', stage='1', **{'class': 'Tratores'}),
         dict(id='B|1', fleet='B', stage='1', **{'class': 'Tratores'})]
PLAN = {'rows': [dict(id='A|1', fleet='A', stage='1', box='LUB', start='2026-11-26T07:30:00', end='2026-11-26T11:30:00', deps=[]),
                 dict(id='B|1', fleet='B', stage='1', box='LUB', start='2026-11-26T07:30:00', end='2026-11-26T11:30:00', deps=[])]}
STARTED = {'A|1': dict(status=STATES[1], pct=10, actual_start='2026-11-26T08:00', stamp='2026-11-26T08:00:00')}


def occupancy(registered):
    return displayed_positions(TASKS, PLAN, STARTED, registered, BOXES, NOW)


class ConfirmedEntryQueue(unittest.TestCase):
    def test_started_without_entry_stays_in_the_queue_marked(self):
        queue = entry_queue(PLAN, TASKS, STARTED, occupancy({}), NOW, limit=None)['LUB']
        first = queue[0]
        self.assertEqual(first['fleet'], 'A')
        self.assertTrue(first['awaiting_entry'])
        self.assertTrue(first['ready'])
        self.assertEqual(first['released_at'], '2026-11-26T08:00')
        self.assertEqual([item['fleet'] for item in queue], ['A', 'B'])

    def test_confirmed_entry_takes_the_fleet_out(self):
        registered = {'A': dict(fleet='A', box='LUB', stamp='2026-11-26T08:05:00')}
        queue = entry_queue(PLAN, TASKS, STARTED, occupancy(registered), NOW, limit=None)['LUB']
        self.assertEqual([item['fleet'] for item in queue], ['B'])

    def test_awaiting_fleet_counts_in_the_queue_and_keeps_the_slot(self):
        positions = occupancy({})
        entries = entry_queue(PLAN, TASKS, STARTED, positions, NOW, limit=None)
        pressure = box_pressure(PLAN, TASKS, STARTED, positions, BOXES, NOW, entries=entries)
        self.assertEqual([w['fleet'] for w in pressure['LUB']['waiting']], ['A', 'B'])
        admission = operational_admission(box_admission(TASKS, PLAN, STARTED, {}, positions, BOXES, NOW), pressure, TASKS, BOXES)
        operational = admission['LUB']['operational']
        # A não disputa a vaga de novo; a vaga dela já está reservada, então B não pode entrar.
        self.assertEqual([e['fleet'] for e in operational], ['B'])
        self.assertFalse(operational[0]['can_enter'])
        self.assertEqual(admission['LUB']['used'], 1)

    def test_parallel_service_in_another_confirmed_box_is_unchanged(self):
        registered = {'A': dict(fleet='A', box='PRI', stamp='2026-11-26T07:00:00')}
        positions = occupancy(registered)
        self.assertFalse(positions['A'].get('inferred'))
        queue = entry_queue(PLAN, TASKS, STARTED, positions, NOW, limit=None)['LUB']
        self.assertNotIn('A', [item['fleet'] for item in queue])

    def test_each_fleet_appears_in_a_single_queue(self):
        plan = {'rows': PLAN['rows'] + [dict(id='A|2', fleet='A', stage='2', box='PRI', start='2026-11-26T07:30:00',
                                             end='2026-11-26T09:00:00', deps=[])]}
        tasks = TASKS + [dict(id='A|2', fleet='A', stage='2', **{'class': 'Tratores'})]
        positions = displayed_positions(tasks, plan, STARTED, {}, BOXES, NOW)
        queues = entry_queue(plan, tasks, STARTED, positions, NOW, limit=None)
        self.assertIn('A', [item['fleet'] for item in queues['LUB']])
        self.assertNotIn('A', [item['fleet'] for item in queues.get('PRI', [])])


if __name__ == '__main__':
    unittest.main()
