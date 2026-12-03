"""The shared cause catalogue is versioned, preserves identities, and survives other settings edits."""
import unittest

import config_package
from support import freeze_module
from test_scope import ScopeFixture

setUpModule, tearDownModule = freeze_module()


class CauseConfiguration(ScopeFixture, unittest.TestCase):
    def snapshot(self):
        status, state = self.request(self.admin, 'state')
        self.assertEqual(status, 200, state)
        return state

    def test_versioned_catalogue_and_ordinary_settings_keep_history_identifiers(self):
        state = self.snapshot()
        original = state['impediment_catalog']
        chosen = next(c for c in original if c['code'] != 'other')
        modified = [dict(c, label='Aguardar componente') if c['code']==chosen['code'] else c for c in original]
        payload = {'revision':state['revision'], 'impediment_causes':modified}
        status, result = self.request(self.admin, 'config', payload)
        self.assertEqual(status, 200, result)
        self.assertEqual(self.request(self.admin, 'config', payload)[0], 409)
        state = self.snapshot()
        self.assertEqual(next(c['label'] for c in state['impediment_catalog'] if c['code']==chosen['code']), 'Aguardar componente')
        ordinary = dict(state['config'], organization='Oficina com catálogo preservado')
        status, result = self.request(self.admin, 'config', {'revision':state['revision'], 'config':ordinary})
        self.assertEqual(status, 200, result)
        self.assertEqual(self.snapshot()['impediment_catalog'], modified)
        state = self.snapshot()
        status, result = self.request(self.admin, 'config', {'revision':state['revision'],
            'impediment_causes':[c for c in modified if c['code'] != chosen['code']]})
        self.assertEqual(status, 200, result)
        retired = next(c for c in self.snapshot()['impediment_catalog'] if c['code']==chosen['code'])
        self.assertFalse(retired['active'])
        self.assertEqual(retired['label'], 'Aguardar componente')

    def test_catalogue_requires_administrator_and_an_active_other(self):
        state = self.snapshot()
        payload = {'revision':state['revision'], 'impediment_causes':state['impediment_catalog']}
        self.assertEqual(self.request(self.login('plano'), 'config', payload)[0], 403)
        payload['impediment_causes'] = [dict(c, active=False) if c['code']=='other' else c for c in state['impediment_catalog']]
        self.assertEqual(self.request(self.admin, 'config', payload)[0], 422)

    def test_portable_configuration_includes_persisted_codes(self):
        state = self.snapshot()
        payload = {'revision':state['revision'], 'impediment_causes':state['impediment_catalog']}
        self.assertEqual(self.request(self.admin, 'config', payload)[0], 200)
        with self.store.db() as db:
            result = config_package.export(db, self.store, 'test')
        self.assertEqual(result['contents']['config']['impediment_causes'], payload['impediment_causes'])


if __name__ == '__main__':
    unittest.main()
