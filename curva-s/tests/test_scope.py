"""Escopo de frotas por usuário: filtro dos dados, travas de gravação, cadastro do escopo e migração."""
import http.cookiejar
import json
import sqlite3
import tempfile
import threading
import unittest
from contextlib import closing
from datetime import timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener
from uuid import uuid4

import audit
import planning
import scope
import storage
from app import Store, today
from motor import STATES, annual_calendar, schedule
from support import freeze_module
from test_curva import Quiet, resources, task

setUpModule, tearDownModule = freeze_module()

FLEETS = [('0', 'A', 'Colhedoras'), ('10', 'A', 'Colhedoras'), ('20', 'A', 'Colhedoras'),
          ('30', 'B', 'Reboques'), ('40', 'B', 'Reboques')]


class ScopeFixture:
    """Servidor de teste com duas famílias de frotas, plano aprovado e contas com escopos diferentes.

    O assunto destes testes é quem enxerga e quem grava o quê, não a fila de entrada nem a confirmação de executantes.
    Por isso o cenário tem folga de vagas e de mecânicos para as entradas passarem pela regra de admissão, e o primeiro
    início de uma etapa leva o executante real confirmado (ver `with_crew`).
    """
    CREW = [f'Mec{n}' for n in range(1, 7)]

    def register_arrivals(self, *fleets):
        with self.store.db(True, actor='Preparação') as db:
            for fleet in fleets:
                db.execute('INSERT INTO location(fleet,author,stamp,box) VALUES(?,?,?,?)',
                           (fleet,'Preparação',str(today())+'T07:30','01'))

    def with_crew(self, route, payload):
        """Acrescenta o executante real confirmado ao apontamento que registra o primeiro início de uma etapa."""
        if route != 'actual' or not isinstance(payload, dict) or 'people' in payload or 'exception_action' in payload:
            return payload
        if not (payload.get('actual_start') or payload.get('now') in ('start', 'end')):
            return payload
        fleet = str(payload.get('id', '')).split('|')[0]
        # Uma pessoa por frota: etapas em andamento ao mesmo tempo não disputam o mesmo executante.
        return {**payload, 'people': [self.CREW[next((i for i,(key,_,_) in enumerate(FLEETS) if key==fleet),0)]], 'start_roster_confirmed': True}

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'scope.sqlite3'
        self.store = Store(self.path)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Quiet)
        self.server.store = self.store
        self.server.planning, self.server.secure = planning.SimulationWorker(self.store), False
        self.server.login_lock, self.server.attempts = threading.Lock(), {}
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        start = today() - timedelta(days=today().weekday() + 7)
        jobs = [task(fleet, group=group, duration=2, earliest=str(start), resource='Principal', **{'class': klass})
                for fleet, group, klass in FLEETS]
        res = resources()
        res['teams'][0]['capacity'] = 1
        with self.store.db(True, actor='Preparação') as db:
            config, _ = self.store.config(db)
            config['resources'] = res
            db.execute('UPDATE settings SET data=?', (json.dumps(config),))
            for row in jobs:
                db.execute('INSERT INTO activity VALUES(?,?,?,?)', (row['id'], row['fleet'], row['stage'], json.dumps(row)))
            plan = schedule(jobs, res, annual_calendar(), start, start + timedelta(days=20))
            plan['fleet_sequence'] = [fleet for fleet, _, _ in FLEETS]
            self.approved = planning.add_plan_version(db, plan, 'Preparação', '2026-11-19T10:00:00Z')
            # Depois do plano (que segue sequencial, com um box e uma equipe enxuta): vagas e mecânicos para todas as
            # frotas poderem entrar ao mesmo tempo. O plano aprovado não muda.
            roomy = json.loads(json.dumps(res))
            roomy['boxes'][0]['capacity'] = len(FLEETS)
            roomy['teams'][0]['capacity'] = len(FLEETS)
            roomy['people'] += [dict(id=name, team=roomy['teams'][0]['id']) for name in self.CREW]
            config['resources'] = roomy
            db.execute('UPDATE settings SET data=?', (json.dumps(config),))
            for name, role, limits in (('admin', 'administrador', None),
                                       ('grupoa', 'encarregado', dict(restricted=True, groups=['A'])),
                                       ('avulsa', 'encarregado', dict(restricted=True, fleets=['30'])),
                                       ('classe', 'gestor', dict(restricted=True, classes=['Reboques'])),
                                       ('livre', 'encarregado', None), ('plano', 'planejador', None)):
                self.store.user(name, f'{name}-pass-2026', role, db=db,
                                scope=scope.normalize(limits, role, scope.known_values(config, jobs)))
        self.admin = self.login('admin')

    def request(self, client, route, payload=None):
        payload = self.with_crew(route, payload)
        host, port = self.server.server_address
        body = None if payload is None else json.dumps(payload).encode()
        req = Request(f'http://{host}:{port}/api/{route}', data=body, headers={'Content-Type': 'application/json'})
        try:
            with client.open(req, timeout=5) as response:
                return response.status, json.load(response)
        except HTTPError as error:
            with error:
                return error.code, json.load(error)

    def historical_report(self, client, payload, *, action='register', reason='Histórico explícito para relatório de teste', approve_conflicts=False):
        """Prepara histórico intencional; revisão de sobreposição só quando o cenário autoriza expressamente."""
        body = dict(payload, history_action=action, history_reason=reason)
        code, result = self.request(client, 'actual', body)
        if approve_conflicts and code == 409 and result.get('historical_review'):
            body.update(history_token=result['historical_review']['token'], history_conflicts_confirmed=True)
            code, result = self.request(client, 'actual', body)
        return code, result

    def login(self, name, password=None):
        client = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.assertEqual(self.request(client, 'login', dict(user=name, password=password or f'{name}-pass-2026'))[0], 200)
        return client

    def state(self, name):
        return self.request(self.login(name), 'state')[1]



