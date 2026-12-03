import datetime as dt, json, os, socket, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from unittest.mock import patch
import certificate_lifecycle as life
import corporate_server as server
import corporate_setup as setup
from Configurar_PCM_OneDrive import generate_tls
import storage

class CertificateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.base=self.root/'PCM-Maity'/'certificados_teste'
        self.p=patch.dict(os.environ,{'LOCALAPPDATA':str(self.root)}); self.p.start(); self.addCleanup(self.p.stop)
        self.ip='192.168.3.63'; self.cert,self.key=generate_tls(self.base,self.ip,1)
        self.c=dict(mode='direct',approved_by_it=True,origin='https://'+self.ip+':8081',bind=self.ip,port=8081,db=str(self.root/'db.sqlite3'),replica=str(self.root/'replica'),tls_cert=str(self.cert),tls_key=str(self.key))
        self.cfg=self.root/'corporate.json'; self.cfg.write_text(json.dumps(self.c))
    def test_365_and_thresholds(self):
        cert,key=generate_tls(self.base,self.ip,365)
        c={**self.c,'tls_cert':str(cert),'tls_key':str(key)}; info=life.certificate_info(c)
        self.assertGreaterEqual(info['days_remaining'],364); self.assertFalse(life.needs_renewal(c)); end=dt.datetime.fromisoformat(info['expires_at'])
        for d in (30,15,7,1):
            x=life.certificate_info(c,end-dt.timedelta(days=d)); self.assertEqual(x['warning_days'],d); self.assertTrue(life.needs_renewal(c,end-dt.timedelta(days=d)))
        self.assertEqual(life.certificate_info(c,end)['status'],'expired'); self.assertTrue(life.needs_renewal(c,end))
    def test_legacy_and_protection(self):
        (self.cert.parent/'pcm-generated.json').unlink(); self.assertTrue(life.managed_pair(self.c)); self.assertFalse(life.managed_pair({**self.c,'tls_managed':False})); self.assertFalse(life.managed_pair({**self.c,'tls_managed':True})); self.assertEqual(life.certificate_info({'mode':'iis'})['status'],'external')
        cert,key=generate_tls(self.root/'certificados_corporativos',self.ip,1)
        external={**self.c,'tls_cert':str(cert),'tls_key':str(key)}; self.assertFalse(life.needs_renewal(external)); self.assertRaises(ValueError,life.prepare_rotation,external)
    def test_renew_and_commit(self):
        before=self.cert.read_bytes(); key_before=self.key.read_bytes()
        with patch.object(setup,'detect_ips',return_value=[self.ip]): new=life.prepare_rotation(self.c)
        self.assertNotEqual(new['tls_cert'],self.c['tls_cert']); self.assertEqual(self.cert.read_bytes(),before); self.assertEqual(self.key.read_bytes(),key_before); self.assertTrue(life.managed_pair(new)); self.assertFalse(life.needs_renewal(new)); life.commit_rotation(self.cfg,self.c,new)
        self.assertEqual(json.loads(self.cfg.read_text())['db'],self.c['db']); self.assertEqual(json.loads(self.cfg.read_text())['tls_cert'],new['tls_cert']); self.assertTrue(list((self.base.parent/'config_backups').glob('*.json')))
    def test_wrong_ip_and_concurrent_edit(self):
        with patch.object(setup,'detect_ips',return_value=['192.168.3.64']): self.assertRaises(ValueError,life.prepare_rotation,self.c)
        with patch.object(setup,'detect_ips',return_value=[self.ip]): new=life.prepare_rotation(self.c)
        self.cfg.write_text(json.dumps({**self.c,'port':8082})); self.assertRaises(ValueError,life.commit_rotation,self.cfg,self.c,new); self.assertEqual(json.loads(self.cfg.read_text())['port'],8082)
    def test_tampered_marker(self):
        (self.cert.parent/'pcm-generated.json').write_text('{}'); self.assertFalse(life.managed_pair(self.c)); self.assertFalse(life.needs_renewal(self.c))

class Integration(unittest.TestCase):
    def test_daily_renewal_actual_https_and_stop(self):
        ips=setup.detect_ips(); ip=next((i for i in ips if i.startswith(('192.168.','10.')) or i.startswith('172.') and 16<=int(i.split('.')[1])<=31),None)
        if not ip: self.skipTest('No private interface')
        with tempfile.TemporaryDirectory() as t, patch.dict(os.environ,{'LOCALAPPDATA':t}):
            root=Path(t); db=root/'dados'/'oficina.sqlite3'; db.parent.mkdir(); storage.Store(db)
            cert,key=generate_tls(life.generated_base(),ip,1)
            with socket.socket() as s: s.bind((ip,0)); port=s.getsockname()[1]
            cfg=root/'corporate.json'; raw=dict(mode='direct',approved_by_it=True,origin=f'https://{ip}:{port}',bind=ip,port=port,db=str(db),replica=str(root/'replica'),tls_cert=str(cert),tls_key=str(key)); cfg.write_text(json.dumps(raw))
            # First startup check skipped only to exercise the daily in-process path.
            code='''import sys, corporate_server as s, certificate_lifecycle as l
l.CHECK_SECONDS=0.5
original=l.needs_renewal
first=[True]
def next_check(c,now=None):
    if first[0]: first[0]=False; return False
    return original(c,now)
l.needs_renewal=next_check
s.supervisor(s.load_config(sys.argv[1]),sys.argv[1])'''
            log=root/'test.log'
            with log.open('w') as out:
                proc=subprocess.Popen([sys.executable,'-c',code,str(cfg)],cwd=server.ROOT,stdout=out,stderr=subprocess.STDOUT)
                try:
                    for _ in range(120):
                        current=json.loads(cfg.read_text())
                        if current['tls_cert']!=str(cert) and server.health(current): break
                        if proc.poll() is not None: self.fail(log.read_text())
                        time.sleep(.25)
                    else: self.fail('TLS renewal not observed: '+log.read_text())
                    self.assertTrue(life.managed_pair(current)); self.assertGreaterEqual(life.certificate_info(current)['days_remaining'],364); self.assertTrue(cert.exists()); self.assertFalse(server.health(raw)); server.request_stop(server.runtime_config(cfg)); self.assertEqual(proc.wait(timeout=30),0)
                    self.assertEqual(json.loads((db.parent/'corporate'/'state.json').read_text())['status'],'Parado')
                finally:
                    if proc.poll() is None:
                        try: server.request_stop(server.runtime_config(cfg)); proc.wait(timeout=8)
                        except Exception: proc.kill(); proc.wait()
if __name__=='__main__': unittest.main()
