import tempfile
import unittest
from datetime import date
from pathlib import Path
from motor import annual_calendar, group_progress
from recovery_check import content_hashes
from storage import Store
import cost_center


class Consolidation(unittest.TestCase):
    def test_future_plan_is_not_zero_deviation_today(self):
        row = dict(id='F|1', fleet='F', group='G', backlog=8,
                   slots=[dict(start='2027-02-01T07:30', weight=8)])
        result = group_progress([row], [row], {}, date(2026, 11, 30), annual_calendar())
        self.assertTrue(all(p['deviation_pp'] is None for p in result['G']['weekly']))

    def test_recovery_compares_service_values_at_equal_row_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'office.sqlite3'
            store = Store(path)
            with store.db(True) as db:
                cost_center.ensure(db)
                db.execute("INSERT INTO cost_center VALUES('QA','Teste','',0)")
                db.execute("INSERT INTO cc_service VALUES('S','QA',1,'{}')")
            first = content_hashes(path)
            with store.db(True) as db:
                db.execute("UPDATE cc_service SET version=2")
            self.assertNotEqual(first['cc_service'], content_hashes(path)['cc_service'])

    def test_closed_stage_with_open_executor_session(self):
        from datetime import datetime
        from box_release import OFFICE_TZ
        from operational_insights import diagnostics
        state = dict(tasks=[dict(id='A|1', fleet='A', stage='1')],
                     actual={'A|1': dict(status='Encerrada', pct=100, actual_start='2026-11-16',
                                         actual_end='2026-11-17', executor_sessions=[dict(person='P')])})
        issues = diagnostics(state, datetime(2026, 11, 30, tzinfo=OFFICE_TZ))
        self.assertEqual([(i['activity'], i['severity']) for i in issues], [('A|1', 'critical')])
