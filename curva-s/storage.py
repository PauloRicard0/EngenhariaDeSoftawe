"""SQLite operacional, contas e cópias de segurança."""
from contextlib import closing, contextmanager
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import os
import secrets
import sqlite3
import threading

from audit import AUDIT_SCHEMA, attach, triggers
import account_lifecycle
import agenda_storage
import relational_model
import movement_audit
from catalog import stage_settings
from motor import annual_calendar
import commitment
import fleet_readiness
import mailer
import names
import planning
import replan
import routine_maintenance
import standards
import finance_integrity
import balance_links
import physical_registry
import command_receipt
import financial_sources
import reform_queue

APPLICATION_ID = 0x4F464943
SCHEMA_VERSION = 22

PERMISSIONS={'administrador':['config','plan','approve','edit','finance'],
             'planejador':['config','plan'],'encarregado':['edit'],'gestor':[],'tv':[]}
GRANTS=PERMISSIONS['administrador']+['users']
PERMISSIONS['administrador']=GRANTS
# Dedicated delegations are opt-in. Keep every existing role default unchanged.
from operational_permissions import LABELS as OPERATIONAL_GRANTS
GRANTS=GRANTS+list(OPERATIONAL_GRANTS)
SCHEMA="""
CREATE TABLE IF NOT EXISTS settings (id INTEGER PRIMARY KEY CHECK(id=1), data TEXT NOT NULL, revision INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS database_identity (id INTEGER PRIMARY KEY CHECK(id=1), value TEXT NOT NULL);
INSERT OR IGNORE INTO database_identity VALUES(1,lower(hex(randomblob(16))));
CREATE TABLE IF NOT EXISTS maintenance_structure (class_name TEXT NOT NULL, stage TEXT NOT NULL, data TEXT NOT NULL, PRIMARY KEY(class_name,stage));
CREATE TABLE IF NOT EXISTS activity (id TEXT PRIMARY KEY, fleet TEXT NOT NULL, stage TEXT NOT NULL, data TEXT NOT NULL, UNIQUE(fleet,stage));
CREATE TABLE IF NOT EXISTS baseline (id INTEGER PRIMARY KEY, approved TEXT NOT NULL, author TEXT NOT NULL, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS actual (id TEXT PRIMARY KEY REFERENCES activity(id), version INTEGER NOT NULL, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS users (name TEXT PRIMARY KEY, hash TEXT NOT NULL, role TEXT NOT NULL, permissions TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, scope TEXT NOT NULL DEFAULT '', access TEXT NOT NULL DEFAULT '', display TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS session (token TEXT PRIMARY KEY, name TEXT NOT NULL REFERENCES users(name), expires TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS location (id INTEGER PRIMARY KEY, fleet TEXT NOT NULL, author TEXT NOT NULL, stamp TEXT NOT NULL, box TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS location_fleet_id ON location(fleet,id);
CREATE TABLE IF NOT EXISTS entry_reservation (location_id INTEGER PRIMARY KEY REFERENCES location(id) ON DELETE CASCADE, activity TEXT NOT NULL REFERENCES activity(id) ON DELETE CASCADE, people TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS finance (id INTEGER PRIMARY KEY, activity TEXT NOT NULL REFERENCES activity(id), data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS substitution (id INTEGER PRIMARY KEY, request_id TEXT NOT NULL UNIQUE, baseline_id INTEGER NOT NULL REFERENCES baseline(id), planned_id TEXT NOT NULL REFERENCES activity(id), replacement_fleet TEXT NOT NULL, location_id INTEGER NOT NULL REFERENCES location(id), data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS cost_batch (id INTEGER PRIMARY KEY, stamp TEXT NOT NULL, author TEXT NOT NULL, kind TEXT NOT NULL, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS cost_line (id INTEGER PRIMARY KEY, batch INTEGER NOT NULL REFERENCES cost_batch(id), code TEXT NOT NULL, os TEXT NOT NULL, item_code TEXT NOT NULL, item TEXT NOT NULL, system TEXT NOT NULL, qty REAL NOT NULL, total REAL NOT NULL);
CREATE INDEX IF NOT EXISTS cost_line_key ON cost_line(code,os);
CREATE TABLE IF NOT EXISTS cost_plan (fleet TEXT PRIMARY KEY, amount REAL NOT NULL, author TEXT NOT NULL, stamp TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS substitution_location ON substitution(location_id,baseline_id,planned_id);
""" + finance_integrity.SCHEMA + financial_sources.SCHEMA + balance_links.SCHEMA + command_receipt.SCHEMA + physical_registry.SCHEMA + movement_audit.SCHEMA + planning.SCHEMA + replan.SCHEMA + commitment.SCHEMA + mailer.SCHEMA + fleet_readiness.SCHEMA + routine_maintenance.SCHEMA + agenda_storage.SCHEMA + reform_queue.SCHEMA + """
CREATE TRIGGER IF NOT EXISTS no_baseline_update BEFORE UPDATE ON baseline BEGIN SELECT RAISE(ABORT,'Planejamento aprovado protegido'); END;
CREATE TRIGGER IF NOT EXISTS no_baseline_delete BEFORE DELETE ON baseline BEGIN SELECT RAISE(ABORT,'Planejamento aprovado protegido'); END;
"""
# Índices só de desempenho (não mudam dados nem o esquema lógico): criados em toda abertura, também em bancos já na versão
# atual, sem exigir migração. Cobrem as consultas por frota, sessão, custo e a verificação de saídas de box a cada 30 s.
PERF_INDEXES = """
CREATE INDEX IF NOT EXISTS location_fleet_id ON location(fleet,id);
CREATE INDEX IF NOT EXISTS session_name ON session(name);
CREATE INDEX IF NOT EXISTS finance_activity ON finance(activity);
CREATE INDEX IF NOT EXISTS cost_line_key ON cost_line(code,os);
CREATE INDEX IF NOT EXISTS cost_line_batch ON cost_line(batch);
CREATE INDEX IF NOT EXISTS actual_box_exit_deferred ON actual(json_extract(data,'$.box_exit_deferred'))
    WHERE json_extract(data,'$.box_exit_deferred')=1;
"""


