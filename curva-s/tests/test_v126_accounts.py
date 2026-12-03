"""12.6 — contas: login sem diferenciar maiúsculas, primeiro administrador, recuperação, senha temporária,
sessão deslizante, TV pareada e visibilidade da baseline por perfil (R2)."""
import http.cookiejar
import json
import sys
import tempfile
import threading
import unittest
from datetime import timedelta
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parent))

import account_lifecycle
import local_admin
import planning
from app import API, BoundedServer, Store
from fixtures import populate_fixture
from support import freeze_module

setUpModule, tearDownModule = freeze_module()


class Quiet(API):
    def log_message(self, *args):
        pass


class Harness(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'a.sqlite3')
        self.server = BoundedServer(('127.0.0.1', 0), Quiet)
        self.server.store = self.store
        self.server.planning, self.server.secure = planning.SimulationWorker(self.store), False
        self.server.login_lock, self.server.attempts = threading.Lock(), {}
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()
        self.tmp.cleanup()

    def client(self):
        return build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def request(self, client, route, payload=None):
        host, port = self.server.server_address
        body = None if payload is None else json.dumps(payload).encode()
        req = Request(f'http://{host}:{port}/api/{route}', data=body,
                      headers={'Content-Type': 'application/json', 'Origin': f'http://{host}:{port}'})
        try:
            with client.open(req, timeout=10) as response:
                return response.status, json.load(response)
        except HTTPError as error:
            with error:
                return error.code, json.load(error)

    def login(self, user, password):
        client = self.client()
        code, body = self.request(client, 'login', dict(user=user, password=password))
        return client, code, body


