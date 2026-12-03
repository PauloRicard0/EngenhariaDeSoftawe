"""Persisted reform demand, independent of forecasts and physical admission.

Only commands and confirmed lifecycle transitions write this journal. Reading
eligibility never creates a request, a waiting clock, a reservation or a visit.
One row per fleet holds the latest episode; terminal rows suppress old forecasts.
"""
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
import re

from audit import record_event
from box_release import OFFICE_TZ, completed, running
from motor import box_handles, fleet_order, resource_on
from planning import Conflict
import reform_execution


SCHEMA = """
CREATE TABLE IF NOT EXISTS reform_queue (
 fleet TEXT PRIMARY KEY, version INTEGER NOT NULL CHECK(version>0), data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reform_queue_receipt (
 actor TEXT NOT NULL, request_id TEXT NOT NULL, fleet TEXT NOT NULL,
 digest TEXT NOT NULL, response TEXT NOT NULL, stamp TEXT NOT NULL,
 PRIMARY KEY(actor,request_id));
"""
ENTITY = 'Fila operacional de reforma'
OPEN = {'waiting', 'suspended'}


class QueueRedirection(Conflict):
    public_message = 'A entrada é diferente da espera registrada. Confira a etapa e o destino antes de confirmar o redirecionamento.'

    def __init__(self, proposal):
        super().__init__(self.public_message)
        self.queue_redirection = proposal


def dump(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':'))


def listing(db):
    return {row['fleet']: {**json.loads(row['data']), 'version': row['version']}
            for row in db.execute('SELECT * FROM reform_queue ORDER BY fleet')}


def get(db, fleet):
    row = db.execute('SELECT * FROM reform_queue WHERE fleet=?', (fleet,)).fetchone()
    return {**json.loads(row['data']), 'version': row['version']} if row else None


def _stamp(observed):
    if isinstance(observed, str):
        observed = datetime.fromisoformat(observed.replace('Z', '+00:00'))
    if observed.tzinfo is None:
        observed = observed.replace(tzinfo=OFFICE_TZ)
    return observed.astimezone(timezone.utc).isoformat(timespec='seconds')


def _clock(observed):
    return datetime.fromisoformat(_stamp(observed)).astimezone(OFFICE_TZ).isoformat(timespec='minutes')[:16]


def _transition_clock(previous, data, observed):
    """Journal only known lifecycle intervals; never infer past live eligibility."""
    stamp = _stamp(observed)
    previous = previous or {}
    phase = ('impeded' if data.get('impediment_active') else 'waiting') if data['status'] == 'waiting' else data['status']
    same_episode = bool(previous.get('status') in OPEN and data.get('queued_at') == previous.get('queued_at'))
    history = [dict(item) for item in previous.get('phase_history', [])] if same_episode else []
    before_phase = previous.get('phase')
    changed = (not same_episode or not previous.get('phase_since') or before_phase != phase or
               previous.get('activity') != data.get('activity') or previous.get('box') != data.get('box'))
    if same_episode and changed and before_phase and previous.get('phase_since'):
        history.append(dict(phase=before_phase, start=previous['phase_since'], end=stamp,
                            activity=previous.get('activity'), box=previous.get('box')))
    data.update(phase=phase, phase_since=stamp if changed else previous['phase_since'], phase_history=history,
                metrics_since=(previous.get('metrics_since') or stamp) if same_episode else stamp,
                metrics_complete=previous.get('metrics_complete', False) if same_episode else bool(data.get('queued_at') == stamp))
    return data


def _duration(first, last):
    if not first or not last:
        return None
    try:
        return max(0, int((datetime.fromisoformat(_stamp(last)) - datetime.fromisoformat(_stamp(first))).total_seconds()))
    except (ValueError, TypeError):
        return None


