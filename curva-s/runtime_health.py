"""Independent, read-only evidence for PCM, the corporate HTTPS route and backups."""
import contextlib
import datetime as dt
import http.client
import json
from pathlib import Path
import re
import socket
import ssl
import threading
import time
from urllib.parse import urlsplit

import backup_engine

UTC = dt.timezone.utc
HEALTH_MAX_AGE = 90
CATALOG_TAIL_BYTES = 64 * 1024

HTTPS_CAUSES = {
    'dns': ('O nome do endereço corporativo não foi resolvido.', 'Confira o DNS do endereço com a TI.'),
    'tls': ('O certificado apresentado pelo endereço corporativo não foi validado.', 'Confira validade, nome e cadeia de confiança do certificado com a TI.'),
    'timeout': ('O endereço corporativo não respondeu no prazo da sondagem.', 'Confira o acesso HTTPS, a rede e o proxy reverso.'),
    'connection': ('A conexão com o endereço corporativo falhou.', 'Confira o listener HTTPS e a publicação no IIS ou no servidor direto.'),
    'http': ('O endereço corporativo respondeu com erro HTTP.', 'Confira a publicação e o encaminhamento de /healthz no proxy reverso.'),
    'response': ('A resposta HTTPS não confirmou a saúde do PCM.', 'Confira a regra de encaminhamento de /healthz e a instância publicada.'),
    'configuration': ('O endereço corporativo HTTPS está inválido.', 'Confira a URL HTTPS em Acesso e rede no PCM Server.'),
}


def utc_stamp(now=None):
    return (now or dt.datetime.now(UTC)).isoformat(timespec='seconds')


def parse_stamp(raw):
    try:
        value = dt.datetime.fromisoformat(raw)
        return value.astimezone(UTC) if value.tzinfo is not None else None
    except (ValueError, TypeError, OverflowError):
        return None


def read_status(path):
    try:
        with Path(path).open('rb') as stream:
            value = json.loads(stream.read(64 * 1024))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError, UnicodeError):
        return {}


def _https_failure(code, http_status=None):
    return dict(state='unavailable', code=code, checked_at=utc_stamp(), http_status=http_status)


def probe_corporate_https(origin, *, connection=http.client.HTTPSConnection):
    """Probe only the configured origin. TLS verification stays on and redirects are never followed."""
    try:
        url = urlsplit(origin)
        if (url.scheme != 'https' or not url.hostname or url.username is not None or url.password is not None
                or url.path not in ('', '/') or url.query or url.fragment):
            return _https_failure('configuration')
        port = url.port or 443
    except (TypeError, ValueError):
        return _https_failure('configuration')
    try:
        with contextlib.closing(connection(url.hostname, port, timeout=4)) as client:
            client.request('GET', '/healthz', headers={'Accept':'application/json'})
            response = client.getresponse()
            if response.status != 200:
                return _https_failure('http', response.status)
            try:
                body = json.loads(response.read(4096))
            except (ValueError, UnicodeError):
                return _https_failure('response')
            if not isinstance(body, dict) or body.get('ok') is not True:
                return _https_failure('response')
    except socket.gaierror:
        return _https_failure('dns')
    except ssl.SSLError:
        return _https_failure('tls')
    except TimeoutError:
        return _https_failure('timeout')
    except (OSError, http.client.HTTPException):
        return _https_failure('connection')
    return dict(state='available', checked_at=utc_stamp())


class CorporateProbe:
    """One bounded network check in the background; the backend heartbeat carries on independently."""
    def __init__(self, interval=30, *, clock=time.monotonic, probe=probe_corporate_https):
        self.interval, self.clock, self.probe = interval, clock, probe
        self._lock = threading.Lock()
        self._origin = None
        self._result = {}
        self._busy = False
        self._due = 0
        self._generation = 0

    def sample(self, origin):
        with self._lock:
            if self._origin != origin:
                self._origin = origin
                self._result = {}
                self._due = 0
                self._generation += 1
            now = self.clock()
            if origin and not self._busy and now >= self._due:
                self._busy = True
                self._due = now + self.interval
                threading.Thread(target=self._read, args=(origin, self._generation), daemon=True).start()
            return dict(self._result)

    def _read(self, origin, generation):
        try:
            result = self.probe(origin)
        except Exception:
            result = _https_failure('connection')
        with self._lock:
            if self._generation == generation:
                self._result = result
            self._busy = False


def corporate_status(mode, probe, now=None):
    if mode not in ('iis', 'direct'):
        return dict(state='not_configured', detail='HTTPS corporativo não configurado nesta instalação.',
                    action='Consulte o modo de hospedagem em Acesso e rede no PCM Server.')
    checked = parse_stamp(probe.get('checked_at'))
    age = ((now or dt.datetime.now(UTC))-checked).total_seconds() if checked else None
    if checked is None or age < 0 or age > HEALTH_MAX_AGE:
        return dict(state='unverified', checked_at=utc_stamp(checked) if checked else None,
                    detail='Nenhuma sondagem recente do endereço HTTPS configurado.',
                    action='Confira o sinal no PCM Server e teste o endereço a partir da rede corporativa.')
    if probe.get('state') == 'available':
        return dict(state='available', checked_at=utc_stamp(checked),
                    detail='A rota /healthz respondeu pelo endereço HTTPS, a partir do servidor PCM.',
                    action='Se um dispositivo falhar, confira a rede e a confiança no certificado nesse dispositivo.')
    detail, action = HTTPS_CAUSES.get(probe.get('code'), HTTPS_CAUSES['connection'])
    status = probe.get('http_status')
    if probe.get('code') == 'http' and type(status) is int and 100 <= status <= 599:
        detail = f'O endereço corporativo retornou HTTP {status} em /healthz.'
    return dict(state='unavailable', checked_at=utc_stamp(checked), code=probe.get('code'), detail=detail, action=action)


