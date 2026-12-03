"""Índices de desempenho do SQLite: criados em bancos novos e nos já existentes, e usados pelas consultas quentes."""
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import storage


def plan(db, sql, params=()):
    return ' | '.join(row[-1] for row in db.execute('EXPLAIN QUERY PLAN ' + sql, params))


class StorageIndexes(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'oficina.sqlite3'

    def names(self):
        with closing(sqlite3.connect(self.path)) as db:
            return {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='index'")}

    def test_new_and_existing_databases_get_the_indexes(self):
        storage.Store(self.path)
        expected = {'location_fleet_id', 'session_name', 'finance_activity', 'cost_line_key', 'cost_line_batch',
                    'actual_box_exit_deferred'}
        self.assertTrue(expected <= self.names())
        # Banco já na versão atual, criado antes destes índices: a abertura seguinte os recria sem migração.
        with closing(sqlite3.connect(self.path)) as db:
            for name in expected:
                db.execute(f'DROP INDEX {name}')
            db.commit()
        self.assertFalse(expected & self.names())
        storage.Store(self.path)
        self.assertTrue(expected <= self.names())

    def test_hot_queries_use_the_indexes(self):
        storage.Store(self.path)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertIn('location_fleet_id', plan(db, 'SELECT MAX(id) FROM location WHERE fleet=?', ('10',)))
            self.assertIn('session_name', plan(db, 'SELECT 1 FROM session WHERE name=?', ('admin',)))
            self.assertIn('finance_activity', plan(db, 'SELECT data FROM finance WHERE activity=?', ('A|1',)))
            self.assertIn('actual_box_exit_deferred',
                          plan(db, "SELECT 1 FROM actual WHERE json_extract(data,'$.box_exit_deferred')=1"))


if __name__ == '__main__':
    unittest.main()
