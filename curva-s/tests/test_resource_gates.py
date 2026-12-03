"""Conflitos entre programação, execução física e fontes automáticas."""
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch

import data_sources
from admission_staff import check_execution_crew
from executor_exclusivity import busy_roster
from routine_maintenance import uncertain_visits
from storage import Store, encode
from test_admission_staff import task, config
from test_v1261_features import workbook, ROWS


class ResourceGates(unittest.TestCase):
    def test_future_start_does_not_hold_current_crew(self):
        record=dict(status='Em andamento',actual_start='2026-11-30T10:00',people=['P'])
        self.assertEqual(busy_roster(record,clock='2026-11-30T08:00'),set())
        self.assertEqual(busy_roster(record,clock='2026-11-30T10:00'),{'P'})

    def test_personal_shift_and_absence(self):
        cfg=config([dict(id='P',team='EQ',shifts=[['06:00','09:00']])])
        job=task('A|1')
        check_execution_crew(cfg,job,{'P'},datetime(2026,11,25,8))
        with self.assertRaisesRegex(ValueError,'jornada'):
            check_execution_crew(cfg,job,{'P'},datetime(2026,11,25,10))
        cfg['resources']['absences']=[dict(person='P',start='2026-11-25',end='2026-11-25')]
        with self.assertRaisesRegex(ValueError,'escala'):
            check_execution_crew(cfg,job,{'P'},datetime(2026,11,25,8))

    def test_releasing_impediment_respects_entry_hold(self):
        from test_routine_maintenance import Routine
        case=Routine();case.setUp();self.addCleanup(case.doCleanups)
        order=case.action(case.save(case.payload()),'start')
        order=case.action(order,'progress',pct=20,impediment='Peças')
        with case.store.db(True) as db:
            db.execute('INSERT INTO activity VALUES(?,?,?,?)',('B|1','B','1',encode(task('B|1'))))
            location=db.execute("INSERT INTO location(fleet,author,stamp,box) VALUES('B','Teste','2026-11-30T08:00','E') RETURNING id").fetchone()[0]
            db.execute('INSERT INTO entry_reservation VALUES(?,?,?)',(location,'B|1',encode(['P'])))
        with self.assertRaisesRegex(ValueError,'ocupado'):
            case.action(order,'progress',pct=21,impediment='')
        with case.store.db() as db:
            holds=list(uncertain_visits(db,case.clock.replace(hour=12),date(2026,11,30),date(2026,12,1)))
            self.assertEqual([(x['fleet'],x['box'],x['people']) for x in holds],[('A','M',[])])

    def test_source_change_discards_old_download(self):
        with tempfile.TemporaryDirectory() as folder:
            store=Store(Path(folder)/'test.db')
            cfg=dict(enabled=True,mode='folder',path='A.xlsx',interval=60)
            with store.db(True) as db:
                data_sources.save(db,'os',cfg)
            def switch(*args,**kwargs):
                with store.db(True) as db:
                    data_sources.save(db,'os',{**cfg,'path':'B.xlsx'})
                return workbook(ROWS)
            with patch.object(data_sources,'fetch',switch):
                data_sources.run(store,'os')
            with store.db() as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM work_order').fetchone()[0],0)
                self.assertEqual(data_sources._row(db,'os')[1],{})