def ensure_indexes(db):
    db.executescript(PERF_INDEXES)
    db.executescript(command_receipt.ACTUAL_SCHEMA)
    db.executescript(mailer.EDITION_SCHEMA)
    mailer.migrate_secret(db)
    # 12.6: cost_line_code_os duplicava cost_line_key (mesmas colunas); só ocupa espaço e custo de escrita.
    db.execute('DROP INDEX IF EXISTS cost_line_code_os')
    # Extensões aditivas da 12.6 (contas, sessões, TVs pareadas, catálogo de cópias): sem migração de esquema.
    account_lifecycle.ensure(db)
    import reliability                     # O.S. importadas para MTBF/MTTR/disponibilidade (aditivo)
    reliability.ensure(db)
    import office_assets                   # ícones próprios da oficina (aditivo)
    office_assets.ensure(db)
    import cost_center                     # serviços em centro de custo, sem equipamento (aditivo)
    cost_center.ensure(db)
    import data_sources                    # fonte automática das planilhas (aditivo)
    data_sources.ensure(db)
    db.executescript(MIGRATION_SCHEMA)
    from audit import ensure_settings_diff
    ensure_settings_diff(db)
    from state_read_cache import install
    install(db)


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def default_config():
    return dict(organization='',season='26/27',accent='#155a43',attention=7,calendar=annual_calendar(),
                equipment=[],class_rules={},resources=dict(people=[],teams=[],boxes=[],absences=[]))

def encode(value):
    return json.dumps(value,ensure_ascii=False,allow_nan=False)

def password_hash(password,salt=None):
    salt=salt or secrets.token_hex(16)
    digest=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),600000)
    return salt+':'+digest.hex()

def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def account_data(name,password,role,permissions=None,keep_password=False):
    """Dados da conta. Com keep_password, a senha pode ficar em branco e a atual é mantida."""
    if isinstance(name,str):
        name=' '.join(name.split())
    if (not isinstance(name,str) or not name.strip() or len(name)>80 or role not in PERMISSIONS or
            not (keep_password and not password) and
            (not isinstance(password,str) or not 12<=len(password)<=256)):
        raise ValueError('Informe usuário, perfil válido e senha de pelo menos 12 caracteres.')
    grants=PERMISSIONS[role] if permissions is None else permissions
    if not isinstance(grants,list) or any(p not in GRANTS for p in grants) or (role=='tv' and grants):
        raise ValueError('Permissões incompatíveis com o perfil.')
    from operational_permissions import validate as validate_operational_grants
    validate_operational_grants(role,grants)
    return name,password_hash(password) if password else None,role,encode(grants)


