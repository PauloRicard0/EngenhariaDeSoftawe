"""Project box occupancy from current positions and approved reservations."""
from collections import defaultdict
from precedence_exception import applicable, blockers
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from itertools import groupby
from freshness import office_naive
from motor import STATES, after_record_time, box_handles, dependency_limit, fleet_order, resource_on

OFFICE_TZ = timezone(timedelta(hours=-3))
AUTO_EXIT = 'Sistema · atividade concluída'
AUTO_ENTRY = 'Sistema · próxima atividade'


@dataclass(frozen=True)
class Reservation:
    fleet: str
    planned_id: str
    start: datetime
    end: datetime


def office_datetime(value):
    instant = datetime.fromisoformat(value)
    if instant.tzinfo is None:
        return instant.replace(tzinfo=OFFICE_TZ)
    return instant.astimezone(OFFICE_TZ)

def completed(report, clock):
    end = report.get('actual_end')
    return report.get('status') == STATES[2] and end and not after_record_time(end, clock)

def running(report, clock):
    start = report.get('actual_start')
    return (report.get('status') in STATES[1:] and start and not after_record_time(start, clock)
            and not completed(report, clock))

def displayed_positions(tasks, plan, actual, registered, boxes, observed):
    """Use a running activity as a suggestion when there is no confirmed entry."""
    positions = dict(registered)
    valid = {box['id'] for box in boxes}
    allocations = {row['id']: row.get('box') for row in (plan or {}).get('rows', [])}
    clock = observed.astimezone(OFFICE_TZ).isoformat(timespec='minutes')[:16]
    candidates = []
    for task in tasks:
        report = actual.get(task['id'], {})
        box = report.get('execution_box') or allocations.get(task['id']) or task.get('required_box')
        if box in valid and running(report, clock):
            candidates.append((task, report, box))
    candidates.sort(key=lambda item: fleet_order(item[0]['stage']))
    candidates.sort(key=lambda item: (item[1]['actual_start'], item[1].get('stamp') or ''), reverse=True)
    for task, report, box in candidates:
        fleet = task['fleet']
        latest = positions.get(fleet)
        if latest:
            if latest['box']:
                continue
            departed = office_datetime(latest['stamp'])
            recorded_after_exit = (latest.get('author') == AUTO_EXIT and report.get('stamp')
                                   and office_datetime(report['stamp']) >= departed)
            if not recorded_after_exit and not after_record_time(report['actual_start'], departed.isoformat()[:16]):
                continue
        positions[fleet] = dict(fleet=fleet, box=box, inferred=True, activity=task['id'])
    return positions


def planned_box_visits(plan):
    """Build non-overlapping planned visits for each fleet in each box."""
    rows_by_fleet = defaultdict(list)
    for row in (plan or {}).get('rows', []):
        if row.get('box') and row.get('start') and row.get('end') and not row.get('forecast_fixed'):
            rows_by_fleet[row['box'], row['fleet']].append(row)

    stays_by_fleet = defaultdict(list)
    for stay in (plan or {}).get('stays', []):
        stays_by_fleet[stay['box'], stay['fleet']].append(stay)

    by_box = defaultdict(list)
    for (box, fleet), rows in rows_by_fleet.items():
        rows.sort(key=lambda row: (office_datetime(row['start']), row['id']))
        intervals = []
        for stay in stays_by_fleet[box, fleet]:
            start, end = office_datetime(stay['start']), office_datetime(stay['end'])
            first = next((r for r in rows if office_datetime(r['start']) < end
                          and start < office_datetime(r['end'])), rows[0])
            intervals.append(Reservation(fleet, first['id'], start, end))
        for row in rows:
            for slot in row.get('slots') or [row]:
                intervals.append(Reservation(fleet, row['id'], office_datetime(slot['start']),
                                             office_datetime(slot['end'])))

        merged = []
        for item in sorted(intervals, key=lambda visit: (visit.start, visit.planned_id)):
            if item.start >= item.end:
                continue
            if merged and item.start <= merged[-1].end:
                last = merged[-1]
                if item.end > last.end:
                    merged[-1] = Reservation(fleet, last.planned_id, last.start, item.end)
            else:
                merged.append(item)
        by_box[box].extend(merged)
    return by_box


