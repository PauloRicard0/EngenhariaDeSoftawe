import unittest, tempfile, os, json, zipfile, sqlite3
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import storage, pcm_install as inst, project_migration as migration, corporate_server as server, layout
from deployment import operational_origin

class Migration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name); self.root=self.base/'project'; self.root.mkdir(); (self.root/'release.json').write_text('{"version":"8.0.9"}')
        env=patch.dict(os.environ,{'LOCALAPPDATA':str(self.base/'local')}); env.start(); self.addCleanup(env.stop)
        self.source=self.root/'dados'/'oficina.sqlite3'; self.source.parent.mkdir(); self.store=storage.Store(self.source)
        self.store.user('admin','test-password-2026','administrador')
        self.ip='192.168.3.63'; net=patch.object(inst.setup,'detect_ips',return_value=[self.ip]); net.start(); self.addCleanup(net.stop)
        sock=patch('socket.socket'); sock.start(); self.addCleanup(sock.stop)
    def test_export_restore_archive(self):
        c=inst.ensure(self.root,db=str(self.source),mode='http',output=lambda *_:None); self.assertEqual(c['origin'],'http://192.168.3.63:8081'); cfg=inst.config_path(); self.assertEqual(server.load_config(cfg)['mode'],'http')
        pkg=self.base/'backup.zip'; migration.export(self.root,pkg); m=migration.inspect(pkg)
        self.assertEqual(m['schema'],storage.SCHEMA_VERSION)
        self.assertRaises(ValueError,migration.restore,self.root,pkg)
        result=migration.restore(self.root,pkg,confirmed=True,expected_sha=m['sha256']); self.assertTrue((Path(result['archive'])/'banco-antes.sqlite3').exists()); self.assertNotEqual(inst.verify_db(Path(result['db'])),m['identity'])
    def test_new_install(self):
        backup=self.base/'backup.sqlite3'; migration.snapshot(self.source,backup)
        m=migration.inspect(backup); original=backup.read_bytes(); result=migration.restore(self.root,backup,confirmed=True,expected_sha=m['sha256'],mode='http',ip=self.ip)
        self.assertTrue(Path(result['db']).exists()); self.assertEqual(server.load_config(inst.config_path())['mode'],'http'); self.assertEqual(backup.read_bytes(),original); self.assertNotEqual(inst.verify_db(Path(result['db'])),m['identity'])
    def test_legacy_backup_explicit_migration(self):
        backup=self.base/'copia-aleatoria.db'; migration.snapshot(self.source,backup)
        with closing(sqlite3.connect(backup)) as db:
            db.execute('DROP TABLE fleet_readiness');db.execute('PRAGMA user_version=12');db.commit()
        before=backup.read_bytes(); m=migration.inspect(backup); self.assertEqual(m['schema'],12)
        result=migration.restore(self.root,backup,confirmed=True,expected_sha=m['sha256'],mode='http',ip=self.ip)
        self.assertEqual(backup.read_bytes(),before)
        self.assertEqual(migration.inspect(result['db'])['schema'],storage.SCHEMA_VERSION)
        self.assertNotEqual(inst.verify_db(Path(result['db'])),m['identity'])
    def test_restore_recovers_committed_wal_and_archives_previous(self):
        import subprocess, sys
        backup=self.base/'backup.sqlite3'; migration.snapshot(self.source,backup)
        c=inst.ensure(self.root,db=str(self.source),mode='http',output=lambda *_:None)
        target=Path(c['db'])
        subprocess.run([sys.executable,'-c',"import sqlite3,sys,os; c=sqlite3.connect(sys.argv[1]); c.execute('PRAGMA journal_mode=WAL'); c.execute('PRAGMA wal_autocheckpoint=0'); c.execute(\"UPDATE database_identity SET value='previous-wal-identity' WHERE id=1\"); c.commit(); os._exit(0)",str(target)],check=True)
        self.assertTrue(Path(str(target)+'-wal').exists())
        result=migration.restore(self.root,backup,confirmed=True,mode='http',ip=self.ip)
        old=Path(result['archive'])/'banco-antes.sqlite3'
        with storage.readonly(old) as conn:
            self.assertEqual(conn.execute('SELECT value FROM database_identity').fetchone()[0],'previous-wal-identity')
        self.assertFalse(Path(str(target)+'-wal').exists())
        self.assertNotEqual(inst.verify_db(target),'previous-wal-identity')

    def test_busy_sqlite_blocks_finalization(self):
        target=self.source
        with closing(sqlite3.connect(target)) as writer:
            writer.execute('PRAGMA journal_mode=WAL'); writer.execute('BEGIN IMMEDIATE')
            writer.execute("UPDATE database_identity SET value='pending' WHERE id=1")
            self.assertRaises(ValueError,migration.finalize_previous_database,target)
            writer.rollback()
        migration.finalize_previous_database(target)

    def test_active_supervisor_blocks_restore(self):
        backup=self.base/'backup.sqlite3'; migration.snapshot(self.source,backup)
        c=inst.ensure(self.root,db=str(self.source),mode='http',output=lambda *_:None)
        with server.exclusive(server.runtime(c)/'server.lock'):
            self.assertRaisesRegex(ValueError,'Servidor ou cópia',migration.restore,self.root,backup,confirmed=True)

    def test_active_backup_blocks_restore_without_replacing_database(self):
        backup=self.base/'backup.sqlite3';migration.snapshot(self.source,backup)
        c=inst.ensure(self.root,db=str(self.source),mode='http',output=lambda *_:None)
        identity=inst.verify_db(Path(c['db']))
        with server.exclusive(server.runtime(c)/'backup.lock'):
            self.assertRaisesRegex(ValueError,'cópia de segurança',migration.restore,self.root,backup,confirmed=True)
        self.assertEqual(inst.verify_db(Path(c['db'])),identity)

    def test_restore_invalidates_and_archives_backup_success_for_old_generation(self):
        backup=self.base/'backup.sqlite3';migration.snapshot(self.source,backup)
        c=inst.ensure(self.root,db=str(self.source),mode='http',output=lambda *_:None)
        old_identity=inst.verify_db(Path(c['db']))
        runtime=server.runtime(c)
        for name in ('onedrive_backup.json','restore_drill.json'):
            (runtime/name).write_text(json.dumps(dict(ok=True,database_id=old_identity)))
        result=migration.restore(self.root,backup,confirmed=True)
        current=inst.verify_db(Path(result['db']))
        self.assertNotEqual(current,old_identity)
        for name in ('onedrive_backup.json','restore_drill.json'):
            status=json.loads((runtime/name).read_text())
            self.assertEqual(status['database_id'],current)
            self.assertFalse(status['ok'])
            self.assertTrue(status['invalidated'])
            archived=json.loads((Path(result['archive'])/('status-anterior-'+name)).read_text())
            self.assertEqual(archived['database_id'],old_identity)

    def test_explicit_replica_on_existing_restore(self):
        backup=self.base/'backup.sqlite3'; migration.snapshot(self.source,backup)
        old=self.base/'old-replica'; old.mkdir(); new=self.base/'new-replica'; new.mkdir()
        sentinel=old/'historico.txt'; sentinel.write_text('preservar')
        inst.ensure(self.root,db=str(self.source),mode='http',replica=str(old),output=lambda *_:None)
        result=migration.restore(self.root,backup,confirmed=True,replica=str(new))
        self.assertEqual(result['replica'],str(new.resolve()))
        self.assertEqual(server.load_config(inst.config_path())['replica'],str(new.resolve()))
        self.assertEqual(sentinel.read_text(),'preservar')
        self.assertTrue((Path(result['archive'])/'banco-antes.sqlite3').exists())
    def test_explicit_replica_on_new_restore(self):
        backup=self.base/'backup.sqlite3'; migration.snapshot(self.source,backup)
        new=self.base/'replicas'; new.mkdir()
        result=migration.restore(self.root,backup,confirmed=True,mode='http',ip=self.ip,replica=new)
        self.assertEqual(result['replica'],str(new.resolve()))
    def test_invalid_replica_does_not_replace_database(self):
        backup=self.base/'backup.sqlite3'; migration.snapshot(self.source,backup)
        c=inst.ensure(self.root,db=str(self.source),mode='http',output=lambda *_:None)
        ident=inst.verify_db(Path(c['db']))
        for folder in (self.base/'missing',Path(c['db']).parent,''):
            with self.assertRaises(ValueError): migration.restore(self.root,backup,confirmed=True,replica=folder)
            self.assertEqual(inst.verify_db(Path(c['db'])),ident)
            self.assertEqual(inst.read_config(inst.config_path(),inst.config_path().parent)['replica'],c['replica'])

    def test_bad_hash(self):
        pkg=self.base/'bad.zip'
        with zipfile.ZipFile(pkg,'w') as z:
            z.writestr('manifest.json',json.dumps({'format':'pcm-project-v1','schema':storage.SCHEMA_VERSION,'sha256':'bad'}));z.write(self.source,'oficina.sqlite3')
        self.assertRaises(ValueError,migration.inspect,pkg)
    def test_private_http_origin(self):
        self.assertEqual(operational_origin('http://192.168.3.63:8081','http',self.ip),'http://192.168.3.63:8081')
        for v in ['http://8.8.8.8:8081','http://192.168.3.64:8081','https://192.168.3.63:8081','http://192.168.3.63/path']:
            self.assertRaises(ValueError,operational_origin,v,'http',self.ip)
    def test_profile_validation(self):
        raw={'tv':{'profiles':{'tv':{'playlist':['overview'],'durations':{'overview':45},'refreshSeconds':12,'compactHeader':True}}}}
        self.assertEqual(layout.normalize_layout(raw)['tv']['profiles']['tv']['durations']['overview'],45)
        raw['tv']['profiles']['tv']['refreshSeconds']=3
        self.assertRaises(ValueError,layout.normalize_layout,raw)
