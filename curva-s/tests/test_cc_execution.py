import unittest
from datetime import timedelta
from uuid import uuid4

import cost_center
import motor
import operational_agenda
import test_routine_maintenance


class Execution(unittest.TestCase):
    def setUp(self):
        self.f = test_routine_maintenance.Routine()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.send({'action': 'cc_center_save', 'code': '410', 'name': 'Predial'})

    def send(self, payload):
        with self.f.store.db(True, actor='teste') as db:
            return cost_center.save(self.f.store, db, payload, 'teste', self.f.grants, self.f.clock)

    def order(self):
        stages = [dict(name='Apoio', sector='Mecânica', people=['P'],
                       start='2026-11-30T'+a, end='2026-11-30T'+b)
                  for a,b in [('07:30','09:00'),('09:00','11:30')]]
        return self.send(dict(action='cc_save', id=str(uuid4()), database_id=self.f.identity, version=0,
                              stages=stages, cost_center='410', description='Predial', os='41001'))['service']

    def action(self, o, action, stage):
        return self.send(dict(action=action, id=o['id'], database_id=self.f.identity, version=o['version'], stage=stage))['service']

    def test_same_order_before_window_and_after_overrun(self):
        o = self.order()
        with self.assertRaisesRegex(ValueError, 'janela'):
            self.action(o, 'cc_start', 1)
        o = self.action(o, 'cc_start', 0)
        self.f.clock += timedelta(hours=1)
        with self.assertRaisesRegex(ValueError, 'CC 410'):
            self.action(o, 'cc_start', 1)
        o = self.action(o, 'cc_finish', 0)
        self.assertEqual(self.action(o, 'cc_start', 1)['stages'][1]['status'], 'Em andamento')

    def test_overrun_blocks_routine_and_reform(self):
        import routine_maintenance
        order = self.order()
        self.action(order, 'cc_start', 0)
        self.f.clock += timedelta(hours=5)
        routine = self.f.save(self.f.payload(start='2026-11-30T12:30', end='2026-11-30T16:30'))
        with self.assertRaisesRegex(ValueError, 'CC 410'):
            self.f.action(routine, 'start')
        with self.f.store.db() as db, self.assertRaisesRegex(ValueError, 'CC 410'):
            routine_maintenance.guard_reform(db, 'A', ['P'])

    def test_running_routine_blocks_cc(self):
        o = self.order()
        r = self.f.save(self.f.payload(start='2026-11-30T12:30', end='2026-11-30T16:30'))
        # A running order from a previous shift can still occupy the mechanic.
        import storage
        r['stages'][0].update(status='Em andamento', actual_start='2026-11-29T16:00', impediment='',
                              physical_start='2026-11-29T16:00')
        with self.f.store.db(True) as db:
            db.execute('UPDATE routine_order SET data=? WHERE id=?',(storage.encode(r),r['id']))
        with self.assertRaisesRegex(ValueError, 'ocupado|reservado'):
            self.action(o, 'cc_start', 0)

    def test_active_reform_blocks_cc_after_its_planned_slot(self):
        import storage
        o = self.order()
        row = dict(id='A|0', fleet='A', stage='0', people=['P'])
        actual = dict(status='Em andamento', actual_start='2026-11-30T07:00', people=['P'])
        with self.f.store.db(True) as db:
            db.execute('INSERT INTO activity(id,fleet,stage,data) VALUES(?,?,?,?)',
                       ('A|0','A','0',storage.encode(row)))
            db.execute('INSERT INTO actual(id,version,data) VALUES(?,?,?)', ('A|0',1,storage.encode(actual)))
        with self.assertRaisesRegex(ValueError, 'ocupado'):
            self.action(o,'cc_start',0)
        with self.f.store.db(True) as db:
            actual.update(status='Encerrada', actual_end='2026-11-30T08:00')
            db.execute('UPDATE actual SET data=? WHERE id=?',(storage.encode(actual),'A|0'))
        self.assertEqual(self.action(o,'cc_start',0)['stages'][0]['status'], 'Em andamento')

    def test_freeze_covers_cc_and_restricted_view_omits_it(self):
        self.order()
        with self.f.store.db() as db:
            items = operational_agenda.weekly_items(self.f.store, db, self.f.config, '2026-11-30')
        self.assertEqual([i['type'] for i in items], ['Centro de custo'] * 2)
        cfg = {'operational_agenda': dict(enabled=True, entries={}, weeks={'2026-11-30': {'items': items}})}
        self.assertFalse(operational_agenda.public(cfg, include_cc=False)['weeks']['2026-11-30']['items'])

    def test_cycle_advances_through_closed_sunday_and_holiday(self):
        from datetime import date
        cycles = motor.work_cycles([dict(id='P', scale='5x1', cycle_start='2026-11-24')])
        calendar = {**self.f.config['calendar'], 'holidays':['2026-11-30']}
        for day, on, opens in [('2026-11-29',False,False), ('2026-11-30',True,False), ('2026-12-01',True,True)]:
            self.assertEqual(motor.person_works('P',day,cycles,{}),on)
            self.assertEqual(motor.working(date.fromisoformat(day),calendar),opens)
