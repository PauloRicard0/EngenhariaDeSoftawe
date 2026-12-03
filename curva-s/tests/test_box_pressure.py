"""Fila por box: liberada desde quando, antecipada, horas paradas e o recorte por escopo."""
import unittest
from datetime import datetime

import test_scope
from box_release import OFFICE_TZ, box_pressure, entry_queue
from motor import STATES

STAMP = datetime(2026, 11, 18, 12, 0, tzinfo=OFFICE_TZ)
PRI = dict(id='PRI', kind='Principal', classes=[], capacity=1)
LUB = dict(id='LUB', kind='Lubrificação', classes=[], capacity=2)


def row(fleet, start, stage='1', box='PRI', deps=(), **extra):
    return dict(dict(id=f'{fleet}|{stage}', fleet=fleet, box=box, start=start, end=start, deps=list(deps)), **extra)


def job(fleet, stage='1', backlog=10):
    return dict(id=f'{fleet}|{stage}', fleet=fleet, backlog=backlog)


def done(end, pct=100):
    return dict(status=STATES[2], pct=pct, actual_start='2026-11-10T08:00', actual_end=end)


def running(pct=50):
    return dict(status=STATES[1], pct=pct, actual_start='2026-11-17T08:00', actual_end='')


class Pressure(unittest.TestCase):
    def pressure(self, rows, tasks, actual=None, positions=None, boxes=(PRI,)):
        return box_pressure({'rows': rows}, tasks, actual or {}, positions or {}, list(boxes), STAMP)

    def test_released_at_is_when_the_last_predecessor_allowed_the_stage(self):
        rows = [row('A', '2026-11-30T08:00:00', '2', deps=['A|1', 'A|0'])]
        tasks = [job('A', '0'), job('A', '1'), job('A', '2')]
        actual = {'A|0': done('2026-11-14T09:00'), 'A|1': done('2026-11-16T15:30')}
        queue = entry_queue({'rows': rows}, tasks, actual, {}, STAMP)['PRI'][0]
        self.assertEqual((queue['ready'], queue['released_at']), (True, '2026-11-16T15:30'))

    def test_a_lag_pushes_the_release_by_the_agreed_minutes(self):
        rules = {'A|1': {'type': 'II', 'lag': 60}}
        rows = [row('A', '2026-11-18T08:00:00', '2', deps=['A|1'], dependency_rules=rules)]
        actual = {'A|1': {**running(), 'actual_start': '2026-11-18T09:00'}}
        queue = entry_queue({'rows': rows}, [job('A', '1'), job('A', '2')], actual, {}, STAMP)['PRI'][0]
        self.assertEqual((queue['ready'], queue['released_at']), (True, '2026-11-18T10:00'))

    def test_a_stage_without_predecessors_has_no_release_moment(self):
        rows = [row('A', '2026-11-17T08:00:00')]
        queue = entry_queue({'rows': rows}, [job('A')], {}, {}, STAMP)['PRI'][0]
        self.assertEqual((queue['ready'], queue['released_at'], queue['early']), (True, '', False))

    def test_a_stage_released_before_its_planned_start_is_early_when_the_fleet_already_began(self):
        # A lavagem (etapa 1) acabou antes do tempo: a etapa 2, prevista só para dezembro, já pode entrar no box.
        rows = [row('A', '2026-12-02T12:30:00', '2', deps=['A|1'])]
        tasks = [job('A', '1', 4), job('A', '2', 34.5)]
        actual = {'A|1': done('2026-11-12T11:00')}
        found = self.pressure(rows, tasks, actual)['PRI']['waiting']
        self.assertEqual(len(found), 1)
        item = found[0]
        self.assertEqual((item['fleet'], item['early'], item['late'], item['released_at']), ('A', True, False, '2026-11-12T11:00'))
        self.assertEqual(item['planned_start'], '2026-12-02T12:30:00')
        self.assertEqual(item['hours'], 34.5)

    def test_a_fleet_that_never_began_and_is_not_late_does_not_queue(self):
        rows = [row('A', '2026-12-02T12:30:00')]
        self.assertEqual(self.pressure(rows, [job('A')]), {})

    def test_a_fleet_waiting_for_a_predecessor_does_not_weigh_on_the_box(self):
        rows = [row('A', '2026-11-10T08:00:00', '2', deps=['A|1'])]
        self.assertEqual(self.pressure(rows, [job('A', '1'), job('A', '2')], {'A|1': running()}), {})

    def test_a_late_fleet_that_is_ready_queues_even_without_predecessors(self):
        rows = [row('A', '2026-11-03T11:30:00'), row('B', '2026-11-05T08:00:00')]
        waiting = self.pressure(rows, [job('A'), job('B')])['PRI']['waiting']
        self.assertEqual([(item['fleet'], item['late'], item['early']) for item in waiting],
                         [('A', True, False), ('B', True, False)])

    def test_a_fleet_already_in_the_box_does_not_queue_for_it(self):
        rows = [row('A', '2026-11-03T11:30:00')]
        self.assertEqual(self.pressure(rows, [job('A')], positions={'A': dict(box='PRI')}), {})

    def test_hours_are_what_is_left_of_the_whole_fleet(self):
        rows = [row('A', '2026-11-03T11:30:00', '2', deps=['A|1'])]
        tasks = [job('A', '1', 8), job('A', '2', 20), job('A', '3', 12)]
        actual = {'A|1': done('2026-11-02T10:00'), 'A|3': running(25)}
        item = self.pressure(rows, tasks, actual)['PRI']['waiting'][0]
        self.assertEqual(item['hours'], 29.0)             # 20 da etapa 2 + 75% de 12 da etapa 3; a etapa 1 já foi feita

    def test_capacity_and_occupants_come_with_the_box(self):
        rows = [row('A', '2026-11-03T11:30:00', box='LUB')]
        positions = {'X': dict(box='LUB'), 'Y': dict(box='LUB'), 'Z': dict(box='PRI')}
        found = self.pressure(rows, [job('A')], positions=positions, boxes=(PRI, LUB))
        self.assertEqual(list(found), ['LUB'])
        self.assertEqual((found['LUB']['capacity'], found['LUB']['occupants']), (2, ['X', 'Y']))

    def test_a_box_out_of_force_reports_zero_capacity(self):
        closed = dict(PRI, start='2027-01-01')
        found = self.pressure([row('A', '2026-11-03T11:30:00')], [job('A')], boxes=(closed,))
        self.assertEqual(found['PRI']['capacity'], 0)

    def test_entry_queue_keeps_its_limit_and_the_new_fields(self):
        rows = [row(f'F{i:02d}', '2026-11-03T11:30:00') for i in range(6)]
        queue = entry_queue({'rows': rows}, [job(item['fleet']) for item in rows], {}, {}, STAMP, limit=4)['PRI']
        self.assertEqual(len(queue), 4)
        self.assertTrue(all({'released_at', 'early'} <= set(item) for item in queue))
        self.assertEqual(len(self.pressure(rows, [job(item['fleet']) for item in rows])['PRI']['waiting']), 6)


class Scoped(test_scope.ScopeFixture, unittest.TestCase):
    def waiting(self, name):
        pressure = self.state(name)['box_pressure']
        return sorted({entry['fleet'] for item in pressure.values() for entry in item['waiting']})

    def test_the_screen_only_gets_the_fleets_of_its_scope(self):
        everything = self.waiting('admin')
        self.assertTrue(everything)
        self.assertEqual(self.waiting('livre'), everything)
        mine = self.waiting('grupoa')
        self.assertTrue(mine)
        self.assertLessEqual(set(mine), {'0', '10', '20'})
        self.assertLess(len(mine), len(everything))
        self.assertEqual(self.waiting('avulsa'), ['30'])

    def test_boxes_without_visible_fleets_and_hidden_occupants_are_dropped(self):
        state = self.state('avulsa')
        for item in state['box_pressure'].values():
            self.assertTrue(item['waiting'])
            self.assertTrue(all(fleet == '30' for fleet in item['occupants']))


if __name__ == '__main__':
    unittest.main()
