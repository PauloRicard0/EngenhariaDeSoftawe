"""V6.9.3: horário apontado conferido com o expediente (aviso com confirmação), troca de executantes e limite da predecessora."""
import http.cookiejar
import json
import sys
import tempfile
import threading
import unittest
from datetime import timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parent))

import planning
import workhours
from app import Store, executors_data, task_data, today
from motor import STATES, annual_calendar, brazilian_time, dependency_limit, schedule
from storage import encode, now
from support import freeze_module
from test_box_exit import Quiet, build

setUpModule, tearDownModule = freeze_module()

CALENDAR = dict(weekdays=[0, 1, 2, 3, 4], holidays=['2026-12-25'], shifts=[['07:30', '11:30'], ['12:30', '16:30']])
WEDNESDAY, SATURDAY = '2026-11-18', '2026-11-21'


class Pure(unittest.TestCase):
    def test_inside_the_shifts_nothing_is_said(self):
        for stamp in (f'{WEDNESDAY}T07:30', f'{WEDNESDAY}T09:00', f'{WEDNESDAY}T11:30', f'{WEDNESDAY}T12:30', f'{WEDNESDAY}T16:30'):
            self.assertEqual(workhours.reason(stamp, CALENDAR), '', stamp)

    def test_each_way_of_missing_the_shift_has_its_own_reason(self):
        self.assertIn('antes do início do turno (07:30)', workhours.reason(f'{WEDNESDAY}T06:00', CALENDAR))
        self.assertIn('depois do fim do turno (16:30)', workhours.reason(f'{WEDNESDAY}T22:10', CALENDAR))
        self.assertIn('intervalo entre turnos (11:30 às 12:30)', workhours.reason(f'{WEDNESDAY}T12:00', CALENDAR))
        self.assertIn('sábado', workhours.reason(f'{SATURDAY}T09:00', CALENDAR))
        self.assertIn('domingo', workhours.reason('2026-11-22T09:00', CALENDAR))
        self.assertEqual(workhours.reason('2026-12-25T09:00', CALENDAR), 'cai em feriado')

    def test_a_date_without_time_is_never_questioned(self):
        for stamp in (WEDNESDAY, SATURDAY, '2026-12-25', ''):
            self.assertEqual(workhours.reason(stamp, CALENDAR), '')

    def test_open_workshop_ignores_roster_default_hours_and_holidays(self):
        calendar = {**CALENDAR, 'open_24h': True}
        for stamp in (f'{WEDNESDAY}T22:00', f'{SATURDAY}T01:00', '2026-12-25T03:00'):
            self.assertEqual(workhours.reason(stamp, calendar), '')

    def test_overnight_default_recognizes_its_tail_only_if_the_shift_started(self):
        calendar = {**CALENDAR, 'shifts': [['22:00', '06:00']]}
        self.assertEqual(workhours.reason(f'{WEDNESDAY}T02:00', calendar), '')
        self.assertEqual(workhours.reason(f'{WEDNESDAY}T23:00', calendar), '')
        self.assertIn('fora do horário padrão', workhours.reason('2026-11-23T02:00', calendar))

    def test_only_what_changed_in_this_save_is_checked(self):
        record = dict(actual_start=f'{WEDNESDAY}T22:00', actual_end=f'{WEDNESDAY}T23:00')
        both = workhours.warnings(record, None, CALENDAR)
        self.assertEqual([item['field'] for item in both], ['actual_start', 'actual_end'])
        self.assertEqual(both[0]['label'], 'Início real')
        # O que já estava gravado igual não volta a pedir confirmação, e os campos "agora" do servidor são pulados.
        self.assertEqual([item['field'] for item in workhours.warnings(record, dict(actual_start=record['actual_start']), CALENDAR)],
                         ['actual_end'])
        self.assertEqual(workhours.warnings(record, None, CALENDAR, skip=('actual_start', 'actual_end')), [])
        self.assertEqual(workhours.warnings(dict(actual_start='', actual_end=''), None, CALENDAR), [])

    def test_the_predecessor_limit_gives_the_event_the_moment_and_the_first_accepted_start(self):
        task = dict(dependency_rules={'X|1': dict(type='TI', lag=30), 'X|2': dict(type='II', lag=0)})
        done = dict(status=STATES[2], pct=100, actual_start=f'{WEDNESDAY}T08:00', actual_end=f'{WEDNESDAY}T10:00')
        self.assertEqual(dependency_limit(task, 'X|1', done), ('término', f'{WEDNESDAY}T10:00', f'{WEDNESDAY}T10:30:00'))
        self.assertEqual(dependency_limit(task, 'X|2', done), ('início', f'{WEDNESDAY}T08:00', f'{WEDNESDAY}T08:00'))
        self.assertIsNone(dependency_limit(task, 'X|1', dict(status=STATES[1], pct=50, actual_start=f'{WEDNESDAY}T08:00')))
        self.assertEqual(brazilian_time(f'{WEDNESDAY}T10:30:00'), '18/11/2026 10:30')
        self.assertEqual(brazilian_time(WEDNESDAY), '18/11/2026')

    def test_executors_must_be_registered_people_and_an_empty_list_goes_back_to_the_plan(self):
        people = [dict(id='P1'), dict(id='P2')]
        self.assertEqual(executors_data(dict(people=['P2', 'P1', 'P2']), None, people), dict(people=['P2', 'P1']))
        self.assertEqual(executors_data(dict(people=[]), dict(people=['P1']), people), {})
        self.assertEqual(executors_data({}, dict(people=['P1']), people), dict(people=['P1']))
        self.assertEqual(executors_data({}, None, people), {})
        for invalid in ('P1', ['P9'], [1], ['P1'] * 3 + [f'P{i}' for i in range(30)]):
            with self.assertRaises(ValueError):
                executors_data(dict(people=invalid), None, people)


