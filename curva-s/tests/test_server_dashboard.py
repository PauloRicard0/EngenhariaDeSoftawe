import unittest,tempfile
from pathlib import Path
from server_dashboard import elapsed,log_tail,backup_caption
class Dashboard(unittest.TestCase):
 def test_elapsed(self):
  self.assertEqual(elapsed(3660),'01h 01min');self.assertEqual(elapsed(-1),'00h 00min')
 def test_filter(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'supervisor.log';p.write_text('INFO started\nWARNING wait\nERROR rede\nERROR porta\n',encoding='utf-8')
   self.assertEqual(log_tail(p,level='Erros',query='rede'),'ERROR rede');self.assertEqual(log_tail(p,level='Alertas'),'WARNING wait');self.assertEqual(log_tail(p,limit=1),'ERROR porta')
 def test_replica(self):
  self.assertEqual(backup_caption({},'/tmp'),'Sem réplica confirmada');self.assertEqual(backup_caption({'file':'/tmp/other/db'},'/tmp/dest'),'Destino alterado')

 def test_start_displays_both_paths(self):
  from server_dashboard import start_confirmation_text
  msg=start_confirmation_text({'db':'/tmp/operacional.db','replica':'/tmp/backup-novo','origin':'http://localhost'})
  self.assertIn('/tmp/operacional.db',msg);self.assertIn('/tmp/backup-novo',msg)

 def test_compact_line(self):
  from server_dashboard import compact_line
  path='Banco configurado: C:/'+('pasta longa/'*30)+'oficina.sqlite3'
  short=compact_line(path,52)
  self.assertEqual(len(short),52);self.assertTrue(short.startswith('Banco configurado:'));self.assertTrue(short.endswith('oficina.sqlite3'));self.assertIn('…',short)
  self.assertEqual(compact_line('Texto curto',52),'Texto curto')