def metrics(record, observed):
    """Elapsed civil seconds, not productive hours or workshop responsibility."""
    end = record.get('closed_at') if record.get('status') not in OPEN else _stamp(observed)
    durations = dict(waiting=0, suspended=0, impeded=0)
    intervals = [dict(item) for item in record.get('phase_history', [])]
    if record.get('phase') in durations and record.get('phase_since'):
        intervals.append(dict(phase=record['phase'], start=record['phase_since'], end=end))
    for interval in intervals:
        phase = interval.get('phase')
        if phase in durations:
            durations[phase] += _duration(interval.get('start'), interval.get('end')) or 0
    total = _duration(record.get('queued_at'), end)
    return dict(total_seconds=total, destination_seconds=_duration(record.get('destination_since'), end),
                waiting_seconds=durations['waiting'], suspended_seconds=durations['suspended'],
                impeded_seconds=durations['impeded'], ready_seconds=None,
                unknown_seconds=max(0, total-sum(durations.values())) if total is not None else None,
                measured_since=record.get('metrics_since'), complete=bool(record.get('metrics_complete')),
                ready_basis='observed_now', impeded_basis='registered_impediment', unit='elapsed_seconds')


def _box_capacity(definition, task, clock):
    effective = resource_on(definition, clock[:10]) if definition else None
    return int(effective.get('capacity') or 0) if effective and box_handles(effective, task) else 0


def box_options(config, task, clock, occupancy, *, fleet=None, preferred=None):
    """Compatible physical alternatives; crew and dependencies revalidate on entry."""
    import physical_registry
    result = []
    for definition in config['resources']['boxes']:
        if not box_handles(definition, task):
            continue
        box = definition['id']
        capacity = _box_capacity(definition, task, clock)
        used = len({f for f, position in occupancy.items() if f != fleet and box in physical_registry.boxes(position)})
        result.append(dict(box=box, capacity=capacity, occupied=used, free=max(0, capacity-used),
                           available=capacity > 0, preferred=box == preferred))
    result.sort(key=lambda item: (not item['available'], -item['free'], not item['preferred'], item['box']))
    return result


def _report_impediment(db, activity):
    stored = db.execute('SELECT data FROM actual WHERE id=?', (activity,)).fetchone()
    return bool(json.loads(stored[0]).get('block')) if stored else False

def _save(db, fleet, previous, data, actor, stamp, action):
    version = (previous or {}).get('version', 0) + 1
    data = _transition_clock(previous, {k: v for k, v in data.items() if k != 'version'}, stamp)
    data.update(fleet=fleet, active=data['status'] == 'waiting', author=actor, updated_at=_stamp(stamp))
    db.execute('INSERT INTO reform_queue VALUES(?,?,?) ON CONFLICT(fleet) DO UPDATE '
               'SET version=excluded.version,data=excluded.data', (fleet, version, dump(data)))
    result = {**data, 'version': version}
    record_event(db, ENTITY, fleet, action, dump(previous) if previous else None, dump(result))
    return result


def _context(db):
    """Read current catalogue and physical facts inside the caller's transaction."""
    import agenda_storage
    import operational_agenda
    import physical_registry
    from box_release import displayed_positions
    config = agenda_storage.hydrate(db, json.loads(db.execute('SELECT data FROM settings WHERE id=1').fetchone()[0]))
    tasks = [json.loads(row[0]) for row in db.execute('SELECT data FROM activity')]
    reports = {row['id']: {**json.loads(row['data']), 'version': row['version']}
               for row in db.execute('SELECT * FROM actual')}
    from planning import current_baseline
    baseline = db.execute('SELECT data FROM baseline WHERE id=?', (current_baseline(db),)).fetchone()
    plan = operational_agenda.execution_plan(config, json.loads(baseline[0]) if baseline else None)
    registered = physical_registry.current_reform(db)

    def positions(observed):
        at = datetime.fromisoformat(_stamp(observed))
        return physical_registry.projected(db, displayed_positions(
            tasks, plan, reports, registered, config['resources']['boxes'], at))
    return config, tasks, reports, plan, positions


def _open_tasks(tasks, reports, config, fleet, clock):
    equipment = next((asset for asset in config.get('equipment', []) if asset['fleet'] == fleet), {})
    if equipment.get('archived'):
        return []
    return [task for task in tasks if task['fleet'] == fleet and not task.get('archived')
            and task.get('resource') and not completed(reports.get(task['id'], {}), clock)]