def login_key(name):
    """Chave de comparação do login: sem espaços nas pontas e sem diferenciar maiúsculas (12.6)."""
    return ' '.join(str(name or '').split()).casefold()


def find_account(db,name,columns='*'):
    """Conta pelo login digitado: primeiro a grafia exata, depois a única conta com a mesma chave (12.6).

    Bases antigas podem ter duas contas que só diferem em maiúsculas; nesse caso só a grafia exata entra, para não
    escolher uma das duas por acaso.
    """
    exact=db.execute(f'SELECT {columns} FROM users WHERE name=?',(name,)).fetchone()
    if exact:
        return exact
    key=login_key(name)
    if not key:
        return None
    matches=[row['name'] for row in db.execute('SELECT name FROM users') if login_key(row['name'])==key]
    if len(matches)!=1:
        return None
    return db.execute(f'SELECT {columns} FROM users WHERE name=?',(matches[0],)).fetchone()


def login_collisions(db):
    """Grupos de contas que só diferem em maiúsculas ou espaços (relatório da verificação pré-partida)."""
    groups=defaultdict(list)
    for row in db.execute('SELECT name FROM users ORDER BY name'):
        groups[login_key(row[0])].append(row[0])
    return [names for names in groups.values() if len(names)>1]


def session_user(db,token):
    digest=token_hash(token)
    user=db.execute('SELECT u.* FROM users u JOIN session s ON s.name=u.name '
                    'WHERE s.token=? AND s.expires>? AND u.active=1',(digest,now())).fetchone()
    # A paired screen is always read-only, including legacy devices whose account
    # later gained operational grants. Interactive sessions keep the saved grants.
    if user and db.execute("SELECT 1 FROM session_meta WHERE token=? AND kind='device'",(digest,)).fetchone():
        return {**dict(user),'permissions':'[]','device_readonly':True}
    return user


def write_account(db,account,scope=None,access=None,display=None):
    """Grava a conta e preserva os valores opcionais que não foram enviados. `display` é o nome de exibição."""
    name,hashed,role,grants=account
    exists=db.execute('SELECT role,scope,access,display FROM users WHERE name=?',(name,)).fetchone()
    if not exists and any(login_key(row[0])==login_key(name) for row in db.execute('SELECT name FROM users')):
        raise ValueError('Já existe uma conta com esse login (maiúsculas e espaços não diferenciam contas).')
    if hashed is None and not exists:
        raise ValueError('Informe a senha da nova conta.')
    kept_scope=exists['scope'] if exists else ''
    kept_access=exists['access'] if exists and exists['role']==role else ''
    kept_display=exists['display'] if exists else ''
    db.execute('INSERT INTO users(name,hash,role,permissions,scope,access,display) VALUES(?,?,?,?,?,?,?) '
               'ON CONFLICT(name) DO UPDATE SET hash=COALESCE(?,hash),role=excluded.role,'
               'permissions=excluded.permissions,scope=excluded.scope,access=excluded.access,display=excluded.display',
               (name,hashed or '',role,grants,kept_scope if scope is None else scope,
                kept_access if access is None else access,kept_display if display is None else display,hashed))
    db.execute('DELETE FROM session WHERE name=?',(name,))