def _catalog_tail(folder):
    try:
        with (folder / backup_engine.CATALOG).open('rb') as stream:
            skip = max(0, stream.seek(0, 2) - CATALOG_TAIL_BYTES)
            stream.seek(skip)
            lines = stream.read(CATALOG_TAIL_BYTES).splitlines()
    except OSError:
        return
    for line in reversed(lines[bool(skip):]):
        try:
            entry = json.loads(line)
            if isinstance(entry, dict):
                yield entry
        except (ValueError, UnicodeError):
            continue


def _verified_entry(folder, identity, now):
    for entry in _catalog_tail(folder):
        file = entry.get('file')
        created = parse_stamp(entry.get('created'))
        if (entry.get('database_id') != identity or not isinstance(file, str)
                or not re.fullmatch(r'pcm-[a-z0-9-]+\.sqlite3', file)
                or not re.fullmatch(r'[a-fA-F0-9]{64}', str(entry.get('sha256', '')))
                or not created or created > now):
            continue
        try:
            target = folder / file
            if target.is_file() and not target.is_symlink() and target.stat().st_size == entry.get('bytes'):
                return created
        except OSError:
            continue
    return None


def backup_status(database, identity, now=None):
    """Use local catalogued copies and recorded outcomes; never scan remote storage here."""
    now = now or dt.datetime.now(UTC)
    folder = Path(database).resolve().parent
    catalog = folder / 'backups'
    verified = None
    if isinstance(identity, str) and re.fullmatch(r'[a-f0-9]{32}', identity):
        verified = max((date for directory in (catalog, catalog/('pcm-'+identity))
                        if (date := _verified_entry(directory, identity, now)) is not None), default=None)
    local = (dict(state='verified', checked_at=utc_stamp(verified), age_seconds=int((now-verified).total_seconds()),
                  detail='Última cópia catalogada da base atual, verificada na criação.',
                  action='Confira o ensaio de restauração para saber quando uma cópia foi testada.')
             if verified else dict(state='unverified', detail='Nenhuma cópia local verificada encontrada no catálogo da base atual.',
                                   action='No PCM Server, abra Dados e backups e use Fazer backup agora.'))
    runtime = folder / 'corporate'
    record = read_status(runtime / 'onedrive_backup.json')
    if not backup_engine.status_matches(record, identity):
        replica = dict(state='unverified', detail='Nenhuma tentativa confirmada para a base atual.',
                       action='Confira os destinos em Dados e backups no PCM Server.')
    else:
        ok = record.get('ok') is True
        target_states = record.get('destinations')
        failed = sum(isinstance(item, dict) and item.get('ok') is False
                     for item in target_states) if isinstance(target_states, list) else 0
        last_attempt = parse_stamp(record.get('last_attempt') if not ok else record.get('last_check') or record.get('last_success'))
        last_success = parse_stamp(record.get('last_success'))
        replica = dict(state='verified' if ok else 'unavailable',
                       checked_at=utc_stamp(last_attempt) if last_attempt else None,
                       last_success=utc_stamp(last_success) if last_success else None,
                       detail=('Réplica confirmada na última execução registrada.' if ok else
                               'Falha na última tentativa de réplica.'+(f' Destinos com falha: {failed}.' if failed else '')),
                       action=('Confira a sincronização externa quando aplicável.' if ok else
                               'Revise o destino de réplica e os logs de backup no PCM Server.'))
    drill = read_status(runtime / 'restore_drill.json')
    if not backup_engine.status_matches(drill, identity):
        recovery = dict(state='unverified', detail='Ainda sem ensaio registrado para a base atual.',
                        action='No PCM Server, use Dados e backups → Testar recuperação.')
    else:
        stamp = parse_stamp(drill.get('stamp'))
        recovery = dict(state='verified' if drill.get('ok') is True else 'unavailable',
                        checked_at=utc_stamp(stamp) if stamp else None,
                        detail=('Último ensaio de restauração concluído.' if drill.get('ok') is True else
                                'Falha no último ensaio de restauração.'),
                        action='Confira o resultado em Dados e backups → Testar recuperação.')
    return dict(local_backup=local, replica=replica, recovery=recovery)


def read_system_health(database, identity, *, mode, child_pid, now=None):
    now = now or dt.datetime.now(UTC)
    record = read_status(Path(database).resolve().parent / 'corporate' / 'state.json')
    try:
        age = now.timestamp() - float(record.get('heartbeat', 0))
    except (ValueError, TypeError):
        age = -1
    probe = record.get('corporate_https')
    confirmed = (record.get('database_id') == identity and record.get('child_pid') == child_pid
                 and 0 <= age <= HEALTH_MAX_AGE and isinstance(probe, dict))
    return dict(application=dict(state='available', checked_at=utc_stamp(now),
                                 detail='A instância Python respondeu à leitura desta tela.'),
                corporate_https=corporate_status(mode, probe if confirmed else {}, now),
                **backup_status(database, identity, now))