def _choose(tasks, reports, config, plan, fleet, clock, previous=None, origin=None, *, occupancy=None):
    """Prefer an explicit pending choice, then a paused return, then open sequence."""
    pending = _open_tasks(tasks, reports, config, fleet, clock)
    prior = previous or {}
    rows = {row['id']: row for row in (plan or {}).get('rows', [])}
    pending.sort(key=lambda task: (
        not (prior.get('status') in OPEN and prior.get('activity') == task['id']),
        not bool(reports.get(task['id'], {}).get('paused')),
        fleet_order(task['stage']), rows.get(task['id'], {}).get('start') or '', task['id']))
    for task in pending:
        report = reports.get(task['id'], {})
        preferred = [task.get('required_box'),
                     prior.get('box') if prior.get('activity') == task['id'] else None,
                     report.get('execution_box'), origin, rows.get(task['id'], {}).get('box')]
        choices = box_options(config, task, clock, occupancy or {}, fleet=fleet)
        if choices:
            compatible = {item['box'] for item in choices if item['available']}
            target = next((box for box in preferred if box in compatible), None)
            # Available describes the box's validity and capacity, including
            # destinations with all of their places currently occupied.
            active = [item for item in choices if item['available']]
            if not active:
                return task, None
            explicit = prior.get('status') in OPEN and prior.get('activity') == task['id'] and prior.get('box') in compatible
            chosen = min(active, key=lambda item: (-item['free'], item['box'] != target, item['box']))
            return task, prior['box'] if explicit else chosen['box']
    return None, None


def _wait(db, fleet, task, box, reason, source, config, actor, stamp, previous=None):
    definition = next((item for item in config['resources']['boxes'] if item['id'] == box), None)
    if _box_capacity(definition, task, _clock(stamp)) <= 0:
        raise ValueError('Selecione um box vigente e compatível com o recurso, a classe e o vínculo da etapa.')
    previous = get(db, fleet) if previous is None else previous
    retaining = bool(previous and previous.get('status') in OPEN)
    status = 'suspended' if (reform_execution.attendance_suspended(config, fleet, task['id'])
                             or retaining and previous.get('status') == 'suspended') else 'waiting'
    same_destination = retaining and previous.get('activity') == task['id'] and previous.get('box') == box
    data = {**(previous if retaining else {}), **dict(fleet=fleet, status=status, activity=task['id'], box=box, reason=reason,
                source=source, queued_at=previous.get('queued_at') if retaining else _stamp(stamp),
                destination_since=previous.get('destination_since') if same_destination else _stamp(stamp),
                impediment_active=_report_impediment(db, task['id']))}
    if not data.get('destination_since'):
        data['destination_since'] = _stamp(stamp)
    # Submitting the same request twice with a fresh transport ID is also a no-op.
    if previous and all(previous.get(key) == value for key, value in data.items()):
        return previous
    return _save(db, fleet, previous, data, actor, stamp, 'Alterou espera' if retaining else 'Incluiu na fila')


def close(db, fleet, actor, stamp, reason, *, status='closed', details=None):
    """Close an existing demand and preserve its suppression marker and history."""
    previous = get(db, fleet)
    if not previous or previous.get('status') not in OPEN:
        return previous
    action = {'entered': 'Confirmou entrada', 'redirected': 'Redirecionou a espera na entrada'}.get(status, 'Encerrou espera')
    return _save(db, fleet, previous, {**previous, **(details or {}), 'status': status,
                 'closed_at': _stamp(stamp), 'closure_reason': reason}, actor, stamp, action)


