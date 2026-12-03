"""Pausa com motivo obrigatório: da lista do impedimento, com histórico, e usado como causa de atraso."""
import unittest
from datetime import datetime

from agenda_lifecycle import suspension_reason
from app import pause_data
from freshness import delay_stages
from motor import STATES

REASONS = ['Aguardando peça ou material', 'Box ocupado', 'Outro']


class PauseData(unittest.TestCase):
    def test_pausing_requires_a_listed_reason(self):
        for payload in ({}, {'pause_reason': 'Chuva'}):
            with self.assertRaises(ValueError):
                pause_data(payload, {}, True, REASONS, '2026-11-26T10:00')

    def test_other_requires_a_detail(self):
        with self.assertRaises(ValueError):
            pause_data({'pause_reason': 'Outro'}, {}, True, REASONS, '2026-11-26T10:00')
        saved = pause_data({'pause_reason': 'outro', 'pause_note': 'Chuva forte'}, {}, True, REASONS, '2026-11-26T10:00')
        self.assertEqual((saved['pause_reason'], saved['pause_note']), ('Outro', 'Chuva forte'))

    def test_history_opens_keeps_and_closes(self):
        opened = pause_data({'pause_reason': 'Box ocupado'}, {}, True, REASONS, '2026-11-26T10:00')
        self.assertEqual(opened['pause_history'], [{'reason': 'Box ocupado', 'note': '', 'start': '2026-11-26T10:00'}])
        previous = {'paused': True, **opened}
        # Editar outra informação de uma etapa pausada não pede o motivo de novo e mantém o gravado.
        kept = pause_data({}, previous, True, REASONS, '2026-11-26T11:00')
        self.assertEqual(kept['pause_reason'], 'Box ocupado')
        closed = pause_data({}, previous, False, REASONS, '2026-11-26T14:30')
        self.assertNotIn('pause_reason', closed)
        self.assertEqual(closed['pause_history'][-1]['end'], '2026-11-26T14:30')
        self.assertNotIn('end', opened['pause_history'][-1])  # o registro anterior não é alterado

    def test_running_stage_without_pause_writes_nothing(self):
        self.assertEqual(pause_data({}, {}, False, REASONS, '2026-11-26T10:00'), {})


class Suspension(unittest.TestCase):
    def test_free_text_becomes_listed_reason_or_other(self):
        config = {'targets': {'block_reasons': REASONS}}
        listed = suspension_reason(config, 'box ocupado', {}, '2026-11-26T10:00')
        self.assertEqual((listed['pause_reason'], listed['pause_note']), ('Box ocupado', ''))
        other = suspension_reason(config, 'Chuva', {'pause_history': [{'reason': 'Box ocupado', 'start': 'x', 'end': 'y'}]}, 'z')
        self.assertEqual((other['pause_reason'], other['pause_note']), ('Outro', 'Chuva'))
        self.assertEqual(len(other['pause_history']), 2)

    def test_shared_catalogue_accepts_custom_code_in_both_pause_paths(self):
        config={'impediment_causes':[dict(code='waiting_crane',label='Aguardando guindaste'),
                                    dict(code='other',label='Outro')]}
        payload=dict(impediment_code='waiting_crane',impediment_note='Até 14h')
        simple=pause_data(payload,{},True,REASONS,'2026-11-26T10:00',config)
        agenda=suspension_reason(config,'',{},'2026-11-26T10:00',payload)
        self.assertEqual(simple,agenda)
        self.assertEqual(simple['pause_code'],'waiting_crane')
        self.assertEqual(simple['pause_history'][0]['label'],'Aguardando guindaste')


class DelayCause(unittest.TestCase):
    def test_paused_late_stage_reports_its_reason(self):
        row = dict(id='A|1', fleet='A', stage='1', end='2026-11-25T17:00', backlog=8)
        report = dict(status=STATES[1], pct=50, paused=True, pause_reason='Aguardando peça ou material')
        found = delay_stages([row], [], {'A|1': report}, {}, [], datetime(2026, 11, 26, 10))
        self.assertEqual((found[0]['cause'], found[0]['source']), ('Aguardando peça ou material', 'pausa'))


if __name__ == '__main__':
    unittest.main()
