"""Regression of SQLite URI parsing on Windows UNC paths; no SMB access required."""
import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path, PureWindowsPath
from unittest.mock import patch
import storage
import project_migration


class DatabaseUri(unittest.TestCase):
    def test_unc_ip(self):
        p = PureWindowsPath(r'\\10.99.0.2\Share\GESTÃO #1%\backup.sqlite3')
        self.assertEqual(storage.database_uri(p), 'file:////10.99.0.2/Share/GEST%C3%83O%20%231%25/backup.sqlite3?mode=ro')

    def test_unc_hostname_rw(self):
        p = PureWindowsPath(r'\\fileserver\backup\copia.sqlite3')
        self.assertEqual(storage.database_uri(p, mode='rw'), 'file:////fileserver/backup/copia.sqlite3?mode=rw')

    def test_drive_letter(self):
        self.assertEqual(storage.database_uri(PureWindowsPath(r'C:\PCM\a #%.sqlite3')), 'file:///C:/PCM/a%20%23%25.sqlite3?mode=ro')

    def test_original_error_reproduced(self):
        with storage.closing(sqlite3.connect(':memory:')) as db:
            if any('ALLOW_URI_AUTHORITY' in r[0] for r in db.execute('pragma compile_options')):
                self.skipTest('SQLite build accepts URI authorities')
        p = PureWindowsPath(r'\\10.99.0.2\Share\backup.sqlite3')
        with self.assertRaisesRegex(sqlite3.OperationalError, 'invalid uri authority'):
            sqlite3.connect(p.as_uri()+'?mode=ro', uri=True)

    def test_readonly_uses_corrected_uri(self):
        p = PureWindowsPath(r'\\fileserver\backup\copia.sqlite3')
        with patch.object(storage.sqlite3,'connect') as connect:
            with storage.readonly(p):
                connect.assert_called_once_with('file:////fileserver/backup/copia.sqlite3?mode=ro',uri=True)

    def test_real_sqlite_empty_authority_and_readonly(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)/'cópia #% 1.sqlite3'
            storage.Store(p)
            # Exercise actual SQLite parsing with an empty authority and a double-slash path.
            uri = 'file:/' + p.resolve().as_uri()[5:] if p.anchor == '/' else p.resolve().as_uri()
            with storage.closing(sqlite3.connect(uri+'?mode=ro', uri=True)) as db:
                storage.verify_database(db)
                with self.assertRaises(sqlite3.OperationalError):
                    db.execute('DELETE FROM database_identity')
            backup = Path(t)/'cópia final.sqlite3'
            project_migration.snapshot(p,backup)
            before = hashlib.sha256(backup.read_bytes()).digest()
            with storage.readonly(backup) as db:
                storage.verify_database(db)
            self.assertEqual(before,hashlib.sha256(backup.read_bytes()).digest())

    def test_no_file_created_for_missing_source(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'missing.sqlite3'
            with self.assertRaises(sqlite3.OperationalError):
                storage.readonly(p)
            self.assertFalse(p.exists())

    def test_reject_unsafe_mode(self):
        with self.assertRaises(ValueError): storage.database_uri(Path('a.db'),mode='rwc')
