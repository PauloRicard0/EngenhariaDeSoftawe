"""Portable SQLite project packages and explicit, guarded restoration."""
import contextlib, datetime as dt, hashlib, json, os, shutil, tempfile, uuid, zipfile
from pathlib import Path
import storage

MAX_DB = 8 * 1024**3

def digest(path):
    with Path(path).open('rb') as f: return hashlib.file_digest(f, 'sha256').hexdigest()

def verify_restore_source(path):
    with storage.readonly(path) as db:
        storage.verify_database(db)
        schema=db.execute('PRAGMA user_version').fetchone()[0]
        if schema not in range(12, storage.SCHEMA_VERSION + 1): raise ValueError('Esquema incompatível para restauração guiada.')
        ident=db.execute('SELECT value FROM database_identity WHERE id=1').fetchone()
        if not ident or not ident[0]: raise ValueError('Banco sem identidade.')
        return ident[0],schema

def snapshot(source, target):
    with storage.readonly(Path(source)) as db: storage.copy_database(db, Path(target))
    return verify_restore_source(Path(target))[0]

def migrate_staged(path):
    if verify_restore_source(path)[1]==storage.SCHEMA_VERSION:
        import relational_model
        with storage.readonly(path) as db: relational_model.verify(db)
        return
    storage.Store(path)
    import sqlite3
    with contextlib.closing(sqlite3.connect(path)) as db:
        db.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        if db.execute('PRAGMA journal_mode=DELETE').fetchone()[0]!='delete': raise ValueError('Migração não finalizada.')
    import pcm_install as p
    p.verify_db(path)
    import relational_model
    with storage.readonly(path) as db: relational_model.verify(db)


@contextlib.contextmanager
def unpack(source):
    source=Path(source).resolve()
    if source.suffix.lower()!='.zip':
        if any(Path(str(source)+suffix).exists() for suffix in ('-wal','-shm','-journal')): raise ValueError('Selecione um backup independente, sem arquivos WAL/SHM/journal.')
        verify_restore_source(source); yield source, {'created_at':dt.datetime.fromtimestamp(source.stat().st_mtime,dt.timezone.utc).isoformat(),'date_source':'modificação do arquivo', 'sha256':digest(source)}; return
    with tempfile.TemporaryDirectory(prefix='pcm-migracao-') as td, zipfile.ZipFile(source) as z:
        if len(z.infolist())!=2 or set(z.namelist())!={'manifest.json','oficina.sqlite3'}: raise ValueError('Pacote de migração inválido: deve conter somente manifesto e banco.')
        if z.getinfo('manifest.json').file_size>65536 or z.getinfo('oficina.sqlite3').file_size>MAX_DB: raise ValueError('Pacote excede o limite permitido.')
        m=json.loads(z.read('manifest.json'))
        if m.get('format')!='pcm-project-v1' or m.get('schema') not in range(12, storage.SCHEMA_VERSION + 1): raise ValueError('Formato ou esquema incompatível.')
        db=Path(td)/'oficina.sqlite3'
        with z.open('oficina.sqlite3') as inp, db.open('xb') as out: shutil.copyfileobj(inp,out)
        if digest(db)!=m.get('sha256') or verify_restore_source(db)!=(m.get('identity'),m.get('schema')): raise ValueError('Integridade ou identidade do pacote divergente.')
        yield db,m

def database_facts(path):
    with storage.readonly(path) as conn:
        return {'last_audit':conn.execute('SELECT max(stamp) FROM audit_event').fetchone()[0],
                'last_movement':conn.execute('SELECT max(stamp) FROM location').fetchone()[0],
                'baseline_count':conn.execute('SELECT count(*) FROM baseline').fetchone()[0],
                'actual_count':conn.execute('SELECT count(*) FROM actual').fetchone()[0],
                'movement_count':conn.execute('SELECT count(*) FROM location').fetchone()[0]}


