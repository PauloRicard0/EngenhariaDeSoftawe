"""Motor de cópias de segurança (12.6): uma política, um catálogo e um ensaio de restauração.

Antes da 12.6 conviviam seis famílias de arquivos (intervalo, diário, encerramento, manual, a cópia diária do próprio
app.py e uma rotina horária que nunca era chamada), cada uma com retenção própria, e a cópia de intervalo era gravada
mesmo sem nenhuma alteração. Agora:

* `changes_marker` resume o estado do banco; a cópia de intervalo é pulada quando nada mudou desde a última.
* `keep_daily` aplica retenção avô-pai-filho às cópias diárias: as N mais recentes, a última de cada semana (8 semanas)
  e a última de cada mês (12 meses). Nenhum outro arquivo da pasta é tocado.
* `catalog_add` registra cada cópia em `catalogo.jsonl` (tipo, tamanho, SHA-256, marcador), base da linha do tempo.
* `restore_drill` restaura a cópia mais recente numa pasta temporária, confere conteúdo e chaves, e grava o resultado;
  o supervisor o executa uma vez por semana, em segundo plano.
"""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import uuid

import storage

UTC = dt.timezone.utc
CATALOG = 'catalogo.jsonl'
DAILY = re.compile(r'pcm-diario-(\d{8})(?:-r\d{3,})?\.sqlite3')
WEEKS = 8
MONTHS = 12
DRILL_EVERY = dt.timedelta(days=7)
DRILL_RETRY = dt.timedelta(minutes=30)


