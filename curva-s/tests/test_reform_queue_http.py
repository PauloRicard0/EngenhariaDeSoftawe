"""Authenticated queue journeys keep waiting separate from physical work and forecasts."""
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
import unittest
from unittest.mock import patch
from urllib.request import Request
from uuid import uuid4

import agenda_storage
from box_release import OFFICE_TZ
from physical_occupancy import record_reform
from reform_queue import get
from storage import encode
from support import start_clock
import test_entry_workflow_http as entry_fixtures


class ReformQueueHTTP(unittest.TestCase):
    def setUp(self):
        self.clock = start_clock('2026-11-30 11:00:00')
        self.addCleanup(lambda: self.clock.stop())
        self.f = entry_fixtures.EntryWorkflowHTTP()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.store = self.f.store
        self.manager = self.f.login('manager')
        self.store.user('tv', 'tv-pass-2026', 'tv')

    def at(self, hm):
        hour, minute = map(int, hm.split(':'))
        self.clock.stop()
        self.clock = start_clock(f'2026-11-30 {hour + 3:02d}:{minute:02d}:00')

    def accepted(self, result):
        code, body = result
        self.assertEqual(code, 200, body)
        return body

    def state(self, client=None):
        return self.accepted(self.f.request(client or self.manager, 'state'))

    def queue_record(self, fleet='A', client=None):
        return deepcopy(self.state(client)['reform_queue'].get(fleet, {}))

    def payload(self, action='enqueue', fleet='A', activity='A|1', box='M', **changes):
        with self.store.db() as db:
            identity = self.store.identity(db)
        payload = dict(action=action, fleet=fleet, activity=activity, box=box,
                       reason='Atendimento solicitado pela oficina', version=0,
                       database_id=identity, confirmed=True, request_id=str(uuid4()))
        return {**payload, **changes}

    def command(self, payload, client=None):
        return self.f.request(client or self.manager, 'reform-queue', payload)

    def protected(self):
        names = ('actual', 'baseline', 'location', 'physical_fact', 'entry_reservation',
                 'settings', 'agenda_meta', 'agenda_reservation', 'agenda_activity',
                 'agenda_slot', 'agenda_executor', 'agenda_stay')
        with self.store.db() as db:
            return {name: [tuple(row) for row in db.execute(f'SELECT * FROM {name} ORDER BY rowid')]
                    for name in names}

    def record(self, key='A|1'):
        with self.store.db() as db:
            return deepcopy(self.store.actual(db).get(key, {}))

    def position(self, fleet='A'):
        from physical_registry import current_reform
        with self.store.db() as db:
            return dict(current_reform(db).get(fleet, {}))

    def actual(self, key='A|1', **changes):
        report = self.record(key)
        payload = dict(id=key, version=report.get('version', 0),
                       status=report.get('status', 'Em andamento'), pct=report.get('pct', 0),
                       actual_start=report.get('actual_start', ''),
                       actual_end=report.get('actual_end', ''), people=['Q'])
        return self.f.request(self.manager, 'actual', {**payload, **changes})

    def waiting(self, state=None, fleet='A'):
        state = self.state() if state is None else state
        return [(box, item) for box, data in state.get('box_pressure', {}).items()
                for item in data.get('waiting', []) if item['fleet'] == fleet]

    def booked(self, *, due=False):
        with self.store.db(True) as db:
            config, _ = self.store.config(db)
            approved, _ = self.store.baselines(db)
            rows = deepcopy([row for row in approved['plan']['rows'] if row['fleet'] == 'A'])
            if due:
                for row in rows:
                    row.update(start='2026-11-30T07:30', end='2026-11-30T09:30',
                               slots=[dict(start='2026-11-30T07:30', end='2026-11-30T09:30',
                                           weight=2, minutes=120)])
            config['operational_agenda']['entries']['A'] = dict(fleet='A', rows=rows,
                stays=[], start=min(row['start'] for row in rows), end=max(row['end'] for row in rows),
                work_hours=2 * len(rows), work_days=1, pinned=True,
                author='planner', updated_at='2026-11-27T12:00:00Z')
            agenda_storage.write_settings(db, (encode(config),))

    def test_waiting_without_plan_or_booking_does_not_acquire_a_box_or_busy_crew(self):
        with self.store.db(True) as db:
            for task in (self.f.task(), self.f.task(fleet='B')):
                db.execute('INSERT INTO activity VALUES(?,?,?,?)',
                           (task['id'], task['fleet'], task['stage'], encode(task)))
            report = dict(status='Em andamento', pct=10, actual_start='2026-11-30T07:30', people=['Q'])
            db.execute('INSERT INTO actual VALUES(?,?,?)', ('B|1', 1, encode(report)))
            record_reform(db, 'B', 'Fixture', '2026-11-30T07:30:00-03:00', 'M')
        before = self.protected()
        self.accepted(self.command(self.payload()))
        self.assertEqual(self.protected(), before)
        state = self.state()
        item = state['reform_queue']['A']
        self.assertEqual(item['activity'], 'A|1')
        self.assertEqual(item['box'], 'M')
        self.assertTrue(item['queued_at'])
        waiting = self.waiting(state)
        self.assertEqual(len(waiting), 1)
        self.assertFalse(waiting[0][1].get('can_enter'))
        self.assertEqual(waiting[0][1]['planned_id'], 'A|1')
        code, body = self.f.location(client=self.manager)
        self.assertEqual(code, 422, body)
        self.assertEqual(self.protected(), before)
        self.assertEqual(self.queue_record(), item, 'A refused entry must leave the recorded wait intact')

    def test_waiting_can_track_a_pending_dependency_without_authorizing_entry(self):
        self.f.seed([self.f.task('0', resource=''), self.f.task(deps=['A|0'])])
        before = self.protected()
        self.accepted(self.command(self.payload()))
        state = self.state()
        self.assertIn('A', state['reform_queue'])
        blocked = [item for item in state['box_queue'].get('M', []) if item['fleet'] == 'A']
        self.assertTrue(blocked, state.get('box_queue'))
        self.assertTrue(any(not item['ready'] for item in blocked), blocked)
        code, body = self.f.location(client=self.manager)
        self.assertEqual(code, 422, body)
        self.assertEqual(self.protected(), before)

    def test_unqueued_started_reform_stays_visible_without_invented_clock_or_scope_leak(self):
        tasks = [self.f.task(stage, fleet=fleet, deps=[fleet + '|4'] if stage == '5' else [])
                 for fleet in ('A', 'B') for stage in ('4', '5')]
        report = dict(status='Encerrada', pct=100, actual_start='2026-06-01T07:30', actual_end='2026-06-01T08:30')
        self.f.seed(tasks, {fleet + '|4': report for fleet in ('A', 'B')})
        before = self.protected()

        unrestricted = self.state(self.f.admin)
        self.assertEqual(set(unrestricted['reform_queue_followup']), {'A', 'B'})
        restricted = self.state()
        self.assertEqual(set(restricted['reform_queue_followup']), {'A'})
        item = restricted['reform_queue_followup']['A']
        self.assertEqual(item, dict(fleet='A', activity='A|5', stage='5', box='M', current_box='',
                                   status='awaiting_registration',
                                   reason='A próxima etapa está em aberto e a frota está fora da fila registrada.',
                                   can_enqueue=True))
        self.assertFalse(self.waiting(unrestricted))
        self.assertFalse(unrestricted['reform_queue'])
        self.assertFalse(self.state(self.f.login('viewer'))['reform_queue_followup']['A']['can_enqueue'])
        self.assertFalse(self.state(self.f.login('tv'))['reform_queue_followup']['A']['can_enqueue'])
        self.assertEqual(self.protected(), before)
        with self.store.db() as db:
            self.assertIsNone(get(db, 'A'))
            self.assertIsNone(get(db, 'B'))

        queue = self.accepted(self.command(self.payload(activity='A|5')))['queue']
        self.assertEqual(queue['activity'], 'A|5')
        self.assertEqual(datetime.fromisoformat(queue['queued_at']).astimezone(OFFICE_TZ).strftime('%Y-%m-%d'), '2026-11-30')
        self.assertNotIn('A', self.state()['reform_queue_followup'])
        self.accepted(self.command(self.payload('remove', activity='A|5', version=queue['version'])))
        removed = self.state()['reform_queue_followup']['A']
        self.assertEqual(removed['status'], 'removed')
        self.assertFalse(removed['can_enqueue'])
        self.assertFalse(self.waiting())

    def test_followup_keeps_confirmed_position_visible_until_physical_departure(self):
        self.f.seed([self.f.task('4'), self.f.task('5', deps=['A|4'])], {
            'A|4': dict(status='Encerrada', pct=100, actual_start='2026-11-27T07:30',
                        actual_end='2026-11-27T08:30', execution_box='M')})
        with self.store.db(True, actor='Fixture') as db:
            record_reform(db, 'A', 'Fixture', '2026-11-27T07:30:00-03:00', 'M')
        state = self.state()
        row = state['reform_queue_followup']['A']
        self.assertEqual((row['status'], row['activity'], row['box'], row['current_box']), ('in_box', 'A|5', 'M', 'M'))
        self.assertFalse(row['can_enqueue'])
        self.assertFalse(state['reform_queue'])
        self.assertFalse(self.waiting(state))

    def test_followup_blocked_stage_explains_precedence_without_exposing_other_fleet(self):
        self.f.seed([self.f.task('4'), self.f.task('5', deps=['A|4', 'B|1']), self.f.task(fleet='B')], {
            'A|4': dict(status='Encerrada', pct=100, actual_start='2026-11-27T07:30', actual_end='2026-11-27T08:30')})
        state = self.state()
        row = state['reform_queue_followup']['A']
        self.assertEqual((row['status'], row['activity']), ('blocked', 'A|5'))
        self.assertIn('predecessoras pendentes', row['reason'])
        self.assertNotIn('B|1', row['reason'])
        self.assertTrue(row['can_enqueue'])
        self.assertFalse(self.waiting(state))

    def test_remove_only_ends_waiting_and_suppresses_an_existing_due_reservation(self):
        self.f.seed([self.f.task()])
        self.booked(due=True)
        before = self.protected()
        self.accepted(self.command(self.payload()))
        queued = self.queue_record()
        self.accepted(self.command(self.payload('remove', version=queued['version'],
                                                reason='Atendimento será solicitado posteriormente')))
        removed = self.queue_record()
        self.assertGreater(removed['version'], queued['version'])
        self.assertEqual(self.protected(), before)
        self.at('08:20')
        for _ in range(2):
            state = self.state()
            self.assertFalse(self.waiting(state))
            self.assertFalse([row for rows in state.get('box_queue', {}).values()
                              for row in rows if row['fleet'] == 'A'])
        self.assertEqual(self.queue_record(), removed, 'Read-only projection must not recreate waiting')
        self.assertEqual(self.protected(), before)
        self.accepted(self.f.location(client=self.manager))
        self.assertEqual(self.position()['box'], 'M', 'Removing waiting must not block direct physical entry')

    def test_retry_is_idempotent_and_stale_version_cannot_reset_the_wait_clock(self):
        self.f.seed([self.f.task()])
        payload = self.payload()
        first = self.accepted(self.command(payload))
        with self.store.db() as db:
            persisted = get(db, 'A')
        self.at('08:20')
        self.assertEqual(self.accepted(self.command(payload)), first)
        projected = self.queue_record()
        self.assertEqual(projected['queued_at'], persisted['queued_at'])
        self.assertEqual(projected['queue_metrics']['total_seconds'], 20 * 60)
        code, body = self.command(self.payload(reason='Outra solicitação concorrente'))
        self.assertEqual(code, 409, body)
        self.assertEqual(self.queue_record(), projected)
        code, body = self.command({**payload, 'reason': 'Conteúdo diferente para o mesmo identificador'})
        self.assertEqual(code, 409, body)
        self.assertEqual(self.queue_record(), projected)
        with self.store.db() as db:
            self.assertEqual(get(db, 'A'), persisted)

    def test_concurrent_requests_create_only_one_version_of_the_same_wait(self):
        self.f.seed([self.f.task()])
        second_client = self.f.login('manager')
        before = self.protected()
        payloads = [self.payload(reason='Solicitação do operador 1'),
                    self.payload(reason='Solicitação do operador 2')]
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(self.command, payload, client)
                       for payload, client in zip(payloads, (self.manager, second_client))]
            results = [future.result(timeout=15) for future in futures]
        self.assertEqual(sorted(code for code, _ in results), [200, 409], results)
        self.assertEqual(self.queue_record()['version'], 1)
        self.assertEqual(len(self.waiting()), 1)
        self.assertEqual(self.protected(), before)

    def test_queue_write_invalidates_cached_state_without_changing_the_forecast_revision(self):
        from state_delta import DeltaCache
        from state_read_cache import StateCache
        self.f.seed([self.f.task('0', resource=''), self.f.task(deps=['A|0'])], {
            'A|0': dict(status='Encerrada', pct=100, actual_start='2026-11-27T07:30', actual_end='2026-11-27T08:30')})
        self.f.server.state_cache = StateCache()
        self.f.server.state_delta = DeltaCache()

        def read_delta(base=''):
            host, port = self.f.server.server_address
            request = Request(f'http://{host}:{port}/api/state',
                              headers={'X-PCM-Delta': '1', 'X-PCM-State-Base': base})
            with self.manager.open(request, timeout=10) as response:
                return json.load(response)

        before = self.state()
        self.assertNotIn('A', before['reform_queue'])
        self.assertIn('A', before['reform_queue_followup'])
        initial = read_delta()
        self.assertEqual(initial['state']['reform_queue_followup'], before['reform_queue_followup'])
        self.accepted(self.command(self.payload()))
        delta = read_delta(initial['tag'])
        self.assertEqual(delta['changes']['reform_queue_followup'], {})
        after = self.state()
        self.assertIn('A', after['reform_queue'])
        self.assertNotIn('A', after['reform_queue_followup'])
        self.assertEqual(after['revision'], before['revision'])
        self.assertEqual(len(self.waiting(after)), 1)
        self.assertEqual(self.state()['reform_queue'], after['reform_queue'])

    def test_bad_confirmation_database_and_cross_fleet_activity_have_no_side_effects(self):
        self.f.seed([self.f.task(), self.f.task(fleet='B')])
        for change in ({'confirmed': False}, {'database_id': 'other-database'},
                       {'activity': 'B|1'}, {'activity': 'A|missing'}, {'box': 'E'}):
            with self.subTest(change=change):
                before = self.protected()
                state = self.state()['reform_queue']
                code, body = self.command(self.payload(**change))
                self.assertIn(code, (409, 422), body)
                self.assertEqual(self.protected(), before)
                self.assertEqual(self.state()['reform_queue'], state)

    def test_scopes_consultation_and_tv_are_enforced_by_the_queue_endpoint(self):
        self.f.seed([self.f.task(), self.f.task(fleet='B')])
        for client, fleet in ((self.manager, 'B'), (self.f.login('viewer'), 'A'),
                              (self.f.login('tv'), 'A')):
            with self.subTest(fleet=fleet):
                before = self.protected()
                code, body = self.command(self.payload(fleet=fleet, activity=fleet + '|1'), client)
                self.assertEqual(code, 403, body)
                self.assertEqual(self.protected(), before)
        self.accepted(self.command(self.payload(), self.f.admin))
        self.accepted(self.command(self.payload(fleet='B', activity='B|1'), self.f.admin))
        state = self.state()
        self.assertEqual(set(state['reform_queue']), {'A'})
        self.assertFalse([row for group in ('box_queue',) for rows in state.get(group, {}).values()
                          for row in rows if row['fleet'] == 'B'])
        self.assertFalse(self.waiting(state, 'B'))

    def test_physical_arrival_closes_waiting_without_starting_work(self):
        self.f.seed([self.f.task()])
        self.accepted(self.command(self.payload()))
        queued = self.queue_record()
        self.accepted(self.f.location(client=self.manager))
        self.assertEqual(self.record(), {})
        self.assertEqual(self.position()['box'], 'M')
        self.assertFalse(self.waiting())
        arrived = self.queue_record()
        self.assertGreater(arrived['version'], queued['version'])
        before = self.protected()
        code, body = self.command(self.payload(version=arrived['version']))
        self.assertIn(code, (409, 422), body)
        self.assertEqual(self.protected(), before)

    def test_refused_combined_start_preserves_the_wait_and_all_physical_records(self):
        self.f.seed([self.f.task()])
        self.accepted(self.command(self.payload()))
        queued = self.queue_record()
        before = self.protected()
        code, body = self.f.request(self.manager, 'actual', dict(
            id='A|1', version=0, status='Em andamento', pct=0, now='start',
            people=['R'], start_roster_confirmed=True,
            confirmed_physical_entry=True, entry_previous_id=None))
        self.assertEqual(code, 422, body)
        self.assertEqual(self.protected(), before)
        self.assertEqual(self.queue_record(), queued)

    def test_legacy_unconfirmed_presence_stays_visible_for_physical_confirmation(self):
        self.f.seed([self.f.task()], {'A|1': dict(status='Em andamento', pct=10,
                    actual_start='2026-11-30T07:30', people=['Q'])})
        with self.store.db(True) as db:
            config, _ = self.store.config(db)
            config['operational_agenda']['enabled'] = False
            agenda_storage.write_settings(db, (encode(config),))
        before = self.protected()
        state = self.state()
        pending = [item for item in state.get('box_queue', {}).get('M', [])
                   if item['fleet'] == 'A' and item.get('awaiting_entry')]
        self.assertEqual(len(pending), 1, state.get('box_queue'))
        self.assertEqual(self.protected(), before, 'A read must not invent the missing physical confirmation')
        self.assertFalse(self.position().get('box'))

    def test_explicit_box_overrides_forecast_display_without_duplicate_fleet(self):
        task = self.f.task()
        task['required_box'] = ''
        self.f.seed([task])
        with self.store.db(True) as db:
            config, _ = self.store.config(db)
            config['resources']['boxes'].append(dict(id='M2', kind='Principal', classes=[], capacity=1))
            agenda_storage.write_settings(db, (encode(config),))
        self.booked(due=True)
        before = self.protected()
        self.accepted(self.command(self.payload(box='M2')))
        waiting = self.waiting()
        self.assertEqual([box for box, _ in waiting], ['M2'])
        self.assertEqual(self.queue_record()['box'], 'M2')
        self.assertEqual(self.protected(), before)

    def test_pause_exit_tracks_its_own_wait_then_resolution_and_entry_preserve_work(self):
        self.f.seed([self.f.task()])
        self.booked()
        reference = self.protected()['baseline']
        self.accepted(self.actual(now='start', start_roster_confirmed=True,
                                  confirmed_physical_entry=True, entry_previous_id=None))
        started = self.record()['actual_start']
        self.at('08:15')
        self.accepted(self.actual(pct=35, paused=True, pause_reason='Aguardando peça ou material',
            block_kind='Aguardando peça ou material', block_scope='total', block_note='Peça em recebimento',
            pause_exit_id=self.position()['id'], confirmed_exit=True))
        paused = self.record()
        first = self.queue_record()
        self.assertEqual(first['activity'], 'A|1')
        self.assertEqual(datetime.fromisoformat(first['queued_at']).astimezone(OFFICE_TZ).isoformat(),
                         '2026-11-30T08:15:00-03:00')
        self.assertTrue(paused['block'])
        self.assertFalse(self.position().get('box'))
        self.at('08:30')
        self.accepted(self.actual(paused=True, close_impediment=True))
        current = self.queue_record()
        self.assertEqual(current['queued_at'], first['queued_at'])
        self.assertEqual(self.record()['pct'], 35)
        self.assertTrue(self.record()['paused'])
        self.assertFalse(self.record().get('block'))
        waiting = self.waiting()
        self.assertEqual(len(waiting), 1)
        self.assertEqual(waiting[0][1]['planned_id'], 'A|1')
        with patch('agenda_optimizer.compact', side_effect=AssertionError('Returning must not replan')):
            self.accepted(self.f.request(self.manager, 'location', dict(fleet='A', box='M',
                previous_id=self.position()['id'], confirmed_entry=True,
                entry_activity='A|1', entry_people=['Q'])))
            self.accepted(self.actual(paused=False, start_roster_confirmed=True))
        self.assertFalse(self.waiting())
        self.assertEqual(self.record()['actual_start'], started)
        self.assertEqual(self.record()['pct'], 35)
        self.assertEqual(self.protected()['baseline'], reference)

    def test_recorded_return_has_priority_over_another_eligible_stage_of_the_same_fleet(self):
        self.f.seed([self.f.task('1'), self.f.task('2')])
        self.accepted(self.actual('A|2', now='start', start_roster_confirmed=True,
                                  confirmed_physical_entry=True, entry_previous_id=None))
        self.at('08:15')
        self.accepted(self.actual('A|2', pct=20, paused=True, pause_reason='Aguardando peça ou material',
                                  pause_exit_id=self.position()['id'], confirmed_exit=True))
        queue = self.queue_record()
        self.assertEqual(queue['activity'], 'A|2')
        state = self.state()
        waiting = self.waiting(state)
        self.assertEqual(len(waiting), 1)
        self.assertEqual(waiting[0][1]['planned_id'], 'A|2')
        candidates = [row for box in state['box_admission'].values()
                      for row in box.get('operational', []) if row['fleet'] == 'A']
        self.assertEqual([row['planned_id'] for row in candidates], ['A|2'])


    def test_new_wait_rejects_expired_box_manually_and_after_finishing_preparation(self):
        prep = self.f.task('4', resource='')
        task = self.f.task('5', deps=[prep['id']])
        self.f.seed([prep, task], {prep['id']: dict(status='Em andamento',
            pct=30, actual_start='2026-11-30T07:30', actual_end='', people=['Q'])})
        with self.store.db(True) as db:
            config, _ = self.store.config(db)
            next(box for box in config['resources']['boxes'] if box['id']=='M')['end'] = '2026-11-29'
            agenda_storage.write_settings(db, (encode(config),))
        before = self.protected()
        code, body = self.command(self.payload(activity=task['id']))
        self.assertEqual(code, 422, body)
        self.assertEqual(self.protected(), before)
        self.accepted(self.actual(prep['id'], status='Encerrada', pct=100, now='end'))
        state = self.state()
        self.assertNotIn('A', state['reform_queue'])
        followup = state['reform_queue_followup']['A']
        self.assertEqual((followup['activity'], followup['status'], followup['can_enqueue']),
                         (task['id'], 'missing_box', False))

    def test_expired_destination_keeps_legacy_clock_until_explicitly_changed(self):
        self.f.seed([{**self.f.task(), 'required_box': ''}])
        with self.store.db(True) as db:
            config, _ = self.store.config(db)
            box = next(item for item in config['resources']['boxes'] if item['id']=='M')
            config['resources']['boxes'].append({**box, 'id': 'M2'})
            agenda_storage.write_settings(db, (encode(config),))
        original = self.accepted(self.command(self.payload()))['queue']
        self.at('08:20')
        with self.store.db(True) as db:
            config, _ = self.store.config(db)
            next(box for box in config['resources']['boxes'] if box['id']=='M')['end'] = '2026-11-29'
            agenda_storage.write_settings(db, (encode(config),))
        before = self.queue_record()
        self.assertTrue(before['active'])
        self.assertTrue(before['destination_review'])
        self.assertFalse(next(option for option in before['box_options'] if option['box']=='M')['available'])
        self.assertEqual(before['queued_at'], original['queued_at'])
        updated = self.accepted(self.command(self.payload(box='M2', version=before['version'])))['queue']
        self.assertEqual((updated['box'], updated['queued_at']), ('M2', original['queued_at']))
        self.assertNotEqual(updated['destination_since'], original['destination_since'])
        self.assertFalse(self.queue_record()['destination_review'])

    def test_entering_a_different_stage_needs_confirmation_and_is_replayable(self):
        self.f.seed([self.f.task('5'), self.f.task('6')])
        queued = self.accepted(self.command(self.payload(activity='A|5')))['queue']
        entry = dict(fleet='A', box='M', previous_id=None, confirmed_entry=True,
                     entry_activity='A|6', entry_people=['Q'])
        before = self.protected()
        code, result = self.f.request(self.manager, 'location', entry)
        self.assertEqual((code, result['code']), (409, 'QUEUE_REDIRECTION_REQUIRED'))
        proposal = result['queue_redirection']
        self.assertEqual((proposal['wait_activity'], proposal['activity']), ('A|5', 'A|6'))
        self.assertEqual(self.protected(), before)
        confirmation = {key: proposal[key] for key in ('version', 'activity', 'box', 'activities')}
        stale = {**confirmation, 'confirmed': True, 'version': queued['version'] - 1}
        rejected = self.f.request(self.manager, 'location', {**entry, 'queue_redirection': stale})
        self.assertEqual((rejected[0], rejected[1]['code']), (409, 'QUEUE_REDIRECTION_REQUIRED'))
        self.assertEqual(self.protected(), before)
        confirmed = {**entry, 'queue_redirection': {**confirmation, 'confirmed': True}}
        arrival = self.accepted(self.f.request(self.manager, 'location', confirmed))
        shifted = self.queue_record()
        self.assertEqual((shifted['status'], shifted['activity'], shifted['arrival_activity'], shifted['arrival_box']),
                         ('redirected', 'A|5', 'A|6', 'M'))
        self.assertEqual(shifted['arrival_location_id'], arrival['location_id'])
        self.assertFalse(self.record('A|6'))
        after = self.protected()
        retry = self.accepted(self.f.request(self.manager, 'location', confirmed))
        self.assertTrue(retry['duplicate'])
        self.assertEqual((retry['location_id'], retry['entry_activity'], retry['staff_people']),
                         (arrival['location_id'], 'A|6', ['Q']))
        self.assertEqual(self.protected(), after)
        self.assertEqual(self.queue_record(), shifted)

    def test_combined_start_at_a_different_box_redirects_only_after_confirmation(self):
        self.f.seed([{**self.f.task(), 'required_box': ''}])
        with self.store.db(True) as db:
            config, _ = self.store.config(db)
            box = next(item for item in config['resources']['boxes'] if item['id']=='M')
            config['resources']['boxes'].append({**box, 'id': 'M2'})
            agenda_storage.write_settings(db, (encode(config),))
        self.accepted(self.command(self.payload()))
        command = dict(id='A|1', version=0, status='Em andamento', pct=0, now='start',
                       people=['Q'], start_roster_confirmed=True, confirmed_physical_entry=True,
                       entry_previous_id=None, entry_box='M2', request_id=str(uuid4()))
        before = self.protected()
        code, result = self.f.request(self.manager, 'actual', command)
        self.assertEqual((code, result['code']), (409, 'QUEUE_REDIRECTION_REQUIRED'))
        proposal = result['queue_redirection']
        self.assertEqual((proposal['wait_activity'], proposal['activity'], proposal['wait_box'], proposal['box']),
                         ('A|1', 'A|1', 'M', 'M2'))
        self.assertEqual(self.protected(), before)
        confirmation = {key: proposal[key] for key in ('version', 'activity', 'box', 'activities')}
        command['queue_redirection'] = {**confirmation, 'confirmed': True}
        self.accepted(self.f.request(self.manager, 'actual', command))
        capture = self.queue_record()
        self.assertEqual((capture['status'], capture['box'], capture['arrival_box']),
                         ('redirected', 'M', 'M2'))
        self.assertEqual(capture['arrival_location_id'], self.position()['id'])
        self.assertEqual(self.record()['execution_box'], 'M2')
        after = self.protected()
        reply = self.accepted(self.f.request(self.manager, 'actual', command))
        self.assertTrue(reply['duplicate'])
        self.assertEqual(self.protected(), after)

    def test_office_movement_to_an_alternative_box_reuses_the_open_stage(self):
        self.f.seed([{**self.f.task(), 'required_box': ''}])
        with self.store.db(True) as db:
            config, _ = self.store.config(db)
            box = next(item for item in config['resources']['boxes'] if item['id']=='M')
            config['resources']['boxes'].append({**box, 'id': 'M2'})
            agenda_storage.write_settings(db, (encode(config),))
        self.accepted(self.command(self.payload()))
        entry = dict(fleet='A', box='M2', previous_id=None, confirmed_entry=True)
        before = self.protected()
        code, result = self.f.request(self.manager, 'location', entry)
        self.assertEqual((code, result['code']), (409, 'QUEUE_REDIRECTION_REQUIRED'))
        proposal = result['queue_redirection']
        self.assertEqual((proposal['wait_activity'], proposal['activity']), ('A|1', 'A|1'))
        self.assertEqual(self.protected(), before)
        confirmation = {key: proposal[key] for key in ('version', 'activity', 'box', 'activities')}
        entry['queue_redirection'] = {**confirmation, 'confirmed': True}
        result = self.accepted(self.f.request(self.manager, 'location', entry))
        self.assertEqual(result['entry_activity'], 'A|1')
        self.assertEqual(self.queue_record()['arrival_box'], 'M2')

    def test_booked_resume_needs_redirection_and_retries_without_a_new_movement(self):
        self.f.seed([self.f.task('5'), self.f.task('6')], {'A|6': dict(
            status='Em andamento', pct=30, actual_start='2026-11-30T07:30', actual_end='',
            paused=True, pause_reason='Aguardando peça ou material', people=['Q'])})
        from physical_occupancy import record_reform
        with self.store.db(True) as db:
            exit_id = record_reform(db, 'A', 'fixture', '2026-11-30T10:45:00Z', '')
        self.accepted(self.command(self.payload(activity='A|5')))
        with self.store.db() as db:
            database_id = self.store.identity(db)
            _, revision = self.store.config(db)
        command = dict(action='agenda_resume', fleet='A', activity='A|6', people=['Q'],
                       versions={'A|6': 1}, revision=revision, database_id=database_id,
                       start_roster_confirmed=True, confirmed_entry=True,
                       previous_id=exit_id, replay_if_committed=True)
        before = self.protected()
        code, result = self.f.request(self.manager, 'routine', command)
        self.assertEqual((code, result['code']), (409, 'QUEUE_REDIRECTION_REQUIRED'))
        self.assertEqual(self.protected(), before)
        proposal = result['queue_redirection']
        confirmation = {key: proposal[key] for key in ('version', 'activity', 'box', 'activities')}
        command['queue_redirection'] = {**confirmation, 'confirmed': True}
        self.accepted(self.f.request(self.manager, 'routine', command))
        record = self.queue_record()
        self.assertEqual((record['status'], record['arrival_activities'], record['arrival_location_id']),
                         ('redirected', ['A|6'], self.position()['id']))
        self.assertEqual(self.record('A|6')['pct'], 30)
        self.assertFalse(self.record('A|6').get('paused'))
        after = self.protected()
        self.accepted(self.f.request(self.manager, 'routine', command))
        self.assertEqual(self.protected(), after)

    def test_substitution_without_a_stage_does_not_report_the_wait_as_attended(self):
        self.f.seed([self.f.task(), self.f.task(fleet='B')])
        admin = self.f.admin
        self.accepted(self.command(self.payload(fleet='B', activity='B|1'), admin))
        state = self.state(admin)
        command = dict(planned_id='A|1', replacement_fleet='B', baseline=state['baseline']['id'],
                       planned_previous_id=None, replacement_previous_id=None, confirmed_entry=True,
                       request_id=str(uuid4()), reason='Repriorizar o box', disposition='Adiada')
        before = self.protected()
        code, result = self.f.request(admin, 'substitution', command)
        self.assertEqual((code, result['code']), (409, 'QUEUE_REDIRECTION_REQUIRED'))
        self.assertEqual(self.protected(), before)
        self.assertEqual(result['queue_redirection']['activity'], None)
        proposal = result['queue_redirection']
        confirmation = {key: proposal[key] for key in ('version', 'activity', 'box', 'activities')}
        command['queue_redirection'] = {**confirmation, 'confirmed': True}
        result = self.accepted(self.f.request(admin, 'substitution', command))
        record = self.queue_record('B', admin)
        self.assertEqual((record['status'], record['activity'], record['arrival_activity']),
                         ('redirected', 'B|1', None))
        self.assertEqual(record['arrival_location_id'], self.position('B')['id'])
        after = self.protected()
        repeat = self.accepted(self.f.request(admin, 'substitution', command))
        self.assertEqual(repeat, result)
        self.assertEqual(self.protected(), after)


if __name__ == '__main__':
    unittest.main()
