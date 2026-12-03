import http.cookiejar
import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener

import planning
import standards
from app import API, Store, equipment_data, order_service, structure_data, task_data
from fixtures import populate_fixture
from motor import SECTORS


class Quiet(API):
    def log_message(self, *args):
        pass

    def log_request(self, *args):
        pass


class Texts(unittest.TestCase):
    def test_squash_removes_invisible_characters_and_repeated_spaces(self):
        self.assertEqual(standards.squash('  Elétrica  \n  Predial​ '), 'Elétrica Predial')
        self.assertEqual(standards.squash(None), '')
        self.assertEqual(standards.squash(12.5), '12.5')

    def test_fold_ignores_case_accents_and_spaces_around_separators(self):
        self.assertEqual(standards.fold('RODANTE / Borracharia'), standards.fold('rodante/borracharia'))
        self.assertEqual(standards.fold('ELÉTRICA'), standards.fold('eletrica'))
        self.assertNotEqual(standards.fold('Pintura'), standards.fold('Pinturas'))

    def test_vocabulary_prefers_the_most_used_spelling_then_the_accented_one(self):
        words = standards.Vocabulary(['Eletrica', 'Elétrica', 'ELETRICA', 'Eletrica', 'Mecânica'])
        self.assertEqual(words.canonical('eletrica'), 'Eletrica')
        words = standards.Vocabulary(['Eletrica', 'Elétrica'])
        self.assertEqual(words.canonical('ELETRICA'), 'Elétrica')
        self.assertEqual(words.canonical('Hidráulica'), 'Hidráulica')
        self.assertEqual(words.suggest('Eletric'), 'Elétrica')
        self.assertIsNone(words.suggest('Soldagem'))

    def test_text_requires_content_and_respects_the_limit(self):
        with self.assertRaisesRegex(ValueError, 'Informe o grupo'):
            standards.text('   ', 'o grupo')
        with self.assertRaisesRegex(ValueError, 'até 5 caracteres'):
            standards.text('abcdef', 'o grupo', limit=5)
        self.assertEqual(standards.text('', 'o grupo', required=False), '')

    def test_keys_reject_the_dependency_delimiters(self):
        for bad in ('A|1', 'A,1', 'A;1', 'A[1]'):
            with self.subTest(bad), self.assertRaisesRegex(ValueError, 'Não use'):
                standards.key(bad, 'a frota')
        self.assertEqual(standards.key('A,1', 'a frota', check_delimiters=False), 'A,1')

    def test_key_reuses_the_registered_spelling_and_uppercases_new_ones(self):
        registered = standards.Vocabulary(['tr-204'])
        self.assertEqual(standards.key(' TR-204 ', 'a frota', upper=True, vocabulary=registered), 'tr-204')
        self.assertEqual(standards.key('cl 101', 'a frota', upper=True, vocabulary=registered), 'CL 101')

    def test_dates_accept_brazilian_and_iso_formats(self):
        self.assertEqual(standards.day('25/12/2026'), '2026-12-25')
        self.assertEqual(standards.day('2026-12-25'), '2026-12-25')
        self.assertEqual(standards.day('1/1/2027'), '2027-01-01')
        self.assertEqual(standards.day(''), '')
        with self.assertRaisesRegex(ValueError, 'DD/MM/AAAA'):
            standards.day('31/02/2026')
        self.assertEqual(standards.days(['25/12/2026', '2026-12-25', '01/01/2027', '']), ['2026-12-25', '2027-01-01'])

    def test_shifts_accept_common_ways_of_writing_a_period(self):
        for text in ('07:30-11:30', '7h30 às 11h30', '07h30–11h30', '7:30 a 11:30', '07:30 - 11:30'):
            with self.subTest(text):
                self.assertEqual(standards.shift(text), ['07:30', '11:30'])
        self.assertEqual(standards.shift('7 a 11'), ['07:00', '11:00'])
        self.assertEqual(standards.shifts('07:30-11:30\n\n12h30 às 16h30\n'), [['07:30', '11:30'], ['12:30', '16:30']])
        self.assertEqual(standards.shifts([['07:30', '11:30']]), [['07:30', '11:30']])
        for bad in ('manhã', '25:00-26:00', '07:75-11:30'):
            with self.subTest(bad), self.assertRaises(ValueError):
                standards.shift(bad)

    def test_unique_list_keeps_order_and_registered_spelling(self):
        words = standards.Vocabulary(['Elétrica'])
        self.assertEqual(standards.unique_list(['eletrica', 'Mecânica', 'ELÉTRICA', ' '], words), ['Elétrica', 'Mecânica'])

    def test_standard_sectors_are_part_of_the_sector_vocabulary(self):
        words = standards.sector_names({'resources': {'teams': []}})
        self.assertEqual(words.canonical('rodante / borracharia'), 'Rodante/Borracharia')
        self.assertEqual(words.canonical('ELETRICA'), 'Elétrica')
        self.assertEqual(set(SECTORS), set(standards.SECTORS))


