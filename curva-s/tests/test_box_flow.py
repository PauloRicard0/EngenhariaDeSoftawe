"""Fluxo do box: capacidade, entrada só de atividade liberada, mesma visita, retenção do Principal e fila única."""
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app import (Store, box_compatibility, latest_positions, plan_next_entries, save_actual, settle_boxes, task_data,
                 today)
from box_release import (OFFICE_TZ, box_admission, displayed_positions, entry_queue, finished_stays, next_stages, reserved_stays)
from motor import STATES, annual_calendar, schedule
from storage import encode, now

LUB = dict(id='LUB', kind='Lubrificação', classes=[], capacity=1)
PRI = dict(id='PRI', kind='Principal', classes=[], capacity=1)
STAMP = datetime(2026, 11, 18, 12, 0, tzinfo=OFFICE_TZ)


def day(n):
    return str(today() - timedelta(days=n))


def stamp(n):
    return (datetime.now(timezone.utc) - timedelta(days=n)).isoformat(timespec='seconds')


class Shop(unittest.TestCase):
    """Oficina em banco temporário: plano aprovado, entradas e conclusões pelas mesmas rotinas da API."""

    def build(self, spec, boxes=(LUB, PRI), deps=None):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name) / 's.sqlite3')
        with self.store.db(True, actor='Teste') as db:
            conf, _ = self.store.config(db)
            resources = conf['resources']
            resources['teams'] = [dict(id='EQ', skills=['Mecânica'], origin='Mecânica', capacity=8)]
            resources['people'] = [dict(id='P1', name='Ana', team='EQ')]
            resources['boxes'] = [dict(box) for box in boxes]
            start = today() - timedelta(days=10)
            start -= timedelta(days=start.weekday())
            tasks = []
            for fleet, stages in spec.items():
                for number, resource in enumerate(stages, 1):
                    task = task_data(dict(fleet=fleet, stage=str(number), equipment=f'Eq {fleet}', group='G',
                                          sector='Mecânica', resource=resource, backlog=4, duration=2, crew=1,
                                          earliest=str(start)) | {'class': 'C'})
                    task['deps'] = (deps or {}).get(f'{fleet}|{number}', [f'{fleet}|{number - 1}'] if number > 1 else [])
                    tasks.append(task)
                    db.execute('INSERT INTO activity VALUES(?,?,?,?)', (task['id'], fleet, str(number), encode(task)))
            plan = schedule(tasks, resources, annual_calendar(), start, start + timedelta(days=40))
            db.execute('INSERT INTO baseline(approved,author,data) VALUES(?,?,?)', (now(), 'Teste', encode(plan)))
            db.execute('UPDATE settings SET data=?,revision=1', (encode(conf),))
        return plan

    def enter(self, db, fleet, box, ago):
        db.execute('INSERT INTO location(fleet,author,stamp,box) VALUES(?,?,?,?)', (fleet, 'admin', stamp(ago), box))

    def run_activity(self, db, key, ago):
        save_actual(db, key, 0, dict(status=STATES[1], pct=30, actual_start=day(ago) + 'T08:00', actual_end=''), 'admin')

    def conclude(self, db, conf, key, start_ago, end_ago):
        fleet = key.split('|')[0]
        visit = db.execute('SELECT id,box FROM location WHERE fleet=? ORDER BY id DESC LIMIT 1', (fleet,)).fetchone()
        save_actual(db, key, 0, dict(status=STATES[2], pct=100, actual_start=day(start_ago) + 'T08:00',
                                     actual_end=day(end_ago) + 'T10:00',
                                     completion_location_id=visit['id'] if visit and visit['box'] else None), 'admin')
        return settle_boxes(db, self.store, conf, concluded=key)

    def shown(self, db, conf):
        base, _ = self.store.baselines(db)
        return displayed_positions(self.store.tasks(db), base['plan'], self.store.actual(db), latest_positions(db),
                                   conf['resources']['boxes'], datetime.now(OFFICE_TZ))

    def history(self, db, fleet):
        return [(row['box'], row['author']) for row in
                db.execute('SELECT box,author FROM location WHERE fleet=? ORDER BY id', (fleet,))]


