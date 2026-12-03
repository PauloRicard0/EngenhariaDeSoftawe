import json, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import pcm_install as inst
import storage, onedrive_support as od, corporate_server as server
import installation_lifecycle as lifecycle

class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name); self.root=self.base/'OneDrive - Empresa'/'curva-s'; self.root.mkdir(parents=True)
        self.p=patch.dict(os.environ,{'LOCALAPPDATA':str(self.base/'appdata')}); self.p.start(); self.addCleanup(self.p.stop)
        self.src=self.root/'dados'/'oficina.sqlite3'; self.src.parent.mkdir(); storage.Store(self.src)
        self.cfg=inst.config_path(); self.dest=od.local_database_default()
        self.ip='192.168.3.63'
        self.stack=__import__('contextlib').ExitStack(); self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(inst.setup,'detect_ips',return_value=[self.ip]))
        self.stack.enter_context(patch('socket.socket'))
    def ensure(self,**kw):return inst.ensure(self.root,output=lambda *_:None,**kw)
    def test_fresh_and_repeated(self):
        original=od.digest(self.src); self.assertRaises(ValueError,self.ensure); self.assertFalse(self.dest.exists()); c=self.ensure(db=str(self.src)); self.assertEqual(od.digest(self.src),original); self.assertEqual(c['db'],str(self.dest)); self.assertTrue(c['approved_by_it']); self.assertTrue(c['tls_managed']); self.assertEqual(c['replica'],str(inst.replica_default(self.root))); self.assertEqual(c['origin'],'https://192.168.3.63:8081')
        cfg=self.cfg.read_bytes(); db=od.digest(self.dest); self.assertEqual(c,self.ensure()); self.assertEqual(cfg,self.cfg.read_bytes()); self.assertEqual(db,od.digest(self.dest)); self.assertFalse(server.load_config(self.cfg)['onedrive_enabled'])
    def test_explicit_cloud_then_switch_local(self):
        cloud=self.root.parent/'PCM_Backups'; c=self.ensure(db=str(self.src),replica=str(cloud)); self.assertEqual(c['replica'],str(cloud)); self.assertTrue(server.load_config(self.cfg)['onedrive_enabled']); self.assertEqual(self.ensure()['replica'],str(cloud))
        before=od.digest(self.dest); d=self.ensure(replica=str(inst.replica_default(self.root)),change=True); self.assertFalse(server.load_config(self.cfg)['onedrive_enabled']); self.assertTrue(cloud.is_dir()); self.assertEqual(before,od.digest(self.dest)); self.assertEqual(d['tls_cert'],c['tls_cert'])
    def test_recover_after_project_and_config_deleted(self):
        c=self.ensure(db=str(self.src)); self.cfg.unlink(); self.src.unlink(); self.assertRaises(ValueError,self.ensure); self.assertEqual(c,lifecycle.recover(self.root,confirmed=True)); self.assertTrue(self.cfg.exists())
    def test_recover_with_old_source_still_present(self):
        c=self.ensure(db=str(self.src)); self.cfg.unlink(); self.assertRaises(ValueError,self.ensure); self.assertEqual(c,lifecycle.recover(self.root,confirmed=True))
    def test_example_ignored(self):
        (self.root/'corporate.json').write_text(json.dumps({'approved_by_it':False,'mode':'iis','origin':'https://pcm.empresa.example'}))
        c=self.ensure(db=str(self.src)); self.assertEqual(c['mode'],'direct'); self.assertEqual(c['db'],str(self.dest))
    def test_ambiguous_db(self):
        self.dest.parent.mkdir(parents=True); storage.Store(self.dest); before=od.digest(self.dest)
        self.assertRaises(ValueError,self.ensure); self.assertEqual(before,od.digest(self.dest)); c=self.ensure(db=str(self.dest)); self.assertEqual(c['db'],str(self.dest))
    def test_missing_db(self):
        self.src.unlink(); self.assertRaises(ValueError,self.ensure); self.assertFalse(self.dest.exists()); self.assertFalse(self.cfg.exists())
    def test_ambiguous_ip(self):
        with patch.object(inst.setup,'detect_ips',return_value=[self.ip,'10.0.0.1']):
            self.assertRaises(ValueError,self.ensure); self.assertFalse(self.dest.exists()); self.ensure(db=str(self.src),ip=self.ip)
    def test_switch_modes_same_database(self):
        c=self.ensure(db=str(self.src)); before=od.digest(self.dest)
        i=self.ensure(mode='iis',origin='https://pcm.intra.example',change=True); self.assertEqual(i['bind'],'127.0.0.1'); self.assertEqual(i['db'],c['db']); self.assertEqual(i['tls_key'],c['tls_key'])
        d=self.ensure(mode='direct',change=True); self.assertEqual(d['origin'],c['origin']); self.assertEqual(d['tls_cert'],c['tls_cert']); self.assertEqual(od.digest(self.dest),before)
    def test_ip_change_local_cert(self):
        c=self.ensure(db=str(self.src))
        with patch.object(inst.setup,'detect_ips',return_value=['192.168.3.64']): d=self.ensure()
        self.assertNotEqual(d['tls_cert'],c['tls_cert']); self.assertTrue(Path(c['tls_cert']).exists()); self.assertEqual(d['origin'],'https://192.168.3.64:8081')
    def test_legacy_config_local(self):
        self.dest.parent.mkdir(parents=True); storage.Store(self.dest)
        (self.root/'corporate.json').write_text(json.dumps(dict(mode='iis',approved_by_it=True,origin='https://pcm.intra.example',port=8081,db=str(self.dest),replica=str(self.root.parent/'PCM_Backups'))))
        self.assertRaises(ValueError,self.ensure); c=lifecycle.recover(self.root,confirmed=True); self.assertEqual(c['mode'],'iis'); self.assertEqual(c['db'],str(self.dest))
    def test_proxy_generated_and_guarded(self):
        folder=self.base/'inetpub'/'pcm'; p=inst.iis_files({'port':8092},folder); self.assertIn('127.0.0.1:8092',p.read_text()); self.assertEqual(p,inst.iis_files({'port':8092},folder)); self.assertRaises(ValueError,inst.iis_files,{'port':8081},folder); self.assertRaises(ValueError,inst.iis_files,{'port':8081},self.root)
    def test_no_replacement_explicit(self):
        self.ensure(db=str(self.src)); before=od.digest(self.dest); self.assertRaises(ValueError,self.ensure,db=str(self.src)); self.assertEqual(before,od.digest(self.dest))
if __name__=='__main__':unittest.main()