class Resources(unittest.TestCase):
    def test_resources_use_one_spelling_for_teams_sectors_boxes_and_classes(self):
        resources = dict(
            teams=[dict(id='Equipe  Elétrica', origin='eletrica', skills=['ELETRICA', 'Elétrica', 'pintura'], capacity=2)],
            people=[dict(id=' 1001 ', name='  ana   lima ', team='equipe elétrica')],
            boxes=[dict(id='Pátio ', kind='principal', classes=['colhedoras', 'Colhedoras'], capacity=1)],
            loans=[dict(person='1001', team='EQUIPE ELETRICA', start='2026-12-01', end='2026-12-02')])
        result = standards.normalize_resources(resources, ['Colhedoras'])
        self.assertEqual(result['teams'][0]['id'], 'Equipe Elétrica')
        self.assertEqual(result['teams'][0]['origin'], 'Elétrica')
        self.assertEqual(result['teams'][0]['skills'], ['Elétrica', 'Pintura'])
        self.assertEqual(result['people'][0], dict(id='1001', name='ana lima', team='Equipe Elétrica'))
        self.assertEqual(result['boxes'][0], dict(id='Pátio', kind='Principal', classes=['Colhedoras'], capacity=1))
        self.assertEqual(result['loans'][0]['team'], 'Equipe Elétrica')
        self.assertEqual(resources['teams'][0]['id'], 'Equipe  Elétrica')

    def test_assignments_follow_the_standard_team_name(self):
        resources = dict(teams=[dict(id='Equipe A')], people=[dict(id='1', team='equipe a',
                         assignments=[dict(team='EQUIPE A', start='', end='')])], boxes=[], loans=[])
        self.assertEqual(standards.normalize_resources(resources)['people'][0]['assignments'][0]['team'], 'Equipe A')

    def test_scales_and_absences_use_one_standard(self):
        resources = dict(
            teams=[dict(id='Equipe A')],
            people=[dict(id='1001', team='equipe a', scale=' 5 X 1 ', cycle_start='23/11/2026'),
                    dict(id='1002', team='Equipe A', scale='', cycle_start='23/11/2026')],
            boxes=[], loans=[],
            absences=[dict(person='1001', kind='ferias', start='20/12/2026', end='2026-12-31'),
                      dict(person='1002', kind='', start='2026-12-01', end='2026-12-02')])
        result = standards.normalize_resources(resources)
        self.assertEqual(result['people'][0]['scale'], '5x1')
        self.assertEqual(result['people'][0]['cycle_start'], '2026-11-23')
        self.assertNotIn('scale', result['people'][1])
        self.assertNotIn('cycle_start', result['people'][1])
        self.assertEqual([row['kind'] for row in result['absences']], ['Férias', 'Férias'])
        self.assertEqual([row['start'] for row in result['absences']], ['2026-12-01', '2026-12-20'])

    def test_scale_needs_a_valid_pattern_and_a_first_working_day(self):
        for bad in ('5', '0x1', '5x0', '31x2', 'cinco x um'):
            with self.assertRaisesRegex(ValueError, 'dias trabalhados'):
                standards.scale(bad)
        with self.assertRaisesRegex(ValueError, 'primeiro dia de trabalho'):
            standards.normalize_resources(dict(teams=[dict(id='A')], people=[dict(id='1', team='A', scale='5x1')],
                                               boxes=[], loans=[]))

    def test_absence_needs_both_dates(self):
        with self.assertRaisesRegex(ValueError, 'primeiro e o último dia'):
            standards.normalize_resources(dict(teams=[], people=[dict(id='1', team='A')], boxes=[], loans=[],
                                               absences=[dict(person='1', kind='Férias', start='2026-12-01')]))

    def test_calendar_dates_and_shifts_are_normalized(self):
        calendar = dict(weekdays=[0], step=30, holidays=['25/12/2026', '2026-12-25', '01/01/2027'],
                        shifts='7h30 às 11h30\n12:30-16:30')
        result = standards.normalize_calendar(calendar)
        self.assertEqual(result['holidays'], ['2026-12-25', '2027-01-01'])
        self.assertEqual(result['shifts'], [['07:30', '11:30'], ['12:30', '16:30']])
        self.assertEqual(result['step'], 30)