def baseline_release_references(plan, positions, stamp, *, visits=None):
    """Provide the planned end of the visit corresponding to current occupancy."""
    references = {}
    for box, reservations in (planned_box_visits(plan) if visits is None else visits).items():
        for visit in reservations:
            actual = positions.get(visit.fleet)
            if not actual or actual['box'] != box or visit.start > stamp:
                continue
            entered = office_datetime(actual['stamp'])
            if stamp < visit.end or visit.start <= entered < visit.end:
                # The active visit, if any, must end after a matching past visit.
                references[visit.fleet] = max(references.get(visit.fleet, visit.end), visit.end)
    return {fleet: end.isoformat() for fleet, end in references.items()}


def project_box_entries(plan, boxes, positions, stamp, *, displayed=None, visits=None):
    """Return upcoming arrivals and capacity warnings based on current occupancy."""
    by_box = planned_box_visits(plan) if visits is None else visits
    suggested = defaultdict(set)
    for fleet, position in (displayed or {}).items():
        if position.get('inferred'):
            suggested[position['box']].add(fleet)
    occupied = defaultdict(set)
    for fleet, actual in positions.items():
        box = actual.get('box')
        if not box:
            continue
        occupied[box].add(fleet)

    next_entries, risks = {}, []
    for box in boxes:
        box_id = box['id']
        actual = occupied[box_id]
        events = []
        for item in by_box.get(box_id, ()):
            if item.end > stamp:
                events.append((max(item.start, stamp), True, item))
                events.append((item.end, False, item))
        active = set()
        events.sort(key=lambda event: event[0])
        for instant, event_group in groupby(events, key=lambda event: event[0]):
            arrivals = []
            for _, incoming, visit in event_group:
                if incoming:
                    arrivals.append(visit)
                else:
                    active.discard(visit.fleet)
            active.update(visit.fleet for visit in arrivals)
            candidates = [dict(box=box_id, planned_id=visit.planned_id, planned_fleet=visit.fleet,
                               planned_start=visit.start.isoformat())
                          for visit in sorted(arrivals, key=lambda visit: (visit.start, visit.planned_id))
                          if visit.fleet not in actual and visit.fleet not in suggested[box_id]]
            if not candidates:
                continue
            if box_id not in next_entries:
                next_entries[box_id] = candidates[0]
            date = instant.astimezone(OFFICE_TZ).date().isoformat()
            effective = resource_on(box, date)
            if effective is None:
                continue

            occupants = actual - active
            if occupants and len(active) + len(occupants) > effective['capacity']:
                blocking = [dict(fleet=fleet) for fleet in sorted(occupants)]
                risks.extend(dict(candidate, kind='unconfirmed', blocking=blocking) for candidate in candidates)
    return next_entries, sorted(risks, key=lambda risk: (risk['planned_start'], risk['box'], risk['planned_id']))


def is_released(item, reports, clock):
    """Predecessoras cumpridas: a atividade já pode começar. Vale para a fila e para a entrada automática."""
    return not blockers(item, reports, clock, clock)


def _plan_rows(plan):
    return {row['id']: row for row in (plan or {}).get('rows', [])}


def _technical_activity(task, planned):
    # Older partial records can lack technical fields entirely. An explicit
    # empty list in the current catalogue means the activity is independent.
    return task if 'deps' in task else planned or task


def _next_activity(items, rows, reports, clock):
    """Próxima atividade da frota: a primeira em aberto e liberada, pelo início planejado e pela ordem da etapa.

    Devolve (atividade, liberada). Sem nenhuma liberada, devolve a primeira em aberto, marcada como não liberada,
    para que a tela diga a que a frota espera. Sem atividade em aberto, devolve (None, False).
    """
    pending = [task for task in items if not completed(reports.get(task['id'], {}), clock)]
    if not pending:
        return None, False
    def order(task):
        row=rows.get(task['id'], {})
        return (not bool(applicable(_technical_activity(task,row),reports.get(task['id'],{}),clock)),
                row.get('start') or '9999', fleet_order(task['stage']), task['id'])
    free = [task for task in pending if is_released(_technical_activity(task,rows.get(task['id'])), reports, clock)]
    if free:
        return min(free, key=order), True
    return min(pending, key=order), False


