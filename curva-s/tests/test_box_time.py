import unittest
from datetime import datetime

from box_time import box_times
from motor import annual_calendar


def movement(box, stamp, fleet='100'):
    return dict(fleet=fleet, box=box, stamp=stamp)


class BoxTime(unittest.TestCase):
    def test_continuous_office_measures_exactly_24_hours_through_holidays_and_weekends(self):
        from box_time import add_working_hours
        from freshness import working_hours
        calendar = {**annual_calendar(),'open_24h':True,'holidays':['2026-11-28']}
        start = datetime(2026,11,27,23,59)
        end = datetime(2026,11,28,23,59)
        self.assertEqual(working_hours(start,end,calendar),24)
        self.assertEqual(add_working_hours(start,24,calendar),end)
        result=box_times({'100'},None,[movement('A',start.isoformat())],calendar,end,detail=True)
        self.assertEqual(result['hours_per_day'],24)
        self.assertEqual(result['fleets']['100'][0]['actual_days'],1)

    def test_night_office_before_midnight_and_next_morning_measures_one_shift(self):
        from box_time import add_working_hours
        from freshness import working_hours
        calendar={**annual_calendar(),'shifts':[['22:00','06:00']]}
        start=datetime(2026,11,23,22)
        end=datetime(2026,11,24,6)
        self.assertEqual(working_hours(start,end,calendar),8)
        self.assertEqual(add_working_hours(start,8,calendar),end)
        calendar['holidays'].append('2026-11-24')
        self.assertEqual(working_hours(start,end,calendar),2)

    def test_planned_stays_and_recorded_transfers_share_the_approved_calendar(self):
        calendar = annual_calendar()
        calendar['holidays'] = ['2026-11-23']
        wash = dict(fleet='100', id='100|1', box='Lavagem', start='2026-11-20T07:30', end='2026-11-20T11:30')
        repair = dict(fleet='100', id='100|2', box='Caldeiraria', start='2026-11-20T12:30', end='2026-11-24T09:30')
        plan = dict(rows=[wash, repair], calendar=calendar, stays=[{key: repair[key] for key in ('fleet','box','start','end')}])
        movements = [movement('Lavagem', '2026-11-20T10:30:00+00:00'),
                     movement('Caldeiraria', '2026-11-20T15:30:00+00:00'),
                     movement('Caldeiraria', '2026-11-20T18:30:00+00:00')]
        result = box_times({'100'}, plan, movements, annual_calendar(), datetime(2026,11,24,11,30), detail=True)
        self.assertEqual(result['hours_per_day'], 8)
        wash, repair = result['fleets']['100']
        self.assertEqual(wash['planned_start'],'2026-11-20T07:30:00')
        self.assertEqual(repair['planned_start'],'2026-11-20T12:30:00')
        self.assertEqual((repair['box'],repair['active'],repair['planned_days'],repair['actual_days']),
                         ('Caldeiraria',True,.75,1))
        self.assertEqual(repair['visits'],[dict(entry='2026-11-20T12:30:00',exit=None,days=1)])
        self.assertEqual((wash['box'],wash['active'],wash['planned_days'],wash['actual_days']),
                         ('Lavagem',False,.5,.5))
        self.assertEqual(wash['visits'][0]['exit'],'2026-11-20T12:30:00')
        compact = box_times({'100'}, plan, movements, calendar, datetime(2026,11,24,11,30), detail=False)
        self.assertEqual(compact['fleets']['100'],[dict(box='Caldeiraria',active=True,planned_days=.75,actual_days=1)])

    def test_return_to_same_box_adds_visits_without_counting_time_outside(self):
        calendar = annual_calendar()
        movements = [movement('A', '2026-11-20T07:30'),movement('', '2026-11-20T09:30'),
                     movement('A', '2026-11-23T07:30'),movement('', '2026-11-23T09:30')]
        result = box_times({'100'}, None, movements, calendar, datetime(2026,11,24), detail=True)
        box = result['fleets']['100'][0]
        self.assertEqual((box['planned_days'],box['actual_days'],box['active']),(None,.5,False))
        self.assertEqual([item['days'] for item in box['visits']],[.25,.25])
        self.assertEqual(box_times({'100'},None,movements,calendar,datetime(2026,11,24),detail=False)['fleets']['100'],[])

    def test_unregistered_occupancy_is_missing_and_long_visits_are_not_truncated(self):
        calendar = annual_calendar()
        plan = dict(calendar=calendar,rows=[dict(fleet='200',id='200|1',box='A',
                                                start='2026-11-23T07:30',end='2026-11-23T11:30')])
        elapsed = box_times({'100','200'},plan,[movement('A','2026-06-01T07:30')],
                            calendar,datetime(2026,11,24),detail=True)['fleets']
        self.assertGreater(elapsed['100'][0]['actual_days'],100)
        self.assertIsNone(elapsed['200'][0]['actual_days'])
        self.assertEqual(elapsed['200'][0]['planned_days'],.5)


class CurrentBoxPermanence(unittest.TestCase):
    def test_current_visit_and_holiday(self):
        from box_time import current_box_permanence
        calendar = annual_calendar()
        calendar['holidays'] = ['2026-11-23']
        plan = dict(calendar=calendar, rows=[dict(fleet='100', id='100|1', box='A', start='2026-11-20T07:30', end='2026-11-24T09:30')])
        movements = [movement('A','2026-11-19T07:30'),movement('','2026-11-19T11:30'),
                     movement('A','2026-11-20T12:30'),movement('A','2026-11-24T08:00')]
        record = current_box_permanence(plan, movements, calendar, datetime(2026,11,24,11,30))['100']
        self.assertEqual(record['entry'], '2026-11-20T12:30:00')
        self.assertEqual(record['actual_days'], 1)
        self.assertEqual(record['actual_hours'], 8)
        self.assertEqual(record['planned_hours'], 10)
        self.assertEqual(record['reference_reason'], 'matched')
        self.assertEqual(record['planned_days'], 1.25)
        self.assertEqual(record['planned_end'], '2026-11-24T09:30:00')

    def test_unmatched_multiple_visits_and_departed(self):
        from box_time import current_box_permanence
        calendar = annual_calendar()
        plan = dict(calendar=calendar, rows=[dict(fleet='100',id=f'100|{i}',box='A',start=f'2026-11-{d}T07:30',end=f'2026-11-{d}T11:30') for i,d in enumerate([20,24])])
        movements = [movement('A','2026-11-25T07:30'),movement('A','2026-11-25T07:30','200'),movement('','2026-11-25T08:00','200')]
        rows = current_box_permanence(plan,movements,calendar,datetime(2026,11,25,11,30))
        self.assertEqual(set(rows),{'100'})
        self.assertIsNone(rows['100']['planned_days'])
        self.assertIsNone(rows['100']['planned_hours'])
        self.assertEqual(rows['100']['reference_reason'], 'ambiguous_visit')
        self.assertEqual(rows['100']['candidate_count'], 2)
        self.assertEqual(rows['100']['actual_hours'], 4)
        self.assertIsNone(rows['100']['planned_end'])
        self.assertEqual(rows['100']['actual_days'],.5)