class Capacity(Shop):
    def test_an_inferred_occupant_fills_the_box_before_an_automatic_entry(self):
        self.build({'X': ['Principal'], 'Y': ['Lubrificação', 'Principal']})
        with self.store.db(True, actor='Teste') as db:
            conf, _ = self.store.config(db)
            self.run_activity(db, 'X|1', 2)                           # X trabalha no Principal sem entrada registrada
            self.enter(db, 'Y', 'LUB', 6)
            exits, entered = self.conclude(db, conf, 'Y|1', 5, 5)
            self.assertEqual(exits, [])  # conclusão não confirma saída física
            self.assertEqual(entered, {})                              # o Principal está ocupado por X (inferido)
            self.assertEqual(self.shown(db, conf)['X']['box'], 'PRI')
            self.assertEqual(self.history(db, 'Y')[-1], ('LUB', 'admin'))

    def test_the_vacancy_check_counts_registered_and_inferred_fleets(self):
        self.build({'X': ['Principal'], 'Y': ['Principal']})
        with self.store.db(True, actor='Teste') as db:
            conf, _ = self.store.config(db)
            self.run_activity(db, 'X|1', 2)
            shown = self.shown(db, conf)
            with self.assertRaisesRegex(ValueError, 'ocupad|Capacidade'):
                box_compatibility(conf, 'PRI', 'Y', 'C', shown)
            registered = latest_positions(db)
            self.assertFalse(box_compatibility(conf, 'PRI', 'Y', 'C', registered))   # só os registrados: passaria

    def test_a_free_box_waits_for_manual_entry(self):
        self.build({'Y': ['Lubrificação', 'Principal']})
        with self.store.db(True, actor='Teste') as db:
            conf, _ = self.store.config(db)
            self.enter(db, 'Y', 'LUB', 6)
            _, entered = self.conclude(db, conf, 'Y|1', 5, 5)
            self.assertEqual(entered, {})
            self.assertEqual(latest_positions(db)['Y']['box'], 'LUB')
            self.assertEqual(plan_next_entries(db,self.store,conf), [])
            self.enter(db, 'Y', '', 4)  # confirmação física pelo operador
            self.assertEqual(latest_positions(db)['Y']['box'], '')


class Released(Shop):
    def test_a_fleet_does_not_enter_a_box_for_an_activity_that_is_still_blocked(self):
        self.build({'A': ['Lubrificação'], 'B': ['Lubrificação', 'Principal']}, deps={'B|2': ['B|1', 'A|1']})
        with self.store.db(True, actor='Teste') as db:
            conf, _ = self.store.config(db)
            self.enter(db, 'B', 'LUB', 6)
            _, entered = self.conclude(db, conf, 'B|1', 5, 5)
            self.assertEqual(entered, {})
            self.assertEqual(self.history(db, 'B')[-1][0], 'LUB')
            self.enter(db, 'B', '', 4)
            self.assertEqual(self.history(db, 'B')[-1][0], '')
            self.assertEqual(plan_next_entries(db, self.store, conf), [])

    def test_the_fleet_is_eligible_after_other_predecessor_is_concluded(self):
        self.build({'A': ['Lubrificação'], 'B': ['Lubrificação', 'Principal']}, deps={'B|2': ['B|1', 'A|1']})
        with self.store.db(True, actor='Teste') as db:
            conf, _ = self.store.config(db)
            self.enter(db, 'B', 'LUB', 6)
            self.enter(db, 'A', 'LUB', 6)
            self.conclude(db, conf, 'B|1', 5, 5)
            _, entered = self.conclude(db, conf, 'A|1', 4, 4)
            self.assertEqual(entered, {})
            self.assertEqual(plan_next_entries(db,self.store,conf), [])  # ainda há presença física
            base,_=self.store.baselines(db)
            self.enter(db, 'B', '', 3)
            self.enter(db, 'A', '', 3)
            entries=entry_queue(base['plan'],self.store.tasks(db),self.store.actual(db),latest_positions(db),datetime.now(OFFICE_TZ),limit=None)
            self.assertTrue(any(e['fleet']=='B' and e['ready'] for e in entries['PRI']))

    def test_next_stages_skips_blocked_activities_and_takes_the_first_released_one(self):
        tasks = [dict(id=f'A|{n}', fleet='A', stage=str(n), resource=r, deps=[]) for n, r in
                 ((1, 'Lubrificação'), (2, 'Principal'), (3, 'Lubrificação'))]
        tasks[1]['deps'] = ['A|1', 'X|1']
        tasks[2]['deps'] = ['A|1']
        plan = dict(rows=[dict(id='A|1', box='LUB', start='2026-11-18T08:00', deps=[]),
                          dict(id='A|2', fleet='A', box='PRI', start='2026-11-19T08:00', deps=[]),
                          dict(id='A|3', fleet='A', box='LUB', start='2026-11-20T08:00', deps=['A|1', 'X|1'])])
        done = dict(status=STATES[2], pct=100, actual_start='2026-11-18T08:00', actual_end='2026-11-18T10:00')
        found = next_stages(tasks, plan, {'A|1': done}, {}, STAMP)
        self.assertEqual([(item['activity'], item['box']) for item in found], [('A|3', 'LUB')])
        queue = entry_queue(plan, tasks, {'A|1': done}, {}, STAMP)
        self.assertEqual([item['planned_id'] for item in queue['LUB']], ['A|3'])
        self.assertNotIn('PRI', queue)
        released = {'A|1': done, 'X|1': dict(done)}
        found = next_stages(tasks, plan, released, {}, STAMP)
        self.assertEqual([(item['activity'], item['box']) for item in found], [('A|2', 'PRI')])

    def test_queue_uses_planned_order_and_counts_inferred_occupancy(self):
        fleets=('10','2')
        tasks=[dict(id=f'{fleet}|{stage}', fleet=fleet, stage=str(stage), resource=resource,
                    deps=[], **{'class':'Trator'})
               for fleet in fleets for stage,resource in ((1,'Lubrificação'),(2,'Principal'))]
        plan=dict(rows=[dict(id=f'{fleet}|2',box='PRI',start='2026-11-19T08:00',deps=[])
                        for fleet in fleets])
        actual={f'{fleet}|1':dict(status=STATES[2],actual_start='2026-11-18T08:00',
                                  actual_end='2026-11-18T10:00') for fleet in fleets}
        shown={'X':dict(fleet='X',box='PRI',inferred=True)}
        result=box_admission(tasks,plan,actual,{},shown,[dict(PRI,capacity=2)],STAMP)['PRI']
        self.assertEqual((result['free'],result['manual_free']),(1,0))
        self.assertEqual([(row['fleet'],row['can_enter']) for row in result['automatic']],
                         [('2',True),('10',False)])