def handle(db, store, payload, actor, observed, *, own=lambda *fleets: None):
    fleet = payload.get('fleet')
    if not isinstance(fleet, str) or not fleet.strip():
        raise ValueError('Selecione uma frota cadastrada.')
    own(fleet)
    if payload.get('database_id') != store.identity(db):
        raise Conflict('A base mudou. Atualize a tela antes de alterar a fila.')
    action = payload.get('action')
    if not isinstance(action, str) or action not in {'enqueue', 'remove'}:
        raise ValueError('Ação de fila desconhecida.')
    if payload.get('confirmed') is not True:
        raise ValueError('Confirme a alteração da fila operacional.')
    version = payload.get('version')
    if type(version) is not int or version < 0:
        raise ValueError('Confira a versão atual da fila.')
    request_id = payload.get('request_id')
    if not isinstance(request_id, str) or not re.fullmatch(r'[A-Za-z0-9._:-]{8,128}', request_id):
        raise ValueError('Identificador da confirmação inválido. Abra novamente a fila.')
    reason = payload.get('reason', '')
    if not isinstance(reason, str) or len(reason.strip()) > 500:
        raise ValueError('O motivo da fila deve ter até 500 caracteres.')
    reason = reason.strip() or ('Aguardando atendimento' if action == 'enqueue' else 'Retirada da fila pelo operador')
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False,
                                      separators=(',', ':'), allow_nan=False).encode()).hexdigest()
    receipt = db.execute('SELECT * FROM reform_queue_receipt WHERE actor=? AND request_id=?',
                         (actor, request_id)).fetchone()
    if receipt:
        if receipt['digest'] != digest:
            raise Conflict('Esta confirmação já foi usada com outros dados. Atualize a fila.')
        own(receipt['fleet'])
        return json.loads(receipt['response'])
    previous = get(db, fleet)
    if (previous or {}).get('version', 0) != version:
        raise Conflict('A fila mudou. Atualize e confira a etapa e o destino antes de confirmar.')
    config, tasks, reports, plan, positions = _context(db)
    if not any(task['fleet'] == fleet for task in tasks):
        raise ValueError('A frota não tem etapas de reforma cadastradas.')
    if action == 'enqueue':
        key, box = payload.get('activity'), payload.get('box')
        task = next((task for task in _open_tasks(tasks, reports, config, fleet, _clock(observed))
                     if task['id'] == key), None)
        if not task:
            raise ValueError('Selecione uma etapa em aberto desta frota que utilize box.')
        current = positions(observed).get(fleet, {})
        if current.get('box') or current.get('reconciliation') or current.get('claimed_boxes'):
            raise Conflict('A frota está em box ou tem posição pendente de conferência. Confirme a saída física antes de incluí-la na fila.')
        record = _wait(db, fleet, task, box, reason, 'operator', config, actor, observed, previous)
    elif previous and previous.get('status') == 'removed':
        record = previous
    else:
        task, box = _choose(tasks, reports, config, plan, fleet, _clock(observed), previous, occupancy=positions(observed))
        if previous and previous.get('status') not in OPEN:
            raise Conflict('Esta espera já foi encerrada. Atualize a situação da frota.')
        data = previous or dict(fleet=fleet, activity=task['id'] if task else None,
                                box=box, queued_at=None, source='operator')
        record = _save(db, fleet, previous, {**data, 'status': 'removed', 'reason': reason,
                       'closed_at': _stamp(observed)}, actor, observed, 'Retirou da fila')
    result = {'ok': True, 'queue': record}
    db.execute('INSERT INTO reform_queue_receipt VALUES(?,?,?,?,?,?)',
               (actor, request_id, fleet, digest, dump(result), _stamp(observed)))
    return result


def arrival_decision(db, fleet, box, activities, confirmation):
    """Link an arrival to its exact waiting episode before recording the movement."""
    wait = get(db, fleet)
    if not wait or wait.get('status') not in OPEN:
        if confirmation is not None:
            raise Conflict('A espera mudou. Atualize a frota antes de confirmar a entrada.')
        return None
    activities = sorted(set(activities))
    expected_activity = wait.get('activity')
    activity = activities[0] if len(activities) == 1 else None
    if expected_activity in activities:
        activity = expected_activity
    matches = expected_activity in activities and wait.get('box') == box
    proposal = dict(fleet=fleet, wait_activity=expected_activity, wait_box=wait.get('box'),
                    version=wait['version'], activity=activity, box=box, activities=activities)
    if not matches:
        expected = {key: proposal[key] for key in ('version', 'activity', 'box', 'activities')}
        if (not isinstance(confirmation, dict) or confirmation.get('confirmed') is not True
                or type(confirmation.get('version')) is not int
                or not all(key in confirmation and confirmation[key] == value for key, value in expected.items())):
            raise QueueRedirection(proposal)
    elif confirmation is not None:
        raise Conflict('A espera mudou. Confira a etapa e o destino antes de confirmar a entrada.')
    return ('entered' if matches else 'redirected',
            dict(arrival_activity=activity, arrival_activities=activities, arrival_box=box))


