import json, tempfile, unittest, zipfile, socket, subprocess, sys, time
from pathlib import Path
import corporate_server as c
import storage
from support import real_clock_only

class CorporateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.root=Path(self.tmp.name)
        self.db=self.root/'dados'/'oficina.sqlite3'; self.db.parent.mkdir(); storage.Store(self.db)
        self.conf={'approved_by_it':True,'mode':'iis','origin':'https://pcm.example','port':8081,'db':str(self.db),'replica':str(self.root/'replica'),'hourly_retention':2,'backup_retention':3}
        self.config=self.root/'corporate.json'; self.config.write_text(json.dumps(self.conf))
    def test_configuration_and_backup(self):
        conf=c.load_config(self.config); before=c.sha256(self.db); target=c.backup(conf); self.assertTrue(target.is_file()); self.assertEqual(before,c.sha256(self.db)); self.assertIn(target.name,[e['file'] for e in __import__('backup_engine').catalog(target.parent)]); restored=c.restore_copy(target,self.root/'restore'/'new.sqlite3'); self.assertTrue(restored.is_file()); self.assertRaises(ValueError,c.restore_copy,target,restored)
    def test_no_approval(self):
        self.conf['approved_by_it']=False; self.config.write_text(json.dumps(self.conf)); self.assertRaises(ValueError,c.load_config,self.config)
    def test_missing_database_not_created(self):
        path=self.root/'missing.sqlite3'; self.conf['db']=str(path); self.config.write_text(json.dumps(self.conf)); self.assertRaises(ValueError,c.load_config,self.config); self.assertFalse(path.exists())
    def test_lock(self):
        path=self.root/'lock';
        with c.exclusive(path):
            with self.assertRaises(OSError):
                with c.exclusive(path): pass
    def test_stage_and_hash(self):
        archive=self.root/'new.zip'
        with zipfile.ZipFile(archive,'w') as z:
            z.writestr('curva-s/app.py','a'); z.writestr('curva-s/storage.py','b')
        dest=self.root/'stage'; self.assertRaises(ValueError,c.stage_update,self.conf,archive,'0'*64,dest); self.assertFalse(dest.exists()); c.stage_update(self.conf,archive,c.sha256(archive),dest); self.assertTrue((dest/'curva-s/app.py').is_file())
    def test_bad_archives(self):
        for entry in ('curva-s/../bad','curva-s/dados/oficina.sqlite3','curva-s/a:stream','curva-s/CON.txt','curva-s/..\\x'):
            with self.subTest(entry=entry):
                archive=self.root/'bad.zip'
                with zipfile.ZipFile(archive,'w') as z: z.writestr(entry,'bad')
                self.assertRaises(ValueError,c.stage_update,self.conf,archive,c.sha256(archive),self.root/'stage')
    @real_clock_only()
    def test_supervisor_http_stop(self):
        with socket.socket() as s: s.bind(('127.0.0.1',0)); self.conf['port']=s.getsockname()[1]
        # Reserve a port without a listening IIS proxy. The Python backend runs on its own port.
        unavailable_proxy=socket.socket(); unavailable_proxy.bind(('127.0.0.1',0))
        self.addCleanup(unavailable_proxy.close)
        self.conf['origin']=f'https://127.0.0.1:{unavailable_proxy.getsockname()[1]}'
        self.config.write_text(json.dumps(self.conf)); conf=c.load_config(self.config)
        proc=subprocess.Popen([sys.executable,'-c','import corporate_server as c; import sys; c.supervisor(c.load_config(sys.argv[1]),sys.argv[1])',str(self.config)],cwd=c.ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            state_file=c.runtime(conf)/'state.json'; child_pid=None
            end=time.monotonic()+25
            while time.monotonic()<end:
                try:
                    state=json.loads(state_file.read_text())
                except (OSError,ValueError):
                    state={}
                if c.health(conf) and state.get('status')=='Online':
                    child_pid=child_pid or state['child_pid']
                    self.assertEqual(state['child_pid'],child_pid)
                    if state.get('corporate_https',{}).get('state')=='unavailable':break
                if proc.poll() is not None: self.fail('Supervisor saiu antes da hora')
                time.sleep(.3)
            else: self.fail('A falha do HTTPS corporativo não foi observada com o backend ativo')
            self.assertEqual(state['restarts'],0)
            self.assertTrue(c.health(conf))
            self.assertIn('HTTPS corporativo:',(c.runtime(conf)/'supervisor.log').read_text(encoding='utf-8'))
            c.request_stop(conf); self.assertEqual(proc.wait(timeout=30),0)
            self.assertEqual(json.loads((c.runtime(conf)/'state.json').read_text())['status'],'Parado')
            import onedrive_support as od
            folder=od.replica_folder(conf)
            self.assertTrue(list(folder.glob('pcm-encerramento-*')))
            self.assertTrue(list(folder.glob('pcm-30min-*')))
        finally:
            if proc.poll() is None:
                try: c.request_stop(conf); proc.wait(timeout=8)
                except Exception: proc.kill(); proc.wait()
if __name__=='__main__': unittest.main()