class Accounts(Harness):
    def test_identity_confirmation_limits_attempts_before_rechecking_the_password(self):
        self.store.user('admin','senha-admin-2026','administrador')
        admin,code,_=self.login('admin','senha-admin-2026')
        self.assertEqual(code,200)
        for _ in range(5):
            self.assertEqual(self.request(admin,'confirm-identity',{'password':'senha-errada'})[0],422)
        self.assertEqual(self.request(admin,'confirm-identity',{'password':'senha-admin-2026'})[0],429)
        with self.store.db() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM session_identity_confirmation').fetchone()[0],0)

    def test_sensitive_action_needs_recent_identity_and_backup_clears_confirmation(self):
        import storage
        self.store.user('admin','senha-admin-2026','administrador')
        self.store.user('operador','senha-inicial-2026','encarregado')
        admin,code,_=self.login('admin','senha-admin-2026')
        self.assertEqual(code,200)
        old=account_lifecycle.iso(account_lifecycle.utcnow()-timedelta(minutes=10))
        with self.store.db(True,actor='Teste') as db:
            db.execute('UPDATE session_meta SET created=?',(old,))
        sensitive=dict(action='revoke_sessions',name='operador')
        self.assertEqual(self.request(admin,'account-overview')[0],200)
        code,result=self.request(admin,'account-admin',sensitive)
        self.assertEqual((code,result['code']),(428,'IDENTITY_CONFIRMATION_REQUIRED'))
        self.assertEqual(self.request(admin,'confirm-identity',{'password':'senha-errada'})[0],422)
        self.assertEqual(self.request(admin,'confirm-identity',{'password':'senha-admin-2026'})[0],200)
        self.assertEqual(self.request(admin,'account-admin',sensitive)[0],200)
        backup=Path(self.tmp.name)/'confirmation.sqlite3'
        self.store.backup(backup)
        with storage.readonly(backup) as db:
            storage.verify_database(db)
            self.assertEqual(db.execute('SELECT count(*) FROM session_identity_confirmation').fetchone()[0],0)

    # ---------------------------------------------------------------- instalação nova

    def test_a_new_database_reports_setup_and_the_server_creates_the_first_administrator(self):
        anonymous = self.client()
        self.assertEqual(self.request(anonymous, 'session')[1]['setup'], 'no_accounts')
        code, body = self.request(anonymous, 'login', dict(user='admin', password='x' * 12))
        self.assertEqual((code, body.get('setup_required')), (401, True))
        result = local_admin.set_admin(self.store, 'Paulo.Miranda', 'senha-forte-2026', display='Paulo')
        self.assertTrue(result['created'])
        self.assertEqual(len(result['codes']), 10)
        self.assertEqual(self.request(anonymous, 'session')[1]['setup'], 'ready')
        self.assertEqual(local_admin.status(self.store)['admins'], ['Paulo.Miranda'])

    def test_login_ignores_case_and_surrounding_spaces_and_refuses_lookalike_accounts(self):
        self.store.user('Paulo.Miranda', 'senha-forte-2026', 'administrador')
        for typed in ('Paulo.Miranda', 'paulo.miranda', '  PAULO.MIRANDA '):
            with self.subTest(typed=typed):
                client, code, _ = self.login(typed, 'senha-forte-2026')
                self.assertEqual(code, 200)
                self.assertEqual(self.request(client, 'session')[1]['user'], 'Paulo.Miranda')
        with self.assertRaisesRegex(ValueError, 'Já existe uma conta'):
            self.store.user('paulo.miranda', 'outra-senha-2026', 'gestor')

    def test_local_reset_does_not_promote_another_profile(self):
        self.store.user('vanessa', 'senha-forte-2026', 'gestor')
        with self.assertRaisesRegex(ValueError, 'perfil gestor'):
            local_admin.set_admin(self.store, 'Vanessa', 'senha-nova-20266')

    # ---------------------------------------------------------------- recuperação e senha temporária

    def test_a_recovery_code_resets_the_administrator_password_once(self):
        codes = local_admin.set_admin(self.store, 'admin', 'senha-antiga-2026')['codes']
        anonymous = self.client()
        self.assertEqual(self.request(anonymous, 'recover', dict(user='ADMIN', code='AAAA-BBBB-CCCC', new_password='n' * 12))[0], 401)
        code, body = self.request(anonymous, 'recover', dict(user='admin', code=codes[3].lower(), new_password='senha-nova-2026x'))
        self.assertEqual((code, body['remaining_codes']), (200, 9))
        self.assertEqual(self.login('admin', 'senha-antiga-2026')[1], 401)
        self.assertEqual(self.login('admin', 'senha-nova-2026x')[1], 200)
        self.assertEqual(self.request(anonymous, 'recover', dict(user='admin', code=codes[3], new_password='outra-senha-2026'))[0], 401)

    def test_a_temporary_password_forces_the_change_before_anything_else(self):
        local_admin.set_admin(self.store, 'admin', 'senha-admin-2026')
        self.store.user('rdias', 'senha-inicial-2026', 'encarregado')
        admin = self.login('admin', 'senha-admin-2026')[0]
        code, body = self.request(admin, 'account-admin', dict(action='temporary_password', name='rdias'))
        self.assertEqual(code, 200)
        temporary = body['password']
        self.assertEqual(self.login('rdias', 'senha-inicial-2026')[1], 401)
        user, code, body = self.login('rdias', temporary)
        self.assertEqual((code, body['must_change']), (200, True))
        self.assertEqual(self.request(user, 'state'), (403, {'error': 'Troque a senha temporária para continuar.', 'must_change': True}))
        self.assertEqual(self.request(user, 'password', dict(current_password=temporary, new_password='minha-senha-2026'))[0], 200)
        self.assertEqual(self.request(user, 'state')[0], 200)
        overview = self.request(admin, 'account-overview')[1]['accounts']['rdias']
        self.assertFalse(overview['must_change'])
        self.assertIsNotNone(overview['last_login'])

    def test_an_expired_temporary_password_is_refused(self):
        self.store.user('rdias', 'senha-inicial-2026', 'encarregado')
        with self.store.db(True) as db:
            account_lifecycle.mark_temporary(db, 'rdias', now=account_lifecycle.utcnow() - timedelta(hours=25))
        code, body = self.login('rdias', 'senha-inicial-2026')[1:]
        self.assertEqual(code, 401)
        self.assertIn('expirou', body['error'])

    # ---------------------------------------------------------------- sessões

    def test_the_session_slides_while_in_use_up_to_the_absolute_limit(self):
        start = account_lifecycle.utcnow()
        meta = dict(created=account_lifecycle.iso(start), last_seen=account_lifecycle.iso(start), kind='user')
        self.assertIsNone(account_lifecycle.renewal(meta, start + timedelta(minutes=2)))
        renewed = account_lifecycle.renewal(meta, start + timedelta(hours=3))
        self.assertEqual(renewed, account_lifecycle.iso(start + timedelta(hours=15)))
        late = account_lifecycle.renewal(meta, start + timedelta(days=6, hours=20))
        self.assertEqual(late, account_lifecycle.iso(start + timedelta(days=7)))

    def test_a_tv_pairs_with_a_code_and_can_be_revoked(self):
        local_admin.set_admin(self.store, 'admin', 'senha-admin-2026')
        self.store.user('tv.pcm', 'senha-da-tv-2026', 'tv')
        admin = self.login('admin', 'senha-admin-2026')[0]
        self.assertEqual(self.request(admin, 'account-admin', dict(action='pairing', label='TV', account='admin'))[0], 422)
        pairing = self.request(admin, 'account-admin', dict(action='pairing', label='TV Box Central', account='tv.pcm'))[1]
        tv = self.client()
        self.assertEqual(self.request(tv, 'pair', dict(code='000000' if pairing['code'] != '000000' else '111111'))[0], 401)
        code, body = self.request(tv, 'pair', dict(code=pairing['code']))
        self.assertEqual(code, 200)
        session = self.request(tv, 'session')[1]
        self.assertEqual((session['user'], session['device']), ('tv.pcm', True))
        self.assertEqual(self.request(tv, 'pair', dict(code=pairing['code']))[0], 401)        # uso único
        devices = self.request(admin, 'account-overview')[1]['devices']
        self.assertEqual([(d['label'], d['active']) for d in devices], [('TV Box Central', True)])
        self.request(admin, 'account-admin', dict(action='revoke_device', id=body['device']))
        self.assertIsNone(self.request(tv, 'session')[1]['user'])