def _mapped_tasks(tasks, box):
    """Atividades de uma frota que dependem de um box como o registrado."""
    return [task for task in tasks if task.get('resource') and box_handles(box, task)]


def _stays(tasks, actual, positions, boxes, *, concluded=None, observed=None, plan=None):
    """Frotas registradas num box cujas atividades para esse box já foram concluídas.

    Uma frota sai do box quando nenhuma atividade dela para esse box está em andamento e:
    * no box do tipo Principal, a frota fica durante todas as etapas, então todas precisam estar concluídas;
    * nos demais, a conclusão de uma etapa já encerra a visita, e a próxima entrada é registrada ou sugerida
      quando a etapa seguinte começar.
    Com `concluded` (a atividade que acabou de ser concluída), só vale a frota dessa atividade e a regra acima.
    Sem ele, são verificadas conclusões agendadas para esta entrada e visitas antigas já encerradas.
    Se a próxima atividade da frota, já liberada, é para este mesmo box, a visita continua: a frota não sai para voltar.
    """
    clock = (observed or datetime.now(OFFICE_TZ)).astimezone(OFFICE_TZ).isoformat(timespec='minutes')[:16]
    by_box = {box['id']: box for box in boxes}
    by_fleet = defaultdict(list)
    for task in tasks:
        by_fleet[task['fleet']].append(task)
    rows = _plan_rows(plan)
    result = []
    for fleet, position in sorted(positions.items()):
        box = by_box.get(position.get('box'))
        if not box:
            continue
        mapped = _mapped_tasks(by_fleet[fleet], box)
        reports = {task['id']: actual.get(task['id'], {}) for task in mapped}
        done = [key for key, report in reports.items() if completed(report, clock)]
        pending = len(done) != len(mapped)
        if not done or any(running(report, clock) for report in reports.values()):
            continue
        if box['kind'] == 'Principal' and pending:
            continue
        upcoming, released = _next_activity(by_fleet[fleet], rows, actual, clock)
        continues = bool(upcoming and released and box_handles(box, upcoming))
        entered = office_datetime(position['stamp'])
        matched = []
        for key in done:
            report = reports[key]
            if concluded is not None and key != concluded:
                continue
            if 'completion_location_id' in report:
                if report['completion_location_id'] is not None and report['completion_location_id'] == position.get('id'):
                    matched.append(key)
            elif (concluded is not None or not pending) and office_datetime(report['actual_end']) >= entered:
                # Para registros sem vínculo de visita, o horário real precisa cobrir a entrada.
                if not report.get('stamp') or office_datetime(report['stamp']) >= entered:
                    matched.append(key)
        if matched:
            last = max(matched, key=lambda key: (reports[key]['actual_end'], key))
            result.append(dict(fleet=fleet, box=box['id'], activity=last, finished_at=reports[last]['actual_end'],
                               continues=continues))
    return result


def finished_stays(tasks, actual, positions, boxes, **options):
    """Visitas encerradas (ver `_stays`): as frotas que de fato saem do box."""
    return [{key: value for key, value in item.items() if key != 'continues'}
            for item in _stays(tasks, actual, positions, boxes, **options) if not item['continues']]


