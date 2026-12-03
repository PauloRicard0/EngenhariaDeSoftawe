import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import storage, app, pcm_homologacao, recovery_check
from contextlib import closing
import sqlite3

class Safety(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.source=self.root/'original.db';self.store=storage.Store(self.source)
    def test_audit_replay_is_bound_to_actor_and_activity(self):
        req='replay-0001-aaaa-bbbb'
        with self.store.db(True,actor='alice') as db:
            db.execute('INSERT INTO activity VALUES(?,?,?,?)',('A|1','A','1','{}'))
            app.save_actual(db,'A|1',0,{'pct':10,'request_id':req},'alice')
        with self.store.db(True,actor='bob') as db:
            app.save_actual(db,'A|1',1,{'pct':20,'request_id':req},'bob')
        with self.store.db() as db:
            self.assertTrue(app.processed_actual(db,'A|1','alice',req))
            self.assertFalse(app.processed_actual(db,'A|1','bob',req))
            self.assertFalse(app.processed_actual(db,'B|1','alice',req))
            self.assertEqual(self.store.actual(db)['A|1']['pct'],20)
    def test_homologation_migrates_legacy_and_disables_original_user(self):
        self.store.user('admin','password-original-2026','administrador')
        src=self.root/'backup.db';self.store.backup(src)
        with closing(sqlite3.connect(src)) as db:
            db.execute('DROP TABLE fleet_readiness');db.execute('PRAGMA user_version=12');db.commit()
        original=src.read_bytes();target=self.root/'dados_homologacao'/'hom.db'
        with patch.object(pcm_homologacao,'ROOT',self.root):
            pcm_homologacao.prepare(src,target,'password-test-2026')
        self.assertEqual(src.read_bytes(),original)
        with storage.readonly(src) as old, storage.readonly(target) as new:
            self.assertNotEqual(old.execute('SELECT value FROM database_identity').fetchone(),new.execute('SELECT value FROM database_identity').fetchone())
            self.assertEqual(new.execute('PRAGMA user_version').fetchone()[0],storage.SCHEMA_VERSION)
            self.assertEqual(new.execute("SELECT active FROM users WHERE name='admin'").fetchone()[0],0)
            self.assertEqual(new.execute("SELECT active FROM users WHERE name='pcm-homologacao'").fetchone()[0],1)
    def test_content_check_detects_same_count_different_values(self):
        a=self.root/'a.db';self.store.backup(a)
        with self.store.db(True) as db:
            db.execute("UPDATE settings SET revision=revision+1")
        b=self.root/'b.db';self.store.backup(b)
        self.assertEqual(recovery_check.counts(a),recovery_check.counts(b))
        self.assertNotEqual(recovery_check.content_hashes(a)['settings'],recovery_check.content_hashes(b)['settings'])