class FleetScope(ScopeFixture, unittest.TestCase):
    def fleets(self, name):
        state = self.state(name)
        return (sorted({item['fleet'] for item in state['tasks']}),
                sorted({row['fleet'] for row in state['baseline']['plan']['rows']}))

    def test_offline_replay_requires_the_original_base_and_account(self):
        self.register_arrivals('10')
        state=self.request(self.admin,'state')[1]
        payload=dict(id='10|1',version=0,status='Em andamento',pct=10,now='start',
                     queue_user='admin',database_id=state['database_id'],request_id='teste-envio-isolado-001')
        self.assertEqual(self.request(self.admin,'actual',{**payload,'database_id':'base-diferente'})[0],409)
        self.assertEqual(self.request(self.login('livre'),'actual',payload)[0],409)
        self.assertNotIn('10|1',self.request(self.admin,'state')[1]['actual'])
        self.assertEqual(self.request(self.admin,'actual',payload)[0],200)
        self.assertEqual(self.request(self.admin,'state')[1]['actual']['10|1']['pct'],10)
        from storage import restore_database
        backup=self.path.with_name('backup.sqlite3')
        restored=self.path.with_name('restored.sqlite3')
        self.store.backup(backup)
        restore_database(backup,restored)
        for file,same in ((backup,True),(restored,False)):
            separate=Store(file)
            with separate.db() as db:
                self.assertEqual(separate.identity(db)==state['database_id'],same)

    def test_state_only_carries_the_fleets_of_the_scope(self):
        everything = sorted(fleet for fleet, _, _ in FLEETS)
        self.assertEqual(self.fleets('admin'), (everything, everything))
        self.assertEqual(self.fleets('livre'), (everything, everything))
        self.assertEqual(self.fleets('plano'), (everything, everything))
        self.assertEqual(self.fleets('grupoa'), (['0', '10', '20'],) * 2)
        self.assertEqual(self.fleets('avulsa'), (['30'],) * 2)
        self.assertEqual(self.fleets('classe'), (['30', '40'],) * 2)

    def test_box_time_reads_only_the_fleets_in_the_user_scope(self):
        for fleet, box in (('0', '01'), ('30', '02')):
            # A frota 30 é posta no box 02 só para ter uma posição: o administrador autoriza a entrada fora da fila.
            self.assertEqual(self.request(self.admin, 'location', dict(fleet=fleet, box=box, previous_id=None, confirmed_entry=True,
                                                                       entry_exception_reason='Teste: posição de apoio fora da fila'))[0], 200)
        code, result = self.request(self.login('avulsa'), 'box-time', dict(fleets=['0','30'],detail=True))
        self.assertEqual(code, 200, result)
        self.assertEqual(set(result['fleets']), {'30'})
        # A resposta lista também os boxes planejados; a posição real é a entrada ativa.
        active = [entry for entry in result['fleets']['30'] if entry['active']]
        self.assertEqual([entry['box'] for entry in active], ['02'])

    def test_display_names_are_set_by_the_admin_and_by_each_person(self):
        account = dict(name='maria', password='maria-pass-2026', role='encarregado', permissions=[])
        status, _ = self.request(self.admin, 'user', dict(account, display='  Maria   Souza '))
        self.assertEqual(status, 200)
        users = {user['name']: user for user in self.request(self.admin, 'state')[1]['users']}
        self.assertEqual(users['maria']['display'], 'Maria Souza')
        self.assertEqual(users['admin']['display'], '')
        # Qualquer perfil recebe o mapa de nomes para mostrar quem fez cada registro.
        self.assertEqual(self.state('plano')['user_names'], {'maria': 'Maria Souza'})
        # A própria pessoa troca o nome de exibição; o login continua o mesmo.
        maria = self.login('maria')
        self.assertEqual(self.request(maria, 'profile', dict(display='Maria S. Souza'))[0], 200)
        self.assertEqual(self.request(maria, 'state')[1]['user'], 'maria')
        self.assertEqual(self.state('plano')['user_names'], {'maria': 'Maria S. Souza'})
        # Salvar o cadastro sem o campo mantém o nome; enviar vazio volta ao login.
        self.assertEqual(self.request(self.admin, 'user', account)[0], 200)
        self.assertEqual(self.state('plano')['user_names'], {'maria': 'Maria S. Souza'})
        self.assertEqual(self.request(self.admin, 'user', dict(account, display=''))[0], 200)
        self.assertEqual(self.state('plano')['user_names'], {})
        self.assertEqual(self.request(self.admin, 'user', dict(account, display='x' * 81))[0], 422)

    def test_state_tells_the_screen_which_scope_applies(self):
        self.assertEqual(self.state('grupoa')['scope'], dict(fleets=[], groups=['A'], classes=[]))
        self.assertEqual(self.state('avulsa')['scope'], dict(fleets=['30'], groups=[], classes=[]))
        for name in ('admin', 'livre', 'plano'):
            self.assertNotIn('scope', self.state(name))

    def test_every_fleet_bearing_field_is_filtered(self):
        for fleet, box in (('0', '01'), ('30', '02')):
            self.assertEqual(self.request(self.admin, 'location', dict(fleet=fleet, box=box, previous_id=None, confirmed_entry=True,
                                                                       entry_exception_reason='Teste: posição de apoio fora da fila'))[0], 200, fleet)
        self.assertEqual(set(self.state('admin')['positions']), {'0', '30'})
        state = self.state('avulsa')
        plan = state['baseline']['plan']
        self.assertEqual({stay['fleet'] for stay in plan['stays']} - {'30'}, set())
        self.assertEqual(plan['fleet_sequence'], ['30'])
        self.assertEqual(set(state['positions']) - {'30'}, set())
        self.assertEqual(set(state['box_positions']) - {'30'}, set())
        for queue in state['box_queue'].values():
            self.assertEqual({entry['fleet'] for entry in queue} - {'30'}, set())
        for entry in state['box_next_entries'].values():
            self.assertEqual(entry['planned_fleet'], '30')
        self.assertTrue(all(risk['planned_fleet'] == '30' for risk in state['box_risks']))
        self.assertEqual({item['id'].split('|')[0] for item in state['actual'].values()} if state['actual'] else set(), set())
        self.assertEqual(state['users'], [])
        self.assertEqual(state['config'].get('fleet_sequence', []), [])

    def test_actual_records_are_filtered_and_locked(self):
        self.register_arrivals('0', '30')
        for key in ('0|1', '30|1'):
            self.assertEqual(self.request(self.admin, 'actual', dict(id=key, version=0, status=STATES[1], pct=10,
                                                                      actual_start=str(today()), owner='Equipe'))[0], 200, key)
        self.assertEqual(set(self.state('avulsa')['actual']), {'30|1'})
        self.assertEqual(set(self.state('grupoa')['actual']), {'0|1'})
        self.assertEqual(set(self.state('admin')['actual']), {'0|1', '30|1'})
        avulsa = self.login('avulsa')
        code, body = self.request(avulsa, 'actual', dict(id='0|1', version=1, status=STATES[1], pct=20,
                                                          actual_start=str(today()), owner='Equipe'))
        self.assertEqual((code, body['error']), (403, scope.DENIED))
        self.assertEqual(self.request(avulsa, 'actual', dict(id='30|1', version=1, status=STATES[1], pct=20,
                                                              actual_start=str(today()), owner='Equipe'))[0], 200)

    def test_box_writes_are_limited_to_the_scope(self):
        avulsa = self.login('avulsa')
        self.assertEqual(self.request(avulsa, 'location', dict(fleet='0', box='01'))[0], 403)
        self.assertEqual(self.request(avulsa, 'location', dict(fleet='30', box='01', previous_id=None, confirmed_entry=True))[0], 200)
        self.assertEqual(self.request(self.admin, 'location', dict(fleet='0', box='02', previous_id=None, confirmed_entry=True,
                                                                   entry_exception_reason='Teste: posição de apoio fora da fila'))[0], 200)
        position=self.request(self.admin,'state')[1]['positions']['0']
        self.assertEqual(self.request(self.login('grupoa'), 'location', dict(fleet='0', box='', previous_id=position['id'], confirmed_exit=True))[0], 200)

    def test_substitution_needs_both_fleets_in_scope(self):
        row = next(item for item in self.state('admin')['baseline']['plan']['rows'] if item['fleet'] == '0' and item.get('box'))
        payload = dict(request_id=str(uuid4()), planned_id=row['id'], replacement_fleet='30', reason='Entrou antes',
                       disposition='Adiada', baseline=self.approved, planned_previous_id=None, replacement_previous_id=None, confirmed_entry=True)
        self.assertEqual(self.request(self.admin, 'substitution', dict(payload, request_id=str(uuid4())))[0], 200)
        self.assertEqual(len(self.state('admin')['substitutions']),1)
        for role in ('grupoa','avulsa'):
            self.assertEqual(self.state(role)['substitutions'],[])
        payload = dict(payload, request_id=str(uuid4()))
        self.assertEqual(self.request(self.login('grupoa'), 'substitution', payload)[0], 403)
        self.assertEqual(self.request(self.login('avulsa'), 'substitution', payload)[0], 403)

    def test_replan_requests_need_both_fleets_in_scope(self):
        ask = lambda client, fleet, partner: self.request(client, 'replan', dict(
            action='create', request_id=str(uuid4()), baseline=self.approved, fleet=fleet, partner=partner,
            cause='other', reason='Teste'))
        grupoa = self.login('grupoa')
        self.assertEqual(ask(grupoa, '0', '30')[0], 403)
        self.assertEqual(ask(self.login('avulsa'), '30', '40')[0], 403)
        self.assertEqual(ask(grupoa, '0', '10')[0], 200)
        self.assertEqual([item['code'] for item in self.state('grupoa')['replan_requests']], ['SR-0001'])
        self.assertEqual(self.state('avulsa')['replan_requests'], [])
        self.assertEqual(len(self.state('admin')['replan_requests']), 1)

    def test_reports_ignore_fleets_outside_the_scope(self):
        avulsa = self.login('avulsa')
        ids = [row['id'] for row in self.state('admin')['baseline']['plan']['rows']]
        cut = str(today())
        every = self.request(self.admin, 'physical', dict(ids=ids, cut=cut))[1]
        mine = self.request(avulsa, 'physical', dict(ids=ids, cut=cut))[1]
        only = self.request(self.admin, 'physical', dict(ids=[i for i in ids if i.startswith('30|')], cut=cut))[1]
        self.assertEqual(mine, only)
        self.assertNotEqual(mine, every)
        progress = self.request(avulsa, 'fleet-progress', dict(fleets=['0', '30'], cut=cut))[1]
        expected = self.request(self.admin, 'fleet-progress', dict(fleets=['30'], cut=cut))[1]
        self.assertEqual(progress, expected)

    def test_baseline_version_is_filtered(self):
        plan = self.request(self.login('grupoa'), 'baseline-version', dict(id=self.approved, labels=True))[1]['plan']
        self.assertEqual({row['fleet'] for row in plan['rows']}, {'0', '10', '20'})
        self.assertEqual(plan['fleet_sequence'], ['0', '10', '20'])

    def test_profiles_without_restriction_ignore_a_stored_scope(self):
        with self.store.db(True, actor='Teste') as db:
            db.execute("UPDATE users SET scope='{\"fleets\":[\"0\"]}' WHERE name IN ('plano','admin')")
        self.assertEqual(len(self.fleets('plano')[0]), 5)
        self.assertEqual(len(self.fleets('admin')[0]), 5)

    def test_admin_defines_the_scope_and_it_is_validated(self):
        save = lambda **changes: self.request(self.admin, 'user', dict(name='nova', password='nova-pass-2026', role='encarregado') | changes)
        self.assertEqual(save(scope=dict(restricted=True, fleets=['0'], groups=['B']))[0], 200)
        stored = next(user for user in self.state('admin')['users'] if user['name'] == 'nova')
        self.assertEqual(stored['scope'], dict(fleets=['0'], groups=['B'], classes=[]))
        self.assertEqual(self.fleets('nova')[0], ['0', '30', '40'])
        for scope_value in (dict(restricted=True), dict(restricted=True, fleets=['999']), dict(restricted=True, groups=['Z']),
                            dict(restricted=True, classes=['Nada']), dict(restricted=True, fleets='0'), 'texto',
                            dict(restricted=True, fleets=[1])):
            self.assertEqual(save(scope=scope_value)[0], 422, scope_value)
        self.assertEqual(save(role='administrador', scope=dict(restricted=True, fleets=['0']))[0], 422)
        self.assertEqual(save(role='planejador', scope=dict(restricted=True, fleets=['0']))[0], 422)
        self.assertEqual(save(role='tv', permissions=[], scope=dict(restricted=True, fleets=['0']))[0], 422)

    def test_scope_edit_keeps_the_password_when_none_is_sent(self):
        self.assertEqual(self.request(self.admin, 'user', dict(name='nova', password='nova-pass-2026', role='encarregado',
                                                                scope=dict(restricted=True, fleets=['0'])))[0], 200)
        self.assertEqual(self.request(self.admin, 'user', dict(name='nova', password='', role='encarregado',
                                                                scope=dict(restricted=True, fleets=['10'])))[0], 200)
        self.assertEqual(self.fleets('nova')[0], ['10'])
        self.login('nova')
        self.assertEqual(self.request(self.admin, 'user', dict(name='nova', role='encarregado'))[0], 200)
        self.assertEqual(self.fleets('nova')[0], ['10'], 'Sem o campo escopo, o escopo gravado é mantido.')
        self.assertEqual(self.request(self.admin, 'user', dict(name='nova', role='encarregado', scope=dict(restricted=False)))[0], 200)
        self.assertEqual(len(self.fleets('nova')[0]), 5)
        self.assertEqual(self.request(self.admin, 'user', dict(name='semsenha', password='', role='encarregado'))[0], 422)
        self.assertEqual(self.request(self.admin, 'user', dict(name='curta', password='curta', role='encarregado'))[0], 422)

    def test_scope_changes_are_recorded_in_the_history(self):
        self.request(self.admin, 'user', dict(name='nova', password='nova-pass-2026', role='encarregado',
                                              scope=dict(restricted=True, fleets=['0'])))
        self.request(self.admin, 'user', dict(name='nova', password='', role='encarregado', scope=dict(restricted=True, fleets=['0', '10'])))
        events = [event for event in self.request(self.admin, 'history?entity=Conta+de+usu%C3%A1rio')[1]['events'] if event['record_key'] == 'nova']
        self.assertEqual([event['action'] for event in events], ['Alterou', 'Criou'])
        detail = self.request(self.admin, f"history/detail?id={events[0]['id']}")[1]
        self.assertEqual(detail['before_data']['frotas']['fleets'], ['0'])
        self.assertEqual(detail['after_data']['frotas']['fleets'], ['0', '10'])

    def test_only_the_administrator_edits_scopes(self):
        for name in ('grupoa', 'livre', 'plano'):
            self.assertEqual(self.request(self.login(name), 'user', dict(name='x', password='x-pass-2026-ok', role='gestor'))[0], 403)

    def test_screen_access_is_enforced_independently_of_operation_permissions(self):
        operator = dict(name='operador', password='operador-pass-2026', role='encarregado', permissions=['edit'],
                        scope=dict(restricted=True, fleets=['0']))
        allowed = dict(pages=['actions'], utilities=[])
        save = lambda access: self.request(self.admin, 'user', dict(operator, access=access))
        self.assertEqual(save(dict(pages=[], utilities=[]))[0], 422)
        self.assertEqual(save(dict(pages=['settings'], utilities=[]))[0], 422)
        self.assertEqual(save(allowed)[0], 200)
        client = self.login('operador')
        state = self.request(client, 'state')[1]
        self.assertEqual(state['pages'], ['actions'])
        self.assertEqual(state['utilities'], [])
        self.assertEqual(state['grants'], ['edit'])
        self.assertEqual({row['fleet'] for row in state['tasks']}, {'0'})
        self.assertEqual(self.request(client, 'location', dict(fleet='0', box='01', previous_id=None, confirmed_entry=True))[0], 200)
        self.assertEqual(self.request(client,'location',dict(fleet='0',box=''))[0],409)
        position=self.request(client,'state')[1]['positions']['0']
        self.assertEqual(self.request(client,'location',dict(fleet='0',box='',previous_id=position['id'],confirmed_exit=True))[0],200)
        self.assertEqual(self.request(client,'state')[1]['positions']['0']['box'],'')
        self.assertEqual(self.request(client, 'physical', dict(ids=['0|1'], cut=state['today']))[0], 200)
        self.assertEqual(save(dict(pages=['office'], utilities=['tv']))[0], 200)
        self.assertEqual(self.request(client, 'state')[0], 401)
        client = self.login('operador')
        self.assertEqual(self.request(client, 'physical', dict(ids=['0|1'], cut=state['today']))[0], 403)
        position=self.request(client,'state')[1]['positions']['0']
        self.assertEqual(self.request(client, 'location', dict(fleet='0', box='01', previous_id=position['id'], confirmed_entry=True))[0], 200)
        events = self.request(self.admin, 'history?entity=Conta+de+usu%C3%A1rio')[1]['events']
        event = next(item for item in events if item['record_key'] == 'operador')
        detail = self.request(self.admin, f"history/detail?id={event['id']}")[1]
        self.assertEqual(detail['before_data']['acesso'], allowed)
        self.assertEqual(detail['after_data']['acesso'], dict(pages=['office'], utilities=['tv']))

    def test_office_names_and_art_are_saved_with_unchanged_operational_links(self):
        before = self.request(self.admin, 'state')[1]
        config = before['config']
        from app import encode
        with self.store.db(True, actor='Preparação') as db:
            config['resources']['boxes'].append(dict(id='MAQUINAS',kind='Principal',classes=[],capacity=3))
            db.execute('UPDATE settings SET data=?,revision=revision+1',(encode(config),))
        initial = self.request(self.admin, 'state')[1]
        box = next(row for row in initial['config']['resources']['boxes'] if row['id']=='MAQUINAS')
        self.assertEqual(box['name'],'Máquinas agrícolas')
        self.assertEqual(box['positions'],['maquinas-agricolas-1','maquinas-agricolas-2'])
        change = dict(kind='box',id='MAQUINAS',name='MECÂNICA AGRÍCOLA',icon='27_box_mecanica',revision=initial['revision'])
        self.assertEqual(self.request(self.login('livre'),'office-appearance',change)[0],403)
        self.assertEqual(self.request(self.admin,'office-appearance',change|{'icon':'invalid'})[0],422)
        self.assertEqual(self.request(self.admin,'office-appearance',change)[0],200)
        self.assertEqual(self.request(self.admin,'office-appearance',change)[0],409)
        after = self.request(self.admin,'state')[1]
        stored = next(row for row in after['config']['resources']['boxes'] if row['id']=='MAQUINAS')
        self.assertEqual(stored,box|dict(name='Mecânica Agrícola',office_icon='27_box_mecanica'))
        self.assertEqual(after['baseline'],before['baseline'])
        self.assertEqual(after['positions'],before['positions'])
        self.assertEqual(self.request(self.admin,'office-appearance',
            dict(kind='fleet',id='0',icon='01_colhedora_cana_john_deere',revision=after['revision']))[0],200)
        self.assertEqual(next(row for row in self.request(self.admin,'state')[1]['config']['equipment'] if row['fleet']=='0')
                         ['office_icon'],'01_colhedora_cana_john_deere')
        events=self.request(self.admin,'history?entity=Apar%C3%AAncia+do+box')[1]['events']
        self.assertTrue(any(event['actor']=='admin' and event['record_key']=='MAQUINAS' for event in events))

    def test_class_looks_and_fleet_model_are_validated_saved_and_audited(self):
        state = self.request(self.admin, 'state')[1]
        self.assertIn(('combine', 'Colhedora'), [tuple(item) for item in state['office_models']])
        self.assertGreaterEqual(len(state['office_models']), 11)
        self.assertEqual(state['config'].get('office_looks', {'classes': {}}), {'classes': {}})
        looks = dict(classes={'Colhedoras': dict(icon='01_colhedora_cana_john_deere', model='tractor'),
                              'Reboques': dict(model='tanker'), 'Vazia': dict(icon='', model='')})
        change = dict(looks=looks, revision=state['revision'])
        self.assertEqual(self.request(self.login('livre'), 'office-looks', change)[0], 403)
        self.assertEqual(self.request(self.admin, 'office-looks', change | dict(looks={'classes': {'X': dict(model='cubo')}}))[0], 422)
        self.assertEqual(self.request(self.admin, 'office-looks', change | dict(looks={'classes': {'X': dict(icon='nao-existe')}}))[0], 422)
        self.assertEqual(self.request(self.admin, 'office-looks', change | dict(looks={'classes': {'': dict(model='car')}}))[0], 422)
        self.assertEqual(self.request(self.admin, 'office-looks', change | dict(looks='texto'))[0], 422)
        self.assertEqual(self.request(self.admin, 'office-looks', change)[0], 200)
        self.assertEqual(self.request(self.admin, 'office-looks', change)[0], 409)
        after = self.request(self.admin, 'state')[1]
        self.assertEqual(after['config']['office_looks'], {'classes': {
            'Colhedoras': dict(icon='01_colhedora_cana_john_deere', model='tractor'), 'Reboques': dict(model='tanker')}})
        events = self.request(self.admin, 'history?entity=%C3%8Dcones+e+formatos+3D+por+classe')[1]['events']
        self.assertTrue(any(event['actor'] == 'admin' and event['record_key'] == 'Equipamentos' for event in events))
        # A escolha por classe sobrevive a salvar a frota, o cadastro e a planta.
        self.assertEqual(self.request(self.admin, 'office-appearance', dict(
            kind='fleet', id='0', icon='', model='combine', revision=after['revision']))[0], 200)
        self.assertEqual(self.request(self.admin, 'office-appearance', dict(
            kind='fleet', id='0', icon='', model='cubo', revision=self.request(self.admin, 'state')[1]['revision']))[0], 422)
        current = self.request(self.admin, 'state')[1]
        fleet = next(row for row in current['config']['equipment'] if row['fleet'] == '0')
        self.assertEqual((fleet['office_model'], fleet.get('office_icon', '')), ('combine', ''))
        self.assertEqual(current['config']['office_looks'], after['config']['office_looks'])
        saved = self.request(self.admin, 'config', dict(config=current['config'], revision=current['revision']))
        self.assertEqual(saved[0], 200)
        self.assertEqual(self.request(self.admin, 'state')[1]['config']['office_looks'], after['config']['office_looks'])
        # Limpar o formato da frota remove a chave.
        self.assertEqual(self.request(self.admin, 'office-appearance', dict(
            kind='fleet', id='0', icon='', model='', revision=self.request(self.admin, 'state')[1]['revision']))[0], 200)
        cleared = next(row for row in self.request(self.admin, 'state')[1]['config']['equipment'] if row['fleet'] == '0')
        self.assertNotIn('office_model', cleared)

    def test_group_owners_are_validated_saved_audited_and_kept(self):
        state = self.request(self.admin, 'state')[1]
        self.assertEqual(state['config'].get('group_owners', {}), {})
        owners = {'a': dict(owner='  Maria   Souza ', deputy='João Lima'), 'B': dict(owner='', deputy='')}
        change = dict(owners=owners, revision=state['revision'])
        self.assertEqual(self.request(self.login('livre'), 'group-owners', change)[0], 403)
        for invalid in ({'Z': dict(owner='Maria')},                                  # grupo que não existe
                        {'A': dict(owner='', deputy='João')},                         # substituto sem responsável
                        {'A': dict(owner='Maria Souza', deputy='MARIA souza')},       # a mesma pessoa
                        {'A': dict(owner='M' * 81)},                                  # nome longo demais
                        {'A': dict(owner='Maria'), 'a': dict(owner='João')},          # grupo repetido
                        {'A': 'Maria'}, 'texto', ['A']):
            self.assertEqual(self.request(self.admin, 'group-owners', change | dict(owners=invalid))[0], 422, invalid)
        self.assertEqual(self.request(self.admin, 'group-owners', change | dict(revision=state['revision'] - 1))[0], 409)
        self.assertEqual(self.request(self.admin, 'group-owners', change)[0], 200)
        self.assertEqual(self.request(self.admin, 'group-owners', change)[0], 409)
        saved = self.request(self.admin, 'state')[1]
        # O grupo assume a grafia cadastrada, os espaços são normalizados e grupo sem responsável não é gravado.
        self.assertEqual(saved['config']['group_owners'], {'A': dict(owner='Maria Souza', deputy='João Lima')})
        events = self.request(self.admin, 'history?entity=Respons%C3%A1veis+por+grupo')[1]['events']
        event = next(item for item in events if item['actor'] == 'admin')
        detail = self.request(self.admin, f"history/detail?id={event['id']}")[1]
        self.assertEqual((detail['before_data'], detail['after_data']), ({}, saved['config']['group_owners']))
        # Quem só consulta enxerga os responsáveis; salvar o cadastro geral não os apaga.
        self.assertEqual(self.state('livre')['config']['group_owners'], saved['config']['group_owners'])
        self.assertEqual(self.request(self.admin, 'config', dict(config=saved['config'], revision=saved['revision']))[0], 200)
        current = self.request(self.admin, 'state')[1]
        self.assertEqual(current['config']['group_owners'], saved['config']['group_owners'])
        # Salvar sem mudança não gera revisão nem evento; esvaziar a lista remove os responsáveis.
        same = dict(owners=current['config']['group_owners'], revision=current['revision'])
        self.assertEqual(self.request(self.admin, 'group-owners', same)[0], 200)
        self.assertEqual(self.request(self.admin, 'state')[1]['revision'], current['revision'])
        self.assertEqual(self.request(self.admin, 'group-owners', dict(owners={}, revision=current['revision']))[0], 200)
        self.assertEqual(self.request(self.admin, 'state')[1]['config']['group_owners'], {})

    def test_sector_owners_are_saved_separately_from_group_owners(self):
        state = self.request(self.admin, 'state')[1]
        self.assertEqual(self.request(self.admin, 'group-owners', dict(
            owners={'A': {'owner': 'Ana'}}, revision=state['revision']))[0], 200)
        state = self.request(self.admin, 'state')[1]
        payload = dict(dimension='sector', revision=state['revision'])
        self.assertEqual(self.request(self.admin, 'group-owners', payload | dict(
            owners={'Inexistente': {'owner': 'Bruno'}}))[0], 422)
        self.assertEqual(self.request(self.admin, 'group-owners', payload | dict(
            owners={'MECANICA': {'owner': 'Bruno'}}))[0], 200)
        config = self.request(self.admin, 'state')[1]['config']
        self.assertEqual(config['group_owners'], {'A': {'owner': 'Ana'}})
        self.assertEqual(config['sector_owners'], {'Mecânica': {'owner': 'Bruno'}})

    def test_team_podium_splits_the_same_sector_and_preserves_custom_names(self):
        with self.store.db(True, actor='Preparação') as db:
            config,_=self.store.config(db)
            res=config['resources']
            res['teams'][0]['group']='A'
            res['teams'].append(dict(id='M2',group='B',skills=['Mecânica'],origin='Mecânica',capacity=1))
            res['people'].append(dict(id='Diego',team='M2'))
            db.execute('UPDATE settings SET data=?',(json.dumps(config),))
            start=today()-timedelta(days=7)
            plan=schedule(self.store.tasks(db),res,annual_calendar(),start,start+timedelta(days=10))
            planning.add_plan_version(db,plan,'Preparação','2026-11-19T10:01:00Z')
        state=self.request(self.admin,'state')[1]
        values=dict(dimension='team',revision=state['revision'])
        self.assertEqual(self.request(self.admin,'group-owners',values | dict(owners={'sem equipe': {'owner':'Ana'}}))[0],422)
        self.assertEqual(self.request(self.admin,'group-owners',values | dict(owners={
            'm': {'owner':'Ana','display_name':'Mecânica de Irrigação'},
            'M2': {'display_name':'Mecânica de Máquinas'}}))[0],200)
        record=dict(id='30|1',version=0,status=STATES[2],pct=100,           # a frota 30 é do grupo B: quem executa é a M2
                    actual_start=str(today()-timedelta(days=1)),actual_end=str(today()),confirmed=True,
                    people=['Diego'],start_roster_confirmed=True)
        self.assertEqual(self.historical_report(self.admin,record)[0],200)
        state=self.request(self.admin,'state')[1]
        self.assertEqual(state['config']['team_owners'],{
            'M': {'owner':'Ana','display_name':'Mecânica de Irrigação'}, 'M2': {'display_name':'Mecânica de Máquinas'}})
        payload=dict(ids=[row['id'] for row in state['baseline']['plan']['rows']],cut=state['today'],
                     snapshot=state['snapshot'],by_team=True,by_sector=True)
        code, result=self.request(self.admin,'physical',payload)
        self.assertEqual(code,200,result)
        self.assertEqual(set(result['teams']),{'M','M2'})
        self.assertEqual(result['teams']['M']['completed_activities'],0)
        self.assertEqual(result['teams']['M2']['completed_activities'],1)
        self.assertEqual(result['sectors']['Mecânica']['completed_activities'],1)
        scoped=self.request(self.login('grupoa'),'physical',payload)[1]
        self.assertEqual(set(scoped['teams']),{'M'})
        self.store.user('paineltv', 'paineltv-pass-2026', 'tv')
        tv = self.login('paineltv')
        code, tv_state = self.request(tv, 'state')
        self.assertEqual(code, 200)
        self.assertIn('tv', tv_state['utilities'])
        self.assertIn('curve', tv_state['pages'])
        self.assertEqual(tv_state['config']['team_owners'], state['config']['team_owners'])
        code, tv_result = self.request(tv, 'physical', payload | {'by_group': True})
        self.assertEqual(code, 200)
        self.assertEqual(tv_result['teams'], result['teams'])
        self.assertEqual(set(tv_result['groups']), {'A', 'B'})

    def test_physical_progress_by_group_adds_up_to_the_curve(self):
        self.register_arrivals('0', '30')
        for key in ('0|1', '30|1'):
            self.assertEqual(self.request(self.admin, 'actual', dict(id=key, version=0, status=STATES[1], pct=50,
                                                                      actual_start=str(today()), owner='Equipe'))[0], 200, key)
        for key, end in (('10|1', today()), ('20|1', today()+timedelta(days=1))):
            record=dict(id=key, version=0, status=STATES[2], pct=100,
                actual_start=str(today()-timedelta(days=1)), actual_end=str(end), confirmed=True)
            status,result=self.historical_report(self.admin,record,approve_conflicts=True)
            self.assertEqual(status,200,(key,result))
        state = self.request(self.admin, 'state')[1]
        ids = [row['id'] for row in state['baseline']['plan']['rows']]
        payload = dict(ids=ids, cut=state['today'], snapshot=state['snapshot'], by_sector=True)
        total = self.request(self.admin, 'physical', payload | dict(by_group=True))[1]
        self.assertNotIn('groups', self.request(self.admin, 'physical', payload)[1])
        self.assertNotIn('groups', self.request(self.admin, 'physical', payload | dict(by_group='sim'))[1])
        groups = total['groups']
        self.assertEqual(set(groups), {'A', 'B'})
        self.assertEqual(set(groups['A']['fleets']), {'0', '10', '20'})
        self.assertEqual(set(groups['B']['fleets']), {'30', '40'})
        self.assertEqual(groups['A']['completed_activities'], 1)
        self.assertEqual(groups['B']['completed_activities'], 0)
        self.assertEqual(total['sectors']['Mecânica']['completed_activities'], 1)
        planned = sum(hours for day, hours in total['planned'].items() if day <= state['today'])
        realized = sum(hours for day, hours in total['real'].items() if day <= state['today'])
        self.assertGreater(planned, 0)
        self.assertGreater(realized, 0)
        for key, expected in (('planned_hours', planned), ('realized_hours', realized), ('denominator', total['denominator'])):
            self.assertAlmostEqual(sum(group[key] for group in groups.values()), expected, places=6, msg=key)
            for group in groups.values():
                self.assertAlmostEqual(sum(fleet[key] for fleet in group['fleets'].values()), group[key], places=6, msg=key)
        # Quem enxerga só um grupo recebe só esse grupo, com os mesmos números.
        scoped = self.request(self.login('grupoa'), 'physical', payload | dict(by_group=True))[1]
        self.assertEqual(set(scoped['groups']), {'A'})
        self.assertAlmostEqual(scoped['groups']['A']['realized_hours'], groups['A']['realized_hours'], places=6)
        self.assertEqual(scoped['groups']['A']['completed_activities'], 1)

    def test_planner_uses_registers_and_planning_but_not_the_administrator_areas(self):
        planner = self.login('plano')
        state = self.request(planner, 'state')[1]
        self.assertEqual(len(state['tasks']), 5)
        self.assertIn('maintenance_structure', state)
        self.assertNotEqual(self.request(planner, 'simulation', dict(action='status'))[0], 403)
        config = state['config']
        self.assertEqual(self.request(planner, 'config', dict(config=config, revision=state['revision']))[0], 200)
        for route, payload in (('user', dict(name='x', password='x-pass-2026-ok', role='gestor')), ('approve', {}),
                               ('finance', {}), ('user-status', dict(name='livre', active=False)),
                               ('names', dict(action='preview')), ('catalog-reset', dict(action='preview'))):
            self.assertEqual(self.request(planner, route, payload)[0], 403, route)
        self.assertEqual(self.request(planner, 'history')[0], 403)
        self.assertEqual(self.request(planner, 'baseline-version', dict(id=self.approved))[0], 200)

    def test_operators_never_reach_registers_or_planning(self):
        for name in ('livre', 'grupoa'):
            client = self.login(name)
            for route in ('config', 'simulation', 'equipment'):
                self.assertEqual(self.request(client, route, dict(action='start'))[0], 403, (name, route))

    def test_legacy_database_gets_scope_and_screen_access_columns(self):
        self.server.shutdown()
        # Reproduz o banco anterior: gatilhos da conta sem o escopo e tabela sem a coluna.
        old_payload = "json_object('usuario',{row}.name,'perfil',{row}.role,'permissoes',json({row}.permissions))"
        current = audit.TABLES['users']
        with closing(sqlite3.connect(self.path, isolation_level=None)) as db:
            for event in ('insert', 'update', 'delete'):
                db.execute(f'DROP TRIGGER audit_users_{event}')
            audit.TABLES['users'] = (*current[:2], old_payload)
            try:
                db.executescript(audit.triggers())
            finally:
                audit.TABLES['users'] = current
            db.execute('ALTER TABLE users DROP COLUMN scope')
            db.execute('ALTER TABLE users DROP COLUMN access')
            db.execute('PRAGMA user_version=3')
        reopened = Store(self.path)
        with reopened.db() as db:
            self.assertIn('scope', {row[1] for row in db.execute('PRAGMA table_info(users)')})
            self.assertEqual(db.execute('SELECT scope FROM users WHERE name=?', ('grupoa',)).fetchone()['scope'], '')
            self.assertEqual(db.execute('SELECT access FROM users WHERE name=?', ('grupoa',)).fetchone()['access'], '')
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], storage.SCHEMA_VERSION)
        reopened.user('novo', 'novo-pass-2026', 'gestor', scope='{"fleets":["0"]}')
        with reopened.db() as db:
            event = db.execute("SELECT after_data FROM audit_event WHERE entity='Conta de usuário' AND record_key='novo'").fetchone()
        self.assertEqual(json.loads(event['after_data'])['frotas'], {'fleets': ['0']})


if __name__ == '__main__':
    unittest.main()
