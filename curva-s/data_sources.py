"""Fontes automáticas de planilhas: o PCM busca o arquivo no intervalo definido e importa só quando ele muda.

Duas formas de chegar ao arquivo, sem guardar senha nenhuma no PCM:
* `folder` — o arquivo dentro da pasta do OneDrive/SharePoint sincronizada no computador do servidor (recomendado: o
  próprio OneDrive mantém o arquivo atualizado, com a conta da empresa, e o PCM só lê);
* `link`  — link de compartilhamento "Qualquer pessoa com o link" do OneDrive/SharePoint, convertido para download direto.
  O endereço que o Power BI usa (…sharepoint.com/personal/…/Documents/…xlsx) exige login da Microsoft e não serve.

Conjuntos: `os` (ordens de serviço → Confiabilidade) e `costs` (peças/serviços → Custos). A importação é a mesma da tela
(conferência + gravação idempotente), com o autor "Fonte automática" no histórico. Nada é importado se o arquivo não mudou.
"""
import base64
import hashlib
import json
import logging
import os
import re
import threading
import uuid
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

SCHEMA = 'CREATE TABLE IF NOT EXISTS data_source (dataset TEXT PRIMARY KEY, data TEXT NOT NULL);'
RUN_SCHEMA = '''CREATE TABLE IF NOT EXISTS data_source_run (
    id TEXT PRIMARY KEY, dataset TEXT NOT NULL, started TEXT NOT NULL, finished TEXT,
    result TEXT NOT NULL, summary TEXT NOT NULL DEFAULT '{}');'''
DATASETS = {'os': 'Ordens de serviço (Confiabilidade)', 'costs': 'Peças e serviços (Custos)'}
INTERVALS = (15, 30, 60, 120, 240, 720, 1440)
MAX_BYTES = 12 * 1024 * 1024
ACTOR = 'Fonte automática'
HOSTS = ('sharepoint.com', 'onedrive.live.com', '1drv.ms', 'sharepoint-df.com')
DEFAULT = dict(enabled=False, mode='folder', path='', url='', interval=60, at='')


def ensure(db):
    db.execute(SCHEMA)
    db.execute(RUN_SCHEMA)
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS data_source_one_run ON data_source_run(dataset) WHERE result='running'")
    db.execute('CREATE INDEX IF NOT EXISTS data_source_recent_runs ON data_source_run(dataset, started DESC)')


def _row(db, dataset):
    row = db.execute('SELECT data FROM data_source WHERE dataset=?', (dataset,)).fetchone()
    stored = json.loads(row[0]) if row else {}
    return dict(DEFAULT, **stored.get('config', {})), stored.get('status', {})


def listing(db):
    out = []
    for key, name in DATASETS.items():
        config, status = _row(db, key)
        running = db.execute("SELECT id,started FROM data_source_run WHERE dataset=? AND result='running'", (key,)).fetchone()
        status = {**status, 'run_id':running[0], 'started':running[1], 'result':'running', 'error':''} if running else status
        out.append(dict(dataset=key, name=name, config=config, status=status, next=None if running else due_at(config, status)))
    return out


def recent_runs(db, limit=20):
    """Operational history without source paths, URLs or server exceptions."""
    schedule = {item['dataset']:item['next'] for item in listing(db)}
    rows = db.execute('SELECT id,dataset,started,finished,result,summary FROM data_source_run ORDER BY started DESC,rowid DESC LIMIT ?',
                      (max(1,min(100,int(limit))),))
    return [{**dict(row), 'summary':json.loads(row['summary']), 'next_attempt':schedule.get(row['dataset'])} for row in rows]


def _write(db, dataset, config, status):
    db.execute('INSERT INTO data_source(dataset,data) VALUES(?,?) ON CONFLICT(dataset) DO UPDATE SET data=excluded.data',
               (dataset, json.dumps(dict(config=config, status=status), ensure_ascii=False)))


def allowed_hosts():
    extra = [h.strip().casefold() for h in os.environ.get('PCM_FONTE_HOSTS', '').split(',') if h.strip()]
    return HOSTS, tuple(extra)


def check_url(url):
    """Só https de OneDrive/SharePoint (ou hosts liberados pelo administrador do servidor em PCM_FONTE_HOSTS)."""
    parts = urllib.parse.urlsplit(url)
    host = (parts.hostname or '').casefold()
    known, extra = allowed_hosts()
    if host in extra:
        if parts.scheme not in ('https', 'http'):
            raise ValueError('Use um endereço http(s).')
        return
    if parts.scheme != 'https' or not any(host == h or host.endswith('.' + h) for h in known):
        raise ValueError('Use um link https do OneDrive ou SharePoint.')


