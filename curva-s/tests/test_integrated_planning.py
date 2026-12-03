"""Targeted regression for independent routine commitments and physical occupancy."""
import unittest
from datetime import date, timedelta
from test_engine import job, resources
from test_routine_maintenance import Routine
import motor, planning, routine_maintenance as routine

class ExternalReservations(unittest.TestCase):
    def test_external_people_block_even_partial_step_without_scope_pollution(self):
        res=resources(); res['people']=[res['people'][0]]; res['teams']=res['teams'][:1]
        d=date(2026,12,1)
        task=job(duration=2,resource='')
        reserved=dict(start='2026-12-01T08:15:00',end='2026-12-01T10:15:00',fleet='Routine',box=None,people=['Ana'],**{'class':'C'})
        result=motor.schedule([task],res,motor.annual_calendar(),d,d+timedelta(days=1),external_reservations=[reserved])
        self.assertFalse(result['errors'],result['errors']);self.assertEqual([r['id'] for r in result['rows']],[task['id']]);self.assertEqual(result['rows'][0]['backlog'],task['backlog'])
        for s in result['rows'][0]['slots']:
            self.assertTrue(s['end']<=reserved['start'] or s['start']>=reserved['end'],s)
    def test_external_box_blocks_reform_without_creating_stay(self):
        res=resources();res['boxes'][0]['classes']=[];d=date(2026,12,1)
        task=job(duration=1,resource='Principal')
        r=dict(start='2026-12-01T07:30:00',end='2026-12-01T09:00:00',fleet='Routine',box='01',people=[],**{'class':'C'})
        result=motor.schedule([task],res,motor.annual_calendar(),d,d,external_reservations=[r])
        self.assertFalse(result['errors'],result['errors']);self.assertGreaterEqual(result['rows'][0]['start'],r['end']);self.assertEqual([s['fleet'] for s in result['stays']],['A'])
    def test_external_same_fleet_blocks_even_other_crew(self):
        res=resources();d=date(2026,12,1);r=dict(start='2026-12-01T07:30:00',end='2026-12-01T09:00:00',fleet='A',box=None,people=[])
        plan=motor.schedule([job(duration=1,resource='')],res,motor.annual_calendar(),d,d,external_reservations=[r]);self.assertFalse(plan['errors']);self.assertGreaterEqual(plan['rows'][0]['start'],r['end'])

class RoutineExtended(Routine):
    def test_multishift_preserves_hours_and_holidays(self):
        p=self.payload(end='2026-12-02T09:30');p['stages'][0]['multi_shift']=True
        o=self.save(p);s=o['stages'][0];self.assertEqual(sum(x['minutes'] for x in s['planned_slots']),600)
        self.assertEqual(len(s['planned_slots']),3)
        with self.store.db() as db:
            self.assertEqual(routine.public_orders(db,self.config,self.clock)[0]['stages'][0]['planned_days'],1.25)
            fp=routine.reservation_fingerprint(db,self.config);reservations=routine.planning_reservations(db,self.config)
            self.assertEqual(len(reservations),4)
            self.assertEqual([r['box'] for r in reservations if r['box']],['M'])
            self.assertEqual(sum((routine.local(r['end'])-routine.local(r['start'])).total_seconds()/60 for r in reservations if r['people']),600)
            self.assertFalse(any(r['box'] for r in reservations if r['people']))
        self.action(o,'cancel')
        with self.store.db() as db:self.assertNotEqual(routine.reservation_fingerprint(db,self.config),fp)
    def test_multishift_rejects_absence_on_second_workday(self):
        self.config['resources']['absences']=[dict(person='P',start='2026-12-02',end='2026-12-02')]
        with self.store.db(True) as db:db.execute('UPDATE settings SET data=?',(__import__('storage').encode(self.config),))
        p=self.payload(end='2026-12-02T09:30');p['stages'][0]['multi_shift']=True
        with self.assertRaisesRegex(ValueError,'ausente'):self.save(p)
    def test_finish_without_exit_preserves_box_but_releases_crew(self):
        o=self.action(self.save(self.payload()),'start');o=self.action(o,'finish',keep_box=True)
        self.assertEqual(o['stages'][0]['status'],'Encerrada');self.assertTrue(o['stages'][0]['exit_pending'])
        with self.store.db() as db:
            self.assertEqual(routine.physical_positions(db)['A']['box'],'M');self.assertEqual(routine.active(db),[])
            routine.guard_reform(db,'B',['P'])
            with self.assertRaises(ValueError):routine.guard_reform(db,'A')
            with self.assertRaises(ValueError):routine.require_forecastable(db,self.clock)
        self.clock+=timedelta(hours=1);o=self.action(o,'exit',confirmed_exit=True)
        with self.store.db() as db:
            self.assertEqual(routine.physical_positions(db),{});routine.require_forecastable(db,self.clock)
            s=routine.public_orders(db,self.config,self.clock)[0]['stages'][0];self.assertGreater(s['physical_days'],s['actual_days']);self.assertIn('resource_snapshot',s)
    def test_held_box_continues_same_order_without_duplicate(self):
        p=self.payload(end='2026-11-30T09:00');p['stages'].append({**p['stages'][0],'name':'Teste','start':'2026-11-30T09:00','end':'2026-11-30T11:30'})
        o=self.action(self.save(p),'start');o=self.action(o,'finish',keep_box=True);self.clock=self.clock.replace(hour=9)
        o=self.save(dict(id=o['id'],version=o['version'],database_id=self.identity,action='start',stage=1,confirmed_entry=True))
        self.assertFalse(o['stages'][0]['exit_pending']);self.assertEqual(o['stages'][1]['physical_start'],'2026-11-30T08:00')
        with self.store.db() as db:self.assertEqual(len(routine.physical_positions(db)),1)

class ImpactComparison(unittest.TestCase):
    def test_impact_uses_working_hours_and_preserves_original(self):
        cal=motor.annual_calendar()
        a={'calendar':cal,'rows':[{'id':'A','fleet':'A','end':'2026-12-01T10:30:00'}]}
        b={'calendar':cal,'rows':[{'id':'A','fleet':'A','end':'2026-12-01T13:30:00'}]}
        result=planning.routine_impact(a,b)
        self.assertEqual(result['finish_delta_hours'],2)
        self.assertEqual(result['delayed'],1)
        self.assertEqual(a['rows'][0]['end'],'2026-12-01T10:30:00')

class SplitReservations(Routine):
    def test_hold_and_work_segments_are_distinct(self):
        p=self.payload(end='2026-12-02T09:30');p['stages'][0]['multi_shift']=True
        self.save(p)
        with self.store.db() as db:
            records=list(routine.reservations(routine.listing(db)))
            self.assertEqual(len(records),4)
            self.assertEqual(len([r for r in records if r[3]=='M']),1)
            self.assertTrue(all(not r[4] for r in records if r[3]=='M'))
            self.assertTrue(all(r[3] is None for r in records if r[4]))