def arrival_request_digest(payload):
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def replay_location_arrival(db, fleet, actor, payload, position):
    """Recover the result after the response to a confirmed redirect was lost."""
    if not payload.get('queue_redirection'):
        return None
    wait = get(db, fleet) or {}
    if (wait.get('status') != 'redirected' or wait.get('author') != actor
            or wait.get('arrival_location_id') != position.get('id')
            or wait.get('arrival_request_digest') != arrival_request_digest(payload)):
        return None
    row = db.execute('SELECT people FROM entry_reservation WHERE location_id=?', (position['id'],)).fetchone()
    return dict(ok=True, position=position, location_id=position['id'],
                entry_activity=wait.get('arrival_activity') if row else None,
                staff_people=json.loads(row['people']) if row else [], duplicate=True)


def after_movement(db, fleet, actor, stamp, box, *, origin=None, arrival=None, location_id=None, request_digest=None):
    if box:
        if arrival is None:
            return None
        status, details = arrival
        details = {**details, 'arrival_location_id': location_id}
        if status == 'redirected' and request_digest:
            details['arrival_request_digest'] = request_digest
        reason = 'Entrada física confirmada' if status == 'entered' else 'Entrada confirmada em etapa ou destino diferente da espera'
        return close(db, fleet, actor, stamp, reason, status=status, details=details)
    if not origin:
        return None
    config, tasks, reports, plan, positions = _context(db)
    occupancy = positions(stamp)
    current = occupancy.get(fleet, {})
    if current.get('box') or current.get('reconciliation'):
        return None
    previous = get(db, fleet)
    clock = _clock(stamp)
    if previous and previous.get('status') in OPEN and any(
            item['id'] == previous.get('activity') for item in _open_tasks(tasks, reports, config, fleet, clock)):
        return previous
    task, target = _choose(tasks, reports, config, plan, fleet, clock, previous, origin, occupancy=occupancy)
    if not task or not target:
        return close(db, fleet, actor, stamp, 'Sem próxima etapa em aberto com box vigente e compatível')
    source = 'physical_return' if reports.get(task['id'], {}).get('paused') else 'stage_completion'
    reason = 'Aguardando retorno após saída física' if source == 'physical_return' else 'Aguardando entrada da próxima etapa'
    return _wait(db, fleet, task, target, reason, source, config, actor, stamp, previous)


def after_completion(db, fleet, actor, observed):
    config, tasks, reports, plan, positions = _context(db)
    current = positions(observed).get(fleet, {})
    if current.get('box') or current.get('reconciliation'):
        return None
    previous = get(db, fleet)
    if previous and previous.get('status') in OPEN | {'removed'} and any(
            task['id'] == previous.get('activity') for task in _open_tasks(tasks, reports, config, fleet, _clock(observed))):
        return previous
    task, box = _choose(tasks, reports, config, plan, fleet, _clock(observed), previous, occupancy=positions(observed))
    if not task or not box:
        return close(db, fleet, actor, observed, 'Sem próxima etapa em aberto com box vigente e compatível')
    return _wait(db, fleet, task, box, 'Aguardando entrada após conclusão da etapa anterior',
                 'stage_completion', config, actor, observed, previous)


def suspend(db, fleet, actor, observed):
    previous = get(db, fleet)
    if previous and previous.get('status') == 'waiting':
        return _save(db, fleet, previous, {**previous, 'status': 'suspended'},
                     actor, observed, 'Suspendeu espera')
    return previous


def reactivate(db, fleet, actor, observed):
    previous = get(db, fleet)
    if not previous or previous.get('status') != 'suspended':
        return previous
    config, tasks, reports, _, positions = _context(db)
    position = positions(observed).get(fleet, {})
    if position.get('box') and not position.get('inferred') and not position.get('reconciliation'):
        return close(db, fleet, actor, observed, 'Frota já presente em box na reativação')
    if not any(task['id'] == previous.get('activity') for task in _open_tasks(tasks, reports, config, fleet, _clock(observed))):
        return close(db, fleet, actor, observed, 'Etapa deixou de estar em aberto')
    return _save(db, fleet, previous, {**previous, 'status': 'waiting',
                 'impediment_active':_report_impediment(db,previous['activity'])},
                 actor, observed, 'Reativou espera')


def observe_execution(db, fleet, actor, observed):
    """Capture explicit impediment transitions after real commands, never reads.

    A queue accidentally suspended by a former release still requires the
    explicit reactivation action; editing progress cannot silently release it.
    """
    previous = get(db, fleet)
    if not previous or previous.get('status') not in OPEN:
        return previous
    blocked = _report_impediment(db, previous['activity'])
    if previous.get('impediment_active') == blocked and previous.get('phase_since'):
        return previous
    return _save(db, fleet, previous, {**previous, 'impediment_active':blocked},
                 actor, observed, 'Atualizou condição da espera')