class Forms(unittest.TestCase):
    def test_equipment_takes_the_registered_class_group_and_fleet_spelling(self):
        known = dict(fleets=standards.Vocabulary(['TR-204']), classes=standards.Vocabulary(['Tratores']),
                     groups=standards.Vocabulary(['Máquinas agrícolas']))
        row = equipment_data(dict(fleet=' tr-204', equipment=' Trator  John Deere ', group='MAQUINAS AGRICOLAS',
                                  **{'class': 'tratores'}), known)
        self.assertEqual(row, {'fleet': 'TR-204', 'equipment': 'Trator John Deere', 'group': 'Máquinas agrícolas',
                               'class': 'Tratores'})

    def test_new_fleet_ids_are_uppercase_and_cannot_break_dependencies(self):
        self.assertEqual(equipment_data(dict(fleet='cl-101', equipment='x', group='g', **{'class': 'c'}))['fleet'], 'CL-101')
        with self.assertRaisesRegex(ValueError, 'Não use'):
            equipment_data(dict(fleet='CL,101', equipment='x', group='g', **{'class': 'c'}))
        legacy = equipment_data(dict(fleet='CL,101', equipment='x', group='g', **{'class': 'c'}), editing=True)
        self.assertEqual(legacy['fleet'], 'CL,101')

    def test_structure_and_activity_use_the_standard_sector_name(self):
        known = dict(classes=standards.Vocabulary(['Tratores']), sectors=standards.sector_names({'resources': {'teams': []}}))
        stage = structure_data(dict(cls='tratores', stage=' 01 ', system=' Chassi ', activity='Revisar  eixo',
                                    sector='eletrica', crew=1, backlog=2, days=.5, effort=2, mandatory=True),
                               1, known)
        self.assertEqual((stage['cls'], stage['stage'], stage['sector'], stage['activity']),
                         ('Tratores', '01', 'Elétrica', 'Revisar eixo'))
        task = task_data(dict(fleet='a1', stage='1', equipment='E', group='G', sector='mecanica', backlog=1,
                              duration=1, crew=1, **{'class': 'c'}), known)
        self.assertEqual((task['id'], task['sector']), ('A1|1', 'Mecânica'))

    def test_activity_window_accepts_brazilian_dates(self):
        task = task_data(dict(fleet='A', stage='1', equipment='E', group='G', sector='Mecânica', backlog=1,
                              duration=1, crew=1, earliest='01/12/2026', latest='2026-12-31', **{'class': 'C'}))
        self.assertEqual((task['earliest'], task['latest']), ('2026-12-01', '2026-12-31'))

    def test_order_service_is_trimmed_and_keeps_its_case(self):
        self.assertEqual(order_service('  OS-2027   501 '), 'OS-2027 501')
        self.assertEqual(order_service(''), 'A DEFINIR')
        with self.assertRaises(ValueError):
            order_service('X' * 121)


