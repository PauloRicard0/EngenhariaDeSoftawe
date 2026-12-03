import sqlite3,tempfile,unittest
from pathlib import Path
from contextlib import closing
import storage
import recovery_check

class RecoveryCheck(unittest.TestCase):
    def test_copy_and_legacy(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);source=root/'original.sqlite3';store=storage.Store(source)
            backup=root/'backup.sqlite3';store.backup(backup)
            for version in (storage.SCHEMA_VERSION,12):
                if version==12:
                    with closing(sqlite3.connect(backup)) as db:
                        db.execute('DROP TABLE fleet_readiness');db.execute('PRAGMA user_version=12');db.commit()
                before=backup.read_bytes();result=recovery_check.check(backup)
                self.assertEqual(result['source_schema'],version);self.assertEqual(result['target_schema'],storage.SCHEMA_VERSION)
                self.assertGreaterEqual(result['content_tables_verified'],10);self.assertEqual(result['counts']['baseline'],0);self.assertEqual(result['foreign_key_violations'],0)
                self.assertEqual(backup.read_bytes(),before)
    def test_corrupt_and_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'bad.sqlite3'
            with self.assertRaises(ValueError):recovery_check.check(path)
            path.write_bytes(b'bad')
            with self.assertRaises(sqlite3.DatabaseError):recovery_check.check(path)
