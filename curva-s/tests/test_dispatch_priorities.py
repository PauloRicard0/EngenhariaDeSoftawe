import unittest
from datetime import timedelta
from test_engine import START, job, resources
from motor import annual_calendar, schedule


class DispatchPriorities(unittest.TestCase):
    def calculate(self, jobs, people, capacity=2):
        roster=resources()
        roster['teams'][0]['capacity']=capacity
        roster['people']=people
        return schedule(jobs,roster,annual_calendar(),START,START+timedelta(days=7),allow_late=True)

    def test_primary_work_precedes_higher_ranked_support(self):
        tasks=[job('A',priority=9),job('B',**{'class':'Tratores'})]
        plan=self.calculate(tasks,[dict(id='Ana',team='M',classes=['Tratores'],secondary_classes=['C'])])
        rows={r['fleet']:r for r in plan['rows']}
        self.assertLessEqual(rows['B']['end'],rows['A']['start'])

    def test_primary_after_wash_holds_long_support_but_allows_short_support(self):
        for duration in (1,6):
            with self.subTest(duration=duration):
                tasks=[job('A',duration=duration,priority=9),job('B',sector='Elétrica',duration=2,preparation=True,**{'class':'Tratores'}),
                       job('B','2',deps=['B|1'],**{'class':'Tratores'})]
                plan=self.calculate(tasks,[dict(id='Ana',team='M',classes=['Tratores'],secondary_classes=['C']),
                                           dict(id='Leo',team='E')])
                rows={r['id']:r for r in plan['rows']}
                if duration==1:
                    self.assertLessEqual(rows['A|1']['end'],rows['B|2']['start'])
                else:
                    self.assertGreaterEqual(rows['A|1']['start'],rows['B|2']['end'])

    def test_class_deadline_alert_shows_competing_fleet_and_team_load(self):
        tasks=[job('A',duration=8,priority=9),job('B',latest=str(START),duration=4,**{'class':'Tratores'})]
        plan=self.calculate(tasks,[dict(id='Ana',team='M',classes=['C']),dict(id='Bia',team='M',classes=['Tratores'])],1)
        alert=next(a for a in plan['deadline_alerts'] if a['cls']=='Tratores')
        self.assertEqual((alert['needed'],alert['available'],alert['competing']),(4,0,['A']))
        self.assertIn('1/1 vagas ocupadas',plan['capacity_details']['B|1'])
