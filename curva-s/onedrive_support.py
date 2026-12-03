"""OneDrive receives finished, verified snapshots only; never the active database."""
import datetime as dt
import hashlib
import os
from pathlib import Path
import re
import shutil
import uuid
import storage
import backup_engine
import server_policy as policy

UTC=dt.timezone.utc


def local_database_default():
    explicit=os.environ.get('PCM_DATA_HOME')
    if explicit:
        home=Path(explicit)
        if not home.is_absolute() or not (home/'config'/'corporate.json').is_file():
            raise ValueError('PCM_DATA_HOME deve apontar para uma instalação existente e autorizada.')
        return home/'dados'/'oficina.sqlite3'
    base=Path(os.environ.get('LOCALAPPDATA') or (Path.home()/'.local'/'share'))
    return base/'PCM-Maity'/'dados'/'oficina.sqlite3'


def prepare_local_database(source, destination, *, stopped=False):
    """Explicit, one-time copy preserving the project identity; sessions are cleared."""
    from corporate_setup import synced_path
    if not stopped:
        raise ValueError('Encerre todas as instâncias e confirme a origem antes de copiar.')
    source=Path(source).resolve(); destination=Path(destination).resolve()
    if not source.is_file(): raise ValueError('Banco de origem inexistente.')
    if synced_path(destination): raise ValueError('O destino deve ser local, fora do OneDrive.')
    if os.name=='nt':
        import ctypes
        if ctypes.windll.kernel32.GetDriveTypeW(destination.anchor)!=3: raise ValueError('O destino deve estar em disco local fixo.')
    if destination.exists(): raise ValueError('O destino já existe. Não sobrescreva um banco ativo; selecione o banco local existente ou outro destino.')
    with storage.readonly(source) as db:
        storage.verify_database(db)
        if db.execute('PRAGMA user_version').fetchone()[0]!=storage.SCHEMA_VERSION:
            raise ValueError('Esquema incompatível; homologue a migração separadamente.')
        destination.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        storage.copy_database(db,destination,independent=False)
    return destination