def inspect(source):
    with unpack(source) as (db,m):
        with storage.readonly(db) as conn:
            return {**m,'schema':conn.execute('PRAGMA user_version').fetchone()[0],'identity':conn.execute('SELECT value FROM database_identity WHERE id=1').fetchone()[0],'bytes':db.stat().st_size,'facts':database_facts(db)}

def export(root,destination):
    import pcm_install as p, installation_lifecycle as life
    dest=Path(destination).resolve()
    if dest.exists(): raise ValueError('O pacote de destino já existe.')
    source=life.select_data(root)
    p.verify_db(source)
    if p.locked_db(source): raise ValueError('Pare o servidor antes de exportar.')
    dest.parent.mkdir(parents=True,exist_ok=True)
    temp=dest.with_name('.'+dest.name+'.'+uuid.uuid4().hex+'.tmp')
    try:
        with tempfile.TemporaryDirectory(prefix='pcm-export-') as td:
            db=Path(td)/'oficina.sqlite3'; ident=snapshot(source,db)
            m={'format':'pcm-project-v1','created_at':dt.datetime.now(dt.timezone.utc).isoformat(),'date_source':'exportação UTC','schema':storage.SCHEMA_VERSION,'identity':ident,'sha256':digest(db),'version':json.loads((Path(root)/'release.json').read_text())['version']}
            with zipfile.ZipFile(temp,'x',zipfile.ZIP_DEFLATED) as z:
                z.writestr('manifest.json',json.dumps(m,ensure_ascii=False,indent=2)); z.write(db,'oficina.sqlite3')
            with zipfile.ZipFile(temp) as z:
                if z.testzip() is not None: raise ValueError('Falha ao validar pacote exportado.')
            if dest.exists(): raise ValueError('Destino já existe.')
            os.replace(temp,dest)
        return {'package':str(dest),'sha256':digest(dest),'created_at':m['created_at']}
    finally: temp.unlink(missing_ok=True)

def finalize_previous_database(target):
    """Recover SQLite's own sidecars, never unlink them by hand."""
    import sqlite3
    target=Path(target)
    sidecars=lambda: [Path(str(target)+suffix) for suffix in ('-wal','-shm','-journal') if Path(str(target)+suffix).exists()]
    if not sidecars(): return
    if not target.is_file():
        raise ValueError('Arquivos auxiliares sem banco principal. Preserve os arquivos e solicite recuperação técnica.')
    try:
        with contextlib.closing(sqlite3.connect(storage.database_uri(target,mode='rw'),uri=True,timeout=2)) as conn:
            conn.execute('PRAGMA busy_timeout=2000')
            storage.verify_database(conn)
            if conn.execute('PRAGMA journal_mode').fetchone()[0].lower()=='wal':
                busy, total, done=conn.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()
                if busy or total!=done:
                    raise ValueError('Checkpoint ocupado ou incompleto. Encerre todas as conexões e tente novamente.')
            if conn.execute('PRAGMA journal_mode=DELETE').fetchone()[0].lower()!='delete':
                raise ValueError('Não foi possível finalizar o modo de journal. Encerre todas as conexões.')
            storage.verify_database(conn)
    except sqlite3.Error as exc:
        raise ValueError('Não foi possível finalizar o banco anterior com segurança. Encerre PCM Server, processos Python do PCM e outros leitores do banco; não exclua WAL/SHM/journal. Detalhe: '+str(exc)) from exc
    if sidecars():
        raise ValueError('SQLite ainda mantém arquivos auxiliares. Nenhum arquivo foi excluído manualmente; encerre as conexões e solicite recuperação se persistir.')


