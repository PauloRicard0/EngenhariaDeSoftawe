"""Inventory and cleanup of local PCM backups and rotated logs."""

import re
import stat
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from os import stat_result
from pathlib import Path


SPECIAL_BACKUP = re.compile(r'antes-(retirar-cadastros|padronizar-nomes|importar-configuracao)-[0-9]{8}-[0-9]{6}-[a-f0-9]{6}\.sqlite3')
ROTATED_LOG = re.compile(r'pcm\.log\.[1-5]')


class StaleReview(ValueError):
    pass


def direct_stat(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        return None
    return info


@dataclass
class Artifact:
    path: Path
    area: str
    info: stat_result
    kind: str = ''
    protected: str = ''

    @property
    def key(self):
        return f'{self.area}/{self.path.name}'

    @property
    def fingerprint(self):
        return (self.info.st_dev, self.info.st_ino, self.info.st_size,
                self.info.st_mtime_ns, self.info.st_ctime_ns)

    def public(self):
        return dict(id=self.key, name=self.path.name, area=self.area, size=self.info.st_size,
                    modified=datetime.fromtimestamp(self.info.st_mtime, timezone.utc).isoformat(timespec='seconds'),
                    protected=self.protected)


def direct_files(folder, area):
    info = direct_stat(folder)
    if info is None or not stat.S_ISDIR(info.st_mode):
        return []
    files = []
    for path in folder.iterdir():
        info = direct_stat(path)
        if info is not None and stat.S_ISREG(info.st_mode):
            files.append(Artifact(path, area, info))
    return files


def scan(database):
    root = database.parent
    backups = direct_files(root / 'backups', 'backups')
    logs = direct_files(root / 'logs', 'logs')
    automatic = re.compile(re.escape(database.stem) + r'-automatico-[0-9]{4}-[0-9]{2}-[0-9]{2}\.sqlite3')
    for record in backups:
        name = record.path.name
        if automatic.fullmatch(name):
            record.kind = 'automatico'
        elif match := SPECIAL_BACKUP.fullmatch(name):
            record.kind = match[1]
        else:
            record.protected = 'Cópia externa ou arquivo de origem desconhecida'
    for backup_type in ('automatico', 'retirar-cadastros', 'padronizar-nomes', 'importar-configuracao'):
        newest = max((item for item in backups if item.kind == backup_type),
                     key=lambda item: (item.path.name.rsplit('-', 1)[0], item.info.st_mtime_ns, item.path.name)
                     if backup_type != 'automatico' else (item.path.name, item.info.st_mtime_ns), default=None)
        if newest:
            newest.protected = 'Cópia mais recente deste tipo'
    for record in logs:
        if record.path.name == 'pcm.log':
            record.protected = 'Log em uso'
        elif not ROTATED_LOG.fullmatch(record.path.name):
            record.protected = 'Arquivo de origem desconhecida'
    root_files = direct_files(root, 'root')
    db_names = {database.name, *(database.name + suffix for suffix in ('-wal', '-shm', '-journal'))}
    base = [item for item in root_files if item.path.name in db_names]
    other = [item for item in root_files if item.path.name not in db_names]
    areas = dict(database=base, backups=backups, logs=logs, other=other)
    entries = {item.key: item for item in sorted(backups + logs, key=lambda item: (item.area, -item.info.st_mtime_ns, item.key))}
    return dict(areas={key: sum(item.info.st_size for item in files) for key, files in areas.items()},
                entries=[item.public() for item in entries.values()]), entries


def review(database, ids):
    if (not isinstance(ids, list) or not ids or any(not isinstance(key, str) for key in ids)
            or len(ids) != len(set(ids))):
        raise ValueError('Selecione os arquivos a retirar.')
    _, entries = scan(database)
    selected = []
    for key in sorted(ids):
        item = entries.get(key)
        if item is None or item.protected:
            raise StaleReview('A seleção mudou ou contém um arquivo protegido. Atualize a lista e revise de novo.')
        selected.append(item)
    signature = sha256(repr([(item.key, item.fingerprint) for item in selected]).encode()).hexdigest()
    return dict(files=[item.public() for item in selected],
                size=sum(item.info.st_size for item in selected), review=signature), selected


def clean(database, ids, expected):
    preview, selected = review(database, ids)
    if expected != preview['review']:
        raise StaleReview('Os arquivos mudaram desde a prévia. Atualize a lista e revise de novo.')
    removed, failed = [], []
    for item in selected:
        try:
            folder = direct_stat(item.path.parent)
            current = direct_stat(item.path) if folder is not None and stat.S_ISDIR(folder.st_mode) else None
            if current is None or not stat.S_ISREG(current.st_mode):
                failed.append(item.public())
                continue
            if Artifact(item.path, item.area, current).fingerprint != item.fingerprint:
                failed.append(item.public())
                continue
            item.path.unlink()
            removed.append(item.public())
        except OSError:
            failed.append(item.public())
    return dict(removed=removed, failed=failed, size=sum(item['size'] for item in removed))
