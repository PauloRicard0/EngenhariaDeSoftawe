import unittest
from types import SimpleNamespace
from http_transport import operational_transport_allowed

class TransportPolicy(unittest.TestCase):
    def test_production_https_and_local_diagnostics(self):
        for server in (SimpleNamespace(),SimpleNamespace(lan_http=True,environment='producao')):
            self.assertFalse(operational_transport_allowed(server,'192.168.10.20'))
            self.assertTrue(operational_transport_allowed(server,'127.0.0.1'))
            self.assertTrue(operational_transport_allowed(server,'::1'))
        self.assertTrue(operational_transport_allowed(SimpleNamespace(tls_enabled=True),'192.168.10.20'))
        self.assertTrue(operational_transport_allowed(SimpleNamespace(lan_http=True,environment='teste'),'192.168.10.20'))
        self.assertFalse(operational_transport_allowed(SimpleNamespace(public_origin='https://pcm.example'),'192.168.10.20'))

if __name__=='__main__':unittest.main()