def restore(root,source,*,confirmed=False,expected_sha=None,mode=None,ip=None,port=None,replica=None):
    import pcm_install as p, corporate_server as server, installation_lifecycle as life
    if not confirmed: raise ValueError('Confirme a restauração e encerre todas as instâncias.')
    root=Path(root).resolve(); cfg=p.config_path(); cfg.parent.mkdir(parents=True,exist_ok=True)
    previous=p.read_config(cfg,cfg.parent) if cfg.exists() else None
    target=Path(previous['db']).resolve() if previous else p.od.local_database_default().resolve()
    p.require_local(target); target.parent.mkdir(parents=True,exist_ok=True)
    if replica is not None: replica=p.setup.validate_replica_destination(replica,target)
    archive=life.local_root()/'instalacoes_arquivadas'/('restauracao-'+dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:8])
    with unpack(source) as (db,m), server.exclusive(cfg.parent/'install.lock'), contextlib.ExitStack() as locks:
        if expected_sha and m['sha256']!=expected_sha: raise ValueError('Backup mudou após a conferência. Selecione novamente.')
        if Path(db).resolve()==target: raise ValueError('Selecione uma cópia, não o banco operacional.')
        runtime=target.parent/'corporate'; runtime.mkdir(exist_ok=True)
        try:
            locks.enter_context(server.exclusive(cfg.parent/'instance.lock'))
            locks.enter_context(server.exclusive(runtime/'server.lock'))
            locks.enter_context(server.exclusive(runtime/'backup.lock'))
        except OSError as exc:
            raise ValueError('Servidor ou cópia de segurança em execução. Aguarde o encerramento antes de restaurar.') from exc
        finalize_previous_database(target)
        archive.mkdir(parents=True,mode=0o700)
        old=archive/'banco-antes.sqlite3'; staged=target.with_name('.restauracao-'+uuid.uuid4().hex+'.sqlite3')
        if cfg.exists(): shutil.copy2(cfg,archive/'corporate-antes.json')
        if target.exists(): snapshot(target,old)
        try:
            snapshot(db,staged)
            migrate_staged(staged)
            # A restored snapshot is a new operational generation, even when it is the same project.
            # Preserve the source identity in the archive manifest, not in the live queue namespace.
            import sqlite3
            with contextlib.closing(sqlite3.connect(staged)) as conn:
                conn.execute('UPDATE database_identity SET value=? WHERE id=1',(uuid.uuid4().hex,))
                conn.commit()
            if digest(db)!=m['sha256']: raise ValueError('Origem mudou durante a restauração.')
            server.atomic_json(archive/'manifest.json',{'source':str(source),'target':str(target),'backup':m,'target_schema':storage.SCHEMA_VERSION,'previous':str(old) if old.exists() else None})
            os.replace(staged,target)
        finally: staged.unlink(missing_ok=True)
    try:
        if previous:
            if replica is not None:
                p.persist({**previous,'replica':replica,'replica_secondary':''},cfg)
            server.load_config(cfg)  # retain authorized hosting, but use the selected backup folder
        else:
            p.ensure(root,db=str(target),mode=mode or 'direct',ip=ip,port=port,replica=replica,fresh=True)
    except Exception as exc:
        # Never silently continue with a replacement after failed initialization.
        with server.exclusive(cfg.parent/'install.lock'):
            failed=archive/'banco-restauracao-pendente.sqlite3'; os.replace(target,failed)
            if old.exists(): snapshot(old,target)
            if previous is not None and replica is not None: p.persist(previous,cfg)
        raise ValueError(f'Configuração não concluída; banco anterior preservado. Arquivo de recuperação: {archive}. {exc}') from exc
    # Success belongs to a database generation, never just to a filesystem path.
    # Readers also reject mismatched identities, so a status I/O failure cannot
    # make the old generation appear protected after a successful restoration.
    import backup_engine,logging
    try:
        backup_engine.invalidate_status(target,archive=archive)
    except OSError:
        logging.exception('Base restaurada; não foi possível renovar o estado local das cópias. A identidade anterior será recusada.')
    return {'db':str(target),'archive':str(archive),'restored':m['created_at'],'replica':p.read_config(cfg,cfg.parent)['replica']}
