"""Civil-day planning and reservations with an overnight 5x2 crew."""
import unittest
from datetime import date, datetime
from uuid import uuid4

import agenda_stage_move
import cost_center
import motor
import operational_agenda
import planning
import routine_maintenance as routine
from box_release import OFFICE_TZ
from storage import encode
from test_engine import job
import test_routine_maintenance as fixtures


FRIDAY = date(2026, 11, 27)
SATURDAY = date(2026, 11, 28)
MONDAY = date(2026, 11, 30)


class NightPlanning(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Routine()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.store = self.fixture.store
        self.config = self.fixture.config
        self.config['calendar']['open_24h'] = True
        self.config['resources']['people'] = [{**self.config['resources']['people'][0],
            'scale': '5x2', 'cycle_start': '2026-11-23', 'shifts': [['22:00', '06:00']]}]
        self.fixture.clock = datetime(2026, 11, 27, 20, tzinfo=OFFICE_TZ)
        with self.store.db(True) as db:
            db.execute('UPDATE settings SET data=?', (encode(self.config),))

    def test_office_24h_is_exact_and_night_carries_only_from_a_working_anchor(self):
        calendar = self.config['calendar']
        calendar['holidays'] = [str(FRIDAY)]
        timeline, _ = motor.build_timeline(calendar, FRIDAY, FRIDAY)
        self.assertEqual(timeline[0][0], datetime(2026, 11, 27))
        self.assertEqual(timeline[-1][1], datetime(2026, 11, 28))
        self.assertEqual(sum((end-start).total_seconds() for start,end in timeline), 86400)
        self.assertEqual(motor.crew_day_windows(self.config, ['P'], SATURDAY), [(0,360)])
        self.assertEqual(motor.crew_day_windows(self.config, ['P'], MONDAY), [(1320,1440)])
        self.config['resources']['absences'] = [dict(person='P', start=str(SATURDAY), end=str(SATURDAY))]
        self.assertEqual(motor.crew_day_windows(self.config, ['P'], SATURDAY), [])
        self.config['resources']['absences'] = [dict(person='P', start=str(FRIDAY), end=str(FRIDAY))]
        self.assertEqual(motor.crew_day_windows(self.config, ['P'], SATURDAY), [])

    def test_motor_dispatches_friday_night_through_saturday_with_no_gap_at_midnight(self):
        task = self.task()
        result = self.plan(task)
        self.assertEqual(result['errors'], [])
        row = result['rows'][0]
        self.assertEqual((row['start'], row['end'], row['people']),
                         ('2026-11-27T22:00:00', '2026-11-28T06:00:00', ['P']))
        self.assertEqual(sum(slot['minutes'] for slot in row['slots']), 480)
        self.assertTrue(all(left['end'] == right['start'] for left,right in zip(row['slots'],row['slots'][1:])))
        end_at_midnight = motor.schedule([{**task,'duration':2,'latest':str(FRIDAY)}],
            self.config['resources'],self.config['calendar'],FRIDAY,FRIDAY,
            not_before=datetime(2026,11,27,22))
        self.assertEqual(end_at_midnight['rows'][0]['end'], '2026-11-28T00:00:00')
        self.assertEqual(end_at_midnight['end'], str(FRIDAY))
        self.assertEqual(motor.planned_end_day(end_at_midnight['rows'][0]['end']), str(FRIDAY))

    def test_routine_booking_and_alternative_preserve_the_overnight_interval(self):
        payload = self.fixture.payload(start='2026-11-27T22:00', end='2026-11-28T06:00')
        booked = self.fixture.save(payload)['stages'][0]
        self.assertFalse(booked.get('multi_shift',False))
        self.assertEqual([w['minutes'] for w in booked['planned_slots']], [120, 360])
        crew = motor.crew_calendar(self.config, ['P'])
        window = routine.backlog_window(crew, payload['stages'][0]['start'], 8)
        self.assertEqual(window['end'], booked['end'])
        self.assertFalse(window['multi_shift'])
        bad = self.fixture.payload(start='2026-11-30T02:00', end='2026-11-30T06:00')
        with self.assertRaisesRegex(ValueError, 'folga'):
            self.fixture.save(bad)

    def test_cc_reservation_uses_saturday_morning_from_friday_and_rejects_monday_morning(self):
        with self.store.db(True) as db:
            cost_center.save(self.store, db, {'action':'cc_center_save','code':'410','name':'Predial'},
                             'tester', self.fixture.grants, self.fixture.clock)
        def save(first,last):
            payload=dict(action='cc_save',id=str(uuid4()),version=0,database_id=self.fixture.identity,
                cost_center='410',description='Predial',os='41001',
                stages=[dict(name='Apoio',sector='Mecânica',people=['P'],start=first,end=last)])
            with self.store.db(True) as db:
                return cost_center.save(self.store,db,payload,'tester',self.fixture.grants,self.fixture.clock)
        result=save('2026-11-28T02:00','2026-11-28T05:00')
        self.assertEqual(result['service']['stages'][0]['planned_slots'][0]['minutes'], 180)
        with self.assertRaisesRegex(ValueError,'folga'):
            save('2026-11-30T02:00','2026-11-30T05:00')

    def test_reference_booking_and_drag_keep_the_same_overnight_duration(self):
        task = self.task()
        plan = self.plan(task)
        self.config['operational_agenda'] = {'enabled':True,'entries':{}}
        with self.store.db(True) as db:
            planning.add_plan_version(db, plan, 'teste', self.fixture.clock.isoformat())
            entry = operational_agenda.candidate(self.store,db,self.config,'A','2026-11-30',self.fixture.clock)
            self.assertEqual((entry['start'],entry['end']),('2026-11-30T22:00:00','2026-12-01T06:00:00'))
            self.config['operational_agenda']['entries']['A']=entry
            result=agenda_stage_move.propose(self.store,db,self.config,'A',task['id'],'2026-12-02',self.fixture.clock)
        self.assertEqual((result['start'],result['end']),('2026-12-02T22:00:00','2026-12-03T06:00:00'))
        self.assertEqual(result['work_hours'],8)

    @staticmethod
    def task():
        return job(duration=8,earliest=str(FRIDAY),resource='Principal',required_box='M',**{'class':'Trator'})

    def plan(self, task):
        return motor.schedule([task],self.config['resources'],self.config['calendar'],FRIDAY,SATURDAY,
                              not_before=datetime(2026,11,27,22))


if __name__ == '__main__':
    unittest.main()
