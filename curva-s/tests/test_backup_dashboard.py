import datetime as dt
from pathlib import Path
import tempfile
import unittest

import backup_dashboard
import backup_engine
import storage


class BackupDashboard(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.database = self.root / 'oficina.sqlite3'
        self.store = storage.Store(self.database)
        self.identity = backup_engine.snapshot_metadata(self.database)['database_id']
        self.config_path = self.root / 'config' / 'corporate.json'
        self.runtime = self.root / 'corporate'
        self.primary = self.root / 'OneDrive - PCM' / 'replicas'
        self.secondary = self.root / 'arquivamento'
        self.timezone = dt.timezone(dt.timedelta(hours=-3))
        self.now = dt.datetime(2026, 12, 2, 9, 35, tzinfo=self.timezone)
        self.stamp = self.now.astimezone(dt.timezone.utc).isoformat()
        self.config = dict(approved_by_it=True, mode='iis', db=str(self.database), replica=str(self.primary),
                           replica_secondary=str(self.secondary), backup_daily_time='18:30')

    def save(self, name, **values):
        backup_engine.write_status(self.runtime / name, dict(database_id=self.identity, **values))

    def overview(self):
        backup_engine.write_status(self.config_path, self.config)
        data, message = backup_dashboard.read_overview(self.config_path, now=self.now)
        self.assertFalse(message)
        return data

    def test_displays_catalogued_copy_current_generation_policy_and_local_window(self):
        folder = self.root / 'backups'
        folder.mkdir()
        snapshot = folder / 'pcm-manual-fixture.sqlite3'
        self.store.backup(snapshot)
        backup_engine.catalog_add(folder, snapshot, 'manual', now=self.now - dt.timedelta(minutes=5))
        self.save('restore_drill.json', stamp=self.stamp, ok=True)
        self.save('state.json', status='Online', heartbeat=self.now.timestamp(), backup_job={'running': False})
        data = self.overview()
        self.assertIn(f'Esquema {storage.SCHEMA_VERSION}', data['database'])
        self.assertEqual(data['local'].status, 'Verificado')
        self.assertIn('02/12/2026 às 09:30', data['local'].detail)
        self.assertEqual(data['drill'].status, 'Concluído')
        self.assertIn('02/12 às 10:00', data['schedule'])
        self.assertIn('96 arquivos', dict(data['policy'])['Intervalo'])
        self.assertEqual(dict(data['policy'])['Cópia diária'], '18:30 · horário do servidor')
        self.assertIn('30 recentes · 8 semanais · 12 mensais', dict(data['policy'])['Retenção das cópias diárias'])

    def test_replica_evidence_is_by_destination_and_does_not_confirm_cloud(self):
        results = [{'destination': str(self.primary), 'ok': True, 'file': str(self.primary / 'pcm-aa.sqlite3')},
                   {'destination': str(self.secondary), 'ok': True, 'file': str(self.secondary / 'pcm-bb.sqlite3')}]
        self.save('onedrive_backup.json', ok=True, last_success=self.stamp, destinations=results)
        data = self.overview()
        self.assertEqual([item.status for item in data['replicas']], ['Sincronização a conferir', 'Arquivo gravado'])
        self.assertIn('09:35', data['replicas'][0].detail)
        self.assertIn('OneDrive', data['replica_note'])
        # A filesystem check or cloud probe would find no remote file in this fixture.
        self.assertFalse(self.primary.exists())
        results[1] = {'destination': str(self.secondary), 'ok': False, 'error': 'Falha de gravação'}
        self.save('onedrive_backup.json', ok=False, last_attempt=self.stamp, last_success=self.stamp, destinations=results)
        data = self.overview()
        self.assertEqual([item.status for item in data['replicas']], ['Sincronização a conferir', 'Falha registrada'])
        self.assertNotIn('09:35', data['replicas'][0].detail)
        self.assertIn('Falha da rotina em', data['replica_note'])

        self.config['replica'] = str(self.root / 'destino novo')
        data = self.overview()
        self.assertEqual(data['replicas'][0].status, 'Sem confirmação')

    def test_ignores_old_generation_and_differentiates_jobs_from_estimates(self):
        backup_engine.write_status(self.runtime / 'restore_drill.json', dict(database_id='0'*32, stamp=self.stamp, ok=True))
        backup_engine.write_status(self.runtime / 'state.json', dict(database_id='0'*32, status='Online',
                                                                    heartbeat=self.now.timestamp()))
        data = self.overview()
        self.assertEqual(data['drill'].status, 'Sem registro')
        self.assertIn('sem sinal', data['schedule'])
        self.save('state.json', status='Online', heartbeat=self.now.timestamp()-120)
        self.assertIn('sem sinal recente', self.overview()['schedule'])
        self.save('state.json', status='Parado', heartbeat=self.now.timestamp())
        self.assertIn('Servidor parado', self.overview()['schedule'])
        self.save('state.json', status='Backup final', heartbeat=self.now.timestamp(),
                  backup_job={'running': True, 'kind': 'encerramento'})
        self.assertEqual(self.overview()['schedule'], 'Cópia de encerramento em andamento.')
        self.save('state.json', status='Verificar', heartbeat=self.now.timestamp(), backup_result={'ok': False})
        self.assertIn('Última rotina com falha', self.overview()['schedule'])

    def test_missing_configuration_and_unscheduled_daily_snapshot(self):
        unavailable, message = backup_dashboard.read_overview(self.config_path, now=self.now)
        self.assertIsNone(unavailable)
        self.assertIn('Gerenciar banco e instalação', message)
        self.config.pop('backup_daily_time')
        self.config.pop('replica_secondary')
        data = self.overview()
        self.assertEqual(dict(data['policy'])['Cópia diária'], 'Primeira cópia replicada do dia UTC')
        self.assertEqual(len(data['replicas']), 1)
