import datetime as dt
import json
import socket
import tempfile
import unittest
from pathlib import Path
import corporate_setup as setup
import corporate_server as server
import onedrive_support as od
import server_policy as policy
import storage


def touch(path):
    """Uma alteração de dados entre cópias: desde a 12.6 a cópia de intervalo sem alteração é pulada."""
    import sqlite3 as _sqlite3
    from audit import attach as _attach
    with _sqlite3.connect(path) as _db:
        _attach(_db, 'Teste', '2026-11-26T12:00:00+00:00')
        _db.execute('UPDATE settings SET revision=revision+1')

class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.db=self.root/'data'/'oficina.sqlite3'; self.db.parent.mkdir(); storage.Store(self.db)
        self.primary=self.root/'primary'; self.secondary=self.root/'secondary'; self.primary.mkdir(); self.secondary.mkdir()
        self.c={**policy.DEFAULTS,'db':str(self.db),'replica':str(self.primary),'replica_secondary':str(self.secondary),'hourly_retention':1,'backup_retention':2}
        self.now=dt.datetime(2026,11,26,12,16,tzinfo=dt.timezone.utc)
    def test_defaults(self):
        self.assertEqual(policy.normalize({})['backup_interval_minutes'],30)
        self.assertTrue(policy.normalize({})['backup_on_stop'])
    def test_invalid(self):
        for raw in ({'backup_interval_minutes':7},{'backup_daily_time':'25:00'},{'backup_on_start':'false'},{'restart_limit':0},{'log_size_mib':True}):
            with self.assertRaises(ValueError): policy.normalize(raw)
    def test_slot(self):
        self.assertEqual(od.slot(self.now,15),'20261126-1215'); self.assertEqual(od.slot(self.now,30),'20261126-1200'); self.assertEqual(od.slot(self.now,1440),'20261126-0000')
        self.assertEqual(od.slot(self.now+dt.timedelta(minutes=14),15),'20261126-1230')
    def test_daily(self):
        local=self.now.astimezone(); c={'backup_daily_time':local.strftime('%H:%M')}
        self.assertEqual(policy.daily_date(c,self.now),local.date()); self.assertIsNone(policy.daily_date(c,self.now-dt.timedelta(minutes=1)))
    def test_port(self):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0)); p=sock.getsockname()[1]
            with self.assertRaises(OSError): policy.port_available('127.0.0.1',p)
        self.assertTrue(policy.port_available('127.0.0.1',p))
        with self.assertRaises(ValueError): policy.port_available('127.0.0.1',0)
    def test_two_destinations_and_retention(self):
        self.c['backup_interval_minutes']=15
        first=server.onedrive_backup(self.c,now=self.now)
        secondary=od.replica_folder({**self.c,'replica':str(self.secondary)})
        self.assertEqual(od.digest(first),od.digest(secondary/first.name))
        manual=server.onedrive_backup(self.c,kind='manual',now=self.now)
        for n in range(1,7): touch(self.c['db']); server.onedrive_backup(self.c,now=self.now+dt.timedelta(minutes=15*n))
        self.assertEqual(len(list(first.parent.glob('pcm-15min-*'))),4); self.assertTrue(manual.exists()); self.assertTrue((secondary/manual.name).exists())
        self.c['backup_interval_minutes']=60
        touch(self.c['db']); server.onedrive_backup(self.c,now=self.now+dt.timedelta(hours=3))
        self.assertEqual(len([x for x in first.parent.iterdir() if 'min-' in x.name]),1); self.assertTrue(manual.exists())
    def test_replica_failure(self):
        self.c['replica_secondary']=str(self.secondary/'unavailable'); self.secondary.rmdir(); self.secondary.write_text('not a folder')
        with self.assertRaises(OSError): server.onedrive_backup(self.c,now=self.now)
        status=json.loads((server.runtime(self.c)/'onedrive_backup.json').read_text()); self.assertFalse(status['ok']); self.assertTrue(status['destinations'][0]['ok']); self.assertTrue(Path(status['local_copy']).exists())
    def test_custom_daily(self):
        self.c['backup_daily_time']=self.now.astimezone().strftime('%H:%M')
        first=server.onedrive_backup(self.c,now=self.now); self.assertFalse(list(first.parent.glob('pcm-diario-*')))
        daily=server.onedrive_backup(self.c,kind='diario',now=self.now); self.assertTrue(daily.exists()); self.assertTrue(daily.name.startswith('pcm-diario-'))
    def test_new_generation_same_interval(self):
        import sqlite3,uuid
        first=server.onedrive_backup(self.c,now=self.now); h=od.digest(first)
        with sqlite3.connect(self.db) as db: db.execute('UPDATE database_identity SET value=?',(uuid.uuid4().hex,))
        second=server.onedrive_backup(self.c,now=self.now)
        self.assertNotEqual(first.parent,second.parent); self.assertEqual(h,od.digest(first)); self.assertNotEqual(h,od.digest(second))
    def test_config_roundtrip(self):
        raw=setup.defaults(self.root); raw.update(self.c,mode='iis',origin='https://pcm.example',approved_by_it=True,backup_interval_minutes='10',backup_on_stop=False)
        cfg=self.root/'corporate.json'; cfg.write_text(json.dumps(raw)); c=server.load_config(cfg)
        self.assertEqual(c['backup_interval_minutes'],10); self.assertFalse(c['backup_on_stop']); self.assertEqual(c['replica_secondary'],str(self.secondary))

if __name__=='__main__': unittest.main()
