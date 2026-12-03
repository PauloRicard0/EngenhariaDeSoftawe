"""Reconciliation of manual reform costs with imported accounting observations.

Legacy manual records remain pending until an explicit, versioned decision. A
decision to add a manual cost expires when imports for that fleet/order change.
No imported amount or approved baseline is rewritten by reconciliation.
"""
from collections import defaultdict
import hashlib
import json

import planning
from audit import record_event

SCHEMA = '''
CREATE TABLE IF NOT EXISTS manual_cost_reconciliation (
 finance_id INTEGER PRIMARY KEY REFERENCES finance(id) ON DELETE CASCADE,
 version INTEGER NOT NULL,
 disposition TEXT NOT NULL CHECK(disposition IN ('pending','additional','duplicate','excluded')),
 source_token TEXT NOT NULL, reason TEXT NOT NULL, author TEXT NOT NULL, stamp TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS manual_cost_disposition ON manual_cost_reconciliation(disposition);
'''

LABELS = {'pending': 'A conciliar', 'additional': 'Adicional ao importado',
          'duplicate': 'Já incluído na importação', 'excluded': 'Fora do realizado'}


def source_tokens(db, fleets):
    """A per-order revision derived from authoritative import rows, in this transaction."""
    from costs import match_all, order_key
    rows = [dict(r) for r in db.execute(
        'SELECT c.*,m.posting_day,m.external_id FROM cost_line c '
        'LEFT JOIN cost_line_meta m ON m.line_id=c.id ORDER BY c.id')]
    balances = [dict(r) for r in db.execute(
        'SELECT * FROM cost_balance_observation ORDER BY batch,code,os')]
    matches = match_all((r['code'] for r in rows + balances), fleets)
    pairs = defaultdict(list)
    for kind, values in (('posting', rows), ('balance', balances)):
        for row in values:
            fleet = matches[row['code']][0]
            if fleet:
                pairs[(fleet, order_key(row['os']))].append((kind, row))
    return {key: hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                         separators=(',', ':')).encode()).hexdigest()
            for key, value in pairs.items()}


def listing(db, tasks, *, fleets=None, allowed=None, cut=None, tokens=None):
    from costs import NO_ORDER, order_key
    allowed = allowed or (lambda fleet: True)
    by_id = {task['id']: task for task in tasks}
    tokens = source_tokens(db, fleets or {t['fleet'] for t in tasks}) if tokens is None else tokens
    result = []
    for raw in db.execute('SELECT f.*,r.version,r.disposition,r.source_token,r.reason,r.author AS reviewer,'
                          'r.stamp AS reviewed_at FROM finance f LEFT JOIN manual_cost_reconciliation r '
                          'ON r.finance_id=f.id ORDER BY f.id'):
        row = dict(raw)
        value = json.loads(row['data'])
        task = by_id.get(row['activity'])
        if value.get('category') != 'Realizado' or value.get('amount') is None or not task or not allowed(task['fleet']):
            continue
        day = str(value.get('date', ''))[:10]
        if cut and day and day > str(cut):
            continue
        key = (task['fleet'], order_key(value.get('os')))
        current = tokens.get(key, '')
        original = row['disposition'] or 'pending'
        valid_order = key[1] not in NO_ORDER and key[1] == order_key(task.get('os'))
        stale = original in ('additional', 'duplicate') and ((row['source_token'] or '') != current or not valid_order)
        effective = 'pending' if stale else original
        result.append(dict(id=row['id'], activity=row['activity'], fleet=task['fleet'],
                           os=value.get('os', ''), label=value.get('label', ''), day=day,
                           cents=round(value['amount'] * 100), version=row['version'] or 0,
                           disposition=effective, saved_disposition=original,
                           status=LABELS[effective], source_token=current, stale=stale,
                           valid_order=valid_order, reason=row['reason'] or '',
                           reviewed_at=row['reviewed_at'] or '', reviewer=row['reviewer'] or ''))
    return result


def reconcile(db, payload, tasks, fleets, actor, stamp, allowed=None):
    allowed = allowed or (lambda fleet: True)
    ident = payload.get('finance_id')
    if isinstance(ident, bool) or not isinstance(ident, int):
        raise ValueError('Selecione um lançamento realizado.')
    before = next((r for r in listing(db, tasks, fleets=fleets, allowed=allowed) if r['id'] == ident), None)
    if before is None:
        raise ValueError('Lançamento realizado não encontrado no seu escopo.')
    if payload.get('version') != before['version'] or payload.get('source_token') != before['source_token']:
        raise planning.Conflict('O lançamento ou a importação mudou. Reabra a conciliação.')
    status = payload.get('disposition')
    reason = str(payload.get('reason', '')).strip()
    if status not in LABELS or len(reason) < 5 or len(reason) > 500:
        raise ValueError('Escolha o tratamento e informe uma justificativa de 5 a 500 caracteres.')
    if status == 'additional' and not before['valid_order']:
        raise ValueError('Regularize o vínculo da O.S. antes de consolidar o custo.')
    if status == 'duplicate' and not before['source_token']:
        raise ValueError('Não há importação vinculada a esta frota/O.S. para confirmar duplicidade.')
    after = {**before, 'disposition': status, 'saved_disposition': status, 'status': LABELS[status],
             'stale': False, 'reason': reason,
             'version': before['version'] + 1, 'reviewer': actor, 'reviewed_at': stamp}
    db.execute('INSERT INTO manual_cost_reconciliation VALUES(?,?,?,?,?,?,?) '
               'ON CONFLICT(finance_id) DO UPDATE SET version=excluded.version,disposition=excluded.disposition,'
               'source_token=excluded.source_token,reason=excluded.reason,author=excluded.author,stamp=excluded.stamp',
               (ident, after['version'], status, before['source_token'], reason, actor, stamp))
    record_event(db, 'Conciliação financeira', str(ident), 'Conciliou',
                 json.dumps(before, ensure_ascii=False), json.dumps(after, ensure_ascii=False))
    return after


def consolidate(db, tasks, fleets, allowed, cut, lines, real_days, stage_costs):
    rows = listing(db, tasks, fleets=fleets, allowed=allowed, cut=cut)
    imported_cents = sum(round(line[6] * 100) for line in lines)
    amounts = defaultdict(int)
    counts = defaultdict(int)
    for row in rows:
        status = row['disposition']
        amounts[status] += row['cents']
        counts[status] += 1
        if status != 'additional':
            continue
        fleet, day = row['fleet'], row['day']
        lines.append([fleet, row['os'], 'Custo manual conciliado', 'MANUAL-' + str(row['id']),
                      row['label'], 1, row['cents'] / 100, 0 if day else 1, day, 'manual'])
        if day:
            real_days[fleet][day] += row['cents']
        stage_costs[row['activity']] += row['cents']
    return dict(imported=imported_cents / 100, manual=amounts['additional'] / 100,
                consolidated=(imported_cents + amounts['additional']) / 100,
                pending=amounts['pending'] / 100, pending_count=counts['pending'],
                duplicated=amounts['duplicate'] / 100, excluded=amounts['excluded'] / 100,
                records=rows,
                method='Importado + manuais conciliados como adicionais; pendências não são somadas.')
