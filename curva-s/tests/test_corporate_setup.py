import tempfile, unittest, json, os
from pathlib import Path
from unittest.mock import patch
import corporate_setup as setup
import corporate_server as server
import storage

class SetupTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.db=self.root/'dados'/'oficina.sqlite3'; self.db.parent.mkdir(); storage.Store(self.db)
        (self.root/'replica').mkdir(); self.c=setup.defaults(self.root); self.c.update(mode='iis',origin='https://pcm.example',approved_by_it=True,replica='replica',port=0)
        import socket
        with socket.socket() as s: s.bind(('127.0.0.1',0)); self.c['port']=s.getsockname()[1]
    def rows(self): return {n:(s,m) for n,s,m in setup.diagnostics(self.c,self.root)}
    def test_relative_config_independent_of_cwd(self):
        p=self.root/'corporate.json'; p.write_text(json.dumps(self.c)); c=server.load_config(p); self.assertEqual(c['db'],str(self.db)); self.assertEqual(c['bind'],'127.0.0.1'); self.assertEqual(c['replica'],str(self.root/'replica'))
    def test_diagnose_no_db_changes(self):
        before=server.sha256(self.db); rows=self.rows(); self.assertFalse(any(s=='ERRO' for s,m in rows.values()),rows); self.assertEqual(before,server.sha256(self.db)); self.assertFalse(list((self.root/'replica').iterdir()))
    def test_no_approval(self):
        self.c['approved_by_it']=False; self.assertEqual(self.rows()['Autorização da TI'][0],'ERRO')
    def test_missing_db(self):
        self.c['db']='missing.sqlite3'; self.assertEqual(self.rows()['Banco de dados'][0],'ERRO'); self.assertFalse((self.root/'missing.sqlite3').exists())
    def test_bad_replica(self):
        self.c['replica']='dados/backups'; (self.root/'dados'/'backups').mkdir(); self.assertEqual(self.rows()['Réplica de backup'][0],'ERRO')
    def test_sync_path(self):
        self.assertTrue(setup.synced_path(self.root/'OneDrive - Empresa'/'dados'/'a.sqlite3'))
        with patch.dict(os.environ,{'OneDriveCommercial':str(self.root)}):
            self.assertEqual(self.rows()['Banco de dados'][0],'ERRO')
    def test_direct_missing_tls(self):
        self.c.update(mode='direct',bind='192.0.2.5',origin='https://pcm.example:'+str(self.c['port'])); self.assertEqual(self.rows()['Certificado'][0],'ERRO')
    def test_invalid_port(self):
        self.c['port']='invalid'; self.assertEqual(self.rows()['Configuração e URL'][0],'ERRO')
    def test_busy_port(self):
        import socket
        with socket.socket() as s:
            s.bind(('127.0.0.1',0)); self.c['port']=s.getsockname()[1]; self.assertEqual(self.rows()['Rede e porta'][0],'ERRO')
    def test_incorrect_schema(self):
        import sqlite3
        with sqlite3.connect(self.db) as db: db.execute('PRAGMA user_version=1')
        self.assertEqual(self.rows()['Banco de dados'][0],'ERRO')