def digest(path):
    with open(path,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()


def replica_folder(c):
    # Isolate histories of distinct databases, including copies used in homologation.
    with storage.readonly(c['db']) as db:
        identity=db.execute('SELECT value FROM database_identity WHERE id=1').fetchone()[0]
    if not isinstance(identity,str) or not re.fullmatch(r'[a-fA-F0-9]{32}',identity):
        raise ValueError('Identidade do banco inválida para réplica.')
    root=Path(c['replica']).resolve()
    folder=root/('pcm-'+identity.lower())
    if not folder.resolve().is_relative_to(root): raise ValueError('Destino da réplica inválido.')
    folder.mkdir(parents=True,exist_ok=True)
    return folder


def publish_snapshot(source, target):
    """Copy bytes, not an open SQLite DB, into the sync directory.
    Final filename only appears after hash comparison; no cloud confirmation implied.
    """
    source=Path(source); target=Path(target)
    with storage.readonly(source) as db: storage.verify_database(db)
    expected=digest(source)
    if target.exists():
        if not target.is_file() or digest(target)!=expected:
            raise ValueError('Réplica existente difere da cópia local: '+target.name)
        return target
    temp=target.parent/('.pcm-'+uuid.uuid4().hex+'.tmp')
    try:
        with source.open('rb') as inp, temp.open('xb') as out:
            shutil.copyfileobj(inp,out); out.flush(); os.fsync(out.fileno())
        if digest(temp)!=expected: raise IOError('Falha na comparação SHA-256 da cópia.')
        # One supervisor per local database. Never intentionally replace an existing snapshot.
        if target.exists():
            if digest(target)!=expected: raise ValueError('Conflito no destino: '+target.name)
        else: os.replace(temp,target)
        if digest(target)!=expected: raise IOError('Réplica final diverge da origem.')
        return target
    finally: temp.unlink(missing_ok=True)


def prune(folder, pattern, retain):
    owned=sorted((p for p in Path(folder).iterdir() if p.is_file() and re.fullmatch(pattern,p.name)),reverse=True)
    for old in owned[retain:]: old.unlink()


def slot(now=None, minutes=30):
    now=(now or dt.datetime.now(UTC)).astimezone(UTC)
    midnight=now.replace(hour=0,minute=0,second=0,microsecond=0)
    return (midnight+dt.timedelta(minutes=(now.hour*60+now.minute)//minutes*minutes)).strftime('%Y%m%d-%H%M')

PERIODIC=r'pcm-(?:5|10|15|30|60|120|360|720|1440)min-\d{8}-\d{4}(?:-r\d{3,})?\.sqlite3'

def prune_periodic(folder,c):
    # Mixed frequencies: sort by timestamp, not prefix. Never remove unrelated/manual files.
    owned=sorted((p for p in Path(folder).iterdir() if p.is_file() and re.fullmatch(PERIODIC,p.name)),
                 key=lambda p:(p.name.split('min-')[1][:13],p.stat().st_mtime_ns,p.name),reverse=True)
    for old in owned[policy.periodic_limit(c):]: old.unlink()

def snapshot_target(folder,name,metadata):
    """Reuse matching contents only; writes in the same slot get a new revision.

    Completed snapshots are immutable. Caller owns the backup lock for this DB.
    """
    base=folder/name
    numbered=[]
    pattern=re.compile(re.escape(base.stem)+r'(?:-r(\d{3,}))?\.sqlite3')
    for path in [base,*folder.glob(base.stem+'-r*.sqlite3')]:
        match=pattern.fullmatch(path.name)
        if match and path.is_file():numbered.append((int(match.group(1) or 0),path))
    for _,path in sorted(numbered,reverse=True):
        with storage.readonly(path) as db:storage.verify_database(db)
        saved=backup_engine.snapshot_metadata(path)
        if saved['database_id']!=metadata['database_id']:
            raise ValueError('Cópia local pertence a outra geração; não será reutilizada.')
        if saved==metadata:return path,True
    revision=max((n for n,_ in numbered),default=-1)+1
    return (base if revision==0 else base.with_name(base.stem+f'-r{revision:03d}.sqlite3')),False

def make_local_snapshot(c, *, kind='intervalo', now=None):
    """Caller holds the corporate backup lock. Local copy survives replica failures."""
    now=now or dt.datetime.now(UTC)
    folder=Path(c['db']).parent/'backups'; folder.mkdir(exist_ok=True)
    interval=c.get('backup_interval_minutes',30)
    if kind=='intervalo': name=f'pcm-{interval}min-'+slot(now,interval)+'.sqlite3'
    elif kind=='diario':
        day=policy.daily_date(c,now)
        if day is None: raise ValueError('Horário diário ainda não atingido.')
        name='pcm-diario-'+day.strftime('%Y%m%d')+'.sqlite3'
    elif kind in ('encerramento','manual'): name='pcm-'+kind+'-'+now.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:8]+'.sqlite3'
    else: raise ValueError('Tipo de snapshot inválido.')
    metadata=backup_engine.snapshot_metadata(c['db'])
    identity=metadata['database_id']
    marker=folder/'.pcm-backup-identity'
    if marker.exists():
        previous=marker.read_text(encoding='utf-8').strip()
    else:
        latest=sorted((p for p in folder.glob('pcm-*.sqlite3') if re.fullmatch(PERIODIC,p.name) or backup_engine.DAILY.fullmatch(p.name)),key=lambda p:p.stat().st_mtime,reverse=True)
        previous=identity
        if latest:
            try:
                with storage.readonly(latest[0]) as old: previous=old.execute('SELECT value FROM database_identity WHERE id=1').fetchone()[0]
            except Exception: previous='desconhecida'
        marker.write_text(previous,encoding='utf-8')
    if previous!=identity:
        folder=folder/('pcm-'+identity.lower()); folder.mkdir(exist_ok=True)
    target,reused=snapshot_target(folder,name,metadata)
    if not reused:
        temp=folder/('.pcm-'+uuid.uuid4().hex+'.tmp')
        try:
            with storage.readonly(c['db']) as db: storage.copy_database(db,temp)
            if backup_engine.snapshot_metadata(temp)['database_id']!=identity:
                raise ValueError('A base mudou durante a cópia. Repita após concluir a troca de base.')
            os.replace(temp,target)
        finally: temp.unlink(missing_ok=True)
        try: backup_engine.catalog_add(folder,target,kind,now=now)
        except OSError: pass   # o catálogo é índice; a cópia verificada já existe
    if kind=='intervalo': prune_periodic(folder,c)
    if kind=='diario': backup_engine.prune_daily(folder,c['backup_retention'])
    if kind in ('intervalo','diario'):
        try: backup_engine.compact_catalog(folder)
        except OSError: pass
    return target


def replicate(c, source, *, kind='intervalo', now=None):
    now=now or dt.datetime.now(UTC); folder=replica_folder(c)
    result=publish_snapshot(source,folder/source.name)
    day=policy.daily_date(c,now)
    if day is not None and (not c.get('backup_daily_time') or kind in ('diario','manual','encerramento')):
        daily=folder/('pcm-diario-'+day.strftime('%Y%m%d')+'.sqlite3')
        if not daily.exists(): publish_snapshot(source,daily)
    prune_periodic(folder,c)
    backup_engine.prune_daily(folder,c['backup_retention'])
    return result
