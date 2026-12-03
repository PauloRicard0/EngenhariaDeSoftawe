"""Ciclo de vida das contas (12.6): primeiro administrador, recuperação, senha temporária, sessões e TVs pareadas.

Tudo aqui é aditivo ao esquema 16: tabelas novas criadas com IF NOT EXISTS em toda abertura, sem tocar nas tabelas
auditadas (`users`) nem exigir migração. Assim uma instalação 12.5.x recebe a 12.6 pela Central de atualizações.

Regras:
* Sessão de pessoa: deslizante, 12 h sem uso encerram; limite absoluto de 7 dias desde o login.
* Sessão de dispositivo (TV pareada): somente para contas de perfil TV ou Gestor, sem senha humana, revogável;
  renovada enquanto a TV estiver em uso, limite absoluto de 400 dias.
* Senha definida pelo administrador é temporária: vale 24 h e obriga a troca no primeiro acesso.
* Códigos de recuperação: 10 por administrador, uso único, guardados só como resumo PBKDF2.
"""
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import secrets

from audit import record_event

USER_IDLE = timedelta(hours=12)
USER_ABSOLUTE = timedelta(days=7)
DEVICE_IDLE = timedelta(days=30)
DEVICE_ABSOLUTE = timedelta(days=400)
TEMPORARY_PASSWORD = timedelta(hours=24)
PAIRING_TTL = timedelta(minutes=10)
TOUCH_EVERY = timedelta(minutes=5)
RECENT_IDENTITY = timedelta(minutes=5)
RECOVERY_CODES = 10
DEVICE_ROLES = ('tv', 'gestor')

SCHEMA = """
CREATE TABLE IF NOT EXISTS account_policy (
    name TEXT PRIMARY KEY REFERENCES users(name) ON DELETE CASCADE,
    must_change INTEGER NOT NULL DEFAULT 0, temp_expires TEXT,
    last_login TEXT, last_ip TEXT, last_failure TEXT, failures INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS recovery_code (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL REFERENCES users(name) ON DELETE CASCADE,
    digest TEXT NOT NULL, created TEXT NOT NULL, used TEXT
);
CREATE INDEX IF NOT EXISTS recovery_code_name ON recovery_code(name, used);
CREATE TABLE IF NOT EXISTS session_meta (
    token TEXT PRIMARY KEY REFERENCES session(token) ON DELETE CASCADE,
    created TEXT NOT NULL, last_seen TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'user', device TEXT
);
CREATE TABLE IF NOT EXISTS session_identity_confirmation (
    token TEXT PRIMARY KEY REFERENCES session(token) ON DELETE CASCADE,
    confirmed TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS device (
    id TEXT PRIMARY KEY, label TEXT NOT NULL, account TEXT NOT NULL REFERENCES users(name) ON DELETE CASCADE,
    created TEXT NOT NULL, created_by TEXT NOT NULL, last_seen TEXT, revoked TEXT
);
CREATE TABLE IF NOT EXISTS device_pairing (
    digest TEXT PRIMARY KEY, label TEXT NOT NULL, account TEXT NOT NULL REFERENCES users(name) ON DELETE CASCADE,
    expires TEXT NOT NULL, created_by TEXT NOT NULL
);
"""


def ensure(db):
    db.executescript(SCHEMA)


def utcnow():
    return datetime.now(timezone.utc).replace(microsecond=0)


def iso(moment):
    return moment.isoformat(timespec='seconds')


def _digest(secret, salt=None):
    salt = salt or secrets.token_hex(16)
    rounds = 120_000 if len(salt) == 16 else 600_000
    return salt + ':' + hashlib.pbkdf2_hmac('sha256', secret.encode(), bytes.fromhex(salt), rounds).hex()


def _matches(secret, stored):
    salt = stored.split(':', 1)[0]
    return hmac.compare_digest(_digest(secret, salt), stored)


def _normal_code(code):
    return ''.join(ch for ch in str(code or '').upper() if ch.isalnum())


# ---------------------------------------------------------------- situação da instalação