def direct_url(url):
    """Converte o link de compartilhamento no endereço de download do arquivo."""
    url = url.strip()
    check_url(url)
    parts = urllib.parse.urlsplit(url)
    host = (parts.hostname or '').casefold()
    if host == '1drv.ms' or host.endswith('onedrive.live.com'):
        token = base64.urlsafe_b64encode(url.encode()).decode().rstrip('=')
        return f'https://api.onedrive.com/v1.0/shares/u!{token}/root/content'
    if host.endswith('sharepoint.com') and re.match(r'^/:[a-z]:/', parts.path):
        query = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query) if k != 'download']
        return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, urllib.parse.urlencode(query + [('download', '1')]), ''))
    if host.endswith('sharepoint.com') and '/personal/' in parts.path and '/Documents/' in urllib.parse.unquote(parts.path):
        raise ValueError('Este é o endereço interno que o Power BI usa e exige login da Microsoft. No OneDrive, use '
                         'Compartilhar → "Qualquer pessoa com o link" e cole esse link, ou use a pasta sincronizada.')
    return url


def normalize(dataset, value):
    if dataset not in DATASETS:
        raise ValueError('Conjunto de dados desconhecido.')
    if not isinstance(value, dict):
        raise ValueError('Configuração inválida.')
    config = dict(DEFAULT)
    config['enabled'] = value.get('enabled') is True
    mode = value.get('mode', 'folder')
    if mode not in ('folder', 'link'):
        raise ValueError('Escolha pasta sincronizada ou link.')
    config['mode'] = mode
    config['path'] = str(value.get('path') or '').strip()[:400]
    config['url'] = str(value.get('url') or '').strip()[:2000]
    interval = value.get('interval', 60)
    if interval not in INTERVALS:
        raise ValueError('Intervalo inválido.')
    config['interval'] = interval
    at = str(value.get('at') or '').strip()
    if at and not re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d', at):
        raise ValueError('Horário diário no formato HH:MM.')
    config['at'] = at if interval == 1440 else ''
    if config['enabled'] or config['path'] or config['url']:
        if mode == 'folder':
            if not config['path']:
                raise ValueError('Informe o caminho do arquivo na pasta sincronizada.')
            if not re.search(r'\.xls[xm]$', config['path'], re.IGNORECASE):
                raise ValueError('O arquivo deve ser .xlsx ou .xlsm.')
        else:
            if not config['url']:
                raise ValueError('Cole o link de compartilhamento.')
            direct_url(config['url'])
    return config


def cost_link(db):
    config, _ = _row(db, 'costs')
    if config['mode'] != 'link' or not config['url']:
        raise ValueError('Cadastre o link em Administração → Integrações → Fonte de custos e salve a fonte.')
    return config['url']


def save(db, dataset, value):
    config = normalize(dataset, value)
    previous, status = _row(db, dataset)
    if any(config[k] != previous[k] for k in ("mode","path","url")):
        status = {}
    _write(db, dataset, config, status)
    return listing(db)