class SameVisit(Shop):
    def test_the_next_stage_in_the_same_box_continues_the_visit(self):
        self.build({'A': ['Lubrificação', 'Lubrificação']})
        with self.store.db(True, actor='Teste') as db:
            conf, _ = self.store.config(db)
            self.enter(db, 'A', 'LUB', 6)
            before = latest_positions(db)['A']['id']
            exits, entered = self.conclude(db, conf, 'A|1', 5, 5)
            self.assertEqual((exits, entered), ([], {}))
            self.assertEqual(latest_positions(db)['A']['id'], before)       # mesma visita, sem sair nem voltar
            self.assertEqual(len(self.history(db, 'A')), 1)

    def test_the_visit_ends_when_the_next_stage_of_the_box_is_not_released_yet(self):
        self.build({'Z': ['Lubrificação', 'Principal', 'Lubrificação']})
        with self.store.db(True, actor='Teste') as db:
            conf, _ = self.store.config(db)
            self.enter(db, 'Z', 'LUB', 6)
            exits, entered = self.conclude(db, conf, 'Z|1', 5, 5)
            self.assertEqual(exits, [])
            self.assertEqual(entered, {})
            self.assertEqual(latest_positions(db)['Z']['box'], 'LUB')
            self.enter(db, 'Z', '', 4)
            self.assertEqual(latest_positions(db)['Z']['box'], '')

    def test_a_blocked_stage_of_the_same_box_does_not_hold_the_visit(self):
        tasks = [dict(id='A|1', fleet='A', stage='1', resource='Lubrificação', deps=[], **{'class': 'C'}),
                 dict(id='A|2', fleet='A', stage='2', resource='Lubrificação', deps=['A|1', 'X|1'], **{'class': 'C'})]
        plan = dict(rows=[dict(id='A|1', box='LUB', start='2026-11-18T08:00', deps=[]),
                          dict(id='A|2', box='LUB', start='2026-11-18T11:00', deps=['A|1', 'X|1'])])
        actual = {'A|1': dict(status=STATES[2], pct=100, actual_start='2026-11-18T08:00', actual_end='2026-11-18T10:00')}
        positions = {'A': dict(fleet='A', box='LUB', stamp='2026-11-18T07:00:00-03:00')}
        found = finished_stays(tasks, actual, positions, [LUB], concluded='A|1', observed=STAMP, plan=plan)
        self.assertEqual([item['fleet'] for item in found], ['A'])
        plan['rows'][1]['deps'] = ['A|1']
        self.assertEqual(finished_stays(tasks, actual, positions, [LUB], concluded='A|1', observed=STAMP, plan=plan), found)
        tasks[1]['deps'] = ['A|1']
        self.assertEqual(finished_stays(tasks, actual, positions, [LUB], concluded='A|1', observed=STAMP, plan=plan), [])


