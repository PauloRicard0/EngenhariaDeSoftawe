"""Regra R1 (12.6): concluir não retira a frota do box; a retirada pendente aparece com prazo. Fila de entrada."""
import http.cookiejar
import json
import sqlite3
import sys
import tempfile
import threading
import unittest
from contextlib import closing
from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parent))

import planning
from app import API, Store, release_finished_boxes, settle_boxes, task_data, today
from box_release import AUTO_ENTRY, AUTO_EXIT, OFFICE_TZ, entry_queue, finished_stays, next_stages
from motor import STATES, annual_calendar, schedule
from storage import encode, now
from support import freeze_module

setUpModule, tearDownModule = freeze_module()

# Lubrificação comporta as três frotas do cenário; o Principal tem uma vaga só, para os testes de box cheio.
LUB = dict(id='LUB', kind='Lubrificação', classes=[], capacity=3)
PRI = dict(id='PRI', kind='Principal', classes=[], capacity=1)
STAMP = datetime(2026, 11, 18, 12, 0, tzinfo=OFFICE_TZ)


def job(fleet, stage, resource, **extra):
    return dict(fleet=fleet, stage=stage, id=f'{fleet}|{stage}', resource=resource, **{'class': 'C'}, **extra)


def report(status, end=''):
    return dict(status=status, pct=100 if status == STATES[2] else 50,
                actual_start='2026-11-18T08:00', actual_end=end)


