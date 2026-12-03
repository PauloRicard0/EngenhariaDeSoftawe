import argparse
import tempfile
import unittest
from datetime import date
from email.message import Message
from http.server import BaseHTTPRequestHandler
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock, patch

from app import API
from backup_schedule import daily_backup
from deployment import PROXY_IP_HEADER, https_origin, request_client_ip
from storage import Store


class RequestDisconnectTests(unittest.TestCase):
    def make_handler(self, error):
        handler = API.__new__(API)
        handler.command = 'POST'
        handler.path = '/api/config?detail=private'
        handler.route = Mock(side_effect=error)
        handler.send_data = Mock()
        return handler

    def test_disconnected_request_does_not_attempt_another_response(self):
        with patch.object(BaseHTTPRequestHandler, 'handle', API.handle_request):
            for error in (ConnectionAbortedError(10053, 'Conexão anulada'), BrokenPipeError(), ConnectionResetError()):
                with self.subTest(error=type(error).__name__):
                    handler = self.make_handler(error)
                    with self.assertLogs('pcm.http', level='INFO') as logs:
                        handler.handle()
                    handler.route.assert_called_once()
                    handler.send_data.assert_not_called()
                    self.assertTrue(handler.close_connection)
                    self.assertEqual(len(logs.records), 1)
                    self.assertIn('POST /api/config', logs.output[0])
                    self.assertNotIn('private', logs.output[0])

    def test_original_failure_is_logged_if_connection_drops_during_500(self):
        error = RuntimeError('Falha inicial')
        handler = self.make_handler(error)
        handler.send_data.side_effect = ConnectionAbortedError(10053, 'Conexão anulada')
        with patch.object(BaseHTTPRequestHandler, 'handle', API.handle_request):
            with self.assertLogs('pcm.http', level='INFO') as logs:
                handler.handle()
        handler.send_data.assert_called_once_with({'error':'Não foi possível concluir a operação.'}, 500)
        self.assertIs(logs.records[0].exc_info[1], error)
        self.assertIn('POST /api/config', logs.output[0])
        self.assertIn('Conexão encerrada', logs.output[1])
        self.assertTrue(handler.close_connection)

    def test_truncated_json_is_rejected_even_if_the_partial_body_parses(self):
        handler = API.__new__(API)
        handler.command = 'POST'
        handler.path = '/api/config'
        handler.headers = Message()
        handler.headers['Content-Type'] = 'application/json'
        handler.headers['Content-Length'] = '12'
        handler.server = Mock(store=Mock(), secure=False)
        handler.client_address = ('127.0.0.1', 12345)
        handler.rfile = BytesIO(b'{}')
        handler.send_data = Mock()
        handler.handle_request()
        handler.send_data.assert_called_once_with({'error':'Os dados chegaram incompletos. Tente novamente.'}, 422)
        handler.server.store.db.assert_not_called()


class DeploymentTests(unittest.TestCase):
    def test_normalizes_only_https_origins(self):
        self.assertEqual(https_origin('HTTPS://PCM.empresa.example:443/'), 'https://pcm.empresa.example')
        self.assertEqual(https_origin('https://[2001:0DB8:0::1]:8443'), 'https://[2001:db8::1]:8443')
        for invalid in (
            'pcm.empresa.example', 'http://pcm.empresa.example', 'https://pcm.empresa.example/pcm',
            'https://user@pcm.empresa.example', 'https://pcm.empresa.example?x=1',
            'https://pcm.empresa.example#', 'https://pcm.empresa.example:0', 'https://pcm.empresa.example:65536',
            'https://pcm.empresa.example ', 'https://pcm.empresa.example:', 'https://[::1]extra',
        ):
            with self.subTest(invalid=invalid), self.assertRaises(argparse.ArgumentTypeError):
                https_origin(invalid)

    def test_consumes_only_a_single_address_from_the_local_proxy(self):
        local = '127.0.0.1'
        headers = Message()
        headers['X-Forwarded-For'] = '192.0.2.22'
        self.assertEqual(request_client_ip(local, headers, True), local)
        headers[PROXY_IP_HEADER] = '::ffff:192.0.2.21'
        self.assertEqual(request_client_ip(local, headers, True), '192.0.2.21')
        self.assertEqual(request_client_ip(local, headers, False), local)
        self.assertEqual(request_client_ip('192.0.2.1', headers, True), '192.0.2.1')
        headers[PROXY_IP_HEADER] = '192.0.2.22'
        self.assertEqual(request_client_ip(local, headers, True), local)
        for invalid in ('192.0.2.21, 192.0.2.22', '192.0.2.21:1234', 'fe80::1%eth0', 'not an IP'):
            del headers[PROXY_IP_HEADER]
            headers[PROXY_IP_HEADER] = invalid
            with self.subTest(invalid=invalid):
                self.assertEqual(request_client_ip(local, headers, True), local)

    def test_local_backup_is_kept_if_the_replica_cannot_be_resolved(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            replica = root / 'replica'
            store = Store(root / 'oficina.sqlite3')
            resolve = Path.resolve

            def offline(path, *args, **kwargs):
                if path == replica:
                    raise OSError('Replica indisponível')
                return resolve(path, *args, **kwargs)

            day = date(2026, 11, 19)
            with patch.object(Path, 'resolve', offline), self.assertLogs(level='INFO') as records:
                with self.assertRaises(OSError):
                    daily_backup(store, day, replica=replica)
            self.assertTrue((root / 'backups' / 'oficina-automatico-2026-11-19.sqlite3').is_file())
            self.assertEqual(records.output, ['INFO:root:Cópia diária (local) criada: oficina-automatico-2026-11-19.sqlite3'])

            with self.assertLogs(level='INFO') as records:
                daily_backup(store, day, replica=replica)
            self.assertTrue((replica / 'oficina-automatico-2026-11-19.sqlite3').is_file())
            self.assertEqual(records.output, ['INFO:root:Cópia diária (réplica) criada: oficina-automatico-2026-11-19.sqlite3'])
