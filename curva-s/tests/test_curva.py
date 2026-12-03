import http.cookiejar
import json
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from uuid import uuid4

import planning
from fixtures import populate_fixture
from catalog import change_archive, partial_retirement, reset, reset_status, retire_parts
from app import API, Store, save_actual, task_data, today
from backup_schedule import daily_backup
from box_release import baseline_release_references, displayed_positions, project_box_entries
from motor import STATES, annual_calendar, fleet_progress, physical, resource_on, schedule, validate_actual
from support import freeze_module

setUpModule, tearDownModule = freeze_module()

START=date(2026,11,16)
# Executantes reais confirmados no primeiro início (regra atual), um por teste. Os técnicos do populate_fixture já têm
# etapas em andamento (CL-101|01 ocupa o 01A e o 01B); por isso estes são mecânicos à parte, com nomes que ficam por último
# na ordem do cadastro: um plano novo só os escala depois dos técnicos originais.
CREW={'pre':'Zeca PRE','os':'Zeca OS','outside1':'Zeca EX-1','outside2':'Zeca EX-2','sub':'Zeca SUB'}
def roster(*people):
    return dict(people=list(people),start_roster_confirmed=True)
def task(fleet='A',stage='1',**kwargs):
    return task_data(dict(fleet=fleet,stage=stage,equipment=fleet,group='Colheita',os='OS-QA-'+fleet,
                          sector='Mecânica',backlog=40,duration=4,crew=1)|{'class':'Colhedoras'}|kwargs)

def resources():
    return dict(people=[dict(id='Ana',team='M'),dict(id='Bia',team='M'),dict(id='Caio',team='E')],
                teams=[dict(id='M',skills=['Mecânica','Lubrificação'],origin='Oficina',capacity=2),
                       dict(id='E',skills=['Elétrica'],capacity=1)],
                boxes=[dict(id='01',kind='Principal',classes=[],capacity=1),
                       dict(id='02',kind='Pintura',classes=[],capacity=1)],
                loans=[])