def pending_exits(tasks, actual, positions, boxes, *, observed=None, plan=None, grace_hours=4):
    """Frotas com a visita encerrada que continuam registradas no box: aguardam a retirada física (regra R1 da 12.6).

    A conclusão nunca move a frota; a saída é sempre um movimento registrado por uma pessoa. Esta lista só torna a
    pendência visível: `waiting_hours` conta desde o fim real da última atividade da visita e `overdue` indica que o
    prazo de retirada (`grace_hours`, em horas corridas) passou. Ordenada da espera mais longa para a mais curta.
    """
    clock = (observed or datetime.now(OFFICE_TZ)).astimezone(OFFICE_TZ)
    stamp = clock.isoformat(timespec='minutes')[:16]
    found = finished_stays(tasks, actual, positions, boxes, observed=clock, plan=plan)
    listed = {item['fleet'] for item in found}
    by_fleet = defaultdict(list)
    for task in tasks:
        by_fleet[task['fleet']].append(task)
    known = {box['id'] for box in boxes}
    # Frota com todas as etapas encerradas ainda registrada em qualquer box (mesmo um box sem etapa mapeada) também aguarda retirada.
    for fleet, position in sorted(positions.items()):
        if fleet in listed or position.get('box') not in known or not by_fleet.get(fleet):
            continue
        reports = [actual.get(task['id'], {}) for task in by_fleet[fleet]]
        if not all(completed(report, stamp) for report in reports):
            continue
        ends = [report['actual_end'] for report in reports if report.get('actual_end')]
        last = max(ends, key=office_datetime) if ends else ''
        if last and office_datetime(last) < office_datetime(position['stamp']):
            continue        # entrou depois de tudo concluído: movimento de uma pessoa, não pendência
        key = next((task['id'] for task in by_fleet[fleet] if actual.get(task['id'], {}).get('actual_end') == last), '')
        found.append({'fleet': fleet, 'box': position['box'], 'activity': key, 'finished_at': last})
    result = []
    for item in found:
        finished = office_datetime(item['finished_at']) if item.get('finished_at') else None
        waiting = max(0.0, (clock - finished).total_seconds() / 3600) if finished else 0.0
        result.append({'fleet': item['fleet'], 'box': item['box'], 'activity': item.get('activity', ''),
                       'finished_at': item.get('finished_at', ''), 'waiting_hours': round(waiting, 1),
                       'overdue': waiting >= grace_hours})
    return sorted(result, key=lambda row: (-row['waiting_hours'], row['fleet']))


def continued_stays(tasks, actual, positions, boxes, **options):
    """Frotas que concluíram a atividade e seguem no mesmo box, na mesma visita, com a próxima já liberada."""
    return [{key: value for key, value in item.items() if key != 'continues'}
            for item in _stays(tasks, actual, positions, boxes, **options) if item['continues']]


def next_stages(tasks, plan, actual, positions, observed=None):
    """Próxima atividade de cada frota que está entre etapas e fora de qualquer box.

    Entre etapas é a frota que já concluiu alguma atividade, não tem nenhuma em andamento e ainda tem
    atividade em aberto. A próxima é a primeira em aberto e liberada pelo cadastro (predecessoras cumpridas;
    depois início planejado e ordem da etapa), com o box reservado no plano ou o box exigido pela atividade.
    Uma frota cuja próxima atividade ainda espera predecessora não entra: fica fora do box até ser liberada.
    Uma frota que um usuário registrou fora do box depois da última conclusão fica de fora: a saída foi decisão dele.
    A lista sai na ordem em que as frotas devem ocupar as vagas: primeiro a que tem a próxima atividade mais cedo.
    """
    clock = (observed or datetime.now(OFFICE_TZ)).astimezone(OFFICE_TZ).isoformat(timespec='minutes')[:16]
    rows = _plan_rows(plan)
    by_fleet = defaultdict(list)
    for task in tasks:
        by_fleet[task['fleet']].append(task)
    result = []
    for fleet, items in by_fleet.items():
        position = positions.get(fleet)
        if position and position.get('box'):
            continue
        reports = {task['id']: actual.get(task['id'], {}) for task in items}
        done = [report for report in reports.values() if completed(report, clock)]
        if not done or any(running(report, clock) for report in reports.values()):
            continue
        if position and position.get('author') not in (AUTO_EXIT, AUTO_ENTRY):
            concluded = max(office_datetime(value) for report in done
                            for value in (report['actual_end'], report.get('stamp')) if value)
            if office_datetime(position['stamp']) >= concluded:
                continue
        task, released = _next_activity(items, rows, actual, clock)
        if not task or not released:
            continue
        row = rows.get(task['id'], {})
        if (plan or {}).get('independent_agenda') and (not row.get('start') or row['start'][:16] > clock):
            continue
        box = row.get('box') or task.get('required_box')
        if box:
            result.append(dict(fleet=fleet, activity=task['id'], box=box,
                               planned_start=rows.get(task['id'], {}).get('start') or '',
                               released_at=_released_at(_technical_activity(task,row), actual, clock)))
    result.sort(key=lambda item: (item['released_at'] or item['planned_start'] or '9999', fleet_order(item['fleet']), item['fleet']))
    return result