class Pure(unittest.TestCase):
    def positions(self, fleet='A', box='LUB'):
        return {fleet: dict(fleet=fleet, box=box, stamp='2026-11-18T07:00:00-03:00')}

    def test_a_visit_ends_with_the_activity_in_a_regular_box(self):
        tasks = [job('A', '1', 'Lubrificação'), job('A', '2', 'Principal')]
        actual = {'A|1': report(STATES[2], '2026-11-18T10:00')}
        found = finished_stays(tasks, actual, self.positions(), [LUB, PRI], concluded='A|1')
        self.assertEqual([(item['fleet'], item['box'], item['activity']) for item in found], [('A', 'LUB', 'A|1')])
        self.assertEqual(found[0]['finished_at'], '2026-11-18T10:00')

    def test_the_main_box_keeps_the_fleet_until_every_main_stage_is_done(self):
        tasks = [job('B', '1', 'Principal'), job('B', '2', 'Principal')]
        actual = {'B|1': report(STATES[2], '2026-11-18T10:00')}
        positions = self.positions('B', 'PRI')
        self.assertEqual(finished_stays(tasks, actual, positions, [PRI], concluded='B|1'), [])
        actual['B|2'] = report(STATES[2], '2026-11-18T11:30')
        found = finished_stays(tasks, actual, positions, [PRI], concluded='B|2')
        self.assertEqual([(item['fleet'], item['activity'], item['finished_at']) for item in found],
                         [('B', 'B|2', '2026-11-18T11:30')])

    def test_the_next_stage_is_the_first_open_activity_of_the_plan(self):
        tasks = [job('A', '1', 'Lubrificação'), job('A', '2', 'Principal'), job('A', '3', 'Lubrificação')]
        plan = dict(rows=[dict(id='A|1', box='LUB', start='2026-11-18T08:00'),
                          dict(id='A|2', box='PRI', start='2026-11-19T08:00'),
                          dict(id='A|3', box='LUB', start='2026-11-20T08:00')])
        actual = {'A|1': report(STATES[2], '2026-11-18T10:00')}
        found = next_stages(tasks, plan, actual, {}, STAMP)
        self.assertEqual([(item['fleet'], item['activity'], item['box']) for item in found], [('A', 'A|2', 'PRI')])

    def test_there_is_no_next_stage_while_another_activity_runs_or_when_everything_is_done(self):
        tasks = [job('A', '1', 'Lubrificação'), job('A', '2', 'Principal')]
        plan = dict(rows=[dict(id='A|1', box='LUB', start='2026-11-18T08:00'),
                          dict(id='A|2', box='PRI', start='2026-11-19T08:00')])
        running = {'A|1': report(STATES[2], '2026-11-18T10:00'), 'A|2': report(STATES[1])}
        self.assertEqual(next_stages(tasks, plan, running, {}, STAMP), [])
        done = {'A|1': report(STATES[2], '2026-11-18T10:00'), 'A|2': report(STATES[2], '2026-11-18T11:00')}
        self.assertEqual(next_stages(tasks, plan, done, {}, STAMP), [])
        self.assertEqual(next_stages(tasks, plan, {}, {}, STAMP), [])     # nada concluído: não há de onde sair

    def test_a_fleet_already_in_a_box_or_put_out_by_a_user_after_the_conclusion_is_left_alone(self):
        tasks = [job('A', '1', 'Lubrificação'), job('A', '2', 'Principal')]
        plan = dict(rows=[dict(id='A|2', box='PRI', start='2026-11-19T08:00')])
        actual = {'A|1': report(STATES[2], '2026-11-18T10:00')}
        inside = dict(A=dict(fleet='A', box='LUB', stamp='2026-11-18T07:00:00-03:00', author='Ana'))
        self.assertEqual(next_stages(tasks, plan, actual, inside, STAMP), [])
        by_user = dict(A=dict(fleet='A', box='', stamp='2026-11-18T11:00:00-03:00', author='Ana'))
        self.assertEqual(next_stages(tasks, plan, actual, by_user, STAMP), [])
        before = dict(A=dict(fleet='A', box='', stamp='2026-11-18T09:00:00-03:00', author='Ana'))
        self.assertEqual([item['fleet'] for item in next_stages(tasks, plan, actual, before, STAMP)], ['A'])
        by_system = dict(A=dict(fleet='A', box='', stamp='2026-11-18T11:00:00-03:00', author=AUTO_EXIT))
        self.assertEqual([item['fleet'] for item in next_stages(tasks, plan, actual, by_system, STAMP)], ['A'])

    def test_the_fleets_with_the_earliest_next_activity_take_the_vacancies_first(self):
        tasks = [job('A', '1', 'Lubrificação'), job('A', '2', 'Principal'),
                 job('B', '1', 'Lubrificação'), job('B', '2', 'Principal')]
        plan = dict(rows=[dict(id='A|2', box='PRI', start='2026-11-20T08:00'),
                          dict(id='B|2', box='PRI', start='2026-11-19T08:00')])
        actual = {key: report(STATES[2], '2026-11-18T10:00') for key in ('A|1', 'B|1')}
        found = next_stages(tasks, plan, actual, {}, STAMP)
        self.assertEqual([item['fleet'] for item in found], ['B', 'A'])

    def test_an_activity_in_progress_for_the_same_box_keeps_the_fleet(self):
        tasks = [job('A', '1', 'Lubrificação'), job('A', '2', 'Lubrificação')]
        actual = {'A|1': report(STATES[2], '2026-11-18T10:00'), 'A|2': report(STATES[1])}
        self.assertEqual(finished_stays(tasks, actual, self.positions(), [LUB], concluded='A|1'), [])
        self.assertEqual(finished_stays(tasks, actual, self.positions(), [LUB]), [])

    def test_only_activities_that_need_this_kind_of_box_count(self):
        tasks = [job('A', '1', ''), job('A', '2', 'Pintura'), job('A', '3', 'Lubrificação', required_box='OUTRO')]
        actual = {task['id']: report(STATES[2], '2026-11-18T10:00') for task in tasks}
        self.assertEqual(finished_stays(tasks, actual, self.positions(), [LUB], concluded='A|1'), [])
        self.assertEqual(finished_stays(tasks, actual, self.positions(), [LUB]), [])

    def test_the_conclusion_of_another_fleet_does_not_release_this_one(self):
        tasks = [job('A', '1', 'Lubrificação'), job('B', '1', 'Lubrificação')]
        actual = {'B|1': report(STATES[2], '2026-11-18T10:00')}
        self.assertEqual(finished_stays(tasks, actual, self.positions(), [LUB], concluded='B|1'), [])

    def test_concluding_an_activity_that_does_not_use_the_box_keeps_the_fleet(self):
        # A frota voltou ao box depois de concluir A|1; a conclusão de A|3 (sem box) não deve tirá-la de lá.
        tasks = [job('A', '1', 'Lubrificação'), job('A', '3', '')]
        actual = {'A|1': report(STATES[2], '2026-11-18T09:00'), 'A|3': report(STATES[2], '2026-11-18T10:00')}
        self.assertEqual(finished_stays(tasks, actual, self.positions(), [LUB], concluded='A|3'), [])
        self.assertEqual([item['activity'] for item in finished_stays(tasks, actual, self.positions(), [LUB], concluded='A|1')], ['A|1'])

    def test_a_fleet_outside_any_box_is_left_alone(self):
        tasks = [job('A', '1', 'Lubrificação')]
        actual = {'A|1': report(STATES[2], '2026-11-18T10:00')}
        self.assertEqual(finished_stays(tasks, actual, self.positions(box=''), [LUB], concluded='A|1'), [])
        self.assertEqual(finished_stays(tasks, actual, {}, [LUB]), [])

    def test_the_cleanup_of_old_records_needs_every_activity_of_the_box_concluded(self):
        tasks = [job('A', '1', 'Lubrificação'), job('A', '2', 'Lubrificação')]
        actual = {'A|1': report(STATES[2], '2026-11-18T10:00')}
        self.assertEqual(finished_stays(tasks, actual, self.positions(), [LUB]), [])
        actual['A|2'] = report(STATES[2], '2026-11-18T11:00')
        found = finished_stays(tasks, actual, self.positions(), [LUB])
        self.assertEqual([(item['activity'], item['finished_at']) for item in found], [('A|2', '2026-11-18T11:00')])