def metadata(record, observed=None):
    result = dict(queue_explicit=True, queue_source=record['source'],
                queued_at=record.get('queued_at'), queue_reason=record.get('reason', ''),
                queue_version=record['version'], destination_since=record.get('destination_since'),
                destination_review=bool(record.get('destination_review')),
                queue_phase=record.get('phase'), queue_state_since=record.get('phase_since'))
    if observed is not None:
        result['queue_metrics'] = metrics(record, observed)
    return result


def valid_records(records, tasks, reports, config, clock, occupancy=None):
    """Read-only guard against legacy/corrected/archived catalogue references."""
    archived = {asset['fleet'] for asset in config.get('equipment', []) if asset.get('archived')}
    open_ids = {task['id'] for task in tasks if task['fleet'] not in archived and not task.get('archived')
                and task.get('resource') and not completed(reports.get(task['id'], {}), clock)}
    occupancy = occupancy or {}
    task_index = {task['id']: task for task in tasks}
    agenda = config.get('operational_agenda', {})
    result = {}
    for fleet, record in records.items():
        task = task_index.get(record.get('activity'))
        suspended = reform_execution.attendance_suspended(config, fleet, record.get('activity'))
        priority = agenda.get('priority_details', {}).get(fleet, {})
        options = box_options(config,task,clock,occupancy,fleet=fleet,preferred=record.get('box')) if task else []
        result[fleet] = {**{key: value for key, value in record.items() if key != 'arrival_request_digest'},
                        'active': record['status'] == 'waiting' and record.get('activity') in open_ids
                        and not occupancy.get(fleet, {}).get('box') and not occupancy.get(fleet, {}).get('reconciliation') and not suspended,
                        'attendance_status':'suspended' if suspended else 'active',
                        'reactivation_required':record.get('status') == 'suspended' or suspended,
                        'queue_metrics':metrics(record,clock),
                        'priority':agenda.get('priorities',{}).get(fleet,0),
                        'priority_reason':priority.get('reason',''), 'priority_by':priority.get('actor'),
                        'priority_at':priority.get('stamp'),
                        'box_options':options, 'destination_review':record['status'] in OPEN and not any(
                            option['preferred'] and option['available'] for option in options)}
    return result


