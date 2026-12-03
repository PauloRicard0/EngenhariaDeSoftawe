import tempfile
import unittest
from pathlib import Path
from datetime import datetime
from storage import Store, encode, SCHEMA_VERSION
from app import latest_positions
from box_time import box_times
from box_release import AUTO_ENTRY, AUTO_EXIT
from motor import annual_calendar
import movement_audit as audit
from access import authorize

class MovementAudit(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.store=Store(Path(self.tmp.name)/'test.sqlite3')
        with self.store.db(True) as db:
            for author,stamp,box in [('Analista','2026-11-23T07:30:00-03:00','A'),(AUTO_EXIT,'2026-11-23T08:00:00-03:00',''),(AUTO_ENTRY,'2026-11-23T08:00:00-03:00','B'),(AUTO_EXIT,'2026-11-23T08:02:00-03:00',''),('Analista','2026-11-23T09:00:00-03:00','C')]:
                db.execute('INSERT INTO location(fleet,author,stamp,box) VALUES(?,?,?,?)',('2049',author,stamp,box))
    def apply(self, db, op, ids, **fields):
        return audit.correct(db,dict(fleet='2049',operation=op,ids=ids,reason='Conferência física',revision=audit.revision(audit.events(db,'2049')),**fields),'admin','2026-11-25T20:00:00-03:00')
    def test_invalidated_visit_excluded_from_history_and_positions(self):
        with self.store.db(True) as db:
            self.assertEqual(self.apply(db,'invalidate',[3]),2)
            self.assertEqual([r['id'] for r in db.execute('SELECT * FROM location_effective ORDER BY id')],[1,2,5])
            self.assertEqual(db.execute('SELECT count(*) FROM location').fetchone()[0],5)
            self.assertEqual(latest_positions(db)['2049']['box'],'C')
            result=box_times({'2049'},None,db.execute('SELECT fleet,box,stamp FROM location_effective ORDER BY id'),annual_calendar(),datetime(2026,11,25,10),detail=True)
            self.assertNotIn('B',[r['box'] for r in result['fleets']['2049']])
            self.assertEqual(db.execute("SELECT count(*) FROM audit_event WHERE entity='Correção de movimentação'").fetchone()[0],2)
    def test_invalidate_current_returns_to_queue(self):
        with self.store.db(True) as db:
            self.apply(db,'invalidate',[5]); self.assertEqual(latest_positions(db)['2049']['box'],'')
    def test_confirm_preserves_original_and_hides_alert(self):
        with self.store.db(True) as db:
            before=audit.inspect(db,'2049'); self.assertEqual(before['fleets'][0]['suspect'],1)
            self.apply(db,'confirm',[1,3]); after=audit.inspect(db,'2049'); self.assertEqual(after['fleets'][0]['suspect'],0)
            self.assertEqual(db.execute('SELECT author FROM location WHERE id=3').fetchone()[0],AUTO_ENTRY)
    def test_adjust_both_times(self):
        with self.store.db(True) as db:
            self.apply(db,'adjust',[3],entry='2026-11-23T08:10',exit='2026-11-23T08:30')
            visit=audit.inspect(db,'2049')['visits'][1]; self.assertEqual(visit['entry'],'2026-11-23T11:10:00+00:00'); self.assertEqual(visit['exit'],'2026-11-23T11:30:00+00:00')
    def test_reject_out_of_order_and_future(self):
        with self.store.db(True) as db:
            for entry in ('2026-11-23T10:00','2026-11-27T10:00'):
                with self.assertRaises(ValueError): self.apply(db,'adjust',[3],entry=entry)
            self.assertEqual(db.execute('SELECT count(*) FROM location_correction').fetchone()[0],0)
    def test_stale_revision(self):
        with self.store.db(True) as db:
            rev=audit.revision(audit.events(db,'2049')); self.apply(db,'confirm',[3])
            with self.assertRaises(ValueError): audit.correct(db,dict(fleet='2049',revision=rev,operation='invalidate',ids=[3],reason='x'),'admin','2026-11-25T20:00:00-03:00')
    def test_migration(self):
        with self.store.db(True) as db:
            db.execute('DROP VIEW location_effective'); db.execute('DROP TABLE location_correction'); db.execute('PRAGMA user_version=10')
        migrated=Store(self.store.path)
        with migrated.db() as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],SCHEMA_VERSION)
            self.assertEqual(db.execute('SELECT count(*) FROM location_effective').fetchone()[0],5)
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
    def test_permissions(self):
        with self.assertRaises(PermissionError): authorize('POST','/api/location-audit',dict(role='planejador',permissions=encode(['config'])),{})
    def test_direct_transfer_not_erased(self):
        with self.store.db(True) as db:
            db.execute('INSERT INTO location(fleet,author,stamp,box) VALUES(?,?,?,?)',('2049','Analista','2026-11-23T10:00:00-03:00','D'))
            with self.assertRaises(ValueError): self.apply(db,'adjust',[5],exit='2026-11-23T09:30')
            self.apply(db,'invalidate',[5]); self.assertEqual(latest_positions(db)['2049']['box'],'D')

from test_scope import ScopeFixture
from datetime import timedelta, timezone

class MovementHTTP(ScopeFixture, unittest.TestCase):
    def test_admin_audit_and_invalidate_through_api(self):
        with self.store.db(True) as db:
            base,_=self.store.baselines(db)
            box=base['plan']['rows'][0]['box']
            stamp=(datetime.now(timezone.utc)-timedelta(days=1)).isoformat()
            row=db.execute('INSERT INTO location(fleet,author,stamp,box) VALUES(?,?,?,?) RETURNING id',('10',AUTO_ENTRY,stamp,box)).fetchone()
            key=row['id']
        status, body=self.request(self.admin,'location-audit',{'fleet':'10'}); self.assertEqual(status,200,body)
        self.assertTrue(body['visits'][0]['flags'])
        self.assertEqual(self.request(self.login('grupoa'),'location-audit',{'fleet':'10'})[0],403)
        status, result=self.request(self.admin,'location-audit',dict(fleet='10',revision=body['revision'],operation='invalidate',ids=[key],reason='Não ocorreu fisicamente'))
        self.assertEqual(status,200,result); self.assertTrue(result['visits'][0]['invalid'])
        state=self.request(self.admin,'state')[1]; self.assertNotIn('10',state['positions'])
        with self.store.db() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM location').fetchone()[0],1)
            base,_=self.store.baselines(db); self.assertEqual(base['id'],self.approved)
