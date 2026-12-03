import unittest
import layout
import page_content

class Presentation(unittest.TestCase):
    def test_roundtrip(self):
        config={'geral':{'executive':{'occupancy_state':{'title':'  Ocupação  ','size':'full','order':2}}}}
        result=layout.normalize_layout({'block_presentation':config})['block_presentation']
        self.assertEqual(result['geral']['executive']['occupancy_state'],{'title':'Ocupação','size':'full','order':2})
        self.assertEqual(layout.normalize_layout(None), layout.DEFAULT_LAYOUT)
    def test_invalid(self):
        for props in ({'order':True},{'order':101},{'size':'arbitrary'},{'title':'x'*101},{'unknown':0}):
            with self.subTest(props=props), self.assertRaises(ValueError):
                page_content.normalize_presentation({'geral':{'curve':{'graph':props}}})
        with self.assertRaises(ValueError):
            page_content.normalize_presentation({'geral':{'curve':{'nonexistent':{'order':0}}}})
