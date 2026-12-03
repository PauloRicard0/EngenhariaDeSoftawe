"""Padronização de nomes: regra de caixa, migração dos cadastros e leitura dos planejamentos aprovados."""
import copy
import http.cookiejar
import json
import random
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import closing
from datetime import date, timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import HTTPCookieProcessor, Request, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parent))

import names
import office_catalog
import planning
import standards
from app import API, Store
from fixtures import populate_legacy
from motor import annual_calendar, schedule


class SavedPriority(unittest.TestCase):
    def test_group_key_is_normalized_and_ambiguous_orders_flagged(self):
        from storage import default_config
        cfg=default_config()
        cfg['equipment']=[{'fleet':'QA-1','group':'Máquinas','class':'Trator'}]
        cfg['group_sequences']={'MAQUINAS':['QA-2','QA-1']}
        outcome=names.standardize(dict(config=cfg,tasks=[],stages=[],scenarios=[]))
        self.assertEqual(outcome['config']['group_sequences'],{'Máquinas':['QA-2','QA-1']})
        cfg['group_sequences']['Máquinas']=['QA-1','QA-2']
        conflict=names.standardize(dict(config=cfg,tasks=[],stages=[],scenarios=[]))
        self.assertTrue(any('prioridades salvas diferentes' in item for item in conflict['conflicts']))


class Quiet(API):
    def log_message(self, *args):
        pass


class Rule(unittest.TestCase):
    def test_office_defaults_respect_specific_manual_and_ambiguous_positions(self):
        boxes = [
            {'id':'REBOQUES'}, {'id':'REBOQUE FRENTE','name':'Box Norte'},
            {'id':'TRANBORDO','positions':['transbordo'],'name':'Transbordo de Apoio'},
            {'id':'CALDEIRARIA','positions':[]},
            {'id':'MOTOS'}, {'id':'MOTOCICLETAS'},
        ]
        result=office_catalog.box_defaults(boxes)
        self.assertEqual(result[0]['positions'],['reboque-fundo'])
        self.assertEqual(result[1]['positions'],['reboque-frente'])
        self.assertEqual(result[1]['name'],'Box Norte')
        self.assertEqual(result[2],boxes[2])
        self.assertEqual(result[3]['positions'],[])
        self.assertEqual(result[4]['name'],'Motocicletas')
        self.assertNotIn('positions',result[4])
        self.assertNotIn('positions',result[5])
        self.assertEqual(office_catalog.box_defaults(result),result)

    def test_every_kind_of_name_converges_to_one_spelling(self):
        for value in ('CALDEIRARIA', 'caldeiraria', 'Caldeiraria', ' CALDEIRARIA  '):
            self.assertEqual(standards.display_name(value), 'Caldeiraria')
        self.assertEqual(standards.display_name('ESTRUTURAL / CALDEIRARIA'), 'Estrutural/Caldeiraria')
        self.assertEqual(standards.display_name('EQUIPE DE MECÂNICA'), 'Equipe de Mecânica')
        self.assertEqual(standards.display_name('PINTURA E LUBRIFICAÇÃO'), 'Pintura e Lubrificação')

    def test_codes_acronyms_and_mixed_case_are_preserved(self):
        for value in ('CCS', 'TP-02', 'MF 4275', 'Case IH', 'John Deere', 'SOLDA MIG/MAG', 'Box 01'):
            self.assertEqual(standards.display_name(value, 'title'), value if value != 'SOLDA MIG/MAG' else 'Solda MIG/MAG')
        self.assertEqual(standards.display_name('TRATOR JOHN DEERE 6110', 'title'), 'Trator John Deere 6110')
        self.assertEqual(standards.display_name('Reboque 2 EIXOS', 'title'), 'Reboque 2 EIXOS')
        self.assertEqual(standards.display_name('REVISÃO GERAL', 'sentence'), 'Revisão geral')
        self.assertEqual(standards.display_name('Troca de óleo (CKD)', 'sentence'), 'Troca de óleo (CKD)')

    def test_the_rule_is_idempotent_for_random_text(self):
        rng = random.Random(7)
        words = ['caldeiraria', 'MECÂNICA', 'Elétrica', 'de', 'DA', 'e', 'ar', 'AR', 'box', 'TI', 'CCS', 'João', 'MIG/MAG',
                 'a-1', 'PÓS-VENDA', 'x2', '4x2', '(CKD)', "d'água", 'ÁGUA']
        for _ in range(3000):
            text = ' '.join(rng.choice(words) for _ in range(rng.randint(1, 5)))
            for style in ('category', 'title', 'sentence'):
                once = standards.display_name(text, style)
                self.assertEqual(standards.display_name(once, style), once, (text, style))
                self.assertEqual(standards.fold(once), standards.fold(text), (text, style))


