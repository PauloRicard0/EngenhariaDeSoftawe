"""Compressão gzip das respostas da API: negociação, corpo idêntico, ETag, tamanho mínimo e respostas com cookie."""
import gzip
import http.client
import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

import planning
from app import API, Store
from fixtures import populate_fixture
from http_compression import MIN_SIZE, accepts_gzip, compress, compressible
from support import freeze_module

setUpModule, tearDownModule = freeze_module()


class Quiet(API):
    def log_message(self, *args):
        pass


class Negotiation(unittest.TestCase):
    def test_accept_encoding(self):
        for header, expected in [('gzip', True), ('GZIP', True), ('br, gzip;q=1.0', True), ('gzip;q=0.5', True), ('*', True),
                                 ('gzip;q=0', False), ('*;q=0', False), ('identity', False), ('', False), (None, False),
                                 ('gzip;q=abc', False), ('gzip;q=0, *', False), ('deflate, br', False)]:
            with self.subTest(header=header):
                self.assertIs(accepts_gzip(header), expected)

    def test_only_large_responses_without_cookie_are_compressible(self):
        big, small = b'x' * MIN_SIZE, b'x' * (MIN_SIZE - 1)
        self.assertTrue(compressible(big))
        self.assertFalse(compressible(small))
        self.assertFalse(compressible(big, 'sessao=abc; HttpOnly'))

    def test_the_output_is_deterministic_and_reversible(self):
        body = json.dumps({'a': list(range(500))}).encode()
        self.assertEqual(compress(body), compress(body))
        self.assertEqual(gzip.decompress(compress(body)), body)


class Endpoint(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'test.sqlite3')
        populate_fixture(self.store)
        self.store.user('admin', 'admin-pass-2026', 'administrador')
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Quiet)
        self.server.store = self.store
        self.server.planning, self.server.secure = planning.SimulationWorker(self.store), False
        self.server.login_lock, self.server.attempts = threading.Lock(), {}
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        status, headers, _ = self.fetch('/api/login', 'POST', {'user': 'admin', 'password': 'admin-pass-2026'})
        self.assertEqual(status, 200)
        self.cookie = headers['set-cookie'].split(';')[0]

    def tearDown(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()
        self.tmp.cleanup()

    def fetch(self, path, method='GET', payload=None, **headers):
        """Sem Accept-Encoding por padrão: o http.client não o envia sozinho, e cada teste escolhe o seu."""
        host, port = self.server.server_address
        connection = http.client.HTTPConnection(host, port, timeout=15)
        sent = {k.replace('_', '-'): v for k, v in headers.items()}
        if getattr(self, 'cookie', None):
            sent['Cookie'] = self.cookie
        body = None if payload is None else json.dumps(payload).encode()
        if body is not None:
            sent['Content-Type'] = 'application/json'
        try:
            connection.request(method, path, body, sent)
            response = connection.getresponse()
            return response.status, {k.lower(): v for k, v in response.getheaders()}, response.read()
        finally:
            connection.close()

    def test_the_state_is_compressed_for_clients_that_accept_it_and_is_identical(self):
        status, plain_headers, plain = self.fetch('/api/state')
        self.assertEqual(status, 200)
        self.assertGreater(len(plain), MIN_SIZE)
        self.assertNotIn('content-encoding', plain_headers)
        self.assertEqual(plain_headers['vary'], 'Accept-Encoding')

        status, headers, packed = self.fetch('/api/state', Accept_Encoding='gzip, deflate, br')
        self.assertEqual(status, 200)
        self.assertEqual(headers['content-encoding'], 'gzip')
        self.assertEqual(headers['vary'], 'Accept-Encoding')
        self.assertEqual(int(headers['content-length']), len(packed))
        self.assertLess(len(packed), len(plain) / 4)
        self.assertEqual(headers['content-type'], 'application/json; charset=utf-8')
        self.assertEqual(headers['cache-control'], 'no-store')
        self.assertEqual(json.loads(gzip.decompress(packed)), json.loads(plain))

    def test_a_refused_or_absent_encoding_gets_the_plain_body(self):
        for header in ('identity', 'gzip;q=0', 'br'):
            with self.subTest(header=header):
                _, headers, body = self.fetch('/api/state', Accept_Encoding=header)
                self.assertNotIn('content-encoding', headers)
                self.assertEqual(int(headers['content-length']), len(body))
                json.loads(body)

    def test_the_etag_names_the_body_and_the_encoding(self):
        _, plain_headers, _ = self.fetch('/api/state')
        _, headers, _ = self.fetch('/api/state', Accept_Encoding='gzip')
        self.assertTrue(headers['etag'].endswith('-gzip"'))
        self.assertFalse(plain_headers['etag'].endswith('-gzip"'))
        self.assertEqual(headers['etag'].removesuffix('-gzip"'), plain_headers['etag'].removesuffix('"'))

        status, answer, body = self.fetch('/api/state', Accept_Encoding='gzip', If_None_Match=headers['etag'])
        self.assertEqual((status, body), (304, b''))
        self.assertEqual(answer['etag'], headers['etag'])
        self.assertEqual(answer['vary'], 'Accept-Encoding')
        self.assertNotIn('content-encoding', answer)

        status, answer, body = self.fetch('/api/state', If_None_Match=plain_headers['etag'])
        self.assertEqual((status, body != b''), (304, False))

        # O ETag de uma codificação não vale para a outra: o cliente recebe o corpo inteiro e não um 304 enganoso.
        status, _, body = self.fetch('/api/state', Accept_Encoding='gzip', If_None_Match=plain_headers['etag'])
        self.assertEqual(status, 200)
        self.assertTrue(body)

    def test_a_changed_state_is_not_a_304(self):
        _, headers, _ = self.fetch('/api/state', Accept_Encoding='gzip')
        with self.store.db(True, actor='Teste') as db:
            config, _ = self.store.config(db)
            config['targets'] = dict(config.get('targets', {}), stale_hours=config.get('targets', {}).get('stale_hours', 24) + 1)
            db.execute('UPDATE settings SET data=?, revision=revision+1', (json.dumps(config),))
        status, _, _ = self.fetch('/api/state', Accept_Encoding='gzip', If_None_Match=headers['etag'])
        self.assertEqual(status, 200)

    def test_small_responses_and_responses_with_cookie_are_not_compressed(self):
        status, headers, body = self.fetch('/api/session', Accept_Encoding='gzip')
        self.assertEqual(status, 200)
        self.assertLess(len(body), MIN_SIZE)
        self.assertNotIn('content-encoding', headers)
        self.assertNotIn('vary', headers)

        self.cookie = None
        status, headers, body = self.fetch('/api/login', 'POST', {'user': 'admin', 'password': 'admin-pass-2026'},
                                           Accept_Encoding='gzip')
        self.assertEqual(status, 200)
        self.assertIn('set-cookie', headers)
        self.assertNotIn('content-encoding', headers)
        json.loads(body)


if __name__ == '__main__':
    unittest.main()
