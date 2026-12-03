"""Regression tests for cutoff, revision conflict, transaction ownership and backup."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from app import activity_record, save_actual
from motor import group_progress, annual_calendar
from operational_execution import claims, require_free
from planning import Conflict
from storage import Store, encode
import recovery_check
import reliability


class Quality(unittest.TestCase):
    def test_cutoff_does_not_use_future_completion(self):
        start, end, now = datetime(2026,3,1), datetime(2026,3,3), datetime(2026,3,10)
        order = dict(os='1',equipment='A',motive='Corretiva não planejada',entered='2026-03-01T08:00',closed='2026-03-05T08:00',communicated=None,workshop='Oficina',agent='Agente',system='Motor',backlog_hours=0)
        r = reliability.compute([order],reliability.DEFAULT_SETTINGS,now,start=start,end=end,equipment_meta={'A':{'group':'G'}})
        self.assertEqual((r['failures'],r['open_failures'],r['stopped_hours']), (1,1,40))
        self.assertIsNone(r['mttr']); self.assertIsNone(r['months'][0]['mttr'])
        later = reliability.compute([order],reliability.DEFAULT_SETTINGS,now,start=start,end=now,equipment_meta={'A':{'group':'G'}})
        self.assertEqual(later['mttr'],96)

    def test_group_weekly_final_point_equals_curve(self):
        row=dict(id='A|1',fleet='A',group='G',backlog=8,slots=[dict(start='2026-11-23T07:30',weight=4),dict(start='2026-11-30T07:30',weight=4)])
        record=dict(status='Em andamento',pct=50,actual_start='2026-11-23T08:00',stamp='2026-11-30T12:00')
        result=group_progress([row],[row],{'A|1':record},date(2026,11,30),annual_calendar())['G']
        self.assertEqual(len(result['weekly']),6)
        self.assertEqual(result['weekly'][-1]['cut'],'2026-11-30')
        self.assertAlmostEqual(result['weekly'][-1]['deviation_pp'],100*(result['realized_hours']-result['planned_hours'])/result['denominator'],places=2)

    def test_25_writers_same_revision_one_commit_and_recovery(self):
        with TemporaryDirectory() as folder:
            path=Path(folder);store=Store(path/'office.sqlite3')
            with store.db(True) as db:
                db.execute('INSERT INTO activity VALUES(?,?,?,?)',('A|1','A','1',encode(dict(id='A|1',fleet='A',stage='1',group='G',sector='Mecânica',crew=1))))
            barrier=Barrier(25)
            def writer(i):
                barrier.wait(timeout=15)
                try:
                    with store.db(True,actor=f'QA-{i}') as db:
                        activity_record(db,'A|1',0)
                        save_actual(db,'A|1',0,dict(status='Em andamento',pct=i,actual_start='2026-11-30T08:00',people=['P']),f'QA-{i}')
                    return 'ok'
                except Conflict:
                    return 'conflict'
            with ThreadPoolExecutor(max_workers=25) as pool:
                outcomes=list(pool.map(writer,range(25)))
            self.assertEqual(outcomes.count('ok'),1);self.assertEqual(outcomes.count('conflict'),24)
            with store.db() as db:
                self.assertEqual(store.actual(db)['A|1']['version'],1)
                self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            backup=path/'backup.sqlite3';store.backup(backup)
            result=recovery_check.check(backup)
            self.assertEqual(result['counts']['actual'],1);self.assertEqual(result['foreign_key_violations'],0)

    def test_shared_claims_under_serialized_write(self):
        with TemporaryDirectory() as folder:
            store=Store(Path(folder)/'office.sqlite3')
            with store.db(True) as db:
                for fleet in ('A','B'):
                    db.execute('INSERT INTO activity VALUES(?,?,?,?)',(fleet+'|1',fleet,'1',encode(dict(id=fleet+'|1',fleet=fleet,stage='1',group='G'))))
            barrier=Barrier(2)
            def reserve(fleet):
                barrier.wait(timeout=10)
                try:
                    with store.db(True) as db:
                        ownership=list(claims(store.actual(db),{},clock='2026-11-30T09:00'))
                        require_free(ownership,['P'])
                        save_actual(db,fleet+'|1',0,dict(status='Em andamento',pct=0,actual_start='2026-11-30T08:00',people=['P']),'QA')
                    return 'ok'
                except ValueError:
                    return 'conflict'
            with ThreadPoolExecutor(max_workers=2) as pool:
                self.assertCountEqual(list(pool.map(reserve,['A','B'])),['ok','conflict'])

if __name__=='__main__': unittest.main()