def project_followup(tasks, reports, config, clock, occupancy, records, queue, admission,
                     operational_plan, execution_plan, *, can_edit=False, allows=None):
    """Expose unfinished work without creating a wait, changing dispatch, or deriving an age."""
    from physical_registry import PhysicalConflict
    from reform_admission import selected_entry

    archived = {asset['fleet'] for asset in config.get('equipment', []) if asset.get('archived')}
    real = {fleet for fleet, record in records.items() if record.get('active')}
    real.update(entry['fleet'] for entries in queue.values() for entry in entries
                if entry.get('queue_source') == 'legacy_return')
    pending = defaultdict(list)
    started = set()
    working_in_box = set()
    for task in tasks:
        fleet = task['fleet']
        if fleet in real or fleet in archived or task.get('archived') or (allows and not allows(fleet)):
            continue
        report = reports.get(task['id'], {})
        if completed(report, clock):
            started.add(fleet)
        else:
            pending[fleet].append(task)
            if running(report, clock):
                started.add(fleet)
                if task.get('resource') and not report.get('paused'):
                    working_in_box.add(fleet)

    references = {row['id']: row for row in (execution_plan or {}).get('rows', [])}
    planned = {row['id']: row for row in (operational_plan or {}).get('rows', [])}
    candidates = {entry['fleet']: (entry['planned_id'], box) for box, state in admission.items()
                  for entry in state['operational'] if not entry.get('routine_order')}
    definitions = {box['id']: box for box in config['resources']['boxes']}
    result = {}
    for fleet, stages in pending.items():
        if fleet not in started:
            continue
        position = occupancy.get(fleet, {})
        review_presence = bool(position.get('reconciliation') or position.get('inferred'))
        current_box = '' if review_presence else position.get('box') or ''
        if current_box and fleet in working_in_box:
            continue

        previous = records.get(fleet, {})
        key, box = candidates.get(fleet, ('', ''))
        task = next((stage for stage in stages if stage['id'] == key and stage.get('resource')), None)
        if task and allows is not None:
            # A restricted view must not reveal other fleets' occupation by its box suggestion.
            preferred = task.get('required_box') or reports.get(key, {}).get('execution_box') or references.get(key, {}).get('box')
            options = box_options(config, task, clock, {}, fleet=fleet, preferred=preferred)
            box = options[0]['box'] if options else ''
        if not task:
            local_plan = {'rows': [references[stage['id']] for stage in stages if stage['id'] in references]}
            task, box = _choose(stages, reports, config, local_plan, fleet, clock, previous,
                                occupancy=occupancy if allows is None else {})
        if not task:
            task = min(stages, key=lambda stage: (
                not bool(reports.get(stage['id'], {}).get('paused')), fleet_order(stage['stage']), stage['id']))
        key = task['id']
        definition = definitions.get(box)
        compatible = _box_capacity(definition, task, clock) > 0
        status = 'awaiting_registration'
        reason = 'A próxima etapa está em aberto e a frota está fora da fila registrada.'
        can_enqueue = False
        if review_presence:
            status = 'presence_review'
            reason = PhysicalConflict.public_message if position.get('reconciliation') else 'Confirme a posição sugerida antes de registrar uma espera.'
        elif previous.get('reactivation_required') or reform_execution.attendance_suspended(config, fleet, key):
            status, reason = 'suspended', 'Atendimento suspenso. Confirme a reativação antes de retomar a reforma.'
        elif current_box:
            status, reason = 'in_box', 'A frota permanece no box registrado. Confira a próxima etapa ou confirme a saída física.'
        elif previous.get('status') == 'removed':
            status, reason = 'removed', 'A espera foi retirada. Confira a reforma antes de registrar uma nova solicitação.'
        elif fleet in working_in_box:
            status, reason = 'presence_review', 'Existe uma etapa de box em andamento. Confira a posição física registrada.'
        elif not compatible:
            status = 'missing_box'
            reason = ('Sem box compatível vigente para a etapa. Confira o recurso e o box no cadastro.'
                      if task.get('resource') else 'Etapa em aberto sem uso de box. Acompanhe a execução da reforma.')
        else:
            _, _, blocked = selected_entry(stages, operational_plan, reports, occupancy, config, clock,
                                          references, fleet, key, box,
                                          context={'tasks': {key: task}, 'rows': planned, 'started': started})
            if blocked:
                status, reason = 'blocked', blocked
            # Waiting can be registered before technical liberation. The entry is checked separately.
            can_enqueue = can_edit
        result[fleet] = dict(fleet=fleet, activity=key, stage=task['stage'], box=box or '',
                             current_box=current_box, status=status, reason=reason, can_enqueue=can_enqueue)
    return result


