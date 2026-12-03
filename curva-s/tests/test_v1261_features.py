"""12.6.1: confiabilidade a partir de O.S., diagnóstico de e-mail e padronização geral pela API."""
import http.cookiejar
import json
import socketserver
import tempfile
import threading
import unittest
from datetime import datetime
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener

import mailer
import planning
import reliability
import storage
from app import API, BoundedServer, Store
from excel_preview import review_excel, use_bundled_reader


class Quiet(API):
    def log_message(self, *args):
        pass


def workbook(rows, header=('Cod O.S.', 'Cod.Eqp/CC/Agd', 'Oficina', 'Motivo', 'Cab. - Agente', 'Data de Entrada',
                           'Data de Comunicação', 'Data de Previsão', 'Data de Saída', 'Observação')):
    use_bundled_reader()
    from openpyxl import Workbook
    book = Workbook()
    sheet = book.active
    sheet.append([None] * 3)
    sheet.append([None, *header])
    for row in rows:
        sheet.append([None, *row])
    data = BytesIO()
    book.save(data)
    return data.getvalue()


ROWS = [
    # O.S., equipamento, oficina, motivo, agente, entrada, comunicação, previsão, saída, observação
    ('1', '10', 'OFICINA CAMPO', 'MANUTENCAO CORRETIVA NAO PLANEJADA', 'FALHA MECANICA', datetime(2026, 3, 1, 8), datetime(2026, 3, 1, 7),
     None, datetime(2026, 3, 1, 18), 'SISTEMA COMPROMETIDO: MOTOR  CAUSA DA FALHA: QUEBRA  SC/AF:  BACKLOG(HH): 04:30 STATUS DA ATIVIDADE: OK'),
    # Duas O.S. simultâneas no mesmo equipamento: 08h-20h e 12h-16h. Parada real 12 h, não 16 h.
    ('2', '20', 'OFICINA INTERNA', 'MANUTENCAO PREVENTIVA PLANEJADA', 'REVISAO GERAL', datetime(2026, 3, 2, 8), None, None,
     datetime(2026, 3, 2, 20), ''),
    ('3', '20', 'OFICINA INTERNA', 'MANUTENCAO CORRETIVA NAO PLANEJADA', 'FALHA ELETRICA', datetime(2026, 3, 2, 12), None, None,
     datetime(2026, 3, 2, 16), 'SISTEMA COMPROMETIDO: ELETRICO CAUSA DA FALHA: CHICOTE'),
    ('4', '30', 'EM REFORMA', 'MANUTENCAO DE REFORMA (ENTRESSAFRA)', 'REFORMA', datetime(2026, 3, 3, 8), None, None, None, ''),
    ('5', '30', 'OFICINA CAMPO', 'MANUTENCAO CORRETIVA PLANEJADA', 'FOLGA', None, datetime(2026, 3, 5, 9), None, None, ''),
    ('6', '40', 'OFICINA CAMPO', 'MANUTENCAO CORRETIVA NAO PLANEJADA', 'VAZAMENTO', datetime(2026, 3, 4, 8), None, None,
     datetime(2026, 3, 3, 8), ''),   # saída antes da entrada: ignorada
]


class Reliability(unittest.TestCase):
    def reading(self):
        return review_excel(workbook(ROWS), reliability.read_workbook)

    def test_reads_orders_and_the_observation_fields(self):
        reading = self.reading()
        self.assertEqual(len(reading['orders']), 5)
        self.assertEqual(reading['skipped'], 1)
        self.assertIn('saída antes da entrada', reading['issues'][0])
        first = next(order for order in reading['orders'] if order['os'] == '1')
        self.assertEqual((first['workshop'], first['motive'], first['agent']),
                         ('Oficina Campo', 'Manutenção Corretiva Não Planejada', 'Falha Mecânica'))
        self.assertEqual((first['system'], first['cause'], first['backlog_hours']), ('Motor', 'Quebra', 4.5))
        self.assertEqual(first['entered'], '2026-03-01T08:00')

    def test_union_of_simultaneous_orders_and_indicators(self):
        rows = [{**order, 'entered': order['entered'] or None, 'closed': order['closed'] or None} for order in self.reading()['orders']]
        start, end = datetime(2026, 3, 1), datetime(2026, 3, 3)
        result = reliability.compute(rows, reliability.DEFAULT_SETTINGS, datetime(2026, 3, 10), start=start, end=end)
        # Equipamentos com O.S.: 10, 20, 30. Dois dias de calendário = 144 h.
        self.assertEqual((result['equipment'], result['calendar_hours']), (3, 144.0))
        # Parada: 10 h (equip. 10) + 12 h (equip. 20, união) = 22 h; a reforma não conta por padrão.
        self.assertEqual(result['stopped_hours'], 22.0)
        self.assertEqual(result['quality']['overlapping_equipment'], 1)
        self.assertEqual(result['quality']['overlap_hours'], 4.0)
        self.assertEqual(result['failures'], 2)
        self.assertEqual(result['mtbf'], round((144 - 22) / 2, 2))
        self.assertEqual(result['mttr'], 7.0)          # (10 h + 4 h) / 2
        self.assertEqual(result['availability'], round(122 / 144 * 100, 2))
        self.assertEqual(result['backlog']['open'], 1)
        self.assertEqual(result['backlog']['communicated'], 1)

    def test_settings_validation(self):
        with self.assertRaises(ValueError):
            reliability.normalize_settings(dict(failure=[], downtime=['falha'], target_availability=80))
        saved = reliability.normalize_settings(dict(failure=['falha', 'corretiva_planejada'], downtime=['falha'],
                                                    target_availability='85,5', universe='pcm'))
        self.assertEqual(saved['target_availability'], 85.5)