class Store:
    def __init__(self,path):
        self.path=Path(path)
        self._tx=threading.local()      # entregas (respostas HTTP) que aguardam o commit da escrita desta thread
        with closing(sqlite3.connect(self.path,timeout=10,isolation_level=None)) as db:
            version=db.execute('PRAGMA user_version').fetchone()[0]
            existing=is_office_database(db)
            if not existing and db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
                raise ValueError('Este banco pertence a outra versão. Abra o iniciador da nova instalação ou restaure uma cópia desta versão.')
            if db.execute('PRAGMA journal_mode=WAL').fetchone()[0]!='wal':
                raise ValueError('O SQLite precisa estar em um disco com suporte a WAL.')
            if existing and version==SCHEMA_VERSION:
                ensure_indexes(db)
                return
        snapshot=pre_migration_snapshot(self.path,version) if existing else None
        with self.db(True) as db:
            if not existing:
                db.executescript(f"BEGIN IMMEDIATE;\n{SCHEMA}{AUDIT_SCHEMA}{triggers()}"
                                 f"PRAGMA application_id={APPLICATION_ID}; PRAGMA user_version={SCHEMA_VERSION};")
                db.execute('INSERT OR IGNORE INTO settings VALUES(1,?,0)',(encode(default_config()),))
            else:
                columns={row[1] for row in db.execute('PRAGMA table_info(users)')}
                if 'active' not in columns:
                    db.execute('ALTER TABLE users ADD COLUMN active INTEGER NOT NULL DEFAULT 1')
                if 'scope' not in columns:
                    db.execute("ALTER TABLE users ADD COLUMN scope TEXT NOT NULL DEFAULT ''")
                if 'access' not in columns:
                    db.execute("ALTER TABLE users ADD COLUMN access TEXT NOT NULL DEFAULT ''")
                if 'display' not in columns:
                    db.execute("ALTER TABLE users ADD COLUMN display TEXT NOT NULL DEFAULT ''")
                replace=''.join(f'DROP TRIGGER IF EXISTS audit_users_{event};\n' for event in ('insert','update','delete'))
                db.executescript(f"BEGIN IMMEDIATE;\n{SCHEMA}{AUDIT_SCHEMA}{replace}{triggers()}")
                agenda_storage.migrate(db)
                finance_integrity.migrate(db)
                # Restore the settings audit trigger without implicitly committing.
                trigger=next(t for t in triggers().split("CREATE TRIGGER IF NOT EXISTS ") if t.startswith("audit_settings_update"))
                db.execute("CREATE TRIGGER IF NOT EXISTS "+trigger.strip())
                physical_registry.migrate(db)
                balance_links.import_legacy(db, self)
                db.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
            relational_model.install(db)
        with closing(sqlite3.connect(self.path,timeout=10,isolation_level=None)) as db:
            ensure_indexes(db)
            if existing:
                db.execute('INSERT INTO schema_migration(source,target,stamp,snapshot) VALUES(?,?,?,?)',
                           (version,SCHEMA_VERSION,now(),str(snapshot) if snapshot else ''))

    def hold(self,deliver):
        """Guarda `deliver` para depois do commit, se esta thread tem uma escrita em andamento.

        Devolve True quando guardou (quem chamou não entrega agora) e False quando pode entregar na hora. Assim a
        resposta HTTP de uma escrita só sai depois que a gravação existe para as outras conexões, e não segura a
        trava de escrita enquanto vai pela rede. Se a transação desfaz, a entrega é descartada.
        """
        pending=getattr(self._tx,'pending',None)
        if pending is None:
            return False
        pending.append(deliver)
        return True

    @contextmanager
    def db(self,write=False,actor='Sistema'):
        db=sqlite3.connect(self.path,timeout=10,isolation_level=None)
        db.row_factory=sqlite3.Row
        deliveries=[] if write else None
        outer=getattr(self._tx,'pending',None)
        if write:
            self._tx.pending=deliveries
        try:
            if write:
                attach(db,actor,now())
            db.execute('PRAGMA foreign_keys=ON')
            if write:
                db.execute('PRAGMA synchronous=EXTRA')
            db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()
            if write:
                self._tx.pending=outer
        # Só chega aqui depois de um commit bem-sucedido.
        for deliver in deliveries or ():
            deliver()

    def identity(self, db):
        return db.execute('SELECT value FROM database_identity WHERE id=1').fetchone()[0]

    def config(self,db):
        row=db.execute('SELECT * FROM settings').fetchone()
        return agenda_storage.hydrate(db,json.loads(row['data'])),row['revision']

    def tasks(self,db,*,include_archived=False):
        return relational_model.tasks(db,include_archived=include_archived)

    def tasks_for_fleet(self,db,fleet,*,include_archived=False):
        return relational_model.tasks(db,include_archived=include_archived,fleet=fleet)

    def maintenance_structure(self,db):
        rows = [stage_settings(json.loads(row['data'])) for row in db.execute('SELECT data FROM maintenance_structure')]
        return sorted(rows, key=lambda row: (row['position'], row['cls'], row['stage']))

    def standardized(self,db,plan,config=None):
        """Planejamento aprovado no padrão de nomes dos cadastros, depois de aplicada a padronização."""
        rules=names.reader(config if config is not None else self.config(db)[0])
        return rules.plan(plan) if rules else plan

    def describe_schedule(self,db,rows,version=None):
        rules=names.reader(self.config(db)[0])
        described=self.describe_labels(db,rows,version)
        return [rules.task(row) for row in described] if rules else described

    def describe_labels(self,db,rows,version=None):
        if all('activity' in row and 'system' in row for row in rows):
            return rows
        stages={(row['cls'],row['stage']):row for row in self.maintenance_structure(db)}
        if version is not None:
            approval=db.execute("SELECT id FROM audit_event WHERE entity='Baseline' AND action='Criou' "
                                "AND record_key=? ORDER BY id LIMIT 1",(str(version),)).fetchone()
            if approval:
                changes=db.execute("SELECT before_data,after_data FROM audit_event "
                                   "WHERE entity='Estrutura de manutenção' AND id>? ORDER BY id DESC",
                                   (approval['id'],))
                # Undo later catalogue edits in memory to describe legacy plans as they were approved.
                for change in changes:
                    if change['after_data']:
                        record=json.loads(change['after_data'])
                        stages.pop((record['cls'],record['stage']),None)
                    if change['before_data']:
                        record=json.loads(change['before_data'])
                        stages[record['cls'],record['stage']]=record
        aliases=defaultdict(list)
        for (cls,stage),record in stages.items():
            aliases[standards.fold(cls),stage].append(record)
        described=[]
        for row in rows:
            stage=stages.get((row['class'],row['stage']))
            if stage is None:
                alternatives=aliases[standards.fold(row['class']),row['stage']]
                stage=alternatives[0] if len(alternatives)==1 else {}
            described.append({**row,'activity':row.get('activity',stage.get('activity','')),
                              'system':row.get('system',stage.get('system',''))})
        return described

    def read_plan(self,db,row,*,labels=False):
        plan=json.loads(row['data'])
        if labels:
            plan['rows']=self.describe_labels(db,plan['rows'],plan.get('reference_version') or row['id'])
        return self.standardized(db,plan)

    def baselines(self,db,*,labels=False):
        history=[dict(row) for row in db.execute('SELECT id,approved,author FROM baseline ORDER BY id DESC')]
        current=planning.current_baseline(db) if history else None
        if current is None:
            return None,history
        row=db.execute('SELECT id,approved,author,data FROM baseline WHERE id=?',(current,)).fetchone()
        return dict(id=row['id'],approved=row['approved'],author=row['author'],plan=self.read_plan(db,row,labels=labels)),history

    def actual(self,db):
        # As horas de mão de obra deixaram de ser apontadas na V6.9.0; registros antigos não as devolvem mais.
        return {r['id']:{**{k:v for k,v in json.loads(r['data']).items() if k!='labor_hours'},'version':r['version']}
                for r in db.execute('SELECT * FROM actual')}

    def actual_for_fleets(self,db,fleets):
        """Read only the requested fleets, without materializing the entire actual table."""
        result={}
        fleets=sorted(set(fleets))
        for start in range(0,len(fleets),500):
            chunk=fleets[start:start+500]
            placeholders=','.join('?' for _ in chunk)
            rows=db.execute('SELECT a.id,a.version,a.data FROM rel_activity r JOIN actual a ON a.id=r.source_id '
                            'WHERE r.fleet IN ('+placeholders+')',chunk)
            for r in rows:
                record=json.loads(r['data']);record.pop('labor_hours',None)
                result[r['id']]={**record,'version':r['version']}
        return result

    def progress_history(self,db,ids):
        history=defaultdict(list)
        # Parameterized batches avoid scanning all audit JSON for a small selection.
        # Each key belongs to exactly one batch, preserving its chronological order.
        keys=sorted(set(ids))
        for offset in range(0,len(keys),500):
            chunk=keys[offset:offset+500]
            placeholders=','.join('?' for _ in chunk)
            for row in db.execute("SELECT record_key,stamp,before_data,after_data FROM audit_event "
                                  "WHERE entity='Apontamento' AND record_key IN ("+placeholders+") ORDER BY id",chunk):
                key=row['record_key']
                events=history[key]
                if not events and row['before_data']:
                    previous=json.loads(row['before_data'])
                    events.append((previous.get('stamp'),previous))
                if row['after_data']:
                    record=json.loads(row['after_data'])
                    events.append((record.get('stamp') or row['stamp'],record))
        return history

    def user(self,name,password,role,permissions=None,db=None,scope=None):
        account=account_data(name,password,role,permissions)
        if db is None:
            with self.db(True,actor='Console do servidor') as tx:
                write_account(tx,account,scope)
        else:
            write_account(db,account,scope)

    def backup(self,target):
        with readonly(self.path) as source:
            copy_database(source, Path(target))


