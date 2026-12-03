"""Real demand episodes survive lifecycle changes without becoming reservations."""
from copy import deepcopy
from datetime import datetime
import unittest
from uuid import uuid4

import agenda_storage
from box_release import OFFICE_TZ
from physical_occupancy import record_reform
import reform_queue
from storage import encode
from support import start_clock
import test_entry_workflow_http as fixtures


class ReformQueueLifecycle(unittest.TestCase):
    def setUp(self):
        self.clock = start_clock('2026-11-30 11:00:00')
        self.addCleanup(lambda: self.clock.stop())
        self.f = fixtures.EntryWorkflowHTTP()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.store = self.f.store
        self.client = self.f.login('manager')

    def at(self, hm):
        hour, minute = map(int, hm.split(':'))
        self.clock.stop()
        self.clock = start_clock(f'2026-11-30 {hour + 3:02d}:{minute:02d}:00')

    def ok(self, result):
        status, body = result
        self.assertEqual(status, 200, body)
        return body

    def state(self):
        return self.ok(self.f.request(self.client, 'state'))

    def report(self, key):
        with self.store.db() as db:
            return deepcopy(self.store.actual(db).get(key, {}))

    def actual(self, key='A|0', **changes):
        previous = self.report(key)
        payload = dict(id=key, version=previous.get('version', 0),
            status=previous.get('status', 'Em andamento'), pct=previous.get('pct', 0),
            actual_start=previous.get('actual_start', ''), actual_end=previous.get('actual_end', ''), people=['Q'])
        return self.f.request(self.client, 'actual', {**payload, **changes})

    def command(self, action='enqueue', **changes):
        with self.store.db() as db:
            previous = reform_queue.get(db, 'A') or {}
            payload = dict(fleet='A', activity='A|1', box='M', action=action,
                confirmed=True, version=previous.get('version', 0), database_id=self.store.identity(db),
                request_id=str(uuid4()))
        return self.ok(self.f.request(self.client, 'reform-queue', {**payload, **changes}))['queue']

    def stable_business(self):
        with self.store.db() as db:
            tables = ('baseline', 'actual', 'location', 'physical_fact', 'entry_reservation')
            return {name: [tuple(row) for row in db.execute(f'SELECT * FROM {name} ORDER BY rowid')] for name in tables}

    def agenda(self, action, **changes):
        with self.store.db() as db:
            _, revision = self.store.config(db)
            payload = dict(action=action, fleet='A', database_id=self.store.identity(db), revision=revision)
        return self.ok(self.f.request(self.client, 'routine', {**payload, **changes}))

    def test_current_preparation_completion_without_plan_creates_one_wait(self):
        self.f.seed([self.f.task('0', resource=''), self.f.task(deps=['A|0'])])
        with self.store.db(True) as db:
            config, _ = self.store.config(db)
            config['planning_reset_baseline'] = self.store.baselines(db)[0]['id']
            agenda_storage.write_settings(db, (encode(config),))
        self.ok(self.actual(now='start', start_roster_confirmed=True))
        self.assertFalse(self.state()['reform_queue'])
        self.at('08:20')
        self.ok(self.actual(status='Encerrada', pct=100, now='end'))
        state = self.state()
        wait = state['reform_queue']['A']
        self.assertIsNone(state['baseline'])
        self.assertEqual((wait['activity'], wait['box'], wait['source']), ('A|1', 'M', 'stage_completion'))
        self.assertEqual(datetime.fromisoformat(wait['queued_at']).astimezone(OFFICE_TZ).strftime('%H:%M'), '08:20')
        self.assertTrue(state['box_pressure']['M']['waiting'][0]['can_enter'])
        self.assertFalse(state['positions'])
        self.assertNotIn('A|1', state['actual'])
        with self.store.db() as db:
            persisted = reform_queue.get(db, 'A')
        self.at('08:25')
        self.ok(self.actual(note='Conferência da preparação concluída'))
        with self.store.db() as db:
            self.assertEqual(reform_queue.get(db, 'A'), persisted)
        projected = self.state()['reform_queue']['A']
        self.assertEqual(projected['queued_at'], wait['queued_at'])
        self.assertEqual(projected['queue_metrics']['total_seconds'], 5 * 60)

    def test_historical_completion_creates_no_operational_wait(self):
        self.f.seed([self.f.task('0', resource=''), self.f.task(deps=['A|0'])])
        self.ok(self.actual(status='Encerrada', pct=100, actual_start='2026-11-27T07:30',
            actual_end='2026-11-27T08:30', history_action='register', history_reason='Registro legado conferido',
            start_roster_confirmed=True))
        self.assertFalse(self.state()['reform_queue'])

    def test_future_completion_creates_no_operational_wait(self):
        self.f.seed([self.f.task('0', resource=''), self.f.task(deps=['A|0'])])
        self.ok(self.actual(now='start', start_roster_confirmed=True))
        status, body = self.actual(status='Encerrada', pct=100, actual_end='2026-12-02T08:30')
        self.assertEqual(status, 409, body)
        self.assertIn('future', body)
        self.ok(self.actual(status='Encerrada', pct=100, actual_end='2026-12-02T08:30', confirmed=True))
        self.assertFalse(self.state()['reform_queue'])

    def test_suspension_and_reactivation_restore_original_wait_without_start_or_booking(self):
        self.f.seed([self.f.task()])
        wait = self.command()
        with self.store.db(True) as db:
            db.execute('UPDATE users SET permissions=? WHERE name=?', (encode(['edit', 'attendance_manage']), 'manager'))
        before = self.stable_business()
        self.at('08:20')
        self.agenda('agenda_suspend', reason='Atendimento temporariamente suspenso', remove_box=False)
        state = self.state()
        self.assertEqual(state['reform_queue']['A']['status'], 'suspended')
        self.assertFalse(state['reform_queue']['A']['active'])
        self.assertFalse(state['box_pressure'])
        self.at('08:40')
        self.agenda('agenda_reactivate', confirmed=True)
        restored = self.state()['reform_queue']['A']
        self.assertEqual(restored['queued_at'], wait['queued_at'])
        self.assertEqual(restored['status'], 'waiting')
        self.assertEqual(self.stable_business(), before)
        with self.store.db() as db:
            self.assertFalse(self.store.config(db)[0]['operational_agenda']['entries'])

    def test_explicit_removal_survives_other_completion_until_new_request(self):
        self.f.seed([self.f.task('0', resource=''), self.f.task(deps=['A|0'])])
        original = self.command()
        self.at('08:05')
        removed = self.command('remove')
        self.ok(self.actual(now='start', start_roster_confirmed=True))
        self.at('08:20')
        self.ok(self.actual(status='Encerrada', pct=100, now='end'))
        with self.store.db() as db:
            self.assertEqual(reform_queue.get(db, 'A'), removed)
        state = self.state()
        self.assertEqual(state['reform_queue']['A']['status'], 'removed')
        self.assertFalse(state['box_pressure'])
        self.at('08:30')
        new = self.command()
        self.assertNotEqual(new['queued_at'], original['queued_at'])
        self.assertGreater(new['version'], removed['version'])
        self.assertTrue(new['active'])

    def test_new_return_prefers_paused_stage_over_generic_earlier_stage(self):
        paused = dict(status='Em andamento', pct=35, paused=True, people=['Q'],
                      actual_start='2026-11-30T07:30', execution_box='M')
        self.f.seed([self.f.task(), self.f.task('2')], {'A|2': paused})
        with self.store.db(True, actor='Fixture') as db:
            record_reform(db, 'A', 'Fixture', '2026-11-30T08:00:00-03:00', 'M')
            record_reform(db, 'A', 'Fixture', '2026-11-30T08:15:00-03:00', '')
        state = self.state()
        self.assertEqual(state['reform_queue']['A']['activity'], 'A|2')
        self.assertEqual(state['reform_queue']['A']['source'], 'physical_return')
        self.assertEqual([item['planned_id'] for item in state['box_pressure']['M']['waiting']], ['A|2'])
        self.assertEqual(self.report('A|2')['pct'], 35)

    def test_completed_box_stage_waits_for_physical_exit_before_next_queue(self):
        next_stage = {**self.f.task('2', resource='Elétrica', deps=['A|1']), 'required_box': 'E', 'sector': 'Elétrica'}
        self.f.seed([self.f.task(), next_stage])
        self.ok(self.actual('A|1', now='start', start_roster_confirmed=True,
            confirmed_physical_entry=True, entry_previous_id=None))
        self.at('08:30')
        self.ok(self.actual('A|1', status='Encerrada', pct=100, now='end'))
        state = self.state()
        self.assertFalse(state['reform_queue'])
        self.assertEqual(state['positions']['A']['box'], 'M')
        self.ok(self.f.request(self.client, 'location', dict(fleet='A', box='',
            previous_id=state['positions']['A']['id'], confirmed_exit=True)))
        wait = self.state()['reform_queue']['A']
        self.assertEqual((wait['activity'], wait['box']), ('A|2', 'E'))

    def test_disabled_automatic_suggestions_do_not_hide_explicit_demand(self):
        self.f.seed([self.f.task()])
        with self.store.db(True) as db:
            config, _ = self.store.config(db)
            config['operational_policy']['first_entry'] = False
            agenda_storage.write_settings(db, (encode(config),))
        self.assertFalse(self.state()['box_admission']['M']['operational'])
        self.command()
        state = self.state()
        entry = state['box_pressure']['M']['waiting'][0]
        self.assertTrue(entry['queue_explicit'])
        self.assertTrue(entry['can_enter'])

    def test_changed_destination_preserves_clock_and_new_technical_constraint_blocks_entry(self):
        self.f.seed([{**self.f.task(), 'required_box': ''}])
        with self.store.db(True) as db:
            config, _ = self.store.config(db)
            config['resources']['boxes'].append(dict(id='M2', name='M2', kind='Principal', classes=['Trator'], capacity=1))
            agenda_storage.write_settings(db, (encode(config),))
        initial = self.command()
        self.at('08:15')
        changed = self.command(box='M2')
        self.assertEqual(changed['queued_at'], initial['queued_at'])
        self.assertNotIn('M', self.state()['box_pressure'])
        with self.store.db(True) as db:
            task = self.store.tasks_for_fleet(db, 'A')[0]
            task['required_box'] = 'M'
            db.execute('UPDATE activity SET data=? WHERE id=?', (encode(task), task['id']))
        entry = self.state()['box_pressure']['M2']['waiting'][0]
        self.assertFalse(entry['can_enter'])
        self.assertEqual(entry['queue_state'], 'blocked')
        self.assertEqual(entry['entry_code'], 'BOX_COMPATIBILITY')

    def test_archived_or_missing_box_keeps_visible_blocked_wait_without_capacity(self):
        self.f.seed([self.f.task()])
        self.command()
        with self.store.db(True) as db:
            config, _ = self.store.config(db)
            config['resources']['boxes'] = [box for box in config['resources']['boxes'] if box['id'] != 'M']
            agenda_storage.write_settings(db, (encode(config),))
        state = self.state()
        entry = state['box_pressure']['M']['waiting'][0]
        self.assertFalse(entry['can_enter'])
        self.assertEqual(entry['queue_state'], 'blocked')
        self.assertEqual(state['box_pressure']['M']['capacity'], 0)

    def test_legacy_return_remains_visible_without_creating_a_record_on_read(self):
        paused = dict(status='Em andamento', pct=35, paused=True, people=['Q'],
                      actual_start='2026-11-30T07:30', execution_box='M', block='Falta de material')
        self.f.seed([self.f.task(), self.f.task('2')], {'A|2': paused})
        # Raw legacy movements intentionally predate queue lifecycle hooks.
        with self.store.db(True, actor='Fixture') as db:
            db.execute('INSERT INTO location(fleet,author,stamp,box) VALUES(?,?,?,?)',
                       ('A', 'Fixture', '2026-11-30T07:30:00-03:00', 'M'))
            db.execute('INSERT INTO location(fleet,author,stamp,box) VALUES(?,?,?,?)',
                       ('A', 'Fixture', '2026-11-30T07:45:00-03:00', ''))
        before = self.stable_business()
        state = self.state()
        self.assertFalse(state['reform_queue'])
        entry = state['box_pressure']['M']['waiting'][0]
        self.assertEqual(entry['planned_id'], 'A|2')
        self.assertEqual(entry['queue_source'], 'legacy_return')
        self.assertIsNone(entry['queued_at'])
        self.assertEqual(entry['released_at'], '2026-11-30T07:45:00-03:00')
        self.assertFalse(entry['can_enter'])
        self.assertEqual(entry['queue_state'], 'blocked')
        self.assertEqual(self.stable_business(), before)
        self.command('remove')
        self.assertFalse(self.state()['box_pressure'])


if __name__ == '__main__':
    unittest.main()