class SMTPHandler(socketserver.StreamRequestHandler):
    """Servidor SMTP mínimo para o teste: aceita qualquer coisa, menos o login 'errado' e o destinatário 'nao@'."""
    def reply(self, text):
        self.wfile.write((text + '\r\n').encode())

    def handle(self):
        self.reply('220 teste ESMTP')
        while True:
            line = self.rfile.readline().decode().strip()
            if not line:
                return
            verb = line.split(' ')[0].upper()
            if verb in ('EHLO', 'HELO'):
                self.wfile.write(b'250-teste\r\n250-AUTH PLAIN\r\n250 OK\r\n')
            elif verb == 'AUTH':
                import base64
                secret = base64.b64decode(line.split(' ')[2]).decode() if len(line.split(' ')) > 2 else ''
                self.reply('535 5.7.8 Authentication unsuccessful' if 'errado' in secret else '235 OK')
            elif verb == 'MAIL':
                self.reply('250 OK')
            elif verb == 'RCPT':
                self.reply('550 5.1.1 recipient rejected' if 'nao@' in line else '250 OK')
            elif verb == 'DATA':
                self.reply('354 go')
                while self.rfile.readline().strip() != b'.':
                    pass
                self.server.delivered += 1
                self.reply('250 queued')
            elif verb == 'RSET':
                self.reply('250 OK')
            elif verb == 'QUIT':
                self.reply('221 bye')
                return
            else:
                self.reply('250 OK')


class MailDiagnose(unittest.TestCase):
    def setUp(self):
        self.server = socketserver.ThreadingTCPServer(('127.0.0.1', 0), SMTPHandler)
        self.server.delivered = 0
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def settings(self, user='pcm', password='certa'):
        return dict(smtp=dict(host='127.0.0.1', port=self.server.server_address[1], security='none', user=user,
                              sender='pcm@empresa.com.br', password=password))

    def test_diagnose_without_sending(self):
        steps = mailer.diagnose(self.settings(), 'chefe@empresa.com.br')
        self.assertTrue(all(step['ok'] for step in steps), steps)
        self.assertEqual([step['step'] for step in steps][-2:], ['Remetente', 'Destinatário'])
        self.assertEqual(self.server.delivered, 0)

    def test_send(self):
        steps = mailer.diagnose(self.settings(), 'chefe@empresa.com.br', send=True)
        self.assertEqual(steps[-1]['step'], 'Envio')
        self.assertEqual(self.server.delivered, 1)

    def test_failures_come_with_a_hint(self):
        login = mailer.diagnose(self.settings(password='errado'), 'chefe@empresa.com.br')[-1]
        self.assertFalse(login['ok'])
        self.assertIn('senha', login['hint'])
        rcpt = mailer.diagnose(self.settings(), 'nao@empresa.com.br')[-1]
        self.assertEqual((rcpt['step'], rcpt['ok']), ('Destinatário', False))
        self.assertIn('destinatário', rcpt['hint'])
        self.assertFalse(mailer.diagnose(dict(smtp=dict(host='', sender='', port=25, security='none', user='')))[0]['ok'])


