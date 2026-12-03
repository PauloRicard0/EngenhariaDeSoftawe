"""Manual actual costs require traceable reconciliation; imports cannot double count silently."""
import json
import unittest
from datetime import timedelta

import costs
import company_reports
import finance_integrity
import recovery_check
from app import today
from report import office_now
from support import freeze_module
from test_scope import ScopeFixture

setUpModule, tearDownModule = freeze_module()


class FinancialSources(ScopeFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.day = str(today() - timedelta(days=1))
        with self.store.db(True, actor='Preparação') as db:
            for ident, order in (('30|1', '8100'), ('0|1', '8200')):
                row = json.loads(db.execute('SELECT data FROM activity WHERE id=?', (ident,)).fetchone()[0])
                row['os'] = order
                db.execute('UPDATE activity SET data=? WHERE id=?', (json.dumps(row), ident))

    def manual(self, amount=1250, activity='30|1', day=None):
        status, result = self.request(self.admin, 'finance', dict(id=activity, category='Realizado',
            amount=amount, label='Peça manual', date=(day or self.day)+'T08:00', stock=''))
        self.assertEqual(status, 200, result)
        self.assertTrue(result['needs_reconciliation'])
        return result['id']

    def row(self, ident):
        state = self.request(self.admin, 'state')[1]
        record = next(r for r in state['finance'] if r['id'] == ident)
        return record['reconciliation'], state['database_id']

    def reconcile(self, ident, disposition='additional', **updates):
        row, identity = self.row(ident)
        return self.request(self.admin, 'finance', dict(action='reconcile', finance_id=ident,
            version=row['version'], source_token=row['source_token'], database_id=identity,
            disposition=disposition, reason='Conferido com o documento de origem', **updates))

    def importing(self, amount=500, fleet='30', order='8100'):
        with self.store.db(True, actor='Importação') as db:
            costs.import_lines(db, {'lines':[dict(code=fleet, os=order, item_code='item', item='Peça importada',
                system='Motor', qty=1, total=amount, posting_day=self.day, external_id='documento-'+fleet+'-'+order)]},
                'admin', self.day+'T10:00:00', 'fixture', {})

    def panel(self):
        status, result = self.request(self.admin, 'costs')
        self.assertEqual(status, 200, result)
        return result

    def test_pending_legacy_is_visible_and_explicit_addition_reaches_the_curve(self):
        before = recovery_check.content_hashes(self.path)['baseline']
        ident = self.manual()
        report = self.panel()
        self.assertEqual(report['source_summary']['pending'], 1250)
        self.assertEqual(report['source_summary']['consolidated'], 0)
        self.assertEqual(self.reconcile(ident)[0], 200)
        report = self.panel()
        self.assertEqual(report['source_summary']['manual'], 1250)
        self.assertEqual(report['real_days']['30'][self.day], [1250, 0])
        self.assertEqual(recovery_check.content_hashes(self.path)['baseline'], before)
        self.assertEqual(set(report['source_summary']['records'][0]), {'fleet','day','cents','disposition'})

    def test_duplicate_is_not_summed_and_new_import_requires_review(self):
        ident = self.manual(500)
        self.importing(500)
        self.assertEqual(self.reconcile(ident, 'duplicate')[0], 200)
        report = self.panel()
        self.assertEqual(report['source_summary']['consolidated'], 500)
        self.assertEqual(report['source_summary']['duplicated'], 500)
        self.importing(650)
        row, _ = self.row(ident)
        self.assertEqual(row['disposition'], 'pending')
        self.assertTrue(row['stale'])
        self.assertEqual(self.panel()['source_summary']['consolidated'], 650)

    def test_addition_is_invalidated_only_by_its_own_source(self):
        ident = self.manual(100)
        self.assertEqual(self.reconcile(ident)[0], 200)
        self.importing(500, '0', '8200')
        self.assertEqual(self.row(ident)[0]['disposition'], 'additional')
        self.importing(500)
        self.assertEqual(self.row(ident)[0]['disposition'], 'pending')
        self.assertEqual(self.panel()['source_summary']['manual'], 0)

    def test_conflicting_versions_import_changes_and_database_generation_rejected(self):
        ident = self.manual()
        row, identity = self.row(ident)
        payload = dict(action='reconcile', finance_id=ident, version=row['version'],
            source_token=row['source_token'], database_id=identity, disposition='additional', reason='Documento conferido')
        self.importing()
        self.assertEqual(self.request(self.admin, 'finance', payload)[0], 409)
        self.assertEqual(self.reconcile(ident)[0], 200)
        self.assertEqual(self.request(self.admin, 'finance', payload)[0], 409)
        fresh, _ = self.row(ident)
        payload.update(version=fresh['version'], source_token=fresh['source_token'], database_id='outra-base')
        self.assertEqual(self.request(self.admin, 'finance', payload)[0], 409)

    def test_missing_import_cannot_be_marked_duplicate_and_no_amount_is_rejected(self):
        ident = self.manual()
        self.assertEqual(self.reconcile(ident, 'duplicate')[0], 422)
        status, _ = self.request(self.admin, 'finance', dict(id='30|1', category='Realizado',
            amount='', label='Sem valor', date=self.day+'T08:00'))
        self.assertEqual(status, 422)

    def test_out_of_scope_costs_are_absent_and_conciliation_remains_private(self):
        self.manual(1250)
        self.manual(300, '0|1')
        with self.store.db(True, actor='Preparação') as db:
            db.execute('UPDATE users SET access=? WHERE name=?', (json.dumps({'pages':['costs'],'utilities':[]}), 'classe'))
        client = self.login('classe')
        status, result = self.request(client, 'costs')
        self.assertEqual(status, 200, result)
        self.assertEqual(result['source_summary']['pending'], 1250)
        self.assertEqual({r['fleet'] for r in result['source_summary']['records']}, {'30'})

    def test_future_costs_and_excluded_costs_do_not_enter_actual(self):
        future = self.manual(400, day=str(today()+timedelta(days=1)))
        self.assertEqual(self.reconcile(future)[0], 200)
        excluded = self.manual(700)
        self.assertEqual(self.reconcile(excluded, 'excluded')[0], 200)
        self.assertEqual(self.panel()['source_summary']['consolidated'], 0)
        self.assertEqual(self.panel()['source_summary']['excluded'], 700)

    def test_company_cost_email_uses_the_same_current_cut_as_the_financial_panel(self):
        with self.store.db(True, actor='Preparação') as db:
            costs.save_plans(db,{'30':1500,'10':0},{'30','10'},'admin',self.day)
            finance_integrity.approve(db,None,'admin',self.day,budget_window={
                'start':self.day,'end':str(today()+timedelta(days=1))
            },budget_reason='Comparação de custo no corte')
            lines=[dict(code=fleet,os=order,item_code='item',item='Peça',system='Motor',qty=1,
                        total=amount,posting_day=posted,external_id=external)
                   for fleet,order,amount,posted,external in (
                       ('30','8100',75,'','sem-data'),('30','8100',800,self.day,'datado-1'),
                       ('0','8200',1200,self.day,'datado-2'))]
            costs.import_lines(db,{'lines':lines,'mode':'snapshot'},'admin',self.day+'T10:00:00','fixture',{})
        self.manual(125)
        panel=self.panel()
        self.assertEqual(panel['cut_totals']['30'],dict(budget=1500,planned=1000,real=800))
        self.assertEqual(panel['cut_totals']['10']['budget'],0)
        body, _=company_reports.packet(self.store,'costs',[],office_now())
        for expected in ('Orçamento aprovado integral: R$ 1500,00',
                         'Planejado até o corte · escopo orçado: R$ 1000,00',
                         'Realizado datado · escopo orçado: R$ 800,00',
                         'Desvio até o corte · escopo orçado: R$ -200,00',
                         'Realizado total datado: R$ 2000,00',
                         'Realizado datado sem referência aprovada: R$ 1200,00',
                         'Realizado vinculado sem data · fora das curvas: R$ 75,00',
                         'A conciliar · fora do realizado: R$ 125,00'):
            self.assertIn(expected,body)
        self.assertIn('manual_cost_reconciliation', recovery_check.content_hashes(self.path))

    def test_restoration_preserves_reconciliation_and_approved_plan(self):
        ident = self.manual(1250)
        self.assertEqual(self.reconcile(ident)[0], 200)
        backup = self.path.parent/'financial-backup.sqlite3'
        self.store.backup(backup)
        result = recovery_check.check(backup)
        self.assertEqual(result['foreign_key_violations'], 0)
        self.assertGreater(result['content_tables_verified'], 10)


if __name__ == '__main__':
    unittest.main()
