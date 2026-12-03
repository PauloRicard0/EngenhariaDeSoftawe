"""Regression tests for extracted packages, including legacy schema 12."""
import contextlib
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import tempfile
import sys
import unittest
from unittest.mock import patch

import corporate_server as server
import pcm_install as install
import project_migration as migration
import recovery_check
import storage
import update_center as updates
import version_manager as versions

ROOT=Path(__file__).resolve().parents[1]

class VersionManager(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); self.base=Path(tmp.name)
        env=patch.dict(os.environ,{'LOCALAPPDATA':str(self.base/'local')}); env.start(); self.addCleanup(env.stop)
        self.old=self.base/'old'; self.old.mkdir()
        (self.old/'corporate_server.py').write_text('')
        (self.old/'pcm_install.py').write_text('')
        (self.old/'storage.py').write_text('SCHEMA_VERSION = 12\n')
        (self.old/'release.json').write_text(json.dumps(dict(version='8.0.8',schema=12,update_protocol=1)))
        self.db=install.od.local_database_default(); self.db.parent.mkdir(parents=True); storage.Store(self.db)
        with contextlib.closing(sqlite3.connect(self.db)) as conn:
            conn.execute('DROP TABLE fleet_readiness'); conn.execute('PRAGMA user_version=12'); conn.commit()
            conn.execute('PRAGMA wal_checkpoint(TRUNCATE)'); conn.execute('PRAGMA journal_mode=DELETE')
        self.cfg=install.config_path(); self.cfg.parent.mkdir(parents=True)
        self.replica=self.base/'replica'; self.replica.mkdir()
        with socket.socket() as sock: sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
        self.conf=dict(approved_by_it=True,mode='iis',origin='https://pcm.example',bind='127.0.0.1',port=port,db=str(self.db),replica=str(self.replica),hourly_retention=48,backup_retention=30,backup_interval_minutes=15)
        self.cfg.write_text(json.dumps(self.conf))
        updates.write(updates.pointer(),dict(root=str(self.old),version='8.0.8'))
        self.original_config=self.cfg.read_bytes(); self.original_pointer=updates.read(updates.pointer()); self.original_hash=migration.digest(self.db)
    def activate(self,**kwargs): return versions.activate(ROOT,confirmed=True,output=lambda *_:None,**kwargs)
    def assert_original(self):
        self.assertEqual(migration.digest(self.db),self.original_hash)
        self.assertEqual(updates.read(updates.pointer()),self.original_pointer)
        self.assertEqual(json.loads(self.cfg.read_bytes()),json.loads(self.original_config))
        self.assertFalse(updates.pending().exists())
    def test_detect_newer_pointer(self):
        info=versions.inspect(ROOT); self.assertTrue(info['needs_choice']); self.assertEqual(info['old_version'],'8.0.8'); self.assertEqual(info['schema'],12)
        self.assert_original()
    def test_gui_intercepts_before_redirect(self):
        with patch.object(sys,'argv',['corporate_server.py','gui']),patch.object(versions,'show',return_value=False) as wizard,patch.object(updates,'dispatch') as redirect:
            server.main(); wizard.assert_called_once(); redirect.assert_not_called()
        self.assert_original()
    def test_success_opens_new_panel_without_auto_start(self):
        with patch.object(sys,'argv',['corporate_server.py','gui']),patch.object(versions,'show',return_value=True),patch.object(server,'gui') as gui,patch.object(updates,'dispatch') as redirect:
            server.main(); gui.assert_called_once_with(suppress_auto=True); redirect.assert_not_called()
    def test_cli_start_requires_explicit_version_choice(self):
        with self.assertRaisesRegex(ValueError,'Gerenciador de versões'): updates.dispatch(ROOT,'pcm_install.py',['iniciar'])
        self.assert_original()
    def test_no_pointer_schema_12(self):
        updates.pointer().unlink(); info=versions.inspect(ROOT); self.assertTrue(info['needs_choice']); self.assertEqual(info['schema'],12)
    def test_no_pointer_detect_previous_supervisor(self):
        updates.pointer().unlink(); server.atomic_json(server.runtime(self.conf)/'state.json',{'code_root':str(self.old),'version':'8.0.8'})
        info=versions.inspect(ROOT); self.assertTrue(info['needs_choice']); self.assertEqual(info['old_root'],str(self.old))
    def test_detect_missing_active_folder(self):
        shutil.rmtree(self.old); self.assertTrue(versions.inspect(ROOT)['needs_choice'])
    def test_requires_confirmation(self):
        with self.assertRaises(ValueError): versions.activate(ROOT)
        self.assert_original()
    def test_migration_preserves_content_and_configs(self):
        before=recovery_check.content_hashes(self.db); result=self.activate(); target=Path(result['db'])
        self.assertNotEqual(target,self.db); self.assertEqual(migration.verify_restore_source(self.db)[1],12); self.assertEqual(migration.verify_restore_source(target)[1],storage.SCHEMA_VERSION)
        self.assertNotEqual(migration.verify_restore_source(self.db)[0],migration.verify_restore_source(target)[0]); self.assertEqual(migration.digest(self.db),self.original_hash)
        after=recovery_check.content_hashes(target); self.assertEqual(before,{k:after[k] for k in before})
        self.assertTrue(Path(result['backup']).is_file()); self.assertEqual(updates.active(ROOT),ROOT); self.assertFalse(updates.pending().exists())
        c=server.load_config(self.cfg); self.assertEqual(c['backup_interval_minutes'],15); self.assertEqual(c['replica'],str(self.replica)); self.assertEqual(c['port'],self.conf['port'])
        self.assertEqual(install.ensure(ROOT,output=lambda *_:None)['db'],str(target))
        self.assertFalse(versions.inspect(ROOT)['needs_choice'])
    def test_reinstall_after_migration_keeps_new_operational_path(self):
        import installation_lifecycle as life
        result=self.activate(); target=Path(result['db'])
        self.assertEqual(life.select_data(ROOT,str(target)),target)
        self.assertEqual(json.loads((self.cfg.parent.parent/'config_last_good.json').read_text())['db'],str(target))
        with patch.object(install.setup,'detect_ips',return_value=['192.168.3.63']),patch('socket.socket'):
            r=life.reset(ROOT,explicit=str(target),confirmed=True,ip='192.168.3.63',mode='http',replica=str(self.replica))
        self.assertEqual(r['db'],str(target)); self.assertEqual(migration.digest(self.db),self.original_hash)
        self.assertEqual(server.load_config(self.cfg)['db'],str(target))
    def test_external_writer_blocks_migration(self):
        with contextlib.closing(sqlite3.connect(self.db)) as conn:
            conn.execute('BEGIN IMMEDIATE')
            with self.assertRaises(sqlite3.OperationalError): self.activate()
            conn.rollback()
        self.assert_original()
    def test_same_schema_keeps_database_path(self):
        migration.migrate_staged(self.db); result=self.activate(); self.assertEqual(result['db'],str(self.db)); self.assertFalse(result['migrated']); self.assertTrue(Path(result['backup']).exists())
    def test_other_backup_and_source_unchanged(self):
        source=self.base/'other.sqlite3'; migration.snapshot(self.db,source); digest=migration.digest(source)
        result=self.activate(source=source,expected_sha=digest); self.assertEqual(migration.digest(source),digest); self.assertEqual(migration.verify_restore_source(result['db'])[1],storage.SCHEMA_VERSION)
    def test_wrong_source_hash_refused(self):
        source=self.base/'other.sqlite3'; migration.snapshot(self.db,source)
        with self.assertRaisesRegex(ValueError,'mudou'): self.activate(source=source,expected_sha='0'*64)
        self.assert_original()
    def test_unapproved_signed_policy_refused(self):
        (self.cfg.parent/'release-signing-public.pem').write_text('policy')
        with self.assertRaisesRegex(ValueError,'assinatura'): self.activate()
        self.assert_original()
    def test_failed_migration_never_changes_active_config(self):
        with patch.object(migration,'migrate_staged',side_effect=ValueError('erro de migração')):
            with self.assertRaisesRegex(ValueError,'erro de migração'): self.activate()
        self.assert_original()
    def test_failed_commit_restores_configuration(self):
        with patch.object(install,'check_port',side_effect=OSError('porta ocupada')):
            with self.assertRaisesRegex(OSError,'porta ocupada'): self.activate()
        self.assert_original()
    def test_interrupted_commit_recovery(self):
        with patch.object(install,'check_port',side_effect=OSError('porta ocupada')),patch.object(versions,'_restore_record',side_effect=RuntimeError('interrompido')):
            with self.assertRaisesRegex(RuntimeError,'partida bloqueada'): self.activate()
        self.assertTrue(updates.pending().exists())
        with self.assertRaises(ValueError): updates.check_supervisor(ROOT)
        self.assertIn('anterior recuperada',updates.recover(True)); self.assert_original()
    def test_running_stop_failure_preserves_configuration(self):
        with patch.object(install,'stop_if_running',side_effect=ValueError('supervisor ocupado')):
            with self.assertRaisesRegex(ValueError,'supervisor ocupado'): self.activate()
        self.assert_original()
    def test_downgrade_block(self):
        updates.write(updates.pointer(),dict(root=str(self.old),version='99.0.0'))
        (self.old/'release.json').write_text(json.dumps(dict(version='99.0.0',schema=12,update_protocol=1)))
        with self.assertRaisesRegex(ValueError,'inferior'): self.activate()
    def test_invalid_config_not_silently_replaced(self):
        self.cfg.write_text('{')
        self.assertTrue(versions.inspect(ROOT)['config_error'])
        with self.assertRaises(ValueError): self.activate()
        self.assertEqual(self.cfg.read_text(),'{')
    def test_pending_blocks_ordinary_supervisor(self):
        updates.write(updates.pending(),dict(kind=versions.KIND,token='none',expected_root=None))
        with self.assertRaises(ValueError): updates.check_supervisor(ROOT)
        with self.assertRaises(ValueError): self.activate()

if __name__=='__main__': unittest.main()