class HTTP(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name) / 'test.sqlite3')
        for name, role in (('admin', 'administrador'), ('chefe', 'encarregado'), ('gestor', 'gestor')):
            self.store.user(name, 'password-test-2026', role)
        conf = storage.default_config()
        conf['equipment'] = [dict(fleet='10', equipment='TRATOR', group='MAQUINAS', **{'class': 'Trator'})]
        conf['resources'] = dict(teams=[dict(id='OFC_MAQUINAS', origin='Mecânica', skills=['Mecânica'], capacity=1)],
                                 people=[dict(id='1', name='JOAO DA SILVA', team='OFC_MAQUINAS')], boxes=[], absences=[])
        with self.store.db(True) as db:
            db.execute('UPDATE settings SET data=?', (storage.encode(conf),))
        server = BoundedServer(('127.0.0.1', 0), Quiet)
        server.store, server.secure = self.store, False
        server.planning, server.login_lock, server.attempts = planning.SimulationWorker(self.store), threading.Lock(), {}
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.url = f'http://127.0.0.1:{server.server_port}'

    def request(self, client, route, payload=None, raw=None, headers=None):
        data = raw if raw is not None else (None if payload is None else json.dumps(payload).encode())
        kind = 'application/octet-stream' if raw is not None else 'application/json'
        request = Request(self.url + '/api/' + route, data=data, headers={'Content-Type': kind, 'Origin': self.url, **(headers or {})})
        try:
            with client.open(request, timeout=20) as response:
                return response.status, json.load(response)
        except HTTPError as error:
            with error:
                return error.code, json.load(error)

    def login(self, name):
        client = build_opener(ProxyHandler({}), HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.assertEqual(self.request(client, 'login', dict(user=name, password='password-test-2026'))[0], 200)
        return client

    def test_import_flow_and_permissions(self):
        admin, chefe, gestor = self.login('admin'), self.login('chefe'), self.login('gestor')
        data = workbook(ROWS)
        code, body = self.request(admin, 'reliability-preview', raw=data)
        self.assertEqual(code, 200, body)
        review = body['review']
        self.assertEqual((review['inserted'], review['skipped']), (5, 1))
        self.assertEqual(self.request(admin, 'reliability-import', raw=data, headers={'X-Reliability-Review': 'outro'})[0], 409)
        code, body = self.request(admin, 'reliability-import', raw=data, headers={'X-Reliability-Review': review['token']})
        self.assertEqual(code, 200, body)
        # Importar o mesmo arquivo de novo: nada novo, nada duplicado.
        again = self.request(admin, 'reliability-preview', raw=data)[1]['review']
        self.assertEqual((again['inserted'], again['updated'], again['unchanged']), (0, 0, 5))
        code, body = self.request(gestor, 'reliability', dict(preset='custom', start='2026-03-01', end='2026-03-02'))
        self.assertEqual(code, 200, body)
        self.assertEqual(body['report']['failures'], 1)
        self.assertEqual(body['report']['equipment'], 1)
        self.assertEqual(body['report']['quality']['excluded_orders'], 4)
        self.assertEqual(body['report']['groups'][0]['name'], 'MAQUINAS')
        self.assertEqual(body['report']['total_orders'], 1)
        self.assertEqual(body['total'], 5)
        # O encarregado só vê a tela se o administrador liberar; ninguém além de Cadastros importa ou muda critérios.
        self.assertEqual(self.request(chefe, 'reliability', dict(preset='90'))[0], 403)
        self.assertEqual(self.request(chefe, 'reliability-preview', raw=data)[0], 403)
        self.assertEqual(self.request(gestor, 'reliability-settings', dict(settings={}))[0], 403)
        code, body = self.request(admin, 'reliability-settings', dict(settings=dict(failure=['falha'], downtime=['falha'],
                                                                                   target_availability=90, universe='os')))
        self.assertEqual((code, body['settings']['target_availability']), (200, 90.0))
        self.assertEqual(self.request(admin, 'reliability-clear', dict(confirmed=True))[1]['removed'], 5)

    def test_mail_test_route(self):
        admin, gestor = self.login('admin'), self.login('gestor')
        self.assertEqual(self.request(gestor, 'mail-test', dict(action='diagnose'))[0], 403)
        code, body = self.request(admin, 'mail-test', dict(action='diagnose'))
        self.assertEqual(code, 200, body)
        self.assertFalse(body['ok'])           # sem servidor configurado
        self.assertEqual(body['steps'][0]['step'], 'Configuração')
        self.assertEqual(self.request(admin, 'mail-test', dict(action='send', email='não é e-mail'))[0], 422)

    def test_general_names_through_the_api(self):
        admin = self.login('admin')
        preview = self.request(admin, 'names', dict(action='preview'))[1]
        kinds = {row['kind'] for row in preview['changes']}
        self.assertTrue({'person', 'team', 'group'} <= kinds, kinds)
        keep = [['person', 'JOAO DA SILVA']]
        code, body = self.request(admin, 'names', dict(action='apply', revision=preview['revision'], confirmed=True, keep=keep))
        self.assertEqual(code, 200, body)
        state = self.request(admin, 'state')[1]
        resources = state['config']['resources']
        self.assertEqual(resources['people'][0]['name'], 'JOAO DA SILVA')        # recusado: fica como estava
        self.assertEqual(resources['teams'][0]['name'], 'Máquinas')
        self.assertEqual(resources['teams'][0]['id'], 'OFC_MAQUINAS')
        self.assertEqual(state['config']['equipment'][0]['group'], 'Máquinas')
        self.assertFalse(self.request(admin, 'names', dict(action='preview'))[1]['pending'])


if __name__ == '__main__':
    unittest.main()


class BacklogWindow(unittest.TestCase):
    def test_end_follows_the_shifts_and_the_crew(self):
        import routine_maintenance as routine
        calendar = storage.default_config()['calendar']      # 07:30–11:30 e 12:30–16:30, segunda a sexta
        one = routine.backlog_window(calendar, '2026-12-01T07:30', 4)
        self.assertEqual((one['end'], one['multi_shift']), ('2026-12-01T11:30', False))
        crew = routine.backlog_window(calendar, '2026-12-01T07:30', 12, 3)
        self.assertEqual(crew['end'], '2026-12-01T11:30')
        weekend = routine.backlog_window(calendar, '2026-12-04T15:00', 6)       # sexta 15h → segunda
        self.assertEqual((weekend['end'], weekend['multi_shift']), ('2026-12-07T13:00', True))
        sunday = routine.backlog_window(calendar, '2026-11-29T07:30', 1)
        self.assertEqual(sunday['start'], '2026-11-30T07:30')
        for bad in ((0, 1), (3000, 1), (4, 0)):
            with self.assertRaises(ValueError):
                routine.backlog_window(calendar, '2026-12-01T07:30', *bad)


class OfficeAssets(HTTP):
    PNG = (b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89'
           b'\x00\x00\x00\rIDATx\x9cc\xf8\xcf\xc0\xf0\x1f\x00\x05\x00\x01\xff\x89\x99=\x1d\x00\x00\x00\x00IEND\xaeB`\x82')

    def test_upload_use_and_delete(self):
        import base64
        admin, gestor = self.login('admin'), self.login('gestor')
        data = 'data:image/png;base64,' + base64.b64encode(self.PNG).decode()
        self.assertEqual(self.request(gestor, 'office-asset', dict(action='upload', label='X', data=data))[0], 403)
        self.assertEqual(self.request(admin, 'office-asset', dict(action='upload', label='SVG', data=base64.b64encode(b'<svg/>').decode()))[0], 422)
        code, body = self.request(admin, 'office-asset', dict(action='upload', label='Reboque laranja', data=data))
        self.assertEqual(code, 200, body)
        ident = body['id']
        with gestor.open(self.url + '/api/office-asset?id=' + ident) as response:
            self.assertEqual((response.headers['Content-Type'], response.read()), ('image/png', self.PNG))
        state = self.request(admin, 'state')[1]
        self.assertIn([ident, 'Reboque laranja'], state['office_assets'])
        looks = dict(classes={'Trator': dict(icon=ident, model='c-grande')},
                     models=[dict(id='c-grande', label='Trator grande', base='tractor', color='#aa3300', scale=[1.4, 1, 1.2])])
        code, body = self.request(admin, 'office-looks', dict(looks=looks, revision=state['revision']))
        self.assertEqual(code, 200, body)
        self.assertEqual(self.request(admin, 'state')[1]['config']['office_looks']['classes']['Trator']['icon'], ident)
        self.assertEqual(self.request(admin, 'office-asset', dict(action='delete', id=ident))[0], 200)
        after = self.request(admin, 'state')[1]['config']['office_looks']
        self.assertEqual(after['classes']['Trator'], dict(model='c-grande'))      # o ícone excluído saiu; o formato ficou
        self.assertEqual(after['models'][0]['scale'], [1.4, 1.0, 1.2])