def due_at(config, status):
    if not config.get('enabled'):
        return None
    last = status.get('checked')
    if config['interval'] == 1440 and config.get('at'):
        base = datetime.fromisoformat(last) if last else None
        today = datetime.now().replace(second=0, microsecond=0)
        h, m = map(int, config['at'].split(':'))
        slot = today.replace(hour=h, minute=m)
        if slot > today:
            slot -= timedelta(days=1)
        if base is None or base < slot:
            return slot.isoformat(timespec='minutes')
        return (slot + timedelta(days=1)).isoformat(timespec='minutes')
    if not last:
        return datetime.now().isoformat(timespec='minutes')
    return (datetime.fromisoformat(last) + timedelta(minutes=config['interval'])).isoformat(timespec='minutes')


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        host = (urllib.parse.urlsplit(newurl).hostname or '').casefold()
        known, extra = allowed_hosts()
        ok = host in extra or any(host == h or host.endswith('.' + h) for h in known + ('onedrive.com', 'live.net', 'sharepointonline.com', 'svc.ms'))
        if not ok:
            raise urllib.error.HTTPError(newurl, code, 'Redirecionamento para fora do OneDrive/SharePoint recusado.', headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(config, opener=None, timeout=60):
    """Bytes do arquivo e uma descrição curta da origem. Falhas viram ValueError com orientação."""
    if config['mode'] == 'folder':
        path = Path(config['path'])
        try:
            size = path.stat().st_size
        except OSError:
            raise ValueError('Arquivo não encontrado na pasta. Confira o caminho e se o OneDrive está sincronizado e '
                             'com "Sempre manter neste dispositivo" marcado para a pasta.') from None
        if size > MAX_BYTES:
            raise ValueError('O arquivo passa de 12 MiB.')
        try:
            with path.open('rb') as stream:
                data = stream.read(MAX_BYTES + 1)
        except OSError as exc:
            raise ValueError(f'Não foi possível ler o arquivo (aberto/bloqueado?): {exc.strerror or exc}.') from None
    else:
        url = direct_url(config['url'])
        opener = opener or urllib.request.build_opener(_SafeRedirect)
        request = urllib.request.Request(url, headers={'User-Agent': 'PCM-Maity/fonte-automatica'})
        try:
            with opener.open(request, timeout=timeout) as response:
                data = response.read(MAX_BYTES + 1)
        except urllib.error.HTTPError as exc:
            hint = ' O link exige login: use uma pasta sincronizada com a conta corporativa ou uma fonte autorizada pela TI.' if exc.code in (401, 403) else ''
            raise ValueError(f'O servidor do arquivo respondeu {exc.code}.{hint}') from None
        except (urllib.error.URLError, OSError) as exc:
            raise ValueError(f'Sem acesso ao link a partir do servidor do PCM ({getattr(exc, "reason", exc)}). Verifique internet/proxy do servidor.') from None
    if len(data) > MAX_BYTES:
        raise ValueError('O arquivo passa de 12 MiB.')
    if not data.startswith(b'PK'):
        if data.lstrip()[:15].lower().startswith((b'<!doctype', b'<html')):
            raise ValueError('O link devolveu uma página de login, não a planilha. Use a pasta sincronizada com a conta corporativa.')
        raise ValueError('O conteúdo recebido não é uma planilha Excel (.xlsx/.xlsm).')
    return data


def _begin(store, dataset, force, stamp, scheduled):
    with store.db(True, actor=ACTOR) as db:
        config, status = _row(db, dataset)
        if not force and not config.get('enabled'):
            return None, status
        if scheduled and (due_at(config,status) or stamp) > stamp:
            return None,status
        current = db.execute("SELECT id,started FROM data_source_run WHERE dataset=? AND result='running'", (dataset,)).fetchone()
        if current:
            return None, {**status,'run_id':current[0],'started':current[1],'result':'running','error':''}
        run_id = uuid.uuid4().hex
        db.execute('INSERT INTO data_source_run(id,dataset,started,result) VALUES(?,?,?,?)', (run_id,dataset,stamp,'running'))
    return config, {**status,'run_id':run_id,'started':stamp,'result':'running','error':''}


def _finish(db, dataset, run_id, result, summary=None):
    # Reports may include worksheet names or paths. The health feed only gets counters.
    public = {key:value for key,value in (summary or {}).items() if isinstance(value,(int,float))}
    db.execute("UPDATE data_source_run SET finished=?,result=?,summary=? WHERE id=? AND result='running'",
               (datetime.now().isoformat(timespec='seconds'),result,json.dumps(public),run_id))
    db.execute('''DELETE FROM data_source_run WHERE dataset=? AND result<>'running' AND id NOT IN
                  (SELECT id FROM data_source_run WHERE dataset=? ORDER BY started DESC,rowid DESC LIMIT 50)''', (dataset,dataset))


def recover_interrupted(store):
    """Called once at startup, before the automation thread or HTTP listener starts."""
    with store.db(True, actor=ACTOR) as db:
        for run in db.execute("SELECT id,dataset,started FROM data_source_run WHERE result='running'").fetchall():
            _interrupt(db,run['dataset'],run['id'],run['started'])


def _interrupt(db, dataset, run_id, started):
    config,status = _row(db,dataset)
    status.update(result='interrompido',run_id=run_id,started=started,
                  error='A última busca foi interrompida. Os dados da última importação válida foram preservados.')
    _write(db,dataset,config,status)
    _finish(db,dataset,run_id,'interrompido')
    return status


def run(store, dataset, *, force=False, opener=None, slot=None, now=None, background=False, scheduled=False):
    """Reserve a single run per dataset; concurrent callers see the same run ID."""
    stamp = (now or datetime.now()).isoformat(timespec='seconds')
    config,status = _begin(store,dataset,force,stamp,scheduled)
    if config is None:
        return status
    def work():
        try:
            return _execute(store,dataset,config,status,force,opener,slot)
        except Exception:
            logging.exception('Não foi possível finalizar a automação %s.', dataset)
            with store.db(True,actor=ACTOR) as db:
                return _interrupt(db,dataset,status['run_id'],status['started'])
    if not background:
        return work()
    worker = threading.Thread(target=work,name=f'fonte-{dataset}',daemon=True)
    try:
        worker.start()
    except RuntimeError:
        logging.exception('Não foi possível iniciar a automação %s.',dataset)
        with store.db(True,actor=ACTOR) as db:
            return _interrupt(db,dataset,status['run_id'],status['started'])
    return status


def _execute(store, dataset, config, status, force, opener, slot):
    stamp = status['started']
    status = dict(status,checked=stamp)
    run_id = status['run_id']
    try:
        if not (config.get('path') if config['mode'] == 'folder' else config.get('url')):
            raise ValueError('Fonte ainda não configurada.')
        data = fetch(config, opener=opener)
        digest = hashlib.sha256(data).hexdigest()
        if digest == status.get('hash') and not force:
            status.update(result='sem alteração', error='')
        else:
            if slot and not slot.acquire(timeout=120):
                raise ValueError('Outra planilha em conferência; nova tentativa no próximo ciclo.')
            try:
                from excel_preview import review_excel
                import costs
                import reliability
                reading = review_excel(data,reliability.read_workbook if dataset=='os' else costs.read_workbook)
                with store.db(True, actor=ACTOR) as db:
                    if _row(db,dataset)[0] != config:
                        raise ValueError('A fonte mudou durante a busca. Atualize a configuração e tente novamente.')
                    summary = _import(db,store,dataset,reading,digest,stamp)
                    status.update(hash=digest, changed=stamp, result='importado', error='', summary=summary)
                    _write(db,dataset,config,status)
                    _finish(db,dataset,run_id,status['result'],summary)
                return status
            finally:
                if slot:
                    slot.release()
    except ValueError as exc:
        status.update(result='falha', error=str(exc))
    except Exception:          # nunca derruba o servidor
        logging.exception('Falha na fonte automática %s.', dataset)
        status.update(result='falha', error='Falha ao ler a planilha. Consulte o registro do servidor.')
    with store.db(True, actor=ACTOR) as db:
        current, latest = _row(db, dataset)
        if current != config:
            _finish(db,dataset,run_id,'interrompido')
            return latest
        _write(db, dataset, current, status)
        _finish(db,dataset,run_id,status['result'])
    return status


def _import(db, store, dataset, reading, digest, stamp):
    from audit import record_event
    import storage
    if dataset == 'os':
        import reliability
        summary = reliability.review(db, reading)
        batch = reliability.import_orders(db, reading, ACTOR, storage.now(), digest, summary)
        keep = {k: summary[k] for k in ('sheet', 'rows', 'inserted', 'updated', 'unchanged', 'skipped') if k in summary}
        record_event(db, 'Ordens de serviço (confiabilidade)', str(batch), 'Importou', None, storage.encode(dict(keep, origem=ACTOR)))
        return keep
    import costs
    from catalog_validation import known_fleets
    if reading.get('mode') not in ('incremental','balance'):
        raise ValueError('Use a base de três colunas (frota, O.S., saldo acumulado) ou lançamentos detalhados com ID estável.')
    config, _ = store.config(db)
    tasks = store.tasks(db, include_archived=True)
    base, _ = store.baselines(db)
    rows = base['plan']['rows'] if base else []
    summary = costs.review(db, reading, known_fleets(config, tasks, rows), tasks, rows)
    costs.import_lines(db, reading, ACTOR, stamp, digest, summary)
    return {k: v for k, v in summary.items() if isinstance(v, (int, float, str))}


def tick(store, slot=None):
    with store.db() as db:
        items = listing(db)
    now = datetime.now().isoformat(timespec='minutes')
    for item in items:
        if item['next'] and item['next'] <= now:
            run(store, item['dataset'], slot=slot, scheduled=True)


def loop(store, stop, slot=None, interval=60):
    while not stop.is_set():
        try:
            tick(store, slot)
        except Exception:
            logging.exception('Falha ao verificar as fontes automáticas.')
        stop.wait(interval)
