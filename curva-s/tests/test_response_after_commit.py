"""A resposta HTTP de uma escrita só sai depois do commit.

Antes, a autorização de precedência excepcional respondia dentro da transação aberta. O cliente recebia o 200 e podia
pedir o estado antes de o servidor gravar: a leitura seguinte devolvia o dado antigo (o teste do endpoint, em
test_precedence_exception, falhava de forma intermitente por isso). A resposta também prendia a trava de escrita do
SQLite enquanto ia pela rede, e uma queda de conexão nesse instante desfazia a gravação.

Aqui ficam os testes da fila de entregas do Store; o teste do endpoint está em test_precedence_exception.
"""
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app import Store


class Hold(unittest.TestCase):
    """A fila de entregas do Store: roda depois do commit e só quando há commit."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name) / 'hold.sqlite3')

    def test_without_a_write_transaction_nothing_is_held(self):
        self.assertFalse(self.store.hold(lambda: None))
        with self.store.db() as db:                      # leitura: a resposta pode sair na hora
            db.execute('SELECT 1')
            self.assertFalse(self.store.hold(lambda: None))

    def test_a_held_delivery_runs_after_the_commit(self):
        seen = []

        def deliver():
            with closing(sqlite3.connect(self.store.path)) as other:
                seen.append(other.execute('SELECT revision FROM settings').fetchone()[0])

        with self.store.db(True) as db:
            db.execute('UPDATE settings SET revision=revision+41')
            self.assertTrue(self.store.hold(deliver))
            self.assertEqual(seen, [])                   # ainda dentro da transação
        self.assertEqual(seen, [41])                     # outra conexão já enxerga a gravação

    def test_a_rolled_back_transaction_discards_the_delivery(self):
        sent = []
        with self.assertRaises(RuntimeError):
            with self.store.db(True) as db:
                db.execute('UPDATE settings SET revision=revision+1')
                self.store.hold(lambda: sent.append('resposta'))
                raise RuntimeError('falha depois de pedir a resposta')
        self.assertEqual(sent, [])
        with self.store.db() as db:
            self.assertEqual(db.execute('SELECT revision FROM settings').fetchone()[0], 0)

    def test_deliveries_keep_their_order_and_do_not_leak_into_the_next_transaction(self):
        sent = []
        with self.store.db(True):
            self.store.hold(lambda: sent.append(1))
            self.store.hold(lambda: sent.append(2))
        with self.store.db(True):
            pass
        self.assertEqual(sent, [1, 2])


if __name__ == '__main__':
    unittest.main()
