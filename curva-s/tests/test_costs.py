"""Custos: leitura da planilha, associação com as frotas, datação pela O.S., gravação e acesso."""
import json
import unittest
from datetime import timedelta
from io import BytesIO
from unittest.mock import patch
from urllib.request import Request
from urllib.error import HTTPError

import costs
import excel_preview
from app import API, today
from test_scope import ScopeFixture

HEADER = ['Código(EQP/AGD/C.CUSTO)', 'O.S.', 'Cod.Peça/Cod.Fornec./Cod.Func.', 'Desc.Peça/Dsc.Fornec./Dsc.Func',
          'Dsc.Sistema', 'Qtde. Peça Estoq.', 'Total Peça Estoq. (R$)']


def workbook(rows, header=HEADER, title='Planilha1', extra_sheet=False):
    excel_preview.use_bundled_reader()
    from openpyxl import Workbook
    book = Workbook()
    sheet = book.active
    sheet.title = title
    if extra_sheet:
        book.create_sheet('Resumo').append(['nada', 'aqui'])
    sheet.append(header)
    for row in rows:
        sheet.append(row)
    stream = BytesIO()
    book.save(stream)
    return stream.getvalue()


def read(rows, **options):
    return excel_preview.review_excel(workbook(rows, **options), costs.read_workbook)


class Reading(unittest.TestCase):
    def test_reads_the_cost_file_and_parses_brazilian_numbers(self):
        result = read([['1002', '221051', '1114', 'LONA FREIO', 'FREIO', 1, 12],
                       ['1002', '221089', '10402', 'ROLAMENTO', 'AR', '2', '1.234,50'],
                       ['1002', '221089', '1226', 'FILTRO', 'AR', 1, 'R$ 9,60'],
                       ['2314', '300', '1', 'ESTORNO', 'MOTOR', -1, -45.5]])
        lines = result['lines']
        self.assertEqual(len(lines), 4)
        self.assertEqual([line['total'] for line in lines], [12.0, 1234.5, 9.6, -45.5])
        self.assertEqual(lines[1]['qty'], 2.0)
        self.assertEqual(lines[0]['code'], '1002')
        self.assertEqual(lines[3]['system'], 'MOTOR')
        self.assertEqual((result['sheet'], result['skipped']), ('Planilha1', 0))

    def test_ignores_invalid_rows_and_reports_them(self):
        result = read([['1002', '1', 'a', 'x', 'FREIO', 1, 10],
                       ['', '2', 'b', 'y', 'FREIO', 1, 20],
                       ['1003', '3', 'c', 'z', 'FREIO', 1, 'abc'],
                       [None, None, None, None, None, None, None],
                       ['1004', '4', 'd', 'w', 'FREIO', 1, 5]])
        self.assertEqual([line['code'] for line in result['lines']], ['1002', '1004'])
        self.assertEqual(result['skipped'], 2)
        self.assertEqual(len(result['issues']), 2)
        self.assertIn('Linha 3', result['issues'][0])

    def test_finds_the_header_in_another_sheet_and_further_down(self):
        data = workbook([['5', '9', 'a', 'b', 'c', 1, 1]], extra_sheet=True)
        self.assertEqual(excel_preview.review_excel(data, costs.read_workbook)['lines'][0]['code'], '5')
        with self.assertRaisesRegex(ValueError, 'colunas de custo'):
            read([['1', '2']], header=['Algo', 'Outra coisa'])
        with self.assertRaisesRegex(ValueError, 'linhas de custo válidas'):
            read([])

    def test_matches_equipment_codes(self):
        fleets = {'1002', 'QA-207', 'QA-320', 'TR-0345', 'AB-12', 'CD-12'}
        index = costs.fleet_index(fleets)
        self.assertEqual(costs.match_fleet('1002', index), ('1002', False))
        self.assertEqual(costs.match_fleet(' qa 207 ', index), ('QA-207', False))
        self.assertEqual(costs.match_fleet('345', index), ('TR-0345', True))
        self.assertEqual(costs.match_fleet('0345', index), ('TR-0345', True))
        self.assertEqual(costs.match_fleet('12', index), ('', False), 'dois equipamentos com o número 12: sem palpite')
        self.assertEqual(costs.match_fleet('777', index), ('', False))

    def test_order_numbers_ignore_punctuation_and_placeholders(self):
        self.assertEqual(costs.order_key('0221051'), costs.order_key('221051'))
        self.assertEqual(costs.order_key('OS-12/3'), 'OS123')
        self.assertEqual(costs.cost_key('QA-1','00081'),costs.cost_key('QA1','81'))

