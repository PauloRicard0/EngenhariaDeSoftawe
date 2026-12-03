"""Pedidos de replanejamento: a frota atrasada pede para trocar de posição com outra do mesmo grupo.

O pedido não altera o plano. O administrador decide, e a decisão aceita só vira data nova quando a
sequência é recalculada e aprovada em Planejamento. Nesse momento o pedido passa a "Aplicada".
"""

import json
from datetime import timedelta
from uuid import UUID

from box_release import completed, office_datetime
from planning import Conflict, approved_sequence

SCHEMA = """
CREATE TABLE IF NOT EXISTS replan_request (
    id INTEGER PRIMARY KEY,
    request_id TEXT NOT NULL UNIQUE,
    fleet TEXT NOT NULL,
    partner TEXT NOT NULL,
    baseline_id INTEGER NOT NULL REFERENCES baseline(id),
    status TEXT NOT NULL,
    data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS replan_request_status ON replan_request(status,id);
"""

WAITING = 'Aguardando análise'
ACCEPTED = 'Aceita'
ADJUSTED = 'Aceita com ajuste'
REJECTED = 'Recusada'
APPLIED = 'Aplicada ao planejamento'
CANCELLED = 'Cancelada'
ACTIVE = (WAITING, ACCEPTED, ADJUSTED)
TO_APPLY = (ACCEPTED, ADJUSTED)
CAUSES = {'swap': 'Outra frota entrou no lugar', 'other': 'Outro motivo'}
DECISIONS = {'accept': ACCEPTED, 'adjust': ADJUSTED, 'reject': REJECTED}


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def code(ident):
    return 'SR-%04d' % ident


def text(payload, key, message, *, required=True):
    value = payload.get(key)
    value = value.strip() if isinstance(value, str) else ''
    if required and not value:
        raise ValueError(message)
    if len(value) > 500:
        raise ValueError('O texto admite até 500 caracteres.')
    return value


def fleet_groups(plan):
    groups = {}
    for row in plan['rows']:
        groups.setdefault(row['fleet'], row.get('group') or '')
    return groups


def first_starts(plan):
    starts = {}
    for row in plan['rows']:
        start = row.get('start')
        if start and (row['fleet'] not in starts or start < starts[row['fleet']]):
            starts[row['fleet']] = start
    return starts


def first_remaining(plan, fleet, actual, clock):
    rows = [row for row in plan['rows'] if row['fleet'] == fleet and row.get('start')
            and not completed(actual.get(row['id'], {}), clock)]
    row = min(rows, key=lambda row: (row['start'], row['id']), default=None)
    return dict(id=row['id'], start=row['start']) if row else None


def check_pair(plan, fleet, partner):
    """A frota que pede e a que passa à frente precisam estar no plano, no mesmo grupo e nessa ordem."""
    if not isinstance(fleet, str) or not isinstance(partner, str) or not fleet or not partner:
        raise ValueError('Selecione a frota que pede a mudança e a frota que troca de lugar com ela.')
    if fleet == partner:
        raise ValueError('Selecione uma frota diferente para trocar de posição.')
    order = approved_sequence(plan)
    groups = fleet_groups(plan)
    if fleet not in order or partner not in order or fleet not in groups or partner not in groups:
        raise ValueError('As duas frotas precisam estar no planejamento aprovado.')
    if groups[fleet] != groups[partner]:
        raise ValueError('A troca vale dentro do mesmo grupo. A prioridade não passa de um grupo para outro.')
    if order.index(partner) < order.index(fleet):
        raise ValueError('A frota escolhida já está à frente na sequência. Escolha uma frota que vem depois.')
    return order


def swapped(order, fleet, partner):
    result = list(order)
    one, other = result.index(fleet), result.index(partner)
    result[one], result[other] = result[other], result[one]
    return result


def unpack(row):
    return {**json.loads(row['data']), 'id': row['id'], 'code': code(row['id']), 'fleet': row['fleet'],
            'partner': row['partner'], 'baseline': row['baseline_id'], 'status': row['status']}


def listing(db):
    return [unpack(row) for row in db.execute('SELECT * FROM replan_request ORDER BY id DESC')]


def ensure_available(db, fleet, partner, exclude=None):
    for row in db.execute('SELECT * FROM replan_request WHERE status IN (?,?,?)', ACTIVE):
        request = unpack(row)
        other = request.get('decision', {}).get('partner', request['partner'])
        if row['id'] != exclude and {fleet, partner}.intersection((request['fleet'], other)):
            raise Conflict('O pedido %s já reserva uma dessas frotas. Resolva-o para continuar.' % request['code'])


