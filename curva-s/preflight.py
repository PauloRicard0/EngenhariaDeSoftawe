"""Verificação antes de iniciar o PCM Server (12.6).

Antes, uma falha de partida aparecia como um texto longo no topo do painel. Agora cada condição vira um item com
situação (`ok`, `warn`, `fail`), o que foi visto e o que fazer. `fail` impede a partida; `warn` só avisa.
A verificação consulta a configuração e testa a escrita da réplica com um arquivo temporário exclusivo.
"""
import argparse
import datetime as dt
import json
from pathlib import Path
import socket
import sys
import tempfile
from urllib.parse import urlsplit

UTC = dt.timezone.utc


def item(state, label, detail='', fix=''):
    return dict(state=state, label=label, detail=detail, fix=fix)


def _read_json(path):
    try:
        value = json.loads(Path(path).read_text(encoding='utf-8-sig'))
        return value if isinstance(value, dict) else None
    except (OSError, ValueError):
        return None


def _age(stamp, now):
    try:
        moment = dt.datetime.fromisoformat(stamp)
    except (TypeError, ValueError):
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return now - moment


def _human(delta):
    minutes = int(delta.total_seconds() // 60)
    if minutes < 60:
        return f'há {max(minutes, 0)} min'
    if minutes < 48 * 60:
        return f'há {minutes // 60} h'
    return f'há {minutes // 1440} dias'


def run(config_path, *, running=False, now=None, port_probe=None):
    """Lista de verificações para a configuração em `config_path`."""
    import corporate_setup
    import storage
    now = now or dt.datetime.now(UTC)
    checks = []
    checks.append(item('ok' if sys.version_info >= (3, 11) else 'fail', 'Python 3.11 ou superior',
                       'Encontrado ' + '.'.join(map(str, sys.version_info[:3])), 'Instale o Python 3.11+ (64 bits) autorizado pela TI.'))
    config_path = Path(config_path)
    raw = _read_json(config_path)
    if raw is None:
        checks.append(item('fail', 'Configuração da instalação', 'Arquivo não encontrado ou inválido: ' + str(config_path),
                           'Dados e backups → Gerenciar banco e instalação.'))
        return checks
    checks.append(item('ok' if raw.get('approved_by_it') is True else 'fail', 'Autorização da TI registrada',
                       '' if raw.get('approved_by_it') is True else 'corporate.json sem approved_by_it.',
                       'Confirme a autorização na configuração da instalação.'))
    try:
        db = corporate_setup.resolve_path(raw['db'], config_path.parent)
    except (KeyError, TypeError, ValueError):
        db = None
    if not db or not Path(db).is_file():
        checks.append(item('fail', 'Banco operacional', 'Não encontrado: ' + str(db or '—'), 'Dados e backups → Gerenciar banco e instalação.'))
        return checks
    db = Path(db)
    database_id=None
    if corporate_setup.synced_path(db):
        checks.append(item('fail', 'Banco fora do OneDrive', str(db), 'Mova o banco para um disco local (Gerenciar banco e instalação).'))
    try:
        with storage.readonly(db) as conn:
            storage.verify_database(conn)
            schema = conn.execute('PRAGMA user_version').fetchone()[0]
            database_id=conn.execute('SELECT value FROM database_identity WHERE id=1').fetchone()[0]
            names = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            admins = conn.execute("SELECT name FROM users WHERE role='administrador' AND active=1 ORDER BY name").fetchall()
            accounts = conn.execute('SELECT count(*) FROM users').fetchone()[0]
            logins = [row[0] for row in conn.execute('SELECT name FROM users')]
        size = db.stat().st_size / 1e6
        checks.append({**item('ok' if schema == storage.SCHEMA_VERSION else 'fail', 'Banco íntegro e na versão certa',
                              f'{db.name} · {size:.1f} MB · esquema {schema} · geração {database_id[:8]}',
                              '' if schema == storage.SCHEMA_VERSION else 'Gerenciar banco e instalação → Iniciar projeto a partir de backup (migração em cópia).'),
                       'schema':schema,'database_id':database_id})
        if accounts == 0:
            checks.append(item('fail', 'Existe ao menos um administrador', 'Banco sem nenhuma conta.', 'Acesso e rede → Contas de administrador.'))
        elif not admins:
            checks.append(item('fail', 'Existe ao menos um administrador', 'Nenhum administrador ativo.', 'Acesso e rede → Contas de administrador.'))
        else:
            single = len(admins) == 1
            codes = 0
            if 'recovery_code' in names:
                with storage.readonly(db) as conn:
                    codes = conn.execute('SELECT count(*) FROM recovery_code WHERE used IS NULL').fetchone()[0]
            checks.append(item('warn' if single and not codes else 'ok', 'Existe ao menos um administrador',
                               ', '.join(row[0] for row in admins) + ('' if codes else ' · sem códigos de recuperação'),
                               'Gere códigos de recuperação ou cadastre um segundo administrador.' if single and not codes else ''))
        folded = {}
        for name in logins:
            folded.setdefault(storage.login_key(name), []).append(name)
        clashes = [group for group in folded.values() if len(group) > 1]
        if clashes:
            checks.append(item('warn', 'Logins únicos', 'Só diferem em maiúsculas: ' + '; '.join(' / '.join(g) for g in clashes),
                               'Desative ou renomeie uma das contas na Central de Administração.'))
    except Exception as error:
        checks.append(item('fail', 'Banco íntegro e na versão certa', str(error), 'Dados e backups → Testar recuperação com o último backup.'))
    replica = raw.get('replica')
    if not replica:
        checks.append(item('fail', 'Destino das cópias de segurança', 'Não configurado.', 'Dados e backups → Escolher destino dos backups.'))
    else:
        target = corporate_setup.resolve_path(replica, config_path.parent)
        writable = target.is_dir()
        if writable:
            try:
                with tempfile.NamedTemporaryFile(mode='wb',dir=target,prefix='.pcm-preflight-') as probe:
                    probe.write(b'ok')
            except OSError:
                writable = False
        checks.append(item('ok' if writable else 'warn', 'Destino das cópias gravável', str(target),
                           '' if writable else 'Confira a pasta/compartilhamento; as cópias locais continuam sendo feitas.'))
    runtime = db.parent / 'corporate'
    status = _read_json(runtime / 'onedrive_backup.json') or {}
    import backup_engine
    matched=(backup_engine.status_matches(status,database_id) and bool(status.get('local_copy'))
             and Path(status['local_copy']).is_file())
    last = (status.get('last_check') if status.get('skipped_unchanged') else status.get('last_success')) if matched else None
    age = _age(last, now) if last else None
    if age is None:
        checks.append(item('warn', 'Última cópia de segurança', 'Nenhuma cópia confirmada para a geração atual.', 'Será feita ao iniciar.'))
    else:
        good=status.get('ok') and age <= dt.timedelta(hours=26)
        checks.append(item('ok' if good else 'warn', 'Última cópia de segurança',
                           ('Estado sem alterações conferido ' if status.get('skipped_unchanged') else 'Cópia confirmada ')+_human(age)
                           + ('' if status.get('ok') else ' · última tentativa falhou: ' + str(status.get('error', ''))[:120]),
                           '' if good else 'Faça um backup agora e confira o destino.'))
    drill = _read_json(runtime / 'restore_drill.json')
    if backup_engine.status_matches(drill,database_id):
        drill_age = _age(drill.get('stamp'), now)
        state = 'ok' if drill.get('ok') and drill_age is not None and drill_age <= dt.timedelta(days=8) else 'warn'
        checks.append(item(state, 'Ensaio de restauração', (_human(drill_age) if drill_age else '—') + ' · ' + str(drill.get('detail', ''))[:160],
                           '' if state == 'ok' else 'Dados e backups → Testar recuperação.'))
    else:
        checks.append(item('warn', 'Ensaio de restauração', 'A geração atual ainda não foi ensaiada.', 'Roda ao iniciar uma nova geração e semanalmente com o servidor ligado.'))
    mode, bind, port = raw.get('mode'), raw.get('bind', '127.0.0.1'), raw.get('port')
    try:
        from deployment import operational_origin
        if mode not in ('direct','http','iis') or type(port) is not int or not 1<=port<=65535:
            raise ValueError('Informe o modo de hospedagem e uma porta válida.')
        origin=operational_origin(raw.get('origin') or '',mode,bind)
        if mode in ('direct','http') and (urlsplit(origin).port or (443 if mode=='direct' else 80))!=port:
            raise ValueError('A porta da origem deve ser a porta do servidor.')
    except (argparse.ArgumentTypeError,TypeError,ValueError) as error:
        checks.append(item('fail','Hospedagem configurada',str(error),'Acesso e rede → Escolher hospedagem.'))
    if mode in ('direct', 'http') and bind not in ('127.0.0.1', '0.0.0.0'):
        try:
            present = bind in corporate_setup.detect_ips()
        except Exception:
            present = True
        checks.append(item('ok' if present else 'fail', 'Endereço IP desta máquina', bind,
                           '' if present else 'O IP mudou. Acesso e rede → Trocar rede / IP e porta (o certificado e o QR acompanham).'))
    if type(port) is int and 1<=port<=65535 and not running:
        host = '127.0.0.1' if mode == 'iis' else bind
        free = (port_probe or _port_free)(host, port)
        label = f'Porta interna {port} do PCM' if mode == 'iis' else f'Porta {port} do PCM'
        checks.append(item('ok' if free else 'fail', label,
                           f'{host}:{port} disponível.' if free else f'{host}:{port} indisponível. A checagem da porta não identificou o serviço.',
                           '' if free else 'Confira Inicialização com Windows e a instalação vinculada. Se a porta for de outro serviço, consulte a TI em Acesso e rede.'))
    if mode == 'direct':
        try:
            import certificate_lifecycle as lifecycle
            info = lifecycle.certificate_info({**raw, 'db': str(db)})
            state = {'valid': 'ok', 'warning': 'warn'}.get(info.get('status'), 'fail' if info.get('status') in ('expired', 'not_yet_valid') else 'warn')
            checks.append(item(state, 'Certificado HTTPS', lifecycle.describe(info), '' if state == 'ok' else 'Acesso e rede → Certificados HTTPS.'))
        except Exception as error:
            checks.append(item('warn', 'Certificado HTTPS', str(error), 'Acesso e rede → Certificados HTTPS.'))
    return checks


def _port_free(host, port):
    with socket.socket() as probe:
        try:
            if sys.platform == 'win32':
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            probe.bind((host if host != '0.0.0.0' else '', port))
            return True
        except OSError:
            return False


def blocking(checks):
    return [check for check in checks if check['state'] == 'fail']


def summary(checks):
    fails, warns = sum(c['state'] == 'fail' for c in checks), sum(c['state'] == 'warn' for c in checks)
    if fails:
        return f'{fails} impedimento(s) para iniciar' + (f' · {warns} aviso(s)' if warns else '')
    if warns:
        return f'Pronto para iniciar · {warns} aviso(s)'
    return 'Tudo pronto para iniciar'
