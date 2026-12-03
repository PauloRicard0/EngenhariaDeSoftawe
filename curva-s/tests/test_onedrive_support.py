import datetime as dt
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import sqlite3
import corporate_server as server
import onedrive_support as od
import storage
from support import real_clock_only


def touch(path):
    """Uma alteração de dados entre cópias: desde a 12.6 a cópia de intervalo sem alteração é pulada."""
    import sqlite3 as _sqlite3
    from audit import attach as _attach
    with _sqlite3.connect(path) as _db:
        _attach(_db, 'Teste', '2026-11-26T12:00:00+00:00')
        _db.execute('UPDATE settings SET revision=revision+1')

class OneDriveTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.cloud=self.root/'OneDrive - Empresa'; self.cloud.mkdir()
        self.src=self.cloud/'dados'/'oficina.sqlite3'; self.src.parent.mkdir(); store=storage.Store(self.src)
        store.user('teste','Senha-Longa-123','administrador')
        self.db=self.root/'local'/'oficina.sqlite3'
        self.replica=self.cloud/'PCM_Backups'; self.replica.mkdir()
        self.config=self.root/'corporate.json'
        self.now=dt.datetime(2026,11,26,12,15,tzinfo=dt.timezone.utc)
        self.c=dict(approved_by_it=True,mode='iis',origin='https://pcm.example',port=8081,db=str(self.db),replica=str(self.replica),hourly_retention=2,backup_retention=2)
    def prepare(self):
        od.prepare_local_database(self.src,self.db,stopped=True)
        self.config.write_text(json.dumps(self.c)); return server.load_config(self.config)
    def test_copy_preserves_identity_users_and_original(self):
        before=od.digest(self.src); self.prepare()
        self.assertEqual(before,od.digest(self.src))
        with storage.readonly(self.src) as a,storage.readonly(self.db) as b:
            for q in ['SELECT * FROM database_identity','SELECT * FROM users']:
                self.assertEqual(a.execute(q).fetchall(),b.execute(q).fetchall())
            self.assertEqual(b.execute('SELECT count(*) FROM session').fetchone()[0],0)
        self.assertRaises(ValueError,od.prepare_local_database,self.src,self.db,stopped=True)
    def test_refuse_unconfirmed_and_synced_destination(self):
        self.assertRaises(ValueError,od.prepare_local_database,self.src,self.db)
        self.assertRaises(ValueError,od.prepare_local_database,self.src,self.cloud/'new.sqlite3',stopped=True)
        self.assertFalse(self.db.exists())
    def test_bad_source_schema(self):
        with sqlite3.connect(self.src) as db: db.execute('PRAGMA user_version=1')
        self.assertRaises(ValueError,od.prepare_local_database,self.src,self.db,stopped=True)
        self.assertFalse(self.db.exists())
    def test_config_recognizes_cloud_and_bypasses_old_replica(self):
        c=self.prepare(); self.assertTrue(c['onedrive_enabled']); self.assertNotIn('--backup-replica',server.server_args(c))
        c['db']=str(self.src); self.config.write_text(json.dumps(c)); self.assertRaises(ValueError,server.load_config,self.config)
    def test_halfhour_and_daily_copy(self):
        c=self.prepare(); dst=server.onedrive_backup(c,now=self.now)
        self.assertEqual(dst.name,'pcm-30min-20261126-1200.sqlite3')
        self.assertEqual(od.digest(dst),od.digest(self.db.parent/'backups'/dst.name))
        self.assertTrue((dst.parent/'pcm-diario-20261126.sqlite3').exists())
        self.assertEqual(server.onedrive_backup(c,now=self.now),dst)
        self.assertEqual(len(list(dst.parent.glob('*.sqlite3'))),2)
        self.assertFalse(list(dst.parent.glob('*.tmp')))
        with storage.readonly(dst) as db: storage.verify_database(db)
    def test_failure_preserves_local_and_retries(self):
        c=self.prepare()
        with patch.object(od,'publish_snapshot',side_effect=OSError('offline')):
            with self.assertRaises(OSError): server.onedrive_backup(c,now=self.now)
        status=json.loads((server.runtime(c)/'onedrive_backup.json').read_text()); self.assertFalse(status['ok']); self.assertTrue(Path(status['local_copy']).exists())
        dst=server.onedrive_backup(c,now=self.now); self.assertTrue(dst.exists())
        self.assertTrue(json.loads((server.runtime(c)/'onedrive_backup.json').read_text())['ok'])
    def test_retention_does_not_remove_other_files(self):
        c=self.prepare(); folder=od.replica_folder(c); other=folder/'outro.sqlite3'; other.write_bytes(b'other')
        manual=server.onedrive_backup(c,kind='manual',now=self.now)
        for n in range(6): touch(c['db']); server.onedrive_backup(c,now=self.now+dt.timedelta(minutes=30*n))
        for n in range(1,4): touch(c['db']); server.onedrive_backup(c,now=self.now+dt.timedelta(days=n))
        unchanged=server.onedrive_backup(c,now=self.now+dt.timedelta(days=3,minutes=30))   # sem alteração: não grava outra
        self.assertTrue(unchanged.exists()); self.assertEqual(len(list(folder.glob('pcm-30min-*'))),4)
        self.assertEqual(len(list(folder.glob('pcm-30min-*'))),4)
        self.assertEqual(len(list(folder.glob('pcm-diario-*'))),2)
        self.assertTrue(manual.exists()); self.assertTrue(other.exists())
    def test_conflicting_existing_replica_is_not_replaced(self):
        c=self.prepare(); folder=od.replica_folder(c); dst=folder/'pcm-30min-20261126-1200.sqlite3'; dst.write_bytes(b'conflict')
        with self.assertRaises(ValueError): server.onedrive_backup(c,now=self.now)
        self.assertEqual(dst.read_bytes(),b'conflict')
    @real_clock_only()
    def test_shutdown_and_restore_via_supervisor(self):
        with socket.socket() as s: s.bind(('127.0.0.1',0)); self.c['port']=s.getsockname()[1]
        c=self.prepare()
        proc=subprocess.Popen([sys.executable,'-c','import corporate_server as c; import sys; c.supervisor(c.load_config(sys.argv[1]),sys.argv[1])',str(self.config)],cwd=server.ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            end=time.monotonic()+25
            while time.monotonic()<end:
                try:
                    if server.health(c) and list(od.replica_folder(c).glob('pcm-30min-*')): break
                except Exception: pass
                if proc.poll() is not None: self.fail('Supervisor encerrou antes da hora')
                time.sleep(.2)
            else: self.fail('Servidor/réplica não iniciou')
            server.request_stop(server.runtime_config(self.config)); self.assertEqual(proc.wait(timeout=30),0)
            dst=list(od.replica_folder(c).glob('pcm-encerramento-*')); self.assertEqual(len(dst),1)
            restored=server.restore_copy(dst[0],self.root/'restore'/'oficina.sqlite3')
            with storage.readonly(restored) as db: storage.verify_database(db)
        finally:
            if proc.poll() is None:
                try: server.request_stop(c); proc.wait(timeout=8)
                except Exception: proc.kill(); proc.wait()
    def test_runtime_configuration_independent_of_replica(self):
        c=self.prepare(); c['replica']=''; self.config.write_text(json.dumps(c)); self.assertEqual(server.runtime_config(self.config)['db'],str(self.db))
        self.assertRaises(ValueError,server.load_config,self.config)

if __name__=='__main__': unittest.main()