def snapshot_metadata(path):
    """Identity and business revision from one SQLite read snapshot.

    For a confirmed backup, callers MUST pass the completed snapshot, not the live
    database: a write arriving during copying must never be reported as protected.
    """
    with storage.readonly(path) as db:
        db.execute('BEGIN')
        identity=db.execute('SELECT value FROM database_identity WHERE id=1').fetchone()[0]
        if not isinstance(identity,str) or not re.fullmatch(r'[a-fA-F0-9]{32}',identity):
            raise ValueError('Identidade do banco inválida para cópia de segurança.')
        tables={row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        parts = []
        for table,sql in (('database_identity','SELECT value FROM database_identity WHERE id=1'),
                         ('audit_event','SELECT COALESCE(MAX(id),0) FROM audit_event'),
                         ('settings','SELECT COALESCE(MAX(revision),0) FROM settings'),
                         ('actual','SELECT COALESCE(SUM(version),0) FROM actual'),
                         ('location','SELECT COALESCE(MAX(id),0) FROM location'),
                         ('users','SELECT COUNT(*) FROM users'),
                         ('users',"SELECT COALESCE(group_concat(hash),'') FROM (SELECT hash FROM users ORDER BY name)")):
            parts.append(str(db.execute(sql).fetchone()[0]) if table in tables else '-')
        for table in ('routine_order','cc_service'):
            parts.append(str(db.execute(f'SELECT COALESCE(SUM(version),0) FROM {table}').fetchone()[0]) if table in tables else '-')
    return dict(database_id=identity.lower(),marker=hashlib.sha256('|'.join(parts).encode()).hexdigest()[:24])


def changes_marker(path):
    """Business revision, consistently read without reserving the SQLite writer."""
    return snapshot_metadata(path)['marker']


def write_status(path, value):
    """Replace a local status atomically; concurrent readers never see half JSON."""
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_name('.'+path.name+'.'+uuid.uuid4().hex+'.tmp')
    try:
        with os.fdopen(os.open(temp,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'w',encoding='utf-8') as out:
            json.dump(value,out,ensure_ascii=False,indent=2);out.flush();os.fsync(out.fileno())
        os.replace(temp,path)
    finally:
        temp.unlink(missing_ok=True)


def status_matches(record, database_id):
    """Legacy/unidentified success is not proof for the current generation."""
    return bool(database_id and isinstance(record,dict) and not record.get('invalidated')
                and record.get('database_id')==database_id)


def invalidate_status(database, *, archive=None, reason='A base operacional foi restaurada.'):
    identity=snapshot_metadata(database)['database_id']
    folder=Path(database).resolve().parent/'corporate'
    for name in ('onedrive_backup.json','restore_drill.json'):
        path=folder/name
        if archive and path.exists():
            shutil.copy2(path,Path(archive)/('status-anterior-'+name))
        write_status(path,dict(ok=False,invalidated=True,database_id=identity,
                              stamp=dt.datetime.now(UTC).isoformat(timespec='seconds'),
                              detail=reason+' A nova geração ainda precisa ser copiada e ensaiada.'))
    return identity


def keep_daily(names, recent, *, weeks=WEEKS, months=MONTHS):
    """Nomes de cópias diárias a manter: `recent` mais novas + última de cada semana e de cada mês recentes."""
    by_day={}
    for name in names:
        match=DAILY.fullmatch(name)
        if not match:continue
        day=dt.datetime.strptime(match.group(1),'%Y%m%d').date()
        revision=int(name.rsplit('-r',1)[1].split('.')[0]) if '-r' in name else 0
        if day not in by_day or revision>by_day[day][0]:by_day[day]=(revision,name)
    dated=sorted(((day,item[1]) for day,item in by_day.items()),reverse=True)
    keep = {name for _, name in dated[:recent]}
    weekly, monthly = {}, {}
    for day, name in dated:
        weekly.setdefault(day.isocalendar()[:2], name)
        monthly.setdefault((day.year, day.month), name)
    keep.update(list(weekly.values())[:weeks])
    keep.update(list(monthly.values())[:months])
    return keep


def prune_daily(folder, recent):
    folder = Path(folder)
    names = [p.name for p in folder.iterdir() if p.is_file() and DAILY.fullmatch(p.name)]
    keep = keep_daily(names, recent)
    removed = []
    for name in names:
        if name not in keep:
            (folder / name).unlink(missing_ok=True)
            removed.append(name)
    return removed


def _digest(path):
    with open(path, 'rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def catalog_add(folder, path, kind, marker=None, now=None):
    path = Path(path)
    metadata=snapshot_metadata(path)
    entry = dict(file=path.name, kind=kind, created=(now or dt.datetime.now(UTC)).isoformat(timespec='seconds'),
                 bytes=path.stat().st_size, sha256=_digest(path), **metadata)
    with open(Path(folder) / CATALOG, 'a', encoding='utf-8') as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + '\n')
    return entry


def catalog(folder):
    """Entradas do catálogo cujo arquivo ainda existe, da mais nova para a mais antiga."""
    folder = Path(folder)
    try:
        lines = (folder / CATALOG).read_text(encoding='utf-8').splitlines()
    except OSError:
        return []
    seen, result = set(), []
    for line in reversed(lines):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if entry.get('file') in seen or not (folder / str(entry.get('file'))).is_file():
            continue
        seen.add(entry['file'])
        result.append(entry)
    return result


def compact_catalog(folder):
    """Reescreve o catálogo só com arquivos existentes (chamado após a limpeza por retenção)."""
    folder = Path(folder)
    entries = list(reversed(catalog(folder)))
    temp = folder / (CATALOG + '.tmp')
    temp.write_text(''.join(json.dumps(e, ensure_ascii=False) + '\n' for e in entries), encoding='utf-8')
    os.replace(temp, folder / CATALOG)


def latest_snapshot(folder, database_id=None):
    """Latest owned snapshot for this database, including generation subfolders."""
    folder = Path(folder)
    files = [p for p in folder.glob('pcm-*.sqlite3') if p.is_file()]
    for child in folder.glob('pcm-*'):
        if child.is_dir() and re.fullmatch(r'pcm-[a-fA-F0-9]{32}',child.name):
            if database_id is None or child.name[4:].lower()==database_id:
                files.extend(p for p in child.glob('pcm-*.sqlite3') if p.is_file())
    for path in sorted(files,key=lambda p:(p.stat().st_mtime_ns,p.name),reverse=True):
        identity=snapshot_metadata(path)['database_id']
        if database_id is None or identity==database_id:
            return path
    return None


def drill_due(status_file, now=None, *, database_id=None):
    now = now or dt.datetime.now(UTC)
    try:
        status=json.loads(Path(status_file).read_text(encoding='utf-8'))
        if status.get('invalidated') or (database_id is not None and not status_matches(status,database_id)):
            return True
        last=status.get('stamp')
        return not last or now - dt.datetime.fromisoformat(last) >= (DRILL_EVERY if status.get('ok') else DRILL_RETRY)
    except (OSError, ValueError):
        return True


def restore_drill(folder, status_file, now=None, *, database_id=None):
    """Ensaio de restauração da cópia mais recente; grava e devolve o resultado (nunca toca o banco operacional)."""
    import recovery_check
    now = now or dt.datetime.now(UTC)
    result = dict(stamp=now.isoformat(timespec='seconds'),file='',database_id=database_id or '')
    try:
        source=latest_snapshot(folder,database_id)
        if source is None:
            raise ValueError('Nenhuma cópia local da base atual encontrada para o ensaio.')
        metadata=snapshot_metadata(source)
        result.update(file=str(source),**metadata,sha256=_digest(source))
        report = recovery_check.check(source)
        result.update(ok=report['foreign_key_violations'] == 0, detail=(
            f"{report['content_tables_verified']} tabelas conferidas; atividades {report['counts']['activity']}, "
            f"apontamentos {report['counts']['actual']}; chaves estrangeiras com problema: {report['foreign_key_violations']}."))
    except Exception as error:      # o ensaio registra a falha em vez de derrubar o supervisor
        result.update(ok=False, detail=str(error))
    write_status(status_file,result)
    return result