class Queue(unittest.TestCase):
    def row(self, fleet, start, stage='1', box='LUB', **extra):
        return dict(dict(id=f'{fleet}|{stage}', fleet=fleet, box=box, start=start, end=start, deps=[]), **extra)

    def test_late_fleets_come_first_oldest_first_then_the_upcoming_ones(self):
        rows = [self.row('D', '2026-11-19T08:00:00'), self.row('B', '2026-11-18T09:00:00'),
                self.row('C', '2026-11-18T11:00:00'), self.row('A', '2026-11-17T08:00:00')]
        tasks = [dict(id=row['id'], fleet=row['fleet']) for row in rows]
        queue = entry_queue({'rows': rows}, tasks, {}, {}, STAMP)['LUB']
        self.assertEqual([(item['fleet'], item['late']) for item in queue],
                         [('A', True), ('B', True), ('C', True), ('D', False)])

    def test_fleets_already_in_the_box_finished_or_running_are_not_queued(self):
        rows = [self.row('A', '2026-11-18T08:00:00'), self.row('B', '2026-11-18T08:00:00'),
                self.row('C', '2026-11-18T08:00:00'), self.row('D', '2026-11-18T08:00:00')]
        tasks = [dict(id=row['id'], fleet=row['fleet']) for row in rows]
        actual = {'B|1': report(STATES[2], '2026-11-18T09:00'), 'C|1': report(STATES[1])}
        positions = {'A': dict(box='LUB')}
        queue = entry_queue({'rows': rows}, tasks, actual, positions, STAMP)
        self.assertEqual([item['fleet'] for item in queue['LUB']], ['D'])

    def test_a_fleet_appears_once_per_box_with_its_earliest_pending_activity(self):
        rows = [self.row('A', '2026-11-18T10:00:00', '2'), self.row('A', '2026-11-18T08:00:00', '1')]
        tasks = [dict(id=row['id'], fleet='A') for row in rows]
        queue = entry_queue({'rows': rows}, tasks, {}, {}, STAMP)['LUB']
        self.assertEqual([(item['fleet'], item['planned_id']) for item in queue], [('A', 'A|1')])

    def test_a_fleet_waiting_for_a_predecessor_is_marked_and_ranked_after_the_ready_ones(self):
        rows = [self.row('A', '2026-11-18T08:00:00', deps=['X|1']), self.row('B', '2026-11-18T09:00:00')]
        tasks = [dict(id=row['id'], fleet=row['fleet']) for row in rows]
        queue = entry_queue({'rows': rows}, tasks, {}, {}, STAMP)['LUB']
        self.assertEqual([(item['fleet'], item['ready']) for item in queue], [('B', True), ('A', False)])
        actual = {'X|1': report(STATES[2], '2026-11-18T08:00')}
        queue = entry_queue({'rows': rows}, tasks, actual, {}, STAMP)['LUB']
        self.assertEqual([(item['fleet'], item['ready']) for item in queue], [('A', True), ('B', True)])

    def test_a_blocked_late_fleet_does_not_precede_a_released_fleet(self):
        rows = [self.row('A', '2026-11-18T08:00:00', deps=['X|1']), self.row('B', '2026-11-19T08:00:00')]
        tasks = [dict(id=row['id'], fleet=row['fleet']) for row in rows]
        queue = entry_queue({'rows': rows}, tasks, {}, {}, STAMP)['LUB']
        self.assertEqual([(item['fleet'], item['late'], item['ready']) for item in queue],
                         [('B', False, True), ('A', True, False)])

    def test_a_start_to_start_predecessor_only_needs_to_have_started(self):
        rule = {'X|1': {'type': 'II'}}
        rows = [self.row('A', '2026-11-18T08:00:00', deps=['X|1'], dependency_rules=rule),
                self.row('B', '2026-11-18T09:00:00', deps=['X|1'])]
        tasks = [dict(id=row['id'], fleet=row['fleet']) for row in rows]
        actual = {'X|1': report(STATES[1])}
        queue = entry_queue({'rows': rows}, tasks, actual, {}, STAMP)['LUB']
        self.assertEqual({item['fleet']: item['ready'] for item in queue}, {'A': True, 'B': False})

    def test_predecessor_must_have_met_the_lag_by_the_time_of_the_queue(self):
        rules = {'X|1': {'type': 'II', 'lag': 60}}
        row = self.row('A', '2026-11-18T08:00:00', deps=['X|1'], dependency_rules=rules)
        plan = {'rows': [row]}
        actual = {'X|1': {**report(STATES[1]), 'actual_start': '2026-11-18T11:30'}}
        self.assertFalse(entry_queue(plan, [row], actual, {}, STAMP)['LUB'][0]['ready'])
        self.assertTrue(entry_queue(plan, [row], actual, {}, STAMP + timedelta(minutes=30))['LUB'][0]['ready'])

    def test_the_queue_is_limited_and_ignores_rows_without_a_box(self):
        rows = [self.row(f'F{i:02d}', f'2026-11-17T{8 + i % 10:02d}:00:00') for i in range(20)] + [self.row('Z', '2026-11-17T08:00:00', box='')]
        tasks = [dict(id=row['id'], fleet=row['fleet']) for row in rows]
        queue = entry_queue({'rows': rows}, tasks, {}, {}, STAMP, limit=5)
        self.assertEqual(len(queue['LUB']), 5)
        self.assertNotIn('', queue)


