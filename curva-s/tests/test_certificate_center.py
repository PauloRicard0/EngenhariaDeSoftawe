import json, os, socket, ssl, tempfile, threading, unittest
from pathlib import Path
from unittest.mock import patch
import certificate_center as center
import corporate_setup as setup
import pcm_install
from Configurar_PCM_OneDrive import generate_tls

class CertificateCenterTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        env=patch.dict(os.environ,{'LOCALAPPDATA':str(self.root)}); env.start(); self.addCleanup(env.stop)
        self.ip='192.168.3.63'
        self.cert,self.key=generate_tls(center.lifecycle.generated_base(),self.ip,365)
        self.c=dict(mode='direct',approved_by_it=True,origin='https://'+self.ip+':8081',bind=self.ip,port=8081,db=str(self.root/'db.sqlite3'),replica=str(self.root/'replica'),tls_cert=str(self.cert),tls_key=str(self.key),tls_managed=True)
        self.cfg=self.root/'corporate.json'; self.cfg.write_text(json.dumps(self.c))
    def test_report_san_and_pair(self):
        i=center.configured_info(self.c); self.assertTrue(i['host_matches']); self.assertTrue(i['pair_ok']); self.assertTrue(i['self_issued']); self.assertIn(self.ip,i['san']); self.assertIn('ainda não testada',center.report(self.c)); self.assertFalse(center.configured_info({**self.c,'origin':'https://192.168.3.64:8081'})['host_matches'])
    def test_export_only_public_and_no_overwrite(self):
        dst=self.root/'public.cer'; combined=self.root/'combined.pem'; combined.write_bytes(self.cert.read_bytes()+self.key.read_bytes()); center.export_public({**self.c,'tls_cert':str(combined)},dst); self.assertEqual(dst.read_bytes(),self.cert.read_bytes()); self.assertNotIn(b'PRIVATE KEY',dst.read_bytes()); self.assertRaises(FileExistsError,center.export_public,self.c,dst)
    def test_http_iis_modes(self):
        self.assertRaises(ValueError,center.probe,{'mode':'http'}); c={**self.c,'mode':'iis','origin':'https://pcm.example.org'}; self.assertEqual(center.configured_info(c)['status'],'external'); self.assertRaises(ValueError,center.export_public,c,self.root/'x'); self.assertEqual(center.endpoint(c),('pcm.example.org',443))
    def test_generate_preserves_config_and_original(self):
        old=self.cert.read_bytes()
        with patch.object(setup,'detect_ips',return_value=[self.ip]): new=center.replace(self.cfg,'generate',days=90)
        self.assertNotEqual(new['tls_cert'],str(self.cert)); self.assertEqual(self.cert.read_bytes(),old); current=json.loads(self.cfg.read_text()); self.assertEqual(current['db'],self.c['db']); self.assertTrue(center.lifecycle.managed_pair(current)); self.assertEqual(current['origin'],self.c['origin'])
    def test_import_and_mismatch(self):
        cert,key=generate_tls(self.root/'external',self.ip,90)
        before=self.cfg.read_bytes()
        self.assertRaises(ValueError,center.replace,self.cfg,'import',cert=cert,key=self.key); self.assertEqual(self.cfg.read_bytes(),before)
        new=center.replace(self.cfg,'import',cert=cert,key=key); self.assertFalse(new['tls_managed']); self.assertEqual(Path(new['tls_cert']).read_bytes(),cert.read_bytes()); self.assertFalse(center.lifecycle.managed_pair(json.loads(self.cfg.read_text())))
    def test_active_server_blocks_changes(self):
        before=self.cfg.read_bytes()
        with patch.object(pcm_install,'locked_db',return_value=True): self.assertRaises(ValueError,center.replace,self.cfg,'generate')
        self.assertEqual(self.cfg.read_bytes(),before)
    def test_renew(self):
        with patch.object(setup,'detect_ips',return_value=[self.ip]): new=center.replace(self.cfg,'renew')
        self.assertNotEqual(new['tls_cert'],str(self.cert)); self.assertTrue(self.cert.exists()); self.assertTrue(center.lifecycle.managed_pair(json.loads(self.cfg.read_text())))
    def test_real_handshake_untrusted_and_trusted(self):
        cert,key=generate_tls(self.root/'loopback','127.0.0.1',90)
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(cert,key)
        with socket.socket() as listener:
            listener.bind(('127.0.0.1',0)); listener.listen(); listener.settimeout(5)
            c={'mode':'iis','origin':f'https://127.0.0.1:{listener.getsockname()[1]}'}
            def serve():
                for _ in range(2):
                    s,_=listener.accept()
                    try:
                        with s,ctx.wrap_socket(s,server_side=True): pass
                    except ssl.SSLError: pass
            th=threading.Thread(target=serve,daemon=True); th.start()
            self.assertEqual(center.probe(c)['status'],'untrusted')
            trusted=ssl.create_default_context(cafile=str(cert))
            with patch.object(ssl,'create_default_context',return_value=trusted): result=center.probe(c)
            self.assertEqual(result['status'],'trusted_local'); self.assertIn('fingerprint',result); th.join(5); self.assertFalse(th.is_alive())

if __name__=='__main__': unittest.main()
