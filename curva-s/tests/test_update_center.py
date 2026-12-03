import json, os, shutil, socket, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
import update_center as u, corporate_server as s, pcm_install as p, storage
from support import real_clock_only

class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.env=patch.dict(os.environ,{'LOCALAPPDATA':str(self.root/'local')}); self.env.start(); self.addCleanup(self.env.stop)
        self.old=self.root/'old'; self.old.mkdir(); self.db=p.od.local_database_default(); self.db.parent.mkdir(parents=True); storage.Store(self.db)
        self.cfg=p.config_path(); self.cfg.parent.mkdir(parents=True)
        with socket.socket() as sock: sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
        self.conf={'approved_by_it':True,'mode':'iis','origin':'https://pcm.example','port':port,'db':str(self.db),'replica':str(self.root/'replica'),'hourly_retention':2,'backup_retention':3}
        self.cfg.write_text(json.dumps(self.conf)); self.conf=s.load_config(self.cfg)
        self.release_files(self.old,'7.24.2')
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
        self.key=Ed25519PrivateKey.generate()
        public=u.base().parent/'config'/'release-signing-public.pem';public.parent.mkdir(parents=True,exist_ok=True)
        public.write_bytes(self.key.public_key().public_bytes(Encoding.PEM,PublicFormat.SubjectPublicKeyInfo))
    def release_files(self,root,version,schema=storage.SCHEMA_VERSION):
        (root/'release.json').write_text(json.dumps({'version':version,'schema':schema,'update_protocol':1})); (root/'storage.py').write_text('SCHEMA_VERSION = '+str(schema));
        for f in ('corporate_server.py','pcm_install.py','update_center.py','app.py','PCM_Server.exe','static/index.html','static/app.js','static/boot.js'):
            path=root/f; path.parent.mkdir(parents=True,exist_ok=True); path.write_text('')
    def package(self,version='7.24.3',schema=storage.SCHEMA_VERSION):
        new=self.root/'package'; new.mkdir(); self.release_files(new,version,schema); (new/'dados').mkdir(); (new/'dados'/'LEIA-ME.txt').write_text('sem banco')
        z=self.root/'release.zip'
        with zipfile.ZipFile(z,'w') as f:
            for path in new.rglob('*'):
                if path.is_file(): f.write(path,'curva-s/'+path.relative_to(new).as_posix())
        return z
    def prepare(self,z=None):
        z=z or self.package(); digest=s.sha256(z); sig=self.root/'test.sig';sig.write_bytes(self.key.sign(bytes.fromhex(digest)))
        return u.prepare(self.old,z,digest,lambda *_:None,signature=sig)
    def test_prepare_diff_and_readme(self):
        f,r=self.prepare(); self.assertEqual(r['new_version'],'7.24.3'); self.assertIn('release.json',r['files']['modificados']); self.assertFalse(u.pending().exists()); self.assertTrue(f.is_file())
    def test_wrong_hash(self):
        z=self.package(); self.assertRaises(ValueError,u.prepare,self.old,z,'0'*64)
    def test_schema_change(self): self.assertRaises(ValueError,self.prepare,self.package(schema=storage.SCHEMA_VERSION+1))
    def test_version_downgrade(self): self.assertRaises(ValueError,self.prepare,self.package('7.24.1'))
    def test_modified_candidate(self):
        f,r=self.prepare(); (Path(r['new'])/'app.py').write_text('changed'); self.assertRaises(ValueError,u.apply,self.old,f,True); self.assertFalse(u.pending().exists())
    def test_apply_preserves_db(self):
        f,r=self.prepare(); before=s.sha256(self.db)
        with patch.object(u,'launch',return_value=123): result=u.apply(self.old,f,True)
        self.assertEqual(result['version'],'7.24.3'); self.assertEqual(s.sha256(self.db),before); self.assertTrue(Path(result['backup']).is_file()); self.assertEqual(str(u.active(self.old)),r['new']); self.assertFalse(u.pending().exists())
    def test_rollback(self):
        f,r=self.prepare(); before=s.sha256(self.db)
        with patch.object(u,'launch',side_effect=RuntimeError('failed')): self.assertRaises(RuntimeError,u.apply,self.old,f,True)
        self.assertEqual(u.active(self.old),self.old); self.assertEqual(s.sha256(self.db),before); self.assertFalse(u.pending().exists()); self.assertTrue(u.status(self.old)['history'])
    def test_rollback_failure_blocks(self):
        f,r=self.prepare()
        with patch.object(u,'launch',side_effect=RuntimeError('failed')),patch.object(u,'rollback',side_effect=RuntimeError('failed')): self.assertRaises(RuntimeError,u.apply,self.old,f,True)
        self.assertTrue(u.pending().exists()); self.assertRaises(ValueError,u.dispatch,self.old,'pcm_install.py',['iniciar']); self.assertRaises(ValueError,u.check_supervisor,self.old)
        u.recover(True); self.assertFalse(u.pending().exists()); self.assertEqual(u.active(self.old),self.old)
    def test_confirm(self):
        f,r=self.prepare(); self.assertRaises(ValueError,u.apply,self.old,f,False)
    @real_clock_only()
    def test_real_supervisor_switch(self):
        # Full copy of actual release, with a bumped manifest, not a fabricated service.
        source=s.ROOT; shutil.rmtree(self.old); shutil.copytree(source,self.old,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
        z=self.root/'full.zip'
        with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED) as f:
            for path in self.old.rglob('*'):
                if not path.is_file(): continue
                rel=path.relative_to(self.old).as_posix()
                if rel=='release.json': f.writestr('curva-s/'+rel,json.dumps({'version':'.'.join(map(str, [*map(int,u.release(source)['version'].split('.')[:2]),int(u.release(source)['version'].split('.')[2])+1])),'schema':storage.SCHEMA_VERSION,'update_protocol':1}))
                else: f.write(path,'curva-s/'+rel)
        f,r=self.prepare(z)
        try:
            u.launch(self.old,self.conf,'initial'); self.assertTrue(p.locked_db(self.db))
            result=u.apply(self.old,f,True); self.assertTrue(s.health(self.conf)); self.assertTrue(p.locked_db(self.db)); self.assertEqual(u.active(self.old),Path(result['root']))
        finally:
            if p.locked_db(self.db): p.stop_if_running(self.conf)
if __name__=='__main__': unittest.main()