def create(db, actor, plan, baseline_id, payload, stamp):
    try:
        request_id = str(UUID(payload.get('request_id')))
    except (ValueError, TypeError, AttributeError):
        raise ValueError('Identificador do pedido inválido. Feche e abra o formulário.') from None
    fleet, partner = payload.get('fleet'), payload.get('partner')
    cause = payload.get('cause')
    if cause not in CAUSES:
        raise ValueError('Informe a causa do atraso.')
    reason = text(payload, 'reason', 'Explique o motivo do pedido.')
    stored = db.execute('SELECT * FROM replan_request WHERE request_id=?', (request_id,)).fetchone()
    if stored:
        previous = unpack(stored)
        if (previous['fleet'], previous['partner'], previous['reason'], previous['requested_by']) != (
                fleet, partner, reason, actor):
            raise Conflict('Este registro já foi usado para outro pedido. Feche e abra o formulário.')
        return stored['id']
    check_pair(plan, fleet, partner)
    ensure_available(db, fleet, partner)
    starts = first_starts(plan)
    data = dict(request_id=request_id, cause=cause, reason=reason, requested_by=actor, requested_at=stamp,
                fleet_start=starts.get(fleet), partner_start=starts.get(partner))
    row = db.execute('INSERT INTO replan_request(request_id,fleet,partner,baseline_id,status,data) '
                     'VALUES(?,?,?,?,?,?) RETURNING id',
                     (request_id, fleet, partner, baseline_id, WAITING, encode(data))).fetchone()
    return row['id']


def load(db, ident):
    row = db.execute('SELECT * FROM replan_request WHERE id=?', (ident,)).fetchone() if type(ident) is int else None
    if not row:
        raise ValueError('Pedido de replanejamento não encontrado.')
    return row


def cancel(db, actor, grants, payload, stamp):
    row = load(db, payload.get('id'))
    request = unpack(row)
    if request['requested_by'] != actor and 'approve' not in grants:
        raise PermissionError('Só quem fez o pedido ou o administrador pode cancelá-lo.')
    if row['status'] != WAITING and not (row['status'] in TO_APPLY and 'approve' in grants):
        raise Conflict('O pedido já foi decidido ou encerrado. Atualize a tela.')
    data = {**json.loads(row['data']), 'cancelled_by': actor, 'cancelled_at': stamp}
    db.execute('UPDATE replan_request SET status=?,data=? WHERE id=?', (CANCELLED, encode(data), row['id']))


def decide(db, actor, plan, payload, stamp, *, actual):
    row = load(db, payload.get('id'))
    kind = payload.get('decision')
    if kind not in DECISIONS:
        raise ValueError('Escolha aceitar, aceitar com ajuste ou recusar.')
    if row['status'] != WAITING:
        raise Conflict('O pedido já foi decidido ou cancelado. Atualize a tela.')
    reason = text(payload, 'reason', 'Explique o motivo da decisão para quem fez o pedido.',
                  required=kind != 'accept')
    data = json.loads(row['data'])
    partner = row['partner']
    if kind == 'adjust':
        partner = payload.get('partner')
        if partner == row['partner']:
            raise ValueError('Para ajustar, escolha outra frota para trocar de posição.')
    if kind in ('accept', 'adjust'):
        check_pair(plan, row['fleet'], partner)
        ensure_available(db, row['fleet'], partner, exclude=row['id'])
        clock = office_datetime(stamp).isoformat(timespec='minutes')[:16]
        previous = {fleet: first_remaining(plan, fleet, actual, clock) for fleet in (partner, row['fleet'])}
        if not all(previous.values()):
            raise ValueError('As duas frotas precisam ter atividades planejadas em aberto para trocar de posição.')
        decision = dict(kind=kind, by=actor, at=stamp, reason=reason, partner=partner,
                        first=partner, second=row['fleet'], previous=previous)
    else:
        decision = dict(kind=kind, by=actor, at=stamp, reason=reason)
    db.execute('UPDATE replan_request SET status=?,data=? WHERE id=?',
               (DECISIONS[kind], encode({**data, 'decision': decision}), row['id']))


def iso_monday(instant):
    day = instant.date()
    return day - timedelta(days=day.weekday())


def mark_applied(db, plan, baseline_id, stamp):
    """Uma troca é aplicada quando a nova ordem também tem efeito na programação das duas frotas."""
    order = approved_sequence(plan)
    starts = {row['id']: row.get('start') for row in plan['rows']}
    reference = office_datetime(plan.get('reprogrammed_at') or stamp)
    applied = []
    for row in db.execute('SELECT * FROM replan_request WHERE status IN (?,?) ORDER BY id', TO_APPLY).fetchall():
        data = json.loads(row['data'])
        decision = data['decision']
        first, second = decision['first'], decision['second']
        if first not in order or second not in order or order.index(first) >= order.index(second):
            continue
        previous = decision.get('previous')
        if previous is None:
            original = db.execute('SELECT data FROM baseline WHERE id=?', (row['baseline_id'],)).fetchone()
            if not original:
                continue
            old_plan = json.loads(original['data'])
            previous = {fleet: first_remaining(old_plan, fleet, {}, '') for fleet in (first, second)}
        left, right = previous.get(first), previous.get(second)
        if not left or not right:
            continue
        new_left, new_right = starts.get(left['id']), starts.get(right['id'])
        if not new_left or not new_right:
            continue
        left_time, right_time = office_datetime(new_left), office_datetime(new_right)
        old_left, old_right = office_datetime(left['start']), office_datetime(right['start'])
        if left_time >= right_time or left_time == old_left or right_time == old_right:
            continue
        if any(target > reference and iso_monday(actual_start) != iso_monday(target)
               for target, actual_start in ((old_right, left_time), (old_left, right_time))):
            continue
        data['applied'] = dict(baseline=baseline_id, at=stamp, starts={first: new_left, second: new_right})
        db.execute('UPDATE replan_request SET status=?,data=? WHERE id=?', (APPLIED, encode(data), row['id']))
        applied.append(row['id'])
    return applied