def box_admission(tasks, plan, actual, positions, occupancy, boxes, observed):
    """Fila das entradas automáticas e vagas reais, no mesmo instante operacional."""
    today=observed.astimezone(OFFICE_TZ).date().isoformat()
    active={box['id']:effective for box in boxes if (effective:=resource_on(box,today))}
    counts=defaultdict(int)
    for position in occupancy.values():
        from physical_registry import boxes as claimed_boxes
        for ident in claimed_boxes(position):
            counts[ident]+=1
    state={ident:dict(free=max(0,box['capacity']-counts[ident]),used=counts[ident],capacity=box['capacity'],automatic=[])
           for ident,box in active.items()}
    classes={task['fleet']:task['class'] for task in reversed(tasks)}
    for entry in next_stages(tasks,plan,actual,positions,observed):
        fleet,ident=entry['fleet'],entry['box']
        box=active.get(ident)
        if box and (not box['classes'] or classes[fleet] in box['classes']):
            queue=state[ident]
            queue['automatic'].append({**entry,'can_enter':len(queue['automatic'])<queue['free']})
    for queue in state.values():
        queue['manual_free']=max(0,queue['free']-len(queue['automatic']))
    return state


def operational_admission(admission, pressure, tasks, boxes):
    """Unified FIFO order of released candidates; inferred positions reserve capacity, not physical occupancy."""
    classes={task['fleet']:task.get('class') for task in tasks}
    definitions={box['id']:box for box in boxes}
    for ident, state in admission.items():
        allowed=definitions[ident].get('classes') or []
        candidates={e['fleet']:{**e,'planned_id':e['activity']} for e in state['automatic']}
        for entry in pressure.get(ident,{}).get('waiting',[]):
            if entry.get('awaiting_entry'):
                continue   # já ocupa a vaga pela posição sugerida; falta só confirmar a entrada física
            candidates[entry['fleet']]={**candidates.get(entry['fleet'],{}),**entry}
        eligible=[e for e in candidates.values() if not allowed or classes.get(e['fleet']) in allowed]
        eligible.sort(key=lambda e:(-e.get('priority',0),office_datetime(e['released_at'] or e['planned_start']) if e.get('released_at') or e.get('planned_start') else datetime.max.replace(tzinfo=OFFICE_TZ),fleet_order(e['fleet']),e['fleet']))
        state['operational']=[{**entry,'rank':i+1,'can_enter':i<state['free']} for i,entry in enumerate(eligible)]
    return admission


def reserved_stays(tasks, plan, actual, positions, boxes, observed=None):
    """Frotas que o box Principal segura entre etapas, com até onde vale a reserva e para onde a frota vai depois.

    O Principal retém a frota até concluir todas as etapas dele. Enquanto isso, se a próxima atividade da frota é
    de outro box, o Principal fica ocupado sem atividade nele: a tela mostra a reserva e oferece mover a frota.
    """
    clock = (observed or datetime.now(OFFICE_TZ)).astimezone(OFFICE_TZ).isoformat(timespec='minutes')[:16]
    by_box = {box['id']: box for box in boxes}
    rows = _plan_rows(plan)
    by_fleet = defaultdict(list)
    for task in tasks:
        by_fleet[task['fleet']].append(task)
    result = []
    for fleet, position in sorted(positions.items()):
        box = by_box.get(position.get('box'))
        if not box or box['kind'] != 'Principal' or position.get('inferred'):
            continue
        items = by_fleet[fleet]
        mapped = _mapped_tasks(items, box)
        open_here = [task for task in mapped if not completed(actual.get(task['id'], {}), clock)]
        if not open_here or len(open_here) == len(mapped):
            continue
        if any(running(actual.get(task['id'], {}), clock) for task in items):
            continue
        upcoming, released = _next_activity(items, rows, actual, clock)
        if not upcoming or box_handles(box, upcoming):
            continue
        last = max(open_here, key=lambda task: (rows.get(task['id'], {}).get('start') or '9999',
                                                fleet_order(task['stage']), task['id']))
        result.append(dict(fleet=fleet, box=box['id'], until=last['id'], until_stage=last['stage'],
                           next_activity=upcoming['id'], next_stage=upcoming['stage'], ready=released,
                           next_box=rows.get(upcoming['id'], {}).get('box') or upcoming.get('required_box') or ''))
    return result


