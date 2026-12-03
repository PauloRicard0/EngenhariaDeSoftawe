"""Causas do não cumprimento da programação semanal: apuradas do que foi registrado, ou classificadas pelo planejador."""
import json
import sqlite3
import unittest

import agenda_adherence as adherence

REASONS = ['Aguardando peça ou material', 'Box ocupado', 'Outro']


class CauseOf(unittest.TestCase):
    def cause(self, item=None, report=None, stage=None, manual=None):
        return adherence.cause_of(item or {}, report or {}, stage, manual, REASONS)

    def test_manual_classification_wins(self):
        found = self.cause({'changes': 2}, {'block_kind': 'Box ocupado'}, None,
                           {'motivo': 'Aguardando peça ou material', 'detalhe': 'válvula', 'autor': 'ana'})
        self.assertEqual((found['cause'], found['note'], found['source']), ('Aguardando peça ou material', 'válvula', 'classificada'))

    def test_cancel_reason_then_impediment(self):
        self.assertEqual(self.cause(stage={'cancel_reason': 'Box ocupado'})['source'], 'cancelamento')
        found = self.cause(stage={'impediment_history': [{'reason': 'Falta de guindaste'}]})
        self.assertEqual((found['cause'], found['note'], found['source']), ('Outro', 'Falta de guindaste', 'impedimento'))
        self.assertEqual(self.cause(report={'block_kind': 'Box ocupado'})['cause'], 'Box ocupado')

    def test_rescheduled_without_reason_and_nothing(self):
        self.assertEqual(self.cause({'changes': 1})['cause'], adherence.RESCHEDULED)
        self.assertEqual(self.cause()['cause'], adherence.NO_CAUSE)
        self.assertEqual(self.cause()['source'], 'nenhuma')


class Classified(unittest.TestCase):
    def test_latest_classification_per_item(self):
        db = sqlite3.connect(':memory:'); db.row_factory = sqlite3.Row; self.addCleanup(db.close)
        db.execute('CREATE TABLE audit_event(id INTEGER PRIMARY KEY, entity TEXT, record_key TEXT, after_data TEXT)')
        for key, value in (('a', {'motivo': 'Box ocupado'}), ('a', {'motivo': 'Outro', 'detalhe': 'chuva'}), ('b', None)):
            db.execute('INSERT INTO audit_event(entity,record_key,after_data) VALUES(?,?,?)',
                       (adherence.CAUSE_ENTITY, key, json.dumps(value) if value else None))
        self.assertEqual(adherence.classified(db), {'a': {'motivo': 'Outro', 'detalhe': 'chuva'}})


if __name__ == '__main__':
    unittest.main()


class EndToEnd(unittest.TestCase):
    """Ordem corretiva real: cancelada com motivo, depois reclassificada pelo planejador."""
    def setUp(self):
        from test_routine_maintenance import Routine
        self.f = Routine(); self.f.setUp(); self.addCleanup(self.f.doCleanups)

    def history(self):
        with self.f.store.db() as db:
            return {r['id']: r for r in adherence.history(db, self.f.config, {}, None)}

    def test_cancel_reason_feeds_cause_and_planner_can_reclassify(self):
        import routine_api
        f = self.f
        order = f.action(f.save(f.payload()), 'cancel_stage', reason='Box ocupado')
        item = next(iter(self.history().values()))
        self.assertEqual((item['cause'], item['source']), ('Box ocupado', 'cancelamento'))
        payload = dict(id=item['id'], cause='Outro', note='Chuva impediu o deslocamento')
        with f.store.db(True) as db:
            with self.assertRaises(PermissionError):
                routine_api.classify_cause(f.store, db, f.config, payload, 'ana', lambda *a: None, {'edit'})
            with self.assertRaises(ValueError):
                routine_api.classify_cause(f.store, db, f.config, {**payload, 'note': ''}, 'ana', lambda *a: None, {'plan'})
            with self.assertRaises(ValueError):
                routine_api.classify_cause(f.store, db, f.config, {**payload, 'id': 'inexistente'}, 'ana', lambda *a: None, {'plan'})
            routine_api.classify_cause(f.store, db, f.config, payload, 'ana', lambda *a: None, {'plan'})
        item = self.history()[item['id']]
        self.assertEqual((item['cause'], item['note'], item['source'], item['author']),
                         ('Outro', 'Chuva impediu o deslocamento', 'classificada', 'ana'))
        self.assertEqual(order['stages'][0]['status'], 'Cancelada')