def project_views(queue, pressure, admission, occupancy, records, tasks, reports, config, clock):
    """One demand per fleet, shared by workshop, flow and TV; no persistence."""
    tasks_by_id = {task['id']: task for task in tasks}
    archived = {asset['fleet'] for asset in config.get('equipment', []) if asset.get('archived')}
    remaining = {}
    for task in tasks:
        report = reports.get(task['id'], {})
        if not completed(report, clock):
            remaining[task['fleet']] = remaining.get(task['fleet'], 0) + float(task.get('backlog') or 0) * (100 - min(100, max(0, float(report.get('pct') or 0)))) / 100
    admitted = {(entry['fleet'], entry['planned_id']): (box, entry)
                for box, state in admission.items() for entry in state.get('operational', [])}
    selected = {}
    fallback = {box: list(items) for box, items in queue.items()}
    # Old installations can have a paused return represented only by admission,
    # with no weekly row and no persisted queue episode. Keep it visible without
    # backfilling the journal or claiming that a forecast is a real wait clock.
    for box, state in pressure.items():
        for item in state['waiting']:
            if item.get('routine_order'):
                continue
            if item.get('queue_source') == 'legacy_return':
                # A paused real return takes precedence over an earlier generic
                # catalogue stage chosen by the old forecast-only queue.
                for key in fallback:
                    fallback[key] = [entry for entry in fallback[key] if entry['fleet'] != item['fleet']]
            if not any(entry['fleet'] == item['fleet'] for entry in fallback.get(box, [])):
                fallback.setdefault(box, []).append({**item, 'ready': not bool(item.get('queue_block'))})
    for box, items in fallback.items():
        for item in items:
            fleet = item['fleet']
            if fleet in records or fleet in selected:
                continue
            task = tasks_by_id.get(item.get('planned_id'))
            if not task or fleet in archived or task.get('archived') or not task.get('resource') or completed(reports.get(task['id'], {}), clock) or reform_execution.attendance_suspended(config, fleet, task['id']):
                continue
            candidate_box, candidate = admitted.get((fleet, task['id']), (box, {}))
            # Existing forecast demand stays at its forecast destination. A live
            # eligible suggestion elsewhere is not a second request.
            if candidate_box != box:
                candidate = {}
            legacy_return = item.get('queue_source') == 'legacy_return' or candidate.get('queue_source') == 'legacy_return'
            entry = {**item, **candidate, 'queue_explicit': False,
                     'queue_source': 'legacy_return' if legacy_return else 'reservation',
                     'queued_at': None,
                     'queue_reason': 'Retorno pendente identificado nos registros existentes' if legacy_return else 'Demanda prevista na programação', 'queue_version': 0,
                     'hours': round(remaining.get(fleet, 0), 1)}
            selected[fleet] = (box, entry)
    for fleet, record in records.items():
        if not record.get('active') or occupancy.get(fleet, {}).get('box') or occupancy.get(fleet, {}).get('reconciliation'):
            continue
        task = tasks_by_id.get(record.get('activity'))
        if not task:
            continue
        box = record['box']
        candidate = admitted.get((fleet, task['id']), (box, {}))[1]
        entry = dict(fleet=fleet, planned_id=task['id'], planned_start=None,
                     released_at=record['queued_at'], late=True, early=False, in_box='',
                     hours=round(remaining.get(fleet, 0), 1))
        entry.update(candidate)
        entry.update(metadata(record,clock))
        entry['box_options'] = record.get('box_options',[])
        entry['priority_reason'] = record.get('priority_reason','')
        entry['priority_by'] = record.get('priority_by')
        entry['priority_at'] = record.get('priority_at')
        entry['ready'] = not bool(entry.get('queue_block'))
        entry['resume_pending'] = bool(reports.get(task['id'], {}).get('paused'))
        selected[fleet] = (box, entry)
    result = {}
    pressure_result = {}
    for fleet, (box, item) in selected.items():
        if item.get('can_enter'):
            state = 'ready'
        elif not item.get('ready', False) or item.get('queue_block'):
            state = 'blocked'
        else:
            state = 'resources'
        item['queue_state'] = state
        if state == 'blocked' and not item.get('entry_reason'):
            item['entry_reason'] = 'Aguardando liberação da etapa e das dependências operacionais'
        result.setdefault(box, []).append(item)
        if item.get('queue_explicit') or any(entry['fleet'] == fleet for entry in pressure.get(box, {}).get('waiting', [])):
            definition = next((item for item in config['resources']['boxes'] if item['id'] == box), {})
            from motor import resource_on
            effective = resource_on(definition, clock[:10]) if definition else None
            pressure_result.setdefault(box, dict(capacity=(effective or {}).get('capacity', 0),
                occupants=sorted(fleet for fleet, position in occupancy.items() if position.get('box') == box), waiting=[]))['waiting'].append(item)
    # Corrective/preventive demand keeps its existing admission contract.
    for box, state in admission.items():
        for item in state.get('operational', []):
            if item.get('routine_order'):
                pressure_result.setdefault(box, dict(capacity=state.get('capacity', state['used'] + state['free']),
                    occupants=sorted(fleet for fleet, position in occupancy.items() if position.get('box') == box), waiting=[]))['waiting'].append(item)
    for items in result.values():
        items.sort(key=lambda item: (item.get('rank', 999999), item.get('queued_at') or item.get('planned_start') or '9999', fleet_order(item['fleet'])))
    for state in pressure_result.values():
        state['waiting'].sort(key=lambda item: (item.get('rank', 999999), item.get('queued_at') or item.get('planned_start') or '9999', fleet_order(item['fleet'])))
    return result, pressure_result