def _released_at(row, reports, clock=None):
    """Quando a última predecessora liberou a etapa (primeiro início aceito na sucessora). Vazio sem predecessoras."""
    moments = []
    grant=reports.get(row['id'],{}).get('precedence_exception') or {}
    accepted=applicable(row,reports.get(row['id'],{}),clock or '9999-12-31T23:59')
    for dep in row.get('deps', []):
        if dep in accepted:
            moments.append(office_naive(grant['at']))
            continue
        limit = dependency_limit(row, dep, reports.get(dep, {}))
        if limit:
            moments.append(office_naive(limit[2]))
    return max(moments).isoformat(timespec='minutes') if moments else ''


def _queue_entries(plan, tasks, actual, positions, stamp):
    """Fila de entrada de cada box, completa e na ordem de prioridade. `entry_queue` devolve só o começo dela.

    Cada frota aparece em uma única fila: a do box da sua próxima atividade, que é a primeira liberada pelo início
    planejado (ou, sem nenhuma liberada, a primeira em aberto, marcada como não liberada). Nos demais boxes a frota
    não conta, para que os totais da fila fechem.
    """
    reports = actual or {}
    clock = stamp.astimezone(OFFICE_TZ).isoformat(timespec='minutes')[:16]
    tasks_by_id = {task['id']: task for task in tasks}
    started = {tasks_by_id[key]['fleet'] for key, report in reports.items()
               if key in tasks_by_id and (completed(report, clock) or running(report, clock))}
    pending = defaultdict(list)
    for row in (plan or {}).get('rows', []):
        if not row.get('box') or not row.get('start') or row['id'] not in tasks_by_id:
            continue
        report = reports.get(row['id'], {})
        if (running(report, clock) and not (row.get('resume_pending') and report.get('paused'))) or completed(report, clock):
            continue
        pending[row['fleet']].append(row)

    queues = defaultdict(list)
    plan_rows = {row['id']: row for row in (plan or {}).get('rows', [])}
    awaiting = set()
    for fleet, position in positions.items():
        # Etapa iniciada no box sem entrada registrada: a frota continua na fila desse box até a confirmação física.
        # A posição sugerida segue reservando a vaga (box_admission), por isso a entrada não passa de novo pela admissão.
        row = plan_rows.get(position.get('activity'))
        if not position.get('inferred') or not row or row.get('box') != position.get('box') or row['id'] not in tasks_by_id:
            continue
        report = reports.get(row['id'], {})
        if not running(report, clock):
            continue
        awaiting.add(fleet)
        queues[row['box']].append(dict(fleet=fleet, planned_id=row['id'], planned_start=row['start'] or report['actual_start'],
                                       late=bool(row.get('start')) and office_datetime(row['start']) <= stamp, ready=True,
                                       in_box='', released_at=report['actual_start'], exceptional=False,
                                       early=False, awaiting_entry=True))
    for fleet, rows in pending.items():
        if fleet in awaiting:
            continue      # cada frota aparece numa fila só: a do box em que a etapa já começou
        technical = {row['id']:_technical_activity(tasks_by_id[row['id']],row) for row in rows}
        exceptions = {key for key,task in technical.items() if applicable(task,reports.get(key,{}),clock)}
        released = [row for row in rows if is_released(technical[row['id']], reports, clock)]
        row = min(released or rows, key=lambda item: (item['id'] not in exceptions,item['start'], item['id']))
        box = row['box']
        if positions.get(fleet, {}).get('box') == box:
            continue
        exceptional=row['id'] in exceptions
        current_box=positions.get(fleet,{}).get('box')
        if exceptional and current_box and current_box!=box and any(r.get('fleet')==fleet and r.get('box')==current_box and running(reports.get(r['id'],{}),clock) and not reports.get(r['id'],{}).get('paused') for r in (plan or {}).get('rows',[])):
            continue
        free = bool(released)
        late = office_datetime(row['start']) <= stamp
        # `early`: a frota já começou a reforma e a etapa está liberada antes do início planejado (ex.: a lavagem antecipou).
        queues[box].append(dict(fleet=fleet, planned_id=row['id'], planned_start=row['start'],
                                late=late, ready=free, in_box=positions.get(fleet, {}).get('box') or '',
                                released_at=_released_at(technical[row['id']], reports,clock) if free else '',
                                exceptional=bool(free and exceptional),
                                **({'resume_pending':True} if row.get('resume_pending') else {}),
                                early=bool(not (plan or {}).get('independent_agenda') and free and not late and (fleet in started or exceptional))))
    for box, entries in queues.items():
        entries.sort(key=lambda item: (not item['ready'], not item.get('awaiting_entry'), item['released_at'] or item['planned_start'], fleet_order(item['fleet'])))
    return queues


