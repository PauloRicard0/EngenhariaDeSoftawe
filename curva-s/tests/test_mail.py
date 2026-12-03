"""V6.9.0: e-mails (destinatários, SMTP, agendamento), relatório semanal em PDF e cobrança diária."""
import base64
import email
import json
import os
import shutil
import socket
import socketserver
import subprocess
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
from email import policy
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError
from urllib.request import Request

import mailer
import company_reports
import report
from cryptography.fernet import Fernet
from motor import STATES
from test_scope import FLEETS, ScopeFixture
from test_curva import task
from support import freeze_module

setUpModule, tearDownModule = freeze_module()
from app import today


class StubSmtp(socketserver.ThreadingTCPServer):
    """Servidor SMTP mínimo para o teste: guarda as mensagens recebidas, exige AUTH PLAIN e pode recusar o envio."""
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, login=('relatorios', 'segredo-smtp'), refuse=False):
        self.messages, self.logins, self.login, self.refuse = [], [], login, refuse
        super().__init__(('127.0.0.1', 0), StubHandler)
        threading.Thread(target=self.serve_forever, daemon=True).start()

    @property
    def port(self):
        return self.server_address[1]


class StubHandler(socketserver.StreamRequestHandler):
    def reply(self, text):
        self.wfile.write(text.encode() + b'\r\n')

    def handle(self):
        server, rcpt = self.server, []
        self.reply('220 stub ESMTP')
        for raw in self.rfile:
            line = raw.decode().rstrip('\r\n')
            word = line.upper()
            if word.startswith('EHLO'):
                self.reply('250-stub') if server.login else self.reply('250 stub')
                if server.login:
                    self.reply('250 AUTH PLAIN')
            elif word.startswith('AUTH PLAIN'):
                user, secret = base64.b64decode(line.split()[2]).split(b'\0')[1:]
                good = (user.decode(), secret.decode()) == server.login
                server.logins.append((user.decode(), good))
                self.reply('235 ok' if good else '535 credenciais recusadas')
            elif word.startswith('MAIL FROM'):
                if server.refuse:
                    self.reply('554 envio recusado pelo servidor de teste')
                    continue
                rcpt = []
                self.reply('250 ok')
            elif word.startswith('RCPT TO'):
                rcpt.append(line[8:].strip('<> '))
                self.reply('250 ok')
            elif word == 'DATA':
                self.reply('354 envie')
                body = b''
                for chunk in self.rfile:
                    if chunk == b'.\r\n':
                        break
                    body += chunk
                server.messages.append((rcpt, email.message_from_bytes(body, policy=policy.default)))
                self.reply('250 recebido')
            elif word == 'QUIT':
                self.reply('221 tchau')
                return
            else:
                self.reply('250 ok')


def structurally_valid(pdf):
    """Confere o cabeçalho, a tabela de referências cruzadas e o fim do arquivo, sem depender de bibliotecas."""
    assert pdf.startswith(b'%PDF-1.4') and pdf.rstrip().endswith(b'%%EOF')
    start = int(pdf[pdf.rindex(b'startxref') + 10:].split()[0])
    assert pdf[start:start + 4] == b'xref'
    lines = pdf[start:].split(b'\n')
    count = int(lines[1].split()[1])
    for number in range(1, count):
        offset = int(lines[2 + number][:10])
        assert pdf[offset:].startswith(b'%d 0 obj' % number), number
    return pdf.count(b'/Type /Page ')


def pdf_text(pdf):
    if not shutil.which('pdftotext'):
        return None
    with tempfile.NamedTemporaryFile(suffix='.pdf') as handle:
        handle.write(pdf)
        handle.flush()
        return subprocess.run(['pdftotext', '-layout', handle.name, '-'], capture_output=True, text=True, check=True).stdout


