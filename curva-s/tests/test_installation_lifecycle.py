import json, sqlite3, unittest
from pathlib import Path
from unittest.mock import patch
import test_pcm_install
import installation_lifecycle as life
import pcm_install as p
import storage

class LifecycleTests(unittest.TestCase):
    setUp=test_pcm_install.InstallerTests.setUp
    ensure=test_pcm_install.InstallerTests.ensure
    def test_reset_preserves_business_and_never_restores(self):
        old=self.ensure(db=str(self.src)); self.ensure(mode='iis',origin='https://pcm.intra.example',change=True)
        storage.Store(self.dest).user("test","TestPassword2026!","administrador")
        with sqlite3.connect(self.dest) as db:
            db.execute("INSERT INTO session VALUES('test-token','test','2099-01-01')")
            db.commit()
            before=db.execute('SELECT * FROM database_identity').fetchall()
            tables=[r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name!='session'")]
            data={t:db.execute('SELECT * FROM "'+t+'"').fetchall() for t in tables}
        result=life.reset(self.root,confirmed=True)
        new=p.read_config(self.cfg,self.cfg.parent)
        self.assertEqual(new['mode'],'direct'); self.assertNotEqual(new['tls_cert'],old['tls_cert']); self.assertEqual(new['db'],old['db']); self.assertFalse(life.marker().exists())
        with sqlite3.connect(self.dest) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM session').fetchone()[0],0); self.assertEqual(before,db.execute('SELECT * FROM database_identity').fetchall()); self.assertEqual(data,{t:db.execute('SELECT * FROM "'+t+'"').fetchall() for t in tables})
        self.assertTrue(Path(result['archive'],'manifest.json').is_file()); self.assertTrue(Path(result['archive'],'banco-antes.sqlite3').is_file()); self.assertTrue(Path(old['tls_key']).exists())
        self.cfg.unlink(); self.assertRaises(ValueError,self.ensure)
    def test_uninstall_requires_explicit_reinstall(self):
        self.ensure(db=str(self.src)); life.reset(self.root,confirmed=True,uninstall=True); self.assertTrue(self.dest.exists()); self.assertFalse(self.cfg.exists()); self.assertTrue(life.marker().exists()); self.assertRaises(ValueError,self.ensure)
        life.reset(self.root,confirmed=True); self.assertFalse(life.marker().exists()); self.assertTrue(self.cfg.exists())
    def test_uninstall_explicit_recovery(self):
        old=self.ensure(db=str(self.src)); result=life.reset(self.root,confirmed=True,uninstall=True)
        manifest=json.loads(Path(result['archive'],'manifest.json').read_text()); path=next(x['archive'] for x in manifest['files'] if x['original']==str(self.cfg))
        recovered=life.recover(self.root,path,confirmed=True); self.assertEqual(old,recovered); self.assertFalse(life.marker().exists())
    def test_reset_requires_confirmation(self):
        self.ensure(db=str(self.src)); before=self.cfg.read_bytes(); self.assertRaises(ValueError,life.reset,self.root); self.assertEqual(before,self.cfg.read_bytes())
    def test_reset_refuses_active_database(self):
        self.ensure(db=str(self.src)); before=self.cfg.read_bytes();
        with patch.object(p,'locked_db',return_value=True): self.assertRaises(ValueError,life.reset,self.root,confirmed=True)
        self.assertEqual(before,self.cfg.read_bytes())
    def test_failed_reset_does_not_restore(self):
        self.ensure(db=str(self.src))
        with patch.object(p,'ensure',side_effect=ValueError('falha simulada')): self.assertRaises(ValueError,life.reset,self.root,confirmed=True)
        self.assertTrue(life.marker().exists()); self.assertRaises(ValueError,self.ensure); life.reset(self.root,confirmed=True); self.assertFalse(life.marker().exists())
    def test_rotate(self):
        old=self.ensure(db=str(self.src)); info=life.rotate(self.root); new=p.read_config(self.cfg,self.cfg.parent); self.assertNotEqual(old['tls_cert'],new['tls_cert']); self.assertTrue(info['managed']); self.assertEqual(old['db'],new['db'])
