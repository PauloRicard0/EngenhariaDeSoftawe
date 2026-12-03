"""Role-scoped workshop journeys: forecasts never become physical execution locks."""
from copy import deepcopy
from datetime import datetime, timedelta
import unittest
from unittest.mock import patch

import agenda_storage
import operational_agenda
from physical_occupancy import record_reform
from storage import encode
from support import start_clock
import test_entry_workflow_http as entry_fixtures


class WorkshopJourneys(unittest.TestCase):
    def setUp(self):
        self.clock = start_clock('2026-11-30 11:00:00')
        self.addCleanup(lambda: self.clock.stop())
        self.f = entry_fixtures.EntryWorkflowHTTP()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.store = self.f.store
        self.store.user('operator', 'operator-pass-2026', 'encarregado', permissions=['edit'])
        self.store.user('planner', 'planner-pass-2026', 'planejador')
        self.store.user('tv', 'tv-pass-2026', 'tv')
        with self.store.db(True) as db:
            db.execute('UPDATE users SET scope=?,access=? WHERE name=?', (
                encode(dict(fleets=['A'], groups=[], classes=[])),
                encode(dict(pages=['actions'], utilities=[])), 'operator'))

    def at(self, hm, day='2026-11-30'):
        utc = datetime.fromisoformat(f'{day}T{hm}') + timedelta(hours=3)
        self.clock.stop()
        self.clock = start_clock(utc.isoformat(sep=' '))

    def record(self, key='A|1'):
        with self.store.db() as db:
            return deepcopy(self.store.actual(db).get(key, {}))

    def position(self, fleet='A'):
        from physical_registry import current_reform
        with self.store.db() as db:
            return dict(current_reform(db).get(fleet, {}))

    def actual(self, client, key='A|1', **changes):
        report = self.record(key)
        payload = dict(id=key, version=report.get('version', 0),
                       status=report.get('status', 'Em andamento'), pct=report.get('pct', 0),
                       actual_start=report.get('actual_start', ''),
                       actual_end=report.get('actual_end', ''), people=['Q'])
        payload.update(changes)
        return self.f.request(client, 'actual', payload)

    def move(self, client, box, **changes):
        payload = dict(fleet='A', box=box, previous_id=self.position().get('id'))
        if box:
            payload.update(confirmed_entry=True, entry_activity='A|1', entry_people=['Q'])
        else:
            payload.update(confirmed_exit=True)
        payload.update(changes)
        return self.f.request(client, 'location', payload)

    def agenda(self, client, action, **changes):
        with self.store.db() as db:
            _, revision = self.store.config(db)
            payload = dict(action=action, fleet='A', database_id=self.store.identity(db), revision=revision)
        payload.update(changes)
        return self.f.request(client, 'routine', payload)

    def baseline(self):
        with self.store.db() as db:
            return [tuple(row) for row in db.execute('SELECT * FROM baseline ORDER BY id')]

    def agenda_state(self):
        with self.store.db() as db:
            return deepcopy(operational_agenda.get(self.store.config(db)[0]))

    def future_reservation(self, fleet='A', **row_changes):
        with self.store.db(True) as db:
            config, _ = self.store.config(db)
            baseline, _ = self.store.baselines(db)
            rows = [{**row, **row_changes} for row in baseline['plan']['rows'] if row['fleet'] == fleet]
            entry = dict(fleet=fleet, rows=rows, stays=[], start=min(row['start'] for row in rows),
                         end=max(row['end'] for row in rows), work_hours=2 * len(rows),
                         work_days=1, pinned=True, author='planner', updated_at='2026-11-27T12:00:00Z')
            config['operational_agenda']['entries'][fleet] = entry
            agenda_storage.write_settings(db, (encode(config),))

    def assert_accepted(self, result):
        code, body = result
        self.assertEqual(code, 200, body)
        return body

    def edit_catalogue(self, task, **changes):
        with self.store.db() as db:
            _, revision = self.store.config(db)
        self.assert_accepted(self.f.request(self.f.admin, 'task', dict(task, revision=revision, **changes)))

    def test_manager_enters_pauses_exits_returns_and_finishes_without_replanning(self):
        self.f.seed([self.f.task()])
        self.future_reservation()
        reference, reservation = self.baseline(), self.agenda_state()
        manager = self.f.login('manager')
        self.assert_accepted(self.move(manager, 'M'))
        self.assertEqual(self.record(), {}, 'Arrival must not start work or consume productive hours')
        self.assert_accepted(self.actual(manager, now='start', start_roster_confirmed=True))
        self.assertEqual(self.record()['start_confirmation']['people'], ['Q'])
        self.at('08:20')
        self.assert_accepted(self.actual(manager, pct=35, paused=True,
                                         pause_reason='Aguardando peça ou material'))
        pause = self.record()
        self.assertTrue(pause['paused'])
        self.assertEqual(self.position()['box'], 'M', 'Pause must not simulate a physical exit')
        self.assert_accepted(self.move(manager, ''))
        self.assertEqual(self.record(), pause, 'Exit must preserve progress and the original pause')
        self.at('08:35')
        self.assert_accepted(self.move(manager, 'M'))
        with patch('agenda_optimizer.compact', side_effect=AssertionError('Execution must not reprogram')):
            self.assert_accepted(self.actual(manager, paused=False, start_roster_confirmed=True))
        self.assertEqual(self.record()['pct'], 35)
        self.assertTrue(self.record()['pause_history'][0].get('end'))
        self.at('09:00')
        self.assert_accepted(self.actual(manager, status='Encerrada', pct=100, now='end'))
        self.assertEqual(self.record()['status'], 'Encerrada')
        self.assertEqual(self.baseline(), reference)
        self.assertEqual(self.agenda_state(), reservation,
                         'Actual execution must not silently rewrite even a pinned future reservation')

    def test_operator_from_fleet_page_can_release_and_resume_outside_any_reservation(self):
        self.f.seed([self.f.task()])
        client = self.f.login('operator')
        reference = self.baseline()
        self.assert_accepted(self.actual(client, now='start', start_roster_confirmed=True,
                                         confirmed_physical_entry=True, entry_previous_id=None))
        self.at('08:15')
        self.assert_accepted(self.actual(client, pct=20, paused=True,
                                         pause_reason='Aguardando peça ou material'))
        self.assert_accepted(self.move(client, ''))
        self.at('08:25')
        with patch('agenda_optimizer.compact', side_effect=AssertionError('Unexpected scheduling')):
            self.assert_accepted(self.agenda(client, 'agenda_resume', activity='A|1',
                versions={'A|1': self.record()['version']}, people=['Q'],
                start_roster_confirmed=True, confirmed_entry=True,
                previous_id=self.position()['id']))
        self.assertFalse(self.record().get('paused', False))
        self.assertEqual(self.position()['box'], 'M')
        self.assertFalse(self.agenda_state()['entries'])
        self.assertEqual(self.baseline(), reference)

    def test_night_shift_continues_into_weekend_and_pending_work_can_be_edited_on_a_rest_day(self):
        self.at('22:30', '2026-11-27')
        self.f.seed([self.f.task()])
        reference = self.baseline()
        with self.store.db() as db:
            config, revision = self.store.config(db)
        config['calendar']['open_24h'] = True
        config['shift_catalog'] = [dict(id='night', name='Noturno', periods=[['22:00', '06:00']], scale='5x1')]
        person = next(p for p in config['resources']['people'] if p['id'] == 'Q')
        person.update(shift_id='night', cycle_start='2026-11-23')
        self.assert_accepted(self.f.request(self.f.admin, 'config', dict(config=config, revision=revision,
                                                                        confirm_resource_review=True)))
        with self.store.db() as db:
            saved, _ = self.store.config(db)
        self.assertTrue(saved['calendar']['open_24h'])
        self.assertEqual(saved['calendar']['shifts'], self.f.config['calendar']['shifts'])
        self.assertEqual(next(p for p in saved['resources']['people'] if p['id'] == 'Q')['scale'], '5x1')

        client = self.f.login('manager')
        self.assert_accepted(self.actual(client, now='start', start_roster_confirmed=True,
                                         confirmed_physical_entry=True, entry_previous_id=None))
        self.at('02:00', '2026-11-28')
        self.assert_accepted(self.actual(client, pct=20, paused=True, block_scope='total',
            block_kind='Aguardando peça ou material', pause_reason='Aguardando peça ou material',
            block_note='Peça indisponível'))
        self.at('02:00', '2026-11-29')
        client = self.f.login('manager')
        self.assert_accepted(self.actual(client, keep_impediment=True, notes='Entrega confirmada para a noite'))
        self.assertEqual(self.record()['notes'], 'Entrega confirmada para a noite')
        before = self.record()
        code, body = self.actual(client, paused=False, close_impediment=True, start_roster_confirmed=True)
        self.assertEqual(code, 422, body)
        self.assertEqual(body['code'], 'WORKING_WINDOW')
        self.assertEqual(self.record(), before)

        self.at('22:00', '2026-11-29')
        client = self.f.login('manager')
        self.assert_accepted(self.actual(client, paused=False, close_impediment=True, start_roster_confirmed=True))
        self.assertEqual(self.record()['actual_start'], '2026-11-27T22:30')
        self.assertEqual(self.record()['pct'], 20)
        self.assertFalse(self.record().get('block'))
        self.assertEqual(self.baseline(), reference)

    def test_forecast_box_is_not_a_lock_when_another_compatible_box_is_confirmed(self):
        task = {**self.f.task(), 'required_box': ''}
        self.f.seed([task])
        with self.store.db(True) as db:
            config, _ = self.store.config(db)
            config['resources']['boxes'].append(dict(id='M2', name='Mecânica 2', kind='Principal',
                                                     classes=['Trator'], capacity=1))
            agenda_storage.write_settings(db, (encode(config),))
        self.future_reservation(box='M2')
        reference, reservation = self.baseline(), self.agenda_state()
        client = self.f.login('manager')
        self.assert_accepted(self.move(client, 'M'))
        self.assert_accepted(self.actual(client, now='start', start_roster_confirmed=True))
        self.assertEqual(self.record().get('execution_box'), 'M')
        self.assertEqual(self.position()['box'], 'M')
        self.assertEqual(self.baseline(), reference)
        self.assertEqual(self.agenda_state(), reservation)
        self.at('08:15')
        self.assert_accepted(self.actual(client, pct=20, paused=True,
            pause_reason='Aguardando peça ou material', pause_exit_id=self.position()['id'], confirmed_exit=True))
        self.assertFalse(self.position().get('box'))
        self.assertEqual(self.baseline(), reference)
        self.assertEqual(self.agenda_state(), reservation)

    def test_combined_entry_uses_only_compatible_box_when_forecast_box_is_unavailable(self):
        task = {**self.f.task(), 'required_box': ''}
        self.f.seed([task])
        self.future_reservation(box='M2')
        reference, reservation = self.baseline(), self.agenda_state()
        manager = self.f.login('manager')
        self.assert_accepted(self.actual(manager, now='start', start_roster_confirmed=True,
                                         confirmed_physical_entry=True, entry_previous_id=None))
        self.assertEqual(self.record()['execution_box'], 'M')
        self.assertEqual(self.position()['box'], 'M')
        self.assertEqual(self.baseline(), reference)
        self.assertEqual(self.agenda_state(), reservation)

    def test_forecast_cannot_authorize_start_at_an_incompatible_current_box(self):
        task = {**self.f.task(), 'required_box': ''}
        self.f.seed([task])
        with self.store.db(True, actor='Fixture') as db:
            db.execute('UPDATE activity SET data=? WHERE id=?', (encode({**task, 'resource': 'Pintura'}), task['id']))
            record_reform(db, 'A', 'Fixture', '2026-11-30T08:00:00-03:00', 'M')
        manager = self.f.login('manager')
        before = self.f.business_state()
        code, body = self.actual(manager, now='start', start_roster_confirmed=True)
        self.assertEqual(code, 422, body)
        self.assertEqual(body['code'], 'BOX_COMPATIBILITY')
        self.assertIn('box compatível', body['error'])
        self.assertEqual(self.f.business_state(), before)

    def test_active_parallel_work_still_prevents_releasing_the_box(self):
        self.f.seed([self.f.task(), self.f.task('2')])
        client = self.f.login('manager')
        self.assert_accepted(self.actual(client, now='start', start_roster_confirmed=True,
                                         confirmed_physical_entry=True, entry_previous_id=None))
        self.assert_accepted(self.actual(client, 'A|2', people=['P'], now='start',
                                         start_roster_confirmed=True))
        self.at('08:15')
        self.assert_accepted(self.actual(client, pct=20, paused=True,
                                         pause_reason='Aguardando peça ou material'))
        before = self.f.business_state()
        code, body = self.move(client, '')
        self.assertEqual(code, 422, body)
        self.assertEqual(self.f.business_state(), before)
        self.assert_accepted(self.actual(client, 'A|2', people=['P'], paused=True,
                                         pause_reason='Aguardando peça ou material'))
        self.assert_accepted(self.move(client, ''))

    def test_reservation_withdrawal_does_not_pause_active_work_or_release_physical_place(self):
        self.f.seed([self.f.task()])
        self.future_reservation()
        self.assert_accepted(self.f.start(confirmed_physical_entry=True, entry_previous_id=None))
        before, place, reference = self.record(), self.position(), self.baseline()
        planner = self.f.login('planner')
        self.assert_accepted(self.agenda(planner, 'agenda_withdraw', reason='Ajustar previsão à execução',
                                         confirm_pinned=True))
        self.assertEqual(self.record(), before)
        self.assertEqual(self.position(), place)
        self.assertEqual(self.baseline(), reference)
        self.at('08:10')
        manager = self.f.login('manager')
        self.assert_accepted(self.actual(manager, pct=15))

    def test_suspended_attendance_requires_explicit_reactivation_not_planning_permission(self):
        self.f.seed([self.f.task()])
        with self.store.db(True) as db:
            db.execute('UPDATE users SET permissions=? WHERE name=?',
                       (encode(['edit', 'attendance_manage']), 'manager'))
        manager = self.f.login('manager')
        reference = self.baseline()
        self.assert_accepted(self.agenda(manager, 'agenda_suspend', reason='Frota aguardará diagnóstico',
                                         remove_box=False))
        before = self.f.business_state()
        code, body = self.move(manager, 'M')
        self.assertEqual(code, 422, body)
        self.assertEqual(self.f.business_state(), before)
        self.assert_accepted(self.agenda(manager, 'agenda_reactivate', confirmed=True,
                                         reason='Equipe disponível para o atendimento'))
        self.assertEqual(self.record(), {})
        self.assertFalse(self.position().get('box'))
        self.assert_accepted(self.move(manager, 'M'))
        self.assert_accepted(self.actual(manager, now='start', start_roster_confirmed=True))
        self.assertEqual(self.baseline(), reference)
        self.assertFalse(self.agenda_state()['entries'])

    def test_scopes_tv_and_stale_tokens_remain_enforced_without_partial_writes(self):
        self.f.seed([self.f.task(), self.f.task(fleet='B')])
        for name in ('manager', 'operator', 'planner', 'tv'):
            client = self.f.login(name)
            before = self.f.business_state()
            code, body = self.f.location('B|1', client=client)
            self.assertEqual(code, 403, (name, body))
            self.assertEqual(self.f.business_state(), before)
        manager = self.f.login('manager')
        self.assert_accepted(self.move(manager, 'M'))
        before = self.f.business_state()
        code, body = self.move(manager, '', previous_id=None)
        self.assertEqual(code, 409, body)
        self.assertEqual(self.f.business_state(), before)
        with self.store.db(True) as db:
            record_reform(db, 'B', 'Teste de capacidade', '2026-11-30T08:00:00-03:00', 'M')
        before = self.f.business_state()
        code, body = self.actual(manager, now='start', start_roster_confirmed=True)
        self.assertEqual(code, 422, body)
        self.assertEqual(self.f.business_state(), before)

    def test_catalogued_reform_can_start_without_an_approved_plan_or_weekly_reservation(self):
        task = self.f.task()
        with self.store.db(True) as db:
            db.execute('INSERT INTO activity VALUES(?,?,?,?)',
                       (task['id'], task['fleet'], task['stage'], encode(task)))
        manager = self.f.login('manager')
        self.assert_accepted(self.move(manager, 'M'))
        self.assert_accepted(self.actual(manager, now='start', start_roster_confirmed=True))
        self.assertEqual(self.record()['status'], 'Em andamento')
        self.assertEqual(self.baseline(), [])
        self.assertFalse(self.agenda_state()['entries'])

    def test_legacy_first_entry_suggestion_preference_cannot_block_explicit_selected_entry(self):
        self.f.seed([self.f.task()])
        with self.store.db(True) as db:
            config, _ = self.store.config(db)
            config['operational_policy']['first_entry'] = False
            agenda_storage.write_settings(db, (encode(config),))
        manager = self.f.login('manager')
        self.assert_accepted(self.move(manager, 'M'))
        self.assert_accepted(self.actual(manager, now='start', start_roster_confirmed=True))
        self.assertEqual(self.record()['status'], 'Em andamento')

    def test_unstarted_routine_reservation_does_not_own_an_idle_person_or_an_empty_box(self):
        self.f.seed([self.f.task()])
        routine = self.f.fixture.save(self.f.fixture.payload(fleet='B', people=['Q']))
        manager = self.f.login('manager')
        self.assert_accepted(self.move(manager, 'M'))
        self.assert_accepted(self.actual(manager, now='start', start_roster_confirmed=True))
        with self.store.db() as db:
            from routine_maintenance import listing
            current = next(order for order in listing(db) if order['id'] == routine['id'])
        self.assertEqual(current['version'], routine['version'])
        self.assertEqual(current['stages'][0]['status'], 'Programada')

    def test_resuming_after_pause_requires_explicit_impediment_resolution_no_silent_stall(self):
        self.f.seed([self.f.task()])
        client = self.f.login('manager')
        self.assert_accepted(self.actual(client, now='start', start_roster_confirmed=True,
                                         confirmed_physical_entry=True, entry_previous_id=None))
        started = self.record()['actual_start']
        self.at('08:15')
        self.assert_accepted(self.actual(client, pct=30, paused=True,
            pause_reason='Aguardando peça ou material', block_kind='Aguardando peça ou material',
            block_scope='total', block_note='Peça indisponível',
            pause_exit_id=self.position()['id'], confirmed_exit=True))
        self.assertTrue(self.record()['block'])
        self.assertFalse(self.position().get('box'))
        self.at('08:30')
        before = self.f.business_state()
        payload = dict(paused=False, keep_impediment=True, start_roster_confirmed=True,
                       confirmed_physical_entry=True, entry_previous_id=self.position()['id'])
        code, body = self.actual(client, **payload)
        self.assertEqual(code, 422, body)
        self.assertEqual(body['code'], 'IMPEDIMENT_PENDING')
        self.assertEqual(self.f.business_state(), before)
        with patch('agenda_optimizer.compact', side_effect=AssertionError('Execution must not reprogram')):
            self.assert_accepted(self.actual(client, **payload, close_impediment=True))
        resumed = self.record()
        self.assertEqual(resumed['actual_start'], started)
        self.assertEqual(resumed['pct'], 30)
        self.assertFalse(resumed.get('paused', False))
        self.assertFalse(resumed.get('block'))
        self.assertTrue(resumed['pause_history'][0].get('end'))
        self.assertEqual(self.position()['box'], 'M')


    def test_removing_catalogue_predecessor_releases_wait_and_actual_without_replanning(self):
        predecessor = self.f.task('4')
        task = self.f.task('5', deps=[predecessor['id']])
        self.f.seed([predecessor, task])
        self.future_reservation()
        baseline, agenda = self.baseline(), self.agenda_state()
        self.edit_catalogue(task, deps=[])
        client = self.f.login('manager')
        with self.store.db() as db:
            database_id = self.store.identity(db)
        self.assert_accepted(self.f.request(client, 'reform-queue', dict(
            action='enqueue', fleet='A', activity=task['id'], box='M', version=0,
            confirmed=True, database_id=database_id, request_id='current-catalogue-stage-5')))
        state = self.assert_accepted(self.f.request(client, 'state'))
        waiting = next(item for item in state['box_admission']['M']['operational'] if item['planned_id']==task['id'])
        self.assertTrue(waiting['can_enter'], waiting)
        self.assertNotIn(task['id'], state['operation_blockers'])
        self.assert_accepted(self.move(client, 'M', entry_activity=task['id']))
        self.assert_accepted(self.actual(client, task['id'], now='start', start_roster_confirmed=True))
        self.assertEqual(self.baseline(), baseline)
        self.assertEqual(self.agenda_state(), agenda)

    def test_new_catalogue_dependency_controls_entry_start_and_technical_exception(self):
        predecessor, task = self.f.task('4'), self.f.task('5')
        self.f.seed([predecessor, task])
        baseline = self.baseline()
        self.edit_catalogue(task, deps=[predecessor['id']],
                            dependency_rules={predecessor['id']: dict(type='II', lag=15)})
        client = self.f.login('manager')
        state = self.assert_accepted(self.f.request(client, 'state'))
        blocker = state['operation_blockers'][task['id']]
        self.assertEqual((blocker['dependency'], blocker['type'], blocker['lag']), (predecessor['id'], 'II', 15))
        before = self.f.business_state()
        for code, body in (
            self.move(client, 'M', entry_activity=task['id']),
            self.actual(client, task['id'], now='start', start_roster_confirmed=True,
                        confirmed_physical_entry=True, entry_previous_id=None)):
            self.assertEqual(code, 422, body)
            self.assertEqual(body['code'], 'DEPENDENCY_PENDING')
        self.assertEqual(self.f.business_state(), before)

        grant = self.assert_accepted(self.f.request(self.f.admin, 'actual', dict(
            id=task['id'], version=0, exception_action='independent',
            exception_dependencies=[predecessor['id']], exception_reason='Vínculo avaliado pela equipe técnica')))
        self.assertEqual(grant['exception']['dependencies'], {predecessor['id']: ['II', 15]})
        state = self.assert_accepted(self.f.request(client, 'state'))
        self.assertEqual(state['actual'][task['id']]['precedence_exception_status']['active'], True)
        self.assertNotIn(task['id'], state['operation_blockers'])
        self.assert_accepted(self.move(client, 'M', entry_activity=task['id']))
        self.assert_accepted(self.actual(client, task['id'], status='Em andamento', now='start',
                                         start_roster_confirmed=True))
        record = self.record(task['id'])
        self.assertEqual(record['precedence_exception']['used_at'], record['actual_start'])
        self.assertEqual(self.baseline(), baseline)

    def test_progress_and_completion_keep_already_recorded_start_after_dependency_change(self):
        predecessor, task = self.f.task('4'), self.f.task('5')
        self.f.seed([predecessor, task])
        baseline = self.baseline()
        client = self.f.login('manager')
        self.assert_accepted(self.move(client, 'M', entry_activity=task['id']))
        self.assert_accepted(self.actual(client, task['id'], now='start', start_roster_confirmed=True))
        start = self.record(task['id'])['actual_start']
        self.edit_catalogue(task, deps=[predecessor['id']])
        state = self.assert_accepted(self.f.request(client, 'state'))
        self.assertNotIn(task['id'], state['operation_blockers'])
        self.at('08:25')
        self.assert_accepted(self.actual(client, task['id'], pct=45))
        self.at('08:40')
        self.assert_accepted(self.actual(client, task['id'], status='Encerrada', pct=100, now='end'))
        self.assertEqual(self.record(task['id'])['actual_start'], start)
        self.assertEqual(self.baseline(), baseline)

    def test_resuming_checks_catalogue_at_return_time_and_keeps_original_start(self):
        predecessor, task = self.f.task('4', resource=''), self.f.task('5')
        self.f.seed([predecessor, task], {predecessor['id']: dict(
            status='Em andamento', pct=30, actual_start='2026-11-30T07:30', actual_end='', people=['P'])})
        client = self.f.login('manager')
        self.assert_accepted(self.move(client, 'M', entry_activity=task['id']))
        self.assert_accepted(self.actual(client, task['id'], now='start', start_roster_confirmed=True))
        start = self.record(task['id'])['actual_start']
        self.at('08:15')
        self.assert_accepted(self.actual(client, task['id'], pct=30, paused=True,
                                         pause_reason='Aguardando peça ou material'))
        self.edit_catalogue(task, deps=[predecessor['id']])
        code, body = self.actual(client, task['id'], paused=False, start_roster_confirmed=True)
        self.assertEqual((code, body['code']), (422, 'DEPENDENCY_PENDING'))
        self.at('08:20')
        self.assert_accepted(self.actual(client, predecessor['id'], status='Encerrada',
                                         people=['P'], pct=100, now='end'))
        self.at('08:25')
        self.assert_accepted(self.actual(client, task['id'], paused=False, start_roster_confirmed=True))
        self.assertEqual(self.record(task['id'])['actual_start'], start)
        self.assertFalse(self.record(task['id']).get('paused'))

    def test_historical_correction_preserves_a_started_successors_current_protected_link(self):
        predecessor, task = self.f.task('4'), self.f.task('5')
        self.f.seed([predecessor, task], {predecessor['id']: dict(
            status='Encerrada', pct=100, actual_start='2026-11-30T07:30',
            actual_end='2026-11-30T07:45', people=['P'])})
        self.edit_catalogue(task, deps=[predecessor['id']])
        self.assert_accepted(self.f.request(self.f.admin, 'actual', dict(
            id=task['id'], version=0, exception_action='protect',
            exception_dependencies=[predecessor['id']], exception_reason='Dependência técnica obrigatória')))
        client = self.f.login('manager')
        self.assert_accepted(self.move(client, 'M', entry_activity=task['id']))
        self.assert_accepted(self.actual(client, task['id'], status='Em andamento', now='start',
                                         start_roster_confirmed=True))
        self.at('08:30')
        before = self.f.business_state()
        code, body = self.actual(self.f.admin, predecessor['id'], people=['P'],
                                 actual_end='2026-11-30T08:15', correction_reason='Correção conferida de data real')
        self.assertEqual(code, 422, body)
        self.assertEqual(body['code'], 'DEPENDENCY_PENDING')
        self.assertIn('invalidaria uma dependência obrigatória protegida de A|5', body['error'])
        self.assertEqual(self.f.business_state(), before)


    def test_withdrawing_a_new_reservation_preserves_an_existing_attendance_suspension(self):
        self.f.seed([self.f.task()])
        admin = self.f.admin
        client = self.f.login('manager')
        self.assert_accepted(self.agenda(admin, 'agenda_suspend',
            reason='Atendimento suspenso para avaliação técnica', remove_box=False))
        suspended = self.agenda_state()['withdrawn']['A']
        reference = self.baseline()
        date = '2027-03-15'
        preview = self.assert_accepted(self.agenda(admin, 'agenda_preview', date=date))
        self.assert_accepted(self.agenda(admin, 'agenda_save', date=date, preview_token=preview['preview_token']))
        self.assertTrue(self.agenda_state()['entries'].get('A'))
        self.assert_accepted(self.agenda(admin, 'agenda_withdraw', reason='Cancelar somente a janela reservada'))
        self.assertFalse(self.agenda_state()['entries'].get('A'))
        self.assertEqual(self.agenda_state()['withdrawn']['A'], suspended)
        before = self.f.business_state()
        for entry in (self.move(client, 'M'),
                      self.move(admin, 'M', entry_exception_reason='Tentativa de entrada excepcional')):
            code, body = entry
            self.assertEqual((code, body['code']), (422, 'ATTENDANCE_SUSPENDED'))
        self.assertEqual(self.f.business_state(), before)
        self.assert_accepted(self.agenda(client, 'agenda_reactivate', confirmed=True))
        self.assert_accepted(self.move(client, 'M'))
        self.assertEqual(self.baseline(), reference)


if __name__ == '__main__':
    unittest.main()