class Mail(ScopeFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        vault = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(mailer.smtp_secret, 'vault', return_value=vault))
        self.enterContext(mock.patch.dict(os.environ, {'PCM_SMTP_VAULT_KEY': Fernet.generate_key().decode()}))
        self.smtp = StubSmtp()
        self.addCleanup(self.smtp.server_close)
        self.addCleanup(self.smtp.shutdown)

    def configuration(self, **changes):
        mail = dict(enabled=True, link='http://oficina:8080', weekly=dict(weekday=0, hour=7), daily=dict(hour=7, weekdays_only=True),
                    smtp=dict(host='127.0.0.1', port=self.smtp.port, security='none', user='relatorios', sender='pcm@exemplo.com.br',
                              password='segredo-smtp'),
                    recipients=[dict(name='Maria Souza', email='maria@exemplo.com.br', groups=['A'], reports=['weekly', 'daily']),
                                dict(name='João Lima', email='joao@exemplo.com.br', groups=['b'], reports=['daily']),
                                dict(name='Gerência', email='gerencia@exemplo.com.br', groups=[], corporate=True, reports=['weekly'])])
        return mail | changes

    def save(self, client=None, expect=200, **changes):
        client = client or self.admin
        current = self.request(client, 'state')[1]['mail']
        status, body = self.request(client, 'mail', dict(mail=self.configuration(**changes), revision=current['revision']))
        self.assertEqual(status, expect, body)
        return body

    def log(self, count=1, wait=10):
        deadline = time.time() + wait
        while time.time() < deadline:
            entries = self.request(self.admin, 'state')[1]['mail']['log']
            if len(entries) >= count:
                return entries
            time.sleep(0.1)
        self.fail(f'o registro de envio não chegou a {count} entradas: {entries}')

    # -- cadastro ----------------------------------------------------------------------------------------------------------
    def test_rotation_retires_only_the_previous_committed_credential(self):
        self.save()
        with self.store.db() as db:
            old=mailer.load(db)[0]['smtp']['secret_ref']
        old_file=mailer.smtp_secret.vault()/old
        self.assertNotIn('segredo-smtp',old_file.read_text(encoding='utf-8'))
        with self.assertRaisesRegex(RuntimeError,'rollback'):
            with self.store.db(True,actor='Teste') as db:
                payload=self.configuration(smtp=self.configuration()['smtp']|{'password':'substituta'})
                mailer.save(db,{'mail':payload,'revision':mailer.load(db)[1]},self.groups(db))
                raise RuntimeError('rollback')
        with self.store.db() as db:
            self.assertEqual(mailer.load(db)[0]['smtp']['secret_ref'],old)
            self.assertEqual(db.execute('SELECT count(*) FROM pcm_smtp_secret_retired').fetchone()[0],0)
        self.assertTrue(old_file.exists())
        self.save(smtp=self.configuration()['smtp']|{'password':'nova-credencial'})
        with self.store.db(True,actor='Teste') as db:
            db.execute("UPDATE pcm_smtp_secret_retired SET retire_after='2000-01-01T00:00:00+00:00'")
            mailer.retire_credentials(db)
            self.assertEqual(mailer.password_of(mailer.load(db)[0]),'nova-credencial')
        self.assertFalse(old_file.exists())

    def test_expired_smtp_claim_requires_conciliation_without_resending(self):
        timestamp=(datetime.now(timezone.utc)-timedelta(minutes=30)).isoformat(timespec='seconds')
        with self.store.db(True,actor='Teste') as db:
            db.execute("INSERT INTO pcm_mail_delivery VALUES('weekly','2026-W10','maria@exemplo.com.br','pending',1,?)",(timestamp,))
        mailer.tick(self.store,sender=lambda *args:self.fail('O agendador reenviou uma entrega incerta.'))
        mail=self.request(self.admin,'state')[1]['mail']
        attention=mail['delivery_attention']
        self.assertEqual([row['status'] for row in attention],['uncertain'])
        payload={**attention[0],'action':'reconcile','decision':'confirm_sent','reason':'Conferido no serviço SMTP'}
        self.assertEqual(self.request(self.admin,'mail-test',payload)[0],200)
        with self.store.db() as db:
            self.assertEqual(mailer.delivery_attention(db),[])
            self.assertEqual(db.execute('SELECT status,attempts FROM pcm_mail_delivery').fetchone()[:],('sent',1))

    def test_unavailable_secret_storage_preserves_existing_configuration(self):
        self.save()
        before = self.request(self.admin, 'state')[1]['mail']
        with mock.patch.object(mailer.smtp_secret, 'vault', side_effect=PermissionError('internal path')):
            result = self.save(expect=503, smtp=self.configuration()['smtp'] | {'password':'nova-credencial'})
        self.assertEqual(result['code'], 'SMTP_SECRET_UNAVAILABLE')
        self.assertIn('conta do servidor', result['error'])
        self.assertNotIn('internal path', result['error'])
        self.assertEqual(self.request(self.admin, 'state')[1]['mail']['revision'], before['revision'])

    def test_settings_are_validated_saved_hidden_from_everyone_else_and_audited(self):
        state = self.request(self.admin, 'state')[1]
        self.assertEqual((state['mail']['enabled'], state['mail']['recipients'], state['mail']['revision']), (False, [], 0))
        for name in ('livre', 'classe', 'grupoa'):
            self.assertNotIn('mail', self.request(self.login(name), 'state')[1], name)
        self.assertIn('mail', self.request(self.login('plano'), 'state')[1])
        change = dict(mail=self.configuration(), revision=0)
        self.assertEqual(self.request(self.login('livre'), 'mail', change)[0], 403)
        base = self.configuration()
        recipient = base['recipients'][0]
        for invalid in (dict(enabled='sim'), dict(enabled=True, recipients=[]),
                        dict(smtp=base['smtp'] | dict(host='')), dict(smtp=base['smtp'] | dict(host='com espaço')),
                        dict(smtp=base['smtp'] | dict(port=0)), dict(smtp=base['smtp'] | dict(port='abc')),
                        dict(smtp=base['smtp'] | dict(security='ssh')), dict(smtp=base['smtp'] | dict(sender='sem-arroba')),
                        dict(smtp=base['smtp'] | dict(password='a\nb')), dict(link='ftp://oficina'),
                        dict(weekly=dict(weekday=7, hour=7)), dict(weekly=dict(weekday=0, hour=24)),
                        dict(daily=dict(hour=7)), dict(recipients='maria'), dict(recipients=[recipient, dict(recipient, name='Outra')]),
                        dict(recipients=[dict(recipient, email='maria@')]), dict(recipients=[dict(recipient, reports=[])]),
                        dict(recipients=[dict(recipient, reports=['mensal'])]), dict(recipients=[dict(recipient, groups=['Z'])]),
                        dict(recipients=[dict(recipient, name='N' * 81)]),
                        dict(recipients=[dict(recipient, email=f'p{n}@exemplo.com') for n in range(51)])):
            self.assertEqual(self.request(self.admin, 'mail', dict(change, mail=base | invalid))[0], 422, invalid)
        self.assertEqual(self.request(self.admin, 'mail', change | dict(revision=3))[0], 409)
        self.assertEqual(self.request(self.admin, 'mail', change)[0], 200)
        self.assertEqual(self.request(self.admin, 'mail', change)[0], 409)
        saved = self.request(self.admin, 'state')[1]
        mail = saved['mail']
        self.assertEqual(mail['revision'], 1)
        self.assertEqual([(item['email'], item['groups']) for item in mail['recipients']],
                         [('maria@exemplo.com.br', ['A']), ('joao@exemplo.com.br', ['B']), ('gerencia@exemplo.com.br', [])])
        # A senha nunca volta para a tela nem aparece no estado ou no histórico.
        self.assertTrue(mail['smtp']['has_password'])
        self.assertNotIn('password', mail['smtp'])
        self.assertNotIn('segredo-smtp', json.dumps(saved))
        events = self.request(self.admin, 'history?entity=E-mails+e+relat%C3%B3rios')[1]['events']
        self.assertEqual(len(events), 1)
        detail = self.request(self.admin, f"history/detail?id={events[0]['id']}")[1]
        self.assertNotIn('segredo-smtp', json.dumps(detail))
        self.assertEqual(detail['after_data']['smtp']['password'], '(definida)')
        # Salvar sem senha mantém a gravada; limpar a remove; a variável de ambiente prevalece.
        self.save(smtp=self.configuration()['smtp'] | dict(password='', port=self.smtp.port + 0, user='outro'))
        with self.store.db() as db:
            self.assertEqual(mailer.password_of(mailer.load(db)[0]), 'segredo-smtp')
            self.assertNotIn('segredo-smtp', db.execute('SELECT data FROM mail_settings').fetchone()[0])
            self.assertEqual(mailer.load(db)[0]['smtp']['user'], 'outro')
        self.save(smtp=self.configuration()['smtp'] | dict(password='', clear_password=True))
        with self.store.db() as db:
            settings = mailer.load(db)[0]
            self.assertEqual(settings['smtp']['password'], '')
            with mock.patch.dict(os.environ, {'PCM_SMTP_PASSWORD': 'do-ambiente'}):
                self.assertEqual(mailer.password_of(settings), 'do-ambiente')
                self.assertTrue(mailer.public(db)['smtp']['password_from_env'])
        # O cadastro geral não leva os e-mails: o estado de quem só consulta e a configuração geral não os têm.
        self.assertNotIn('maria@exemplo.com.br', json.dumps(self.request(self.login('livre'), 'state')[1]))

    def test_enabling_after_the_scheduled_hour_does_not_send_retroactively(self):
        monday = datetime.combine(today() - timedelta(days=today().weekday()), datetime.min.time()).replace(hour=9)
        calls = []
        sender = lambda settings, to, subject, body, pdf=None: calls.append((to, subject, bool(pdf)))
        with self.store.db(True, actor='teste') as db:
            mailer.save(db, dict(mail=self.configuration(), revision=0), self.groups(db), observed=monday)
        self.assertEqual(mailer.tick(self.store, monday, sender), [])
        self.assertEqual(calls, [])
        tuesday = monday + timedelta(days=1, hours=-1)
        ran = mailer.tick(self.store, tuesday, sender)
        self.assertEqual([kind for kind, _ in ran], ['daily'])

    def groups(self, db):
        import app
        return app.known_values(db, self.store, self.store.config(db)[0])['groups']

    # -- envio ------------------------------------------------------------------------------------------------------------
    def test_connection_test_reaches_the_server_and_is_logged(self):
        self.save()
        self.assertEqual(self.request(self.admin, 'mail-send', dict(action='test', email='desconhecido@exemplo.com'))[0], 422)
        self.assertEqual(self.request(self.login('livre'), 'mail-send', dict(action='test', email='maria@exemplo.com.br'))[0], 403)
        self.assertEqual(self.request(self.admin, 'mail-send', dict(action='test', email='MARIA@exemplo.com.br'))[0], 200)
        rcpt, message = self.smtp.messages[0]
        self.assertEqual((rcpt, message['Subject'], message['From']), (['maria@exemplo.com.br'], 'Teste de envio do PCM', 'pcm@exemplo.com.br'))
        self.assertEqual(self.smtp.logins, [('relatorios', True)])
        entry = self.log()[0]
        self.assertEqual((entry['kind'], entry['status'], entry['recipient']), ('test', 'sent', 'maria@exemplo.com.br'))
        # Senha errada: a tela recebe o motivo e o registro guarda a falha, sem a senha.
        self.save(smtp=self.configuration()['smtp'] | dict(password='errada'))
        status, body = self.request(self.admin, 'mail-send', dict(action='test', email='maria@exemplo.com.br'))
        self.assertEqual(status, 422)
        self.assertIn('Não foi possível enviar', body['error'])
        failed = self.log(2)[0]
        self.assertEqual(failed['status'], 'failed')
        self.assertNotIn('errada', json.dumps(failed))
        self.assertEqual(len(self.smtp.messages), 1)
        # Servidor fora do ar vira falha registrada, não erro 500.
        closed = socket.socket()
        closed.bind(('127.0.0.1', 0))
        port = closed.getsockname()[1]
        closed.close()
        self.save(smtp=self.configuration()['smtp'] | dict(port=port))
        self.assertEqual(self.request(self.admin, 'mail-send', dict(action='test', email='maria@exemplo.com.br'))[0], 422)

    def test_weekly_pdf_and_daily_collection_go_only_to_who_chose_them(self):
        self.save()
        self.assertEqual(self.request(self.admin, 'mail-send', dict(action='mensal'))[0], 422)
        self.assertEqual(self.request(self.admin, 'mail-send', dict(action='weekly'))[1], {'ok': True, 'started': True})
        entries = self.log(2)
        self.assertEqual(sorted(entry['recipient'] for entry in entries), ['gerencia@exemplo.com.br', 'maria@exemplo.com.br'])
        self.assertTrue(all(entry['kind'] == 'weekly' and entry['status'] == 'sent' for entry in entries))
        sent = {rcpt[0]: message for rcpt, message in self.smtp.messages}
        self.assertEqual(set(sent), {'maria@exemplo.com.br', 'gerencia@exemplo.com.br'})
        for address, message in sent.items():
            attachments = list(message.iter_attachments())
            self.assertEqual([item.get_content_type() for item in attachments], ['application/pdf'], address)
            pdf = attachments[0].get_content()
            self.assertGreaterEqual(structurally_valid(pdf), 1)
            self.assertIn('Relatório semanal da manutenção', message['Subject'])
            body = message.get_body().get_content()
            self.assertIn('Planejado até hoje', body)
            self.assertIn('http://oficina:8080', body)
            text = pdf_text(pdf)
            if text:
                self.assertIn('Relatório semanal da manutenção', text)
                self.assertEqual('Grupos: A' in text, address == 'maria@exemplo.com.br')
        self.assertIn('Grupos: A', sent['maria@exemplo.com.br'].get_body().get_content())
        self.smtp.messages.clear()
        # Cobrança: cada pessoa recebe só os grupos dela; quem não escolheu não recebe.
        deadline = time.time() + 10
        while mailer.LOCK.locked() and time.time() < deadline:
            time.sleep(0.05)
        self.assertEqual(self.request(self.admin, 'mail-send', dict(action='daily'))[1]['started'], True)
        self.log(4)
        daily = {rcpt[0]: message.get_body().get_content() for rcpt, message in self.smtp.messages}
        self.assertEqual(set(daily), {'maria@exemplo.com.br', 'joao@exemplo.com.br'})
        self.assertIn('Frota 0', daily['maria@exemplo.com.br'])
        self.assertNotIn('Frota 30', daily['maria@exemplo.com.br'])
        self.assertIn('Frota 30', daily['joao@exemplo.com.br'])
        self.assertNotIn('Frota 0 ', daily['joao@exemplo.com.br'])
        self.assertIn('Atrasos sem nova data prometida', daily['maria@exemplo.com.br'])
        self.assertIn('Sem apontamento há 16 h úteis', daily['maria@exemplo.com.br'])

    def test_a_clean_day_sends_no_collection_and_a_promise_removes_the_item(self):
        self.save()
        for fleet, _, _ in FLEETS:
            key = f'{fleet}|1'
            state = self.request(self.admin, 'state')[1]
            self.assertEqual(self.historical_report(self.admin, dict(id=key, version=0, status=STATES[2], pct=100, owner='Equipe',
                                                                      actual_start=state['today'], actual_end=state['today']))[0], 200, key)
        data = report.build(self.store)
        self.assertEqual((data['delays'], data['uncommitted'], data['stale']), (0, [], []))
        self.assertIsNone(report.daily_text(data))
        self.assertIsNotNone(report.weekly_text(data))
        outcome = mailer.dispatch(self.store, 'daily')
        self.assertEqual((outcome['sent'], outcome['skipped'], outcome['failed']), (0, 2, 0))
        self.assertEqual({entry['status'] for entry in self.log(2)}, {'skipped'})
        self.assertEqual(self.smtp.messages, [])

    def test_refused_delivery_is_logged_and_retried_by_the_scheduler(self):
        self.save()
        self.smtp.refuse = True
        monday = datetime.combine(today() - timedelta(days=today().weekday()), datetime.min.time()).replace(hour=8)
        with self.store.db(True, actor='teste') as db:                        # simula que o agendamento ainda não passou
            db.execute("DELETE FROM mail_state")
        calls = []

        def refuse(settings, to, subject, body, pdf=None):
            calls.append((to, subject))
            raise mailer.smtplib.SMTPSenderRefused(554, 'recusado', 'pcm@exemplo.com.br')
        first = mailer.tick(self.store, monday, refuse)
        self.assertEqual([(kind, outcome['failed']) for kind, outcome in first], [('weekly', 2), ('daily', 2)])
        self.assertEqual(mailer.tick(self.store, monday + timedelta(minutes=10), refuse), [])
        again = mailer.tick(self.store, monday + timedelta(minutes=16), refuse)
        self.assertEqual(len(again), 2)
        for minutes in (32, 48):
            mailer.tick(self.store, monday + timedelta(minutes=minutes), refuse)
        # Depois de quatro tentativas o sistema para de insistir naquele período.
        self.assertEqual(mailer.tick(self.store, monday + timedelta(minutes=64), refuse), [])
        total = len(calls)
        self.assertEqual(total, 4 * 4)
        # Quando o envio funciona, o período é marcado e não repete.
        monday2 = monday + timedelta(days=7)
        sent = []
        ok = lambda settings, to, subject, body, pdf=None: sent.append(to)
        self.assertEqual([kind for kind, _ in mailer.tick(self.store, monday2, ok)], ['weekly', 'daily'])
        self.assertEqual(mailer.tick(self.store, monday2 + timedelta(minutes=1), ok), [])
        self.assertEqual(mailer.tick(self.store, monday2 + timedelta(hours=3), ok), [])
        # Sábado e domingo não recebem cobrança; fora do horário também não.
        saturday = monday2 + timedelta(days=5)
        self.assertEqual(mailer.tick(self.store, saturday, ok), [])
        self.assertEqual(mailer.tick(self.store, monday2 + timedelta(days=1, hours=-2), ok), [])
        self.assertEqual([kind for kind, _ in mailer.tick(self.store, monday2 + timedelta(days=1), ok)], ['daily'])

    def test_partial_failure_retries_only_the_failed_recipient(self):
        self.save()
        calls = []
        failed = 'gerencia@exemplo.com.br'

        def sender(settings, to, subject, body, pdf):
            calls.append(to)
            if to == failed and calls.count(failed) == 1:
                raise mailer.smtplib.SMTPDataError(451, 'temporary')

        edition = '2026-W48'
        self.assertEqual(mailer.dispatch(self.store,'weekly',sender=sender,edition=edition)['failed'],1)
        self.assertEqual(mailer.dispatch(self.store,'weekly',sender=sender,edition=edition)['sent'],1)
        self.assertEqual(calls,['maria@exemplo.com.br',failed,failed])

    def test_legacy_implicit_global_recipient_is_suspended(self):
        settings = self.configuration()
        recipient = settings['recipients'][-1]
        recipient.pop('corporate')
        self.save(expect=422,recipients=[recipient])
        settings['recipients'] = [recipient]
        with self.store.db(True) as db:
            db.execute('INSERT INTO mail_settings VALUES(1,?,1)',(json.dumps(settings),))
        calls = []
        self.assertEqual(mailer.dispatch(self.store,'weekly',sender=lambda *args:calls.append(args))['sent'],0)
        self.assertEqual(calls,[])

    def test_disabled_settings_send_nothing(self):
        self.save(enabled=False)
        monday = datetime.combine(today() - timedelta(days=today().weekday()), datetime.min.time()).replace(hour=8)
        self.assertEqual(mailer.tick(self.store, monday, lambda *args, **kwargs: self.fail('não deveria enviar')), [])

    # -- relatório e PDF -------------------------------------------------------------------------------------------
    def test_report_builds_from_the_same_numbers_as_the_screens(self):
        self.register_arrivals('0')
        self.assertEqual(self.request(self.admin, 'actual', dict(id='0|1', version=0, status=STATES[1], pct=50, owner='Equipe',
                                                                  actual_start=str(today()), block_kind='Box ocupado'))[0], 200)
        data = report.build(self.store)
        state = self.request(self.admin, 'state')[1]
        ids = [row['id'] for row in state['baseline']['plan']['rows']]
        physical = self.request(self.admin, 'physical', dict(ids=ids, cut=state['today'], snapshot=state['snapshot'], by_group=True, forecast=True))[1]
        planned = sum(hours for day, hours in physical['planned'].items() if day <= state['today'])
        self.assertAlmostEqual(data['planned_pct'], 100 * planned / physical['denominator'], places=6)
        self.assertAlmostEqual(data['real_pct'], 100 * sum(physical['real'].values()) / physical['denominator'], places=6)
        self.assertNotIn('forecast', data)
        self.assertNotIn('forecast', physical)
        self.assertEqual([item['group'] for item in data['ranking']], sorted(physical['groups'], key=lambda g: (
            physical['groups'][g]['realized_hours'] - physical['groups'][g]['planned_hours'], g)))
        self.assertAlmostEqual(sum(item['impact_pp'] for item in data['ranking']), data['deviation_pp'], places=6)
        self.assertEqual(data['causes'][-1]['cumulative'], 100.0)
        self.assertEqual([item['cause'] for item in data['causes']][0], report.freshness.NO_UPDATE)
        self.assertIn('Box ocupado', {item['cause'] for item in data['causes']})
        only_b = report.build(self.store, ['b'])
        self.assertEqual([item['group'] for item in only_b['ranking']], ['B'])
        self.assertEqual(only_b['scope'], ['b'])
        self.assertEqual({item['fleet'] for item in only_b['stale']}, {'30', '40'})
        self.assertTrue(report.build(self.store, ['inexistente'])['empty'])

    def test_pdf_download_is_valid_scoped_and_not_for_limited_accounts(self):
        def fetch(client, query=''):
            host, port = self.server.server_address
            try:
                with client.open(f'http://{host}:{port}/api/report.pdf{query}', timeout=20) as response:
                    return response.status, response.headers, response.read()
            except Exception as error:
                return error.code, error.headers, error.read()
        status, headers, pdf = fetch(self.admin)
        self.assertEqual((status, headers['Content-Type']), (200, 'application/pdf'))
        self.assertRegex(headers['Content-Disposition'], r'attachment; filename="relatorio-semanal-\d{4}-\d{2}-\d{2}\.pdf"')
        self.assertGreaterEqual(structurally_valid(pdf), 1)
        text = pdf_text(pdf)
        if text:
            for expected in ('Curva S física', 'Grupos por impacto na Curva S', 'Causas do atraso', 'Datas prometidas e cobrança'):
                self.assertIn(expected, text)
        only = fetch(self.admin, '?group=B')[2]
        if text:
            self.assertIn('Grupos: B', pdf_text(only))
        for name in ('grupoa', 'avulsa', 'classe'):
            self.assertEqual(fetch(self.login(name))[0], 403, name)
        self.assertEqual(fetch(self.login('livre'))[0], 200)
        self.assertEqual(fetch(build_anonymous())[0], 401)

    def test_pdf_current_cut_uses_filtered_approved_denominator_and_shows_extras(self):
        extra=task('55', group='A', backlog=20)
        with self.store.db(True, actor='Preparação') as db:
            db.execute('INSERT INTO activity VALUES(?,?,?,?)',
                       (extra['id'], extra['fleet'], extra['stage'], json.dumps(extra)))
            db.execute('INSERT INTO actual VALUES(?,?,?)',
                       (extra['id'], 1, json.dumps(dict(status=STATES[1], pct=50, actual_start=str(today())))))
        state=self.request(self.admin, 'state')[1]
        query=dict(ids=['0|1', extra['id']], cut=state['today'], snapshot=state['snapshot'],
                   filters={'group':'A','class':'Colhedoras','search':'Filtro de teste'})
        status, model=self.request(self.admin, 'physical', query)
        self.assertEqual(status,200)
        data=report.build(self.store,ids=query['ids'], snapshot=query['snapshot'], filters=query['filters'])
        self.assertEqual(data['denominator'],model['denominator'])
        self.assertEqual(data['extra_hours'],20)
        self.assertEqual(data['extra_realized'],10)
        self.assertEqual(data['real_pct'],0)
        self.assertEqual({item['group'] for item in data['ranking']},{'A'})
        host, port = self.server.server_address
        def download(client, payload):
            request=Request(f'http://{host}:{port}/api/report.pdf', data=json.dumps(payload).encode(),
                            headers={'Content-Type':'application/json'})
            try:
                with client.open(request, timeout=20) as response:
                    return response.status, response.read()
            except HTTPError as error:
                return error.code, error.read()
        status, pdf=download(self.admin,query)
        self.assertEqual(status,200)
        self.assertGreaterEqual(structurally_valid(pdf),1)
        text=pdf_text(pdf)
        if text:
            for value in ('Filtro de teste','Execução adicional','10,0 h equivalentes'):
                self.assertIn(value,text)
        self.assertEqual(download(self.login('grupoa'),query)[0],403)
        self.assertEqual(download(self.admin,{**query,'snapshot':[None,0]})[0],409)
        self.assertEqual(download(self.admin,{**query,'cut':str(today()-timedelta(days=1))})[0],409)
        summary, summary_pdf=company_reports.packet(self.store,'company',[],report.office_now())
        self.assertIn('compromisso aprovado',summary)
        self.assertIn('1 etapa(s) adicional(is)',summary)
        self.assertGreaterEqual(structurally_valid(summary_pdf),1)

    def test_pdf_handles_accents_long_names_and_many_rows(self):
        import pdf_report
        data = report.build(self.store)
        data['ranking'] = [dict(data['ranking'][0], group='Equipamentos de transbordo e açúcar «ç» ' * 4)] * 40
        data['uncommitted'] = [dict(fleet=str(n), stage='02', group='Ação', days_late=n, hours=12.5, owner='José da Conceição', id=f'{n}|2',
                                    cause='x', source='nenhum', commitment=None, promised='', stale=False) for n in range(120)]
        pdf = pdf_report.render(data, 'http://oficina:8080/?a=(1)')
        self.assertGreaterEqual(structurally_valid(pdf), 3)
        text = pdf_text(pdf)
        if text:
            self.assertIn('José da Conceição', text)
            self.assertIn('e mais 105 etapa(s)', text)
        self.assertEqual(pdf_report.text_width('é', 10), pdf_report.text_width('e', 10))
        self.assertTrue(pdf_report.fit('x' * 500, 8, 100).endswith('…'))
        empty = pdf_report.render(report.build(self.store, ['inexistente']))
        self.assertEqual(structurally_valid(empty), 1)


def build_anonymous():
    import http.cookiejar
    from urllib.request import HTTPCookieProcessor, build_opener
    return build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))


if __name__ == '__main__':
    unittest.main()