class MainBox(Shop):
    def test_the_main_box_reserves_the_fleet_until_its_last_main_stage(self):
        self.build({'Z': ['Lubrificação', 'Principal', 'Lubrificação', 'Principal']})
        with self.store.db(True, actor='Teste') as db:
            conf, _ = self.store.config(db)
            self.enter(db, 'Z', 'LUB', 9)
            self.conclude(db, conf, 'Z|1', 8, 8)
            self.enter(db, 'Z', 'PRI', 8)
            self.conclude(db, conf, 'Z|2', 7, 7)
            self.assertEqual(latest_positions(db)['Z']['box'], 'PRI')
            base, _ = self.store.baselines(db)
            held = reserved_stays(self.store.tasks(db), base['plan'], self.store.actual(db), latest_positions(db),
                                  conf['resources']['boxes'], datetime.now(OFFICE_TZ))
            self.assertEqual(len(held), 1)
            item = held[0]
            self.assertEqual((item['fleet'], item['box'], item['until'], item['next_activity'], item['next_box'],
                              item['ready']), ('Z', 'PRI', 'Z|4', 'Z|3', 'LUB', True))

    def test_nothing_is_reserved_while_the_fleet_works_in_the_main_box(self):
        tasks = [dict(id='B|1', fleet='B', stage='1', resource='Principal', deps=[], **{'class': 'C'}),
                 dict(id='B|2', fleet='B', stage='2', resource='Principal', deps=['B|1'], **{'class': 'C'})]
        plan = dict(rows=[dict(id='B|1', box='PRI', start='2026-11-18T08:00', deps=[]),
                          dict(id='B|2', box='PRI', start='2026-11-18T11:00', deps=['B|1'])])
        actual = {'B|1': dict(status=STATES[2], pct=100, actual_start='2026-11-18T08:00', actual_end='2026-11-18T10:00')}
        positions = {'B': dict(fleet='B', box='PRI', stamp='2026-11-18T07:00:00-03:00')}
        self.assertEqual(reserved_stays(tasks, plan, actual, positions, [PRI], STAMP), [])


class OneQueue(unittest.TestCase):
    def row(self, fleet, stage, box, start, deps=()):
        return dict(id=f'{fleet}|{stage}', fleet=fleet, box=box, start=start, end=start, deps=list(deps))

    def test_a_fleet_queues_only_for_the_box_of_its_next_activity(self):
        rows = [self.row('A', '1', 'LUB', '2026-11-17T08:00:00'), self.row('A', '2', 'PRI', '2026-11-17T12:00:00', ['A|1'])]
        tasks = [dict(id=row['id'], fleet='A') for row in rows]
        queues = entry_queue({'rows': rows}, tasks, {}, {}, STAMP)
        self.assertEqual([(box, [item['planned_id'] for item in entries]) for box, entries in sorted(queues.items())],
                         [('LUB', ['A|1'])])

    def test_the_fleet_moves_to_the_next_box_queue_when_the_first_activity_is_done(self):
        rows = [self.row('A', '1', 'LUB', '2026-11-17T08:00:00'), self.row('A', '2', 'PRI', '2026-11-17T12:00:00', ['A|1'])]
        tasks = [dict(id=row['id'], fleet='A') for row in rows]
        done = {'A|1': dict(status=STATES[2], pct=100, actual_start='2026-11-17T08:00', actual_end='2026-11-17T10:00')}
        queues = entry_queue({'rows': rows}, tasks, done, {}, STAMP)
        self.assertEqual([(box, [item['planned_id'] for item in entries]) for box, entries in sorted(queues.items())],
                         [('PRI', ['A|2'])])

    def test_a_blocked_first_activity_does_not_hide_a_released_one_in_another_box(self):
        rows = [self.row('A', '1', 'LUB', '2026-11-17T08:00:00', ['X|1']), self.row('A', '2', 'PRI', '2026-11-17T12:00:00')]
        tasks = [dict(id=row['id'], fleet='A') for row in rows]
        queues = entry_queue({'rows': rows}, tasks, {}, {}, STAMP)
        self.assertEqual({box: [(item['planned_id'], item['ready']) for item in entries] for box, entries in queues.items()},
                         {'PRI': [('A|2', True)]})


if __name__ == '__main__':
    unittest.main()
