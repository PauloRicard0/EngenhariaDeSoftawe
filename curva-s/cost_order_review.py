"""Administrative decisions about already appropriated imports, without editing their source."""
from collections import defaultdict
from datetime import datetime
from hashlib import sha256
import json

from audit import record_event
from box_release import OFFICE_TZ
from operational_integrity import valid_os
from planning import Conflict


ENTITY = 'Conferência de O.S. de custos'
ACTIONS = {'keep': ('kept', 'Manteve'), 'exclude': ('excluded', 'Excluiu'),
           'reopen': ('pending', 'Reabriu')}


def _dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), sort_keys=True)


def _digest(value):
    return sha256(_dump(value).encode()).hexdigest()


def _local_time(stamp):
    if not stamp:
        return None
    try:
        value = datetime.fromisoformat(stamp)
    except (TypeError, ValueError):
        return None
    if value.tzinfo is not None:
        value = value.astimezone(OFFICE_TZ).replace(tzinfo=None)
    return value


def decisions(db, cut):
    """Return the last effective decision by pair, respecting the latest global clear."""
    reset = 0
    result = {}
    for row in db.execute("SELECT id,stamp,author,kind,data FROM cost_batch "
                          "WHERE kind IN ('clear','order_review') ORDER BY id"):
        local = _local_time(row['stamp'])
        if local and local.date().isoformat() > cut:
            continue
        if row['kind'] == 'clear':
            reset = row['id']
            result.clear()
        else:
            data = json.loads(row['data'])
            result[data['fleet'], data['order']] = {
                **data, 'id': row['id'], 'stamp': row['stamp'], 'author': row['author']}
    return reset, result


def _started_orders(db, tasks, routines, cut):
    from costs import order_key
    result = set()
    by_id = {task['id']: task for task in tasks}
    now = datetime.now(OFFICE_TZ).replace(tzinfo=None)
    current_day = now.date().isoformat()

    def started(value):
        local = _local_time(value)
        return local is not None and local.date().isoformat() <= cut and (cut != current_day or local <= now)

    for row in db.execute("SELECT id,data FROM actual WHERE COALESCE(json_extract(data,'$.actual_start'),'')<>''"):
        task = by_id.get(row['id'])
        if not task:
            continue
        actual = json.loads(row['data'])
        # Old records without a recorded O.S. used the activity's order.
        service = actual.get('os', task.get('os'))
        if started(actual.get('actual_start')) and valid_os(service):
            result.add((task['fleet'], order_key(service)))
    for order in routines:
        service = order.get('os')
        if valid_os(service) and any(started(s.get('actual_start')) for s in order['stages']):
            result.add((order['fleet'], order_key(service)))
    return result


def _origin(postings, history, cut, allowed, catalog, saved):
    """Group by canonical fleet and O.S., preserving the multiplicity of imported lines."""
    from costs import fleet_key, order_key
    groups = defaultdict(lambda: {'details': [], 'balances': [], 'visible': [], 'appropriated': False})
    for row, fleet, key, linked in postings:
        if key not in saved and (not linked or fleet not in catalog):
            continue
        day = row['posting_day'] or ''
        cents = round(row['total'] * 100)
        group = groups[key]
        group['details'].append((fleet_key(row['code']), row['external_id'] or '', day,
                                 row['item_code'], row['item'], row['system'], row['qty'], cents))
        if not day or day <= cut:
            group['visible'].append((row['os'], day, day, cents))
            group['appropriated'] |= linked
    for raw_key, observations in history.items():
        latest = observations[-1]
        fleet = latest['fleet']
        key = (fleet, order_key(latest['os']))
        if (not fleet or not allowed(fleet) or (key not in saved and fleet not in catalog)
                or not json.loads(latest['stages'])):
            continue
        group = groups[key]
        versions = []
        dates = []
        for row in observations:
            # Repeating a balance unchanged does not invalidate a decision.
            stages = tuple(sorted(json.loads(row['stages'])))
            version = (row['fleet'] or '', stages, bool(row['shared_routine']), row['cents'])
            if not versions or version != versions[-1]:
                versions.append(version)
            if row['fleet'] == fleet and stages:
                dates.append(row['stamp'][:10])
        group['balances'].append((raw_key, versions))
        group['visible'].append((latest['os'], min(dates), max(dates), latest['cents']))
        group['appropriated'] = True
    return groups