def entry_queue(plan, tasks, actual, positions, stamp, *, limit=8):
    """Fila de entrada de cada box (completa quando limit=None): frotas com atividade planejada para o box que ainda não estão nele.

    As liberadas vêm primeiro, por maior espera desde a liberação ou início planejado.
    As bloqueadas ficam por último e não integram a fila real. Atividades concluídas ou em andamento não entram, porque a frota já
    foi atendida ou aparece no box como entrada sugerida. Cada entrada informa se está liberada (`ready`), desde
    quando (`released_at`, quando há predecessoras) e se foi liberada antes do início planejado (`early`).
    """
    return {box: entries[:limit] for box, entries in _queue_entries(plan, tasks, actual, positions, stamp).items()}


def box_pressure(plan, tasks, actual, positions, boxes, stamp, *, entries=None):
    """Frotas liberadas esperando cada box, com as horas que ficam paradas atrás delas.

    Entra quem já pode entrar (predecessoras cumpridas) e está atrasada ou foi liberada antes do planejado. Quem ainda
    espera predecessora não pesa na fila do box. As horas são o que falta fazer na frota inteira: sem o box, as etapas
    seguintes também não andam. Os limites de fila alta ficam na tela, porque dependem das metas do cliente.
    """
    entries = _queue_entries(plan, tasks, actual, positions, stamp) if entries is None else entries
    reports = actual or {}
    clock = stamp.astimezone(OFFICE_TZ).isoformat(timespec='minutes')[:16]
    remaining = defaultdict(float)
    for task in tasks:
        report = reports.get(task['id'], {})
        if completed(report, clock):
            continue
        done = min(100.0, max(0.0, float(report.get('pct') or 0)))
        remaining[task['fleet']] += float(task.get('backlog') or 0) * (100 - done) / 100
    occupants = defaultdict(list)
    for fleet, position in positions.items():
        if position.get('box'):
            occupants[position['box']].append(fleet)
    today = stamp.astimezone(OFFICE_TZ).date().isoformat()
    result = {}
    for box in boxes:
        waiting = [dict(fleet=item['fleet'], planned_id=item['planned_id'], planned_start=item['planned_start'],
                        released_at=item['released_at'], late=item['late'], early=item['early'], in_box=item['in_box'], exceptional=item.get('exceptional',False),
                        hours=round(remaining[item['fleet']], 1), **({'awaiting_entry': True} if item.get('awaiting_entry') else {}))
                   for item in entries.get(box['id'], []) if item['ready'] and (item['late'] or item['early'] or item.get('awaiting_entry'))]
        if not waiting:
            continue
        effective = resource_on(box, today)
        result[box['id']] = dict(capacity=int(effective.get('capacity') or 0) if effective else 0,
                                 occupants=sorted(occupants[box['id']]), waiting=waiting)
    return result
