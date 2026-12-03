"""Conferência de O.S. de custos: importação real, escopo, decisão e concorrência pela API."""

import json
import unittest
from datetime import timedelta
from urllib.request import build_opener
from uuid import uuid4

import company_reports
import test_costs
from app import today
from costs import order_key
from report import office_now
from support import freeze_module
from test_scope import FLEETS, ScopeFixture

setUpModule, tearDownModule = freeze_module()


class CostOrderReview(ScopeFixture, unittest.TestCase):
    route = 'cost-order-review'
    order = '8100'
    upload = test_costs.CostApi.upload

    def setUp(self):
        super().setUp()
        self.first = str(today() - timedelta(days=2))
        self.last = str(today() - timedelta(days=1))
        self.future = str(today() + timedelta(days=1))
        with self.store.db(True, actor='Preparação') as db:
            config, _ = self.store.config(db)
            config['equipment'] = [
                {'fleet': fleet, 'group': group, 'class': category, 'equipment': f'Frota de teste {fleet}'}
                for fleet, group, category in FLEETS
            ]
            db.execute('UPDATE settings SET data=?', (json.dumps(config),))
            numbers = {'0': '8999', '10': '8300', '20': '8200', '30': self.order, '40': self.order}
            for fleet, order in numbers.items():
                ident = f'{fleet}|1'
                activity = json.loads(db.execute('SELECT data FROM activity WHERE id=?', (ident,)).fetchone()[0])
                db.execute('UPDATE activity SET data=? WHERE id=?', (json.dumps({**activity, 'os': order}), ident))
            # A mesma O.S. já executada na frota 40 não comprova execução na 30.
            recorded = dict(os=self.order, status='Encerrada', pct=100,
                            actual_start=self.first+'T08:00', actual_end=self.first+'T10:00')
            db.execute('INSERT INTO actual VALUES(?,?,?)', ('40|1', 1, json.dumps(recorded)))

    def book(self, first_system='Motor', *, extra=()):
        rows = [
            ['30', '008100', 'P1', 'Primeira peça', first_system, 1, 120.5, self.first],
            ['30', '008100', 'P2', 'Segunda peça', 'Freio', 1, 29.5, self.last],
            ['40', '8100', 'P3', 'Peça da outra frota', 'Motor', 1, 80, self.first],
            ['20', '8200', 'P4', 'Peça sem data', 'Motor', 1, 25, None],
            ['30', '999', 'P5', 'Sem vínculo com reforma', 'Motor', 1, 200, self.first],
            ['7777', '998', 'P6', 'Sem frota cadastrada', 'Motor', 1, 500, self.first],
            ['10', '8300', 'P7', 'Fora do corte', 'Motor', 1, 900, self.future],
            *extra,
        ]
        return test_costs.workbook(rows, header=[*test_costs.HEADER, 'Data do lançamento'])

    def import_book(self, book=None):
        preview, _ = test_costs.CostApi.importing(self, book if book is not None else self.book())
        self.assertEqual(preview['mode'], 'snapshot')

    def get(self, route):
        status, result = self.request(self.admin, route)
        self.assertEqual(status, 200, result)
        return result

    def review_item(self, fleet='30'):
        return next(item for item in self.get(self.route)['items'] if item['fleet'] == fleet)

    def review_command(self, item, action, *, client=None, expected=200):
        status, result = self.request(client or self.admin, self.route, {
            'fleet': item['fleet'], 'os': item['os'], 'revision': item['revision'], 'action': action,
        })
        self.assertEqual(status, expected, result)
        return result

    def test_lists_only_appropriated_costs_without_execution_in_the_same_fleet(self):
        with self.store.db(True, actor='Preparação') as db:
            config, _ = self.store.config(db)
            config['equipment'] = [row for row in config['equipment'] if row['fleet'] != '0']
            db.execute('UPDATE settings SET data=?', (json.dumps(config),))
        self.import_book(self.book(extra=[['0', '8999', 'P8', 'Frota apenas no plano', 'Motor', 1, 55, self.first]]))
        self.assertEqual(self.get('costs')['cut_totals']['0']['real'], 55)
        data = self.get(self.route)
        self.assertEqual({(row['fleet'], order_key(row['os'])) for row in data['items']}, {('20', '8200'), ('30', self.order)})
        self.assertEqual((data['pending_count'], data['pending_amount']), (2, 175))
        item = next(row for row in data['items'] if row['fleet'] == '30')
        self.assertEqual({key: item[key] for key in ('name', 'amount', 'line_count', 'kind', 'first_day', 'last_day', 'status')},
                         dict(name='Frota de teste 30', amount=150, line_count=2, kind='detail',
                              first_day=self.first, last_day=self.last, status='pending'))
        self.assertTrue(item['revision'])
        self.assertFalse(item['reviewed_at'])
        self.assertFalse(item['reviewed_by'])
        self.review_command({**item, 'fleet': '40'}, 'exclude', expected=409)
        self.assertEqual(self.get('costs')['cut_totals']['40']['real'], 80)

    def test_permissions_require_administrator_finance_and_one_financial_page(self):
        self.import_book()
        item = self.review_item()
        with self.store.db(True, actor='Preparação') as db:
            for name, grants, page in (('so-custos', ['finance'], 'costs'), ('so-financeiro', ['finance'], 'finance'),
                                       ('sem-financas', ['config'], 'costs'), ('sem-tela', ['finance'], 'curve')):
                self.store.user(name, f'{name}-pass-2026', 'administrador', permissions=grants, db=db)
                db.execute('UPDATE users SET access=? WHERE name=?', (json.dumps(dict(pages=[page], utilities=[])), name))
            # A tela e a permissão financeira não liberam a fila a um gestor com escopo restrito.
            db.execute('UPDATE users SET permissions=?, access=? WHERE name=?',
                       (json.dumps(['finance']), json.dumps(dict(pages=['costs'], utilities=[])), 'classe'))
        anonymous = build_opener()
        self.assertEqual(self.request(anonymous, self.route)[0], 401)
        self.review_command(item, 'exclude', client=anonymous, expected=401)
        for name in ('sem-financas', 'sem-tela', 'classe'):
            with self.subTest(name=name):
                client = self.login(name)
                self.assertEqual(self.request(client, self.route)[0], 403)
                self.review_command(item, 'exclude', client=client, expected=403)
        for name, fleet in (('so-custos', '30'), ('so-financeiro', '20')):
            with self.subTest(name=name):
                client = self.login(name)
                status, result = self.request(client, self.route)
                self.assertEqual(status, 200, result)
                current = next(row for row in result['items'] if row['fleet'] == fleet)
                self.review_command(current, 'keep', client=client)
                self.assertEqual(self.review_item(fleet)['reviewed_by'], name)

    def test_keep_exclude_and_reopen_update_effective_costs_without_removing_import(self):
        self.import_book()
        budget = {'30': 550, '40': 350}
        self.assertEqual(self.request(self.admin, 'cost-plan', dict(values=budget))[0], 200)
        status, result = self.request(self.admin, 'cost-plan', dict(action='approve_financial', physical_id=self.approved,
                                                                   expected_budget=budget, expected=None))
        self.assertEqual(status, 200, result)
        financial_version = result['id']
        with self.store.db(True, actor='Preparação') as db:
            db.execute('UPDATE users SET access=? WHERE name=?',
                       (json.dumps(dict(pages=['costs'], utilities=[])), 'classe'))
        scoped_manager = self.login('classe')

        def effect(amount, total, stage):
            data = self.get('costs')
            self.assertEqual(data['physical_id'], self.approved)
            self.assertEqual(data['financial_baseline']['id'], financial_version)
            self.assertEqual(data['cut_totals']['30']['real'], amount)
            self.assertEqual(data['cut_totals']['40']['real'], 80)
            self.assertEqual(sum(line[6] for line in data['lines'] if line[0] == '30'), amount)
            self.assertEqual(next(row for row in data['stages'] if row['id'] == '30|1')['real'], stage)
            self.assertEqual(data['source_summary']['consolidated'], total + 25)
            body, _ = company_reports.packet(self.store, 'costs', [], office_now())
            self.assertIn(f'Realizado total datado: R$ {total},00', body)
            body, _ = company_reports.packet(self.store, 'costs', ['B'], office_now())
            self.assertIn(f'Realizado total datado: R$ {total},00', body)
            self.assertIn('Realizado vinculado sem data · fora das curvas: R$ 0,00', body)
            status, scoped = self.request(scoped_manager, 'costs')
            self.assertEqual(status, 200, scoped)
            self.assertEqual(scoped['source_summary']['consolidated'], total)
            self.assertNotIn('order_review', scoped)

        effect(150, 230, 150)
        pending = self.review_item()
        self.review_command(pending, 'keep')
        self.review_command(pending, 'keep')  # Reenvio da mesma decisão tem um único efeito.
        self.review_command(pending, 'exclude', expected=409)
        kept = self.review_item()
        self.assertEqual((kept['status'], kept['reviewed_by']), ('kept', 'admin'))
        self.assertTrue(kept['reviewed_at'])
        effect(150, 230, 150)

        self.review_command(kept, 'reopen')
        self.review_command(self.review_item(), 'exclude')
        excluded = self.review_item()
        self.assertEqual((excluded['status'], excluded['amount'], excluded['line_count']), ('excluded', 150, 2))
        self.assertEqual(self.get(self.route)['pending_count'], 1)
        effect(0, 80, None)
        with self.store.db() as db:
            raw = db.execute("SELECT item_code,total FROM cost_line WHERE code='30' AND os='008100' ORDER BY item_code").fetchall()
            self.assertEqual([tuple(row) for row in raw], [('P1', 120.5), ('P2', 29.5)])

        self.review_command(excluded, 'reopen')
        self.assertEqual(self.review_item()['status'], 'pending')
        self.assertEqual(self.get(self.route)['pending_count'], 2)
        effect(150, 230, 150)

        entity = 'Conferência de O.S. de custos'
        events = [row for row in self.get('history')['events'] if row['entity'] == entity]
        self.assertEqual([row['action'] for row in events], ['Reabriu', 'Excluiu', 'Reabriu', 'Manteve'])
        exclusion = self.get(f'history/detail?id={events[1]["id"]}')
        self.assertEqual((exclusion['before_data']['status'], exclusion['after_data']['status']), ('pending', 'excluded'))
        self.assertEqual(exclusion['after_data']['amount'], 150)
        with self.store.db(True, actor='Preparação') as db:
            db.execute('UPDATE users SET access=? WHERE name=?',
                       (json.dumps(dict(pages=['history'], utilities=[])), 'admin'))
        hidden = self.get('history')
        self.assertNotIn(entity, hidden['options']['entity'])
        self.assertEqual(self.request(self.admin, f'history/detail?id={events[1]["id"]}')[0], 404)

    def test_identical_reimport_preserves_decision_but_changed_lines_require_a_new_review(self):
        book = self.book()
        self.import_book(book)
        self.review_command(self.review_item(), 'exclude')
        decided = self.review_item()
        self.import_book(book)
        same = self.review_item()
        for key in ('status', 'reviewed_at', 'reviewed_by', 'amount'):
            self.assertEqual(same[key], decided[key])
        self.assertFalse(any(line[0] == '30' for line in self.get('costs')['lines']))

        # Uma troca de sistema muda o ranking mesmo sem alterar valor, data ou quantidade.
        self.import_book(self.book(first_system='Hidráulico'))
        current = self.review_item()
        self.assertEqual((current['status'], current['amount']), ('pending', 150))
        self.assertNotEqual(current['revision'], same['revision'])
        self.review_command(same, 'exclude', expected=409)
        self.assertEqual(self.review_item()['status'], 'pending')
        self.assertIn('Hidráulico', {line[2] for line in self.get('costs')['lines'] if line[0] == '30'})
        self.review_command(current, 'keep')
        self.assertEqual(self.review_item()['status'], 'kept')

    def test_a_new_apontamento_invalidates_the_open_review(self):
        self.import_book()
        stale = self.review_item()
        self.register_arrivals('30')
        status, result = self.request(self.admin, 'actual', dict(id='30|1', version=0, os=self.order,
                                                                 status='Em andamento', pct=10, now='start'))
        self.assertEqual(status, 200, result)
        self.assertNotIn('30', {row['fleet'] for row in self.get(self.route)['items']})
        self.review_command(stale, 'exclude', expected=409)
        self.assertEqual(self.get('costs')['cut_totals']['30']['real'], 150)

    def test_execution_in_routine_resolves_an_appropriated_balance_for_the_same_pair(self):
        book = test_costs.workbook([['0', '8999', 130]], header=['Código', 'O.S.', 'Total'])
        preview, _ = test_costs.CostApi.importing(self, book)
        self.assertEqual(preview['mode'], 'balance')

        def still_appropriated():
            self.assertEqual(self.get('costs')['cut_totals']['0']['real'], 130)

        pending = self.review_item('0')
        self.assertEqual((pending['kind'], pending['line_count'], pending['amount']), ('balance', 1, 130))
        still_appropriated()
        identity = self.get('state')['database_id']
        today_iso = str(today())
        status, response = self.request(self.admin, 'routine', dict(
            action='save', id=str(uuid4()), version=0, database_id=identity, fleet='0', os='8999', type='Corretiva',
            description='Reparo para conferência de custos', priority='Normal', stages=[dict(
                name='Reparo', sector='Mecânica', box='01', people=['Mec1'],
                start=today_iso+'T14:00', end=today_iso+'T15:00')]))
        self.assertEqual(status, 200, response)
        self.assertEqual(self.review_item('0')['status'], 'pending')
        order = response['order']
        status, response = self.request(self.admin, 'routine', dict(
            action='start', id=order['id'], version=order['version'], database_id=identity, stage=0,
            confirmed_entry=True, people=['Mec1'], start_roster_confirmed=True))
        self.assertEqual(status, 200, response)
        self.assertEqual(self.get(self.route)['items'], [])
        self.review_command(pending, 'exclude', expected=409)
        still_appropriated()


if __name__ == '__main__':
    unittest.main()
