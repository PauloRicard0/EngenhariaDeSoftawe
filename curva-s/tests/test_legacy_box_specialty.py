import unittest
from routine_maintenance import box_specialty_matches

class LegacyBoxSpecialty(unittest.TestCase):
    def test_accent(self):
        self.assertTrue(box_specialty_matches({'kind':'Eletrica'}, 'Elétrica'))
    def test_alias(self):
        self.assertTrue(box_specialty_matches({'kind':'Borracharia'}, 'Rodante/Borracharia'))
    def test_incompatible(self):
        self.assertFalse(box_specialty_matches({'kind':'Eletrica'}, 'Mecânica'))
    def test_principal(self):
        self.assertTrue(box_specialty_matches({'kind':'Principal'}, 'Mecânica'))