class Endpoint(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name) / 'test.sqlite3')
        build(self.store)
        self.store.user('editor', 'editor-pass-2026', 'encarregado')
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Quiet)
        self.server.store = self.store
        self.server.planning, self.server.secure = planning.SimulationWorker(self.store), False
        self.server.login_lock, self.server.attempts = threading.Lock(), {}
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        self.editor = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.assertEqual(self.request('login', dict(user='editor', password='editor-pass-2026'))[0], 200)
        self.add_fleet()

    def request(self, route, payload=None):
        host, port = self.server.server_address
        body = None if payload is None else json.dumps(payload).encode()
        req = Request(f'http://{host}:{port}/api/{route}', data=body, headers={'Content-Type': 'application/json'})
        try:
            with self.editor.open(req, timeout=10) as response:
                return response.status, json.load(response)
        except HTTPError as error:
            with error:
                return error.code, json.load(error)

    def add_fleet(self):
        """Frota D: D|1 sem predecessora e D|2 depois do término de D|1 com 30 minutos de defasagem."""
        start = today() - timedelta(days=10)
        start -= timedelta(days=start.weekday())
        with self.store.db(True, actor='Teste') as db:
            conf, _ = self.store.config(db)
            for stage, deps in (('1', []), ('2', ['D|1'])):
                item = task_data(dict(fleet='D', stage=stage, equipment='Equip D', group='G', sector='Mecânica',
                                      resource='Lubrificação', os='QA-D-'+stage, backlog=4, duration=2, crew=1, earliest=str(start), deps=deps,
                                      dependency_rules={'D|1': dict(type='TI', lag=30)} if deps else {}) | {'class': 'C'})
                db.execute('INSERT INTO activity VALUES(?,?,?,?)', (item['id'], 'D', stage, encode(item)))
            plan = schedule(self.store.tasks(db), conf['resources'], annual_calendar(), start, start + timedelta(days=30))
            db.execute('INSERT INTO baseline(approved,author,data) VALUES(?,?,?)', (now(), 'Teste', encode(plan)))
        state = self.request('state')[1]
        self.assertEqual(self.request('location', dict(fleet='D', box='LUB', previous_id=state['positions'].get('D', {}).get('id'), confirmed_entry=True))[0], 200)

    def report(self, key, **changes):
        before = self.request('state')[1]['actual'].get(key, {'version': 0})
        body = dict(id=key, version=before['version'], status=STATES[1], pct=40, actual_start=f'{WEDNESDAY}T08:00',
                    actual_end='', notes='', block='', owner='')
        if not before.get('actual_start'):
            # Só o primeiro início exige o executante real confirmado; depois, sem o campo, o que foi gravado continua.
            body |= dict(people=['P5'], start_roster_confirmed=True)
        return self.request('actual', body | changes)

    def saved(self, key):
        return self.request('state')[1]['actual'].get(key, {})

    # -- expediente ---------------------------------------------------------------------------------------------------
    def test_a_time_outside_the_shifts_asks_for_confirmation_and_saves_after_it(self):
        code, answer = self.report('D|1', actual_start=f'{WEDNESDAY}T22:10')
        self.assertEqual(code, 409)
        self.assertNotIn('future', answer)
        self.assertEqual([(item['field'], item['label'], item['stamp']) for item in answer['schedule']],
                         [('actual_start', 'Início real', f'{WEDNESDAY}T22:10')])
        self.assertIn('depois do fim do turno', answer['schedule'][0]['reason'])
        self.assertEqual(self.saved('D|1'), {})                                   # nada foi gravado sem confirmar
        code, _ = self.report('D|1', actual_start=f'{WEDNESDAY}T22:10', confirmed=True)
        self.assertEqual(code, 200)
        self.assertEqual(self.saved('D|1')['actual_start'], f'{WEDNESDAY}T22:10')

    def test_in_shift_date_correction_is_reviewed_without_writing(self):
        self.assertEqual(self.report('D|1')[0], 200)
        previous = self.saved('D|1')
        changes = dict(actual_start=WEDNESDAY+'T08:30',confirmed=True,
                       history_action='correct',history_reason='Correção de horário informada na conferência')
        code, answer = self.report('D|1', **changes)
        self.assertEqual(code,409)
        self.assertEqual(self.saved('D|1'),previous)
        token = answer['date_review']['token']
        self.assertEqual(self.report('D|1',date_token='stale',**changes)[0],409)
        self.assertEqual(self.report('D|1',date_token=token,**changes)[0],200)
        self.assertEqual(self.saved('D|1')['actual_start'],changes['actual_start'])
        with self.store.db() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM pcm_date_change').fetchone()[0],1)

    def test_a_time_inside_the_shifts_is_saved_without_asking(self):
        self.assertEqual(self.report('D|1', actual_start=f'{WEDNESDAY}T08:00')[0], 200)
        self.assertEqual(self.saved('D|1')['actual_start'], f'{WEDNESDAY}T08:00')

    def test_a_weekend_time_is_questioned_but_a_weekend_date_alone_is_not(self):
        code, answer = self.report('D|1', actual_start=f'{SATURDAY}T09:00')
        self.assertEqual(code, 409)
        self.assertIn('sábado', answer['schedule'][0]['reason'])
        self.assertEqual(self.report('D|1', actual_start=SATURDAY)[0], 200)

    def test_the_end_time_is_checked_too_and_an_unchanged_time_is_not_asked_again(self):
        self.assertEqual(self.report('D|1', actual_start=f'{WEDNESDAY}T07:45')[0], 200)
        code, answer = self.report('D|1', status=STATES[2], pct=100, actual_start=f'{WEDNESDAY}T07:45', actual_end=f'{WEDNESDAY}T18:00')
        self.assertEqual(code, 409)
        self.assertEqual([item['field'] for item in answer['schedule']], ['actual_end'])
        self.assertEqual(self.report('D|1', status=STATES[2], pct=100, actual_start=f'{WEDNESDAY}T07:45',
                                     actual_end=f'{WEDNESDAY}T18:00', confirmed=True)[0], 200)
        # Reabrir a mesma etapa sem mexer nos horários não repete a pergunta.
        self.assertEqual(self.report('D|1', status=STATES[2], pct=100, actual_start=f'{WEDNESDAY}T07:45',
                                     actual_end=f'{WEDNESDAY}T18:00', notes='ajuste')[0], 200)

    # -- predecessora -------------------------------------------------------------------------------------------------
    def test_the_precedence_error_shows_the_predecessor_time_and_the_first_accepted_start(self):
        self.assertEqual(self.report('D|1', status=STATES[2], pct=100, actual_start=f'{WEDNESDAY}T08:00',
                                     actual_end=f'{WEDNESDAY}T10:00',history_action='register',
                                     history_reason='Etapa antecedente já concluída na oficina')[0], 200)
        code, answer = self.report('D|2', actual_start=f'{WEDNESDAY}T10:10', confirmed=True)
        self.assertEqual(code, 422)
        self.assertIn('D|1 (término real 18/11/2026 10:00; aceito a partir de 18/11/2026 10:30)', answer['error'])
        self.assertEqual(self.report('D|2', actual_start=f'{WEDNESDAY}T10:30')[0], 200)

    # -- executantes --------------------------------------------------------------------------------------------------
    def test_the_executors_can_be_changed_kept_and_sent_back_to_the_plan(self):
        self.assertEqual(self.report('D|1', people=['P2'])[0], 200)
        self.assertEqual(self.saved('D|1')['people'], ['P2'])
        # Sem o campo, o que foi trocado continua (a tela de Hoje, por exemplo, não envia a lista).
        self.assertEqual(self.report('D|1', pct=60)[0], 200)
        self.assertEqual(self.saved('D|1')['people'], ['P2'])
        self.assertEqual(self.saved('D|1')['pct'], 60)
        code, answer = self.report('D|1', people=['P9'])
        self.assertEqual(code, 422)
        self.assertIn('P9', answer['error'])
        self.assertEqual(self.saved('D|1')['people'], ['P2'])
        self.assertEqual(self.report('D|1', people=[])[0], 200)
        self.assertNotIn('people', self.saved('D|1'))


if __name__ == '__main__':
    unittest.main()
