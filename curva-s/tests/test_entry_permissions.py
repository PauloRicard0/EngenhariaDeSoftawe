"""Opt-in approval of physical entry, without changing any existing role default."""
import json
import unittest

import storage
from support import freeze_module
from test_scope import ScopeFixture

setUpModule, tearDownModule = freeze_module()


class EntryPermissionDefaults(unittest.TestCase):
    def test_new_grant_is_allowed_but_never_a_role_default(self):
        self.assertIn('entry_approve', storage.GRANTS)
        for role, grants in storage.PERMISSIONS.items():
            with self.subTest(role=role):
                self.assertNotIn('entry_approve', grants)
        self.assertIn('approve', storage.PERMISSIONS['administrador'])
        self.assertEqual(storage.PERMISSIONS['gestor'], [])

    def test_entry_approval_requires_operational_write_and_an_eligible_role(self):
        for role in ('administrador', 'gestor'):
            with self.subTest(role=role):
                account = storage.account_data('permission-test', '', role,
                    ['edit', 'entry_approve'], keep_password=True)
                self.assertEqual(json.loads(account[3]), ['edit', 'entry_approve'])
                with self.assertRaisesRegex(ValueError, 'Registrar apontamentos'):
                    storage.account_data('permission-test', '', role,
                        ['entry_approve'], keep_password=True)
        for role in ('encarregado', 'planejador', 'tv'):
            with self.subTest(role=role), self.assertRaises(ValueError):
                storage.account_data('permission-test', '', role,
                    ['edit', 'entry_approve'], keep_password=True)


class EntryPermissionAccounts(ScopeFixture, unittest.TestCase):
    def grant_manager(self):
        payload = dict(name='gestor-entrada', password='senha-testes-2026', role='gestor',
            permissions=['edit', 'entry_approve'],
            scope=dict(restricted=True, fleets=['30']),
            access=dict(pages=['actions'], utilities=[]))
        code, result = self.request(self.admin, 'user', payload)
        self.assertEqual(code, 200, result)
        return self.login(payload['name'], payload['password'])

    def test_administrator_can_grant_to_a_manager_with_a_fleet_and_screen_scope(self):
        client = self.grant_manager()
        code, state = self.request(client, 'state')
        self.assertEqual(code, 200, state)
        self.assertEqual(state['grants'], ['edit', 'entry_approve'])
        self.assertEqual(state['pages'], ['actions'])
        self.assertEqual({row['fleet'] for row in state['tasks']}, {'30'})
        self.assertEqual(state['scope'], dict(fleets=['30'], groups=[], classes=[]))
        profiles = self.request(self.admin, 'state')[1]['access_profiles']
        self.assertTrue(all('entry_approve' not in profile['permissions']
                            for profile in profiles.values()))

    def test_entry_approval_does_not_grant_planning_dependency_or_account_approval(self):
        client = self.grant_manager()
        for route, body in (
                ('approve', dict(confirmed=True)),
                ('actual', dict(id='30|1', version=0, exception_action='authorize',
                    exception_reason='Solicitação fora da permissão específica',
                    exception_dependencies=['0|1'])),
                ('user', dict(name='outra-conta', password='senha-testes-2026',
                    role='gestor', permissions=['edit', 'entry_approve'])),
                ('cost-plan', dict(values={'30': 1}))):
            with self.subTest(route=route):
                code, result = self.request(client, route, body)
                self.assertEqual(code, 403, result)
        with self.store.db() as db:
            self.assertNotIn('30|1', self.store.actual(db))
            self.assertIsNone(db.execute('SELECT name FROM users WHERE name=?',
                                        ('outra-conta',)).fetchone())

    def test_grant_can_be_revoked_and_an_existing_session_is_invalidated(self):
        client = self.grant_manager()
        code, result = self.request(self.admin, 'user', dict(name='gestor-entrada',
            role='gestor', permissions=['edit'], password=''))
        self.assertEqual(code, 200, result)
        self.assertEqual(self.request(client, 'state')[0], 401)
        renewed = self.login('gestor-entrada', 'senha-testes-2026')
        state = self.request(renewed, 'state')[1]
        self.assertEqual(state['grants'], ['edit'])
        self.assertEqual(state['pages'], ['actions'])
        self.assertEqual({row['fleet'] for row in state['tasks']}, {'30'})

    def test_reopening_a_database_does_not_grant_entry_approval_to_existing_accounts(self):
        before = {}
        with self.store.db() as db:
            before = {row['name']: row['permissions'] for row in db.execute(
                'SELECT name,permissions FROM users')}
        reopened = storage.Store(self.path)
        with reopened.db() as db:
            after = {row['name']: row['permissions'] for row in db.execute(
                'SELECT name,permissions FROM users')}
        self.assertEqual(after, before)
        self.assertTrue(all('entry_approve' not in json.loads(value)
                            for value in after.values()))


if __name__ == '__main__':
    unittest.main()
