"""Real HTTP and diagnostics checks without the frozen-clock dependency."""
import json, socket, subprocess, sys, tempfile, time, unittest
from pathlib import Path
import network_diagnostics as nd
import qrcode
ROOT=Path(__file__).resolve().parents[1]

class Connect(unittest.TestCase):
    def test_http_origin_scope(self):
        for host in ('127.0.0.1','10.1.2.3','172.28.134.60','192.168.1.2'):
            self.assertEqual(nd.endpoint('http://'+host).hostname,host)
        for url in ('http://8.8.8.8','http://example.org','http://user:pass@10.1.2.3','http://10.1.2.3/path'):
            with self.assertRaises(ValueError):nd.endpoint(url)
    def test_qr_offline(self):
        qr=qrcode.QRCode(border=4);qr.add_data('http://172.28.134.60:8081/mobile-check');qr.make(fit=True)
        m=qr.get_matrix();self.assertEqual(len(m),len(m[0]));self.assertFalse(any(m[0]));self.assertTrue(any(any(r) for r in m))
    def test_actual_http(self):
        # Actual private bind when available; otherwise local loopback.
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
            try:s.connect(('192.0.2.1',9));host=s.getsockname()[0]
            except OSError:host='127.0.0.1'
        from hosting_manager import private_ipv4
        try:private_ipv4(host)
        except ValueError:host='127.0.0.1'
        with tempfile.TemporaryDirectory() as t:
            with socket.socket() as s:s.bind((host,0));port=s.getsockname()[1]
            origin=f'http://{host}:{port}'
            args=[sys.executable,str(ROOT/'app.py'),'serve','--db',str(Path(t)/'test.sqlite3'),'--bind',host,'--port',str(port)]
            if host!='127.0.0.1':args+=['--lan-http','--environment','teste']
            proc=subprocess.Popen(args,cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                for _ in range(80):
                    try: status,_,_,body=nd.request(origin,'/healthz');break
                    except OSError:
                        if proc.poll() is not None:self.fail('Servidor encerrou')
                        time.sleep(.15)
                else:self.fail('Servidor não respondeu')
                self.assertEqual(status,200);self.assertTrue(json.loads(body)['ok'])
                rows=nd.probe_origin(origin,['index.html','mobile-check.html','mobile-check.css','mobile-check.js','mobile-module.js'],ROOT,'Teste')
                self.assertFalse([r for r in rows if r['status']=='ERRO'],rows)
                status,_,_,body=nd.request(origin,'/api/state');self.assertEqual(status,401)
                status,_,_,body=nd.request(origin,'/mobile-check');self.assertEqual(status,200);self.assertIn(b'Mobile Check',body)
            finally:
                proc.terminate()
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
if __name__=='__main__':unittest.main()
