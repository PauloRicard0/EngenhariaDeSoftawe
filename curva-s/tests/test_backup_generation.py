"""Regression coverage for copied revisions, restoration generations and access."""
import datetime as dt
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import access
import backup_engine as backups
import corporate_server as server
import onedrive_support as od
import storage


class BackupGenerationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);(self.root/'dados').mkdir()
        self.store=storage.Store(self.root/'dados'/'oficina.sqlite3')
        self.config=dict(db=str(self.store.path),replica=str(self.root/'replica'),
                         backup_interval_minutes=30,hourly_retention=48,backup_retention=30)
        self.now=dt.datetime(2026,12,2,12,1,tzinfo=dt.timezone.utc)

    def change(self):
        with self.store.db(True) as db:db.execute('UPDATE settings SET revision=revision+1 WHERE id=1')

    def revision(self,path):
        with storage.readonly(path) as db:return db.execute('SELECT revision FROM settings').fetchone()[0]

    def status(self):
        return json.loads((server.runtime(self.config)/'onedrive_backup.json').read_text(encoding='utf-8'))

    def test_retry_after_write_in_same_slot_protects_new_revision(self):
        with patch.object(od,'replicate',side_effect=OSError('destino temporariamente indisponível')):
            with self.assertRaises(OSError):server.onedrive_backup(self.config,now=self.now)
        first=Path(self.status()['local_copy']);original=od.digest(first)
        self.change()
        retry=server.onedrive_backup(self.config,now=self.now+dt.timedelta(minutes=1))
        self.assertEqual(self.revision(retry),self.revision(self.store.path))
        self.assertNotEqual(retry.name,first.name)
        self.assertEqual(od.digest(first),original,'A cópia anterior deve permanecer íntegra.')
        self.assertEqual(self.status()['marker'],backups.changes_marker(retry))
        following=server.onedrive_backup(self.config,now=self.now+dt.timedelta(minutes=31))
        self.assertEqual(following,retry)
        self.assertTrue(self.status()['skipped_unchanged'])

    def test_write_after_snapshot_is_not_claimed_as_protected(self):
        original=storage.copy_database
        def copy_then_write(source,target,**kwargs):
            original(source,target,**kwargs)
            self.change()
        with patch.object(storage,'copy_database',side_effect=copy_then_write):
            first=server.onedrive_backup(self.config,now=self.now)
        self.assertLess(self.revision(first),self.revision(self.store.path))
        self.assertEqual(self.status()['marker'],backups.changes_marker(first))
        self.assertNotEqual(self.status()['marker'],backups.changes_marker(self.store.path))
        later=server.onedrive_backup(self.config,now=self.now+dt.timedelta(minutes=31))
        self.assertEqual(self.revision(later),self.revision(self.store.path))
        self.assertFalse(self.status()['skipped_unchanged'])

    def test_new_generation_drill_ignores_even_newer_old_generation_file(self):
        old=od.make_local_snapshot(self.config,now=self.now)
        with self.store.db(True) as db:
            db.execute('UPDATE database_identity SET value=lower(hex(randomblob(16))) WHERE id=1')
        identity=backups.snapshot_metadata(self.store.path)['database_id']
        current=od.make_local_snapshot(self.config,now=self.now+dt.timedelta(hours=1))
        self.assertNotEqual(current.parent,old.parent)
        os.utime(old,(old.stat().st_atime,old.stat().st_mtime+3600))
        status=self.root/'drill.json'
        report=backups.restore_drill(old.parent,status,now=self.now,database_id=identity)
        self.assertTrue(report['ok'],report)
        self.assertEqual(Path(report['file']),current)
        self.assertEqual(report['database_id'],identity)
        self.assertFalse(backups.drill_due(status,self.now,database_id=identity))

    def test_no_current_generation_backup_does_not_pass_drill(self):
        old=od.make_local_snapshot(self.config,now=self.now)
        with self.store.db(True) as db:
            db.execute('UPDATE database_identity SET value=lower(hex(randomblob(16))) WHERE id=1')
        identity=backups.snapshot_metadata(self.store.path)['database_id']
        report=backups.restore_drill(old.parent,self.root/'drill.json',now=self.now,database_id=identity)
        self.assertFalse(report['ok'])
        self.assertEqual(report['file'],'')
        self.assertIn('base atual',report['detail'])

    def test_generation_change_invalidates_success_and_preserves_previous_status(self):
        server.onedrive_backup(self.config,now=self.now)
        runtime=server.runtime(self.config);status=runtime/'restore_drill.json'
        old_identity=backups.snapshot_metadata(self.store.path)['database_id']
        backups.restore_drill(self.store.path.parent/'backups',status,now=self.now,database_id=old_identity)
        with self.store.db(True) as db:
            db.execute('UPDATE database_identity SET value=lower(hex(randomblob(16))) WHERE id=1')
        identity=backups.snapshot_metadata(self.store.path)['database_id']
        self.assertTrue(backups.drill_due(status,self.now,database_id=identity))
        archive=self.root/'archive';archive.mkdir()
        backups.invalidate_status(self.store.path,archive=archive)
        self.assertTrue(self.status()['invalidated'])
        self.assertFalse(self.status()['ok'])
        self.assertTrue((archive/'status-anterior-onedrive_backup.json').is_file())
        self.assertTrue(backups.drill_due(status,self.now,database_id=identity))

    def test_missing_secondary_copy_is_repaired_without_business_changes(self):
        self.config['replica_secondary']=str(self.root/'replica-second')
        server.onedrive_backup(self.config,now=self.now)
        second=Path(self.status()['destinations'][1]['file']);second.unlink()
        server.onedrive_backup(self.config,now=self.now+dt.timedelta(minutes=31))
        self.assertTrue(second.is_file() or Path(self.status()['destinations'][1]['file']).is_file())
        self.assertFalse(self.status()['skipped_unchanged'])
        self.assertTrue(all(item['ok'] for item in self.status()['destinations']))

    def test_daily_retries_do_not_shorten_retention_in_days(self):
        names=['pcm-diario-20261202.sqlite3','pcm-diario-20261202-r001.sqlite3',
               'pcm-diario-20261202-r002.sqlite3','pcm-diario-20261201.sqlite3']
        self.assertEqual(backups.keep_daily(names,2,weeks=0,months=0),
                         {'pcm-diario-20261202-r002.sqlite3','pcm-diario-20261201.sqlite3'})


class ExplicitPageAccessTests(unittest.TestCase):
    def test_explicit_legacy_choice_does_not_gain_reliability(self):
        user=dict(role='gestor',permissions='[]',access=json.dumps(dict(pages=['curve'],utilities=[])))
        self.assertEqual(access.account_access(user)['pages'],['curve'])
        with self.assertRaises(PermissionError):access.authorize('POST','/api/reliability',user,{})

    def test_admin_explicit_pages_remain_independent(self):
        user=dict(role='administrador',permissions=json.dumps(['users','config','finance']),
                  access=access.normalize_access(dict(pages=['curve','finance','settings'],utilities=[]),'administrador'))
        self.assertEqual(set(access.account_access(user)['pages']),{'curve','finance','settings'})
        for route in ('/api/reliability','/api/costs','/api/layout'):
            with self.subTest(route=route),self.assertRaises(PermissionError):
                access.authorize('GET' if route=='/api/costs' else 'POST',route,user,{})

    def test_empty_legacy_access_keeps_role_defaults(self):
        user=dict(role='gestor',permissions='[]',access='')
        self.assertEqual(access.account_access(user)['pages'],access.default_pages('gestor',[]))


if __name__=='__main__':unittest.main()
