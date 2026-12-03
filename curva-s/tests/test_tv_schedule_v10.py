import unittest
from layout import _tv_schedule,normalize_layout
class Schedule(unittest.TestCase):
 def test_valid(self):
  s=[{'start':'22:00','end':'02:00','screen':'queue'}];self.assertEqual(_tv_schedule(s,['queue']),s)
  profile={'playlist':['queue'],'schedule':s};self.assertEqual(normalize_layout({'tv':{'profiles':{'tv':profile}}})['tv']['profiles']['tv']['schedule'],s)
 def test_overlapping(self):
  with self.assertRaises(ValueError):_tv_schedule([{'start':'22:00','end':'02:00','screen':'queue'},{'start':'01:00','end':'03:00','screen':'queue'}],['queue'])
 def test_invalid(self):
  for row in [{'start':'25:00','end':'03:00','screen':'queue'},{'start':'08:00','end':'08:00','screen':'queue'},{'start':'07:00','end':'08:00','screen':'forbidden'}]:
   with self.assertRaises(ValueError):_tv_schedule([row],['queue'])
