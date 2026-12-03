"""Paired TVs never inherit a manager's operational or approval permissions."""
import http.cookiejar
import json
import unittest
from urllib.request import HTTPCookieProcessor, ProxyHandler, build_opener

import access
import account_lifecycle
from storage import encode
from support import freeze_module
import test_entry_workflow_http as fixtures


setUpModule, tearDownModule = freeze_module('2026-11-30 11:00:00')


class DeviceReadonly(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.EntryWorkflowHTTP()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.f.seed([self.f.task()])
        with self.f.store.db(True) as db:
            db.execute('UPDATE users SET permissions=?,access=? WHERE name=?', (
                '[]', encode(dict(pages=['actions', 'week', 'curve', 'office', 'reliability'],
                                 utilities=['tv'])), 'manager'))

    def issue(self):
        with self.f.store.db(True) as db:
            return account_lifecycle.new_pairing(db, 'TV de teste', 'manager', 'admin')

    def pair(self):
        code = self.issue()
        client = build_opener(ProxyHandler({}), HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.f.accepted(self.f.request(client, 'pair', dict(code=code)))
        return client

    def test_pairing_rejects_operational_grants_including_specific_entry_approval(self):
        for grants in (['edit'], ['edit', 'entry_approve'], ['entry_approve']):
            with self.subTest(grants=grants):
                with self.f.store.db(True) as db:
                    db.execute('UPDATE users SET permissions=? WHERE name=?', (encode(grants), 'manager'))
                    with self.assertRaisesRegex(ValueError, 'somente leitura'):
                        account_lifecycle.new_pairing(db, 'TV de teste', 'manager', 'admin')
                    self.assertEqual(db.execute('SELECT COUNT(*) FROM device_pairing').fetchone()[0], 0)

    def test_pairing_redemption_rechecks_account_after_code_was_created(self):
        for changes in ({'permissions': encode(['edit', 'entry_approve'])},
                        {'role': 'encarregado'}, {'active': 0}):
            with self.subTest(changes=changes):
                with self.f.store.db(True) as db:
                    db.execute("UPDATE users SET permissions='[]',role='gestor',active=1 WHERE name='manager'")
                code = self.issue()
                with self.f.store.db(True) as db:
                    for field, value in changes.items():
                        db.execute(f'UPDATE users SET {field}=? WHERE name=?', (value, 'manager'))
                    self.assertIsNone(account_lifecycle.redeem_pairing(db, code))
                    self.assertEqual(db.execute('SELECT COUNT(*) FROM device').fetchone()[0], 0)

    def test_paired_display_can_read_state_reports_and_logout(self):
        device = self.pair()
        code, state = self.f.request(device, 'state')
        self.assertEqual(code, 200, state)
        self.assertEqual(state['grants'], [])
        self.assertTrue(self.f.request(device, 'session')[1]['device'])
        self.f.accepted(self.f.request(device, 'baseline-version', {'id': state['baseline']['id']}))
        self.f.accepted(self.f.request(device, 'approved-schedule', {'id': state['baseline']['id']}))
        self.f.accepted(self.f.request(device, 'physical', {'ids': ['A|1'], 'cut': '2026-11-30'}))
        self.f.accepted(self.f.request(device, 'fleet-progress', {'fleets': ['A'], 'cut': '2026-11-30'}))
        self.f.accepted(self.f.request(device, 'logout', {}))
        self.assertIsNone(self.f.request(device, 'session')[1]['user'])

    def test_legacy_device_stays_readonly_when_its_manager_account_gains_permissions(self):
        device = self.pair()
        with self.f.store.db(True) as db:
            # Simulate a legacy session surviving an out-of-band account update.
            # Normal write_account already revokes sessions when a user is saved.
            db.execute('UPDATE users SET permissions=? WHERE name=?',
                       (encode(['edit', 'entry_approve']), 'manager'))
        personal = self.f.login('manager')
        device_state = self.f.accepted(self.f.request(device, 'state'))
        personal_state = self.f.accepted(self.f.request(personal, 'state'))
        self.assertEqual(device_state['grants'], [])
        self.assertEqual(set(personal_state['grants']), {'edit', 'entry_approve'})
        before = self.f.business_state()
        for route, payload in (
            ('location', dict(fleet='A', box='M', previous_id=None, confirmed_entry=True,
                              entry_activity='A|1', entry_people=['Q'],
                              entry_exception_reason='Não pode ser autorizado por TV')),
            ('actual', dict(id='A|1', version=0, now='start', status='Em andamento',
                            pct=0, people=['Q'], start_roster_confirmed=True,
                            confirmed_physical_entry=True, entry_previous_id=None)),
            ('profile', {'display': 'Alteração indevida da TV'}),
            ('password', {'current_password': 'manager-pass-2026',
                          'new_password': 'changed-pass-2026'}),
        ):
            with self.subTest(route=route):
                code, body = self.f.request(device, route, payload)
                self.assertEqual(code, 403, body)
                self.assertIn('somente leitura', body['error'])
                self.assertEqual(self.f.business_state(), before)
        self.f.accepted(self.f.location(client=personal))

    def test_read_post_allowlist_still_applies_the_account_page_rules(self):
        user = dict(role='gestor', permissions='[]', access='', device_readonly=True)
        for path in access.DEVICE_READ_POST:
            with self.subTest(path=path):
                self.assertEqual(access.authorize('POST', path, user, {}), [])
        user['access'] = json.dumps(dict(pages=['actions'], utilities=[]))
        with self.assertRaisesRegex(PermissionError, 'tela'):
            access.authorize('POST', '/api/approved-schedule', user, {})


if __name__ == '__main__':
    unittest.main()