class Quiet(API):
    def log_message(self, *args):
        pass


def build(store):
    """Duas frotas no box de lubrificação, uma no box principal e uma atrasada na fila."""
    with store.db(True, actor='Teste') as db:
        conf, _ = store.config(db)
        resources = conf['resources']
        # Cada frota que espera entrada reserva um executante na ordem da fila: o pool precisa cobrir todas, com folga.
        resources['teams'] = [dict(id='EQ', skills=['Mecânica', 'Lubrificação'], origin='Mecânica', capacity=8)]
        resources['people'] = [dict(id=f'P{n}', name=f'Pessoa {n}', team='EQ') for n in range(1, 9)]
        resources['boxes'] = [LUB, PRI]
        start = today() - timedelta(days=10)
        start -= timedelta(days=start.weekday())
        tasks = []
        for fleet, stage, resource in (('A', '1', 'Lubrificação'), ('A', '2', 'Lubrificação'), ('B', '1', 'Principal'),
                                       ('B', '2', 'Principal'), ('C', '1', 'Lubrificação')):
            item = task_data(dict(fleet=fleet, stage=stage, os='OS-QA-'+fleet, equipment=f'Equip {fleet}', group='G', sector='Mecânica',
                                  resource=resource, backlog=4, duration=2, crew=1, earliest=str(start)) | {'class': 'C'})
            tasks.append(item)
            db.execute('INSERT INTO activity VALUES(?,?,?,?)', (item['id'], fleet, stage, encode(item)))
        plan = schedule(tasks, resources, annual_calendar(), start, start + timedelta(days=30))
        db.execute('INSERT INTO baseline(approved,author,data) VALUES(?,?,?)', (now(), 'Teste', encode(plan)))
        db.execute('UPDATE settings SET data=?,revision=1', (encode(conf),))
    return plan


