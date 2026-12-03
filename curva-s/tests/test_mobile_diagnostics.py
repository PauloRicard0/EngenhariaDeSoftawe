import json, socket, subprocess, sys, tempfile, time, unittest
from pathlib import Path
import mobile_diagnostics as md
import network_diagnostics as nd
from Configurar_PCM_OneDrive import generate_tls
from support import real_clock_only
ROOT=Path(__file__).resolve().parents[1]

class MobileTests(unittest.TestCase):
    def test_scoped_history_and_no_payload(self):
        with tempfile.TemporaryDirectory() as t:
            db=Path(t)/'test.sqlite3'; log=md.ConnectionLog(db)
            try:
                log.record('server_started'); since=time.time()
                log.record('tcp_accepted','10.0.0.2'); log.record('tls_failed','10.0.0.2'); log.record('http_response','10.0.0.3',200)
                rows,oldest,newest,errors,starts=md.events(db,since,'10.0.0.2')
                self.assertEqual([r['kind'] for r in rows],['tcp_accepted','tls_failed']); self.assertFalse(errors); self.assertTrue(starts[0]<=since)
                self.assertTrue(all(set(r)<= {'time','kind','ip','code'} for r in rows))
                c=dict(db=str(db),mode='direct',origin='https://10.0.0.1:8081',bind='10.0.0.1',port=8081)
                result=md.report(c,'10.0.0.2',since,'24','10.0.1.2')
                self.assertIn('fora da sub-rede',result); self.assertIn('TCP chegou',result); self.assertNotIn('10.0.0.3',result)
            finally:log.close()
    def test_no_evidence_and_iis(self):
        self.assertIn('Não há evidência suficiente',md.classify([], 'direct', False))
        self.assertIn('não prova bloqueio',md.classify([], 'direct', True))
        self.assertIn('terminam no IIS',md.classify([], 'iis', True))
    def test_policy_readonly(self):
        with tempfile.TemporaryDirectory() as t:
            db=Path(t)/'test.sqlite3'; self.assertIn('Sem lista',md.policy_info(db,'10.0.0.2')); self.assertFalse((Path(t)/'logs').exists())
            (Path(t)/'logs').mkdir(); pol=Path(t)/'logs'/'security-policy.json'; pol.write_text(json.dumps({'allowed_networks':['10.0.0.0/24']}))
            self.assertIn('IP incluído',md.policy_info(db,'10.0.0.2')); self.assertIn('NÃO incluído',md.policy_info(db,'10.0.1.2'))
    @real_clock_only()
    def test_actual_tcp_tls_and_http(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t); db=p/'test.sqlite3'; cert,key=generate_tls(p/'certs','127.0.0.1',2)
            with socket.socket() as s:s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
            origin=f'https://127.0.0.1:{port}'
            proc=subprocess.Popen([sys.executable,str(ROOT/'app.py'),'serve','--db',str(db),'--bind','127.0.0.1','--port',str(port),'--tls-cert',str(cert),'--tls-key',str(key)],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                ctx,pin=nd.pin_context(cert)
                for _ in range(60):
                    try: nd.request(origin,'/healthz',ctx,pin); break
                    except OSError:
                        if proc.poll() is not None:self.fail('Servidor encerrou')
                        time.sleep(.2)
                else:self.fail('Servidor não respondeu')
                since=time.time()
                with socket.create_connection(('127.0.0.1',port)) as raw:
                    raw.sendall(b'GET / HTTP/1.0\r\n\r\n'); raw.settimeout(2)
                    try:raw.recv(100)
                    except OSError:pass
                nd.request(origin,'/healthz',ctx,pin)
                for _ in range(30):
                    rows,*_=md.events(db,since,'127.0.0.1'); kinds={r['kind'] for r in rows}
                    if {'tcp_accepted','tls_failed','tls_ok','http_response'}<=kinds:break
                    time.sleep(.1)
                self.assertTrue({'tcp_accepted','tls_failed','tls_ok','http_response'}<=kinds,kinds)
                self.assertTrue(any(r.get('code')==200 for r in rows))
            finally:
                proc.terminate()
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
if __name__=='__main__': unittest.main()