def setup_status(db):
    """`ready`, `no_accounts` (banco novo) ou `no_admin` (contas existem, nenhum administrador ativo)."""
    if not db.execute('SELECT 1 FROM users LIMIT 1').fetchone():
        return 'no_accounts'
    if not db.execute("SELECT 1 FROM users WHERE role='administrador' AND active=1 LIMIT 1").fetchone():
        return 'no_admin'
    return 'ready'


def policy(db, name):
    row = db.execute('SELECT * FROM account_policy WHERE name=?', (name,)).fetchone()
    return dict(row) if row else dict(name=name, must_change=0, temp_expires=None, last_login=None, last_ip=None,
                                      last_failure=None, failures=0)


def _upsert_policy(db, name, **values):
    current = policy(db, name)
    current.update(values)
    db.execute('INSERT INTO account_policy(name,must_change,temp_expires,last_login,last_ip,last_failure,failures) '
               'VALUES(:name,:must_change,:temp_expires,:last_login,:last_ip,:last_failure,:failures) '
               'ON CONFLICT(name) DO UPDATE SET must_change=excluded.must_change,temp_expires=excluded.temp_expires,'
               'last_login=excluded.last_login,last_ip=excluded.last_ip,last_failure=excluded.last_failure,'
               'failures=excluded.failures', current)


def mark_temporary(db, name, now=None):
    """Senha definida por outra pessoa: troca obrigatória no primeiro acesso e validade de 24 h."""
    now = now or utcnow()
    _upsert_policy(db, name, must_change=1, temp_expires=iso(now + TEMPORARY_PASSWORD))


def clear_temporary(db, name):
    _upsert_policy(db, name, must_change=0, temp_expires=None)


def temporary_expired(db, name, now=None):
    record = policy(db, name)
    return bool(record['must_change'] and record['temp_expires'] and record['temp_expires'] <= iso(now or utcnow()))


def login_succeeded(db, name, ip, now=None):
    _upsert_policy(db, name, last_login=iso(now or utcnow()), last_ip=ip or '', failures=0)


def login_failed(db, name, now=None):
    if not db.execute('SELECT 1 FROM users WHERE name=?', (name,)).fetchone():
        return
    record = policy(db, name)
    _upsert_policy(db, name, last_failure=iso(now or utcnow()), failures=int(record['failures'] or 0) + 1)


LOCK_AFTER = 10
LOCK_FOR = timedelta(minutes=10)


def locked(db, name, now=None):
    """Bloqueio por conta que sobrevive ao reinício do servidor: 10 falhas seguidas travam a conta por 10 minutos."""
    record = policy(db, name)
    if int(record['failures'] or 0) < LOCK_AFTER or not record['last_failure']:
        return False
    return datetime.fromisoformat(record['last_failure']) + LOCK_FOR > (now or utcnow())


def overview(db):
    """Último acesso, sessões ativas, falhas recentes e troca pendente de cada conta (lista de Usuários)."""
    now = iso(utcnow())
    sessions = {row[0]: row[1] for row in db.execute(
        "SELECT s.name, count(*) FROM session s LEFT JOIN session_meta m ON m.token=s.token "
        "WHERE s.expires>? AND COALESCE(m.kind,'user')='user' GROUP BY s.name", (now,))}
    result = {}
    for row in db.execute('SELECT name FROM users'):
        record = policy(db, row[0])
        result[row[0]] = dict(last_login=record['last_login'], sessions=sessions.get(row[0], 0),
                              failures=record['failures'], must_change=bool(record['must_change']),
                              temp_expired=temporary_expired(db, row[0]),
                              recovery_codes=db.execute('SELECT count(*) FROM recovery_code WHERE name=? AND used IS NULL',
                                                        (row[0],)).fetchone()[0])
    return result


# ---------------------------------------------------------------- sessões

def start_session(db, token_digest, name, *, kind='user', device=None, now=None):
    now = now or utcnow()
    idle = DEVICE_IDLE if kind == 'device' else USER_IDLE
    db.execute('INSERT INTO session VALUES(?,?,?)', (token_digest, name, iso(now + idle)))
    db.execute('INSERT INTO session_meta(token,created,last_seen,kind,device) VALUES(?,?,?,?,?)',
               (token_digest, iso(now), iso(now), kind, device))


class IdentityConfirmationRequired(Exception):
    """The current person session needs a recent identity confirmation."""


