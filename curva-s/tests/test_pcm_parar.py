import json, os, socket, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from unittest.mock import patch
import corporate_server as s
import pcm_install as p
import pcm_parar as stop
import storage
import backup_engine
import onedrive_support
from support import real_clock_only

class StopTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        env=patch.dict(os.environ,{'LOCALAPPDATA':str(self.root)}); env.start(); self.addCleanup(env.stop)
        self.cfg=p.config_path(); self.cfg.parent.mkdir(parents=True)
        self.db=self.cfg.parent.parent/'dados'/'oficina.sqlite3'; self.db.parent.mkdir(); storage.Store(self.db)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
        self.c=dict(approved_by_it=True,mode='iis',origin='https://pcm.example',bind='127.0.0.1',port=port,db=str(self.db),replica=str(self.root/'replica'),hourly_retention=2,backup_retention=3)
        self.cfg.write_text(json.dumps(self.c))
    def test_no_config(self):
        self.cfg.unlink()
        with self.assertRaisesRegex(ValueError,'não encontrada'): stop.configuration()
    def test_already_stopped(self):
        before=s.sha256(self.db)
        copy=stop.stop_and_backup(stop.configuration(),lambda _:None)
        self.assertTrue(copy.is_file()); self.assertEqual(before,s.sha256(self.db))
    def test_other_service(self):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',self.c['port'])); sock.listen()
            with self.assertRaisesRegex(ValueError,'Porta não confirmada'): stop.stop_and_backup(stop.configuration(),lambda _:None)
            with socket.create_connection(('127.0.0.1',self.c['port']),timeout=1): pass
        self.assertFalse((self.db.parent/'backups').exists())

    def test_stop_reports_backup_progress_and_keeps_a_finite_deadline(self):
        folder=s.runtime(self.c)
        (folder/'state.json').write_text(json.dumps(dict(status='Backup final',heartbeat=time.time(),
            backup_job=dict(running=True,elapsed_seconds=15,timeout_seconds=180))))
        messages=[]
        with patch.object(p,'locked_db',return_value=True),patch.object(s,'request_stop') as request, \
             patch.object(p.time,'monotonic',side_effect=[0,0,0,1.2]),patch.object(p.time,'sleep'):
            with self.assertRaisesRegex(ValueError,'Nenhum processo foi forçado'):
                p.stop_if_running(self.c,timeout=1,report=messages.append)
        request.assert_called_once_with(self.c)
        self.assertTrue(any('Backup final' in line and '15 / 180 s' in line for line in messages),messages)

    def test_default_wait_allows_a_slow_but_bounded_backup(self):
        with patch.object(p,'locked_db',side_effect=[True,True,False]),patch.object(s,'request_stop'), \
             patch.object(p.time,'monotonic',side_effect=[0,150]),patch.object(p.time,'sleep'):
            p.stop_if_running(self.c)

    def test_reuses_current_generation_shutdown_snapshot_in_subfolder(self):
        import datetime as dt
        onedrive_support.make_local_snapshot(self.c)
        with storage.Store(self.db).db(True) as db:
            db.execute('UPDATE database_identity SET value=lower(hex(randomblob(16))) WHERE id=1')
        candidate=onedrive_support.make_local_snapshot(self.c,kind='encerramento')
        self.assertNotEqual(candidate.parent,self.db.parent/'backups')
        now=dt.datetime.now(dt.timezone.utc)
        current=backup_engine.snapshot_metadata(self.db)
        folder=s.runtime(self.c)
        (folder/'state.json').write_text(json.dumps(dict(status='Parado')))
        (folder/'onedrive_backup.json').write_text(json.dumps(dict(ok=True,kind='encerramento',
            database_id=current['database_id'],local_copy=str(candidate),last_success=(now+dt.timedelta(seconds=1)).isoformat())))
        with patch.object(p,'locked_db',return_value=True),patch.object(p,'stop_if_running'),patch.object(s,'backup',wraps=s.backup) as copy:
            returned=stop.stop_and_backup(self.c,lambda _:None)
        self.assertEqual(returned,candidate)
        copy.assert_not_called()

    def test_old_generation_is_not_reported_as_current_cloud_backup(self):
        folder=s.runtime(self.c)
        (folder/'onedrive_backup.json').write_text(json.dumps(dict(ok=True,database_id='0'*32,last_success='2026-12-02T12:00:00+00:00')))
        messages=[]
        with patch('corporate_setup.synced_path',return_value=True):
            returned=stop.stop_and_backup(self.c,messages.append)
        self.assertTrue(returned.is_file())
        self.assertTrue(any('geração atual ainda não confirmada' in line for line in messages),messages)
    @real_clock_only()
    def test_live_supervisor(self):
        proc=subprocess.Popen([sys.executable,'-c','import corporate_server as s,sys; s.supervisor(s.load_config(sys.argv[1]),sys.argv[1])',str(self.cfg)],cwd=s.ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            deadline=time.monotonic()+25
            while time.monotonic()<deadline:
                if proc.poll() is not None: self.fail('Supervisor saiu antes da partida')
                if s.health(self.c): break
                time.sleep(.2)
            else: self.fail('Servidor não iniciou')
            backup=stop.stop_and_backup(stop.configuration(),lambda _:None,timeout=30)
            self.assertEqual(proc.wait(timeout=10),0)
            self.assertEqual(json.loads((s.runtime(self.c)/'state.json').read_text())['status'],'Parado')
            self.assertTrue(backup.is_file()); self.assertTrue(stop.port_status(self.c)[0]); self.assertFalse(p.locked_db(self.db))
        finally:
            if proc.poll() is None:
                try: s.request_stop(self.c); proc.wait(timeout=10)
                except Exception: proc.kill(); proc.wait()

if __name__=='__main__': unittest.main()