class Engine(unittest.TestCase):
    def test_main_box_entry_records_observed_predecessor_wait(self):
        second=task('B',resource='Principal')
        third=task('A','2',resource='Principal',deps=['A|1'])
        first=task('A',sector='Elétrica',duration=4)
        plan=schedule([first,second,third],resources(),annual_calendar(),START,START+timedelta(days=3),
                      fleet_sequence=['A','B'])
        entry=plan['entry_observations']['A']
        self.assertEqual(entry['passed_by'],'B')
        self.assertEqual(entry['reasons'],['Predecessoras aguardando liberação ou defasagem'])
        self.assertEqual(entry['at'],next(row['start'] for row in plan['rows'] if row['fleet']=='B'))
        self.assertFalse(plan['errors'])
        alternate={**plan,'fleet_sequence':['B','A']}
        result=planning.group_comparison(plan|{'fleet_sequence':['A','B']},alternate)[0]
        self.assertEqual((result['priority_moves'],result['entry_moves']),(2,0))

    def test_daily_backups_rotate_in_a_separate_directory_without_sessions(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            store=Store(root/'oficina.sqlite3')
            store.user('viewer','viewer-test-password','tv')
            with store.db(True) as db:
                self.assertEqual(db.execute('PRAGMA journal_mode').fetchone()[0],'wal')
                db.execute('INSERT INTO session VALUES(?,?,?)',('temporary','viewer','2027-01-01'))
            replicas=root/'replica'
            for offset in range(3):
                path=daily_backup(store,START+timedelta(days=offset),retain=2,replica=replicas)
            self.assertEqual(len(list(path.parent.glob('*.sqlite3'))),2)
            self.assertEqual(len(list(replicas.glob('*.sqlite3'))),2)
            with Store(path).db() as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM session').fetchone()[0],0)
                self.assertEqual(db.execute('SELECT role FROM users').fetchone()[0],'tv')

    def test_existing_sqlite_accounts_migrate_as_active(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'existing.sqlite3'
            Store(path).user('old','existing-test-password','gestor')
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('ALTER TABLE users DROP COLUMN active')
                db.execute('PRAGMA user_version=1')
            with Store(path).db() as db:
                self.assertEqual(db.execute('SELECT name,active FROM users').fetchone()[:],('old',1))

    def test_reordering_preserves_completed_work_and_replans_only_the_balance(self):
        start=date(2026,11,1)
        end=date(2026,11,13)
        calendar=annual_calendar()
        calendar['holidays']=['2026-11-02']
        options=resources()
        options['teams'][0]['capacity']=1
        tasks=[task('10',duration=8,earliest=str(start)),task('20',duration=8,earliest=str(start)),
               task('20','2',duration=2,deps=['20|1'],earliest=str(start))]
        approved=schedule(tasks,options,calendar,start,end)
        records={'10|1':dict(status=STATES[2],pct=100,actual_start='2026-11-03T07:30',actual_end='2026-11-03T16:30'),
                 '20|1':dict(status=STATES[1],pct=50,actual_start='2026-11-06T08:00')}
        revised=planning.replan_sequence(approved,['20','10'],(),actual=records,history={},
                                         observed=datetime(2026,11,9,10),occupied={})
        old={row['id']:row for row in approved['rows']}
        new={row['id']:row for row in revised['rows']}
        self.assertEqual(old['10|1']['start'],'2026-11-03T07:30:00')
        self.assertEqual(new['20|1']['start'],old['20|1']['start'])
        self.assertEqual(new['20|1']['end'],'2026-11-09T15:00:00')
        self.assertEqual(new['20|1']['remaining_duration'],4)
        self.assertAlmostEqual(sum(slot['weight'] for slot in new['20|1']['slots']),old['20|1']['backlog'])
        self.assertEqual(new['10|1']['slots'],old['10|1']['slots'])
        self.assertGreaterEqual(new['20|2']['start'],new['20|1']['end'])
        self.assertEqual(set(new),set(old))

    def test_short_stage_frees_its_team_and_box_at_its_actual_scheduled_finish(self):
        options=resources()
        options['teams'][0]['capacity']=1
        tasks=[task('A',duration=.25,resource='Principal'),task('B',duration=.25,resource='Principal')]
        result=schedule(tasks,options,annual_calendar(),START,START)
        self.assertFalse(result['errors'])
        self.assertEqual([row['start'] for row in result['rows']],
                         ['2026-11-16T07:30:00','2026-11-16T07:45:00'])

    def test_replanning_starts_on_a_whole_minute_and_keeps_duration_through_lunch(self):
        hours=(4,2,1,.5,3)
        tasks=[task('1954',str(i),duration=duration,deps=[f'1954|{i-1}'] if i>1 else [])
               for i,duration in enumerate(hours,1)]
        result=schedule(tasks,resources(),annual_calendar(),START,START+timedelta(days=1),
                        not_before=datetime(2026,11,16,7,46,52))
        self.assertFalse(result['errors'])
        self.assertEqual(result['rows'][0]['start'],'2026-11-16T07:47:00')
        self.assertEqual(result['rows'][0]['end'],'2026-11-16T12:47:00')
        self.assertEqual(result['rows'][3]['end'],'2026-11-16T16:17:00')
        self.assertEqual([sum(slot['minutes'] for slot in row['slots']) for row in result['rows']],
                         [duration*60 for duration in hours])
        self.assertTrue(all(datetime.fromisoformat(slot[key]).second==0
                            for row in result['rows'] for slot in row['slots'] for key in ('start','end')))

    def test_schedule_descriptions_recover_the_stage_system_at_legacy_approval(self):
        with tempfile.TemporaryDirectory() as folder:
            store=Store(Path(folder)/'oficina.sqlite3')
            class_name='REBOQUES'
            rows=[task('1954',stage,**{'class':class_name}) for stage in ('4','6')]
            revision=dict(cls=class_name,stage='4',position=4,activity='REVISÃO GERAL',system='EIXOS E CUBOS')
            head=dict(revision,stage='6',position=6,system='CABEÇALHO')
            with store.db(True,actor='Teste') as db:
                for stage in (revision,head):
                    db.execute('INSERT INTO maintenance_structure VALUES (?,?,?)',
                               (stage['cls'],stage['stage'],json.dumps(stage)))
                version=planning.add_plan_version(db,{'rows':rows},'Teste','2026-11-16T08:00:00+00:00')
                db.execute('UPDATE maintenance_structure SET data=? WHERE class_name=? AND stage=?',
                           (json.dumps(dict(revision,activity='NOME REVISTO')),class_name,'4'))
            with store.db() as db:
                historic=store.describe_schedule(db,rows,version)
                current=store.describe_schedule(db,rows)
            self.assertEqual([(row['id'],row['activity'],row['system']) for row in historic],[
                ('1954|4','REVISÃO GERAL','EIXOS E CUBOS'),('1954|6','REVISÃO GERAL','CABEÇALHO')])
            self.assertEqual(current[0]['activity'],'NOME REVISTO')
            self.assertNotIn('activity',rows[0])

    def test_start_to_start_uses_its_exact_lag_and_box_transfer_can_delay_work(self):
        basic=task('A',duration=1,resource='')
        option=task('B',duration=.25,resource='',deps=[basic['id']],
                    dependency_rules={basic['id']:{'type':'II','lag':10}})
        result=schedule([basic,option],resources(),annual_calendar(),START,START)
        planned={row['id']:row for row in result['rows']}
        self.assertEqual(planned[option['id']]['start'],'2026-11-16T07:40:00')
        cal=annual_calendar()|{'box_move_minutes':10}
        first=task('A',duration=.25,resource='Principal')
        next_stage=task('A','2',duration=.25,resource='Pintura',sector='Elétrica',deps=[first['id']])
        scheduled=schedule([first,next_stage],resources(),cal,START,START)
        self.assertEqual(scheduled['rows'][1]['start'],'2026-11-16T07:55:00')

    def test_timed_actual_respects_chronology_and_the_current_minute(self):
        event=dict(status=STATES[2],pct=100,actual_start='2026-11-16T08:00',actual_end='2026-11-16T10:00')
        self.assertEqual(validate_actual(event,START,'2026-11-16T09:30'),['2026-11-16T10:00'])
        with self.assertRaises(ValueError):
            validate_actual(event|{'actual_end':'2026-11-16T07:59'},START)
        schedule_rows=schedule([task()],resources(),annual_calendar(),START,START)['rows']
        self.assertEqual(dict(physical(schedule_rows,{'A|1':event},START,annual_calendar(),
                                       as_of='2026-11-16T09:30')['real']),{})
        self.assertEqual(dict(physical(schedule_rows,{'A|1':event},START,annual_calendar(),
                                       as_of='2026-11-16T10:00')['real']),{str(START):40})

    def test_equity_distributes_equal_work_and_fleets_in_natural_order(self):
        plan=[task(fleet=f'{fleet}',duration=1) for fleet in (10,2,3,4)]
        options=resources()
        options['teams'][0]['capacity']=1
        result=schedule(plan,options,annual_calendar(),START,START)
        self.assertFalse(result['errors'])
        self.assertEqual([r['fleet'] for r in result['rows']],['2','3','4','10'])
        self.assertEqual([r['people'] for r in result['rows']],[['Ana'],['Bia'],['Ana'],['Bia']])

    def test_pair_stays_on_fleet_until_the_two_person_work_in_its_sector_finishes(self):
        res=resources()
        res['people']=[dict(id=name,team='M') for name in ('CARLOS','DANIEL','MARIA')]+[dict(id='Caio',team='E')]
        jobs=[task('A','1',crew=2,duration=1),task('A','2',sector='Elétrica',deps=['A|1'],duration=1),
              task('A','3',crew=2,deps=['A|2'],duration=1),task('B','1',crew=2,duration=1),
              task('C','1',crew=1,duration=1)]
        for other_pair in (False,True):
            with self.subTest(can_work_in_parallel=other_pair):
                if other_pair:
                    res['people'].append(dict(id='ROSA',team='M'))
                    res['teams'][0]['capacity']=4
                result=schedule(jobs,res,annual_calendar(),START,START+timedelta(days=1))
                self.assertFalse(result['errors'])
                rows={row['id']:row for row in result['rows']}
                self.assertEqual(rows['A|1']['people'],['CARLOS','DANIEL'])
                self.assertEqual(rows['A|3']['people'],rows['A|1']['people'])
                self.assertEqual(rows['A|2']['people'],['Caio'])
                if other_pair:
                    self.assertEqual(rows['B|1']['people'],['MARIA','ROSA'])
                    self.assertEqual(rows['A|1']['start'],rows['B|1']['start'])
                else:
                    self.assertGreaterEqual(rows['B|1']['start'],rows['A|3']['end'])
                    self.assertEqual(rows['C|1']['people'],['MARIA'])

    def test_single_executors_stay_with_their_fleet_and_use_two_box_places(self):
        res=resources()
        res['boxes'][0]['capacity']=2
        jobs=[
            task('A','1',duration=1,resource='Principal'),
            task('A','2',sector='Elétrica',duration=1,resource='Principal',deps=['A|1']),
            task('A','3',duration=1,resource='Principal',deps=['A|2']),
            task('A','4',sector='Elétrica',duration=2,resource='Principal',deps=['A|3']),
            task('B','1',duration=1,resource='Principal'),
            task('B','2',duration=1,resource='Principal',deps=['B|1']),
            task('C','1',duration=1,resource='Principal',deps=['A|3','B|2']),
        ]
        plan=schedule(jobs,res,annual_calendar(),START,START)
        self.assertFalse(plan['errors'])
        rows={row['id']:row for row in plan['rows']}
        self.assertEqual(rows['A|1']['start'],rows['B|1']['start'])
        self.assertEqual(rows['A|1']['box'],rows['B|1']['box'])
        self.assertNotEqual(rows['A|1']['people'],rows['B|1']['people'])
        self.assertEqual(rows['A|1']['people'],rows['A|3']['people'])
        self.assertEqual(rows['B|1']['people'],rows['B|2']['people'])
        self.assertEqual(rows['C|1']['start'],rows['A|3']['end'])
        self.assertLess(rows['C|1']['start'],rows['A|4']['end'])

    def test_solo_executor_remains_when_the_next_stage_requires_a_pair(self):
        res=resources()
        res['teams'].append(dict(id='AAA',skills=['Mecânica'],capacity=1))
        res['people'].append(dict(id='AARON',team='AAA'))
        jobs=[task('A','1',duration=1),task('A','2',crew=2,duration=1,deps=['A|1']),
              task('A','3',duration=1,deps=['A|2']),task('B','1',duration=1)]
        plan=schedule(jobs,res,annual_calendar(),START,START)
        self.assertFalse(plan['errors'])
        rows={row['id']:row for row in plan['rows']}
        self.assertEqual(rows['A|1']['people'],['Ana'])
        self.assertEqual(rows['A|2']['people'],['Ana','Bia'])
        self.assertEqual(rows['A|3']['people'],['Ana'])
        self.assertEqual(rows['B|1']['people'],['AARON'])

    def test_fleets_can_wait_in_parallel_for_the_only_climate_specialist(self):
        res=resources()
        res['boxes'][0]['capacity']=2
        res['teams'][1]['skills'].append('Ar-condicionado')
        jobs=[
            task(fleet,str(i),sector=sector,duration=1,resource='Principal',
                 deps=[f'{fleet}|{i-1}'] if i>1 else [])
            for fleet in ('A','B')
            for i,sector in enumerate(('Mecânica','Ar-condicionado','Mecânica','Ar-condicionado'),1)
        ]
        plan=schedule(jobs,res,annual_calendar(),START,START)
        self.assertFalse(plan['errors'])
        rows={row['id']:row for row in plan['rows']}
        self.assertEqual(rows['A|1']['start'],rows['B|1']['start'])
        self.assertGreaterEqual(rows['B|2']['start'],rows['A|4']['end'])
        for fleet in ('A','B'):
            self.assertEqual(rows[f'{fleet}|1']['people'],rows[f'{fleet}|3']['people'])
            self.assertEqual(rows[f'{fleet}|2']['people'],rows[f'{fleet}|4']['people'])

    def test_replanning_preserves_the_single_executor_from_the_actual_record(self):
        res=resources()
        jobs=[task('A','1',duration=2),task('A','2',duration=1,deps=['A|1']),task('B','1',duration=1)]
        approved=schedule(jobs,res,annual_calendar(),START,START+timedelta(days=1))
        actual={'A|1':dict(status=STATES[1],pct=50,actual_start='2026-11-16T07:30',people=['Bia'])}
        plan=planning.replan_sequence(approved,['B','A'],(),actual=actual,history={},
                                     observed=datetime(2026,11,16,8,30),occupied={})
        self.assertFalse(plan['errors'])
        rows={row['id']:row for row in plan['rows']}
        self.assertEqual(rows['A|1']['people'],['Bia'])
        self.assertEqual(rows['A|2']['people'],['Bia'])
        self.assertEqual(rows['B|1']['people'],['Ana'])

    def test_replanning_detects_a_physically_occupied_box_that_lost_coverage(self):
        res=resources()
        res['boxes'].append(dict(id='03',kind='Principal',classes=[],capacity=1))
        jobs=[task('A',resource='Principal',duration=2)]
        approved=schedule(jobs,res,annual_calendar(),START,START+timedelta(days=1))
        box=approved['rows'][0]['box']
        changed={**res,'boxes':[dict(item,classes=['Reboques']) if item['id']==box else item
                                for item in res['boxes']]}
        actual={'A|1':dict(status=STATES[1],pct=50,actual_start='2026-11-16T07:30',people=['Bia'])}
        with self.assertRaisesRegex(ValueError, f'A frota A está no box {box}'):
            planning.replan_sequence({**approved,'resources':changed},['A'],(),actual=actual,history={},
                                     observed=datetime(2026,11,16,8,30),occupied={'A':box},previous_plan=approved)

    def test_replanning_keeps_the_first_executor_when_reducing_a_started_pair(self):
        res=resources()
        jobs=[task('A','1',duration=1),task('A','2',crew=2,duration=2,deps=['A|1']),
              task('A','3',duration=1,deps=['A|2'])]
        approved=schedule(jobs,res,annual_calendar(),START,START+timedelta(days=1))
        actual={
            'A|1':dict(status=STATES[2],pct=100,actual_start='2026-11-16T07:30',
                       actual_end='2026-11-16T08:30',people=['Bia']),
            'A|2':dict(status=STATES[1],pct=50,actual_start='2026-11-16T08:30',people=['Ana','Bia']),
        }
        plan=planning.replan_sequence(approved,['A'],(),actual=actual,history={},
                                     observed=datetime(2026,11,16,9,30),occupied={})
        self.assertFalse(plan['errors'])
        rows={row['id']:row for row in plan['rows']}
        self.assertEqual(rows['A|2']['people'],['Ana','Bia'])
        self.assertEqual(rows['A|3']['people'],['Bia'])

    def test_pair_reservations_leave_a_crew_for_the_other_sectors_predecessors(self):
        res=resources()
        res['people'].append(dict(id='Davi',team='E'))
        res['teams'][1]['capacity']=2
        steps=[('A','1','Mecânica',[]),('A','2','Elétrica',['A|1']),('A','3','Mecânica',['A|2']),
               ('B','1','Elétrica',[]),('B','2','Mecânica',['B|1']),('B','3','Elétrica',['B|2'])]
        jobs=[task(fleet,stage,sector=sector,deps=deps,crew=2,duration=1) for fleet,stage,sector,deps in steps]
        result=schedule(jobs,res,annual_calendar(),START,START+timedelta(days=1))
        self.assertFalse(result['errors'])
        rows={row['id']:row for row in result['rows']}
        self.assertGreaterEqual(rows['B|1']['start'],rows['A|2']['end'])
        self.assertEqual(rows['A|1']['people'],rows['A|3']['people'])
        self.assertEqual(rows['B|1']['people'],rows['B|3']['people'])

    def test_replanning_preserves_the_pair_from_an_activity_already_started(self):
        res=resources()
        res['people'].append(dict(id='Davi',team='M'))
        jobs=[task('A','1',crew=2,duration=2),task('A','2',crew=2,deps=['A|1'],duration=1),
              task('B','1',crew=2,duration=1)]
        approved=schedule(jobs,res,annual_calendar(),START,START+timedelta(days=1))
        previous={**approved,'rows':[{**row,'people':['Bia','Davi']} if row['id']=='A|1' else row for row in approved['rows']]}
        real={'A|1':dict(status=STATES[1],pct=50,actual_start='2026-11-16T07:30')}
        program=planning.replan_sequence(approved,['B','A'],(),actual=real,history={},
                                         observed=datetime(2026,11,16,8,30),occupied={},previous_plan=previous)
        rows={row['id']:row for row in program['rows']}
        self.assertEqual(rows['A|1']['people'],['Bia','Davi'])
        self.assertEqual(rows['A|2']['people'],['Bia','Davi'])
        self.assertGreaterEqual(rows['B|1']['start'],rows['A|2']['end'])
        real['A|1'].update(status=STATES[2],pct=100,actual_end='2026-11-16T09:00')
        for minute in (15,30):
            program=planning.replan_sequence(approved,['B','A'],(),actual=real,history={},
                                             observed=datetime(2026,11,16,9,minute),occupied={},previous_plan=program)
            rows={row['id']:row for row in program['rows']}
            self.assertEqual(rows['A|1']['slots'],approved['rows'][0]['slots'])
            self.assertEqual(rows['A|1']['people'],['Bia','Davi'])
            self.assertEqual(rows['A|2']['people'],['Bia','Davi'])

    def test_fleet_cannot_work_in_two_physical_boxes_at_the_same_time(self):
        plan=[task(stage='1',duration=1,resource='Principal'),
              task(stage='2',duration=1,resource='Pintura',sector='Elétrica')]
        result=schedule(plan,resources(),annual_calendar(),START,START)
        first,second=result['rows']
        self.assertFalse(result['errors'])
        self.assertEqual(first['box'],'01')
        self.assertEqual(second['box'],'02')
        self.assertGreaterEqual(second['start'],first['end'])

    def test_new_horizon_moves_task_and_box_windows_for_one_scenario(self):
        source='2027-01-18'
        start=date(2026,12,1)
        tasks=[task(resource='Principal',earliest=source,latest='2027-01-22')]
        data=resources()
        data['teams'][0].update(start=source,end='2027-01-22')
        data['people'][0]['assignments']=[dict(team='M',start=source,end='2027-01-22')]
        data['boxes'][0]['periods']=[dict(start=source,end='2027-01-22',capacity=1)]
        calendar=annual_calendar()
        calendar['holidays']=['2026-12-02']
        config=dict(resources=data,calendar=calendar)
        fixed=planning.prepare_windows(tasks,config,start,'fixed')
        self.assertEqual(fixed,(tasks,config,None))
        shifted,new_config,info=planning.prepare_windows(tasks,config,start,'shift')
        self.assertEqual(info,{'reference':source,'days':-48})
        self.assertEqual(shifted[0]['earliest'],str(start))
        self.assertEqual(new_config['resources']['boxes'][0]['periods'][0]['start'],str(start))
        self.assertNotIn('assignments', new_config['resources']['people'][0])
        self.assertNotIn('start', new_config['resources']['teams'][0])
        result=schedule(shifted,new_config['resources'],calendar,start,date(2026,12,4))
        self.assertEqual(result['rows'][0]['start'],'2026-12-01T07:30:00')
        self.assertEqual(tasks[0]['earliest'],source)
        self.assertEqual(config['resources']['teams'][0]['start'],source)
        self.assertEqual(new_config['calendar']['holidays'],['2026-12-02'])

    def test_simulation_names_root_blockers_without_double_counting_paths(self):
        tasks=[task(stage='1',required_box='Inexistente',resource='Principal'),
               task(stage='2',deps=['A|1']),task(stage='3',deps=['A|1','A|2']),
               task(fleet='B',earliest='2026-12-01')]
        result=schedule(tasks,resources(),annual_calendar(),START,START)
        by_id={row['id']:row for row in result['errors']}
        self.assertEqual(by_id['A|1']['kind'],'box')
        self.assertEqual(by_id['A|2']['deps'],['A|1'])
        self.assertEqual(by_id['A|3']['blockers'],['A|1'])
        self.assertEqual(by_id['B|1']['kind'],'window')

    def test_deadline_is_a_target_with_predecessors_and_holidays(self):
        cal=annual_calendar()
        cal['holidays']=['2026-11-17']
        tasks=[task(duration=8,latest=str(START)),
               task(stage='2',duration=2,deps=['A|1'],latest=str(START))]
        strict=schedule(tasks,resources(),cal,START,START)
        self.assertEqual([r['id'] for r in strict['rows']],['A|1'])
        self.assertEqual(strict['errors'][0]['kind'],'window')
        extended=schedule(tasks,resources(),cal,START,START,allow_late=True)
        self.assertFalse(extended['errors'])
        self.assertEqual(extended['target_end'],str(START))
        self.assertEqual(extended['end'],'2026-11-18')
        late=extended['rows'][1]
        self.assertEqual(late['latest'],str(START))
        self.assertEqual(late['start'],'2026-11-18T07:30:00')

    def test_preparation_queue_feeds_a_group_with_a_time_limited_crew(self):
        tasks=[]
        for fleet,group in [('A1','A'),('A2','A'),('B1','B')]:
            tasks.extend([task(fleet,group=group,sector='Lubrificação',duration=3),
                          task(fleet,'2',group=group,resource='Principal',required_box=group,
                               duration=1,deps=[fleet+'|1'])])
        res=dict(
            teams=[dict(id='L',skills=['Lubrificação'],capacity=1),
                   dict(id='MA',skills=['Mecânica'],group='A',capacity=1),
                   dict(id='MB',skills=['Mecânica'],group='B',capacity=1)],
            people=[dict(id='L',team='L'),dict(id='Ana',team='MA'),dict(id='Bia',team='MB')],
            boxes=[dict(id=group,kind='Principal',classes=[],capacity=1) for group in ('A','B')],
            absences=[dict(person='Bia',start=str(START+timedelta(days=1)),end=str(START+timedelta(days=365)))],
        )
        result=schedule(tasks,res,annual_calendar(),START,START,allow_late=True,
                        preparation={('Colhedoras','1')})
        self.assertFalse(result['errors'])
        rows={r['id']:r for r in result['rows']}
        self.assertEqual(rows['B1|2']['end'][:10],str(START))
        self.assertLess(rows['B1|1']['start'],rows['A2|1']['start'])

    def test_physical_is_weighted_by_planned_hours(self):
        cal=annual_calendar()
        plan=schedule([task()],resources(),cal,START,START)['rows']
        actual={'A|1':dict(pct=50,actual_start='2026-11-23')}
        s=physical(plan,actual,date(2026,11,24),cal)
        self.assertAlmostEqual(sum(s['planned'].values()),40)
        self.assertEqual(s['real'],{'2026-11-23':20})
        self.assertEqual(s['denominator'],40)
        self.assertEqual(physical(plan,actual,START,cal)['real'],{})

    def test_fleet_progress_keeps_work_outside_the_approved_plan_separate(self):
        cal=annual_calendar()
        stages=[task(backlog=40),task(stage='2',backlog=60)]
        approved=schedule(stages,resources(),cal,START,START)
        catalog=[task(backlog=80),stages[1],task(stage='3',backlog=100),task(stage='4',backlog=50)]
        actual={
            'A|1':dict(pct=50,actual_start=str(START)),
            'A|2':dict(pct=25,actual_start=str(START)),
            'A|3':dict(pct=100,actual_start=str(START),actual_end=str(START)),
        }
        metrics=fleet_progress({'A'},catalog,actual,START,cal,approved)['fleets']['A']
        self.assertEqual(metrics['basis'],'baseline')
        # A etapa 3 entra nos adicionais. A etapa 4 sem apontamento não entra no consolidado.
        self.assertEqual(metrics['backlog_hours'],100)
        self.assertAlmostEqual(metrics['realized_hours'],35)
        self.assertAlmostEqual(metrics['realized_pct'],35)
        self.assertAlmostEqual(metrics['planned_pct'],100)
        self.assertAlmostEqual(metrics['deviation_pp'],-65)
        self.assertEqual(metrics['extra_backlog_hours'],100)
        self.assertEqual(metrics['extra_realized_hours'],100)
        self.assertEqual(metrics['operational_backlog_hours'],200)
        self.assertAlmostEqual(metrics['operational_realized_pct'],67.5)
        self.assertEqual(metrics['outside_activity_count'],2)
        self.assertEqual(metrics['outside_counted'],1)
        untouched=fleet_progress({'A'},catalog,{k:v for k,v in actual.items() if k!='A|3'},START,cal,approved)['fleets']['A']
        self.assertEqual((untouched['backlog_hours'],untouched['outside_counted']),(100,0))

    def test_partial_progress_counts_hours_and_date_corrections_move_the_point(self):
        cal=annual_calendar()
        plan=schedule([task(backlog=40)],resources(),cal,START,START)['rows']
        actual={'A|1':dict(pct=50,actual_start='2026-11-20T08:00',stamp='2026-11-23T13:00:00+00:00')}
        # Lançado com data futura e corrigido para o passado, com o mesmo percentual.
        early=dict(actual[('A|1')],actual_start='2026-11-30T08:00')
        history={'A|1':[('2026-11-23T10:00:00+00:00',early),('2026-11-23T11:00:00+00:00',actual['A|1'])]}
        report=physical(plan,actual,date(2026,11,23),cal,as_of='2026-11-23T12:00:00',history=history)
        self.assertAlmostEqual(sum(report['real'].values()),20)

    def test_calendar_lunch_weekend_holiday_and_exact_duration(self):
        cal=annual_calendar()
        cal['holidays']=['2026-11-23']
        p=schedule([task(duration=8.2)],resources(),cal,date(2026,11,20),date(2026,11,24))['rows'][0]
        self.assertEqual(p['end'],'2026-11-24T07:42:00')
        self.assertFalse(any('T12:' in s['start'] and s['start'][11:16]<'12:30' for s in p['slots']))
        self.assertEqual({s['start'][:10] for s in p['slots']},{'2026-11-20','2026-11-24'})
        with self.assertRaisesRegex(ValueError,'período útil'):
            schedule([task()],resources(),cal,date(2026,11,21),date(2026,11,23))
        progress=physical([p],{'A|1':dict(pct=100,actual_start='2026-11-21',actual_end='2026-11-23')},date(2026,11,24),cal)
        self.assertEqual(progress['real'],{'2026-11-23':40})
        self.assertEqual(progress['issues'],[])

    def test_later_cut_preserves_past_apontamentos_and_counts_weekend_work(self):
        calendar=annual_calendar()
        rows=schedule([task()],resources(),calendar,START,START)['rows']
        history={'A|1':[
            ('2026-11-17T11:30:00+00:00',dict(pct=50,actual_start='2026-11-16T08:00')),
            ('2026-11-21T14:30:00+00:00',dict(pct=100,actual_start='2026-11-16T08:00',actual_end='2026-11-21T11:30')),
        ]}
        on_tuesday=physical(rows,{},date(2026,11,17),calendar,history=history)
        on_thursday=physical(rows,{},date(2026,11,19),calendar,history=history)
        on_saturday=physical(rows,{},date(2026,11,21),calendar,history=history)
        self.assertEqual(on_tuesday['real'],{'2026-11-17':20})
        self.assertEqual(on_thursday['real'],on_tuesday['real'])
        self.assertEqual(on_saturday['real'],{'2026-11-17':20,'2026-11-21':20})

    def test_legacy_finish_on_the_same_day_keeps_the_completion_on_that_day(self):
        calendar=annual_calendar()
        rows=schedule([task()],resources(),calendar,START,START)['rows']
        history={'A|1':[
            ('2026-11-16T12:00:00+00:00',dict(pct=50,actual_start='2026-11-16T08:00')),
            ('2026-11-19T14:00:00+00:00',dict(pct=100,actual_start='2026-11-16T08:00',actual_end='2026-11-16')),
        ]}
        self.assertEqual(physical(rows,{},date(2026,11,19),calendar,history=history)['real'],{'2026-11-16':40})
        history['A|1'][-1][1]['actual_end']='2026-11-15'
        self.assertEqual(physical(rows,{},date(2026,11,19),calendar,history=history)['real'],
                         {'2026-11-16':20,'2026-11-19':20})

    def test_old_loans_do_not_move_people_between_teams(self):
        res=resources()
        res['loans']=[dict(person='Ana',team='E',start=str(START),end=str(START))]
        result=schedule([task('A',crew=2),task('B',sector='Elétrica',crew=1)],
                        res,annual_calendar(),START,START+timedelta(days=1))
        a,b=(next(row for row in result['rows'] if row['fleet']==fleet) for fleet in ('A','B'))
        self.assertEqual(a['start'][:10], str(START))
        self.assertEqual(sorted(a['people']), ['Ana','Bia'])
        self.assertEqual(b['people'], ['Caio'])
        self.assertNotIn('loans', result['resources'])
        self.assertTrue(res['loans'])

    def test_main_box_continuity_and_external_parallelism(self):
        tasks=[task('A','1',resource='Principal',priority=100,duration=1),
               task('A','2',resource='Principal',duration=1,deps=['A|1'],earliest='2026-11-17'),
               task('B','1',resource='Principal',priority=80,duration=1),
               task('A','L',sector='Lubrificação',duration=1)]
        rows={r['id']:r for r in schedule(tasks,resources(),annual_calendar(),START,START+timedelta(days=2))['rows']}
        self.assertEqual(rows['A|1']['box'],rows['A|2']['box'])
        self.assertEqual(rows['A|L']['start'],rows['A|1']['start'])
        self.assertEqual(rows['A|L']['box'],'')
        self.assertGreaterEqual(rows['B|1']['start'],rows['A|2']['end'])

    def test_lubricator_can_work_on_another_fleet_between_stages_and_returns_to_the_first(self):
        res=resources()
        res['teams'][0]['skills']=['Mecânica']
        res['teams'].append(dict(id='L',skills=['Lubrificação'],origin='Lubrificação',capacity=1))
        res['people'].append(dict(id='Lubrificador',team='L'))
        jobs=[task('A','1',sector='Lubrificação',duration=1),
              task('A','2',duration=4,deps=['A|1']),
              task('A','3',sector='Lubrificação',duration=1,deps=['A|2']),
              task('B','1',sector='Lubrificação',duration=1)]
        result=schedule(jobs,res,annual_calendar(),START,START+timedelta(days=1))
        self.assertFalse(result['errors'])
        rows={row['id']:row for row in result['rows']}
        self.assertTrue(all(rows[key]['people']==['Lubrificador'] for key in ('A|1','A|3','B|1')))
        self.assertEqual(rows['A|1']['end'],rows['B|1']['start'])
        self.assertLessEqual(rows['B|1']['end'],rows['A|3']['start'])

    def test_main_box_uses_a_compatible_position_for_the_whole_stay(self):
        res=resources()
        res['boxes'].append(dict(id='03',kind='Principal',classes=[],capacity=1))
        jobs=[task('A','1',resource='Principal',duration=1),
              task('A','2',resource='Principal',required_box='03',deps=['A|1'],duration=1)]
        plan=schedule(jobs,res,annual_calendar(),START,START)
        self.assertFalse(plan['errors'])
        self.assertEqual([row['box'] for row in plan['rows']],['03','03'])
        jobs[0]['required_box']='01'
        plan=schedule(jobs,res,annual_calendar(),START,START)
        self.assertEqual(plan['rows'],[])
        self.assertIn('não têm um box em comum',plan['errors'][0]['reason'])

    def test_initial_executor_selection_considers_next_stage_window_and_absence(self):
        res=resources()
        tomorrow=str(START+timedelta(days=1))
        res['absences']=[dict(person='Ana',start=tomorrow,end=tomorrow)]
        jobs=[task('A','1',duration=1,latest=tomorrow),
              task('A','2',duration=1,earliest=tomorrow,latest=tomorrow,deps=['A|1'])]
        plan=schedule(jobs,res,annual_calendar(),START,START+timedelta(days=1))
        self.assertFalse(plan['errors'])
        self.assertEqual([row['people'] for row in plan['rows']],[['Bia'],['Bia']])

    def test_box_reduction_preserves_parallelism_when_both_fleets_finish_in_time(self):
        res=resources()
        tomorrow=str(START+timedelta(days=1))
        res['boxes'][0]['periods']=[dict(end=str(START),capacity=2),dict(start=tomorrow,capacity=1)]
        for duration in (1,10):
            with self.subTest(duration=duration):
                jobs=[task(fleet,duration=duration,resource='Principal') for fleet in ('A','B')]
                plan=schedule(jobs,res,annual_calendar(),START,START+timedelta(days=4))
                self.assertFalse(plan['errors'])
                first,second=plan['rows']
                if duration==1:
                    self.assertEqual(first['start'],second['start'])
                else:
                    self.assertGreaterEqual(second['start'],first['end'])

    def test_box_reduction_reports_unavoidable_excess_for_fleets_already_inside(self):
        res=resources()
        tomorrow=str(START+timedelta(days=1))
        res['boxes'][0]['periods']=[dict(end=str(START),capacity=2),dict(start=tomorrow,capacity=1)]
        jobs=[task(fleet,duration=10,resource='Principal') for fleet in ('A','B')]
        plan=schedule(jobs,res,annual_calendar(),START,START+timedelta(days=4),occupied={'A':'01','B':'01'})
        self.assertEqual(len(plan['errors']),1)
        self.assertIn('as frotas A, B ainda ocupam o box',plan['errors'][0]['reason'])

    def test_people_not_double_booked_and_running_task_not_preempted(self):
        res=resources()
        res['absences']=[dict(person='Bia',start=str(START),end=str(START+timedelta(days=2)))]
        jobs=[task('A',duration=12),task('B',duration=1,priority=100,earliest='2026-11-17')]
        rows={r['id']:r for r in schedule(jobs,res,annual_calendar(),START,START+timedelta(days=2))['rows']}
        self.assertEqual(rows['A|1']['people'],rows['B|1']['people'])
        self.assertGreaterEqual(rows['B|1']['start'],rows['A|1']['end'])

    def test_diagnostics_and_cancellation(self):
        cal=annual_calendar()
        result=schedule([task(sector='Ajustagem')],resources(),cal,START,START)
        self.assertIn('Sem equipe',result['errors'][0]['reason'])
        result=schedule([task(resource='Ausente')],resources(),cal,START,START)
        self.assertIn('Sem box',result['errors'][0]['reason'])
        with self.assertRaisesRegex(ValueError,'circular'):
            schedule([task(deps=['B|1']),task('B',deps=['A|1'])],resources(),cal,START,START)
        with self.assertRaises(InterruptedError):
            schedule([task()],resources(),cal,START,START,cancelled=lambda:True)

    def test_future_and_invalid_real_dates(self):
        payload=dict(status=STATES[2],pct=100,actual_start='2026-11-16',actual_end='2026-11-20')
        self.assertEqual(validate_actual(payload,START),['2026-11-20'])
        with self.assertRaisesRegex(ValueError,'data válida'):
            validate_actual(payload|{'actual_end':'2026-02-30'},START)
        with self.assertRaisesRegex(ValueError,'anterior'):
            validate_actual(payload|{'actual_end':'2026-11-10'},START)
        p=schedule([task()],resources(),annual_calendar(),START,START)['rows']
        self.assertEqual(physical(p,{'A|1':payload},START,annual_calendar())['real'],{})
        self.assertAlmostEqual(sum(physical(p,{'A|1':payload},date(2026,11,20),annual_calendar())['real'].values()),40)

class BoxRelease(unittest.TestCase):
    stamp=datetime.fromisoformat('2026-11-18T09:00:00-03:00')

    def test_next_box_entry_skips_the_fleet_already_shown_by_a_running_activity(self):
        boxes=[dict(id='01',capacity=1),dict(id='02',capacity=1)]
        plan={'rows':[dict(box='01',fleet='A',id='A|1',start='2026-11-18T08:00',end='2026-11-18T11:00'),
                      dict(box='01',fleet='B',id='B|1',start='2026-11-18T11:00',end='2026-11-18T13:00')]}
        jobs=[task('A'),task('B')]
        actual={'A|1':dict(status=STATES[1],actual_start='2026-11-18T08:30'),
                'B|1':dict(status=STATES[1],actual_start='2026-11-18T11:00')}
        for positions,expected in [({},'01'),
                                   ({'A':dict(box='02',stamp='2026-11-18T07:30:00-03:00')},'02'),
                                   ({'A':dict(box='',stamp='2026-11-18T08:45:00-03:00')},''),
                                   ({'A':dict(box='',stamp='2026-11-18T07:45:00-03:00')},'01')]:
            with self.subTest(registered=positions):
                displayed=displayed_positions(jobs,plan,actual,positions,boxes,self.stamp)
                self.assertEqual(displayed['A']['box'],expected)
                self.assertNotIn('B',displayed)
                if expected=='01':
                    self.assertTrue(displayed['A']['inferred'])
                    upcoming,_=project_box_entries(plan,boxes,positions,self.stamp,displayed=displayed)
                    self.assertEqual(upcoming['01']['planned_fleet'],'B')

    def test_planned_arrival_warns_when_current_occupancy_uses_the_available_capacity(self):
        plan={'rows':[dict(box='01',fleet='B',id='B|1',start='2026-11-18T10:00:00',end='2026-11-18T12:00:00')]}
        boxes=[dict(id='01',capacity=1)]
        positions={'A':dict(box='01',stamp='2026-11-18T08:00:00-03:00')}
        upcoming,risks=project_box_entries(plan,boxes,positions,self.stamp)
        self.assertEqual(upcoming['01']['planned_id'],'B|1')
        self.assertEqual([(risk['planned_fleet'],risk['kind']) for risk in risks],[('B','unconfirmed')])
        self.assertEqual(risks[0]['blocking'],[dict(fleet='A')])
        self.assertEqual(project_box_entries(plan,boxes,{},self.stamp),(upcoming,[]))

    def test_continuous_planned_visit_counts_same_fleet_only_once(self):
        plan={'rows':[
            dict(box='01',fleet='A',id='A|1',start='2026-11-18T08:00:00',end='2026-11-18T08:30:00'),
            dict(box='01',fleet='A',id='A|2',start='2026-11-18T11:00:00',end='2026-11-18T12:00:00'),
            dict(box='01',fleet='B',id='B|1',start='2026-11-18T10:00:00',end='2026-11-18T11:00:00')],
            'stays':[dict(box='01',fleet='A',start='2026-11-18T08:00:00',end='2026-11-18T12:00:00')]}
        boxes=[dict(id='01',capacity=2)]
        positions={'A':dict(box='01',stamp='2026-11-18T08:00:00-03:00')}
        upcoming,risks=project_box_entries(plan,boxes,positions,self.stamp)
        self.assertEqual(upcoming['01']['planned_fleet'],'B')
        self.assertEqual(risks,[])
        self.assertEqual(baseline_release_references(plan,positions,self.stamp),{'A':'2026-11-18T12:00:00-03:00'})

        positions['C']=dict(box='01',stamp='2026-11-18T09:00:00-03:00')
        _,risks=project_box_entries(plan,boxes,positions,self.stamp)
        self.assertEqual([(risk['planned_fleet'],risk['kind']) for risk in risks],[('B','unconfirmed')])
        self.assertEqual(risks[0]['blocking'],[dict(fleet='C')])


class Quiet(API):
    def log_message(self,*args): pass

class CatalogReset(unittest.TestCase):
    def test_reset_refuses_each_cost_or_promise_even_without_actual(self):
        checks=(
            ("INSERT INTO commitment(activity,fleet,promised_end,reason,author,stamp) VALUES('A|1','A','2027-06-09','Box','QA','2027-06-01')",),
            ("INSERT INTO cost_plan VALUES('A',100,'QA','2027-06-01')",),
            ("INSERT INTO cost_batch VALUES(1,'2027-06-01','QA','import','{}')",
             "INSERT INTO cost_line VALUES(1,1,'A','81','1','Peça','Motor',1,100)"),
        )
        for statements in checks:
            with self.subTest(table=statements[-1].split()[2]), tempfile.TemporaryDirectory() as folder:
                store=Store(Path(folder)/'qa.sqlite3')
                with store.db(True) as db:
                    row=task()
                    db.execute('INSERT INTO activity VALUES(?,?,?,?)',(row['id'],row['fleet'],row['stage'],json.dumps(row)))
                    config,_=store.config(db)
                    for statement in statements:
                        db.execute(statement)
                    status=reset_status(db,config,[row],{})
                    self.assertIn('datas prometidas, custos importados ou custos planejados',status['reason'])

    def test_partial_retirement_archives_only_selected_fleets_and_activities(self):
        with tempfile.TemporaryDirectory() as folder:
            store=Store(Path(folder)/'test.sqlite3')
            source=task('QA-PART')
            with store.db(True) as db:
                config,_=store.config(db)
                db.execute('INSERT INTO activity VALUES(?,?,?,?)',(source['id'],source['fleet'],source['stage'],json.dumps(source)))
                tasks=store.tasks(db)
                status,_,_=partial_retirement(db,config,tasks,[],None,{},('fleets',))
                self.assertIn('Atividades do escopo',status['reason'])
                status,updated,changed=partial_retirement(db,config,tasks,[],None,{},('fleets','activities'))
                self.assertEqual(status['reason'],'')
                self.assertEqual(status['counts'],{'fleets':1,'activities':1})
                retire_parts(db,status,updated,changed,'backup.sqlite3')
                self.assertEqual(store.tasks(db),[])
                self.assertTrue(store.tasks(db,include_archived=True)[0]['archive_fleet'])
                saved,_=store.config(db)
                self.assertEqual(saved['resources'],config['resources'])
                change_archive(db,saved,store.tasks(db,include_archived=True),None,{},'equipment','QA-PART',True)
                self.assertEqual(store.tasks(db),[source])

    def test_reset_copies_active_catalog_and_retires_baseline_without_erasing_history(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'test.sqlite3'
            store=Store(path)
            source=task('QA-RESET',resource='Principal')
            with store.db(True) as db:
                config,_=store.config(db)
                config['resources']=resources()
                db.execute('UPDATE settings SET data=?',(json.dumps(config),))
                db.execute('INSERT INTO activity VALUES(?,?,?,?)',('QA-RESET|1','QA-RESET','1',json.dumps(source)))
                plan=schedule([source],config['resources'],config['calendar'],START,START)
                db.execute('INSERT INTO baseline(approved,author,data) VALUES(?,?,?)',('2026-11-19T10:00:00Z','Teste',json.dumps(plan)))
            copy=Path(folder)/'backup.sqlite3'
            with store.db(True,actor='Teste') as db:
                status=reset_status(db,config,store.tasks(db),{})
                self.assertEqual((status['baseline'],status['reason']),(1,''))
                store.backup(copy)
                previous_identity=store.identity(db)
                reset(db,config,store.tasks(db),status,copy.name)
            with store.db() as db:
                self.assertNotEqual(store.identity(db),previous_identity)
                self.assertEqual(store.tasks(db),[])
                current,history=store.baselines(db)
                self.assertIsNone(current)
                self.assertEqual([row['id'] for row in history],[1])
                self.assertIsNone(planning.current_baseline(db))
                self.assertEqual(store.config(db)[0]['resources']['boxes'],[])
            backup=Store(copy)
            with backup.db() as db:
                self.assertEqual(backup.baselines(db)[1],[dict(id=1,author='Teste',approved='2026-11-19T10:00:00Z')])
                self.assertEqual(backup.tasks(db)[0]['id'],'QA-RESET|1')
                self.assertEqual(planning.current_baseline(db),1)

class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.store=Store(Path(cls.tmp.name)/'test.sqlite3')
        populate_fixture(cls.store)
        # O banco é compartilhado pelos testes da classe e uma etapa iniciada ocupa o executante. Cada teste que inicia
        # etapas usa um mecânico só dele (CREW), sem mexer no plano aprovado nem nos cadastros usados pelos outros testes.
        with cls.store.db(True,actor='Preparação') as db:
            config,_=cls.store.config(db)
            known={person['id'] for person in config['resources']['people']}
            config['resources']['people']+=[dict(id=name,team='Equipe Mecânica') for name in CREW.values() if name not in known]
            team=next(t for t in config['resources']['teams'] if t['id']=='Equipe Mecânica')
            team['capacity']=len([p for p in config['resources']['people'] if p['team']==team['id']])
            db.execute('UPDATE settings SET data=?',(json.dumps(config),))
        cls.store.user('editor','editor-pass-2026','encarregado')
        cls.store.user('editor2','editor2-pass-2026','encarregado')
        cls.store.user('gestor','gestor-pass-2026','gestor')
        cls.store.user('admin','admin-pass-2026','administrador')
        cls.store.user('planner','planner-pass-2026','planejador')
        cls.store.user('tv','tv-pass-2026','tv')
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),Quiet)
        cls.server.store=cls.store
        cls.server.planning,cls.server.secure=planning.SimulationWorker(cls.store),False
        cls.server.login_lock,cls.server.attempts=threading.Lock(),{}
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join()
        cls.server.server_close()
        cls.tmp.cleanup()

    def setUp(self):
        self.server.attempts.clear()

    def request(self,client,route,payload=None):
        host,port=self.server.server_address
        body=None if payload is None else json.dumps(payload).encode()
        req=Request(f'http://{host}:{port}/api/{route}',data=body,headers={'Content-Type':'application/json'})
        try:
            with client.open(req,timeout=5) as response:
                return response.status,json.load(response)
        except HTTPError as error:
            with error:
                return error.code,json.load(error)

    def login(self,name):
        client=build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.assertEqual(self.request(client,'login',dict(user=name,password=f'{name}-pass-2026'))[0],200)
        return client

    def test_group_order_is_independent_of_catalog_and_baseline(self):
        admin=self.login('admin')
        planner=self.login('planner')
        editor=self.login('editor')
        state=self.request(admin,'state')[1]
        group='Grupo Ordem QA'
        def add_fleet(fleet):
            row=task(fleet,group=group)
            self.assertEqual(self.request(admin,'task',row)[0],200)
        add_fleet('QA-ORD-1')
        add_fleet('QA-ORD-2')
        revision=self.request(admin,'state')[1]['revision']
        payload=dict(group=group,order=['QA-ORD-2','QA-ORD-1'],revision=revision)
        self.assertEqual(self.request(editor,'planning-order',payload)[0],403)
        self.assertEqual(self.request(planner,'planning-order',{**payload,'order':['QA-ORD-1','QA-ORD-1']})[0],422)
        self.assertEqual(self.request(planner,'planning-order',payload)[0],200)
        self.assertEqual(self.request(planner,'planning-order',payload)[0],409)
        add_fleet('QA-ORD-3')
        after=self.request(admin,'state')[1]
        self.assertEqual(after['baseline'],state['baseline'])
        self.assertEqual(after['config']['group_sequences'][group],payload['order'])
        with self.store.db() as db:
            rows,sequence,_=API.scenario_scope(db,self.store,after['config'],{})
        selected={row['fleet'] for row in rows if row['group']==group}
        self.assertEqual([fleet for fleet in sequence if fleet in selected],payload['order']+['QA-ORD-3'])

    def test_history_identifies_author_with_before_and_after(self):
        admin = self.login('admin')
        viewer = self.login('gestor')
        _, state = self.request(admin,'state')
        config = state['config']
        self.assertEqual(self.request(admin,'config',dict(
            config={**config, 'organization':'Oficina de teste'},revision=state['revision']))[0],200)
        code, result = self.request(admin,'history?actor=admin')
        self.assertEqual(code,200)
        event = next(e for e in result['events'] if e['entity']=='Safra, recursos e calendário')
        code, info = self.request(admin,'history/detail?id='+str(event['id']))
        self.assertEqual(code,200)
        self.assertEqual(info['actor'],'admin')
        self.assertEqual(info['before_data']['organization'],config['organization'])
        self.assertEqual(info['after_data']['organization'],'Oficina de teste')
        self.assertNotIn('hash',json.dumps(info))
        self.assertEqual(self.request(viewer,'history')[0],403)

    def test_scope_from_catalog_creates_mandatory_stages_and_dependencies(self):
        admin=self.login('admin')
        revision=self.request(admin,'state')[1]['revision']
        fleet=dict(fleet='QA-SCOPE',equipment='Trator de escopo',group='Oficina',
                   revision=revision,**{'class':'Classe Escopo'})
        self.assertEqual(self.request(admin,'equipment',fleet)[0],200)
        for ident,deps,mandatory in [('1',[],False),('2',['1'],True),('3',[],False)]:
            revision=self.request(admin,'state')[1]['revision']
            row=dict(cls='Classe Escopo',stage=ident,activity='Teste',system='Chassi',sector='Mecânica',
                     deps=deps,backlog=4,days=.5,crew=1,effort=4,mandatory=mandatory,revision=revision)
            self.assertEqual(self.request(admin,'maintenance-structure',row)[0],200)
        revision=self.request(admin,'state')[1]['revision']
        selection={'class':'Classe Escopo','revision':revision}
        code,preview=self.request(admin,'catalog-scope',{**selection,'preview':True})
        self.assertEqual((code,preview['activities'],preview['fleets']),(200,2,1))
        self.assertEqual(self.request(admin,'catalog-scope',selection)[0],200)
        state=self.request(admin,'state')[1]
        new=[r for r in state['tasks'] if r['fleet']=='QA-SCOPE']
        self.assertEqual([(r['stage'],r['duration'],r['deps']) for r in new],[('1',4,[]),('2',4,['QA-SCOPE|1'])])

    def test_catalog_sync_reviews_changes_and_regenerates_without_rewriting_execution(self):
        admin=self.login('admin')
        cls='Classe revisão QA'
        fleet='QA-SYNC'
        def post(route, values):
            revision=self.request(admin,'state')[1]['revision']
            code,result=self.request(admin,route,{**values,'revision':revision})
            self.assertEqual(code,200,result)
            return result
        post('equipment',dict(fleet=fleet,equipment='Trator revisão',group='Oficina',**{'class':cls}))
        def stage(ident, deps=(), **values):
            return post('maintenance-structure',dict(cls=cls,stage=ident,activity='Revisar',system='Chassi',
                sector='Mecânica',deps=list(deps),backlog=4,days=.5,crew=1,effort=4,mandatory=True)|values)
        stage('1')
        stage('2',['1'])
        stage('3',['2'])
        request={'class':cls}
        self.assertEqual(post('catalog-scope',request)['activities'],3)
        before=self.request(admin,'state')[1]
        steps={row['stage']:row for row in before['tasks'] if row['fleet']==fleet}
        post('task',{**steps['3'],'os':'OS-QA','earliest':'2027-01-07','priority':8})
        stage('1',editing=True,backlog=5)
        stage('4',mandatory=False)
        stage('3',['1','4'],editing=True,backlog=12,crew=2,days=.75,preparation=True,
              dependency_rules={'1':{'type':'II','lag':30}})
        unchanged=post('catalog-scope',{**request,'preview':True})
        self.assertEqual((unchanged['activities'],unchanged['updated']),(1,0))
        sync={**request,'synchronize':True}
        old=post('catalog-scope',{**sync,'preview':True})
        self.assertEqual((old['activities'],old['updated']),(1,2))
        with self.store.db(True,actor='Teste') as db:
            save_actual(db,steps['1']['id'],0,dict(status='Em andamento',pct=30,
                actual_start='2026-11-24T07:30',actual_end=''),'Teste')
        self.assertEqual(self.request(admin,'catalog-scope',{**sync,'revision':before['revision']})[0],409)
        revision=self.request(admin,'state')[1]['revision']
        self.assertEqual(self.request(admin,'catalog-scope',{**sync,'revision':revision,'review':old['review']})[0],409)
        impact=post('catalog-scope',{**sync,'preview':True})
        self.assertEqual((impact['activities'],impact['updated'],impact['protected']),(1,1,[steps['1']['id']]))
        self.assertIn('dependency_rules',impact['fields'])
        self.assertEqual(post('catalog-scope',{**sync,'review':impact['review']})['updated'],1)
        after=self.request(admin,'state')[1]
        self.assertEqual(after['baseline'],before['baseline'])
        by_id={row['id']:row for row in after['tasks']}
        self.assertEqual(by_id[steps['1']['id']]['backlog'],4)
        self.assertEqual(after['actual'][steps['1']['id']]['pct'],30)
        new=by_id[f'{fleet}|3']
        self.assertEqual((new['os'],new['earliest'],new['priority']),('OS-QA','2027-01-07',8))
        self.assertEqual((new['duration'],new['crew'],new['backlog'],new['preparation']),(6,2,12,True))
        self.assertEqual(new['deps'],[f'{fleet}|1',f'{fleet}|4'])
        self.assertEqual(new['dependency_rules'],{f'{fleet}|1':{'type':'II','lag':30}})
        second=post('catalog-scope',{**sync,'preview':True})
        self.assertEqual((second['activities'],second['updated']),(0,0))
        code,job=self.request(admin,'simulation',dict(start='2027-01-07',end='2027-01-20',
                                  ids=[r['id'] for r in by_id.values() if r['fleet']==fleet]))
        self.assertEqual(code,200,job)
        try:
            for _ in range(150):
                _,job=self.request(admin,'simulation',{'action':'status','id':job['id']})
                if job['state'] not in planning.RUNNING:
                    break
                time.sleep(.02)
            self.assertEqual(job['state'],'ready',job)
            self.assertFalse(job['result']['errors'])
            rows={row['id']:row for row in job['result']['rows']}
            self.assertEqual(len(rows),4)
            self.assertLessEqual(rows[f'{fleet}|4']['end'],rows[f'{fleet}|3']['start'])
            self.assertEqual(rows[f'{fleet}|3']['deps'],new['deps'])
        finally:
            self.request(admin,'simulation',{'action':'delete','id':job['id'],'confirmed':True})

    def test_class_window_updates_inherited_activity_dates_without_changing_baseline(self):
        admin=self.login('admin')
        state=self.request(admin,'state')[1]
        cls='Classe janela QA'
        fleet=task('QA-WINDOW',**{'class':cls})
        self.assertEqual(self.request(admin,'task',fleet)[0],200)
        state=self.request(admin,'state')[1]
        first=dict(revision=state['revision'],earliest='2027-01-04',latest='2027-02-26',**{'class':cls})
        self.assertEqual(self.request(admin,'class-window',first|{'latest':'2026-12-20'})[0],422)
        status,result=self.request(admin,'class-window',first)
        self.assertEqual((status,result['activities']),(200,1))
        special=task('QA-WINDOW','2',earliest='2027-01-18',latest='2027-02-12',**{'class':cls})
        self.assertEqual(self.request(admin,'task',special)[0],200)
        state_after=self.request(admin,'state')[1]
        second=first|{'revision':state_after['revision'],'earliest':'2027-01-11','latest':'2027-02-19'}
        self.assertEqual(self.request(admin,'class-window',first)[0],409)
        self.assertEqual(self.request(admin,'class-window',second)[1]['activities'],1)
        final=self.request(admin,'state')[1]
        by_id={row['id']:row for row in final['tasks']}
        self.assertEqual(by_id[fleet['id']]['earliest'],'2027-01-11')
        self.assertEqual(by_id[special['id']]['earliest'],'2027-01-18')
        self.assertEqual(by_id[special['id']]['latest'],'2027-02-12')
        self.assertEqual(final['baseline'],state['baseline'])

    def test_workshop_layout_validates_unique_and_workable_positions(self):
        admin=self.login('admin')
        state=self.request(admin,'state')[1]
        zones=state['plant']['zones']
        self.assertEqual(len(zones),23)
        self.assertEqual(sum(zone.get('fixture')=='ramp' for zone in zones),2)
        boxes=state['config']['resources']['boxes']
        mapped=zones[0]['id']
        boxes[0]['positions']=[mapped]
        self.assertEqual(self.request(admin,'config',
                         dict(config=state['config'],revision=state['revision']))[0],200)
        state=self.request(admin,'state')[1]
        boxes=state['config']['resources']['boxes']
        boxes[1]['positions']=[mapped]
        self.assertEqual(self.request(admin,'config',
                         dict(config=state['config'],revision=state['revision']))[0],422)
        boxes[1]['positions']=['pcm']
        self.assertEqual(self.request(admin,'config',
                         dict(config=state['config'],revision=state['revision']))[0],422)

    def test_absences_and_work_scales_are_saved_normalized_and_validated(self):
        admin=self.login('admin')
        state=self.request(admin,'state')[1]
        config=state['config']
        person=config['resources']['people'][0]['id']
        config['resources']['people'][0].update(scale='4 X 2',cycle_start='01/12/2026')
        config['resources']['absences']=[dict(person=person,kind='ferias',start='15/12/2026',end='2027-01-05')]
        self.assertEqual(self.request(admin,'config',dict(config=config,revision=state['revision']))[0],200)
        state=self.request(admin,'state')[1]
        saved=state['config']['resources']
        self.assertEqual((saved['people'][0]['scale'],saved['people'][0]['cycle_start']),('4x2','2026-12-01'))
        self.assertEqual(saved['absences'],[dict(person=person,kind='Férias',start='2026-12-15',end='2027-01-05')])
        tv=self.login('tv')
        visible=self.request(tv,'state')[1]['config']['resources']['absences']
        self.assertEqual(visible,[dict(person=person,start='2026-12-15',end='2027-01-05')])
        # Sobreposição, executante desconhecido e escala sem início de ciclo são recusados.
        broken=json.loads(json.dumps(state['config']))
        broken['resources']['absences'].append(dict(person=person,kind='Atestado médico',start='2027-01-05',end='2027-01-06'))
        self.assertEqual(self.request(admin,'config',dict(config=broken,revision=state['revision']))[0],422)
        broken['resources']['absences']=[dict(person='nao-existe',kind='Férias',start='2026-12-01',end='2026-12-02')]
        self.assertEqual(self.request(admin,'config',dict(config=broken,revision=state['revision']))[0],422)
        broken['resources']['absences']=[]
        broken['resources']['people'][0].pop('cycle_start')
        self.assertEqual(self.request(admin,'config',dict(config=broken,revision=state['revision']))[0],422)

    def test_bulk_reset_is_blocked_by_operational_records(self):
        admin=self.login('admin')
        code,impact=self.request(admin,'catalog-reset',{'action':'preview'})
        self.assertEqual(code,200)
        self.assertIn('apontamentos',impact['reason'])
        code,_=self.request(admin,'catalog-reset',dict(revision=impact['revision'],confirmation='RETIRAR CADASTROS'))
        self.assertEqual(code,409)

    def test_equipment_and_structure_edits_retain_history_and_protect_keys(self):
        admin = self.login('admin')
        _, state = self.request(admin,'state')
        revision = state['revision']
        fleet = dict(fleet='QA-800',equipment='Trator de teste',group='Grupo QA',revision=revision,
                     **{'class':'Classe QA'})
        self.assertEqual(self.request(admin,'equipment',fleet)[0],200)
        self.assertEqual(self.request(admin,'equipment',fleet)[0],409)
        _, state = self.request(admin,'state')
        self.assertTrue(any(item['fleet']=='QA-800' for item in state['config']['equipment']))
        activity = dict(fleet,stage='1',sector='Mecânica',backlog=8,duration=1,crew=1)
        self.assertEqual(self.request(admin,'task',activity)[0],200)
        _, state = self.request(admin,'state')
        edited = dict(fleet,equipment='Trator revisado',revision=state['revision'],editing=True)
        self.assertEqual(self.request(admin,'equipment',edited)[0],200)
        _, state = self.request(admin,'state')
        self.assertEqual(next(row['equipment'] for row in state['tasks'] if row['fleet']=='QA-800'),'Trator revisado')
        template = dict(cls='Classe QA',stage='1',system='Chassi',activity='Inspecionar',sector='Mecânica',
                        backlog=8,days=1,crew=1,effort=8,mandatory=True,revision=state['revision'])
        self.assertEqual(self.request(admin,'maintenance-structure',dict(template,deps=['2']))[0],422)
        self.assertEqual(self.request(admin,'maintenance-structure',template)[0],200)
        _, state = self.request(admin,'state')
        second = dict(template,stage='2',deps=['1'],revision=state['revision'])
        self.assertEqual(self.request(admin,'maintenance-structure',second)[0],200)
        _, state = self.request(admin,'state')
        edited_stage = dict(template,activity='Revisar chassi',editing=True,revision=state['revision'])
        self.assertEqual(self.request(admin,'maintenance-structure',dict(edited_stage,deps=['2']))[0],422)
        self.assertEqual(self.request(admin,'maintenance-structure',edited_stage)[0],200)
        _, history = self.request(admin,'history?actor=admin')
        self.assertEqual(sum(e['record_key']=='QA-800' and e['entity']=='Equipamento' for e in history['events']),2)
        self.assertTrue(any(e['record_key']=='Classe QA · 1' and e['action']=='Alterou' for e in history['events']))
        viewer = self.login('gestor')
        self.assertEqual(self.request(viewer,'equipment',fleet)[0],403)
        self.assertEqual(self.request(viewer,'maintenance-structure',template)[0],403)

    def test_delete_planning_draft_keeps_baseline_and_audits_actor(self):
        admin = self.login('admin')
        _, before = self.request(admin,'state')
        with self.store.db(True) as db:
            planning.save(db,dict(owner='admin',id='draft-for-audit',state='blocked',start='2027-01-18',end='2027-04-30'))
        self.assertEqual(self.request(admin,'simulation',dict(action='delete',id='draft-for-audit'))[0],422)
        self.assertEqual(self.request(admin,'simulation',dict(action='delete',id='another-draft',confirmed=True))[0],409)
        self.assertEqual(self.request(admin,'simulation',dict(action='delete',id='draft-for-audit',confirmed=True)),(200,{}))
        _, after = self.request(admin,'state')
        self.assertEqual(before['baseline'],after['baseline'])
        _, result = self.request(admin,'history?actor=admin&action=Excluiu')
        event = next(e for e in result['events'] if e['record_key']=='draft-for-audit')
        self.assertEqual(event['entity'],'Planejamento simulado')

    def test_cancel_requires_the_current_draft_and_keeps_baseline(self):
        planner=self.login('admin')
        before=self.request(planner,'state')[1]
        dates={key:before['baseline']['plan'][key] for key in ('start','end')}
        entered=threading.Event()

        def delayed_schedule(_tasks,_resources,_calendar,_start,_end,cancelled,_progress,**_kwargs):
            entered.set()
            deadline=time.monotonic()+4
            while time.monotonic()<deadline:
                if cancelled():
                    raise InterruptedError()
                time.sleep(.01)
            raise AssertionError('O cálculo de teste não recebeu o cancelamento.')

        with patch('planning.schedule',delayed_schedule):
            code,draft=self.request(planner,'simulation',dates)
            self.assertEqual(code,200)
            self.assertTrue(entered.wait(3))
            self.assertEqual(self.request(planner,'simulation',dict(action='cancel',id='previous-id'))[0],409)
            self.assertEqual(self.request(planner,'simulation',dict(action='cancel',id=draft['id']))[0],200)
            deadline=time.monotonic()+3
            while time.monotonic()<deadline:
                status=self.request(planner,'simulation',{'action':'status'})[1]
                if status['state']=='cancelled':
                    break
                time.sleep(.02)
            self.assertEqual(status['state'],'cancelled')
        self.assertEqual(self.request(planner,'state')[1]['baseline'],before['baseline'])
        self.assertEqual(self.request(planner,'simulation',dict(action='delete',id=draft['id'],confirmed=True))[0],200)

    def test_authorization_is_enforced_on_server(self):
        user=self.login('gestor')
        self.assertEqual(self.request(user,'actual',{})[0],403)
        self.assertEqual(self.request(user,'pendency',{})[0],404)
        self.assertEqual(self.request(user,'simulation',{'action':'resequence'})[0],403)
        self.assertEqual(self.request(user,'forecast',{})[0],404)
        self.assertEqual(self.request(user,'approve',{})[0],403)
        self.assertEqual(self.request(user,'config',{})[0],403)
        self.assertEqual(self.request(user,'user',{})[0],403)
        self.assertEqual(self.request(user,'substitution',{})[0],403)
        self.assertEqual(self.request(user,'box-forecast',{})[0],404)
        self.assertEqual(self.request(build_opener(),'state')[0],401)

    def test_financial_data_and_routes_follow_permissions_by_profile(self):
        self.store.user('operacao-com-grants','operacao-com-grants-pass-2026','encarregado',
                        ['config','plan','approve','edit','finance','users'])
        self.store.user('admin-cadastros','admin-cadastros-pass-2026','administrador',['config'])
        clients={name:self.login(name) for name in (
            'admin','planner','editor','gestor','tv','operacao-com-grants','admin-cadastros')}
        with self.store.db(True,actor='Teste de custos') as db:
            activity=db.execute('SELECT id FROM activity ORDER BY id LIMIT 1').fetchone()[0]
            finance=db.execute('INSERT INTO finance(activity,data) VALUES(?,?) RETURNING id',
                               (activity,json.dumps(dict(category='Planejado',amount=203.25,os='QA-OS')))).fetchone()[0]
        def remove_example():
            with self.store.db(True,actor='Teste de custos') as db:
                db.execute('DELETE FROM finance WHERE id=?',(finance,))
        self.addCleanup(remove_example)
        events=self.request(clients['admin'],'history?entity=Custos%20e%20materiais')[1]['events']
        event=next(item['id'] for item in events if item['record_key']==activity)
        for role in ('planner','editor','gestor','tv'):
            with self.subTest(role=role):
                self.assertEqual(self.request(clients[role],'state')[1]['finance'],[])
                self.assertEqual(self.request(clients[role],'finance',{})[0],403)
                self.assertEqual(self.request(clients[role],'approve',{})[0],403)
        self.assertTrue(any(item['id']==finance for item in self.request(clients['admin'],'state')[1]['finance']))
        self.assertEqual(self.request(clients['admin-cadastros'],f'history/detail?id={event}')[0],404)
        self.assertEqual(self.request(clients['admin-cadastros'],'history?entity=Custos%20e%20materiais')[1]['events'],[])
        operation=clients['operacao-com-grants']
        state=self.request(operation,'state')[1]
        self.assertEqual(state['role'],'encarregado')
        for field in ('finance','users','history','archived_tasks','maintenance_structure','planning_candidates'):
            self.assertEqual(state[field],[])
        for route in ('config','finance','validate','user','approve'):
            self.assertEqual(self.request(operation,route,{})[0],403)
        self.assertEqual(self.request(operation,'simulation',{'action':'status'})[0],403)
        self.assertEqual(self.request(operation,'history')[0],403)
        self.assertEqual(self.request(operation,'baseline-version',{'id':state['baseline']['id']})[0],200)
        self.assertEqual(self.request(operation,'baseline-version',{'id':-1})[0],403)
        self.assertEqual(self.request(clients['editor'],'simulation',{'action':'resequence'})[0],403)
        self.assertEqual(self.request(clients['tv'],'dependency',{})[0],404)

    def test_login_hash_leaves_the_sqlite_writer_available(self):
        hashing,release=threading.Event(),threading.Event()
        client=build_opener()
        from app import password_hash as original

        def slow_hash(password,salt):
            hashing.set()
            if not release.wait(3):
                raise RuntimeError('Tempo excedido no teste de login')
            return original(password,salt)

        def log_in():
            results.append(self.request(client,'login',dict(user='gestor',password='gestor-pass-2026'))[0])

        results=[]
        worker=threading.Thread(target=log_in)
        with patch('app.password_hash',slow_hash):
            worker.start()
            try:
                self.assertTrue(hashing.wait(2))
                with closing(sqlite3.connect(self.store.path,timeout=.15)) as db, db:
                    db.execute('BEGIN IMMEDIATE')
            finally:
                release.set()
                worker.join(4)
        self.assertEqual(results,[200])

    def test_shared_login_limit_counts_failures_and_accepts_a_correct_password(self):
        self.login('editor')
        self.assertEqual(self.server.attempts,{})
        invalid=dict(user='admin',password='incorrect-test-password')
        self.assertEqual(self.request(build_opener(),'login',invalid)[0],401)
        self.assertEqual(len(self.server.attempts[('ip','127.0.0.1')]),1)
        now=time.monotonic()
        self.server.attempts.update({('ip','127.0.0.1'):[now]*60,('conta','admin'):[now]*12,('total','login'):[now]*240})
        with patch('app.sleep') as cooldown:
            self.assertEqual(self.request(build_opener(),'login',invalid)[0],429)
            cooldown.assert_called_once_with(2)
        self.login('admin')
        self.login('editor')
        self.assertEqual(len(self.server.attempts[('ip','127.0.0.1')]),60)

    def test_iis_origin_survives_host_rewriting_and_logins_use_the_client_ip(self):
        origin='https://pcm.empresa.example'
        payload=dict(user='admin',password='admin-pass-2026')
        host,port=self.server.server_address
        route=f'http://{host}:{port}/api/login?ignored=sample-value'
        headers={'Content-Type':'application/json','X-PCM-Client-IP':'192.0.2.10'}
        client=build_opener()

        def login(request_origin, credentials):
            request=Request(route,data=json.dumps(credentials).encode(),headers={**headers,'Origin':request_origin})
            return client.open(request,timeout=5)

        with patch.object(self.server,'public_origin',origin,create=True), patch.object(self.server,'secure',True):
            with login(origin,payload) as response:
                self.assertEqual(response.status,200)
                self.assertIn('Secure',response.headers['Set-Cookie'])
            for foreign in (f'http://{host}:{port}','https://outro.empresa.example','http://pcm.empresa.example'):
                with self.subTest(foreign=foreign), self.assertRaises(HTTPError) as rejected:
                    login(foreign,payload)
                self.assertEqual(rejected.exception.code,403)
                rejected.exception.close()
            self.assertEqual(self.server.attempts,{})
            with self.assertLogs('pcm.http',level='INFO') as access_log, self.assertRaises(HTTPError) as denied:
                login(origin,dict(payload,password='incorrect-test-password'))
            self.assertEqual(denied.exception.code,401)
            denied.exception.close()
            self.assertEqual(access_log.output,['INFO:pcm.http:192.0.2.10 POST /api/login 401'])
            self.assertEqual(len(self.server.attempts[('ip','192.0.2.10')]),1)
            self.assertNotIn(('ip',host),self.server.attempts)

        with login(f'http://{host}:{port}',payload) as response:
            self.assertEqual(response.status,200)
            self.assertNotIn('Secure',response.headers['Set-Cookie'])

    def test_inactive_tv_has_its_session_revoked_and_conditional_read_is_authenticated(self):
        admin=self.login('admin')
        tv=self.login('tv')
        host,port=self.server.server_address
        url=f'http://{host}:{port}/api/state'
        with tv.open(url,timeout=3) as state:
            self.assertEqual(json.load(state)['finance'],[])
            tag=state.headers['ETag']
        with self.assertRaises(HTTPError) as unchanged:
            tv.open(Request(url,headers={'If-None-Match':tag}),timeout=3)
        with unchanged.exception as error:
            self.assertEqual(error.code,304)
        self.assertEqual(self.request(admin,'user-status',dict(name='tv',active=False))[0],200)
        try:
            self.assertEqual(self.request(tv,'state')[0],401)
            self.assertEqual(self.request(build_opener(),'login',dict(user='tv',password='tv-pass-2026'))[0],401)
        finally:
            self.assertEqual(self.request(admin,'user-status',dict(name='tv',active=True))[0],200)

    def test_reordered_sequence_changes_the_approved_dates_only_after_review(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store=Store(Path(folder.name)/'resequence.sqlite3')
        self.store.user('admin','admin-pass-2026','administrador')
        self.store.user('editor','editor-pass-2026','encarregado')
        self.server=ThreadingHTTPServer(('127.0.0.1',0),Quiet)
        self.server.store=self.store
        self.server.planning,self.server.secure=planning.SimulationWorker(self.store),False
        self.server.login_lock,self.server.attempts=threading.Lock(),{}
        thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        start=today()-timedelta(days=today().weekday()+7)
        jobs=[task(fleet,group=group,duration=2,earliest=str(start))
              for fleet,group in [('0','A'),('10','A'),('20','A'),('30','B'),('40','B')]]
        res=resources()
        res['teams'][0]['capacity']=1
        with self.store.db(True,actor='Preparação') as db:
            config,_=self.store.config(db)
            config['resources']=res
            db.execute('UPDATE settings SET data=?',(json.dumps(config),))
            for row in jobs:
                db.execute('INSERT INTO activity VALUES(?,?,?,?)',(row['id'],row['fleet'],row['stage'],json.dumps(row)))
            original=schedule(jobs,res,annual_calendar(),start,start+timedelta(days=4))
            original['fleet_sequence']=['0','10','20','30','40']
            approved=planning.add_plan_version(db,original,'Preparação','2026-11-19T10:00:00Z')
            old=next(row for row in original['rows'] if row['id']=='0|1')
            archived_forecast=planning.add_plan_version(db,{**original,'reference_version':approved,
                'rows':[{**row,'start':str(start+timedelta(days=2))+'T10:30:00'} if row['id']=='0|1' else row
                        for row in original['rows']]},'Versão antiga','2026-11-19T11:00:00Z')
            completed=dict(status=STATES[2],pct=100,actual_start=str(start)+'T07:30',actual_end=str(start)+'T08:30')
            db.execute('INSERT INTO actual VALUES(?,?,?)',('0|1',1,json.dumps(completed)))
        admin=self.login('admin')
        editor=self.login('editor')
        state=self.request(admin,'state')[1]
        self.assertEqual(state['baseline']['id'],approved)
        self.assertEqual(state['baseline']['author'],'Preparação')
        self.assertEqual(self.request(admin,'baseline-version',{'id':archived_forecast})[0],200)
        self.assertEqual(self.request(editor,'baseline-version',{'id':archived_forecast})[0],403)
        self.assertEqual(self.request(admin,'validate',{'ids':['10|1','20|1']})[0],200)

        def ready(payload):
            code, job=self.request(admin,'simulation',payload)
            self.assertEqual(code,200,job)
            deadline=time.monotonic()+4
            while time.monotonic()<deadline:
                _,job=self.request(admin,'simulation',{'action':'status'})
                if job['state'] not in planning.RUNNING:
                    break
                time.sleep(.02)
            self.assertEqual(job['state'],'ready',job)
            return job

        generated=ready({'ids':['10|1','20|1'],'revision':state['revision']})
        self.assertEqual(generated['result']['start'],str(start))
        self.assertEqual(generated['result']['end'],str(start))
        order=['0','20','10','30','40']
        request=dict(action='resequence',baseline=approved,revision=state['revision'],fleet_sequence=order,
                     replace=generated['id'])
        self.assertEqual(self.request(editor,'simulation',request)[0],403)
        self.assertEqual(self.request(admin,'simulation',request|{'fleet_sequence':['20','20']})[0],422)
        draft=ready(request)
        planned={row['id']:row for row in draft['result']['rows']}
        self.assertEqual(planned['0|1']['slots'],old['slots'])
        self.assertLess(planned['20|1']['start'],planned['10|1']['start'])
        self.assertLess(planned['30|1']['start'],planned['40|1']['start'])
        self.assertEqual(self.request(editor,'state')[1]['baseline'],state['baseline'])
        with self.store.db(True) as db:
            db.execute("UPDATE actual SET version=version+1 WHERE id='0|1'")
        self.assertEqual(self.request(admin,'approve',{'action':'review','id':draft['id']})[0],409)
        draft=ready(request|{'replace':draft['id']})
        review=self.request(admin,'approve',{'action':'review','id':draft['id']})
        self.assertEqual(review[0],200,review[1])
        code,result=self.request(admin,'approve',dict(id=draft['id'],baseline=approved,confirmed=True))
        self.assertEqual(code,200,result)
        after=self.request(editor,'state')[1]
        self.assertEqual(after['baseline']['id'],result['id'])
        self.assertEqual(after['baseline']['plan']['fleet_sequence'],order)
        self.assertEqual(after['actual']['0|1']['actual_end'],completed['actual_end'])
        self.assertEqual(self.request(admin,'baseline-version',{'id':approved})[1]['plan'],original)
        report=self.request(editor,'physical',{'ids':[row['id'] for row in jobs],'cut':str(today())})[1]
        self.assertNotIn('forecast',report)
        self.assertAlmostEqual(sum(report['planned'].values()),report['denominator'])
        events=self.request(admin,'history?actor=admin')[1]['events']
        event=next(item for item in events if item['entity']=='Sequência de reforma')
        audit=self.request(admin,'history/detail?id='+str(event['id']))[1]
        self.assertEqual((audit['before_data']['versao'],audit['after_data']['ordem']),(approved,order))

    def test_baseline_is_immutable_and_simulation_versioned(self):
        admin=self.login('admin')
        before=self.request(admin,'state')[1]
        base=before['baseline']
        self.assertEqual(self.request(admin,'simulation',dict(start=base['plan']['start'],end=base['plan']['end']))[0],200)
        deadline=time.monotonic()+3
        while time.monotonic()<deadline:
            _,job=self.request(admin,'simulation',{'action':'status'})
            if job['state']!='running':
                break
            time.sleep(.02)
        self.assertEqual(job['state'],'ready')
        self.assertEqual(self.request(admin,'state')[1]['baseline'],base)
        payload=dict(id=job['id'],baseline=base['id'],confirmed=False)
        self.assertEqual(self.request(admin,'approve',payload)[0],422)
        self.assertEqual(self.request(admin,'approve',payload|{'confirmed':True})[0],200)
        new=self.request(admin,'state')[1]
        self.assertGreater(new['baseline']['id'],base['id'])
        self.assertEqual(new['actual'],before['actual'])
        self.assertEqual(self.request(admin,'baseline-version',{'id':base['id']})[1],base)
        repeated=self.request(admin,'approve',payload|{'confirmed':True})
        self.assertEqual(repeated,(200,dict(ok=True,id=new['baseline']['id'],already_published=True)))
        self.assertEqual(self.request(admin,'simulation',{'action':'status'}),(200,{}))
        with self.assertRaises(sqlite3.IntegrityError):
            with self.store.db(True) as db:
                db.execute("UPDATE baseline SET author='tentativa'")

    def test_planner_scenario_survives_worker_restart_and_requires_protected_scope(self):
        admin=self.login('admin')
        self.store.user('admin-planejador','admin-planejador-pass-2026','administrador',['plan'])
        planner=self.login('admin-planejador')
        before=self.request(admin,'state')[1]
        dates={key:before['baseline']['plan'][key] for key in ('start','end')}
        response,job=self.request(planner,'simulation',dict(**dates,ids=['CL-113|01'],allow_late=True))
        self.assertEqual(response,200)
        deadline=time.monotonic()+4
        while time.monotonic()<deadline:
            job=self.request(planner,'simulation',{'action':'status'})[1]
            if job['state'] not in planning.RUNNING:
                break
            time.sleep(.02)
        self.assertEqual(job['state'],'ready')
        self.server.planning=planning.SimulationWorker(self.store)
        self.server.planning.recover()
        self.assertEqual(self.request(planner,'simulation',{'action':'status'})[1],job)
        self.assertEqual(self.request(planner,'simulation',dates)[0],409)
        self.assertEqual(self.request(planner,'approve',{'action':'review','id':job['id']})[0],403)
        self.assertEqual(self.request(admin,'state')[1]['planning_candidates'][0]['id'],job['id'])
        review=self.request(admin,'approve',{'action':'review','id':job['id']})
        self.assertEqual(review[0],200)
        self.assertTrue(review[1]['protected_removed'])
        self.assertEqual(self.request(admin,'approve',dict(id=job['id'],baseline=review[1]['baseline'],
                                                           confirmed=True,allow_removals=True))[0],409)
        self.assertEqual(self.request(admin,'state')[1]['baseline'],before['baseline'])
        self.assertEqual(self.request(planner,'simulation',dict(action='delete',id=job['id'],confirmed=True))[0],200)

    def test_archive_checks_predecessors_and_restores_catalog(self):
        admin=self.login('admin')
        ids=['QA-ARQ|1','QA-ARQ|2']
        for row in (task('QA-ARQ'),task('QA-ARQ','2',deps=ids[:1])):
            self.assertEqual(self.request(admin,'task',row)[0],200)
        def archive(kind,key,restore=False):
            state=self.request(admin,'state')[1]
            return self.request(admin,'catalog-archive',dict(kind=kind,id=key,restore=restore,
                                confirmed=True,revision=state['revision']))
        self.assertEqual(archive('activity',ids[0])[0],409)
        self.assertEqual(archive('activity','CL-101|01')[0],409)
        self.assertEqual(archive('equipment','QA-ARQ')[0],200)
        state=self.request(admin,'state')[1]
        self.assertTrue(set(ids).isdisjoint(row['id'] for row in state['tasks']))
        self.assertTrue(set(ids)<=set(row['id'] for row in state['archived_tasks']))
        self.assertEqual(archive('activity',ids[0],True)[0],409)
        self.assertEqual(archive('equipment','QA-ARQ',True)[0],200)
        self.assertTrue(set(ids)<=set(row['id'] for row in self.request(admin,'state')[1]['tasks']))

    def test_backup_restore_contains_baseline_records_and_real(self):
        backup=Path(self.tmp.name)/'backup.sqlite3'
        restore=Path(self.tmp.name)/'restauracao'/'restored.sqlite3'
        self.store.backup(backup)
        subprocess.run([sys.executable,str(Path(__file__).resolve().parents[1]/'app.py'),'restore','--file',str(backup),'--db',str(restore)],check=True)
        restored=Store(restore)
        with self.store.db() as original, restored.db() as copy:
            for read in ('tasks','baselines','actual','config'):
                self.assertEqual(getattr(self.store,read)(original),getattr(restored,read)(copy))
            self.assertEqual(copy.execute('SELECT count(*) FROM session').fetchone()[0],0)

    def test_box_edits_keep_effective_periods_and_specific_task_links(self):
        admin=self.login('admin')
        initial=self.request(admin,'state')[1]
        current=str(today())
        next_day=str(today()+timedelta(days=1))
        periods=[dict(start='',end=current,capacity=1),dict(start=next_day,end='',capacity=3)]
        box=dict(id='BOX-QA',name='Box de teste',kind='Principal',classes=[],periods=periods,**periods[0])

        def save_box(value):
            state=self.request(admin,'state')[1]
            config=state['config']
            boxes=[box for box in config['resources']['boxes'] if box['id']!='BOX-QA']
            return self.request(admin,'config',dict(revision=state['revision'],
                config={**config,'resources':{**config['resources'],'boxes':[*boxes,*([value] if value else [])]}}))

        self.assertEqual(save_box(box)[0],200)
        self.assertEqual(save_box({**box,'periods':[periods[0],{**periods[1],'start':current}]})[0],422)
        activity=task('QA-BOX',resource='Principal',required_box='BOX-QA')
        self.assertEqual(self.request(admin,'task',activity)[0],200)
        self.assertEqual(self.request(admin,'location',{'fleet':'QA-BOX','box':'BOX-QA','previous_id':None,'confirmed_entry':True,
                                                        'entry_exception_reason':'Teste: frota fora do plano aprovado'})[0],200)
        self.assertEqual(save_box(None)[0],422)
        expired={**periods[0],'end':str(today()-timedelta(days=1))}
        self.assertEqual(save_box({**box,'periods':[expired,periods[1]]})[0],422)
        self.assertEqual(save_box({**box,'name':'Box revisado','periods':[periods[0],{**periods[1],'capacity':4}]})[0],200)
        state=self.request(admin,'state')[1]
        saved=next(box for box in state['config']['resources']['boxes'] if box['id']=='BOX-QA')
        self.assertEqual(saved['name'],'Box revisado')
        self.assertEqual(resource_on(saved,current)['capacity'],1)
        self.assertEqual(resource_on(saved,next_day)['capacity'],4)
        edit={**activity,'revision':state['revision']}
        self.assertEqual(self.request(admin,'task',{**edit,'required_box':'Box 07'})[0],422)
        self.assertEqual(self.request(admin,'task',{**edit,'required_box':''})[0],200)
        state=self.request(admin,'state')[1]
        self.assertFalse(next(row for row in state['tasks'] if row['id']==activity['id']).get('required_box'))
        self.assertEqual(state['baseline'],initial['baseline'])
        self.assertEqual(self.request(admin,'location',{'fleet':'QA-BOX','box':'','previous_id':state['positions']['QA-BOX']['id'],'confirmed_exit':True})[0],200)

    def test_box_risk_uses_registered_positions(self):
        editor=self.login('editor')
        admin=self.login('admin')
        initial=self.request(editor,'state')[1]
        upcoming=next(row for row in initial['baseline']['plan']['rows'] if row['fleet']=='CL-113')
        fleet,box='QA-RISK',upcoming['box']
        self.assertEqual(self.request(admin,'task',task(fleet,resource='Principal'))[0],200)
        # A posição é só o cenário do alerta: o administrador autoriza a entrada fora da ordem da fila.
        self.assertEqual(self.request(admin,'location',dict(fleet=fleet,box=box,previous_id=None,confirmed_entry=True,
                         entry_exception_reason='Teste: posição para o alerta de risco'))[0],200)
        occupied=self.request(editor,'state')[1]
        alert=next(risk for risk in occupied['box_risks'] if risk['planned_id']==upcoming['id'])
        self.assertEqual((alert['kind'],alert['blocking']),('unconfirmed',[dict(fleet=fleet)]))
        self.assertNotIn('box_forecasts',occupied)
        self.assertEqual(self.request(editor,'location',dict(fleet=fleet,box='',previous_id=occupied['positions'][fleet]['id'],confirmed_exit=True))[0],200)
        cleared=self.request(editor,'state')[1]
        self.assertFalse(any(risk['planned_id']==upcoming['id'] for risk in cleared['box_risks']))
        self.assertEqual(cleared['baseline'],initial['baseline'])

    def test_two_editors_receive_conflict_and_apontamento_does_not_change_plan(self):
        first,second=self.login('editor'),self.login('editor2')
        state=self.request(first,'state')[1]
        key='CL-101|01'
        payload=state['actual'][key]|{'id':key,'pct':50,'os':'QA-CL101','os_before':'A DEFINIR'}
        self.assertEqual(self.request(first,'actual',payload)[0],200)
        self.assertEqual(self.request(second,'actual',payload|{'pct':45})[0],409)
        updated=self.request(second,'state')[1]
        self.assertEqual(updated['baseline'],state['baseline'])
        self.assertEqual(updated['actual'][key]['pct'],50)
        self.assertNotIn('labor_hours',updated['actual'][key])
        self.assertEqual(self.request(second,'physical',dict(cut=str(today()),ids=[key],snapshot=state['snapshot']))[0],409)
        self.assertEqual(next(t for t in updated['tasks'] if t['id']==key)['os'],'QA-CL101')

    def test_actual_waits_for_predecessor_and_respects_its_finish_date(self):
        admin=self.login('admin')
        before=str(today()-timedelta(days=1))
        cut=str(today())
        parent=task('QA-PRE',stage='01')
        child=task('QA-PRE',stage='02',deps=[parent['id']])
        for row in (parent,child):
            self.assertEqual(self.request(admin,'task',row)[0],200)
        try:
            progress=dict(version=0,actual_start=before,pct=50,status=STATES[1],**roster(CREW['pre']))
            self.assertEqual(self.request(admin,'actual',progress|{'id':child['id']})[0],422)
            self.assertEqual(self.request(admin,'actual',progress|{'id':parent['id']})[0],200)
            blocked=self.request(admin,'actual',progress|{'id':child['id']})
            self.assertEqual(blocked[0],422)
            self.assertIn(parent['id'],blocked[1]['error'])
            editor=self.login('editor')
            pending=dict(id=child['id'],version=0,status=STATES[0],pct=0,owner='Equipe de manutenção',
                         block_kind='Aguardando peça ou material',block_note='predecessora',notes='Teste')
            self.assertEqual(self.request(editor,'actual',pending)[0],200)
            self.assertEqual(self.request(editor,'actual',pending)[0],409)
            recorded=self.request(admin,'state')[1]['actual'][child['id']]
            self.assertEqual((recorded['status'],recorded['pct'],recorded['actual_start']),(STATES[0],0,''))
            self.assertEqual((recorded['owner'],recorded['block'],recorded['notes'],recorded['author']),
                             (pending['owner'],'Aguardando peça ou material: predecessora',pending['notes'],'editor'))
            self.assertEqual((recorded['block_kind'],recorded['block_note']),('Aguardando peça ou material','predecessora'))
            child_progress=dict(progress,id=child['id'],version=recorded['version'])
            self.assertEqual(self.request(admin,'actual',child_progress)[0],422)
            closure=progress|{'id':parent['id'],'version':1,'status':STATES[2],'pct':100,'actual_end':cut}
            self.assertEqual(self.request(admin,'actual',closure)[0],200)
            self.assertEqual(self.request(admin,'actual',child_progress)[0],422)
            self.assertEqual(self.request(admin,'actual',dict(child_progress,actual_start=cut))[0],200)
        finally:
            with self.store.db(True) as db:
                for row in (child,parent):
                    db.execute('DELETE FROM actual WHERE id=?',(row['id'],))
                    db.execute('DELETE FROM activity WHERE id=?',(row['id'],))

    def test_operational_edit_saves_and_audits_service_order(self):
        admin=self.login('admin')
        editor=self.login('editor')
        row=task('QA-OS',os='A DEFINIR')
        self.assertEqual(self.request(admin,'task',row)[0],200)
        before=self.request(admin,'state')[1]
        body=dict(id=row['id'],version=0,status=STATES[1],pct=25,actual_start=str(today()),
                  os='OS-2027-501',os_before='A DEFINIR',**roster(CREW['os']))
        self.assertEqual(self.request(editor,'actual',body)[0],200)
        state=self.request(admin,'state')[1]
        self.assertEqual(next(task['os'] for task in state['tasks'] if task['id']==row['id']),'OS-2027-501')
        self.assertEqual(state['baseline'],before['baseline'])
        self.assertEqual(state['revision'],before['revision'])
        event=next(event for event in self.request(admin,'history?actor=editor')[1]['events']
                   if event['entity']=='Atividade por frota' and event['record_key']==row['id'])
        detail=self.request(admin,'history/detail?id='+str(event['id']))[1]
        self.assertEqual((detail['before_data']['os'],detail['after_data']['os']),('A DEFINIR','OS-2027-501'))
        self.assertEqual(self.request(editor,'actual',body|{'version':1})[0],409)
        self.assertEqual(self.request(admin,'finance',dict(id=row['id'],category='Realizado',amount=12,
                                                         date=str(today()),label='Teste'))[0],200)
        self.assertEqual(self.request(editor,'actual',body|{'version':1,'os':'OS-502','os_before':'OS-2027-501'})[0],422)
        self.assertEqual(self.request(admin,'state')[1]['actual'][row['id']]['version'],1)

    def test_duplicate_finance_and_future_confirmation(self):
        admin=self.login('admin')
        state=self.request(admin,'state')[1]
        key='CL-113|01'
        self.assertEqual(self.request(admin,'task',next(t for t in state['tasks'] if t['id']==key))[0],409)
        self.assertEqual(self.request(admin,'finance',dict(id=key,category='Realizado',amount=10,date=str(today()),label='Teste'))[0],422)
        actual=state['actual'].get(key,{})
        future=str(today()+timedelta(days=3))
        payload=dict(id=key,version=actual.get('version',0),actual_start=future,status=STATES[1],pct=50,**roster('Técnico 02A'))
        status,body=self.request(admin,'actual',payload)
        self.assertEqual((status,body['future']),(409,[future]))
        self.assertEqual(self.request(admin,'actual',payload|{'confirmed':True,'actual_start':'2026-02-30'})[0],422)
        self.assertEqual(self.request(admin,'actual',payload|{'confirmed':True})[0],422)
        self.assertEqual(self.request(admin,'physical',dict(cut=str(today()),ids=[key]))[1]['real'],{})

    def test_fleet_progress_matches_curva_s_at_cutoff(self):
        viewer=self.login('gestor')
        state=self.request(viewer,'state')[1]
        planned=next(row for row in state['baseline']['plan']['rows'] if row['fleet']=='CL-101')
        for cut in (planned['start'][:10],str(today())):
            with self.subTest(cut=cut):
                payload=dict(cut=cut,snapshot=state['snapshot'])
                status,result=self.request(viewer,'fleet-progress',payload|{'fleets':['CL-101'],'revision':state['revision']})
                self.assertEqual(status,200,result)
                self.assertEqual(result['cut'],cut)
                status,curve=self.request(viewer,'physical',payload|{'ids':[planned['id']]})
                self.assertEqual(status,200,curve)
                planned_hours=sum(hours for day,hours in curve['planned'].items() if day<=cut)
                realized_hours=sum(hours for day,hours in curve['real'].items() if day<=cut)
                self.assertEqual(curve['denominator'],40)
                expected_pct=100*planned_hours/curve['denominator']
                expected_real=0 if cut==planned['start'][:10] else 50
                metrics=result['fleets']['CL-101']
                self.assertEqual(metrics['basis'],'baseline')
                self.assertEqual(metrics['backlog_hours'],curve['denominator'])
                self.assertAlmostEqual(metrics['planned_hours'],planned_hours)
                self.assertAlmostEqual(metrics['realized_hours'],realized_hours)
                self.assertAlmostEqual(metrics['planned_pct'],expected_pct)
                self.assertAlmostEqual(metrics['realized_pct'],expected_real)
                self.assertAlmostEqual(metrics['deviation_pp'],expected_real-expected_pct)

    def test_fleet_progress_outside_baseline_uses_catalog_and_checks_current_state(self):
        admin=self.login('admin')
        editor=self.login('editor')
        fleet='EX-901'
        initial=self.request(editor,'state')[1]
        for stage,backlog in [('1',40),('2',60)]:
            self.assertEqual(self.request(admin,'task',task(fleet,stage,backlog=backlog))[0],200)
        cut=today()-timedelta(days=1)
        current=self.request(editor,'state')[1]
        payload=dict(fleets=[fleet],cut=str(cut),snapshot=current['snapshot'],revision=current['revision'])
        self.assertEqual(self.request(editor,'fleet-progress',payload|{'revision':initial['revision']})[0],409)
        status,result=self.request(editor,'fleet-progress',payload)
        self.assertEqual(status,200,result)
        self.assertEqual(result['fleets'][fleet]['realized_pct'],0)

        for stage,pct in [('1',50),('2',25)]:
            entry=dict(id=f'{fleet}|{stage}',version=0,pct=pct,status=STATES[1],actual_start=str(cut),
                       **roster(CREW['outside'+stage]))
            self.assertEqual(self.request(editor,'actual',entry)[0],200)
        self.assertEqual(self.request(editor,'fleet-progress',payload)[0],409)
        updated=self.request(editor,'state')[1]
        status,result=self.request(editor,'fleet-progress',payload|{'snapshot':updated['snapshot']})
        self.assertEqual(status,200,result)
        self.assertEqual(result['fleets'][fleet]['realized_hours'],0)
        status,result=self.request(editor,'fleet-progress',payload|{'cut':str(today()),'snapshot':updated['snapshot']})
        self.assertEqual(status,200,result)
        metrics=result['fleets'][fleet]
        self.assertEqual(metrics['basis'],'catalog')
        self.assertEqual(metrics['backlog_hours'],100)
        self.assertAlmostEqual(metrics['realized_hours'],35)
        self.assertAlmostEqual(metrics['realized_pct'],35)
        for field in ('planned_hours','planned_pct','deviation_pp'):
            self.assertIsNone(metrics[field])
        self.assertEqual(updated['baseline'],initial['baseline'])

    def test_substitution_releases_planned_fleet_and_preserves_baseline(self):
        admin=self.login('admin')
        editor=self.login('editor')
        replacement=task('EX-900')|{'equipment':'Escavadeira','group':'Obras','class':'Escavadeiras'}
        self.assertEqual(self.request(admin,'task',replacement)[0],200)

        state=self.request(editor,'state')[1]
        base=state['baseline']
        planned=next(r for r in base['plan']['rows'] if r['fleet']=='CL-101')
        box=planned['box']
        # A saída física da troca exige a pausa explícita da atividade já iniciada.
        current=state['actual'][planned['id']]
        code,result=self.request(editor,'actual',dict(id=planned['id'],version=current['version'],
            status=current['status'],pct=current['pct'],actual_start=current['actual_start'],
            paused=True,pause_reason='Aguardando peça ou material'))
        self.assertEqual(code,200,result)
        state=self.request(editor,'state')[1]
        # A posição só prepara o cenário da troca: o administrador autoriza a entrada fora da ordem da fila.
        self.assertEqual(self.request(admin,'location',dict(fleet=planned['fleet'],box=box,previous_id=state['positions'].get(planned['fleet'],{}).get('id'),confirmed_entry=True,
                         entry_exception_reason='Teste: frota prevista no box antes da troca'))[0],200)
        before=self.request(editor,'state')[1]
        payload=dict(baseline=base['id'],planned_id=planned['id'],replacement_fleet=replacement['fleet'],
                     reason='Peça pendente na frota prevista',disposition='Adiada',request_id=str(uuid4()),
                     planned_previous_id=before['positions'][planned['fleet']]['id'],replacement_previous_id=before['positions'].get(replacement['fleet'],{}).get('id'),
                     confirmed_entry=True,confirmed_exit=True)

        self.assertEqual(self.request(editor,'substitution',payload|{'baseline':base['id']+1})[0],409)
        self.assertEqual(self.request(editor,'state')[1],before)
        status,result=self.request(editor,'substitution',payload)
        self.assertEqual(status,200,result)
        self.assertEqual(self.request(editor,'substitution',payload),(200,result))
        self.assertEqual(self.request(editor,'substitution',payload|{'reason':'Outro motivo'})[0],409)

        after=self.request(editor,'state')[1]
        for field in ('baseline','history','tasks','actual','finance','snapshot'):
            self.assertEqual(after[field],before[field],field)
        self.assertEqual(after['positions'][planned['fleet']]['box'],'')
        self.assertEqual(after['positions'][replacement['fleet']]['box'],box)
        self.assertEqual(len(after['substitutions']),len(before['substitutions'])+1)
        event=after['substitutions'][0]
        self.assertEqual(event['id'],result['id'])
        self.assertEqual(event['location_id'],after['positions'][replacement['fleet']]['id'])
        self.assertEqual(event['baseline'],base['id'])
        self.assertEqual(event['planned_fleet'],planned['fleet'])
        self.assertEqual(event['planned_id'],planned['id'])
        self.assertEqual(event['box'],box)
        self.assertEqual(event['reason'],payload['reason'])
        self.assertEqual(event['author'],'editor')
        self.assertEqual(event['stamp'],after['positions'][replacement['fleet']]['stamp'])
        self.assertEqual(event['disposition'],'Adiada')
        self.assertFalse(event['replacement_in_baseline'])
        self.assertTrue(event['compatibility_warning'])
        self.assertTrue(event['planned_departure'])

        self.assertEqual(self.request(editor,'actual',dict(id=replacement['id'],version=0,pct=10,status=STATES[1],
                                                          actual_start=str(today()),**roster(CREW['sub'])))[0],200)
        execution=self.request(editor,'state')[1]
        self.assertEqual(execution['actual'][planned['id']],before['actual'][planned['id']])
        self.assertEqual(execution['actual'][replacement['id']]['pct'],10)
        self.assertEqual(execution['baseline'],base)

    def test_substitution_refuses_to_displace_unrelated_occupant(self):
        editor=self.login('editor')
        candidate=task('QA-SUB-CAP',resource='Principal')
        self.assertEqual(self.request(self.login('admin'),'task',candidate)[0],200)
        state=self.request(editor,'state')[1]
        base=state['baseline']
        planned=next(r for r in base['plan']['rows'] if r['fleet']=='TR-204')
        replacement=next(r for r in base['plan']['rows'] if r['fleet']=='CR-516')
        payload=dict(baseline=base['id'],planned_id=planned['id'],replacement_fleet=candidate['fleet'],
                     reason='O equipamento chegou primeiro',disposition='Aguardando nova data',request_id=str(uuid4()),
                     planned_previous_id=state['positions'].get(planned['fleet'],{}).get('id'),replacement_previous_id=None,confirmed_entry=True)
        first=payload|{'replacement_fleet':replacement['fleet'],'request_id':str(uuid4()),'replacement_previous_id':state['positions'].get(replacement['fleet'],{}).get('id')}
        self.assertEqual(self.request(editor,'substitution',first)[0],200)
        before=self.request(editor,'state')[1]
        self.assertEqual(before['positions'][replacement['fleet']]['box'],planned['box'])
        self.assertNotIn(planned['fleet'],before['positions'])
        self.assertTrue(before['substitutions'][0]['replacement_in_baseline'])
        self.assertFalse(before['substitutions'][0]['planned_departure'])

        status,error=self.request(editor,'substitution',payload)
        self.assertEqual(status,422,error)
        self.assertIn('Capacidade real',error['error'])
        self.assertEqual(self.request(editor,'state')[1],before)

if __name__=='__main__':
    unittest.main()
