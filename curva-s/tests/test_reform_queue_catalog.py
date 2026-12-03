"""Archived/reset catalogue identities must not resurrect an old queue episode."""
import json
import unittest

from app import task_data
import catalog
from planning import Conflict
from storage import encode
import test_routine_maintenance as fixtures


class QueueCatalogue(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Routine()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.store, self.config = self.fixture.store, self.fixture.config
        self.task = task_data(dict(fleet='A', stage='1', equipment='Trator A', group='Máquinas',
            sector='Mecânica', resource='Principal', required_box='', os='1001', backlog=2,
            duration=2, crew=1, deps=[], **{'class': 'Trator'}))
        self.wait = dict(fleet='A', activity='A|1', box='M', status='waiting', source='operator',
                        queued_at='2026-11-30T08:00:00-03:00', reason='Aguardando atendimento', active=True)
        with self.store.db(True, actor='catalog-test') as db:
            db.execute('INSERT INTO activity VALUES(?,?,?,?)', ('A|1', 'A', '1', encode(self.task)))
            db.execute('INSERT INTO reform_queue VALUES(?,?,?)', ('A', 1, encode(self.wait)))

    def row(self):
        with self.store.db() as db:
            raw = db.execute("SELECT * FROM reform_queue WHERE fleet='A'").fetchone()
            return {**json.loads(raw['data']), 'version': raw['version']}

    def test_archive_and_restore_do_not_reactivate_retired_wait(self):
        with self.store.db(True, actor='catalog-test') as db:
            catalog.change_archive(db, self.config, [self.task], None, {}, 'activity', 'A|1', False)
        closed = self.row()
        self.assertEqual(closed['status'], 'closed')
        self.assertEqual(closed['queued_at'], self.wait['queued_at'])
        self.assertGreater(closed['version'], 1)
        with self.store.db(True, actor='catalog-test') as db:
            conf, _ = self.store.config(db)
            catalog.change_archive(db, conf, self.store.tasks(db, include_archived=True),
                                   None, {}, 'activity', 'A|1', True)
        self.assertEqual(self.row(), closed)
        with self.store.db() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM audit_event WHERE entity='Fila operacional de reforma' AND record_key='A'").fetchone()[0], 1)

    def test_catalogue_reset_preserves_closed_wait_and_never_reopens_it_for_reused_id(self):
        with self.store.db(True, actor='catalog-test') as db:
            status = catalog.reset_status(db, self.config, [self.task], {})
            self.assertFalse(status['reason'])
            catalog.reset(db, self.config, [self.task], status, 'backup-confirmado.sqlite3')
        closed = self.row()
        self.assertEqual(closed['status'], 'closed')
        with self.store.db(True, actor='catalog-test') as db:
            db.execute('INSERT INTO activity VALUES(?,?,?,?)', ('A|1', 'A', '1', encode(self.task)))
        self.assertEqual(self.row(), closed)

    def test_partial_box_retirement_closes_affected_wait(self):
        with self.store.db(True, actor='catalog-test') as db:
            status, settings, changes = catalog.partial_retirement(
                db, self.config, [self.task], [], None, {}, ('boxes',))
            self.assertFalse(status['reason'])
            catalog.retire_parts(db, status, settings, changes, 'backup-confirmado.sqlite3')
        self.assertEqual(self.row()['status'], 'closed')

    def test_rejected_archive_leaves_wait_and_clock_unchanged(self):
        successor = {**self.task, 'id': 'A|2', 'stage': '2', 'deps': ['A|1']}
        before = self.row()
        with self.assertRaises(Conflict):
            with self.store.db(True, actor='catalog-test') as db:
                catalog.change_archive(db, self.config, [self.task, successor], None, {},
                                       'activity', 'A|1', False)
        self.assertEqual(self.row(), before)


if __name__ == '__main__':
    unittest.main()
