"""Selected reform activity, explicit arrival and real crew through authenticated HTTP.

These cases use a future baseline and an empty independent weekly agenda, as in
the reported first-entry flow. All databases and users are temporary.
"""
from copy import deepcopy
import http.cookiejar
from http.server import ThreadingHTTPServer
import json
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener

from app import task_data
import planning
from recovery_check import content_hashes
from storage import encode
from support import freeze_module
from test_curva import Quiet
import test_routine_maintenance as fixtures


setUpModule, tearDownModule = freeze_module('2026-11-30 11:00:00')


class EntryWorkflowHTTP(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Routine()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.store, self.path = self.fixture.store, self.fixture.path
        self.config = deepcopy(self.fixture.config)
        self.config['operational_agenda'] = {'enabled': True, 'entries': {}}
        self.config['operational_policy'] = {
            'first_entry': True, 'combined_entry': True, 'reservation_minutes': 30,
        }
        self.store.user('admin', 'admin-pass-2026', 'administrador')
        self.store.user('manager', 'manager-pass-2026', 'gestor', permissions=['edit'])
        self.store.user('viewer', 'viewer-pass-2026', 'gestor')
        with self.store.db(True) as db:
            db.execute('UPDATE settings SET data=?', (encode(self.config),))
            db.execute('UPDATE users SET scope=?,access=? WHERE name=?', (
                encode(dict(fleets=['A'], groups=[], classes=[])),
                encode(dict(pages=['actions'], utilities=[])), 'manager'))
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Quiet)
        self.server.store = self.store
        self.server.planning = planning.SimulationWorker(self.store)
        self.server.secure = False
        self.server.login_lock, self.server.attempts = threading.Lock(), {}
        worker = threading.Thread(target=self.server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(worker.join)
        self.addCleanup(self.server.shutdown)
        self.admin = self.login('admin')

    def request(self, client, route, payload=None):
        host, port = self.server.server_address
        request = Request(f'http://{host}:{port}/api/{route}',
            data=None if payload is None else json.dumps(payload).encode(),
            headers={'Content-Type': 'application/json'})
        try:
            with client.open(request, timeout=10) as response:
                return response.status, json.load(response)
        except HTTPError as error:
            with error:
                return error.code, json.load(error)

    def login(self, name):
        client = build_opener(ProxyHandler({}), HTTPCookieProcessor(http.cookiejar.CookieJar()))
        code, body = self.request(client, 'login', dict(user=name, password=name+'-pass-2026'))
        self.assertEqual(code, 200, body)
        return client

    def task(self, stage='1', *, fleet='A', resource='Principal', deps=()):
        return task_data(dict(fleet=fleet, stage=stage, equipment='Trator '+fleet,
            group='Máquinas', sector='Mecânica', resource=resource,
            required_box='M' if resource else '', os='1001', backlog=2, duration=2,
            crew=1, deps=list(deps), **{'class': 'Trator'}))

    def seed(self, tasks, reports=None):
        rows = [dict(t, box='M' if t['resource'] else '', people=['P'], team='T',
                     start='2027-03-12T07:30', end='2027-03-12T09:30',
                     slots=[dict(start='2027-03-12T07:30', end='2027-03-12T09:30',
                                 weight=t['backlog'], minutes=120)]) for t in tasks]
        with self.store.db(True) as db:
            for task in tasks:
                db.execute('INSERT INTO activity VALUES(?,?,?,?)',
                    (task['id'], task['fleet'], task['stage'], encode(task)))
            for key, report in (reports or {}).items():
                db.execute('INSERT INTO actual VALUES(?,?,?)', (key, 1, encode(report)))
            planning.add_plan_version(db, dict(rows=rows, stays=[],
                calendar=self.config['calendar'], resources=self.config['resources']),
                'Fixture', '2026-11-27T12:00:00Z')

    def business_state(self):
        hashes = content_hashes(self.path)
        return {table: hashes[table] for table in (
            'actual', 'baseline', 'location', 'physical_fact', 'entry_reservation',
            'audit_event', 'settings')}

    def location(self, key='A|1', people=None, client=None, **extra):
        return self.request(client or self.admin, 'location', dict(
            fleet=key.split('|')[0], box='M', previous_id=None, confirmed_entry=True,
            entry_activity=key, entry_people=['Q'] if people is None else people, **extra))

    def start(self, key='A|1', client=None, **extra):
        return self.request(client or self.admin, 'actual', dict(
            id=key, version=0, status='Em andamento', pct=0, now='start',
            people=['Q'], start_roster_confirmed=True, **extra))

    def accepted(self, result):
        code, body = result
        self.assertEqual(code, 200, body)
        return body

    def test_entry_after_nonphysical_preparation_then_start_preserves_baseline(self):
        prep = self.task('0', resource='')
        stage = self.task('1', deps=[prep['id']])
        report = dict(status='Encerrada', pct=100, actual_start='2026-11-30T07:30',
                      actual_end='2026-11-30T07:45', people=['P'])
        self.seed([prep, stage], {prep['id']: report})
        before = self.business_state()
        code, blocked = self.start()
        self.assertEqual(code, 422, blocked)
        self.assertEqual(self.business_state(), before)
        arrived = self.accepted(self.location())
        self.assertEqual(arrived['staff_people'], ['Q'])
        with self.store.db() as db:
            self.assertNotIn('A|1', self.store.actual(db), 'Entry alone must not start productive work')
            hold = db.execute('SELECT activity,people FROM entry_reservation').fetchone()
            self.assertEqual((hold['activity'], json.loads(hold['people'])), ('A|1', ['Q']))
        self.accepted(self.start())
        with self.store.db() as db:
            actual = self.store.actual(db)['A|1']
            self.assertEqual(actual['people'], ['Q'])
            self.assertEqual(actual['start_confirmation']['planned'], ['P'])
            self.assertEqual(actual['start_confirmation']['reserved'], ['Q'])
            self.assertEqual(db.execute('SELECT COUNT(*) FROM location').fetchone()[0], 1)
        self.assertEqual(self.business_state()['baseline'], before['baseline'])

    def test_editor_selected_independent_stage_and_crew_determine_reservation(self):
        self.seed([self.task('1'), self.task('2')])
        before = self.business_state()['baseline']
        self.accepted(self.location('A|2'))
        with self.store.db() as db:
            hold = db.execute('SELECT activity,people FROM entry_reservation').fetchone()
            self.assertEqual((hold['activity'], json.loads(hold['people'])), ('A|2', ['Q']))
        self.accepted(self.start('A|2'))
        self.assertEqual(self.business_state()['baseline'], before)

    def test_combined_start_uses_selected_stage_and_real_crew_atomically(self):
        self.seed([self.task('1'), self.task('2')])
        before = self.business_state()['baseline']
        self.accepted(self.start('A|2', confirmed_physical_entry=True, entry_previous_id=None))
        with self.store.db() as db:
            actual = self.store.actual(db)
            self.assertNotIn('A|1', actual)
            self.assertEqual(actual['A|2']['people'], ['Q'])
            self.assertEqual(db.execute('SELECT COUNT(*) FROM location').fetchone()[0], 1)
            self.assertEqual(db.execute('SELECT box FROM location').fetchone()[0], 'M')
        self.assertEqual(self.business_state()['baseline'], before)

    def test_combined_entry_rejects_missing_false_confirmation_and_stale_position(self):
        self.seed([self.task()])
        cases = ({}, {'confirmed_physical_entry': False, 'entry_previous_id': None},
                 {'confirmed_physical_entry': True},
                 {'confirmed_physical_entry': True, 'entry_previous_id': 900})
        for extra in cases:
            with self.subTest(extra=extra):
                before = self.business_state()
                code, body = self.start(**extra)
                self.assertIn(code, (409, 422), body)
                self.assertEqual(self.business_state(), before)

    def test_pending_dependency_cannot_be_bypassed_by_selected_stage_or_combined_entry(self):
        self.seed([self.task('0', resource=''), self.task('1', deps=['A|0'])])
        before = self.business_state()
        for command in (lambda: self.location(), lambda: self.start(
                confirmed_physical_entry=True, entry_previous_id=None)):
            code, body = command()
            self.assertEqual(code, 422, body)
            self.assertEqual(self.business_state(), before)

    def test_selected_crew_is_not_silently_substituted_when_unqualified_or_busy(self):
        self.seed([self.task(), self.task('0', fleet='B', resource='')], {
            'B|0': dict(status='Em andamento', pct=5, actual_start='2026-11-30T07:30',
                        people=['Q'])})
        for people in (['R'], ['Q']):
            with self.subTest(people=people):
                before = self.business_state()
                code, body = self.location(people=people)
                self.assertEqual(code, 422, body)
                self.assertEqual(self.business_state(), before)

    def test_box_capacity_remains_mandatory_for_combined_entry(self):
        self.seed([self.task(), self.task(fleet='B')])
        with self.store.db(True) as db:
            from physical_occupancy import record_reform
            record_reform(db, 'B', 'Fixture', '2026-11-30T07:45:00-03:00', 'M')
        before = self.business_state()
        code, body = self.start(confirmed_physical_entry=True, entry_previous_id=None)
        self.assertEqual(code, 422, body)
        self.assertEqual(self.business_state(), before)

    def test_scoped_manager_can_confirm_normal_entry_from_actions_page(self):
        self.seed([self.task()])
        manager = self.login('manager')
        self.accepted(self.location(client=manager))
        self.accepted(self.start(client=manager))
        with self.store.db() as db:
            self.assertEqual(self.store.actual(db)['A|1']['author'], 'manager')

    def test_manager_scope_and_viewer_permissions_cannot_be_bypassed(self):
        self.seed([self.task(fleet='B')])
        manager, viewer = self.login('manager'), self.login('viewer')
        for client in (manager, viewer):
            before = self.business_state()
            code, body = self.location('B|1', client=client)
            self.assertEqual(code, 403, body)
            self.assertEqual(self.business_state(), before)

    def test_manager_without_approval_cannot_authorize_exception(self):
        self.seed([self.task('0', resource=''), self.task('1', deps=['A|0'])])
        manager = self.login('manager')
        before = self.business_state()
        code, body = self.location(client=manager, entry_exception_reason='Verificação pelo gestor')
        self.assertEqual(code, 403, body)
        self.assertEqual(self.business_state(), before)

    def test_specific_entry_approval_records_arrival_but_cannot_release_dependency(self):
        self.seed([self.task('0', resource=''), self.task('1', deps=['A|0'])])
        with self.store.db(True) as db:
            db.execute('UPDATE users SET permissions=? WHERE name=?',
                       (encode(['edit', 'entry_approve']), 'manager'))
        manager = self.login('manager')
        reason = 'Frota recebida para inspeção física; execução aguarda liberação técnica'
        self.accepted(self.location(client=manager, entry_exception_reason=reason))
        with self.store.db() as db:
            self.assertNotIn('A|1', self.store.actual(db))
            event = db.execute("SELECT actor,after_data FROM audit_event WHERE entity='Entrada excepcional'").fetchone()
            self.assertEqual(event['actor'], 'manager')
            self.assertEqual(json.loads(event['after_data'])['reason'], reason)
        before = self.business_state()
        code, body = self.start(client=manager)
        self.assertEqual(code, 422, body)
        self.assertEqual(self.business_state(), before)

    def test_exception_approval_does_not_override_capacity_or_scope(self):
        self.seed([self.task(), self.task(fleet='B')])
        with self.store.db(True) as db:
            db.execute('UPDATE users SET permissions=? WHERE name=?',
                       (encode(['edit', 'entry_approve']), 'manager'))
            from physical_occupancy import record_reform
            record_reform(db, 'B', 'Fixture', '2026-11-30T07:45:00-03:00', 'M')
        manager = self.login('manager')
        for key, expected in (('A|1', 422), ('B|1', 403)):
            with self.subTest(key=key):
                before = self.business_state()
                code, body = self.location(key, client=manager,
                    entry_exception_reason='Recepção autorizada pelo gestor')
                self.assertEqual(code, expected, body)
                self.assertEqual(self.business_state(), before)

    def test_selected_activity_cannot_reference_another_fleet_unknown_or_archived_stage(self):
        archived = self.task('2')
        archived['archived'] = True
        self.seed([self.task(), self.task(fleet='B'), archived])
        manager = self.login('manager')
        for key in ('B|1', 'A|missing', 'A|2'):
            with self.subTest(key=key):
                before = self.business_state()
                code, body = self.request(manager, 'location', dict(
                    fleet='A', box='M', previous_id=None, confirmed_entry=True,
                    entry_activity=key, entry_people=['Q']))
                self.assertEqual(code, 422, body)
                self.assertEqual(self.business_state(), before)

    def test_empty_selected_crew_requires_exception_and_never_starts_or_reserves_work(self):
        self.seed([self.task()])
        with self.store.db(True) as db:
            db.execute('UPDATE users SET permissions=? WHERE name=?',
                       (encode(['edit', 'entry_approve']), 'manager'))
        manager = self.login('manager')
        before = self.business_state()
        code, body = self.location(people=[], client=manager)
        self.assertEqual(code, 422, body)
        self.assertEqual(self.business_state(), before)
        entered = self.accepted(self.location(people=[], client=manager,
            entry_exception_reason='Recebimento físico; equipe será definida antes da execução'))
        self.assertEqual(entered['staff_people'], [])
        with self.store.db() as db:
            self.assertNotIn('A|1', self.store.actual(db))
            self.assertEqual(db.execute('SELECT COUNT(*) FROM entry_reservation').fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT box FROM location').fetchone()[0], 'M')


if __name__ == '__main__':
    unittest.main()