def require_recent_identity(db, token_digest, now=None):
    row=db.execute('''SELECT COALESCE(m.kind,'user') AS kind, m.created, c.confirmed FROM session s
                      LEFT JOIN session_meta m ON m.token=s.token
                      LEFT JOIN session_identity_confirmation c ON c.token=s.token WHERE s.token=?''',(token_digest,)).fetchone()
    if row and row['kind']=='user' and (row['confirmed'] or row['created']):
        latest=datetime.fromisoformat(row['confirmed'] or row['created'])
        elapsed=(now or utcnow())-latest
        if timedelta(0)<=elapsed<RECENT_IDENTITY:
            return
    raise IdentityConfirmationRequired('Confirme sua identidade para continuar esta ação administrativa.')


def confirm_identity(db, token_digest, now=None):
    db.execute('''INSERT INTO session_identity_confirmation VALUES(?,?)
                  ON CONFLICT(token) DO UPDATE SET confirmed=excluded.confirmed''',(token_digest,iso(now or utcnow())))


def cookie_age(kind='user'):
    return int((DEVICE_ABSOLUTE if kind == 'device' else USER_ABSOLUTE).total_seconds())


def renewal(meta, now=None):
    """Nova validade da sessão deslizante, ou None se ainda não é hora de gravar (no máximo a cada 5 min)."""
    now = now or utcnow()
    if not meta:
        return None
    last = datetime.fromisoformat(meta['last_seen'])
    if now - last < TOUCH_EVERY:
        return None
    created = datetime.fromisoformat(meta['created'])
    device = meta['kind'] == 'device'
    limit = created + (DEVICE_ABSOLUTE if device else USER_ABSOLUTE)
    return iso(min(now + (DEVICE_IDLE if device else USER_IDLE), limit))


def touch(db, token_digest, now=None):
    """Estende a sessão em uso. Sessões antigas (sem metadados, de antes da 12.6) mantêm a validade original."""
    now = now or utcnow()
    meta = db.execute('SELECT * FROM session_meta WHERE token=?', (token_digest,)).fetchone()
    expires = renewal(meta, now)
    if expires is None:
        return False
    db.execute('UPDATE session SET expires=? WHERE token=? AND expires>?', (expires, token_digest, iso(now)))
    db.execute('UPDATE session_meta SET last_seen=? WHERE token=?', (iso(now), token_digest))
    if meta['device']:
        db.execute('UPDATE device SET last_seen=? WHERE id=?', (iso(now), meta['device']))
    return True


def purge(db, now=None):
    """Faxina de sessões vencidas e códigos de pareamento expirados (thread de manutenção)."""
    stamp = iso(now or utcnow())
    removed = db.execute('DELETE FROM session WHERE expires<=?', (stamp,)).rowcount
    db.execute('DELETE FROM device_pairing WHERE expires<=?', (stamp,))
    return removed


# ---------------------------------------------------------------- códigos de recuperação

def new_recovery_codes(db, name, actor, now=None):
    """Gera 10 códigos novos (os anteriores deixam de valer). Devolve os códigos em claro, mostrados uma única vez."""
    row = db.execute('SELECT role,active FROM users WHERE name=?', (name,)).fetchone()
    if not row or row['role'] != 'administrador':
        raise ValueError('Códigos de recuperação são só para contas de Administrador.')
    now = now or utcnow()
    db.execute('DELETE FROM recovery_code WHERE name=?', (name,))
    alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    codes = []
    for _ in range(RECOVERY_CODES):
        raw = ''.join(secrets.choice(alphabet) for _ in range(12))
        codes.append('-'.join(raw[i:i + 4] for i in range(0, 12, 4)))
        db.execute('INSERT INTO recovery_code(name,digest,created) VALUES(?,?,?)', (name, _digest(raw), iso(now)))
    record_event(db, 'Segurança de conta', name, 'Gerou códigos de recuperação', None,
                 '{"quantidade":%d,"por":%s}' % (RECOVERY_CODES, _json(actor)))
    return codes


def dummy_check(code):
    _matches(_normal_code(code) or 'x', _digest('pcm-recuperacao-inexistente'))


