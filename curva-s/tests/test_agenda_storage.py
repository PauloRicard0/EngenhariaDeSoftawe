import json, sqlite3, threading, unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import storage, agenda_storage, operational_agenda as agenda, recovery_check
from planning import Conflict
from test_operational_agenda import Agenda

class RelationalAgenda(unittest.TestCase):
    def setUp(self):
        self.f=Agenda();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.store=self.f.store
        self.f.call('agenda_enable',confirmed=True)
        self.f.call('agenda_save',fleet='A',date='2026-11-30')
    def test_relational_round_trip_and_audit(self):
        self.f.call('agenda_freeze',week='2026-11-30')
        with self.store.db() as db:
            conf,rev=self.store.config(db); state=conf[agenda.KEY]
            self.assertEqual(agenda_storage.load(db),state)
            self.assertNotIn(agenda.KEY,json.loads(db.execute('SELECT data FROM settings').fetchone()[0]))
            self.assertEqual(db.execute('SELECT count(*) FROM agenda_activity').fetchone()[0],2)
            self.assertEqual(db.execute('SELECT count(*) FROM agenda_executor').fetchone()[0],2)
            self.assertEqual(db.execute('SELECT count(*) FROM agenda_week_item').fetchone()[0],2)
            self.assertEqual(db.execute('SELECT count(*) FROM audit_event WHERE entity=? AND record_key=?',('Reserva operacional','A')).fetchone()[0],1)
            self.assertEqual(list(db.execute('PRAGMA foreign_key_check')),[])
        self.f.call('agenda_remove',fleet='A')
        with self.store.db() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM agenda_slot').fetchone()[0],0)
            self.assertEqual(db.execute('SELECT count(*) FROM agenda_week_item').fetchone()[0],2)
            self.assertEqual(db.execute('SELECT data FROM baseline').fetchone()[0],self.f.original)
    def test_real_legacy_migration_and_recovery(self):
        self.f.call('agenda_freeze',week='2026-11-30')
        target=Path(self.f.fixture.tmp.name)/'legacy14.sqlite3'
        with self.store.db() as db:expected,rev=self.store.config(db)
        self.store.backup(target)
        # Manufacture the previous representation, without adding business events.
        with sqlite3.connect(target) as db:
            db.execute('DROP TRIGGER audit_settings_update')
            db.execute('UPDATE settings SET data=?',(storage.encode(expected),))
            for t in ('agenda_week_item','agenda_week','agenda_slot','agenda_executor','agenda_activity','agenda_stay','agenda_reservation','agenda_meta'):db.execute('DROP TABLE '+t)
            db.execute('PRAGMA user_version=14')
        result=recovery_check.check(target)
        self.assertEqual(result['source_schema'],14);self.assertEqual(result['target_schema'],storage.SCHEMA_VERSION)
        migrated=storage.Store(target)
        with migrated.db() as db:
            self.assertEqual(migrated.config(db),(expected,rev))
            self.assertEqual(db.execute('SELECT data FROM baseline').fetchone()[0],self.f.original)
            self.assertIsNotNone(db.execute("SELECT 1 FROM sqlite_master WHERE name='audit_settings_update'").fetchone())
            self.assertEqual(list(db.execute('PRAGMA foreign_key_check')),[])
    def test_simultaneous_revision_and_capacity(self):
        with self.store.db() as db:rev=self.store.config(db)[1];identity=self.store.identity(db)
        barrier=threading.Barrier(2)
        def writer(value):
            barrier.wait()
            try:
                with self.store.db(True,actor='concurrent') as db:
                    agenda.handle(self.store,db,dict(action='agenda_pin',fleet='A',pinned=value,revision=rev,database_id=identity),'concurrent',lambda f:None,['plan'],self.f.clock,True)
                return 'saved'
            except Conflict:return 'conflict'
        with ThreadPoolExecutor(2) as pool:results=list(pool.map(writer,[True,False]))
        self.assertCountEqual(results,['saved','conflict'])
        with self.store.db() as db:self.assertEqual(self.store.config(db)[1],rev+1)