class Dating(unittest.TestCase):
    def test_equal_stage_split_then_rate_by_planned_hours_and_conserve_cents(self):
        stages=[
            dict(id='A|1', fleet='A', os='A DEFINIR', slots=[
                dict(start='2027-06-01T08:00', minutes=120),dict(start='2027-06-02T08:00', minutes=360)]),
            dict(id='A|2', fleet='A', os='81', slots=[dict(start='2027-06-07T08:00',minutes=480)]),
        ]
        tasks=[dict(id='A|1',fleet='A',os='00081')]
        shares=costs.baseline_orders(tasks,stages)[('A','81')]
        self.assertEqual(costs.allocate_cents(12000,shares),
                         {'2027-06-01':1500,'2027-06-02':4500,'2027-06-07':6000})
        self.assertEqual(sum(costs.allocate_cents(-101,shares).values()),-101)
        stages[1]['slots']=[]
        self.assertEqual(costs.baseline_orders(tasks,stages),{})

    def test_planned_amount_follows_the_planned_hours(self):
        rows = [dict(slots=[dict(start='2026-11-02T08:00', weight=6.0), dict(start='2026-11-03T08:00', weight=2.0)]),
                dict(slots=[dict(start='2026-11-03T13:00', weight=4.0)])]
        days = costs.planned_days(1200.0, rows)
        self.assertAlmostEqual(days['2026-11-02'], 600.0)
        self.assertAlmostEqual(days['2026-11-03'], 600.0)
        self.assertEqual(costs.planned_days(100.0, [dict(slots=[])]), {})


