"""Cabeçalhos de segurança: presentes em páginas, scripts, API e erros; HSTS só quando pedido e com HTTPS."""
import http.client
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import planning
from app import API, CONTENT_SECURITY_POLICY, SECURITY_HEADERS, Store


class Quiet(API):
    def log_message(self, *args):
        pass


class Headers(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'h.sqlite3')
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Quiet)
        self.server.store = self.store
        self.server.planning, self.server.secure = planning.SimulationWorker(self.store), False
        self.server.login_lock, self.server.attempts = threading.Lock(), {}
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()
        self.tmp.cleanup()

    def get(self, path):
        host, port = self.server.server_address
        connection = http.client.HTTPConnection(host, port, timeout=10)
        try:
            connection.request('GET', path)
            response = connection.getresponse()
            response.read()
            return response.status, {name.lower(): value for name, value in response.getheaders()}
        finally:
            connection.close()

    def test_every_kind_of_response_carries_the_common_headers(self):
        for path, status in [('/', 200), ('/app.js', 200), ('/style.css', 200), ('/api/session', 200), ('/api/state', 401), ('/api/nao-existe', 404),
                             ('/nao-existe.js', 404), ('/healthz', 200)]:
            with self.subTest(path=path):
                found, headers = self.get(path)
                self.assertEqual(found, status)
                for name, value in SECURITY_HEADERS:
                    self.assertEqual(headers.get(name.lower()), value, name)

    def test_the_common_headers_refuse_what_the_system_does_not_use(self):
        values = dict(SECURITY_HEADERS)
        self.assertEqual(values['X-Frame-Options'], 'DENY')
        self.assertEqual(values['Cross-Origin-Opener-Policy'], 'same-origin')
        self.assertEqual(values['Cross-Origin-Resource-Policy'], 'same-origin')
        for feature in ('camera', 'microphone', 'geolocation', 'payment', 'usb'):
            self.assertIn(feature + '=()', values['Permissions-Policy'])
        # O modo TV usa tela cheia: ela não pode ser recusada.
        self.assertNotIn('fullscreen', values['Permissions-Policy'])

    def test_pages_and_scripts_get_the_content_security_policy(self):
        for path in ('/', '/app.js', '/style.css'):
            with self.subTest(path=path):
                self.assertEqual(self.get(path)[1].get('content-security-policy'), CONTENT_SECURITY_POLICY)
        directives = {part.split()[0]: part.split()[1:] for part in CONTENT_SECURITY_POLICY.split('; ')}
        self.assertEqual(directives['default-src'], ["'self'"])
        self.assertEqual(directives['img-src'], ["'self'", 'data:'])
        self.assertEqual(directives['base-uri'], ["'none'"])
        self.assertEqual(directives['form-action'], ["'self'"])
        self.assertEqual(directives['frame-ancestors'], ["'none'"])
        self.assertEqual(directives['object-src'], ["'none'"])
        # Script só do próprio servidor: nada de inline, eval nem de outro endereço.
        self.assertNotIn('script-src', directives)
        self.assertNotIn("'unsafe-inline'", directives['default-src'])
        self.assertNotIn("'unsafe-eval'", CONTENT_SECURITY_POLICY)

    def test_hsts_is_off_unless_asked_for_and_only_over_https(self):
        header = 'strict-transport-security'
        with patch.dict('os.environ', {'PCM_HSTS_MAX_AGE': '31536000'}):
            self.assertNotIn(header, self.get('/')[1], 'sem HTTPS o HSTS prenderia o navegador a um endereço que não responde')
            self.server.public_origin = 'https://pcm.exemplo'
            self.assertEqual(self.get('/')[1][header], 'max-age=31536000')
            self.assertEqual(self.get('/api/session')[1][header], 'max-age=31536000')
        for value in ('', '0', 'abc', '-5', '1.5'):
            with self.subTest(value=value), patch.dict('os.environ', {'PCM_HSTS_MAX_AGE': value}):
                self.assertNotIn(header, self.get('/')[1])
        self.server.public_origin = None
        self.server.tls_enabled = True
        with patch.dict('os.environ', {'PCM_HSTS_MAX_AGE': '600'}):
            self.assertEqual(self.get('/')[1][header], 'max-age=600')


if __name__ == '__main__':
    unittest.main()
