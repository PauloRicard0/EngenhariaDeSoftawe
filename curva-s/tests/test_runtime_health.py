import datetime as dt
from pathlib import Path
import ssl
import tempfile
import unittest
from unittest.mock import Mock

import backup_engine
import runtime_health as health
from storage import Store


class RuntimeHealth(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.database = self.root / 'oficina.sqlite3'
        self.store = Store(self.database)
        with self.store.db() as db:
            self.identity = self.store.identity(db)
        self.now = dt.datetime(2026, 12, 2, 18, 0, tzinfo=dt.timezone.utc)
        self.stamp = health.utc_stamp(self.now)

    def test_probe_uses_tls_without_redirect_and_identifies_causes(self):
        client = Mock()
        factory = Mock(return_value=client)
        client.getresponse.return_value = Mock(status=302)
        probe = health.probe_corporate_https('https://pcm.local:8443', connection=factory)
        self.assertEqual((probe['code'], probe['http_status']), ('http', 302))
        factory.assert_called_once_with('pcm.local', 8443, timeout=4)
        client.request.assert_called_once_with('GET', '/healthz', headers={'Accept':'application/json'})
        client.close.assert_called_once()

        factory.side_effect = ssl.SSLCertVerificationError('untrusted certificate')
        self.assertEqual(health.probe_corporate_https('https://pcm.local', connection=factory)['code'], 'tls')
        denied = Mock()
        self.assertEqual(health.probe_corporate_https('https://user@pcm.local', connection=denied)['code'],
                         'configuration')
        denied.assert_not_called()

    def test_https_is_bound_to_the_running_child_and_fresh_database(self):
        state = dict(heartbeat=self.now.timestamp(), database_id=self.identity, child_pid=246, secret='private',
                     corporate_https=dict(state='unavailable', code='http', checked_at=self.stamp, http_status=502))
        backup_engine.write_status(self.root / 'corporate' / 'state.json', state)
        result = health.read_system_health(self.database, self.identity, mode='iis', child_pid=246, now=self.now)
        self.assertEqual(result['application']['state'], 'available')
        self.assertEqual(result['corporate_https']['state'], 'unavailable')
        self.assertIn('HTTP 502', result['corporate_https']['detail'])
        self.assertNotIn('private', str(result))
        another = health.read_system_health(self.database, self.identity, mode='iis', child_pid=247, now=self.now)
        self.assertEqual(another['corporate_https']['state'], 'unverified')
        stale = health.read_system_health(self.database, self.identity, mode='iis', child_pid=246,
                                          now=self.now+dt.timedelta(minutes=5))
        self.assertEqual(stale['corporate_https']['state'], 'unverified')

    def test_replica_failure_does_not_invalidate_a_verified_local_copy(self):
        backups = self.root / 'backups'
        backups.mkdir()
        local = backups / 'pcm-manual-copy.sqlite3'
        with self.store.db() as source:
            from storage import copy_database
            copy_database(source, local)
        backup_engine.catalog_add(backups, local, 'manual', now=self.now-dt.timedelta(minutes=4))
        backup_engine.write_status(self.root / 'corporate' / 'onedrive_backup.json',
                                   dict(database_id=self.identity, ok=False, last_attempt=self.stamp,
                                        error='private path', destinations=[dict(ok=False)]))
        result = health.backup_status(self.database, self.identity, self.now)
        self.assertEqual((result['local_backup']['state'], result['local_backup']['age_seconds']), ('verified', 240))
        self.assertEqual(result['replica']['state'], 'unavailable')
        self.assertEqual(result['recovery']['state'], 'unverified')
        self.assertNotIn('private path', str(result))
        local.unlink()
        self.assertEqual(health.backup_status(self.database, self.identity, self.now)['local_backup']['state'],
                         'unverified')
