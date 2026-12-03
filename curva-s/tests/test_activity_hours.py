import unittest
from copy import deepcopy
from datetime import datetime
from activity_hours import activity_execution_hours, by_fleet_box, session_execution_hours
from motor import annual_calendar, STATES
import operational_calendar

class ActivityHours(unittest.TestCase):
    def setUp(self):
        self.calendar=annual_calendar()
        self.resources={'people':[{'id':'A','scale':'1x1','cycle_start':'2026-11-23'},{'id':'B'}], 'absences':[]}
        self.observed=datetime(2026,11,25,16,30)
        self.record=dict(status=STATES[2],actual_start='2026-11-23T09:30',actual_end='2026-11-25T10:30',people=['A'])
    def test_actual_executor_scale(self):
        self.assertEqual(activity_execution_hours(self.record,self.calendar,self.resources,self.observed),9)
        self.assertEqual(activity_execution_hours({**self.record,'people':['B']},self.calendar,self.resources,self.observed),17)
    def test_multiple_executors_not_double_counted(self):
        self.assertEqual(activity_execution_hours({**self.record,'people':['A','B']},self.calendar,self.resources,self.observed),17)
    def test_missing_executor_or_clock(self):
        self.assertIsNone(activity_execution_hours({**self.record,'people':[]},self.calendar,self.resources,self.observed))
        self.assertIsNone(activity_execution_hours({**self.record,'actual_start':'2026-11-23'},self.calendar,self.resources,self.observed))
    def test_holiday_and_absence(self):
        self.calendar['holidays']=['2026-11-24']; self.resources['absences']=[dict(person='A',start='2026-11-25',end='2026-11-25')]
        self.assertEqual(activity_execution_hours(self.record,self.calendar,self.resources,self.observed),6)

    def test_overnight_work_uses_start_of_shift_cycle_and_preserves_civil_absence(self):
        calendar={**self.calendar,'open_24h':True}
        resources={'people':[dict(id='A',scale='5x2',cycle_start='2026-11-23',shifts=[['22:00','06:00']])],
                   'absences':[]}
        session=dict(person='A',start='2026-11-27T22:00',end='2026-11-28T06:00')
        observed=datetime(2026,11,29)
        self.assertEqual(session_execution_hours(session,calendar,resources,observed),8)
        resources['absences']=[dict(person='A',start='2026-11-28',end='2026-11-28')]
        self.assertEqual(session_execution_hours(session,calendar,resources,observed),2)
        resources['absences']=[dict(person='A',start='2026-11-27',end='2026-11-27')]
        self.assertEqual(session_execution_hours(session,calendar,resources,observed),0)

    def test_historical_sessions_keep_their_original_service_and_physical_calendars(self):
        config={'calendar':{**self.calendar,'open_24h':True},
                'resources':{'people':[dict(id='A',team='T',scale='5x2',cycle_start='2026-11-23',shifts=[['22:00','06:00']])],
                             'teams':[],'boxes':[],'absences':[]}}
        stage=dict(people=['A'],box='X',start='2026-11-27T21:00',end='2026-11-28T07:00',
                   actual_start='2026-11-27T21:00',actual_end='2026-11-28T07:00',status='Encerrada')
        observed=datetime(2026,11,29)
        snap=operational_calendar.execution_snapshot(config,['A'],stage['actual_start'])
        operational_calendar.capture(stage,config,stage['actual_start'])
        historical=deepcopy(stage)
        config['calendar']=self.calendar
        config['resources']['people'][0].pop('shifts')
        session=dict(person='A',start=stage['actual_start'],end=stage['actual_end'],calendar_snapshot=snap)
        self.assertEqual(session_execution_hours(session,config['calendar'],config['resources'],observed),8)
        measured=operational_calendar.metrics(stage,config,observed)
        self.assertEqual((measured['planned_working_hours'],measured['actual_working_hours'],measured['physical_working_hours']),(8,8,10))
        self.assertEqual(stage,historical)
    def test_box_total_uses_plan_duration_not_stay_or_hh(self):
        tasks=[dict(id='F|1',fleet='F',required_box='B'),dict(id='F|2',fleet='F',required_box='B')]
        plan={'rows':[dict(id='F|1',box='B',duration=4,people=['B']),dict(id='F|2',box='B',duration=3)]}
        result=by_fleet_box(tasks,{'F|1':self.record},plan,{'calendar':self.calendar,'resources':self.resources},self.observed)['F']['B']
        self.assertEqual((result['planned'],result['actual'],result['measured'],result['started']),(7,9,1,1))
