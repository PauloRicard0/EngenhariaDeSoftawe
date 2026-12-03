"""A vaga única de planilha: devolvida antes de qualquer resposta, inclusive quando o método falha."""
import threading
import unittest

from app import excel_slot_reply


class Handler:
    """Imita o que o decorador usa do servidor: a vaga e `send_data`."""

    def __init__(self):
        self.excel_slot = threading.BoundedSemaphore(1)
        self.sent = []

    def send_data(self, value, status=200):
        free = self.excel_slot.acquire(blocking=False)
        if free:
            self.excel_slot.release()
        self.sent.append((value, status, free))

    @excel_slot_reply
    def refuse(self):
        return {'error': 'mudou'}, 409

    @excel_slot_reply
    def accept(self):
        return {'ok': True}, 200

    @excel_slot_reply
    def fail(self):
        raise ValueError('planilha inválida')


class Slot(unittest.TestCase):
    def test_the_answer_goes_out_after_the_slot_comes_back(self):
        handler = Handler()
        handler.refuse()
        handler.accept()
        self.assertEqual(handler.sent, [({'error': 'mudou'}, 409, True), ({'ok': True}, 200, True)])

    def test_a_failure_gives_the_slot_back_and_reaches_the_caller(self):
        handler = Handler()
        with self.assertRaises(ValueError):
            handler.fail()
        self.assertEqual(handler.sent, [])
        self.assertTrue(handler.excel_slot.acquire(blocking=False))

    def test_a_busy_slot_answers_429_without_running_the_method_or_freeing_the_other_one(self):
        handler = Handler()
        self.assertTrue(handler.excel_slot.acquire(blocking=False))  # outra planilha em conferência
        handler.accept()
        self.assertEqual([(status, free) for _, status, free in handler.sent], [(429, False)])
        self.assertFalse(handler.excel_slot.acquire(blocking=False), 'a vaga da outra planilha continua ocupada')


if __name__ == '__main__':
    unittest.main()