def use_recovery_code(db, name, code, now=None):
    """Consome um código válido da conta. Devolve True se aceitou."""
    raw = _normal_code(code)
    if len(raw) != 12:
        return False
    for row in db.execute('SELECT id,digest FROM recovery_code WHERE name=? AND used IS NULL', (name,)).fetchall():
        if _matches(raw, row['digest']):
            db.execute('UPDATE recovery_code SET used=? WHERE id=?', (iso(now or utcnow()), row['id']))
            return True
    return False


# ---------------------------------------------------------------- TVs pareadas

def new_pairing(db, label, account, actor, now=None):
    """Código de 6 dígitos, válido por 10 min, para a TV entrar com a conta escolhida sem digitar senha."""
    label = ' '.join(str(label or '').split())[:60]
    if not label:
        raise ValueError('Dê um nome à TV (ex.: TV Box Central).')
    row = db.execute('SELECT role,active,permissions FROM users WHERE name=?', (account,)).fetchone()
    if not row or not row['active']:
        raise ValueError('Escolha uma conta ativa para a TV.')
    if row['role'] not in DEVICE_ROLES:
        raise ValueError('A TV só pode usar conta de perfil TV ou Gestor (somente leitura).')
    if json.loads(row['permissions']):
        raise ValueError('A conta da TV deve ser somente leitura, sem permissões de operação. Use outra conta para o gestor que aponta ou autoriza entradas.')
    now = now or utcnow()
    code = f'{secrets.randbelow(1_000_000):06d}'
    db.execute('INSERT OR REPLACE INTO device_pairing VALUES(?,?,?,?,?)',
               (hashlib.sha256(code.encode()).hexdigest(), label, account, iso(now + PAIRING_TTL), actor))
    return code


def redeem_pairing(db, code, now=None):
    """Troca o código por um dispositivo. Devolve (device_id, conta) ou None."""
    code = ''.join(ch for ch in str(code or '') if ch.isdigit())
    if len(code) != 6:
        return None
    digest = hashlib.sha256(code.encode()).hexdigest()
    now = now or utcnow()
    row = db.execute('SELECT * FROM device_pairing WHERE digest=? AND expires>?', (digest, iso(now))).fetchone()
    if not row:
        return None
    db.execute('DELETE FROM device_pairing WHERE digest=?', (digest,))
    account = db.execute('SELECT role,active,permissions FROM users WHERE name=?', (row['account'],)).fetchone()
    if not account or not account['active'] or account['role'] not in DEVICE_ROLES or json.loads(account['permissions']):
        return None
    device = secrets.token_hex(8)
    db.execute('INSERT INTO device(id,label,account,created,created_by,last_seen) VALUES(?,?,?,?,?,?)',
               (device, row['label'], row['account'], iso(now), row['created_by'], iso(now)))
    record_event(db, 'Dispositivo pareado', row['label'], 'Pareou', None,
                 '{"conta":%s,"dispositivo":%s}' % (_json(row['account']), _json(device)))
    return device, row['account']


def devices(db):
    now = iso(utcnow())
    online = {row[0] for row in db.execute(
        'SELECT m.device FROM session_meta m JOIN session s ON s.token=m.token WHERE m.device IS NOT NULL AND s.expires>?', (now,))}
    return [dict(id=row['id'], label=row['label'], account=row['account'], created=row['created'],
                 created_by=row['created_by'], last_seen=row['last_seen'], revoked=row['revoked'],
                 active=row['revoked'] is None and row['id'] in online)
            for row in db.execute('SELECT * FROM device ORDER BY revoked IS NOT NULL, label')]


def revoke_device(db, device, now=None):
    row = db.execute('SELECT label FROM device WHERE id=?', (device,)).fetchone()
    if not row:
        raise ValueError('Dispositivo não encontrado.')
    db.execute('UPDATE device SET revoked=? WHERE id=? AND revoked IS NULL', (iso(now or utcnow()), device))
    tokens = [r[0] for r in db.execute('SELECT token FROM session_meta WHERE device=?', (device,))]
    for token in tokens:
        db.execute('DELETE FROM session WHERE token=?', (token,))
    record_event(db, 'Dispositivo pareado', row['label'], 'Revogou', None, '{"sessoes":%d}' % len(tokens))
    return len(tokens)


def _json(value):
    import json
    return json.dumps(value, ensure_ascii=False)