def evaluate(db, postings, history, *, tasks, routines, equipment, identity, cut, allowed, reset, saved):
    """Use the same group to build the private queue and suppress the public appropriation."""
    catalog = {row['fleet']: row.get('equipment') or row['fleet'] for row in equipment or [] if row.get('fleet')}
    groups = _origin(postings, history, cut, allowed, catalog, saved)
    started = _started_orders(db, tasks, routines, cut) if catalog else set()
    excluded, items = set(), []
    for key, group in sorted(groups.items()):
        visible = group['visible']
        if not visible:
            continue
        fingerprint = _digest([key, sorted(group['details']), sorted(group['balances'])])
        previous = saved.get(key)
        active = previous if previous and previous['source'] == fingerprint else None
        status = active['status'] if active else 'pending'
        if status == 'excluded':
            excluded.add(key)
        fleet = key[0]
        if fleet not in catalog or (status == 'pending' and (key in started or not group['appropriated'])):
            continue
        days = [day for _, first, last, _ in visible for day in (first, last) if day]
        kind = 'mixed' if group['details'] and group['balances'] else 'balance' if group['balances'] else 'detail'
        shown_amount = sum(row[3] for row in visible)
        generation = _digest([identity, reset, previous['id'] if previous else 0, fingerprint, key in started,
                              len(visible), shown_amount])
        items.append(dict(fleet=fleet, name=catalog[fleet], os=min(row[0] for row in visible),
                          amount=shown_amount / 100, line_count=len(visible), kind=kind,
                          first_day=min(days, default=''), last_day=max(days, default=''), status=status,
                          revision=f'{fingerprint}.{generation}', reviewed_at=active['stamp'] if active else '',
                          reviewed_by=active['author'] if active else ''))
    pending = [item for item in items if item['status'] == 'pending']
    return excluded, dict(items=items, pending_count=len(pending),
                          pending_amount=sum(round(item['amount'] * 100) for item in pending) / 100)


def apply(db, payload, review, actor, stamp):
    """Apply a reviewed action once. The caller holds the database write transaction."""
    from costs import order_key
    fleet, service = payload.get('fleet'), payload.get('os')
    revision, action = payload.get('revision'), payload.get('action')
    if (not isinstance(fleet, str) or not fleet or not isinstance(service, str) or not service or
            not isinstance(revision, str) or len(revision) != 129 or
            not isinstance(action, str) or action not in ACTIONS):
        raise ValueError('Selecione uma O.S., uma revisão e uma decisão válidas.')
    reason = payload.get('reason', '')
    if not isinstance(reason, str) or len(reason.strip()) > 500:
        raise ValueError('Informe uma justificativa de até 500 caracteres.')
    reason = reason.strip()
    order = order_key(service)
    identity = db.execute('SELECT value FROM database_identity WHERE id=1').fetchone()['value']
    receipt = db.execute("SELECT data FROM cost_batch WHERE kind='order_review' AND author=? "
                         "AND json_extract(data,'$.revision')=? AND json_extract(data,'$.database')=? "
                         "AND id>(SELECT COALESCE(MAX(id),0) FROM cost_batch WHERE kind='clear')",
                         (actor, revision, identity)).fetchone()
    if receipt:
        prior = json.loads(receipt['data'])
        if (prior['fleet'], prior['order'], prior['action'], prior['reason']) == (fleet, order, action, reason):
            return {'ok': True}
        raise Conflict('A decisão registrada corresponde a outra ação. Atualize a conferência.')
    item = next((row for row in review['items'] if row['fleet'] == fleet and order_key(row['os']) == order), None)
    if not item or item['revision'] != revision:
        raise Conflict('O custo importado ou o vínculo da O.S. mudou. Atualize a conferência.')
    available_actions = ('keep', 'exclude') if item['status'] == 'pending' else ('reopen',)
    if action not in available_actions:
        raise Conflict('A situação da O.S. mudou. Atualize a conferência.')
    status, verb = ACTIONS[action]
    state = dict(fleet=fleet, order=order, os=item['os'], source=revision.split('.', 1)[0],
                 status=status, action=action, revision=revision, database=identity, reason=reason)
    db.execute("INSERT INTO cost_batch(stamp,author,kind,data) VALUES (?,?,'order_review',?)",
               (stamp, actor, _dump(state)))
    old = {key: value for key, value in item.items() if key != 'revision'}
    record_event(db, ENTITY, f'{fleet} / {item["os"]}', verb, _dump(old),
                 _dump({**old, 'status': status, 'reviewed_at': stamp, 'reviewed_by': actor,
                        'reason': reason}))
    return {'ok': True}
