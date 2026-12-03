"""Nova data prometida: o responsável responde a uma etapa atrasada com uma data e um motivo.

Cada promessa é um registro novo (nada é sobrescrito), de modo que o histórico mostra quantas vezes a data foi
renegociada. A situação é derivada do apontamento: `active` (a data ainda não chegou), `missed` (venceu e a etapa
continua aberta), `met` (concluída até a data) e `met_late` (concluída depois dela).
"""
from datetime import date

import planning
import standards
from motor import STATES

SCHEMA = """
CREATE TABLE IF NOT EXISTS commitment (
    id INTEGER PRIMARY KEY, activity TEXT NOT NULL, fleet TEXT NOT NULL, promised_end TEXT NOT NULL,
    planned_end TEXT NOT NULL DEFAULT '', reason TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
    author TEXT NOT NULL, stamp TEXT NOT NULL, request_id TEXT
);
CREATE INDEX IF NOT EXISTS commitment_activity ON commitment(activity,id);
CREATE UNIQUE INDEX IF NOT EXISTS commitment_request ON commitment(request_id) WHERE request_id IS NOT NULL;
"""


def status(item, report, today):
    """Situação da promessa diante do apontamento atual da etapa."""
    if report.get('status') == STATES[2] and report.get('actual_end'):
        return 'met' if report['actual_end'][:10] <= item['promised_end'] else 'met_late'
    return 'active' if item['promised_end'] >= today.isoformat() else 'missed'


def latest(db, actual, today):
    """Última promessa de cada etapa, com a quantidade de renegociações e as datas anteriores."""
    grouped = {}
    for row in db.execute('SELECT * FROM commitment ORDER BY id'):
        grouped.setdefault(row['activity'], []).append(dict(row))
    result = {}
    for key, rows in grouped.items():
        last = rows[-1]
        result[key] = dict(
            id=last['id'], activity=key, fleet=last['fleet'], promised_end=last['promised_end'],
            planned_end=last['planned_end'], reason=last['reason'], note=last['note'], author=last['author'],
            stamp=last['stamp'], count=len(rows), status=status(last, actual.get(key, {}), today),
            previous=[dict(promised_end=row['promised_end'], reason=row['reason'], author=row['author'], stamp=row['stamp'])
                      for row in rows[:-1]])
    return result


def add(db, payload, activity, report, reasons, author, stamp, today):
    """Registra uma nova data prometida. Devolve (id, duplicado)."""
    request_id = payload.get('request_id')
    if request_id is not None:
        existing = db.execute('SELECT id FROM commitment WHERE request_id=?', (request_id,)).fetchone()
        if existing:
            return existing['id'], True
    if report.get('status') == STATES[2] and report.get('actual_end'):
        raise ValueError('Esta etapa já foi concluída.')
    try:
        promised = date.fromisoformat(str(payload.get('promised_end')))
    except ValueError:
        raise ValueError('Informe a nova data prometida.') from None
    if promised < today:
        raise ValueError('A nova data prometida não pode estar no passado.')
    known = {standards.fold(reason): reason for reason in reasons}
    reason = known.get(standards.fold(standards.squash(payload.get('reason'))))
    if not reason:
        raise ValueError('Escolha o motivo do atraso na lista.')
    note = standards.squash(payload.get('note'))
    if len(note) > 200:
        raise ValueError('Use até 200 caracteres no detalhe.')
    last = db.execute('SELECT id FROM commitment WHERE activity=? ORDER BY id DESC LIMIT 1', (activity['id'],)).fetchone()
    if (payload.get('previous') or None) != (last['id'] if last else None):
        raise planning.Conflict('Outra pessoa registrou uma nova data para esta etapa. Atualize e confira.')
    cursor = db.execute(
        'INSERT INTO commitment(activity,fleet,promised_end,planned_end,reason,note,author,stamp,request_id) VALUES(?,?,?,?,?,?,?,?,?)',
        (activity['id'], activity['fleet'], promised.isoformat(), str(activity.get('end') or '')[:10], reason, note,
         author, stamp, request_id))
    return cursor.lastrowid, False
