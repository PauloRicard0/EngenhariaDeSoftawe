import json, os, sys, tempfile, unittest, xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
import windows_startup as w
import startup_runner as runner
import onedrive_support as od
import pcm_install as p
import corporate_server as s
import storage

ROOT=Path(__file__).resolve().parents[1]

class ScheduledStartup(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name); self.home=self.base/'Perfil da instalação & dados'; self.cfg=self.home/'config'/'corporate.json'; self.cfg.parent.mkdir(parents=True)
        self.db=self.home/'dados-versoes'/'operacional.sqlite3'; self.db.parent.mkdir(); storage.Store(self.db)
        self.conf=dict(approved_by_it=True,mode='iis',origin='https://pcm.intra.example',port=8081,db=str(self.db),replica=str(self.home/'replicas'))
        self.cfg.write_text(json.dumps(self.conf))
    def test_boot_xml(self):
        xml=w.task_definition(ROOT,self.home,r'MAITY\pcm',mode='boot',delay=60,restarts=5)
        t=w.parse_task(xml); self.assertEqual(t['logon_type'],'Password'); self.assertEqual(t['mode'],'boot'); self.assertEqual(t['delay'],'PT60S'); self.assertEqual(t['restarts'],'5')
        self.assertIn(str(self.home),t['arguments']); self.assertIn('--local-contingency',t['arguments']); self.assertIn(str(self.home/'startup'/'startup_runner.py'),t['arguments']); self.assertNotIn('PCM_Server.exe',t['command']); self.assertIn('--root',t['arguments'])
        r=ET.fromstring(xml); self.assertEqual(r.findtext(f'.//{{{w.NS}}}RunLevel'),'LeastPrivilege'); self.assertEqual(r.findtext(f'.//{{{w.NS}}}WorkingDirectory'),str(self.home/'startup')); self.assertIsNone(r.find(f'.//{{{w.NS}}}LogonTrigger'))
    def test_login_xml(self):
        t=w.parse_task(w.task_definition(ROOT,self.home,r'MAITY\pcm',mode='login',delay=0,restarts=0,fallback=False)); self.assertEqual(t['mode'],'login'); self.assertEqual(t['logon_type'],'InteractiveToken'); self.assertEqual(t['delay'],'PT0S'); self.assertEqual(t['restarts'],'0'); self.assertNotIn('--local-contingency',t['arguments'])
    def test_discovery_requires_exact_managed_runner_and_home(self):
        python=self.base/'python.exe'; python.touch()
        task=w.parse_task(w.task_definition(ROOT,self.home,'pcm',python=python))
        registered=self.home/'startup'/'startup_runner.py'
        registered.parent.mkdir()
        registered.touch()
        args=['-B',str(registered),'--home',str(self.home),'--root',str(ROOT),'--local-contingency']
        self.assertEqual(w.config_from_task(task,args),self.cfg)
        self.assertEqual(w.config_from_task(task,args[:-1]),self.cfg)
        self.assertIsNone(w.config_from_task(task,[*args,'--other']))
        self.assertIsNone(w.config_from_task({**task,'command':str(self.base/'powershell.exe')},args))
        self.assertIsNone(w.config_from_task(task,[*args[:3],str(self.base),*args[4:]]))
        self.assertIsNone(w.config_from_task(task,[*args[:4],'--fake',*args[5:]]))
        registered.unlink()
        self.assertIsNone(w.config_from_task(task,args))
    def test_invalid_arguments(self):
        for kwargs in [dict(mode='service'),dict(delay=-1),dict(restarts=6)]:
            with self.assertRaises(ValueError): w.task_xml(sys.executable,'u',**kwargs)
        for user in ('','SYSTEM','NT AUTHORITY\\SYSTEM','S-1-5-18','abc\n123'):
            with self.assertRaises(ValueError): w.task_xml(sys.executable,user)
    def test_explicit_home_different_profile(self):
        other=self.base/'other-user'
        with patch.dict(os.environ,{'LOCALAPPDATA':str(other),'PCM_DATA_HOME':str(self.home)}):
            self.assertEqual(p.config_path(),self.cfg); self.assertEqual(s.runtime_config(self.cfg)['db'],str(self.db)); self.assertFalse(other.exists())
    def test_missing_home_fails_closed(self):
        with patch.dict(os.environ,{'PCM_DATA_HOME':str(self.base/'missing')}):
            with self.assertRaises(ValueError): od.local_database_default()
        with self.assertRaises(ValueError): runner.target_installation(self.base/'missing',ROOT)
    def test_pending_blocks(self):
        pending=self.home/'atualizacoes'/'pendente.json'; pending.parent.mkdir(); pending.write_text('{}')
        with self.assertRaisesRegex(ValueError,'pendente'): runner.target_installation(self.home,ROOT)
    def test_active_pointer(self):
        updates=self.home/'atualizacoes'; updates.mkdir(); (updates/'ativa.json').write_text(json.dumps({'root':str(ROOT)}))
        self.assertEqual(runner.target_installation(self.home,self.base/'old')[2],ROOT)
        (updates/'ativa.json').write_text(json.dumps({'root':str(self.base/'missing')}))
        with self.assertRaises(ValueError): runner.target_installation(self.home,ROOT)
    def test_replica_failure_local_contingency(self):
        blocked=self.base/'not-folder'; blocked.write_text('x'); self.conf['replica']=str(blocked/'replica'); self.cfg.write_text(json.dumps(self.conf)); before=self.cfg.read_bytes()
        with patch.dict(os.environ,{'PCM_DATA_HOME':str(self.home)}):
            with self.assertRaises(OSError): s.load_config(self.cfg)
            conf=s.load_config(self.cfg,allow_replica_unavailable=True); self.assertEqual(conf['replica'],self.conf['replica'])
            with self.assertRaises(OSError): s.onedrive_backup(conf,kind='manual')
            record=json.loads((self.db.parent/'corporate'/'onedrive_backup.json').read_text()); self.assertFalse(record['ok']); self.assertTrue(Path(record['local_copy']).is_file())
        self.assertEqual(self.cfg.read_bytes(),before)
    def test_contingency_does_not_allow_invalid_replica(self):
        self.conf['replica']=str(self.db.parent/'invalid'); self.cfg.write_text(json.dumps(self.conf))
        with self.assertRaises(ValueError): s.load_config(self.cfg,allow_replica_unavailable=True)
    def test_no_overwrite_existing_task(self):
        existing=w.parse_task(w.task_definition(ROOT,self.home,'user',mode='boot'))
        with patch.object(w,'_system',return_value=self.base),patch.object(w,'query',return_value=existing),patch.object(w,'register') as register:
            self.assertIn('preservada',w.manage('enable',ROOT)); register.assert_not_called()
    def test_missing_task_not_access_denied(self):
        with patch.object(w,'_system',return_value=self.base),patch.object(w,'query',side_effect=ValueError('denied')),patch.object(w,'_cmd',return_value=b'PRESENT'),patch.object(w,'register') as register:
            with self.assertRaises(ValueError): w.manage('enable',ROOT)
            register.assert_not_called()
    def test_native_password_prompt_no_secret(self):
        expected=w.parse_task(w.task_definition(ROOT,self.home,r'MAITY\pcm',mode='boot'))
        with patch.object(w,'preflight',return_value=(self.home,self.conf)),patch.object(w,'_system',return_value=self.base),patch.object(w,'query',return_value=expected),patch.object(w.subprocess,'CREATE_NEW_CONSOLE',16,create=True),patch.object(w.subprocess,'run') as call:
            call.return_value.returncode=0
            self.assertIn('registrada',w.register(ROOT,r'MAITY\pcm','boot',60,3,True)); args=call.call_args.args[0]; self.assertEqual(args[-2:],['/RP','*']); self.assertNotIn('stdout',call.call_args.kwargs); self.assertTrue((self.home/'startup'/'startup_runner.py').is_file())
