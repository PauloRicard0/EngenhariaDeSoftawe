"""Consulta de recibos offline com escopo de conta, base e frota."""
import unittest
from uuid import uuid4
from app import save_actual
from test_scope import ScopeFixture

class ReceiptLookup(ScopeFixture, unittest.TestCase):
    def test_receipts_require_matching_account_database_and_visible_fleet(self):
        visible,hidden=str(uuid4()),str(uuid4())
        with self.store.db(True,actor='grupoa') as db:
            database=self.store.identity(db)
            for key,rid in [('10|1',visible),('30|1',hidden)]:
                save_actual(db,key,0,dict(status='Não iniciada',pct=0,request_id=rid),'grupoa')
            save_actual(db,'10|1',1,dict(status='Não iniciada',pct=0,request_id=str(uuid4())),'grupoa')
        rows=[dict(key='10|1',path='actual',id=visible),dict(key='30|1',path='actual',id=hidden)]
        client=self.login('grupoa')
        payload=dict(user='grupoa',database_id=database,records=rows)
        status,result=self.request(client,'outbox-receipts',payload)
        self.assertEqual((status,result),(200,{'confirmed':rows[:1]}))
        self.assertEqual(self.request(client,'outbox-receipts',payload|{'database_id':'old'})[0],422)
        self.assertEqual(self.request(self.admin,'outbox-receipts',payload|{'user':'admin'})[1]['confirmed'],[])
