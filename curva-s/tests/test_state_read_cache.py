"""Committed-state caching with real SQLite snapshots and authenticated HTTP reads."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
import http.client
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch

import agenda_adherence
import audit
from app import API
from fixtures import populate_fixture
from http_transport import BoundedServer
import planning
from state_read_cache import StateCache, install, key
from storage import Store, encode, now
from support import freeze_module

setUpModule, tearDownModule = freeze_module()


class Revisions(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Store(Path(folder.name) / 'cache.sqlite3')
        self.observed = datetime(2026, 11, 26, 17, tzinfo=timezone.utc)
        self.user = dict(name='synthetic', role='encarregado', permissions='["edit"]',
                         scope='', access='', display='Sintético', hash='never-in-cache')

    def current_key(self):
        with self.store.db() as db:
            return key(db, self.user, self.observed)

    def test_commit_invalidates_and_rollback_restores_the_previous_key(self):
        cache = StateCache()
        original = self.current_key()
        cache.put(original, {'state': 'before'})
        with self.store.db(True) as writer:
            writer.execute('UPDATE settings SET revision=revision+1')
            changed = key(writer, self.user, self.observed)
            self.assertNotEqual(changed, original)
            # A reader never observes the uncommitted revision, even in WAL mode.
            self.assertEqual(self.current_key(), original)
            self.assertEqual(cache.get(original), {'state': 'before'})
        self.assertEqual(self.current_key(), changed)
        self.assertIsNone(cache.get(changed))
        cache.put(changed, {'state': 'committed'})
        with self.assertRaisesRegex(RuntimeError, 'discarded'):
            with self.store.db(True) as writer:
                writer.execute('UPDATE settings SET revision=revision+1')
                self.assertNotEqual(key(writer, self.user, self.observed), changed)
                raise RuntimeError('discarded')
        self.assertEqual(self.current_key(), changed)
        self.assertEqual(cache.get(changed), {'state': 'committed'})

    def test_an_independent_connection_invalidates_without_mixing_read_snapshots(self):
        cache = StateCache()
        with self.store.db() as reader:
            original = key(reader, self.user, self.observed)
            with closing(sqlite3.connect(self.store.path, isolation_level=None)) as writer:
                audit.attach(writer, 'Synthetic external writer', now())
                writer.execute('BEGIN IMMEDIATE')
                writer.execute('UPDATE settings SET revision=revision+1')
                writer.commit()
            # The state built by this in-flight reader still belongs to its old key.
            self.assertEqual(key(reader, self.user, self.observed), original)
            self.assertEqual(reader.execute('SELECT revision FROM settings').fetchone()[0], 0)
            cache.put(original, {'settings_revision': 0})
        with self.store.db() as reader:
            changed = key(reader, self.user, self.observed)
            self.assertNotEqual(changed, original)
            self.assertEqual(reader.execute('SELECT revision FROM settings').fetchone()[0], 1)
            self.assertIsNone(cache.get(changed))

    def test_business_events_stored_only_in_audit_invalidate_immediately(self):
        original = self.current_key()
        with self.store.db(True) as writer:
            audit.record_event(writer, agenda_adherence.CAUSE_ENTITY, 'synthetic-commitment', 'Classificou',
                               None, encode({'motivo': 'Outro', 'detalhe': 'Teste'}))
        self.assertNotEqual(self.current_key(), original)
        with self.store.db() as reader:
            self.assertEqual(reader.execute('SELECT revision FROM settings').fetchone()[0], 0)
            self.assertEqual(agenda_adherence.classified(reader)['synthetic-commitment']['motivo'], 'Outro')

    def test_install_is_idempotent_and_preserves_a_committed_revision(self):
        with self.store.db(True) as writer:
            writer.execute('UPDATE settings SET revision=revision+1')
        original = self.current_key()
        with self.store.db(True) as writer:
            install(writer)
            install(writer)
        self.assertEqual(self.current_key(), original)
        with self.store.db(True) as writer:
            writer.execute('UPDATE settings SET revision=revision+1')
        self.assertNotEqual(self.current_key(), original)

    def test_different_database_identities_never_reuse_a_response(self):
        other = Store(self.store.path.with_name('other.sqlite3'))
        with other.db() as db:
            other_key = key(db, self.user, self.observed)
        current = self.current_key()
        self.assertNotEqual(current[0], other_key[0])
        self.assertEqual(current[1:], other_key[1:])
        cache = StateCache()
        cache.put(current, {'database_id': current[0]})
        self.assertIsNone(cache.get(other_key))
        with self.store.db(True) as writer:
            writer.execute("UPDATE database_identity SET value='synthetic-new-generation' WHERE id=1")
        self.assertIsNone(cache.get(self.current_key()))

    def test_account_name_role_permissions_pages_scope_and_display_are_in_the_key(self):
        variants = dict(name='other', role='gestor', permissions='[]',
                        scope='{"fleets":["CL-101"]}', access='{"pages":["curve"],"utilities":[]}',
                        display='Outro nome')
        original = self.current_key()
        with self.store.db() as db:
            for field, value in variants.items():
                with self.subTest(field=field):
                    self.assertNotEqual(key(db, {**self.user, field: value}, self.observed), original)
            self.assertEqual(key(db, {**self.user, 'hash': 'different-password-hash'}, self.observed), original)
        self.assertNotIn(self.user['hash'], repr(original))
        self.assertNotIn(self.user['name'], repr(original))

    def test_the_wall_time_bucket_changes_at_two_seconds(self):
        with self.store.db() as db:
            original = key(db, self.user, self.observed)
            self.assertEqual(key(db, self.user, self.observed + timedelta(seconds=1.999)), original)
            self.assertNotEqual(key(db, self.user, self.observed + timedelta(seconds=2)), original)


class Retention(unittest.TestCase):
    def test_monotonic_expiration_survives_a_reused_or_backward_wall_clock(self):
        clock = [100.0]
        cache = StateCache(clock=lambda: clock[0])
        # A clock correction can repeat the civil-time bucket; the same key must expire.
        cache.put(('same-wall-clock-bucket',), {'value': 1})
        clock[0] = 101.999
        self.assertEqual(cache.get(('same-wall-clock-bucket',)), {'value': 1})
        clock[0] = 102.0
        self.assertIsNone(cache.get(('same-wall-clock-bucket',)))
        self.assertEqual(cache.stats(), dict(hits=1, misses=1, entries=0, bytes=0, max_age_seconds=2))
        cache.put('unused', {'value': 2})
        clock[0] += 2
        self.assertEqual(cache.stats()['entries'], 0)
        self.assertEqual(cache.stats()['bytes'], 0)

    def test_put_and_get_isolate_all_mutable_json(self):
        cache = StateCache()
        original = {'tasks': [{'fleet': 'CL-101', 'people': ['Pessoa sintética']}], 'nullable': None}
        expected = json.loads(json.dumps(original))
        cache.put('account', original)
        original['tasks'][0]['people'].append('changed after put')
        first = cache.get('account')
        self.assertEqual(first, expected)
        first['tasks'][0]['people'].clear()
        first['tasks'].append({'fleet': 'not-visible'})
        self.assertEqual(cache.get('account'), expected)

    def test_entry_count_payload_size_and_lru_bound_memory(self):
        cache = StateCache(limit=2, max_bytes=64)
        cache.put('a', {'value': 1})
        cache.put('b', {'value': 2})
        self.assertEqual(cache.get('a'), {'value': 1})
        cache.put('c', {'value': 3})
        self.assertIsNone(cache.get('b'))
        self.assertEqual(cache.get('a'), {'value': 1})
        cache.put('oversized', {'value': 'x' * 65})
        self.assertIsNone(cache.get('oversized'))
        self.assertEqual(cache.stats()['entries'], 2)
        self.assertLessEqual(cache.stats()['bytes'], 128)


class HookedAPI(API):
    def log_message(self, *args):
        pass

    def read_state(self, *args, **kwargs):
        hook = getattr(self.server, 'before_state', None)
        if hook:
            self.server.before_state = None
            hook()
        return super().read_state(*args, **kwargs)


class HTTP(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Store(Path(folder.name) / 'http-cache.sqlite3')
        populate_fixture(self.store)
        self.store.user('admin', 'admin-pass-2026', 'administrador')
        self.server = BoundedServer(('127.0.0.1', 0), HookedAPI)
        self.server.store = self.store
        self.server.planning = planning.SimulationWorker(self.store)
        self.server.secure, self.server.public_origin = False, None
        self.server.login_lock, self.server.attempts = threading.Lock(), {}
        self.monotonic = [100.0]
        self.server.state_cache.clock = lambda: self.monotonic[0]
        thread = threading.Thread(target=self.server.serve_forever, kwargs={'poll_interval': .01}, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join, 3)
        self.addCleanup(self.server.shutdown)
        self.cookie = self.login('admin')

    def fetch(self, path, *, cookie=None, payload=None, headers=None):
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=15)
        sent = dict(headers or {})
        if cookie:
            sent['Cookie'] = cookie
        body = None if payload is None else json.dumps(payload).encode()
        if body is not None:
            sent['Content-Type'] = 'application/json'
        try:
            connection.request('GET' if payload is None else 'POST', path, body=body, headers=sent)
            response = connection.getresponse()
            data = response.read()
            return response.status, {k.lower(): v for k, v in response.getheaders()}, json.loads(data) if data else None
        finally:
            connection.close()

    def login(self, name):
        status, headers, _ = self.fetch('/api/login', payload={'user': name, 'password': f'{name}-pass-2026'})
        self.assertEqual(status, 200)
        return headers['set-cookie'].split(';')[0]

    def state(self, cookie=None, headers=None):
        status, returned_headers, data = self.fetch('/api/state', cookie=cookie or self.cookie, headers=headers)
        self.assertEqual(status, 200, data)
        return returned_headers, data

    def test_http_hit_etag_and_delta_skip_state_recomputation_and_report_stats(self):
        with patch.object(self.store, 'tasks', wraps=self.store.tasks) as tasks:
            headers, first = self.state()
            builds = tasks.call_count
            self.assertGreater(builds, 0)
            self.assertEqual(self.state()[1], first)
            status, conditional, data = self.fetch('/api/state', cookie=self.cookie,
                                                    headers={'If-None-Match': headers['etag']})
            self.assertEqual((status, data), (304, None))
            self.assertEqual(conditional['cache-control'], 'no-store')
            _, initial_delta = self.state(headers={'X-PCM-Delta': '1'})
            self.assertEqual(initial_delta['state'], first)
            _, delta = self.state(headers={'X-PCM-Delta': '1', 'X-PCM-State-Base': initial_delta['tag']})
            self.assertEqual(delta['changes'], {})
            self.assertEqual(delta['removed'], [])
            self.assertEqual(tasks.call_count, builds)
        status, _, report = self.fetch('/api/performance', cookie=self.cookie)
        self.assertEqual(status, 200)
        stats = report['state_cache']
        self.assertEqual((stats['hits'], stats['misses'], stats['entries'], stats['max_age_seconds']), (4, 1, 1, 2))
        self.assertGreater(stats['bytes'], 0)
        self.assertNotIn(self.cookie.split('=', 1)[1], json.dumps(report))
        self.assertNotIn('admin-pass-2026', json.dumps(report))

    def test_http_payload_expires_even_when_the_wall_clock_is_frozen(self):
        with patch.object(self.store, 'tasks', wraps=self.store.tasks) as tasks:
            self.state()
            builds = tasks.call_count
            self.monotonic[0] += 2
            self.state()
            self.assertGreater(tasks.call_count, builds)
        self.assertEqual(self.server.state_cache.stats()['misses'], 2)

    def test_different_accounts_receive_only_their_scoped_data(self):
        self.store.user('alpha', 'alpha-pass-2026', 'encarregado', scope=encode({'fleets': ['CL-101']}))
        self.store.user('beta', 'beta-pass-2026', 'encarregado', scope=encode({'groups': ['Transporte']}))
        alpha, beta = self.login('alpha'), self.login('beta')
        admin = self.state()[1]
        first = self.state(alpha)[1]
        second = self.state(beta)[1]
        self.assertEqual(len(admin['tasks']), 8)
        self.assertEqual({r['fleet'] for r in first['tasks']}, {'CL-101'})
        self.assertEqual({r['fleet'] for r in second['tasks']}, {'CM-305', 'RB-709'})
        self.assertEqual({r['fleet'] for r in first['baseline']['plan']['rows']}, {'CL-101'})
        self.assertEqual(first['user'], 'alpha')
        self.assertEqual(second['user'], 'beta')
        self.assertEqual(first['users'], [])
        self.assertEqual(second['users'], [])
        self.assertEqual(self.state(alpha)[1], first)
        self.assertEqual(self.server.state_cache.stats()['hits'], 1)

    def test_scope_pages_and_permissions_changed_after_dispatch_are_reloaded(self):
        self.store.user('limited', 'limited-pass-2026', 'encarregado')
        cookie = self.login('limited')
        self.assertEqual(len(self.state(cookie)[1]['tasks']), 8)

        def change_access():
            with self.store.db(True) as writer:
                writer.execute('UPDATE users SET scope=?,access=?,permissions=? WHERE name=?',
                               (encode({'fleets': ['CL-101']}), encode({'pages': ['curve'], 'utilities': []}),
                                '[]', 'limited'))

        self.server.before_state = change_access
        current = self.state(cookie)[1]
        self.assertEqual({r['fleet'] for r in current['tasks']}, {'CL-101'})
        self.assertEqual(current['pages'], ['curve'])
        self.assertEqual(current['utilities'], [])
        self.assertEqual(current['grants'], [])
        self.assertNotIn('shift_events', current)
        self.assertEqual(self.server.state_cache.stats()['hits'], 0)

    def test_session_revoked_between_dispatch_and_cached_read_is_refused(self):
        self.state()
        before = self.server.state_cache.stats()

        def revoke():
            with self.store.db(True) as writer:
                writer.execute('DELETE FROM session WHERE name=?', ('admin',))

        self.server.before_state = revoke
        status, _, body = self.fetch('/api/state', cookie=self.cookie)
        self.assertEqual(status, 401)
        self.assertNotIn('tasks', body)
        self.assertEqual(self.server.state_cache.stats(), before)

    def test_password_change_required_after_dispatch_blocks_a_cached_payload(self):
        self.state()

        def require_password():
            with self.store.db(True) as writer:
                writer.execute('UPDATE account_policy SET must_change=1 WHERE name=?', ('admin',))

        self.server.before_state = require_password
        status, _, body = self.fetch('/api/state', cookie=self.cookie)
        self.assertEqual(status, 403)
        self.assertTrue(body['must_change'])
        self.assertNotIn('tasks', body)
        self.assertEqual(self.server.state_cache.stats()['hits'], 0)

    def test_classifying_a_commitment_invalidates_an_already_cached_state(self):
        with self.store.db(True) as writer:
            baseline, _ = self.store.baselines(writer)
            row = baseline['plan']['rows'][0]
            audit.record_event(writer, 'Reserva operacional', row['fleet'], 'Criou', None,
                               encode({'rows': [row], 'updated_at': now()}))
        previous = self.state()[1]
        self.assertEqual(len(previous['agenda_commitments']), 1)
        self.assertNotEqual(previous['agenda_commitments'][0]['source'], 'classificada')
        status, _, body = self.fetch('/api/routine', cookie=self.cookie,
                                     payload={'action': 'agenda_cause', 'id': row['id'],
                                              'cause': 'Outro', 'note': 'Causa sintética verificada'})
        self.assertEqual(status, 200, body)
        current = self.state()[1]
        self.assertEqual(current['agenda_commitments'][0]['source'], 'classificada')
        self.assertEqual(current['agenda_commitments'][0]['note'], 'Causa sintética verificada')
        self.assertEqual(self.server.state_cache.stats()['hits'], 0)


if __name__ == '__main__':
    unittest.main()
