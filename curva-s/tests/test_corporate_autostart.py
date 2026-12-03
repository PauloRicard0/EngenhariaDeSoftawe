import json, socket, ssl, tempfile, threading, unittest
from pathlib import Path
from unittest.mock import patch
from http.server import HTTPServer,BaseHTTPRequestHandler
import corporate_autostart as auto
import corporate_server as server
import storage, onedrive_support as od
from support import real_clock_only

class AutoTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.root=Path(self.tmp.name)
        self.db=self.root/'local'/'oficina.sqlite3'; self.db.parent.mkdir(); storage.Store(self.db)
        self.replica=self.root/'OneDrive - Empresa'/'backup'; self.replica.mkdir(parents=True)
        with socket.socket() as s: s.bind(('127.0.0.1',0)); self.port=s.getsockname()[1]
        self.raw=dict(approved_by_it=True,mode='iis',origin='https://pcm.example',port=self.port,db=str(self.db),replica=str(self.replica))
        self.cfg=self.root/'corporate.json'; self.save()
    def save(self): self.cfg.write_text(json.dumps(self.raw))
    def prepare(self,**kw): return auto.prepare(self.cfg,output=lambda *_:None,**kw)
    def test_valid_no_rewrite_or_copy(self):
        before=self.cfg.read_bytes(); digest=od.digest(self.db); c=self.prepare(); self.assertEqual(c['db'],str(self.db)); self.assertEqual(before,self.cfg.read_bytes()); self.assertEqual(digest,od.digest(self.db))
    def test_refuse_no_approval(self):
        self.raw['approved_by_it']=False; self.save(); self.assertRaises(ValueError,self.prepare)
    def test_missing_db_no_creation(self):
        self.raw['db']=str(self.root/'missing.sqlite3'); self.save(); self.assertRaises(ValueError,self.prepare); self.assertFalse(Path(self.raw['db']).exists())
    def test_migration_confirmation_and_preservation(self):
        source=self.replica.parent/'oficina.sqlite3'; storage.Store(source); self.raw['db']=str(source); self.save(); digest=od.digest(source)
        dest=self.root/'new'/'oficina.sqlite3'
        with patch.object(od,'local_database_default',return_value=dest):
            self.assertRaises(ValueError,self.prepare); self.assertFalse(dest.exists()); self.prepare(migrate=True)
        self.assertEqual(od.digest(source),digest); self.assertEqual(json.loads(self.cfg.read_text())['db'],str(dest)); self.assertEqual(self.prepare()['db'],str(dest))
    def test_refuse_overwrite(self):
        source=self.replica.parent/'oficina.sqlite3'; storage.Store(source); self.raw['db']=str(source); self.save(); digest=od.digest(self.db)
        with patch.object(od,'local_database_default',return_value=self.db): self.assertRaises(ValueError,self.prepare,migrate=True)
        self.assertEqual(od.digest(self.db),digest)
    def test_busy_port(self):
        with socket.socket() as s:
            s.bind(('127.0.0.1',self.port)); s.listen(); self.assertRaises(ValueError,self.prepare)

class HealthTests(unittest.TestCase):
    @real_clock_only()
    def test_exact_local_pem_and_wrong_hostname(self):
        from Configurar_PCM_OneDrive import generate_tls
        with tempfile.TemporaryDirectory() as t:
            cert,key=generate_tls(Path(t),'127.0.0.1',1)
            class Handler(BaseHTTPRequestHandler):
                def do_GET(self):
                    self.send_response(200); self.end_headers(); self.wfile.write(b'{"ok":true}')
                def log_message(self,*a): pass
            http=HTTPServer(('127.0.0.1',0),Handler); ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(cert,key); http.socket=ctx.wrap_socket(http.socket,server_side=True)
            thread=threading.Thread(target=http.serve_forever,daemon=True); thread.start()
            try:
                c=dict(mode='direct',origin=f'https://127.0.0.1:{http.server_port}',tls_cert=str(cert))
                ok,msg=server.health_status(c); self.assertTrue(ok,msg); self.assertIn('PEM',msg)
                c['origin']=f'https://localhost:{http.server_port}'; self.assertFalse(server.health_status(c)[0])
                c['origin']=f'https://127.0.0.1:{http.server_port}'; other,_=generate_tls(Path(t),'127.0.0.1',1); c['tls_cert']=str(other); self.assertFalse(server.health_status(c)[0])
            finally: http.shutdown(); http.server_close(); thread.join()
if __name__=='__main__':unittest.main()

class BootstrapTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/'OneDrive - Empresa'/'curva-s'; self.root.mkdir(parents=True)
        self.db=self.root/'dados'/'oficina.sqlite3'; self.db.parent.mkdir(); storage.Store(self.db)
        self.dest=Path(self.tmp.name)/'local'/'dados'/'oficina.sqlite3'
        self.cfg=self.root/'corporate.json'; self.ip='192.168.3.63'
        # emulate available private interface; avoid real socket bind on test host
        self.stack=__import__('contextlib').ExitStack(); self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(auto.setup,'detect_ips',return_value=[self.ip]))
        self.stack.enter_context(patch.object(od,'local_database_default',return_value=self.dest))
        self.stack.enter_context(patch('socket.socket'))
    def test_fresh_setup(self):
        digest=od.digest(self.db); c=auto.bootstrap_local(self.cfg,output=lambda *_:None)
        self.assertTrue(c['approved_by_it']); self.assertEqual(c['db'],str(self.dest)); self.assertEqual(od.digest(self.db),digest)
        self.assertFalse(auto.setup.synced_path(c['tls_key'])); self.assertTrue(Path(c['tls_key']).is_file()); self.assertEqual(c['origin'],'https://192.168.3.63:8081')
        self.assertEqual(auto.prepare(self.cfg,output=lambda *_:None)['db'],str(self.dest))
    def test_existing_local_not_overwritten(self):
        self.dest.parent.mkdir(parents=True); storage.Store(self.dest); before=od.digest(self.dest)
        self.assertRaises(ValueError,auto.bootstrap_local,self.cfg); self.assertEqual(before,od.digest(self.dest)); self.assertFalse(self.cfg.exists())
    def test_does_not_replace_iis(self):
        self.cfg.write_text(json.dumps({'mode':'iis','approved_by_it':True})); before=self.cfg.read_bytes(); self.assertRaises(ValueError,auto.bootstrap_local,self.cfg); self.assertEqual(before,self.cfg.read_bytes())
    def test_ambiguous_ip(self):
        with patch.object(auto.setup,'detect_ips',return_value=['192.168.3.63','10.0.0.1']): self.assertRaises(ValueError,auto.bootstrap_local,self.cfg)
        self.assertFalse(self.dest.exists())