class BaselineVisibility(Harness):
    def test_names_are_visible_to_planning_and_operation_and_hidden_from_managers(self):
        populate_fixture(self.store)
        for name, role in (('adm', 'administrador'), ('plan', 'planejador'), ('enc', 'encarregado'), ('ges', 'gestor')):
            self.store.user(name, f'{name}-senha-2026', role)
        seen = {}
        for name in ('adm', 'plan', 'enc', 'ges'):
            client = self.login(name, f'{name}-senha-2026')[0]
            state = self.request(client, 'state')[1]
            seen[name] = any(row.get('people') for row in state['baseline']['plan']['rows'])
            code, version = self.request(client, 'baseline-version', dict(id=state['baseline']['id']))
            self.assertEqual(code, 200, name)
            self.assertEqual(any(row.get('people') for row in version['plan']['rows']), seen[name], name)
            code, schedule = self.request(client, 'approved-schedule', dict(id=state['baseline']['id']))
            self.assertEqual(code, 200, name)                     # também alimenta o Cronograma semanal da TV
            self.assertEqual(any(row.get('people') for row in schedule['plan']['rows']), seen[name], name)
        self.assertEqual(seen, dict(adm=True, plan=True, enc=True, ges=False))


if __name__ == '__main__':
    unittest.main()


class ConcurrentRegistry(Harness):
    def test_saving_different_sections_no_longer_conflicts(self):
        populate_fixture(self.store)
        self.store.user('ana', 'senha-ana-2026x', 'administrador')
        self.store.user('bia', 'senha-bia-2026x', 'administrador')
        ana, bia = self.login('ana', 'senha-ana-2026x')[0], self.login('bia', 'senha-bia-2026x')[0]
        # Primeira gravação normaliza o documento legado da fixture (padrões de box); depois disso as impressões são estáveis.
        boot = self.request(ana, 'state')[1]
        self.assertEqual(self.request(ana, 'config', dict(config=boot['config'], revision=boot['revision'], confirm_resource_review=True))[0], 200)
        seen_a, seen_b = self.request(ana, 'state')[1], self.request(bia, 'state')[1]
        self.assertIn('boxes', seen_a['config_sections'])
        config = seen_a['config']
        person = config['resources']['people'][0]['id']
        absence = dict(person=person, start='2026-12-01', end='2026-12-02', kind='Férias')
        first = dict(config=config | dict(resources=config['resources'] | dict(absences=[absence])), revision=seen_a['revision'],
                     sections=['absences'], base_sections=seen_a['config_sections'], confirm_resource_review=True)
        self.assertEqual(self.request(ana, 'config', first)[0], 200)
        stale = seen_b['config']
        boxes = [dict(box, capacity=box.get('capacity', 1) + 1) if index == 0 else box for index, box in enumerate(stale['resources']['boxes'])]
        second = dict(config=stale | dict(resources=stale['resources'] | dict(boxes=boxes)), revision=seen_b['revision'],
                      sections=['boxes'], base_sections=seen_b['config_sections'], confirm_resource_review=True)
        code, body = self.request(bia, 'config', second)
        self.assertEqual(code, 200, body)
        final = self.request(ana, 'state')[1]['config']['resources']
        self.assertEqual(final['absences'][0]['person'], person)                 # a ausência da Ana não foi apagada
        self.assertEqual(final['boxes'][0]['capacity'], boxes[0]['capacity'])    # e o box da Bia foi gravado
        legacy = dict(config=stale, revision=seen_b['revision'])
        self.assertEqual(self.request(bia, 'config', legacy)[0], 409)            # sem seções: regra antiga
        same = dict(second, sections=['absences'])
        code, body = self.request(bia, 'config', same)
        self.assertEqual((code, body['sections']), (409, ['absences']))


class PersistentLock(Harness):
    def test_ten_failures_lock_the_account_even_after_a_restart(self):
        self.store.user('ana', 'senha-ana-2026x', 'gestor')
        with self.store.db(True) as db:
            for _ in range(account_lifecycle.LOCK_AFTER):
                account_lifecycle.login_failed(db, 'ana')
        self.server.attempts = {}                                  # o limitador em memória zera no reinício
        code, body = self.login('ana', 'senha-ana-2026x')[1:]
        self.assertEqual(code, 429)
        self.assertIn('10 minutos', body['error'])
        with self.store.db(True) as db:
            account_lifecycle.login_failed(db, 'ana', now=account_lifecycle.utcnow() - timedelta(minutes=11))
        self.assertEqual(self.login('ana', 'senha-ana-2026x')[1], 200)
