"""Lançamentos históricos explícitos, auditados e sujeitos à revisão de intervalos.

Não cria movimentos físicos nem finge que uma sobreposição de intervalos
declarados equivale a horas produtivas simultâneas. A revisão é transacional.
"""
import hashlib
import json
from datetime import timedelta
from planning import Conflict


class HistoricalReview(Conflict):
    public_message = 'Revise o lançamento histórico, a justificativa e os intervalos sobrepostos.'

    def __init__(self, review):
        super().__init__(self.public_message)
        self.review = review


def action_required(previous, record):
    previous = previous or {}
    if not previous.get('actual_start') and record.get('status') == 'Encerrada':
        return 'register'
    if any(previous.get(field) and previous.get(field) != record.get(field) for field in ('actual_start', 'actual_end')):
        return 'correct'
    if previous.get('status') == 'Encerrada' and (
            previous.get('status') != record.get('status') or
            set(previous.get('people', [])) != set(record.get('people', []))):
        return 'correct'
    return None


def _local(value):
    from routine_maintenance import local
    return local(value.isoformat() if hasattr(value, 'isoformat') else value)


def _interval(record, observed):
    if not record.get('actual_start'):
        return None
    try:
        start = _local(record['actual_start'])
        end = _local(record.get('actual_end') or observed)
        if record.get('actual_end') and len(record['actual_end']) == 10:
            end += timedelta(days=1)
        return (start, end) if end > start else None
    except (ValueError, TypeError):
        return None


def _records(db):
    for row in db.execute('SELECT a.id,a.version,a.data,t.fleet FROM actual a JOIN activity t ON t.id=a.id'):
        yield 'reform', row['id'], row['fleet'], row['version'], json.loads(row['data'])
    for table, mode in (('routine_order', 'routine'), ('cc_service', 'cc')):
        for row in db.execute('SELECT id,version,data FROM '+table):
            order = json.loads(row['data'])
            for i, stage in enumerate(order.get('stages', [])):
                yield mode, row['id']+':'+str(stage.get('stage_id', i)), order.get('fleet'), row['version'], stage


def _overlaps(db, mode, key, proposed, observed):
    window = _interval(proposed, observed)
    people = set(proposed.get('people', []))
    if not window or not people:
        return []
    result = []
    for other_mode, other_key, fleet, version, record in _records(db):
        if (other_mode, other_key) == (mode, key) or record.get('status') == 'Cancelada':
            continue
        common = people.intersection(record.get('people', []))
        sessions = record.get('executor_sessions') or []
        common.update(people.intersection(s.get('person') for s in sessions))
        if not common:
            continue
        bounds = _interval(record, observed)
        if not bounds:
            continue
        for person in sorted(common):
            precise = [s for s in sessions if s.get('person')==person and s.get('start')] if record.get('tracking_complete') else []
            windows = [(_local(s['start']), _local(s.get('end') or observed)) for s in precise] if precise else [bounds]
            overlaps = [(max(window[0], a), min(window[1], b)) for a, b in windows if a < window[1] and window[0] < b]
            if overlaps:
                result.append(dict(mode=other_mode, key=other_key, fleet=fleet, version=version,
                                   person=person, start=min(a for a, _ in overlaps).isoformat(timespec='minutes'),
                                   end=max(b for _, b in overlaps).isoformat(timespec='minutes'),
                                   declared_interval=not bool(precise)))
    return result


def evaluate(store, db, mode, key, previous, record, payload, grants, actor, observed, *, allows=None):
    """Validate without writes. The caller records the accepted event after save."""
    required = action_required(previous, record)
    if not required:
        return None
    if 'edit' not in grants:
        raise PermissionError('Registrar histórico exige permissão de apontamento.')
    reason = payload.get('history_reason')
    action = payload.get('history_action')
    # The older explicit correction command already carried an approval reason.
    if required=='correct' and not action and payload.get('correction_reason'):
        action,reason='correct',payload['correction_reason']
    if action != required or not isinstance(reason, str) or not 3 <= len(reason.strip()) <= 500:
        raise ValueError('Use Registrar histórico ou Corrigir histórico e informe a justificativa (3 a 500 caracteres).')
    conflicts = _overlaps(db, mode, key, record, observed)
    fingerprint = dict(database=store.identity(db), mode=mode, key=key,
                       before=previous, after={k:record.get(k) for k in ('status','actual_start','actual_end','people')},
                       reason=reason.strip(), conflicts=conflicts)
    token = hashlib.sha256(json.dumps(fingerprint, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    if conflicts:
        visible = []
        for conflict in conflicts:
            allowed = allows is None or bool(conflict.get('fleet') and allows(conflict['fleet']))
            visible.append({k:v for k,v in conflict.items() if k not in ('key','fleet','mode','version')} |
                           (dict(mode=conflict['mode'], key=conflict['key'], fleet=conflict['fleet']) if allowed
                            else dict(label='Atividade fora do seu grupo de acesso')))
        review = dict(token=token, action=required, conflicts=visible, requires_approval=True,
                      note='Confira os intervalos declarados. Pausas e apontamentos consolidados podem explicar a sobreposição.')
        if payload.get('history_token') != token or payload.get('history_conflicts_confirmed') is not True:
            raise HistoricalReview(review)
        from operational_permissions import require
        require(grants,'history_review',edit=True)
    return dict(action=required, reason=reason.strip(), actor=actor,
                stamp=observed.isoformat() if hasattr(observed, 'isoformat') else observed,
                previous={k:(previous or {}).get(k) for k in ('status','actual_start','actual_end','people')},
                current={k:record.get(k) for k in ('status','actual_start','actual_end','people')},
                reviewed_conflicts=conflicts, token=token)


def record_event(db, mode, key, event):
    if event is None:
        return
    from audit import record_event as audit
    audit(db, 'Revisão de execução histórica', mode+':'+key,
          'Registrou' if event['action']=='register' else 'Corrigiu',
          json.dumps(event['previous'], ensure_ascii=False), json.dumps(event, ensure_ascii=False))


def summary(event):
    """Safe to include in a scoped operational record; detailed conflicts stay in audit."""
    return {k:event[k] for k in ('action','reason','actor','stamp','previous','current','token')} | {
        'reviewed_conflicts':len(event['reviewed_conflicts'])}
