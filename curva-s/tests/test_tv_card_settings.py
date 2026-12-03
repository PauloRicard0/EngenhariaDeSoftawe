import unittest
from layout import normalize_layout, CARD_LIMITS

class CardSettings(unittest.TestCase):
    def test_legacy_defaults(self):
        cards=normalize_layout({'tv':{'playlist':['queue']}})['tv']['cards']
        self.assertEqual(cards['limits'],CARD_LIMITS)
        self.assertTrue(all(v for f in cards['fields'].values() for v in f.values()))
    def test_independent_limits_and_fields(self):
        result=normalize_layout({'tv':{'cards':{'limits':{'webQueue':4,'tvQueue':9},'fields':{'queue':{'progress':False},'permanence':{'technicians':False}}}}})
        self.assertEqual(result['tv']['cards']['limits']['webQueue'],4)
        self.assertEqual(result['tv']['cards']['limits']['tvQueue'],9)
        self.assertFalse(result['tv']['cards']['fields']['queue']['progress'])
        self.assertFalse(result['tv']['cards']['fields']['permanence']['technicians'])
        self.assertTrue(result['tv']['cards']['fields']['permanence']['progress'])
        self.assertEqual(result,normalize_layout(result))
    def test_bad_settings(self):
        for cards in [{'limits':{'webQueue':0}},{'limits':{'tvStay':61}},{'limits':{'webStay':True}},{'limits':{'other':1}},{'fields':{'queue':{'image':'false'}}},{'fields':{'permanence':{'other':False}}},[]]:
            with self.subTest(cards=cards),self.assertRaises(ValueError):normalize_layout({'tv':{'cards':cards}})
    def test_auto_queue_and_explicit_playlist(self):
        result=normalize_layout({'tv':{'playlist':['executive','queue'],'explicitPlaylist':True,'cards':{'autoQueue':False,'limits':{'tvQueue':2}}}})
        self.assertTrue(result['tv']['explicitPlaylist'])
        self.assertFalse(result['tv']['cards']['autoQueue'])
        self.assertEqual(result['tv']['cards']['limits']['tvQueue'],2)
        self.assertEqual(result,normalize_layout(result))
        self.assertTrue(normalize_layout({})['tv']['cards']['autoQueue'])
        self.assertFalse(normalize_layout({})['tv']['explicitPlaylist'])
        with self.assertRaises(ValueError):normalize_layout({'tv':{'cards':{'autoQueue':'false'}}})
