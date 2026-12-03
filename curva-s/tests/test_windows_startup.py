import unittest,xml.etree.ElementTree as ET
from windows_startup import task_xml,NS
class Startup(unittest.TestCase):
    def test_task(self):
        r=ET.fromstring(task_xml('/tmp/PCM & Oficina/PCM_Server.exe',r'DOMINIO\usuario'));ns={'t':NS}
        for p,v in [('Principals/Principal/LogonType','InteractiveToken'),('Principals/Principal/RunLevel','LeastPrivilege'),('Settings/Hidden','false'),('Settings/ExecutionTimeLimit','PT0S'),('Triggers/LogonTrigger/Delay','PT30S'),('Settings/MultipleInstancesPolicy','IgnoreNew')]:
            self.assertEqual(r.find('/'.join('t:'+x for x in p.split('/')),ns).text,v)
        self.assertIn('PCM & Oficina',r.find('t:Actions/t:Exec/t:Command',ns).text)