class Api(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.store = Store(Path(cls.tmp.name) / 'standards.sqlite3')
        populate_fixture(cls.store)
        cls.store.user('admin', 'admin-pass-2026', 'administrador')
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), Quiet)
        cls.server.store = cls.store
        cls.server.planning, cls.server.secure = planning.SimulationWorker(cls.store), False
        cls.server.login_lock, cls.server.attempts = threading.Lock(), {}
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join()
        cls.server.server_close()
        cls.tmp.cleanup()

    def setUp(self):
        self.server.attempts.clear()

    def request(self, client, route, payload=None):
        host, port = self.server.server_address
        body = None if payload is None else json.dumps(payload).encode()
        req = Request(f'http://{host}:{port}/api/{route}', data=body, headers={'Content-Type': 'application/json'})
        try:
            with client.open(req, timeout=5) as response:
                return response.status, json.load(response)
        except HTTPError as error:
            with error:
                return error.code, json.load(error)

    def admin(self):
        client = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.assertEqual(self.request(client, 'login', dict(user='admin', password='admin-pass-2026'))[0], 200)
        return client

    def test_equipment_with_a_known_class_in_another_case_joins_the_existing_class(self):
        admin = self.admin()
        revision = self.request(admin, 'state')[1]['revision']
        status, _ = self.request(admin, 'equipment', dict(fleet='qa-pad', equipment='Trator  padrão', group='GRUPO PADRÃO',
                                                          revision=revision, **{'class': 'Classe Padrão'}))
        self.assertEqual(status, 200)
        revision = self.request(admin, 'state')[1]['revision']
        status, _ = self.request(admin, 'equipment', dict(fleet='QA-PAD2', equipment='Outro', group='grupo padrao',
                                                          revision=revision, **{'class': 'classe padrao'}))
        self.assertEqual(status, 200)
        config = self.request(admin, 'state')[1]['config']
        rows = {row['fleet']: row for row in config['equipment']}
        self.assertEqual(rows['QA-PAD']['equipment'], 'Trator padrão')
        self.assertEqual((rows['QA-PAD2']['class'], rows['QA-PAD2']['group']), ('Classe Padrão', 'Grupo Padrão'))

    def test_a_fleet_with_the_same_id_in_another_case_is_a_duplicate(self):
        admin = self.admin()
        revision = self.request(admin, 'state')[1]['revision']
        body = dict(fleet='QA-DUP', equipment='Trator', group='G', revision=revision, **{'class': 'C'})
        self.assertEqual(self.request(admin, 'equipment', body)[0], 200)
        revision = self.request(admin, 'state')[1]['revision']
        status, result = self.request(admin, 'equipment', dict(body, fleet='qa-dup', revision=revision))
        self.assertEqual(status, 422)
        self.assertIn('já cadastrada', result['error'])

    def test_config_saves_normalized_calendar_resources_and_rejects_bad_accent(self):
        admin = self.admin()
        state = self.request(admin, 'state')[1]
        config = state['config']
        calendar = {**config['calendar'], 'holidays': ['25/12/2026', '2026-12-25'], 'shifts': '7h30 às 11h30\n12:30-16:30'}
        status, _ = self.request(admin, 'config', dict(config={**config, 'calendar': calendar}, revision=state['revision']))
        self.assertEqual(status, 200)
        saved = self.request(admin, 'state')[1]['config']['calendar']
        self.assertEqual(saved['holidays'], ['2026-12-25'])
        self.assertEqual(saved['shifts'], [['07:30', '11:30'], ['12:30', '16:30']])
        state = self.request(admin, 'state')[1]
        status, result = self.request(admin, 'config', dict(config={**state['config'], 'accent': 'verde'},
                                                            revision=state['revision']))
        self.assertEqual(status, 422)
        self.assertIn('#RRGGBB', result['error'])

    def test_team_ids_that_differ_only_by_case_are_rejected(self):
        admin = self.admin()
        state = self.request(admin, 'state')[1]
        config = state['config']
        team = dict(config['resources']['teams'][0])
        teams = [*config['resources']['teams'], dict(team, id=team['id'].upper() if team['id'] != team['id'].upper()
                                                     else team['id'].lower())]
        status, result = self.request(admin, 'config', dict(
            config={**config, 'resources': {**config['resources'], 'teams': teams}}, revision=state['revision']))
        self.assertEqual(status, 422)
        self.assertIn('únicos', result['error'])

    def test_person_specialties_are_normalized_reloaded_and_clearable(self):
        admin = self.admin()
        state = self.request(admin, 'state')[1]
        original = state['config']['resources']['people'][0]
        self.assertIn('Ar-condicionado', state['specialty_options'])

        def save_skills(current, skills):
            config = current['config']
            resources = config['resources']
            people = [dict(resources['people'][0], skills=skills), *resources['people'][1:]]
            return self.request(admin, 'config', dict(
                config={**config, 'resources': {**resources, 'people': people}}, revision=current['revision']))

        self.assertEqual(save_skills(state, 'Mecânica')[0], 422)
        self.assertEqual(save_skills(state, ['mecanica', 'MECÂNICA', 'lubrificacao', 'AR-CONDICIONADO'])[0], 200)
        current = self.request(admin, 'state')[1]
        person = current['config']['resources']['people'][0]
        self.assertEqual(person['id'], original['id'])
        self.assertEqual(person['skills'], ['Mecânica', 'Lubrificação', 'Ar-condicionado'])
        self.assertEqual(save_skills(current, [False])[0], 422)
        self.assertEqual(save_skills(current, ['Borracharia', 'Caldeiraria'])[0], 200)
        updated = self.request(admin, 'state')[1]
        for short, label in (('Borracharia', 'Rodante/Borracharia'), ('Caldeiraria', 'Estrutural/Caldeiraria')):
            self.assertNotIn(short, updated['specialty_options'])
            self.assertEqual(updated['specialty_options'].count(label), 1)
        self.assertEqual(save_skills(updated, [])[0], 200)
        self.assertEqual(self.request(admin, 'state')[1]['config']['resources']['people'][0]['skills'], [])


if __name__ == '__main__':
    unittest.main()