class Integration(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / 'test.sqlite3'
        self.store = Store(self.path)
        self.plan = build(self.store)
        self.store.user('editor', 'editor-pass-2026', 'encarregado')
        self.store.user('admin', 'admin-pass-2026', 'administrador')
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Quiet)
        self.server.store = self.store
        self.server.planning, self.server.secure = planning.SimulationWorker(self.store), False
        self.server.login_lock, self.server.attempts = threading.Lock(), {}
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.editor = self.login('editor')
        self.admin = self.login('admin')

    def tearDown(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()
        self.tmp.cleanup()

    def request(self, client, route, payload=None):
        host, port = self.server.server_address
        body = None if payload is None else json.dumps(payload).encode()
        req = Request(f'http://{host}:{port}/api/{route}', data=body, headers={'Content-Type': 'application/json'})
        try:
            with client.open(req, timeout=10) as response:
                return response.status, json.load(response)
        except HTTPError as error:
            with error:
                return error.code, json.load(error)

    def login(self, name):
        client = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.assertEqual(self.request(client, 'login', dict(user=name, password=f'{name}-pass-2026'))[0], 200)
        return client

    def enter(self, fleet, box, exceptional=False):
        """Registra a entrada como o encarregado. Com `exceptional`, o administrador autoriza a entrada fora da ordem da fila,
        para os testes cujo assunto é a saída do box e não a fila."""
        client = self.admin if exceptional else self.editor
        state = self.request(client, 'state')[1]
        previous = state['positions'].get(fleet, {}).get('id')
        source = state.get('box_positions', {}).get(fleet, {}).get('box') or state['positions'].get(fleet, {}).get('box')
        payload = dict(fleet=fleet, box=box, previous_id=previous,
                       confirmed_entry=bool(box), confirmed_exit=bool(source and source != box))
        if exceptional:
            payload['entry_exception_reason'] = 'Teste: entrada autorizada fora da ordem da fila'
        self.assertEqual(self.request(client, 'location', payload)[0], 200)

    def report(self, key, status, **extra):
        state = self.request(self.editor, 'state')[1]
        before = state['actual'].get(key, {'version': 0})
        yesterday = str(today() - timedelta(days=1))
        # Executante confirmado no primeiro início (regra atual); um por frota, para as frotas não disputarem a mesma pessoa.
        crew = [f"P{1 + ord(key.split('|')[0][0]) % 8}"]
        payload = dict(id=key, version=before['version'], status=status, pct=100 if status == STATES[2] else 50,
                       actual_start=yesterday + 'T08:00', actual_end=yesterday + 'T10:00' if status == STATES[2] else '',
                       notes='', block='', owner='', confirmed=True,  # horário fora do turno não é o assunto aqui
                       people=crew, start_roster_confirmed=True) | extra
        # Fixtures that intentionally seed/correct past execution use the explicit
        # history command. Tests for missing justification override these fields.
        from historical_execution import action_required
        historical=action_required(before,payload)
        if historical:
            payload.setdefault('history_action',historical)
            payload.setdefault('history_reason','Histórico conferido para o cenário de teste')
        return self.request(self.editor, 'actual', payload)

    def position(self, fleet):
        return self.request(self.admin, 'state')[1]['positions'][fleet]

    def add_fleet(self, *stages, chain=False):
        """Cadastra uma frota nova, sem andamento, e aprova um planejamento que a inclui. `chain` liga cada etapa à anterior."""
        with self.store.db(True, actor='Teste') as db:
            conf, _ = self.store.config(db)
            for number, (fleet, stage, resource) in enumerate(stages):
                item = task_data(dict(fleet=fleet, stage=stage, os='OS-QA-'+fleet, equipment=f'Equip {fleet}', group='G', sector='Mecânica',
                                      resource=resource, backlog=4, duration=2, crew=1,
                                      earliest=str(today() - timedelta(days=10))) | {'class': 'C'})
                if chain and number and stages[number - 1][0] == fleet:
                    item['deps'] = [f'{fleet}|{stages[number - 1][1]}']
                db.execute('INSERT INTO activity VALUES(?,?,?,?)', (item['id'], fleet, stage, encode(item)))
            start = today() - timedelta(days=10)
            start -= timedelta(days=start.weekday())
            plan = schedule(self.store.tasks(db), conf['resources'], annual_calendar(), start, start + timedelta(days=30))
            db.execute('INSERT INTO baseline(approved,author,data) VALUES(?,?,?)', (now(), 'Teste', encode(plan)))

    def pending(self, client=None):
        return {item['fleet']: item for item in self.request(client or self.admin, 'state')[1]['box_pending_exits']}

    def test_concluding_the_activity_keeps_the_fleet_in_the_box_awaiting_removal(self):
        self.add_fleet(('D', '1', 'Lubrificação'), ('D', '2', 'Principal'))
        self.enter('D', 'LUB')
        self.assertEqual(self.report('D|1', STATES[1])[0], 200)
        self.assertNotIn('D', self.pending())
        code, result = self.report('D|1', STATES[2])
        self.assertEqual((code, result['released']), (200, []))
        position = self.position('D')
        self.assertEqual(position['box'], 'LUB')                    # a conclusão nunca move a frota
        self.assertNotEqual(position['author'], AUTO_EXIT)
        waiting = self.pending()['D']
        self.assertEqual((waiting['box'], waiting['activity']), ('LUB', 'D|1'))
        self.assertTrue(waiting['overdue'])                         # concluída ontem: passou do prazo de 4 h
        self.assertNotIn('D|2', self.request(self.admin, 'state')[1]['actual'])
        self.enter('D', '')                                          # retirada registrada por uma pessoa
        self.assertEqual(self.position('D')['box'], '')
        self.assertNotIn('D', self.pending())
        self.enter('D', 'PRI', exceptional=True)
        self.assertEqual(self.position('D')['box'], 'PRI')

    def test_now_uses_the_server_clock_to_start_and_conclude(self):
        """A tela Hoje não envia horário: o início e o fim "agora" vêm do relógio do servidor."""
        self.add_fleet(('D', '1', 'Lubrificação'), ('D', '2', 'Principal'))
        self.enter('D', 'LUB')
        blank = dict(actual_start='', actual_end='', notes='', block='', owner='')
        crew = dict(people=['P5'], start_roster_confirmed=True)       # executante real confirmado no primeiro início
        code, _ = self.request(self.editor, 'actual', dict(id='D|1', version=0, status=STATES[1], pct=0, now='start', **blank, **crew))
        self.assertEqual(code, 200)
        record = self.request(self.admin, 'state')[1]['actual']['D|1']
        self.assertRegex(record['actual_start'], r'^\d{4}-\d\d-\d\dT\d\d:\d\d$')
        self.assertEqual(record['actual_start'][:10], str(today()))
        self.assertEqual((record['status'], record['pct'], record['actual_end']), (STATES[1], 0, ''))
        code, _ = self.request(self.editor, 'actual', dict(id='D|1', version=record['version'], status=STATES[1], pct=40,
                                                           **{**blank, 'actual_start': record['actual_start']}))
        self.assertEqual(code, 200)
        record = self.request(self.admin, 'state')[1]['actual']['D|1']
        code, result = self.request(self.editor, 'actual', dict(id='D|1', version=record['version'], status=STATES[2], pct=100,
                                                                now='end', **{**blank, 'actual_start': record['actual_start']}))
        self.assertEqual(code, 200)
        self.assertEqual(result['released'], [])
        done = self.request(self.admin, 'state')[1]['actual']['D|1']
        self.assertEqual(done['status'], STATES[2])
        self.assertEqual(done['actual_start'], record['actual_start'])
        self.assertEqual(done['actual_end'][:10], str(today()))
        self.assertGreaterEqual(done['actual_end'], done['actual_start'])
        waiting = self.pending()['D']
        self.assertFalse(waiting['overdue'])                         # acabou de concluir: dentro do prazo
        self.assertLess(waiting['waiting_hours'], 4)

    def test_now_also_starts_an_activity_that_is_concluded_in_one_step(self):
        self.add_fleet(('D', '1', 'Lubrificação'), ('D', '2', 'Principal'))
        self.enter('D', 'LUB')
        code, _ = self.request(self.editor, 'actual', dict(id='D|1', version=0, status=STATES[2], pct=100, now='end',
                                                           actual_start='', actual_end='', notes='', block='', owner='',
                                                           people=['P5'], start_roster_confirmed=True,
                                                           history_action='register',history_reason='Registro único de serviço já encerrado'))
        self.assertEqual(code, 200)
        done = self.request(self.admin, 'state')[1]['actual']['D|1']
        self.assertEqual(done['actual_start'], done['actual_end'])
        self.assertEqual(self.position('D')['box'], 'LUB')
        self.assertIn('D', self.pending())

    def test_now_rejects_an_unknown_moment(self):
        self.add_fleet(('D', '1', 'Lubrificação'))
        code, body = self.request(self.editor, 'actual', dict(id='D|1', version=0, status=STATES[1], pct=0, now='tomorrow',
                                                              actual_start='', actual_end='', notes='', block='', owner=''))
        self.assertEqual(code, 422)
        self.assertIn('inválido', body['error'])
        self.assertNotIn('D|1', self.request(self.admin, 'state')[1]['actual'])

    def test_the_next_box_being_full_does_not_change_the_pending_removal(self):
        self.add_fleet(('D', '1', 'Lubrificação'), ('D', '2', 'Principal'))
        self.enter('B', 'PRI')
        self.enter('D', 'LUB')
        self.report('D|1', STATES[1])
        code, result = self.report('D|1', STATES[2])
        self.assertEqual((code, result['released']), (200, []))
        self.assertEqual(self.position('D')['box'], 'LUB')
        self.assertEqual(self.position('B')['box'], 'PRI')
        self.assertEqual(self.pending()['D']['box'], 'LUB')
        self.enter('D', '')
        queue = self.request(self.admin, 'state')[1]['box_queue']
        self.assertIn('D', [item['fleet'] for item in queue['PRI']])

    def test_the_fleet_stays_in_the_box_when_the_next_activity_uses_it_too(self):
        self.enter('A', 'LUB')
        self.report('A|1', STATES[1])
        result = self.report('A|1', STATES[2])[1]
        self.assertEqual(result['released'], [dict(fleet='A', box='LUB', to='LUB')])
        position = self.position('A')
        self.assertEqual((position['box'], position['author']), ('LUB', 'editor'))     # mesma visita: sem saída nem nova entrada
        self.assertNotIn('A|2', self.request(self.admin, 'state')[1]['actual'])
        self.report('A|2', STATES[1])                               # iniciar a etapa 2 não muda a posição
        self.assertEqual(self.position('A')['box'], 'LUB')

    def test_the_last_activity_leaves_the_fleet_awaiting_removal(self):
        self.enter('A', 'LUB')
        for key in ('A|1', 'A|2'):
            self.report(key, STATES[1])
            result = self.report(key, STATES[2])[1]
        self.assertEqual(result['released'], [])
        self.assertEqual(self.position('A')['box'], 'LUB')
        self.assertEqual(self.pending()['A']['activity'], 'A|2')

    def test_no_automatic_movement_is_recorded_in_the_history(self):
        self.add_fleet(('D', '1', 'Lubrificação'), ('D', '2', 'Principal'))
        self.enter('D', 'LUB')
        self.report('D|1', STATES[1])
        self.report('D|1', STATES[2])
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute("SELECT record_key FROM audit_event "
                              "WHERE entity IN ('Entrada automática no box','Saída automática do box')").fetchall()
        self.assertEqual(rows, [])
        self.assertEqual(self.position('D')['box'], 'LUB')
        self.enter('D', 'PRI', exceptional=True)
        self.assertEqual(self.position('D')['author'], 'admin')          # movimento de uma pessoa: nunca do sistema
        self.assertNotEqual(self.position('D')['author'], AUTO_ENTRY)

    def test_the_main_box_is_pending_only_after_the_last_main_stage(self):
        self.enter('B', 'PRI')
        self.assertEqual(self.report('B|1', STATES[1])[0], 200)
        self.assertEqual(self.report('B|1', STATES[2])[1]['released'], [])
        self.assertNotIn('B', self.pending())
        self.assertEqual(self.report('B|2', STATES[1])[0], 200)
        self.assertEqual(self.report('B|2', STATES[2])[1]['released'], [])
        self.assertEqual(self.position('B')['box'], 'PRI')
        self.assertEqual(self.pending()['B']['box'], 'PRI')

    def test_the_manual_removal_is_recorded_in_the_history(self):
        self.enter('A', 'LUB')
        for key in ('A|1', 'A|2'):
            self.report(key, STATES[1])
            self.report(key, STATES[2])
        self.enter('A', '')
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute("SELECT actor,record_key FROM audit_event WHERE entity='Movimento de box' "
                              "AND record_key='A' ORDER BY id").fetchall()
        self.assertEqual(rows[-1], ('editor', 'A'))
        self.assertNotIn('A', self.pending())

    def test_editing_a_concluded_activity_does_not_release_a_fleet_entered_afterwards(self):
        self.enter('A', 'LUB')
        self.report('A|1', STATES[1])
        self.report('A|1', STATES[2])
        self.enter('A', 'LUB')
        code, result = self.report('A|1', STATES[2], notes='ajuste de texto', correction_reason='')
        self.assertEqual((code, result.get('released')), (200, []))
        self.assertEqual(self.position('A')['box'], 'LUB')

    def test_a_fleet_without_a_box_waits_after_concluding_an_activity(self):
        self.add_fleet(('D', '1', 'Lubrificação'), ('D', '2', 'Principal'))
        self.report('D|1', STATES[1])
        code, result = self.report('D|1', STATES[2])
        self.assertEqual((code, result['released']), (200, []))
        state=self.request(self.admin,'state')[1]
        self.assertNotIn('D',state['positions'])
        self.assertIn('D',[item['fleet'] for item in state['box_queue']['PRI']])

    def test_a_fleet_between_stages_waits_when_a_vacancy_opens(self):
        self.add_fleet(('D', '1', 'Lubrificação'), ('D', '2', 'Principal'))
        self.enter('B', 'PRI')
        self.report('D|1', STATES[1])
        self.report('D|1', STATES[2])
        self.assertNotIn('D', self.request(self.admin, 'state')[1]['positions'])      # PRI está cheio
        for key in ('B|1', 'B|2'):
            self.report(key, STATES[1])
            self.report(key, STATES[2])
        self.assertEqual(self.position('B')['box'], 'PRI')                              # B aguarda retirada
        self.enter('B', '')
        self.assertNotIn('D', self.request(self.admin, 'state')[1]['positions'])
        self.enter('D', 'PRI')
        self.assertEqual(self.position('D')['box'], 'PRI')

    def test_the_opening_check_keeps_fleet_waiting(self):
        self.add_fleet(('D', '1', 'Lubrificação'), ('D', '2', 'Principal'))
        yesterday = str(today() - timedelta(days=1))
        with self.store.db(True) as db:        # a etapa 1 foi concluída sem que a frota tenha passado por box algum
            db.execute('INSERT INTO actual VALUES(?,1,?)', ('D|1', encode(report(STATES[2], yesterday + 'T10:00'))))
        with self.store.db(True, actor='Sistema') as db:
            released = release_finished_boxes(db, self.store, self.store.config(db)[0])
        self.assertEqual(released, [])
        self.assertNotIn('D',self.request(self.admin,'state')[1]['positions'])
        with self.store.db(True, actor='Sistema') as db:      # uma segunda conferência não repete a entrada
            self.assertEqual(settle_boxes(db, self.store, self.store.config(db)[0]), ([], {}))

    def test_a_fleet_put_out_of_the_box_by_a_user_stays_out(self):
        self.add_fleet(('D', '1', 'Lubrificação'), ('D', '2', 'Principal'))
        self.enter('D', 'LUB')
        self.report('D|1', STATES[1])
        self.report('D|1', STATES[2])
        self.enter('D','PRI',exceptional=True)
        self.enter('D', '')
        with self.store.db(True, actor='Sistema') as db:
            self.assertEqual(settle_boxes(db, self.store, self.store.config(db)[0]), ([], {}))
        self.assertEqual(self.position('D')['box'], '')

    def test_a_confirmed_future_completion_is_pending_only_after_the_end(self):
        self.add_fleet(('D', '1', 'Lubrificação'), ('D', '2', 'Principal'))
        self.enter('D', 'LUB')
        end = datetime.now(OFFICE_TZ) + timedelta(hours=1)
        code, result = self.report('D|1', STATES[2], actual_end=end.isoformat(timespec='minutes')[:16], confirmed=True)
        self.assertEqual((code, result['released']), (200, []))
        self.assertNotIn('D', self.pending())                       # ainda não terminou
        with self.store.db(True, actor='Sistema') as db:
            self.assertEqual(release_finished_boxes(db, self.store, self.store.config(db)[0], observed=end + timedelta(minutes=1)), [])
        self.assertEqual(self.position('D')['box'], 'LUB')

    def test_a_fleet_that_reentered_after_its_activities_is_not_pending(self):
        self.enter('B', 'PRI')
        self.report('B|1', STATES[2])
        self.report('B|2', STATES[2])
        self.enter('B', '')
        self.enter('B', 'PRI', exceptional=True)
        with self.store.db(True, actor='Sistema') as db:
            self.assertEqual(release_finished_boxes(db, self.store, self.store.config(db)[0]), [])
        self.assertEqual(self.position('B')['box'], 'PRI')
        self.assertNotIn('B', self.pending())

    def test_stale_stays_are_listed_as_overdue_and_never_released(self):
        self.enter('B', 'PRI')
        self.enter('A', 'LUB')
        yesterday = str(today() - timedelta(days=1))
        with self.store.db(True) as db:
            db.execute('UPDATE location SET stamp=?', (yesterday + 'T07:00:00-03:00',))
            for key in ('B|1', 'B|2'):
                db.execute('INSERT INTO actual VALUES(?,1,?)', (key, encode(report(STATES[2], yesterday + 'T10:00'))))
            db.execute('INSERT INTO actual VALUES(?,1,?)', ('A|1', encode(report(STATES[2], yesterday + 'T10:00'))))
        with self.store.db(True, actor='Sistema') as db:
            self.assertEqual(release_finished_boxes(db, self.store, self.store.config(db)[0]), [])
        pending = self.pending()
        self.assertEqual(sorted(pending), ['B'])                      # A ainda tem A|2 pendente no mesmo box
        self.assertTrue(pending['B']['overdue'])
        self.assertEqual(self.position('B')['box'], 'PRI')
        self.assertEqual(self.position('A')['box'], 'LUB')

    def test_the_state_lists_the_entry_queue_with_the_late_fleets_first(self):
        self.enter('A', 'LUB')
        state = self.request(self.admin, 'state')[1]
        queue = state['box_queue']
        lub = queue['LUB']
        self.assertNotIn('A', [item['fleet'] for item in lub])        # já está no box
        self.assertIn('C', [item['fleet'] for item in lub])
        self.assertTrue(all(item['late'] for item in lub))
        starts = [item['planned_start'] for item in lub]
        self.assertEqual(starts, sorted(starts))
        self.report('A|1', STATES[1])
        self.report('A|1', STATES[2])
        queue = self.request(self.admin, 'state')[1]['box_queue']
        self.assertNotIn('A', [item['fleet'] for item in queue['LUB']])  # a etapa 2 usa o mesmo box, e a frota ficou nele

    def test_a_manual_entry_is_refused_while_an_inferred_fleet_fills_the_box(self):
        self.add_fleet(('X', '1', 'Principal'), ('Y', '1', 'Principal'))
        # Registro legado produzido por versões anteriores à confirmação obrigatória.
        with self.store.db(True) as db:
            from app import save_actual
            save_actual(db,'X|1',0,report(STATES[1]),'Legado')
        state = self.request(self.admin, 'state')[1]
        self.assertTrue(state['box_positions']['X']['inferred'])
        code, body = self.request(self.editor, 'location', dict(fleet='Y', box='PRI', previous_id=None, confirmed_entry=True))
        self.assertEqual(code, 422)
        self.assertIn('ocupado por X', body['error'])
        self.assertNotIn('Y', self.request(self.admin, 'state')[1]['positions'])

    def test_the_state_lists_the_main_box_reservation_between_stages(self):
        self.add_fleet(('Z', '1', 'Lubrificação'), ('Z', '2', 'Principal'), ('Z', '3', 'Lubrificação'), ('Z', '4', 'Principal'),
                       chain=True)
        self.enter('Z', 'LUB')
        yesterday = str(today() - timedelta(days=1))
        self.report('Z|1', STATES[1])
        self.report('Z|1', STATES[2])
        self.enter('Z','PRI',exceptional=True)
        self.report('Z|2', STATES[1], actual_start=yesterday + 'T11:00')
        self.report('Z|2', STATES[2], actual_start=yesterday + 'T11:00', actual_end=yesterday + 'T12:00')
        state = self.request(self.admin, 'state')[1]
        self.assertEqual(state['positions']['Z']['box'], 'PRI')
        held = [item for item in state['box_reserved'] if item['fleet'] == 'Z']
        self.assertEqual([(item['box'], item['until'], item['next_activity'], item['next_box']) for item in held],
                         [('PRI', 'Z|4', 'Z|3', 'LUB')])

    def test_a_fleet_is_in_one_queue_only(self):
        queue = self.request(self.admin, 'state')[1]['box_queue']
        names = [item['fleet'] for entries in queue.values() for item in entries]
        self.assertEqual(len(names), len(set(names)))


if __name__ == '__main__':
    unittest.main()
