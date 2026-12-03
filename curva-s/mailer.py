"""E-mails do PCM: destinatários, o que cada um recebe, agendamento e envio por SMTP (só biblioteca padrão).

Dois envios existem:

* `weekly`: relatório semanal com o PDF em anexo e um resumo no corpo da mensagem;
* `daily`: cobrança diária (atrasos sem nova data prometida, datas vencidas e etapas sem apontamento). Se não há nada a
  cobrar, nada é enviado e o registro mostra "sem pendências".

O cadastro de e-mail fica em `mail_settings`. A senha fica no perfil da conta do serviço ou em `PCM_SMTP_PASSWORD`.
"""
import json
import logging
import os
import re
import smtplib
import ssl
import threading
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

import company_reports
import smtp_secret
import pdf_report
import planning
import report
import standards
from audit import record_event

SCHEMA = """
CREATE TABLE IF NOT EXISTS mail_settings (id INTEGER PRIMARY KEY CHECK(id=1), data TEXT NOT NULL, revision INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS mail_log (id INTEGER PRIMARY KEY, stamp TEXT NOT NULL, kind TEXT NOT NULL, recipient TEXT NOT NULL,
    subject TEXT NOT NULL, status TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS mail_state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""
DEFAULTS = dict(enabled=False, link='', smtp=dict(host='', port=587, security='starttls', user='', sender='', password=''),
                shift_hour=6, weekly=dict(weekday=0, hour=7), daily=dict(hour=7, weekdays_only=True), recipients=[])
SECURITY = ('starttls', 'ssl', 'none')
REPORTS = {'weekly': 'Relatório semanal (PDF)', 'daily': 'Cobrança diária'}
REPORTS.update(company_reports.TITLES)
EDITION_SCHEMA = """
CREATE TABLE IF NOT EXISTS pcm_date_change(id INTEGER PRIMARY KEY,stamp TEXT NOT NULL,fleet TEXT NOT NULL,activity TEXT NOT NULL,group_name TEXT NOT NULL,actor TEXT NOT NULL,detail TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS pcm_mail_delivery(kind TEXT NOT NULL,edition TEXT NOT NULL,address TEXT NOT NULL,status TEXT NOT NULL,attempts INTEGER NOT NULL DEFAULT 0,stamp TEXT NOT NULL,PRIMARY KEY(kind,edition,address));
CREATE INDEX IF NOT EXISTS pcm_mail_delivery_attention ON pcm_mail_delivery(status,stamp);
CREATE TABLE IF NOT EXISTS pcm_smtp_secret_retired (reference TEXT PRIMARY KEY, retire_after TEXT NOT NULL);
"""
MAX_RECIPIENTS = 50
LOG_KEPT = 500
LOG_SHOWN = 30
RETRIES = 4
RETRY_MINUTES = 15
PENDING_TIMEOUT = timedelta(minutes=15)
SECRET_RETIRE_DELAY = timedelta(minutes=30)
EMAIL = re.compile(r'[^@\s,;<>"]{1,64}@[^@\s,;<>"]{1,200}\.[^@\s,;<>"]{2,}')
LOCK = threading.Lock()


def utc_stamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def load(db):
    """Configuração gravada completada pelos padrões, e a revisão dela."""
    row = db.execute('SELECT data,revision FROM mail_settings WHERE id=1').fetchone()
    saved = json.loads(row['data']) if row else {}
    merged = {**DEFAULTS, **{key: value for key, value in saved.items() if key in DEFAULTS}}
    for key in ('smtp', 'weekly', 'daily'):
        merged[key] = {**DEFAULTS[key], **(saved.get(key) if isinstance(saved.get(key), dict) else {})}
    merged['recipients'] = list(saved.get('recipients') or [])
    return merged, row['revision'] if row else 0


def migrate_secret(db):
    row = db.execute('SELECT data FROM mail_settings WHERE id=1').fetchone()
    if not row:
        return
    settings = json.loads(row[0])
    smtp = settings.get('smtp', {})
    if smtp.get('password'):
        original = row[0]
        try:
            if not os.environ.get('PCM_SMTP_PASSWORD'):
                smtp['secret_ref'] = smtp_secret.save(smtp['password'])
        except smtp_secret.CredentialUnavailable:
            logging.getLogger('pcm.mail').warning('Migração da credencial SMTP pendente. Configure um segredo gerenciado na conta do serviço.')
            return
        smtp.pop('password')
        db.execute('UPDATE mail_settings SET data=?,revision=revision+1 WHERE id=1 AND data=?',
                   (json.dumps(settings,ensure_ascii=False), original))


def password_of(settings):
    if os.environ.get('PCM_SMTP_PASSWORD'):
        return os.environ['PCM_SMTP_PASSWORD']
    smtp = settings['smtp']
    if smtp.get('secret_ref'):
        return smtp_secret.read(smtp['secret_ref'])
    return smtp.get('password','')


def public(db):
    """O que a tela de Cadastros recebe: tudo, menos a senha."""
    settings, revision = load(db)
    smtp = {key: value for key, value in settings['smtp'].items() if key not in ('password','secret_ref')}
    smtp.update(has_password=bool(settings['smtp'].get('secret_ref') or settings['smtp'].get('password')),
                password_from_env=bool(os.environ.get('PCM_SMTP_PASSWORD')), can_store_password=smtp_secret.can_store())
    log = [dict(row) for row in db.execute('SELECT id,stamp,kind,recipient,subject,status,detail FROM mail_log ORDER BY id DESC LIMIT ?', (LOG_SHOWN,))]
    return {**settings, 'smtp': smtp, 'revision': revision, 'log': log, 'reports': REPORTS,
            'delivery_attention':delivery_attention(db,include_addresses=True)}


def delivery_attention(db, limit=20, *, include_addresses=False):
    """Report ambiguous deliveries. The server-wide health feed omits recipients."""
    before=(datetime.now(timezone.utc)-PENDING_TIMEOUT).isoformat(timespec='seconds')
    rows=db.execute('''SELECT kind,edition,address,attempts,stamp,status FROM pcm_mail_delivery
                       WHERE status='uncertain' OR (status='pending' AND stamp<=?)
                       ORDER BY stamp DESC,kind,edition,address LIMIT ?''',(before,max(1,min(100,int(limit)))))
    return [{key:value for key,value in dict(row, status='uncertain').items() if include_addresses or key!='address'} for row in rows]


def expire_pending(db):
    before=(datetime.now(timezone.utc)-PENDING_TIMEOUT).isoformat(timespec='seconds')
    rows=db.execute("SELECT kind,edition,address FROM pcm_mail_delivery WHERE status='pending' AND stamp<=?",(before,)).fetchall()
    if not rows:
        return
    db.execute("UPDATE pcm_mail_delivery SET status='uncertain' WHERE status='pending' AND stamp<=?",(before,))
    stamp=utc_stamp()
    db.executemany('INSERT INTO mail_log(stamp,kind,recipient,subject,status,detail) VALUES(?,?,?,?,?,?)',
        [(stamp,row['kind'],row['address'],REPORTS.get(row['kind'],row['kind']),'uncertain',
          f"Confirmação da edição {row['edition']} interrompida. Confira a entrega antes de reenviar.") for row in rows])
    db.execute('DELETE FROM mail_log WHERE id NOT IN (SELECT id FROM mail_log ORDER BY id DESC LIMIT ?)',(LOG_KEPT,))
    logging.getLogger('pcm.mail').warning('%d envio(s) SMTP aguardam conciliação de entrega.',len(rows))


def reconcile_delivery(db, payload):
    decision=payload.get('decision')
    raw_reason=payload.get('reason')
    reason=standards.squash(raw_reason) if isinstance(raw_reason,str) else ''
    kind,edition,address=(payload.get(key) for key in ('kind','edition','address'))
    if decision not in ('confirm_sent','close_unverified') or not 3<=len(reason)<=300:
        raise ValueError('Selecione a decisão e informe o motivo, de 3 a 300 caracteres.')
    if not all(isinstance(value,str) and 0<len(value)<=300 for value in (kind,edition,address)):
        raise ValueError('Selecione um envio para conciliar.')
    expire_pending(db)
    saved='sent' if decision=='confirm_sent' else 'closed_unverified'
    row=db.execute("""UPDATE pcm_mail_delivery SET status=?,stamp=?
                       WHERE kind=? AND edition=? AND address=? AND status='uncertain'""",
                   (saved,utc_stamp(),kind,edition,address)).rowcount
    if not row:
        raise planning.Conflict('O envio já foi resolvido ou sua confirmação continua em andamento. Atualize a lista.')
    record_event(db,'Entrega de e-mail',edition,'Conciliou',None,json.dumps(
        dict(tipo=kind,destinatario=address,decisao=saved,motivo=reason),ensure_ascii=False))
    db.execute('INSERT INTO mail_log(stamp,kind,recipient,subject,status,detail) VALUES(?,?,?,?,?,?)',
               (utc_stamp(),kind,address,REPORTS.get(kind,kind),saved,reason))


def _email(value, label):
    address = standards.squash(value)
    if not EMAIL.fullmatch(address):
        raise ValueError(f'Informe {label} como um e-mail válido.')
    return address


def _whole(value, label, low, high):
    if isinstance(value, bool):
        raise ValueError(f'Informe {label}.')
    try:
        number = int(str(value).strip())
    except ValueError:
        raise ValueError(f'Informe {label} como número inteiro.') from None
    if not low <= number <= high:
        raise ValueError(f'{label[0].upper() + label[1:]} deve ficar entre {low} e {high}.')
    return number


def normalize(value, current, groups):
    """Valida a configuração enviada pela tela. `groups` é o vocabulário dos grupos cadastrados."""
    if not isinstance(value, dict):
        raise ValueError('Configuração de e-mail inválida.')
    enabled = value.get('enabled')
    if not isinstance(enabled, bool):
        raise ValueError('Informe se os envios estão ativos.')
    smtp = value.get('smtp') if isinstance(value.get('smtp'), dict) else {}
    host = standards.squash(smtp.get('host'))
    if len(host) > 120 or ' ' in host:
        raise ValueError('Informe o servidor SMTP sem espaços (até 120 caracteres).')
    security = smtp.get('security')
    if security not in SECURITY:
        raise ValueError('Escolha a segurança da conexão: STARTTLS, SSL/TLS ou nenhuma.')
    user = standards.text(smtp.get('user'), 'o usuário do SMTP', limit=120, required=False)
    sender = _email(smtp.get('sender'), 'o remetente') if standards.squash(smtp.get('sender')) else ''
    password = current['smtp'].get('password', '')
    if smtp.get('clear_password') is True:
        password = ''
    elif isinstance(smtp.get('password'), str) and smtp['password']:
        password = smtp['password']
        if len(password) > 256 or '\n' in password or '\r' in password:
            raise ValueError('A senha do SMTP é longa demais ou tem quebra de linha.')
    link = standards.squash(value.get('link'))
    if link and (not re.fullmatch(r'https?://[^\s]{3,190}', link)):
        raise ValueError('O endereço do sistema deve começar com http:// ou https://.')
    weekly, daily = value.get('weekly') or {}, value.get('daily') or {}
    if not isinstance(daily.get('weekdays_only'), bool):
        raise ValueError('Informe se a cobrança diária roda só em dias úteis.')
    recipients, seen = [], set()
    if not isinstance(value.get('recipients'), list):
        raise ValueError('Informe a lista de destinatários.')
    if len(value['recipients']) > MAX_RECIPIENTS:
        raise ValueError(f'Informe no máximo {MAX_RECIPIENTS} destinatários.')
    for item in value['recipients']:
        if not isinstance(item, dict):
            raise ValueError('Destinatário inválido.')
        address = _email(item.get('email'), 'o e-mail do destinatário')
        if address.casefold() in seen:
            raise ValueError(f'O e-mail {address} está repetido.')
        seen.add(address.casefold())
        reports = item.get('reports')
        if not isinstance(reports, list) or not reports or any(not isinstance(kind,str) or kind not in REPORTS for kind in reports):
            raise ValueError(f'Escolha o que {address} recebe.')
        chosen = []
        for name in item.get('groups') or []:
            label = standards.text(name, 'o grupo')
            if not groups.knows(label):
                raise ValueError(f'O grupo {label} não está cadastrado em Equipamentos.')
            chosen.append(groups.canonical(label))
        corporate = item.get('corporate') is True
        if not chosen and not corporate:
            raise ValueError(f'Selecione grupos ou autorize o escopo corporativo para {address}.')
        if corporate and chosen:
            raise ValueError(f'Escolha somente um tipo de escopo para {address}.')
        role = standards.text(item.get('role'), 'a função do destinatário', limit=80, required=False)
        team = standards.text(item.get('team'), 'a equipe do destinatário', limit=80, required=False)
        recipients.append(dict(role=role,team=team,corporate=corporate,name=standards.text(item.get('name'), 'o nome do destinatário', limit=80, required=False), email=address,
                               groups=sorted(set(chosen), key=standards.fold), reports=[kind for kind in REPORTS if kind in reports]))
    result = dict(shift_hour=_whole(value.get('shift_hour',6),'a hora da programação',0,23),enabled=enabled, link=link, smtp=dict(host=host, port=_whole(smtp.get('port'), 'a porta', 1, 65535), security=security,
                                                         user=user, sender=sender, password=password),
                  weekly=dict(weekday=_whole(weekly.get('weekday'), 'o dia da semana', 0, 6), hour=_whole(weekly.get('hour'), 'a hora do relatório semanal', 0, 23)),
                  daily=dict(hour=_whole(daily.get('hour'), 'a hora da cobrança diária', 0, 23), weekdays_only=daily['weekdays_only']),
                  recipients=recipients)
    if enabled and not (host and sender and recipients):
        raise ValueError('Para ativar os envios, informe servidor, remetente e pelo menos um destinatário.')
    return result


def _redacted(settings):
    shown = json.loads(json.dumps(settings))
    shown['smtp']['password'] = '(definida)' if shown['smtp'].get('password') or shown['smtp'].get('secret_ref') else ''
    shown['smtp'].pop('secret_ref',None)
    return json.dumps(shown, ensure_ascii=False)


def save(db, payload, groups, observed=None):
    """Grava a configuração (com revisão própria) e registra a mudança sem a senha."""
    current, revision = load(db)
    if payload.get('revision') != revision:
        raise planning.Conflict('A configuração de e-mail mudou. Atualize a tela e revise os dados.')
    saved = normalize(payload.get('mail'), current, groups)
    known_teams = {r['id'] for r in json.loads(db.execute('SELECT data FROM settings WHERE id=1').fetchone()[0])['resources']['teams']}
    if any(r.get('team') and r['team'] not in known_teams for r in saved['recipients']):
        raise ValueError('Selecione uma equipe cadastrada para os avisos de alteração.')
    prior_reference=current['smtp'].get('secret_ref')
    reference=prior_reference
    password=saved['smtp'].pop('password')
    if payload['mail']['smtp'].get('clear_password'):
        reference=None
    elif password:
        reference=smtp_secret.save(password)
    elif current['smtp'].get('password') and not os.environ.get('PCM_SMTP_PASSWORD'):
        reference=smtp_secret.save(current['smtp']['password'])
    if reference:
        saved['smtp']['secret_ref']=reference
    saved['smtp']['password']=''
    if saved == current:
        return False
    db.execute('INSERT INTO mail_settings(id,data,revision) VALUES(1,?,1) ON CONFLICT(id) DO UPDATE SET data=excluded.data,revision=revision+1',
               (json.dumps(saved, ensure_ascii=False),))
    if prior_reference and prior_reference!=reference:
        retire=(datetime.now(timezone.utc)+SECRET_RETIRE_DELAY).isoformat(timespec='seconds')
        db.execute('INSERT OR REPLACE INTO pcm_smtp_secret_retired VALUES(?,?)',(prior_reference,retire))
    subscribed = {r['email'].casefold() for r in saved['recipients'] if 'changes' in r['reports']}
    for (address,) in db.execute("SELECT DISTINCT address FROM pcm_mail_delivery WHERE kind='changes' AND status IN ('queued','failed')").fetchall():
        if address not in subscribed:
            db.execute("UPDATE pcm_mail_delivery SET status='cancelled' WHERE kind='changes' AND address=? AND status IN ('queued','failed')",(address,))
    if saved['enabled'] and not current['enabled']:
        # Ativar depois do horário não dispara um envio retroativo: o primeiro vem no próximo agendamento.
        mark_passed(db, saved, observed or report.office_now())
    record_event(db, 'E-mails e relatórios', 'Envio', 'Alterou', _redacted(current), _redacted(saved))
    return True


def retire_credentials(db):
    current,_=load(db)
    reference=current['smtp'].get('secret_ref')
    rows=db.execute('SELECT reference FROM pcm_smtp_secret_retired WHERE retire_after<=?',(utc_stamp(),)).fetchall()
    for row in rows:
        value=row['reference']
        if value!=reference:
            try:
                smtp_secret.remove(value)
            except OSError:
                logging.getLogger('pcm.mail').warning('Uma credencial SMTP substituída ainda não pôde ser retirada.')
                continue
        db.execute('DELETE FROM pcm_smtp_secret_retired WHERE reference=?',(value,))


def periods(settings, observed):
    week = settings['weekly']
    due = observed.replace(hour=week['hour'],minute=0,second=0,microsecond=0) - timedelta(days=(observed.weekday()-week['weekday'])%7)
    if due > observed:
        due -= timedelta(days=7)
    iso = due.isocalendar()
    weekly = observed - due < timedelta(days=3)
    daily = (observed.weekday() < 5 or not settings['daily']['weekdays_only']) and observed.hour >= settings['daily']['hour']
    shifts = (observed.weekday() < 5 or not settings['daily']['weekdays_only']) and observed.hour >= settings.get('shift_hour',6)
    return dict(weekly=(f'{iso.year}-W{iso.week:02d}', weekly), reliability=(f'{iso.year}-W{iso.week:02d}',weekly),
                daily=(observed.date().isoformat(), daily),shift=(observed.date().isoformat(),shifts))


def mark_passed(db, settings, observed):
    for kind, (period, ready) in periods(settings, observed).items():
        if ready:
            db.execute('INSERT OR REPLACE INTO mail_state VALUES(?,?)', (f'{kind}_done', period))


def deliver(settings, to, subject, body, attachment=None, filename='relatorio-semanal.pdf', timeout=20):
    """Uma mensagem por SMTP. Levanta `OSError` ou `smtplib.SMTPException` em caso de falha."""
    smtp = settings['smtp']
    if subject.startswith(company_reports.TITLES['company']):
        filename = 'sintese-gerencial.pdf'
    message = EmailMessage()
    message['From'], message['To'], message['Subject'] = smtp['sender'], to, subject
    message.set_content(body)
    if attachment:
        message.add_attachment(attachment, maintype='application', subtype='pdf', filename=filename)
    context = ssl.create_default_context()
    connection = (smtplib.SMTP_SSL(smtp['host'], smtp['port'], timeout=timeout, context=context) if smtp['security'] == 'ssl'
                  else smtplib.SMTP(smtp['host'], smtp['port'], timeout=timeout))
    with connection:
        connection.ehlo()
        if smtp['security'] == 'starttls':
            connection.starttls(context=context)
            connection.ehlo()
        secret = password_of(settings)
        if smtp['user'] and secret:
            connection.login(smtp['user'], secret)
        connection.send_message(message)


def subject_of(kind, data):
    day = report.br_date(data['date'])
    if kind in company_reports.TITLES:
        return company_reports.TITLES[kind]+' · '+day
    return f'Relatório semanal da manutenção · {day}' if kind == 'weekly' else f'Cobrança da manutenção · {day}'


def dispatch(store, kind, *, only=None, observed=None, sender=deliver, edition=None, event=None):
    observed = observed or report.office_now()
    with store.db() as db:
        settings, _ = load(db)
    chosen = [item for item in settings['recipients'] if kind in item['reports']
              and (item.get('groups') or item.get('corporate') is True)
              and (only is None or item['email'].casefold() == only.casefold())]
    outcome = dict(sent=0, failed=0, skipped=0, errors=[])
    entries, built = [], {}
    for item in chosen:
        address = item['email']
        delivery = (kind, edition, address.casefold())
        if edition:
            with store.db(True) as db:
                claim = db.execute("""INSERT INTO pcm_mail_delivery VALUES(?,?,?,'pending',1,?)
                    ON CONFLICT(kind,edition,address) DO UPDATE SET status='pending',attempts=attempts+1,stamp=excluded.stamp
                    WHERE status IN ('queued','failed') AND attempts<?""", (*delivery,utc_stamp(),RETRIES))
                if not claim.rowcount:
                    continue
        key = tuple(item['groups'])
        subject = REPORTS[kind]
        status, detail = 'failed', ''
        try:
            if key not in built:
                if kind in company_reports.TITLES:
                    body,pdf = company_reports.packet(store,kind,key,observed,settings['link'],event)
                    subject = subject_of(kind,{'date':observed.date().isoformat()})
                else:
                    data = report.build(store,list(key) or None,observed)
                    pdf = pdf_report.render(data,settings['link']) if kind=='weekly' and (not data['empty'] or data.get('extraordinary')) else None
                    body = report.weekly_text(data,settings['link']) if kind=='weekly' else report.daily_text(data,settings['link'])
                    subject = subject_of(kind,data)
                built[key] = subject,body,pdf
            subject,body,pdf = built[key]
            if edition and kind in ('weekly','reliability'):
                subject += ' · edição '+edition
            if body is None:
                status, detail = 'skipped','Sem ocorrências no escopo.'
            else:
                sender(settings,address,subject,body,pdf)
                status = 'sent'
        except Exception as error:
            detail = (str(error) or type(error).__name__)[:300]
            if isinstance(error,(TimeoutError,smtplib.SMTPServerDisconnected)):
                status = 'uncertain'
            outcome['errors'].append(detail)
        outcome[status if status in ('sent','skipped') else 'failed'] += 1
        if edition:
            with store.db(True) as db:
                db.execute("UPDATE pcm_mail_delivery SET status=?,stamp=? WHERE kind=? AND edition=? AND address=? AND status='pending'",
                           (status,utc_stamp(),*delivery))
        entries.append((kind,address,subject,status,detail))
    if entries:
        with store.db(True, actor='Sistema') as db:
            db.executemany('INSERT INTO mail_log(stamp,kind,recipient,subject,status,detail) VALUES(?,?,?,?,?,?)',
                           [(utc_stamp(), *entry) for entry in entries])
            db.execute('DELETE FROM mail_log WHERE id NOT IN (SELECT id FROM mail_log ORDER BY id DESC LIMIT ?)', (LOG_KEPT,))
    return outcome


def send_test(store, address, sender=deliver):
    """Mensagem curta para conferir a conexão. Devolve o texto do erro ou `None` se o servidor aceitou."""
    with store.db() as db:
        settings, _ = load(db)
    subject = 'Teste de envio do PCM'
    try:
        sender(settings, address, subject, 'Se você recebeu esta mensagem, o envio de e-mails do PCM está funcionando.\n')
        status, detail = 'sent', ''
    except (OSError, smtplib.SMTPException) as error:
        status, detail = 'failed', (str(error) or type(error).__name__)[:300]
    with store.db(True, actor='Sistema') as db:
        db.execute('INSERT INTO mail_log(stamp,kind,recipient,subject,status,detail) VALUES(?,?,?,?,?,?)',
                   (utc_stamp(), 'test', address, subject, status, detail))
    return detail or None


HINTS = (
    (('timed out', 'timeout'), 'O servidor não respondeu a tempo. Confira o endereço, a porta e se o firewall da rede libera a saída '
                               'nessa porta (587 ou 465).'),
    (('name or service not known', 'getaddrinfo', 'nodename', 'no address'), 'O nome do servidor SMTP não foi encontrado. Confira a '
                                                                             'grafia (ex.: smtp.office365.com) e o DNS do servidor do PCM.'),
    (('connection refused',), 'O servidor recusou a conexão nesta porta. Use 587 com STARTTLS ou 465 com SSL/TLS.'),
    (('wrong version number', 'unknown protocol'), 'A segurança não combina com a porta: 587 usa STARTTLS e 465 usa SSL/TLS.'),
    (('certificate verify failed',), 'O certificado do servidor SMTP não é confiável para este computador. Peça à TI o certificado '
                                     'da cadeia ou use o servidor oficial do provedor.'),
    (('5.7.139', 'smtpclientauthentication', 'authentication unsuccessful', '535'),
     'Usuário ou senha recusados. No Microsoft 365, a caixa precisa ter "SMTP autenticado" liberado pela TI; com verificação em '
     'duas etapas, use uma senha de aplicativo.'),
    (('5.7.60', 'sendas', 'not authorized to send', 'send as'), 'A conta autenticada não tem permissão para enviar em nome do '
                                                                'remetente informado. Use o mesmo e-mail do usuário ou peça "Enviar como".'),
    (('550', '5.1.1', 'recipient'), 'O servidor recusou o destinatário. Confira o endereço digitado.'),
)


def hint_for(detail):
    text = (detail or '').casefold()
    return next((hint for keys, hint in HINTS if any(key in text for key in keys)), '')


def diagnose(settings, to='', *, send=False, timeout=15, connect=None):
    """Teste de envio passo a passo: nome do servidor, conexão, segurança, login, remetente, destinatário e (opcional) envio.

    Devolve a lista de etapas com `ok`, a explicação e, na falha, uma dica do que corrigir. Nunca mostra a senha. Sem
    `send`, para depois de o servidor aceitar o destinatário (RSET): nada chega à caixa de ninguém.
    """
    import socket
    smtp = settings['smtp']
    steps = []

    def step(name, ok, detail='', hint=''):
        steps.append(dict(step=name, ok=ok, detail=str(detail)[:300], hint=hint if not ok else ''))
        return ok
    if not smtp.get('host') or not smtp.get('sender'):
        step('Configuração', False, 'Servidor SMTP ou remetente em branco.', 'Preencha servidor, porta, segurança e remetente e salve.')
        return steps
    step('Configuração', True, f"{smtp['host']}:{smtp['port']} · {dict(starttls='STARTTLS', ssl='SSL/TLS', none='sem criptografia')[smtp['security']]}"
                               f" · remetente {smtp['sender']}" + (' · com usuário' if smtp.get('user') else ' · sem usuário'))
    try:
        addresses = sorted({item[4][0] for item in socket.getaddrinfo(smtp['host'], smtp['port'], type=socket.SOCK_STREAM)})
        step('Nome do servidor', True, 'Endereço(s): ' + ', '.join(addresses[:3]))
    except OSError as error:
        step('Nome do servidor', False, error, hint_for(str(error)) or hint_for('name or service not known'))
        return steps
    context = ssl.create_default_context()
    try:
        factory = connect or (lambda: smtplib.SMTP_SSL(smtp['host'], smtp['port'], timeout=timeout, context=context)
                              if smtp['security'] == 'ssl' else smtplib.SMTP(smtp['host'], smtp['port'], timeout=timeout))
        connection = factory()
    except (OSError, smtplib.SMTPException) as error:
        step('Conexão', False, error, hint_for(str(error)) or 'Não foi possível abrir a conexão. Confira porta e firewall.')
        return steps
    with connection:
        try:
            code, banner = connection.ehlo()
            step('Conexão', code == 250, f'Servidor respondeu {code}: ' + banner.decode(errors='replace').splitlines()[0][:120])
            if smtp['security'] == 'starttls':
                if not connection.has_extn('starttls'):
                    step('Segurança (STARTTLS)', False, 'O servidor não oferece STARTTLS.', 'Use SSL/TLS na porta 465 ou confira a porta.')
                    return steps
                connection.starttls(context=context)
                connection.ehlo()
                step('Segurança (STARTTLS)', True, 'Conexão criptografada.')
            elif smtp['security'] == 'ssl':
                step('Segurança (SSL/TLS)', True, 'Conexão criptografada desde o início.')
            else:
                step('Segurança', True, 'Sem criptografia (use só em servidor interno).')
            secret = password_of(settings)
            if smtp.get('user'):
                if not secret:
                    step('Login', False, 'Usuário informado sem senha.', 'Informe a senha do SMTP ou a variável PCM_SMTP_PASSWORD.')
                    return steps
                connection.login(smtp['user'], secret)
                step('Login', True, f"Usuário {smtp['user']} autenticado.")
            else:
                step('Login', True, 'Sem autenticação (relay interno).')
            code, reply = connection.mail(smtp['sender'])
            if not step('Remetente', code == 250, f'{code} ' + reply.decode(errors='replace')[:160],
                        hint_for(reply.decode(errors='replace'))):
                return steps
            if to:
                code, reply = connection.rcpt(to)
                if not step('Destinatário', code in (250, 251), f'{to}: {code} ' + reply.decode(errors='replace')[:160],
                            hint_for(reply.decode(errors='replace')) or hint_for('550')):
                    return steps
            connection.rset()
            if send and to:
                message = EmailMessage()
                message['From'], message['To'], message['Subject'] = smtp['sender'], to, 'Teste de envio do PCM'
                message.set_content('Se você recebeu esta mensagem, o envio de e-mails do PCM está funcionando.\n\n'
                                    'Enviada pelo diagnóstico de e-mail (Administração → E-mails e relatórios).\n')
                connection.send_message(message)
                step('Envio', True, f'Mensagem entregue ao servidor para {to}. Confira a caixa de entrada e o lixo eletrônico.')
        except (OSError, smtplib.SMTPException) as error:
            name = 'Login' if isinstance(error, smtplib.SMTPAuthenticationError) else 'Comunicação com o servidor'
            step(name, False, error, hint_for(str(error)))
    return steps


def preview(store, kind, groups=None, observed=None):
    """Assunto e corpo do envio como sairiam agora, sem enviar nada (para conferir o conteúdo)."""
    if kind in company_reports.TITLES:
        body,pdf=company_reports.packet(store,kind,groups,observed)
        return dict(subject=REPORTS[kind],body=body or 'Sem ocorrências no escopo.',empty=body is None,attachment=bool(pdf))
    data = report.build(store, groups or None, observed)
    body = report.weekly_text(data, '') if kind == 'weekly' else report.daily_text(data, '')
    return dict(subject=subject_of(kind, data), body=body or 'Sem pendências para cobrar: a cobrança de hoje não seria enviada.',
                empty=body is None, attachment=kind == 'weekly' and not data.get('empty'))


def send_now(store, kind, *, only=None, sender=deliver, wait=True):
    """Envio pedido na tela. Sem `wait`, roda em segundo plano para não prender a requisição."""
    if kind not in REPORTS:
        raise ValueError('Escolha o envio.')
    if not LOCK.acquire(blocking=False):
        raise planning.Conflict('Já existe um envio em andamento. Aguarde e consulte o registro.')

    def work():
        try:
            return dispatch(store, kind, only=only, sender=sender, edition=report.office_now().strftime('%Y-%m') if kind in ('costs','company') else None)
        finally:
            LOCK.release()
    if wait:
        return work()
    threading.Thread(target=work, daemon=True).start()
    return dict(started=True)


def tick(store, observed=None, sender=deliver):
    """Dispara os envios cujo horário chegou. Chamado a cada meio minuto pelo agendador."""
    observed = observed or report.office_now()
    if LOCK.acquire(blocking=False):
        try:
            with store.db(True,actor='Sistema') as db:
                expire_pending(db)
                retire_credentials(db)
        finally:
            LOCK.release()
    with store.db() as db:
        settings, _ = load(db)
        state = {row['key']: row['value'] for row in db.execute('SELECT key,value FROM mail_state')}
    if not settings['enabled']:
        return []
    ran = []
    if LOCK.acquire(blocking=False):
        try:
            with store.db() as db:
                pending = db.execute("""SELECT edition,address FROM pcm_mail_delivery WHERE kind='changes'
                    AND (status='queued' OR (status='failed' AND attempts<? AND datetime(stamp)<=datetime('now','-15 minutes')))
                    ORDER BY CAST(edition AS INTEGER) LIMIT 50""",(RETRIES,)).fetchall()
            for row in pending:
                dispatch(store,'changes',only=row['address'],observed=observed,sender=sender,edition=row['edition'],event=int(row['edition']))
        finally:
            LOCK.release()
    for kind, (period, ready) in periods(settings, observed).items():
        if not any(kind in r['reports'] for r in settings['recipients']):
            continue
        if not ready or state.get(f'{kind}_done') == period:
            continue
        attempts, _, retry = state.get(f'{kind}_try', '').partition('|')
        tried = state.get(f'{kind}_try_period') == period
        if tried and retry and retry > observed.isoformat(timespec='seconds'):
            continue
        if not LOCK.acquire(blocking=False):
            continue
        try:
            outcome = dispatch(store, kind, observed=observed, sender=sender, edition=period)
        finally:
            LOCK.release()
        count = (int(attempts) if tried and attempts.isdigit() else 0) + 1
        finished = not outcome['failed'] or count >= RETRIES
        with store.db(True, actor='Sistema') as db:
            if finished:
                db.execute('INSERT OR REPLACE INTO mail_state VALUES(?,?)', (f'{kind}_done', period))
            else:
                later = (observed + timedelta(minutes=RETRY_MINUTES)).isoformat(timespec='seconds')
                db.execute('INSERT OR REPLACE INTO mail_state VALUES(?,?)', (f'{kind}_try', f'{count}|{later}'))
                db.execute('INSERT OR REPLACE INTO mail_state VALUES(?,?)', (f'{kind}_try_period', period))
        ran.append((kind, outcome))
    return ran


def run_mail(store, stop, interval=30):
    while not stop.is_set():
        try:
            tick(store)
        except Exception:
            logging.exception('Falha ao enviar os relatórios por e-mail.')
        stop.wait(interval)
