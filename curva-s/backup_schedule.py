"""Cópias diárias de SQLite sem sessões de acesso."""
import logging
import re
import secrets
import sqlite3
from pathlib import Path

from storage import copy_database, readonly, verify_database


def daily_backup(store, day, *, retain=14, replica=None):
    folder=store.path.resolve().parent/'backups'
    prefix=store.path.stem+'-automatico-'
    name=prefix+day.isoformat()+'.sqlite3'
    folders=[('local',folder)]
    if replica:
        folders.append(('réplica',Path(replica)))
    pattern=re.escape(prefix)+r'[0-9]{4}-[0-9]{2}-[0-9]{2}\.sqlite3'
    for kind,destination in folders:
        try:
            destination=destination.resolve()
            if kind=='réplica' and destination==folder:
                continue
            destination.mkdir(mode=0o700,parents=True,exist_ok=True)
            target=destination/name
            if not target.exists():
                temporary=target.with_suffix('.'+secrets.token_hex(6)+'.tmp')
                try:
                    if kind=='local':
                        store.backup(temporary)
                    else:
                        # Réplica é a mesma base: mantém a identidade (12.6). Nova identidade só ao restaurar como outro projeto.
                        with readonly(folder/name) as source:
                            verify_database(source)
                            copy_database(source,temporary)
                    temporary.replace(target)
                    logging.info('Cópia diária (%s) criada: %s',kind,target.name)
                finally:
                    temporary.unlink(missing_ok=True)
            owned=sorted((p for p in destination.iterdir() if re.fullmatch(pattern,p.name)),reverse=True)
            for old in owned[retain:]:
                old.unlink(missing_ok=True)
        except (OSError,ValueError,sqlite3.Error) as error:
            error.add_note(f'Etapa da cópia diária: {kind}.')
            raise
    return folder/name


def run_backups(store,today,stop,retain,replica):
    last=None
    while not stop.is_set():
        current=today()
        if current!=last:
            try:
                daily_backup(store,current,retain=retain,replica=replica)
                last=current
            except Exception:
                logging.exception('Falha ao verificar as cópias diárias da oficina.')
        stop.wait(300)