@unittest.skipUnless(shutil.which('node'), 'Node.js não está instalado')
class JavascriptParity(unittest.TestCase):
    """A tela mostra equipes e boxes com a mesma regra de caixa do servidor."""

    def test_the_browser_rule_matches_the_server_rule(self):
        rng = random.Random(23)
        words = ['caldeiraria', 'MECÂNICA', 'Elétrica', 'de', 'DA', 'e', 'ar', 'AR', 'box', 'BOX', 'TI', 'CCS', 'João', 'MIG/MAG',
                 'a-1', 'PÓS-VENDA', 'x2', '4x2', '(CKD)', "d'água", 'ÁGUA', 'EQUIPE', 'Equipe', 'equipe', '01', 'B-02', 'ao', 'PARA',
                 'RODANTE/BORRACHARIA', 'estrutural / caldeiraria', 'ÓLEO', 'mão', 'MÃO', 'GÁS', 'UTI²', 'Ar-CONDICIONADO', ' ', 'ÇÃO']
        for word in sorted(standards._CONNECTIVES | standards._SHORT_WORDS):      # cada conectivo e cada palavra curta, em três grafias
            words += [word, word.upper(), word.capitalize()]
        values = ['', ' ', 'EQUIPE MECÂNICA', 'Equipe Elétrica', 'BOX 01', 'box 02', 'B-02', 'CALD-01', 'Estrutural / Caldeiraria',
                  'ESTRUTURAL/CALDEIRARIA', 'AR CONDICIONADO', 'ar-condicionado', 'Pós-Venda', 'PÓS-VENDA', 'UTI 2', 'A\u00a0B', 'x\u200by']
        values += [' '.join(rng.choice(words) for _ in range(rng.randint(1, 6))) for _ in range(6000)]
        values += [f'{word} {other}' for word in sorted(standards._CONNECTIVES | standards._SHORT_WORDS) for other in ('MECANICA', 'mecanica')]
        values += [f'{other} {word.upper()}' for word in sorted(standards._CONNECTIVES | standards._SHORT_WORDS) for other in ('MECANICA', 'mecanica')]
        cases = [[value, standards.display_name(value)] for value in values]
        result = subprocess.run(['node', str(Path(__file__).with_name('check_names.mjs'))], input=json.dumps(cases),
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class Rules(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'x.sqlite3')
        populate_legacy(self.store)
        with self.store.db() as db:
            self.state = names.survey(db, self.store)

    def tearDown(self):
        self.tmp.cleanup()

    def test_variants_unify_and_prefer_the_accented_spelling(self):
        outcome = names.standardize(self.state)
        maps = outcome['rules'].maps
        self.assertEqual(maps['sector'][standards.fold('MECANICA')], 'Mecânica')
        self.assertEqual(maps['class'][standards.fold('COLHEDORAS')], 'Colhedoras')
        self.assertEqual(maps['group'][standards.fold('COLHEITA')], 'Colheita')
        self.assertEqual(maps['kind'][standards.fold('RODANTE')], 'Rodante')
        merged = {(row['label'], row['after']) for row in names.merges(self.state)}
        self.assertIn(('Classe', 'Colhedoras'), merged)
        self.assertIn(('Grupo', 'Colheita'), merged)

    def test_the_accented_spelling_wins_even_when_the_plain_one_is_more_frequent(self):
        state = copy.deepcopy(self.state)
        for index in range(3):
            state['tasks'].append(dict(state['tasks'][0], id=f'X{index}|1', fleet=f'X{index}', sector='MECANICA'))
        rules = names.standardize(state)['rules']
        self.assertEqual(rules.name('sector', 'MECANICA'), 'Mecânica')
        self.assertEqual(rules.name('sector', ' mecanica '), 'Mecânica')
        self.assertEqual(rules.name('sector', 'Setor Novo'), 'Setor Novo')
        self.assertEqual(rules.name('sector', 'SETOR NOVO'), 'Setor Novo')
        self.assertEqual(names.rank({'MECANICA': 3, 'Mecânica': 1}), 'Mecânica')

    def test_identifiers_are_never_rewritten_and_names_are_standardized(self):
        outcome = names.standardize(self.state)
        config = outcome['config']
        self.assertEqual([team['id'] for team in config['resources']['teams']],
                         ['EQUIPE MECÂNICA', 'Equipe Caldeiraria', 'EQUIPE BORRACHARIA'])
        self.assertEqual([box['id'] for box in config['resources']['boxes']], ['BOX 01', 'BOX 02'])
        # 12.6.1: a padronização geral também alcança nomes de colaboradores e o nome de exibição das equipes;
        # matrícula e código da equipe continuam intactos.
        self.assertEqual([person['name'] for person in config['resources']['people']], ['Ana Souza', 'Bia Lima', 'Caio', 'Duda'])
        self.assertEqual([team['name'] for team in config['resources']['teams']],
                         ['Equipe Mecânica', 'Equipe Caldeiraria', 'Equipe Borracharia'])
        self.assertEqual({person['team'] for person in config['resources']['people']},
                         {'EQUIPE MECÂNICA', 'Equipe Caldeiraria', 'EQUIPE BORRACHARIA'})
        self.assertEqual(sorted(task['id'] for task in self.state['tasks']),
                         sorted(['CL-1|1', 'CL-1|2', 'CL-2|1', 'RB-1|1']))

    def test_catalogue_names_follow_the_standard(self):
        config = names.standardize(self.state)['config']
        team = config['resources']['teams'][0]
        self.assertEqual((team['origin'], team['skills'], team['group']), ('Mecânica', ['Mecânica', 'Lubrificação'], 'Colheita'))
        self.assertEqual(config['resources']['teams'][1]['skills'], ['Caldeiraria'])
        period = config['resources']['teams'][2]['periods'][0]
        self.assertEqual((period['origin'], period['group']), ('Borracharia', 'Transporte'))
        box = config['resources']['boxes'][0]
        self.assertEqual((box['name'], box['kind'], box['classes']), ('Box Principal 1', 'Principal', ['Colhedoras']))
        self.assertEqual(config['resources']['boxes'][1]['kind'], 'Rodante')
        self.assertEqual(config['resources']['absences'][0]['kind'], 'Férias')
        self.assertEqual([row['equipment'] for row in config['equipment']],
                         ['Colhedora John Deere', 'Colhedora Case IH', 'Reboque 2 Eixos'])
        self.assertEqual(config['class_rules'], {'Colhedoras': dict(earliest='2026-12-01', latest='', group='Colheita')})

    def test_structure_is_standardized_and_the_key_follows_the_class(self):
        outcome = names.standardize(self.state)
        by_key = {(old, stage): data for old, stage, data in outcome['stages']}
        first = by_key[('COLHEDORAS', '1')]
        self.assertEqual((first['cls'], first['activity'], first['system'], first['sector']),
                         ('Colhedoras', 'Revisão geral', 'Eixos e cubos', 'Mecânica'))
        self.assertEqual(by_key[('REBOQUES', '1')]['activity'], 'Troca de pneus')

    def test_applying_the_rules_twice_changes_nothing(self):
        rules = names.Rules.build(self.state['config'], self.state['tasks'], [data for *_, data in self.state['stages']])
        once = rules.settings(self.state['config'])
        self.assertEqual(rules.settings(once), once)
        plan = {'rows': [{'sector': 'MECÂNICA', 'origin': 'MECÂNICA', 'group': 'COLHEITA', 'class': 'COLHEDORAS',
                          'resource': 'PRINCIPAL', 'equipment': 'COLHEDORA X', 'activity': 'REVISÃO', 'system': 'EIXOS',
                          'team': 'EQUIPE MECÂNICA', 'box': 'BOX 01', 'id': 'A|1'}],
                'preparation': [['COLHEDORAS', '1']], 'resources': {'boxes': [{'id': 'BOX 01', 'kind': 'PRINCIPAL', 'classes': ['COLHEDORAS']}]}}
        read = rules.plan(plan)
        self.assertEqual(rules.plan(read), read)
        row = read['rows'][0]
        self.assertEqual((row['sector'], row['origin'], row['group'], row['class'], row['resource'], row['equipment']),
                         ('Mecânica', 'Mecânica', 'Colheita', 'Colhedoras', 'Principal', 'Colhedora X'))
        self.assertEqual((row['team'], row['box'], row['id']), ('EQUIPE MECÂNICA', 'BOX 01', 'A|1'))
        self.assertEqual(read['preparation'], [['Colhedoras', '1']])
        self.assertEqual(plan['rows'][0]['sector'], 'MECÂNICA')      # o original não é alterado

    def test_class_rules_with_different_values_block_the_merge(self):
        state = copy.deepcopy(self.state)
        state['config']['class_rules'] = {'COLHEDORAS': dict(earliest='2026-12-01', latest='', group=''),
                                          'Colhedoras': dict(earliest='2026-12-05', latest='', group='')}
        self.assertTrue(names.standardize(state)['conflicts'])

    def test_duplicate_stage_in_variant_classes_blocks_the_rename(self):
        state = copy.deepcopy(self.state)
        data = dict(state['stages'][0][2], cls='Colhedoras')
        state['stages'].append(('Colhedoras', '1', data))
        conflicts = names.standardize(state)['conflicts']
        self.assertTrue(conflicts and 'duplicada' in conflicts[0])


class Standardization(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / 'test.sqlite3'
        self.store = Store(self.path)
        self.plan = populate_legacy(self.store)
        for name, role in (('admin', 'administrador'), ('planner', 'planejador'), ('gestor', 'gestor')):
            self.store.user(name, f'{name}-pass-2026', role)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Quiet)
        self.server.store = self.store
        self.server.planning, self.server.secure = planning.SimulationWorker(self.store), False
        self.server.login_lock, self.server.attempts = threading.Lock(), {}
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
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

    def dump(self):
        with closing(sqlite3.connect(self.path)) as db:
            return {table: db.execute(f'SELECT * FROM {table} ORDER BY 1,2').fetchall()
                    for table in ('settings', 'activity', 'maintenance_structure', 'baseline', 'planning_scenario')}

    def apply(self, **extra):
        code, report = self.request(self.admin, 'names', {'action': 'preview'})
        self.assertEqual(code, 200)
        return self.request(self.admin, 'names', dict(action='apply', revision=report['revision'], confirmed=True, **extra))

    def test_preview_reports_every_change_and_writes_nothing(self):
        before = self.dump()
        code, report = self.request(self.admin, 'names', {'action': 'preview'})
        self.assertEqual(code, 200)
        self.assertTrue(report['pending'])
        self.assertEqual(report['conflicts'], [])
        pairs = {(row['label'], row['before'], row['after']) for row in report['changes']}
        self.assertIn(('Setor', 'CALDEIRARIA', 'Caldeiraria'), pairs)
        self.assertIn(('Grupo', 'COLHEITA', 'Colheita'), pairs)
        self.assertIn(('Atividade', 'REVISÃO GERAL', 'Revisão geral'), pairs)
        self.assertGreater(report['approved_plan'], 0)
        self.assertEqual(self.dump(), before)
        self.assertFalse(list(Path(self.tmp.name).glob('backups/*')))

    def test_only_administrators_can_preview_or_apply(self):
        for user in ('planner', 'gestor'):
            client = self.login(user)
            self.assertEqual(self.request(client, 'names', {'action': 'preview'})[0], 403)
            self.assertEqual(self.request(client, 'names', {'action': 'apply', 'revision': 1, 'confirmed': True})[0], 403)

    def test_apply_needs_confirmation_and_a_current_revision(self):
        before = self.dump()
        code, report = self.request(self.admin, 'names', {'action': 'preview'})
        self.assertEqual(self.request(self.admin, 'names', dict(action='apply', revision=report['revision']))[0], 422)
        self.assertEqual(self.request(self.admin, 'names', dict(action='apply', revision=report['revision'] - 1, confirmed=True))[0], 409)
        self.assertEqual(self.dump(), before)

    def test_apply_standardizes_catalogues_keeps_identifiers_and_records_history(self):
        _, state = self.request(self.admin, 'state')
        ids_before = ([t['id'] for t in state['tasks']], [t['id'] for t in state['config']['resources']['teams']],
                      [b['id'] for b in state['config']['resources']['boxes']])
        code, result = self.apply()
        self.assertEqual(code, 200, result)
        backup = Path(self.tmp.name) / result['backup']
        self.assertTrue(backup.is_file())
        with closing(sqlite3.connect(backup)) as copy_db:
            self.assertIn('COLHEITA', copy_db.execute('SELECT data FROM settings').fetchone()[0])
        _, state = self.request(self.admin, 'state')
        ids_after = ([t['id'] for t in state['tasks']], [t['id'] for t in state['config']['resources']['teams']],
                     [b['id'] for b in state['config']['resources']['boxes']])
        self.assertEqual(ids_after, ids_before)
        self.assertEqual({t['sector'] for t in state['tasks']}, {'Mecânica', 'Caldeiraria', 'Borracharia'})
        self.assertEqual({t['class'] for t in state['tasks']}, {'Colhedoras', 'Reboques'})
        self.assertEqual({t['group'] for t in state['tasks']}, {'Colheita', 'Transporte'})
        self.assertEqual({s['cls'] for s in state['maintenance_structure']}, {'Colhedoras', 'Reboques'})
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(sorted(db.execute('SELECT class_name,stage FROM maintenance_structure').fetchall()),
                             [('Colhedoras', '1'), ('Colhedoras', '2'), ('Reboques', '1')])
        self.assertEqual(state['activity_titles']['Colhedoras']['1'], 'Revisão geral')
        _, history = self.request(self.admin, 'history?entity=' + quote('Padronização de nomes'))
        self.assertEqual([e['action'] for e in history['events']], ['Padronizou'])
        _, events = self.request(self.admin, 'history?entity=' + quote('Estrutura de manutenção'))
        self.assertTrue(any(e['action'] == 'Alterou' for e in events['events']))

    def test_the_approved_plan_is_untouched_and_is_read_in_the_standard(self):
        _, before = self.request(self.admin, 'state')
        self.assertEqual({row['sector'] for row in before['baseline']['plan']['rows']}, {'MECÂNICA', 'CALDEIRARIA', 'BORRACHARIA'})
        raw = self.dump()['baseline']
        self.assertEqual(self.apply()[0], 200)
        self.assertEqual(self.dump()['baseline'], raw)
        _, after = self.request(self.admin, 'state')
        plan = after['baseline']['plan']
        self.assertEqual({row['sector'] for row in plan['rows']}, {'Mecânica', 'Caldeiraria', 'Borracharia'})
        self.assertEqual({row['team'] for row in plan['rows']}, {'EQUIPE MECÂNICA', 'Equipe Caldeiraria', 'EQUIPE BORRACHARIA'})
        self.assertEqual({team['origin'] for team in plan['resources']['teams']}, {'Mecânica', 'Caldeiraria', 'Borracharia'})
        self.assertEqual({(error['group'], error['sector']) for error in plan['errors']},
                         {('Colheita', 'Mecânica')})
        version = after['baseline']['id']
        code, detail = self.request(self.admin, 'baseline-version', dict(id=version, labels=True))
        self.assertEqual(code, 200)
        self.assertEqual({row['sector'] for row in detail['plan']['rows']}, {'Mecânica', 'Caldeiraria', 'Borracharia'})

    def test_nothing_changes_for_readers_before_the_action_is_confirmed(self):
        _, state = self.request(self.admin, 'state')
        self.assertEqual({t['sector'] for t in state['tasks']}, {'MECÂNICA', 'CALDEIRARIA', 'BORRACHARIA'})
        self.assertNotIn('names_standard', state['config'])

    def test_saving_the_catalogue_keeps_the_standardized_reading_on(self):
        self.assertEqual(self.apply()[0], 200)
        _, state = self.request(self.admin, 'state')
        config = {**state['config'], 'organization': 'Oficina Maity'}
        self.assertEqual(self.request(self.admin, 'config', dict(config=config, revision=state['revision']))[0], 200)
        _, state = self.request(self.admin, 'state')
        self.assertIn('names_standard', state['config'])
        self.assertEqual({row['sector'] for row in state['baseline']['plan']['rows']}, {'Mecânica', 'Caldeiraria', 'Borracharia'})

    def test_a_second_run_finds_nothing_and_is_refused(self):
        self.assertEqual(self.apply()[0], 200)
        code, report = self.request(self.admin, 'names', {'action': 'preview'})
        self.assertFalse(report['pending'])
        self.assertEqual(report['changes'], [])
        before = self.dump()
        self.assertEqual(self.request(self.admin, 'names', dict(action='apply', revision=report['revision'], confirmed=True))[0], 422)
        self.assertEqual(self.dump(), before)

    def test_new_entries_after_the_action_join_the_standard_spelling(self):
        self.assertEqual(self.apply()[0], 200)
        _, state = self.request(self.admin, 'state')
        item = dict(fleet='NOVO-1', equipment='TRATOR NOVO', group='COLHEITA', revision=state['revision'], **{'class': 'COLHEDORAS'})
        self.assertEqual(self.request(self.admin, 'equipment', item)[0], 200)
        _, state = self.request(self.admin, 'state')
        row = next(r for r in state['config']['equipment'] if r['fleet'] == 'NOVO-1')
        self.assertEqual((row['group'], row['class'], row['equipment']), ('Colheita', 'Colhedoras', 'Trator Novo'))

    def test_a_duplicate_stage_blocks_the_action_and_writes_nothing(self):
        with self.store.db(True) as db:
            data = json.loads(db.execute("SELECT data FROM maintenance_structure WHERE class_name='COLHEDORAS' AND stage='1'").fetchone()[0])
            db.execute('INSERT INTO maintenance_structure VALUES(?,?,?)', ('Colhedoras', '1', json.dumps(dict(data, cls='Colhedoras'))))
        before = self.dump()
        code, report = self.request(self.admin, 'names', {'action': 'preview'})
        self.assertTrue(report['conflicts'])
        self.assertEqual(self.request(self.admin, 'names', dict(action='apply', revision=report['revision'], confirmed=True))[0], 409)
        self.assertEqual(self.dump(), before)

    def test_a_failed_verification_rolls_everything_back(self):
        before = self.dump()
        with patch.object(names, 'verify', side_effect=ValueError('falha simulada')):
            code, result = self.apply()
        self.assertEqual(code, 422)
        self.assertEqual(self.dump(), before)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM audit_event WHERE entity='Padronização de nomes'").fetchone()[0], 0)

    def test_a_write_that_touches_identifiers_is_rolled_back(self):
        real = names.apply

        def tampered(db, state, outcome, stamp):
            real(db, state, outcome, stamp)
            config = json.loads(db.execute('SELECT data FROM settings').fetchone()[0])
            config['resources']['teams'][0]['id'] = 'RENOMEADA'
            db.execute('UPDATE settings SET data=?', (json.dumps(config),))

        before = self.dump()
        with patch.object(names, 'apply', tampered):
            code, result = self.apply()
        self.assertEqual(code, 422)
        self.assertIn('identificadores', result['error'])
        self.assertEqual(self.dump(), before)

    def test_an_unstable_result_is_rolled_back(self):
        real = names.apply

        def partial(db, state, outcome, stamp):
            real(db, state, outcome, stamp)
            row = json.loads(db.execute("SELECT data FROM activity WHERE id='CL-1|1'").fetchone()[0])
            db.execute("UPDATE activity SET data=? WHERE id='CL-1|1'", (json.dumps(dict(row, sector='MECÂNICA')),))

        before = self.dump()
        with patch.object(names, 'apply', partial):
            code, result = self.apply()
        self.assertEqual(code, 422)
        self.assertIn('estável', result['error'])
        self.assertEqual(self.dump(), before)

    def test_a_running_scenario_blocks_the_action(self):
        with self.store.db(True) as db:
            db.execute("INSERT INTO planning_scenario VALUES('admin','job','running',?)",
                       (json.dumps(dict(state='running', id='job', owner='admin')),))
        before = self.dump()
        code, report = self.request(self.admin, 'names', {'action': 'preview'})
        self.assertIn('cenário', report['blocked'])
        self.assertEqual(self.request(self.admin, 'names', dict(action='apply', revision=report['revision'], confirmed=True))[0], 409)
        self.assertEqual(self.dump(), before)

    def test_saved_scenarios_are_converted_with_the_catalogue(self):
        draft = dict(state='ready', id='job', owner='admin', result=copy.deepcopy(self.plan))
        with self.store.db(True) as db:
            db.execute("INSERT INTO planning_scenario VALUES('admin','job','ready',?)", (json.dumps(draft),))
        self.assertEqual(self.apply()[0], 200)
        with closing(sqlite3.connect(self.path)) as db:
            job = json.loads(db.execute('SELECT data FROM planning_scenario').fetchone()[0])
        self.assertEqual({row['sector'] for row in job['result']['rows']}, {'Mecânica', 'Caldeiraria', 'Borracharia'})

    def test_legacy_descriptions_keep_working_after_a_class_is_renamed(self):
        with self.store.db() as db:
            rows = [dict(row) for row in json.loads(db.execute('SELECT data FROM baseline').fetchone()[0])['rows']]
        legacy = [{key: value for key, value in row.items() if key not in ('activity', 'system')} for row in rows]
        self.assertEqual(self.apply()[0], 200)
        with self.store.db() as db:
            described = self.store.describe_schedule(db, legacy)
        self.assertEqual({(row['id'], row['activity'], row['system']) for row in described},
                         {('CL-1|1', 'Revisão geral', 'Eixos e cubos'), ('CL-1|2', 'Solda do chassi', 'Chassi'),
                          ('RB-1|1', 'Troca de pneus', 'Rodagem')})

    def test_legacy_plan_reads_the_exact_class_when_variants_have_different_stage_labels(self):
        with self.store.db(True, actor='Teste') as db:
            original = self.store.maintenance_structure(db)[0]
            cls, stage = original['cls'], original['stage']
            variant = {**original, 'cls': cls.title(), 'activity': 'Inspeção elétrica'}
            db.execute('INSERT INTO maintenance_structure VALUES(?,?,?)',
                       (variant['cls'], stage, json.dumps(variant)))
            plan = {'rows': [{'class': cls, 'stage': stage}, {'class': variant['cls'], 'stage': stage}]}
            ident = planning.add_plan_version(db, plan, 'Teste', '2026-11-19T12:00:00Z')
            db.execute('DELETE FROM maintenance_structure WHERE class_name=? AND stage=?', (cls, stage))
        version = self.request(self.admin, 'baseline-version', {'id': ident, 'labels': True})[1]
        self.assertEqual([row['activity'] for row in version['plan']['rows']],
                         [original['activity'], variant['activity']])


class Golden(unittest.TestCase):
    """Quando cada nome já está escrito de um jeito só, padronizar não pode mudar o que o motor calcula."""

    NAMES = ['Mecânica', 'Elétrica', 'Lubrificação', 'Pintura', 'Estrutural/Caldeiraria']

    def dataset(self, rng, shout):
        sector = lambda value: value.upper() if 'sector' in shout else value
        group = lambda value: value.upper() if 'group' in shout else value
        cls = lambda value: value.upper() if 'class' in shout else value
        kind = lambda value: value.upper() if 'kind' in shout and value != 'Principal' else value
        resources = dict(
            teams=[dict(id=f'EQUIPE {i}', skills=[sector(name) for name in rng.sample(self.NAMES, 3)], origin=sector(self.NAMES[i]),
                        capacity=rng.randint(1, 3), group=group('Colheita') if i % 2 else '') for i in range(4)],
            people=[dict(id=f'P{i}{j}', team=f'EQUIPE {i}') for i in range(4) for j in range(3)],
            boxes=[dict(id='B1', kind='Principal', classes=[cls('Colhedoras')], capacity=1),
                   dict(id='B2', kind=kind('Pintura'), classes=[], capacity=2)], loans=[])
        start = date(2026, 12, 1)
        tasks = []
        for fleet in range(6):
            previous = None
            for stage in range(1, rng.randint(2, 4)):
                tasks.append(dict(fleet=f'F{fleet}', stage=str(stage), equipment=f'Equipamento {fleet}',
                                  group=group('Colheita' if fleet % 2 else 'Apoio'), sector=sector(rng.choice(self.NAMES)),
                                  resource=rng.choice(['', 'Principal', kind('Pintura')]), deps=[previous] if previous else [],
                                  dependency_rules={}, os='A DEFINIR', backlog=float(rng.randint(2, 20)), duration=float(rng.randint(1, 8)),
                                  crew=rng.randint(1, 2), priority=rng.randint(0, 2), earliest=str(start), latest='',
                                  id=f'F{fleet}|{stage}', **{'class': cls('Colhedoras')}))
                previous = f'F{fleet}|{stage}'
        return tasks, resources, start

    def test_the_schedule_is_the_same_after_standardizing_consistent_data(self):
        rng = random.Random(11)
        for round_ in range(12):
            shout = rng.sample(['sector', 'group', 'class', 'kind'], rng.randint(1, 4))
            tasks, resources, start = self.dataset(rng, shout)
            config = dict(equipment=[], class_rules={}, resources=resources)
            rules = names.Rules.build(config, tasks, [])
            new_tasks = [rules.task(task) for task in tasks]
            new_resources = rules.resources(resources)
            old = schedule(tasks, resources, annual_calendar(), start, start + timedelta(days=45))
            new = schedule(new_tasks, new_resources, annual_calendar(), start, start + timedelta(days=45))
            keep = ('id', 'start', 'end', 'team', 'box', 'people')
            self.assertEqual([{key: row[key] for key in keep} for row in old['rows']],
                             [{key: row[key] for key in keep} for row in new['rows']], (round_, shout))
            self.assertEqual([(error['id'], error['kind']) for error in old['errors']],
                             [(error['id'], error['kind']) for error in new['errors']])
            # A leitura padronizada do plano antigo equivale ao plano calculado com os nomes novos.
            read = rules.plan(old)
            self.assertEqual([{key: row[key] for key in ('id', 'sector', 'group', 'class', 'resource', 'origin')} for row in read['rows']],
                             [{key: row[key] for key in ('id', 'sector', 'group', 'class', 'resource', 'origin')} for row in new['rows']])


if __name__ == '__main__':
    unittest.main()


class GeneralStandard(unittest.TestCase):
    """Padronização geral da 12.6.1: equipes, colaboradores, acentos e exceções."""

    def state(self):
        config = dict(organization='O', season='S', calendar={}, class_rules={}, equipment=[
            dict(fleet='1', equipment='REBOQUE', group='IMPLEMENTOS AGRICOLAS', **{'class': 'Pa Carregadeira'})],
            resources=dict(teams=[dict(id='OFC_IMPLEMENTOS_RODOVIARIOS', origin='Hidraulica', skills=['Hidraulica'], capacity=1)],
                           people=[dict(id='1', name='JOAO DA SILVA', team='OFC_IMPLEMENTOS_RODOVIARIOS')], boxes=[], absences=[]))
        return dict(config=config, revision=1, tasks=[], stages=[], scenarios=[])

    def test_team_people_and_accents(self):
        config = names.standardize(self.state())['config']
        team = config['resources']['teams'][0]
        self.assertEqual((team['id'], team['name'], team['origin']), ('OFC_IMPLEMENTOS_RODOVIARIOS', 'Implementos Rodoviários', 'Hidráulica'))
        self.assertEqual(config['resources']['people'][0]['name'], 'João da Silva')
        self.assertEqual(config['equipment'][0]['group'], 'Implementos Agrícolas')
        self.assertEqual(config['equipment'][0]['class'], 'Pá Carregadeira')

    def test_refused_changes_are_kept_and_stable(self):
        state = self.state()
        outcome = names.standardize(state, keep={('person', 'JOAO DA SILVA'), ('team', 'OFC_IMPLEMENTOS_RODOVIARIOS')})
        self.assertEqual(outcome['config']['resources']['people'][0]['name'], 'JOAO DA SILVA')
        self.assertNotIn('name', outcome['config']['resources']['teams'][0])
        state['config'] = dict(outcome['config'], names_standard=dict(maps={}, keep=[['person', 'JOAO DA SILVA'],
                                                                                    ['team', 'OFC_IMPLEMENTOS_RODOVIARIOS']]))
        again = names.standardize(state)
        self.assertFalse(again['settings_changed'])

    def test_conversion_is_idempotent(self):
        first = names.standardize(self.state())['config']
        state = self.state()
        state['config'] = first
        self.assertFalse(names.standardize(state)['settings_changed'])

