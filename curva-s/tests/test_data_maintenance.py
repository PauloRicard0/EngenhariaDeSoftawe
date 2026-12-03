import http.cookiejar
import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener

import data_maintenance
from app import Store
from test_curva import Quiet


class DataMaintenance(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.store = Store(self.root / 'oficina.sqlite3')
        self.db = self.store.path
        self.old = 'backups/oficina-automatico-2026-11-22.sqlite3'
        self.latest = 'backups/oficina-automatico-2026-11-24.sqlite3'
        self.rotated = 'logs/pcm.log.1'
        self.protected = [self.latest, 'backups/copia-manual.sqlite3', 'logs/pcm.log',
                          'backups/antes-padronizar-nomes-20261123-120000-abcdef.sqlite3']
        for folder in ('backups', 'logs'):
            (self.root / folder).mkdir()
        for key in (self.old, *self.protected, self.rotated):
            (self.root / key).write_bytes(key.encode())

    def test_removes_selected_files_only_and_rejects_stale_previews(self):
        inventory, _ = data_maintenance.scan(self.db)
        self.assertGreater(inventory['areas']['database'], 0)
        protected = {item['id'] for item in inventory['entries'] if item['protected']}
        self.assertEqual(protected, set(self.protected))
        for key in [*self.protected, 'backups/../oficina.sqlite3', '/etc/hosts']:
            with self.subTest(key=key), self.assertRaises(data_maintenance.StaleReview):
                data_maintenance.review(self.db, [key])
        preview, _ = data_maintenance.review(self.db, [self.old, self.rotated])
        (self.root / self.rotated).write_bytes(b'Log rotacionado depois da revisao')
        with self.assertRaises(data_maintenance.StaleReview):
            data_maintenance.clean(self.db, [self.old, self.rotated], preview['review'])
        self.assertTrue((self.root / self.old).exists())
        preview, _ = data_maintenance.review(self.db, [self.old, self.rotated])
        result = data_maintenance.clean(self.db, [self.rotated, self.old], preview['review'])
        self.assertEqual(result['size'], preview['size'])
        self.assertEqual(result['failed'], [])
        self.assertFalse((self.root / self.old).exists())
        self.assertFalse((self.root / self.rotated).exists())
        self.assertTrue(self.db.exists())
        self.assertTrue(all((self.root / key).exists() for key in self.protected))

    def test_ignores_directory_links(self):
        logs = self.root / 'logs'
        original = logs.rename(self.root / 'outros-logs')
        try:
            logs.symlink_to(original, target_is_directory=True)
        except OSError as error:
            self.skipTest(str(error))
        inventory, _ = data_maintenance.scan(self.db)
        self.assertEqual(inventory['areas']['logs'], 0)
        with self.assertRaises(data_maintenance.StaleReview):
            data_maintenance.review(self.db, [self.rotated])
        self.assertTrue((original / 'pcm.log.1').exists())

    def test_http_requires_admin_and_confirmation_then_audits_cleanup(self):
        self.store.user('admin', 'admin-pcm-tests-2026', 'administrador')
        self.store.user('planner', 'planner-pcm-tests-2026', 'planejador')
        server = ThreadingHTTPServer(('127.0.0.1', 0), Quiet)
        server.store, server.secure = self.store, False
        server.login_lock, server.attempts = threading.Lock(), {}
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(server.server_close)
        self.addCleanup(worker.join)
        self.addCleanup(server.shutdown)

        def request(client, path, payload=None):
            body = json.dumps(payload).encode() if payload is not None else None
            target = Request(f'http://127.0.0.1:{server.server_port}/api/{path}', data=body,
                             headers={'Content-Type': 'application/json'})
            try:
                with client.open(target, timeout=5) as response:
                    return response.status, json.load(response)
            except HTTPError as error:
                with error:
                    return error.code, json.load(error)

        def login(user):
            client = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
            self.assertEqual(request(client, 'login', dict(user=user, password=f'{user}-pcm-tests-2026'))[0], 200)
            return client

        admin, planner = login('admin'), login('planner')
        self.assertEqual(request(build_opener(), 'data-maintenance')[0], 401)
        self.assertEqual(request(planner, 'data-maintenance')[0], 403)
        selected = dict(action='review', ids=[self.old, self.rotated])
        self.assertEqual(request(planner, 'data-maintenance', selected)[0], 403)
        self.assertEqual(request(admin, 'data-maintenance')[0], 200)
        code, preview = request(admin, 'data-maintenance', selected)
        self.assertEqual(code, 200, preview)
        cleanup = dict(action='clean', ids=selected['ids'], review=preview['review'])
        self.assertEqual(request(admin, 'data-maintenance', cleanup)[0], 422)
        self.assertTrue((self.root / self.old).exists())
        code, result = request(admin, 'data-maintenance', dict(cleanup, confirmed=True))
        self.assertEqual(code, 200, result)
        self.assertEqual({record['id'] for record in result['removed']}, set(selected['ids']))
        with self.store.db() as db:
            event = db.execute("SELECT actor,after_data FROM audit_event WHERE entity='Manutenção da base'").fetchone()
            self.assertEqual(event['actor'], 'admin')
            self.assertEqual(set(json.loads(event['after_data'])['arquivos']), set(selected['ids']))
            self.assertEqual(db.execute('PRAGMA quick_check').fetchone()[0], 'ok')
