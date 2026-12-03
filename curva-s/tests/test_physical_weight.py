import unittest
from datetime import date
from motor import physical, annual_calendar

class PhysicalWeight(unittest.TestCase):
    def test_actual_hours_and_executor_do_not_change_weight(self):
        rows=[dict(id='L',backlog=4,slots=[]),dict(id='M',backlog=20,slots=[]),dict(id='E',backlog=8,slots=[]),dict(id='P',backlog=8,slots=[])]
        records={'L':dict(pct=100,actual_start='2026-11-23T08:00',actual_end='2026-11-23T11:00',people=['A']), 'M':dict(pct=100,actual_start='2026-11-23T08:00',actual_end='2026-11-24T16:00',people=['B'])}
        for end, people in [('2026-11-24T16:00',['B']),('2026-11-23T09:00',['C'])]:
            records['M'].update(actual_end=end,people=people)
            result=physical(rows,records,date(2026,11,25),annual_calendar(),include_plan=False)
            self.assertEqual(sum(result['real'].values())/result['denominator'],.6)
