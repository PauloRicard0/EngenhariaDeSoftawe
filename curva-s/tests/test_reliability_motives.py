"""Saved motive mapping affects the same workshop KPIs and preserves imported source wording."""
from copy import deepcopy
import unittest

import reliability
from test_reliability_model01 import NOW, START, END, order


class MotiveClassification(unittest.TestCase):
    def test_override_recalculates_failures_mtbf_mttr_and_group_availability(self):
        rows = [order('100', '01', 'Atendimento emergencial')]
        saved = deepcopy(rows)
        options = reliability.normalize_settings({**reliability.DEFAULT_SETTINGS,
            'motive_categories': {'atendimento emergencial':'falha'}, 'target_availability':90})
        result = reliability.compute(rows, options, NOW, start=START, end=END, equipment_meta={'01':{'group':'Tratores'}})
        self.assertEqual(result['failures'], 1)
        self.assertEqual((result['mtbf'], result['mttr']), (38, 10))
        self.assertEqual(result['availability'], 79.17)
        self.assertEqual(result['groups'][0]['availability'], 79.17)
        self.assertEqual(result['target'], 90)
        self.assertEqual(result['method_id'], 'calendar_24h_explicit_events')
        self.assertEqual(result['source'], 'imported_work_orders')
        self.assertEqual(rows, saved)

    def test_accent_and_case_matching_and_conflicting_alias_rejection(self):
        options = reliability.normalize_settings({**reliability.DEFAULT_SETTINGS,
            'motive_categories': {'Correção urgente':'falha'}})
        self.assertEqual(reliability.category('CORRECAO URGENTE', options), 'falha')
        with self.assertRaisesRegex(ValueError, 'classificações diferentes'):
            reliability.normalize_settings({**options, 'motive_categories':
                {'Correção urgente':'falha', 'CORRECAO URGENTE':'preventiva'}})
        with self.assertRaises(ValueError):
            reliability.normalize_settings({**options, 'motive_categories': {'A':'inventada'}})

    def test_inventory_shows_effective_and_default_category_without_rewriting_source(self):
        rows = [order('100', '01', 'Inspeção'), order('101', '01', 'Inspeção')]
        options = {**reliability.DEFAULT_SETTINGS, 'motive_categories':{'Inspeção':'preventiva'}}
        summary = reliability.motive_summary(rows, options)
        self.assertEqual(len(summary), 1)
        self.assertEqual(summary[0]['count'], 2)
        self.assertEqual(summary[0]['category'], 'preventiva')
        self.assertTrue(summary[0]['override'])
        self.assertEqual(summary[0]['motive'], 'Inspeção')


if __name__ == '__main__':
    unittest.main()
