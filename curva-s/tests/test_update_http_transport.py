"""Real loopback HTTP verification, without production database or third-party dependencies."""
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from update_center import verify_endpoints

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_GET(self):
        paths={'/':('text/html',b'<html>PCM</html>'),'/app.js':('application/javascript',b'export {}'),'/api/session':('application/json',b'{"user":null}')}
        kind,body=paths.get(self.path,('text/plain',b'not found'))
        self.send_response(200 if self.path in paths else 404); self.send_header('Content-Type',kind); self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body)

class Transport(unittest.TestCase):
    def test_direct_http_and_iis(self):
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        worker=threading.Thread(target=server.serve_forever,daemon=True); worker.start()
        try:
            port=server.server_port
            for mode,origin in [('http',f'http://127.0.0.1:{port}'),('iis','https://pcm.example')]:
                self.assertIn('respondendo',verify_endpoints(dict(mode=mode,origin=origin,port=port)))
            with self.assertRaisesRegex(ValueError,'Origem HTTP inválida'):
                verify_endpoints(dict(mode='http',origin='https://127.0.0.1',port=port))
        finally:
            server.shutdown();server.server_close();worker.join()