class CostApi(ScopeFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.day = today() - timedelta(days=3)
        while self.day.weekday() > 4:
            self.day -= timedelta(days=1)
        self.end = self.day + timedelta(days=1)
        while self.end.weekday() > 4:
            self.end += timedelta(days=1)
        with self.store.db(True, actor='Preparação') as db:
            row = json.loads(db.execute("SELECT data FROM activity WHERE id='30|1'").fetchone()['data'])
            db.execute("UPDATE activity SET data=? WHERE id='30|1'", (json.dumps(dict(row, os='221051')),))
            db.execute("INSERT INTO actual VALUES('30|1',1,?)", (json.dumps(dict(
                status='Encerrada', pct=100, actual_start=f'{self.day}T08:00', actual_end=f'{self.end}T10:00',
                stamp='2026-11-23T01:00:00+00:00', author='admin')),))

    def upload(self, client, route, data, review=None):
        host, port = self.server.server_address
        headers = {'Content-Type': 'application/octet-stream'}
        if review:
            headers['X-Cost-Review'] = review
        req = Request(f'http://{host}:{port}/api/{route}', data=data, headers=headers)
        try:
            with client.open(req, timeout=10) as response:
                return response.status, json.load(response)
        except HTTPError as error:
            with error:
                return error.code, json.load(error)

    def file(self, extra=()):
        return workbook([['30', '221051', '1', 'PECA A', 'MOTOR', 1, 300.0],
                         ['30', '221051', '2', 'PECA B', 'FREIO', 2, 100.0],
                         ['30', '999', '3', 'SEM ETAPA', 'MOTOR', 1, 200.0],
                         ['40', '555', '4', 'OUTRA FROTA', 'ELETRICO', 1, 50.0],
                         ['7777', '1', '5', 'SEM FROTA', 'MOTOR', 1, 80.0], *extra])

    def importing(self, data=None, client=None):
        client = client or self.admin
        data = data or self.file()
        status, preview = self.upload(client, 'cost-preview', data)
        self.assertEqual(status, 200, preview)
        status, done = self.upload(client, 'cost-import', data, preview['costs']['review'])
        self.assertEqual(status, 200, done)
        return preview['costs'], done

    def test_saved_link_uses_reviewed_content_and_user_permissions(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread

        files = {'/costs.xlsx': self.file()}
        class WorkbookServer(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(files[self.path])

            def log_message(self, *args):
                pass

        source = ThreadingHTTPServer(('127.0.0.1', 0), WorkbookServer)
        thread = Thread(target=source.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(source.server_close)
        self.addCleanup(thread.join, 5)
        self.addCleanup(source.shutdown)
        environment = patch.dict('os.environ', PCM_FONTE_HOSTS='127.0.0.1')
        environment.start()
        self.addCleanup(environment.stop)
        url = 'http://127.0.0.1:%d/costs.xlsx' % source.server_port
        config = dict(action='save', dataset='costs', config=dict(mode='link', url=url, enabled=False))
        origin = {'source': 'saved_link'}
        planner = self.login('plano')
        self.assertEqual(self.request(self.admin, 'cost-preview', origin)[0], 422)
        self.assertEqual(self.request(planner, 'data-source', config)[0], 403)
        self.assertEqual(self.request(self.admin, 'data-source', config)[0], 200)
        with self.store.db() as db:
            changes = db.execute("SELECT * FROM audit_event WHERE entity='Fonte automática de planilha'").fetchall()
            self.assertTrue(changes)
            self.assertNotIn(url,str([tuple(item) for item in changes]))
        self.assertEqual(self.request(self.login('avulsa'), 'cost-preview', origin)[0], 403)
        self.assertEqual(self.request(self.admin, 'cost-preview', dict(origin, url=url))[0], 422)
        def confirm(token):
            host, port = self.server.server_address
            req = Request(f'http://{host}:{port}/api/cost-import', data=json.dumps(origin).encode(),
                          headers={'Content-Type': 'application/json', 'X-Cost-Review':token})
            try:
                with self.admin.open(req,timeout=10) as response:
                    return response.status
            except HTTPError as exc:
                with exc:
                    return exc.code
        def preview():
            code, result = self.request(self.admin,'cost-preview',origin)
            self.assertEqual(code,200,result)
            return result['costs']['review']
        token = preview()
        self.assertEqual(self.request(self.admin,'costs')[1]['lines'],[])
        self.assertEqual(confirm(''),409)
        files['/costs.xlsx'] = self.file([['30','221051','4','NOVA','MOTOR',1,15]])
        self.assertEqual(confirm(token),409)
        self.assertEqual(self.request(self.admin,'costs')[1]['lines'],[])
        self.assertEqual(confirm(preview()),200)
        with self.store.db() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM cost_line').fetchone()[0],6)
        files['/costs.xlsx'] = b'<html>Login</html>'
        self.assertEqual(self.request(self.admin,'cost-preview',origin)[0],422)

    def test_preview_summarizes_without_saving(self):
        status, preview = self.upload(self.admin, 'cost-preview', self.file())
        review = preview['costs']
        self.assertEqual((status, review['lines'], review['orders'], review['codes']), (200, 5, 4, 3))
        self.assertAlmostEqual(review['total'], 730.0)
        self.assertAlmostEqual(review['matched_total'], 400.0)
        self.assertAlmostEqual(review['dated_total'], 0, msg='a planilha detalhada não possui data de lançamento')
        self.assertAlmostEqual(review['estimated_total'], 400.0)
        self.assertEqual([item['code'] for item in review['unmatched']], ['30','40','7777'])
        self.assertEqual((review['new_orders'], review['replaced_orders']), (4, 0))
        self.assertEqual(self.request(self.admin, 'costs')[1]['lines'], [])

    def test_undated_actual_remains_undated_and_unlinked_orders_remain_visible(self):
        self.importing()
        body=self.request(self.admin,'costs')[1]
        self.assertEqual([(r[1],r[6],r[8]) for r in body['lines']],[('221051',300,''),('221051',100,'')])
        self.assertEqual(body['real_days'],{})
        self.assertEqual(body['windows'],{})
        unmatched={v['code']:v['total'] for v in body['unmatched']}
        self.assertEqual(unmatched,{'30 / 999':200,'40 / 555':50,'7777 / 1':80})
        self.assertEqual(sum(r[6] for r in body['lines'])+sum(unmatched.values()),730)
        self.assertAlmostEqual(body['imported']['total'],730)

    def test_reimport_normalizes_os_and_legacy_aliases_use_latest_batch(self):
        self.importing(workbook([['30','0221051','1','A','Motor',1,120.0]]))
        with self.store.db(True,actor='QA') as db:
            batch=db.execute("INSERT INTO cost_batch(stamp,author,kind,data) VALUES('2027-06-01T07:00:00Z','QA','import','{}')").lastrowid
            db.execute("INSERT INTO cost_line(batch,code,os,item_code,item,system,qty,total) VALUES(?,?,?,?,?,?,?,?)",
                       (batch,'30','221051','1','A','Motor',1,130))
        legacy=self.request(self.admin,'costs')[1]
        self.assertEqual((legacy['legacy_alias_orders'],[line[6] for line in legacy['lines']]),(1,[130]))
        review,_=self.importing(workbook([['30','000221051','1','A','Motor',1,120.0]]))
        self.assertEqual((review['replaced_orders'],review['total_after']),(1,120))
        final=self.request(self.admin,'costs')[1]
        self.assertEqual((final['legacy_alias_orders'],[line[6] for line in final['lines']]),(0,[120]))
        with self.store.db() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM cost_batch').fetchone()[0],3)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM cost_line').fetchone()[0],1)

    def test_mixed_spellings_in_one_workbook_need_review_before_import(self):
        data=workbook([['30','0221051','1','A','Motor',1,120.0],
                       ['30','221051','1','A','Motor',1,120.0]])
        code,result=self.upload(self.admin,'cost-preview',data)
        self.assertEqual(code,422)
        self.assertIn('grafias diferentes',result['error'].casefold())
        self.assertFalse(self.request(self.admin,'costs')[1]['lines'])

    def test_importing_the_same_file_twice_changes_nothing_and_a_new_one_replaces_by_order(self):
        self.importing()
        before = self.request(self.admin, 'costs')[1]['lines']
        review, _ = self.importing()
        self.assertEqual((review['new_orders'], review['replaced_orders']), (0, 4))
        self.assertEqual(self.request(self.admin, 'costs')[1]['lines'], before)
        corrected = workbook([['30', '221051', '1', 'PECA A', 'MOTOR', 1, 350.0], ['30', '888', '9', 'NOVA', 'FREIO', 1, 20.0]])
        review, _ = self.importing(corrected)
        self.assertEqual((review['new_orders'], review['replaced_orders'], review['replaced_lines']), (1, 1, 2))
        lines = self.request(self.admin, 'costs')[1]['lines']
        self.assertEqual(sorted((line[1], line[6]) for line in lines if line[0] == '30'),
                         [('221051',350.0)])
        self.assertFalse([line for line in lines if line[0]=='40'])
        self.assertEqual(sum(r['total'] for r in self.request(self.admin,'costs')[1]['unmatched']),350.0)

    def test_import_requires_the_review_and_refuses_a_stale_one(self):
        data = self.file()
        self.assertEqual(self.upload(self.admin, 'cost-import', data)[0], 409)
        review = self.upload(self.admin, 'cost-preview', data)[1]['costs']['review']
        self.importing()
        self.assertEqual(self.upload(self.admin, 'cost-import', data, review)[0], 409, 'a base mudou depois da conferência')
        self.assertEqual(self.upload(self.admin, 'cost-preview', b'nao e excel')[0], 422)

    def test_the_spreadsheet_slot_is_free_when_a_refusal_is_sent(self):
        """A recusa só sai depois de a vaga única de planilha voltar; antes, repetir logo em seguida dava 429 sem motivo."""
        seen, original = [], API.send_body

        def watch(handler, *args, **kwargs):
            free = API.excel_slot.acquire(blocking=False)
            if free:
                API.excel_slot.release()
            seen.append(free)
            return original(handler, *args, **kwargs)

        with patch.object(API, 'send_body', watch):
            self.assertEqual(self.upload(self.admin, 'cost-import', self.file())[0], 409)  # sem conferência prévia
        self.assertEqual(seen, [True])

    def test_planned_cost_per_equipment_is_saved_audited_and_removed(self):
        status, body = self.request(self.admin, 'cost-plan', dict(values={'30': 1500.5, '40': 800}))
        self.assertEqual((status, body['saved']), (200, 2))
        self.assertEqual(self.request(self.admin, 'costs')[1]['draft_plan'], {'30': 1500.5, '40': 800.0})
        self.assertEqual(self.request(self.admin, 'cost-plan', dict(values={'30': None}))[0], 200)
        self.assertEqual(self.request(self.admin, 'costs')[1]['draft_plan'], {'40': 800.0})
        for bad in ({'30': -1}, {'30': 'abc'}, {'99999': 10}, {}, {'30': float('inf')}):
            self.assertEqual(self.request(self.admin, 'cost-plan', dict(values=bad))[0], 422, bad)
        events = self.request(self.admin, 'history')[1]['events']
        self.assertTrue(any(item['entity'] == 'Custo planejado' for item in events))
        self.importing()
        events = self.request(self.admin, 'history')[1]['events']
        self.assertTrue(any(item['entity'] == 'Importação de custos' for item in events))
        self.assertFalse(any(item['entity'] == 'Custos de linha' for item in events), 'linhas não geram um evento cada')

    def test_planned_curve_follows_the_approved_schedule(self):
        self.request(self.admin, 'cost-plan', dict(values={'30': 1000}))
        before=self.request(self.admin,'costs')[1]
        self.assertEqual(before['planned_days'],{})
        status,approval=self.request(self.admin,'cost-plan',dict(action='approve_financial',physical_id=self.approved,expected_budget={'30':1000},expected=None))
        self.assertEqual(status,200,approval)
        curve = self.request(self.admin, 'costs')[1]['planned_days']['30']
        self.assertAlmostEqual(sum(curve.values()), 1000.0, places=2)

    def test_clear_needs_confirmation_and_removes_every_line(self):
        self.importing()
        self.assertEqual(self.request(self.admin, 'cost-clear', {})[0], 422)
        status, body = self.request(self.admin, 'cost-clear', dict(confirmed=True))
        self.assertEqual((status, body['removed']), (200, 5))
        self.assertEqual(self.request(self.admin, 'costs')[1]['lines'], [])
        self.assertEqual(self.request(self.admin, 'cost-clear', dict(confirmed=True))[0], 422)

    def test_access_needs_the_costs_page_and_the_right_grants(self):
        self.importing()
        for name in ('livre', 'avulsa', 'plano', 'classe', 'grupoa'):
            self.assertEqual(self.request(self.login(name), 'costs')[0], 403, name)
        self.assertEqual(self.request(self.login('plano'), 'cost-plan', dict(values={'30': 1}))[0], 403)
        pages = json.dumps(dict(pages=['curve', 'costs'], utilities=[]))
        with self.store.db(True, actor='Teste') as db:
            db.execute("UPDATE users SET access=? WHERE name IN ('classe','plano')", (pages,))
        manager = self.login('classe')
        status, body = self.request(manager, 'costs')
        self.assertEqual(status, 200)
        self.assertEqual({line[0] for line in body['lines']}, {'30'}, 'somente a O.S. da frota 30 foi conciliada no grupo autorizado')
        self.assertEqual({r['code'] for r in body['unmatched']},{'30 / 999','40 / 555'})
        self.assertEqual(self.request(manager, 'cost-plan', dict(values={'30': 1}))[0], 403, 'gestor não tem Cadastros')
        planner = self.login('plano')
        self.assertEqual(self.request(planner, 'cost-plan', dict(values={'30': 1}))[0], 200)
        self.assertEqual(self.upload(planner, 'cost-preview', self.file())[0], 200)
        self.assertEqual(self.request(planner, 'cost-clear', dict(confirmed=True))[0], 403, 'só o administrador exclui')
        self.assertEqual(self.request(planner, 'history')[0], 403)

    def test_logout_ends_the_session_and_clears_the_cookie(self):
        """Regressão: sair da conta respondia 500 porque a resposta usava uma variável que não existia."""
        client = self.login('plano')
        host, port = self.server.server_address
        req = Request(f'http://{host}:{port}/api/logout', data=b'{}', headers={'Content-Type': 'application/json'})
        with client.open(req, timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertIn('Max-Age=0', response.headers['Set-Cookie'])
        self.assertEqual(self.request(client, 'state')[0], 401, 'a sessão deixou de valer')

    def test_cost_audit_entities_stay_hidden_without_the_page(self):
        self.request(self.admin, 'cost-plan', dict(values={'30': 10}))
        names = self.request(self.admin, 'history')[1]['options']['entity']
        self.assertIn('Custo planejado', names)
        pages = json.dumps(dict(pages=['curve', 'history'], utilities=[]))
        with self.store.db(True, actor='Teste') as db:
            db.execute("UPDATE users SET access=? WHERE name='admin'", (pages,))
        names = self.request(self.login('admin'), 'history')[1]['options']['entity']
        self.assertNotIn('Custo planejado', names)
        self.assertNotIn('Custos e materiais', names)


if __name__ == '__main__':
    unittest.main()
