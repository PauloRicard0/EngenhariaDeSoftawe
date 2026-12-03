import contextlib, json, os, sqlite3, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import network_portability as net
import corporate_server as server
import pcm_install as install
import certificate_lifecycle as tls
import update_center as updates
import storage, project_migration as migration, recovery_check
import version_manager as versions

ROOT=Path(__file__).resolve().parents[1]
OLD='10.99.254.31'
NEW='192.168.12.22'

class NetworkPortability(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); self.base=Path(tmp.name)
        env=patch.dict(os.environ,{'LOCALAPPDATA':str(self.base/'local')}); env.start(); self.addCleanup(env.stop)
        self.db=install.od.local_database_default(); self.db.parent.mkdir(parents=True); storage.Store(self.db)
        self.cfg=install.config_path(); self.cfg.parent.mkdir(parents=True)
        self.replica=self.base/'replica'; self.replica.mkdir()
        self.c=dict(approved_by_it=True,mode='http',origin=f'http://{OLD}:8081',bind=OLD,port=8081,db=str(self.db),replica=str(self.replica),hourly_retention=48,backup_retention=30)
        self.cfg.write_text(json.dumps(self.c)); self.before=self.cfg.read_bytes(); self.hash=migration.digest(self.db)
        ips=patch.object(net.setup,'detect_ips',return_value=[NEW,'8.8.8.8','169.254.1.1']); ips.start(); self.addCleanup(ips.stop)
    def choice(self,**extra): return dict(confirmed=True,name='Notebook',bind=NEW,port=8082,**extra)
    def assert_unchanged(self):
        self.assertEqual(self.before,self.cfg.read_bytes()); self.assertEqual(self.hash,migration.digest(self.db))
    def test_detect_private_and_stale(self):
        self.assertEqual(net.candidates(),[NEW]); self.assertTrue(net.needs_attention(self.c)); self.assertFalse(net.needs_attention({**self.c,'mode':'iis'}))
    def test_cancel_and_unapproved(self):
        self.assertEqual(net.prepare(self.c,None),self.c)
        with self.assertRaisesRegex(ValueError,'Confirme'): net.prepare(self.c,dict(confirmed=False))
        self.assert_unchanged()
    def test_prepare_only_network_fields(self):
        c=net.prepare(self.c,self.choice(db='other.sqlite3',approved_by_it=False)); self.assertEqual(c['db'],self.c['db']);self.assertTrue(c['approved_by_it']);self.assertEqual(c['origin'],f'http://{NEW}:8082');self.assertEqual(c['network_profiles']['Anterior']['bind'],OLD);self.assert_unchanged()
    def test_reject_stale_public_or_wrong_mode(self):
        for d in [dict(bind=OLD),dict(bind='8.8.8.8'),dict(bind='0.0.0.0'),dict(mode='direct'),dict(port=0)]:
            with self.subTest(d=d), self.assertRaises(ValueError): net.prepare(self.c,{**self.choice(),**d})
        self.assert_unchanged()
    def test_local_backup_preserves_old_path(self):
        old={**self.c,'replica':str(self.base/'unavailable')}
        with self.assertRaises(ValueError): net.prepare(old,self.choice())
        c=net.prepare(old,self.choice(local_replica=True)); self.assertTrue(Path(c['replica']).is_dir());self.assertEqual(c['network_profiles']['Anterior']['replica'],old['replica']);self.assert_unchanged()
    def test_secondary_duplicate_refused(self):
        with self.assertRaises(ValueError): net.prepare(self.c,self.choice(replica_secondary=str(self.replica)))
    def test_iis_never_changes_proxy_port_or_origin(self):
        c={**self.c,'mode':'iis','bind':'127.0.0.1','origin':'https://pcm.empresa.intra'}
        with self.assertRaisesRegex(ValueError,'IIS'): net.prepare(c,self.choice())
        d=net.prepare(c,{**self.choice(),'port':8081}); self.assertEqual(d['origin'],c['origin']);self.assertEqual(d['bind'],'127.0.0.1')
    def test_apply_current_preserves_db_and_saves_profile(self):
        expected=install.read_config(self.cfg,self.cfg.parent)
        with patch.object(install,'check_port') as check: c=net.apply_current(self.choice(),expected);check.assert_called_once_with(NEW,8082)
        self.assertEqual(self.hash,migration.digest(self.db));self.assertEqual(c,install.read_config(self.cfg,self.cfg.parent));self.assertEqual(c['network_profile'],'Notebook')
    def test_failed_port_check_never_persists(self):
        expected=install.read_config(self.cfg,self.cfg.parent)
        with patch.object(install,'check_port',side_effect=OSError('10049')):
            with self.assertRaises(OSError): net.apply_current(self.choice(),expected)
        self.assert_unchanged()
    def test_running_lock_blocks_reconfiguration(self):
        expected=install.read_config(self.cfg,self.cfg.parent)
        with server.exclusive(server.runtime(expected)/'server.lock'):
            with self.assertRaisesRegex(ValueError,'Encerre'): net.apply_current(self.choice(),expected)
        self.assert_unchanged()
    def test_tls_managed_rotation_requires_consent(self):
        cert,key=install.generate_tls(tls.generated_base(),OLD,30)
        c={**self.c,'mode':'direct','origin':f'https://{OLD}:8081','tls_cert':str(cert),'tls_key':str(key),'tls_managed':True}
        with self.assertRaisesRegex(ValueError,'Certificado'): net.prepare(c,self.choice(host=NEW))
        d=net.prepare(c,self.choice(host=NEW,renew_test=True)); self.assertNotEqual(d['tls_cert'],str(cert));self.assertTrue(cert.exists());install.validate_tls(Path(d['tls_cert']),Path(d['tls_key']),NEW);self.assert_unchanged()
    def test_imported_cert_never_replaced(self):
        cert,key=install.generate_tls(self.base/'corporate-pem',OLD,30)
        c={**self.c,'mode':'direct','origin':f'https://{OLD}:8081','tls_cert':str(cert),'tls_key':str(key),'tls_managed':False}
        with self.assertRaisesRegex(ValueError,'Certificado'): net.prepare(c,self.choice(host=NEW,renew_test=True))
        self.assertTrue(cert.exists());self.assert_unchanged()
    def test_explicit_new_test_pair_when_moving_computer(self):
        c={**self.c,'mode':'direct','origin':f'https://{OLD}:8081','tls_cert':str(self.base/'missing.pem'),'tls_key':str(self.base/'missing.key')}
        with self.assertRaises(ValueError): net.prepare(c,self.choice(host=NEW))
        d=net.prepare(c,self.choice(host=NEW,new_test=True));install.validate_tls(Path(d['tls_cert']),Path(d['tls_key']),NEW);self.assertTrue(d['tls_managed']);self.assert_unchanged()
    def test_profile_name_preserves_previous_settings(self):
        a=net.prepare(self.c,self.choice()); b=net.prepare(a,{**self.choice(),'port':8083});self.assertEqual(b['network_profiles']['Notebook (anterior)']['port'],8082);self.assertEqual(b['network_profiles']['Notebook']['port'],8083)
    def test_old_ip_rejected_before_migration(self):
        with self.assertRaisesRegex(ValueError,'IPv4 anterior'): versions.activate(ROOT,confirmed=True,output=lambda *_:None)
        self.assertFalse(updates.pending().exists());self.assert_unchanged()
    def test_migration_13_to_14_with_selected_ip(self):
        with contextlib.closing(sqlite3.connect(self.db)) as conn:
            conn.execute('DROP TABLE routine_order');conn.execute('PRAGMA user_version=13');conn.commit();conn.execute('PRAGMA wal_checkpoint(TRUNCATE)');conn.execute('PRAGMA journal_mode=DELETE')
        before=migration.digest(self.db); hashes=recovery_check.content_hashes(self.db)
        with patch.object(install,'check_port') as port:
            result=versions.activate(ROOT,confirmed=True,network_choice=self.choice(),output=lambda *_:None)
            port.assert_called_once_with(NEW,8082)
        self.assertEqual(migration.digest(self.db),before);self.assertEqual(result['schema'],storage.SCHEMA_VERSION)
        self.assertNotEqual(result['db'],str(self.db)); after=recovery_check.content_hashes(result['db']); self.assertEqual({k:after[k] for k in hashes},hashes); self.assertIn('routine_order',after)
        self.assertEqual(install.read_config(self.cfg,self.cfg.parent)['bind'],NEW)
        self.assertFalse(updates.pending().exists())

if __name__=='__main__': unittest.main()
