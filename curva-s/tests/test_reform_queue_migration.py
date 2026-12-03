"""Queue persistence survives schema upgrades, backups and concurrent snapshots."""
from contextlib import closing
from copy import deepcopy
from pathlib import Path
import json
import sqlite3
import unittest
from unittest.mock import patch

from app import task_data
from audit import record_event
import fleet_passport
import project_migration
import recovery_check
import state_read_cache
import storage
import test_routine_maintenance as fixtures


class QueueMigration(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Routine()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.store, self.path = self.fixture.store, self.fixture.path
        self.store.user('queue-test', 'queue-test-password-2026', 'gestor', permissions=['edit'])
        task = task_data(dict(fleet='A', stage='1', equipment='Trator A', group='Máquinas',
            sector='Mecânica', resource='Principal', required_box='M', os='1001', backlog=2,
            duration=2, crew=1, deps=[], **{'class': 'Trator'}))
        with self.store.db(True, actor='queue-test') as db:
            db.execute('INSERT INTO activity VALUES(?,?,?,?)',
                       (task['id'], task['fleet'], task['stage'], storage.encode(task)))
            db.execute('INSERT INTO actual VALUES(?,?,?)', ('A|1', 1, storage.encode(dict(
                status='Não iniciada', pct=0, actual_start='', actual_end='', notes='Preservar'))))
            db.execute('INSERT INTO baseline VALUES(?,?,?,?)', (1, '2026-11-30T07:00', 'queue-test',
                storage.encode(dict(rows=[dict(task, box='M', start='2027-03-12T07:30',
                    end='2027-03-12T09:30', people=['P'])], stays=[],
                    calendar=self.fixture.config['calendar'], resources=self.fixture.config['resources']))))

    def queue_data(self):
        return dict(fleet='A', activity='A|1', box='M', status='waiting', source='operator',
            queued_at='2026-11-30T08:00:00-03:00', reason='Aguardando atendimento',
            updated_at='2026-11-30T08:00:00-03:00', author='queue-test')

    def insert_wait(self, db):
        db.execute('INSERT INTO reform_queue VALUES(?,?,?)', ('A', 1, storage.encode(self.queue_data())))
        db.execute('INSERT INTO reform_queue_receipt VALUES(?,?,?,?,?,?)',
                   ('queue-test', 'queue-request-1', 'A', 'digest', '{"ok":true}', '2026-11-30T08:00:00-03:00'))

    def legacy_copy(self):
        target = self.path.with_name('schema20.sqlite3')
        self.store.backup(target)
        with closing(sqlite3.connect(target)) as db:
            db.execute('DROP TABLE reform_queue_receipt')
            db.execute('DROP TABLE reform_queue')
            db.execute('PRAGMA user_version=20')
            db.commit()
        return target

    def test_schema20_upgrade_preserves_business_values_and_starts_without_invented_waits(self):
        legacy = self.legacy_copy()
        before = recovery_check.content_hashes(legacy)
        with storage.readonly(legacy) as db:
            identity = self.store.identity(db)
        migrated = storage.Store(legacy)
        after = recovery_check.content_hashes(legacy)
        for table in ('activity', 'actual', 'baseline', 'users', 'location', 'entry_reservation', 'settings'):
            self.assertEqual(before[table], after[table], table)
        with migrated.db() as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], storage.SCHEMA_VERSION)
            self.assertEqual(migrated.identity(db), identity)
            self.assertEqual(db.execute('SELECT count(*) FROM reform_queue').fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT count(*) FROM reform_queue_receipt').fetchone()[0], 0)
            migration = dict(db.execute('SELECT * FROM schema_migration ORDER BY id DESC LIMIT 1').fetchone())
            self.assertEqual((migration['source'], migration['target']), (20, storage.SCHEMA_VERSION))
        snapshot = Path(migration['snapshot'])
        self.assertTrue(snapshot.is_file())
        with storage.readonly(snapshot) as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 20)
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='reform_queue'").fetchone())
        storage.Store(legacy)
        self.assertEqual(after, recovery_check.content_hashes(legacy))

    def test_backup_and_recovery_preserve_wait_and_replay_receipt(self):
        with self.store.db(True, actor='queue-test') as db:
            self.insert_wait(db)
        original = recovery_check.content_hashes(self.path)
        self.assertIn('reform_queue', original)
        self.assertIn('reform_queue_receipt', original)
        backup = self.path.with_name('queue-backup.sqlite3')
        self.store.backup(backup)
        self.assertEqual(original, recovery_check.content_hashes(backup))
        contents = backup.read_bytes()
        result = recovery_check.check(backup)
        self.assertEqual(result['foreign_key_violations'], 0)
        self.assertEqual(result['source_schema'], storage.SCHEMA_VERSION)
        self.assertEqual(result['target_schema'], storage.SCHEMA_VERSION)
        self.assertEqual(contents, backup.read_bytes())

    def test_recovery_detects_changed_queue_contents(self):
        with self.store.db(True) as db:
            self.insert_wait(db)
        backup = self.path.with_name('queue-check.sqlite3')
        self.store.backup(backup)
        digest = project_migration.digest(backup)
        original_migrate = project_migration.migrate_staged

        def altered_copy(target):
            result = original_migrate(target)
            with closing(sqlite3.connect(target)) as db:
                db.execute('UPDATE reform_queue SET version=version+1')
                db.commit()
            return result

        with patch.object(project_migration, 'migrate_staged', side_effect=altered_copy):
            with self.assertRaisesRegex(ValueError, 'Divergência no conteúdo'):
                recovery_check.check(backup)
        self.assertEqual(project_migration.digest(backup), digest)

    def test_wait_write_invalidates_cached_state_only_after_commit(self):
        def key():
            with self.store.db() as db:
                user = db.execute("SELECT * FROM users WHERE name='queue-test'").fetchone()
                return state_read_cache.key(db, user, self.fixture.clock)

        before = key()
        with self.store.db(True) as db:
            self.insert_wait(db)
        committed = key()
        self.assertEqual(before[0], committed[0])
        self.assertGreater(committed[1], before[1])
        with self.assertRaisesRegex(ValueError, 'rollback'):
            with self.store.db(True) as db:
                db.execute('UPDATE reform_queue SET version=version+1')
                raise ValueError('rollback')
        self.assertEqual(key(), committed)
        with self.store.db() as db:
            self.assertEqual(db.execute('SELECT version FROM reform_queue').fetchone()[0], 1)

    def test_old_schema_reader_refuses_new_database_without_modification(self):
        with self.store.db(True) as db:
            self.insert_wait(db)
        before = recovery_check.content_hashes(self.path)
        with patch.object(storage, 'SCHEMA_VERSION', 20):
            with self.assertRaisesRegex(ValueError, 'outra versão'):
                storage.Store(self.path)
        self.assertEqual(before, recovery_check.content_hashes(self.path))

    def test_fleet_history_exposes_queue_metadata_for_only_the_requested_fleet(self):
        with self.store.db(True, actor='queue-test') as db:
            record_event(db, 'Fila operacional de reforma', 'A', 'Incluiu na fila', None,
                         storage.encode(self.queue_data()))
            other = deepcopy(self.queue_data())
            other['fleet'] = 'B'
            record_event(db, 'Fila operacional de reforma', 'B', 'Retirou da fila', None,
                         json.dumps(other))
        with self.store.db() as db:
            events = fleet_passport.history(db, 'A', ['A|1'], [])['events']
        queued = [event for event in events if event['entity'] == 'Fila operacional de reforma']
        self.assertEqual(len(queued), 1)
        self.assertEqual(queued[0]['record_key'], 'A')
        self.assertEqual(queued[0]['actor'], 'queue-test')
        self.assertNotIn('data', queued[0])
        self.assertNotIn('before', queued[0])
        self.assertNotIn('after', queued[0])


if __name__ == '__main__':
    unittest.main()
