import socket, ssl, subprocess, sys, tempfile, time, unittest
from pathlib import Path
import network_diagnostics as nd
from Configurar_PCM_OneDrive import generate_tls
from support import real_clock_only
ROOT=Path(__file__).resolve().parents[1]

class DiagnosticsTests(unittest.TestCase):
    def test_inventory_and_endpoint(self):
        files=nd.inspect_assets(ROOT)
        self.assertIn('app.js',files); self.assertIn('security.js',files); self.assertIn('boot.js',files)
        self.assertTrue(all((ROOT/'static'/name).is_file() for name in files))
        self.assertEqual(nd.endpoint('http://10.99.0.22').hostname,'10.99.0.22')
        self.assertRaises(ValueError,nd.endpoint,'http://8.8.8.8')
        self.assertRaises(ValueError,nd.endpoint,'https://user:secret@localhost')
    @real_clock_only()
    def test_real_https_assets(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder); cert,key=generate_tls(p/'certs','127.0.0.1',2)
            with socket.socket() as s:s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
            origin=f'https://127.0.0.1:{port}'
            proc=subprocess.Popen([sys.executable,str(ROOT/'app.py'),'serve','--db',str(p/'test.sqlite3'),'--bind','127.0.0.1','--port',str(port),'--tls-cert',str(cert),'--tls-key',str(key)],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                ctx,pin=nd.pin_context(cert)
                for _ in range(60):
                    try: nd.request(origin,'/healthz',ctx,pin); break
                    except OSError:
                        if proc.poll() is not None:self.fail('Servidor encerrou')
                        time.sleep(.2)
                else:self.fail('Servidor não respondeu')
                rows=nd.probe_origin(origin,nd.inspect_assets(ROOT),ROOT,'Direct',cert=cert)
                failures=[r for r in rows if r['status']=='ERRO' and r['test']!='Confiança TLS do Python/SO']
                self.assertFalse(failures,failures)
                self.assertTrue(any(r['test']=='Confiança TLS do Python/SO' and r['status']=='ERRO' for r in rows))
                self.assertTrue(any(r['test']=='app.js (gzip)' and r['status']=='OK' for r in rows))
                self.assertRaises(ValueError,nd.asset_probe,origin,'app.js',b'wrong',ctx,pin)
                self.assertRaises(ValueError,nd.asset_probe,origin,'missing.js',None,ctx,pin)
                other,_=generate_tls(p/'other','127.0.0.1',2)
                wrong,wrongpin=nd.pin_context(other)
                self.assertRaises(ssl.SSLError,nd.request,origin,'/healthz',wrong,wrongpin)
            finally:
                proc.terminate()
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
    def test_missing_config_read_only(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg=Path(folder)/'corporate.json'
            rows=nd.diagnose(ROOT,cfg)
            self.assertFalse(cfg.exists());self.assertTrue(any(r['test']=='Configuração' and r['status']=='ERRO' for r in rows))
if __name__=='__main__':unittest.main()
