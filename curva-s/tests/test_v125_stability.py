"""Regression tests for explicit presence, read cache and durable SQLite state."""
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from maintenance_balance import revised_hours, remaining_hours
from operational_state import ProjectionCache, baseline_reference
from storage import Store, encode, restore_database
from app import settle_boxes
from test_admission_staff import Staff, queue


class Stability(unittest.TestCase):
    def test_manual_balance(self):
        self.assertEqual(remaining_hours(40, {'pct':60}),16)
        self.assertEqual(remaining_hours(40, {'pct':60,'remaining_hours':32}),32)
        self.assertEqual(remaining_hours(40, {'pct':60,'remaining_hours':''}),16)
        self.assertEqual(remaining_hours(40, {'status':'Encerrada','remaining_hours':32}),0)
        for value in ('nan', 'inf', -1, 0, True, 'invalid'):
            with self.assertRaises(ValueError): revised_hours(value)
    def test_completion_never_moves_fleet(self):
        with TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/'test.db')
            with store.db(True) as db:
                db.execute('INSERT INTO location(fleet,author,stamp,box) VALUES(?,?,?,?)',('A','Teste','2026-11-25T08:00','B1'))
                cfg,_=store.config(db)
                self.assertEqual(settle_boxes(db,store,cfg,concluded='A'),([],{}))
                self.assertEqual(db.execute('SELECT box FROM location').fetchone()[0],'B1')
    def test_priority_shared_crew(self):
        q=queue();q['B2']['operational'][0]['group_priority']=10
        q=Staff().setup_staff().decorate(q)
        self.assertTrue(q['B2']['operational'][0]['can_enter'])
        self.assertFalse(q['B1']['operational'][0]['can_enter'])
    def test_reference_is_not_mutated(self):
        base={'plan':{'rows':[{'id':'A','people':['P1','P2'],'start':'2026-11-25'}]}}
        ref=baseline_reference(base)
        self.assertEqual(ref['plan']['rows'][0]['people'],[])
        self.assertEqual(ref['plan']['rows'][0]['crew'],2)
        self.assertEqual(base['plan']['rows'][0]['people'],['P1','P2'])
    def test_cache_invalidation_and_copy(self):
        with TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/'test.db');cache=ProjectionCache();calls=[]
            stamp=datetime(2026,11,25,8)
            def build():calls.append(1);return {'value':[1]}
            with store.db() as db:
                first=cache.get(store,db,0,1,stamp,build);first['value'].append(2)
                self.assertEqual(cache.get(store,db,0,1,stamp,build),{'value':[1]})
            self.assertEqual(len(calls),1)
            with store.db(True) as db:
                db.execute('INSERT INTO location(fleet,author,stamp,box) VALUES(?,?,?,?)',('A','Teste','2026-11-25T08:00','B1'))
            with store.db() as db:cache.get(store,db,0,1,stamp,build)
            self.assertEqual(len(calls),2)
    def test_concurrent_writes_backup_restore_reopen(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);store=Store(root/'test.db')
            original=encode({'rows':[{'id':'A','start':'2026-12-01'}]})
            with store.db(True) as db:db.execute('INSERT INTO baseline(approved,author,data) VALUES(?,?,?)',('2026-11-25','Teste',original))
            def write(i):
                with store.db(True) as db:db.execute('UPDATE settings SET revision=revision+1')
            with ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(write,range(40)))
            store.backup(root/'backup.db');restore_database(root/'backup.db',root/'restored.db')
            reopened=Store(root/'restored.db')
            with reopened.db() as db:
                self.assertEqual(db.execute('SELECT revision FROM settings').fetchone()[0],40)
                self.assertEqual(db.execute('SELECT data FROM baseline').fetchone()[0],original)
                self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
                self.assertFalse(db.execute('PRAGMA foreign_key_check').fetchall())

if __name__=='__main__':unittest.main()