MIGRATION_SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_migration (id INTEGER PRIMARY KEY, source INTEGER NOT NULL, target INTEGER NOT NULL,
    stamp TEXT NOT NULL, snapshot TEXT NOT NULL);
"""


def pre_migration_snapshot(path, version):
    """Cópia verificada do banco antes de migrar o esquema no próprio arquivo (12.6). Sem ela, a migração não roda."""
    path=Path(path)
    folder=path.resolve().parent/'backups'
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    target=folder/f'{path.stem}-pre-migracao-v{version}-{datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")}-{secrets.token_hex(3)}.sqlite3'
    try:
        with readonly(path) as source:
            copy_database(source,target)
    except (OSError,sqlite3.Error,ValueError) as error:
        raise ValueError(f'Não foi possível criar a cópia de segurança antes de migrar o banco: {error}') from error
    return target


def database_uri(path, *, mode='ro'):
    """SQLite requires an empty URI authority; UNC host belongs in the path.

    Path.as_uri() escapes spaces, percent signs and other filename characters.
    Keep that escaping, but convert file://host/share to file:////host/share.
    PureWindowsPath is accepted for platform-independent URI tests.
    """
    from pathlib import PurePath
    if mode not in ('ro', 'rw'):
        raise ValueError('Modo de abertura inválido.')
    resolved = path if isinstance(path, PurePath) and not isinstance(path, Path) else Path(path).resolve()
    uri = resolved.as_uri()
    if uri.startswith('file://') and not uri.startswith('file:///'):
        uri = 'file://' + uri[5:]
    return uri + '?mode=' + mode


def readonly(path):
    return closing(sqlite3.connect(database_uri(path),uri=True))


def is_office_database(db):
    return (db.execute('PRAGMA application_id').fetchone()[0] == APPLICATION_ID and
            1<=db.execute('PRAGMA user_version').fetchone()[0]<=SCHEMA_VERSION)


def verify_database(db):
    if not is_office_database(db):
        raise ValueError('A cópia pertence a outra versão do projeto.')
    if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
        raise ValueError('A cópia falhou na verificação de integridade.')
    if db.execute('PRAGMA foreign_key_check').fetchone() is not None:
        raise ValueError('A cópia contém referências órfãs. Preserve o arquivo e corrija a integridade antes de restaurar.')


def copy_database(source,target,*,independent=False):
    os.close(os.open(target,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600))
    try:
        with closing(sqlite3.connect(target)) as dest:
            source.backup(dest)
            dest.execute('DELETE FROM session')
            for table in ('session_meta','session_identity_confirmation','device_pairing'):
                if dest.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone():
                    dest.execute(f'DELETE FROM {table}')
            if independent and dest.execute('PRAGMA user_version').fetchone()[0]>=9:
                dest.execute('UPDATE database_identity SET value=lower(hex(randomblob(16))) WHERE id=1')
            dest.commit()
            dest.execute('PRAGMA journal_mode=DELETE')
            verify_database(dest)
    except BaseException:
        target.unlink(missing_ok=True)
        raise


def restore_database(source,target):
    with readonly(source) as db:
        verify_database(db)
        copy_database(db,target,independent=True)
