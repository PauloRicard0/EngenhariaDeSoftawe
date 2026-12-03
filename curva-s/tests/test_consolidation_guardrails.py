"""Regression tests for common execution policy, HTTP framing and recoverability."""
import sqlite3
import tempfile
import unittest
from contextlib import closing
from email.message import Message
from pathlib import Path
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from execution_policy import actual_state
from http_transport import TransportMixin
from operational_state import ProjectionCache
from routine_api import needs_write
from storage import Store, verify_database, restore_database


class Guardrails(unittest.TestCase):
    def test_actual_chronology_shared(self):
        actual_state('Encerrada', 100, '2026-11-30', '2026-11-30T07:30')
        actual_state('Encerrada', 100, '2026-11-30T07:30', '2026-11-30T07:30')
        for start,end in [('2026-11-30T10:00','2026-11-30T09:00'), ('2026-12-01','2026-11-30'), ('2026-02-30','2026-11-30')]:
            with self.subTest(start=start,end=end), self.assertRaises(ValueError):
                actual_state('Encerrada',100,start,end)

    def test_bad_request_framing_closes_connection(self):
        for fields in ([], [('Content-Length','2'),('Content-Length','3')], [('Content-Length','+2')], [('Content-Length','2, 2')], [('Transfer-Encoding','chunked'),('Content-Length','2')]):
            headers=Message()
            for key,value in fields: headers[key]=value
            handler=SimpleNamespace(headers=headers,close_connection=False)
            with self.subTest(fields=fields),self.assertRaises(ValueError): TransportMixin.body_length(handler)
            self.assertTrue(handler.close_connection)
        headers=Message();headers['Content-Length']=' 10 '
        self.assertEqual(TransportMixin.body_length(SimpleNamespace(headers=headers)),10)

    def test_read_actions_and_rollback_previews(self):
        for action in ('agenda_preview','suggest','agenda_stage_alternatives'):
            self.assertFalse(needs_write('POST',action))
        for action in ('preview_routine','preview_rebook','rebook_alternatives','agenda_stage_save','start','finish','cc_finish'):
            self.assertTrue(needs_write('POST',action))
        self.assertFalse(needs_write('GET',None))

    def test_backup_rejects_orphans_without_overwriting_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'office.db';Store(path);destination=Path(tmp)/'restored.db'
            with closing(sqlite3.connect(path)) as db:
                from audit import attach
                attach(db,"Teste","2026-11-30T00:00:00+00:00")
                db.execute("INSERT INTO finance(activity,data) VALUES('absent','{}')")
                db.commit()
                self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
                with self.assertRaisesRegex(ValueError,'órfãs'): verify_database(db)
            with self.assertRaisesRegex(ValueError,'órfãs'):restore_database(path,destination)
            self.assertFalse(destination.exists())
            self.assertTrue(path.exists())

    def test_cache_clients_cannot_mutate_other_snapshots(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/'office.db');cache=ProjectionCache();calls=[]
            def build():calls.append(1);return {'rows':[1]}
            def client(i):
                with store.db() as db:
                    value=cache.get(store,db,0,1,datetime(2026,11,30,8),build)
                    value['rows'].append(i)
                    return value
            with ThreadPoolExecutor(max_workers=8) as pool:
                results=list(pool.map(client,range(32)))
            self.assertEqual(results,[{'rows':[1,i]} for i in range(32)])
            self.assertEqual(calls,[1])
