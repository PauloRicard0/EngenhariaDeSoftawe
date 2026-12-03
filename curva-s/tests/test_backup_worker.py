"""Backup I/O remains bounded and does not monopolize the supervisor loop."""
import datetime as dt
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import backup_engine
from backup_worker import BackupWorker
import corporate_server
import storage
from support import real_clock_only


class BackupWorkerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);(self.root/'dados').mkdir()
        self.store=storage.Store(self.root/'dados'/'oficina.sqlite3')
        self.config=dict(db=str(self.store.path),replica=str(self.root/'replica'),
                         backup_interval_minutes=30,hourly_retention=48,backup_retention=30)
        self.folder=corporate_server.runtime(self.config)

    def finish(self,worker,limit=8):
        end=time.monotonic()+limit
        while time.monotonic()<end:
            result=worker.poll()
            if result is not None:return result
            time.sleep(.02)
        self.fail('Processo de cópia não finalizou dentro do limite do ensaio.')

    @real_clock_only()
    def test_background_copy_completes_and_cleans_job_files(self):
        worker=BackupWorker(self.folder,timeout=5)
        self.assertTrue(worker.start(self.config,kind='manual'))
        self.assertFalse(worker.start(self.config),'Um segundo trabalho não pode sobrepor o atual.')
        result=self.finish(worker)
        self.assertTrue(result['ok'],result)
        self.assertFalse(worker.running)
        self.assertEqual(backup_engine.snapshot_metadata(result['file']),backup_engine.snapshot_metadata(self.store.path))
        self.assertFalse(list(self.folder.glob('backup-job-*.json')))

    @real_clock_only()
    def test_stalled_destination_can_be_reaped_without_losing_completed_copy(self):
        good=corporate_server.onedrive_backup(self.config,kind='manual')
        digest=corporate_server.sha256(good)
        worker=BackupWorker(self.folder,timeout=.15)
        spawn=subprocess.Popen
        def stalled(_command,**kwargs):
            return spawn([sys.executable,'-c','import time; time.sleep(15)'],**kwargs)
        with patch('backup_worker.subprocess.Popen',side_effect=stalled):
            began=time.monotonic();self.assertTrue(worker.start(self.config))
        process=worker.process
        self.addCleanup(lambda: process.kill() if process.poll() is None else None)
        self.assertLess(time.monotonic()-began,2,'Iniciar cópia não pode esperar o destino remoto.')
        self.assertTrue(worker.state()['running'])
        result=self.finish(worker)
        self.assertFalse(result['ok'])
        self.assertIsNotNone(process.poll())
        self.assertFalse(worker.running)
        self.assertEqual(corporate_server.sha256(good),digest)
        status=json.loads((self.folder/'onedrive_backup.json').read_text(encoding='utf-8'))
        self.assertFalse(status['ok'])
        self.assertEqual(status['file'],str(good))
        self.assertEqual(status['database_id'],backup_engine.snapshot_metadata(self.store.path)['database_id'])
        self.assertFalse(list(self.folder.glob('backup-job-*.json')))


class BackupStatusTests(unittest.TestCase):
    def test_status_captions_do_not_approve_another_generation(self):
        from server_dashboard import backup_caption,drill_caption
        record=dict(ok=True,database_id='1'*32,file='/tmp/copy.sqlite3',stamp='2026-12-02T12:00:00+00:00')
        self.assertEqual(backup_caption(record,'/tmp','2'*32),'Base atual · cópia pendente')
        self.assertEqual(drill_caption(record,'2'*32),'Base atual ainda não ensaiada')
        self.assertIn('Validado',drill_caption(record,'1'*32))

    def test_preflight_rejects_success_from_previous_generation(self):
        import preflight
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);path=root/'oficina.sqlite3';store=storage.Store(path)
            store.user('admin','Senha-comprida-123','administrador')
            replica=root/'replica';replica.mkdir()
            config=root/'corporate.json'
            config.write_text(json.dumps(dict(approved_by_it=True,db=str(path),replica=str(replica),mode='iis',origin='https://pcm.office.test',port=8099)))
            now=dt.datetime.now(dt.timezone.utc)
            status=dict(ok=True,database_id='0'*32,stamp=now.isoformat(),last_success=now.isoformat(),file=str(replica/'copy.sqlite3'))
            folder=root/'corporate';folder.mkdir()
            for name in ('onedrive_backup.json','restore_drill.json'):
                (folder/name).write_text(json.dumps(status))
            checks=preflight.run(config,now=now,port_probe=lambda *_:True)
            relevant={c['label']:c for c in checks if c['label'] in ('Última cópia de segurança','Ensaio de restauração')}
            self.assertEqual(len(relevant),2)
            self.assertTrue(all(c['state']=='warn' for c in relevant.values()))


if __name__=='__main__':unittest.main()
