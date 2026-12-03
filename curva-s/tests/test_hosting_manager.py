import socket, threading, unittest, http.client
from unittest.mock import patch
import hosting_manager as h

class HostingTest(unittest.TestCase):
    def test_guards(self):
        with self.assertRaises(ValueError): h.Probe('10.1.1.1',8080,'10.1.1.2')
        with self.assertRaises(ValueError): h.Probe('0.0.0.0',8080,'10.1.1.2',confirmed=True)
        with self.assertRaises(ValueError): h.Probe('10.1.1.1',8080,'8.8.8.8',confirmed=True)
    def test_http_isolated_and_stop(self):
        # Loopback used only inside test, never an exposed interface.
        with socket.socket() as s: s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
        with patch.object(h,'private_ipv4',side_effect=lambda x:x): p=h.Probe('127.0.0.1',port,'127.0.0.1',confirmed=True)
        t=threading.Thread(target=p.run); t.start()
        try:
            for method,path,status in [('GET','/healthz',200),('GET','/api/session',404),('POST','/',405)]:
                c=http.client.HTTPConnection('127.0.0.1',port,timeout=3); c.request(method,path); r=c.getresponse(); self.assertEqual(r.status,status); b=r.read(); self.assertIsNone(r.getheader('Set-Cookie')); c.close()
                if status==200: self.assertEqual(b,h.BODY)
            self.assertEqual(p.hits,1)
            c=http.client.HTTPConnection('127.0.0.1',port,timeout=3,source_address=('127.0.0.2',0)); c.request('GET','/')
            with self.assertRaises((ConnectionResetError,http.client.RemoteDisconnected)): c.getresponse()
            c.close(); self.assertEqual(p.denied,1)
            with patch.object(h,'private_ipv4',side_effect=lambda x:x):
                with self.assertRaises(OSError): h.Probe('127.0.0.1',port,'127.0.0.1',confirmed=True)
        finally: p.cancel.set(); t.join(4)
        self.assertFalse(t.is_alive())
