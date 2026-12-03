import json,tempfile,unittest
from contextlib import contextmanager
from threading import Event, Thread
from unittest.mock import patch
from pathlib import Path
from urllib.request import build_opener
from test_performance import HTTP
from network_security import SecurityMonitor

class Telemetry(unittest.TestCase):
    def test_slow_history_does_not_hold_the_live_window_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            monitor=SecurityMonitor(Path(directory)/'data.sqlite3')
            slow_started,release,read_finished=Event(),Event(),Event()
            open_db=monitor.db

            @contextmanager
            def slow_db():
                slow_started.set()
                release.wait(timeout=2)
                with open_db() as db:
                    yield db

            def live_request():
                monitor.blocked('127.0.0.1')
                monitor.record('127.0.0.1','operador','GET','/api/state',304)
                read_finished.set()

            writer=Thread(target=monitor.record,args=('127.0.0.1','operador','POST','/api/actual',200))
            reader=Thread(target=live_request)
            with patch.object(monitor,'db',side_effect=slow_db):
                writer.start()
                try:
                    self.assertTrue(slow_started.wait(timeout=1))
                    reader.start()
                    self.assertTrue(read_finished.wait(timeout=.5))
                finally:
                    release.set()
                    writer.join(timeout=2)
                    if reader.ident is not None:
                        reader.join(timeout=2)
            report=monitor.report()
            self.assertEqual(report['requests_min'],2)
            self.assertEqual(len(report['history']),1)

    def test_window_history_privacy(self):
        with tempfile.TemporaryDirectory() as d:
            clock=[1000.]; m=SecurityMonitor(Path(d)/'data.sqlite3',clock=lambda:clock[0])
            m.record('192.168.1.2','admin','POST','/api/login',200,42,10)
            m.record('192.168.1.2','admin','GET','/api/state',200,0,512)
            r=m.report();self.assertEqual((r['requests_min'],r['rx_min'],r['tx_min'],r['users']),(2,42,522,1));self.assertEqual(len(r['history']),1)
            clock[0]+=301;self.assertEqual(m.report()['requests_5min'],0);self.assertEqual(len(m.report()['history']),1)
            self.assertEqual(len(SecurityMonitor(Path(d)/'data.sqlite3').report()['history']),1)
    def test_policy(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'logs';p.mkdir();(p/'security-policy.json').write_text(json.dumps({'allowed_networks':['192.168.1.0/24'],'login_block_after':10,'login_block_seconds':60}));clock=[1000.];m=SecurityMonitor(Path(d)/'data.sqlite3',clock=lambda:clock[0]);self.assertTrue(m.permits('192.168.1.8'));self.assertFalse(m.permits('192.168.2.8'));self.assertFalse(m.permits('192.168.1.8',True));
            for _ in range(10):m.record('192.168.1.8',None,'POST','/api/login',401)
            self.assertTrue(m.blocked('192.168.1.8'));clock[0]+=61;self.assertFalse(m.blocked('192.168.1.8'))
    def test_bad_policy(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'logs';p.mkdir();(p/'security-policy.json').write_text('{"allowed_networks":["bad"]}');self.assertRaises(ValueError,SecurityMonitor,Path(d)/'data.sqlite3')
class SecurityHTTP(HTTP):
    def test_security(self):
        self.assertEqual(self.call(build_opener(),'/api/security')[0],401)
        editor=self.login('editor'); self.assertEqual(self.call(editor,'/api/security')[0],403)
        admin=self.login('admin'); self.call(editor,'/api/state');self.call(build_opener(),'/api/login',{'user':'test-fake','password':'supersecret-example'})
        status,data,_=self.call(admin,'/api/security');self.assertEqual(status,200);self.assertTrue(any(x['account']=='editor' for x in data['sessions']));self.assertGreater(data['tx_min'],0);self.assertNotIn('supersecret-example',str(data));self.assertNotIn('test-fake',str(data));self.assertEqual(self.call(editor,'/api/security-revoke',{'account':'admin'})[0],403)
        self.assertEqual(self.call(admin,'/api/security-revoke',{'account':'admin'})[0],422)
        self.assertEqual(self.call(admin,'/api/security-revoke',{'account':'editor'})[1]['revoked'],1);self.assertEqual(self.call(editor,'/api/state')[0],401)
        status,data,_=self.call(admin,'/api/security-export');self.assertEqual(status,200);self.assertTrue(any(e['kind']=='session_revoked' and e['target']=='editor' for e in data['history']));self.assertNotIn('supersecret-example',str(data));self.assertEqual(self.call(editor,'/api/security-export')[0],401)
if __name__=='__main__':unittest.main()
