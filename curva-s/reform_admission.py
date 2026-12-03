"""Selected reform entry context, without changing the approved reference plan.

Physical admission and execution are separate operations. A selected stage must
be eligible in its own right; another stage of the same fleet is not a substitute.
"""
from box_release import completed, running, _released_at
from motor import after_record_time, box_handles, resource_on
from precedence_exception import blockers
import operational_agenda
import reform_execution


def physical_started(tasks, reports, reference, clock):
    """Only an elapsed start of work requiring a box consumes first admission.

    Preparation without a physical resource (including lubrication configured
    without a box) and invalid future historical starts do not establish a visit.
    """
    return {t['fleet'] for t in tasks
            if (t.get('resource') or t.get('required_box') or reference.get(t['id'], {}).get('box'))
            and reports.get(t['id'], {}).get('actual_start')
            and not after_record_time(reports[t['id']]['actual_start'], clock)}


def validate_target(tasks, fleet, payload):
    """Validate request shape before considering an exceptional admission."""
    key = payload.get('entry_activity')
    if key is None:
        if 'entry_people' in payload:
            raise ValueError('Informe a etapa correspondente aos executantes da entrada.')
        return None
    if not isinstance(key, str) or not key or not any(t['id'] == key and t['fleet'] == fleet for t in tasks):
        raise ValueError('A etapa selecionada não pertence à frota desta entrada. Atualize o apontamento.')
    if 'entry_people' in payload:
        people = payload['entry_people']
        if (not isinstance(people, list) or len(people) > 100
                or any(not isinstance(p, str) or not p.strip() for p in people)
                or len(set(people)) != len(people)):
            raise ValueError('Selecione executantes válidos, sem repetições, para a entrada da etapa.')
    return key


def selected_entry(tasks, plan, reports, occupancy, config, clock, reference, fleet, key, box, *, context=None):
    """Return (candidate, staffing row, reason) for the exact requested stage.

    This supplies the normal global queue; it does not grant a physical slot or
    a crew. Programme dates and reservations are advisory for live reform work.
    """
    task = context['tasks'].get(key) if context is not None else next((t for t in tasks if t['id'] == key), None)
    if not task or task['fleet']!=fleet:
        return None, None, 'A etapa selecionada não pertence à frota desta entrada.'
    row = {**task, **reference.get(key, {})}
    report = reports.get(key, {})
    state = operational_agenda.get(config)
    definition = next((b for b in config['resources']['boxes'] if b['id'] == box), None)
    if task.get('archived'):
        return None, None, 'A etapa está arquivada. Revise o cadastro antes da entrada.'
    if completed(report, clock):
        return None, None, 'A etapa selecionada já foi encerrada. Selecione a próxima etapa em aberto.'
    if not definition or not resource_on(definition, clock[:10]):
        return None, None, 'O box selecionado não está vigente. Revise o cadastro do box.'
    if not task.get('resource') or not box_handles(definition, task):
        return None, None, 'O box selecionado não atende ao recurso, à classe ou ao vínculo da etapa. Confira o box desta atividade.'
    if reform_execution.attendance_suspended(config, fleet, key):
        from operational_errors import AttendanceSuspended
        return None, None, AttendanceSuspended.public_message
    if report.get('block'):
        return None, None, 'A etapa tem impedimento ativo. Resolva o impedimento antes de confirmar a entrada.'
    pending = blockers(task, reports, clock, clock)
    if pending:
        own = [dep.split('|', 1)[1] for dep in pending if dep.startswith(fleet + '|')]
        detail = ' Etapa(s): ' + ', '.join(own) + '.' if own else ''
        return None, None, 'Há predecessoras pendentes para esta etapa.' + detail + ' Confira as dependências operacionais.'
    rows = context['rows'] if context is not None else {r['id']: r for r in (plan or {}).get('rows', [])}
    scheduled = rows.get(key)
    resumed = bool(report.get('paused'))
    if running(report, clock) and not resumed:
        return None, None, 'A etapa já está em andamento. Confira a posição física e a necessidade de retomar o atendimento.'
    started=context['started'] if context is not None else physical_started(tasks,reports,reference,clock)
    first = (fleet not in started
             and not occupancy.get(fleet, {}).get('box'))
    scheduled_start = (scheduled or {}).get('start') or row.get('start') or clock
    late = not after_record_time(scheduled_start, clock)
    booking = state.get('entries', {}).get(fleet, {})
    has_booking = any(r['id'] == key for r in booking.get('rows', []))
    live_row = {**row, **(scheduled or {}), 'box': box, 'live_reform': True,
                **({'resume_pending': True} if resumed else {})}
    return dict(fleet=fleet, planned_id=key, planned_start=scheduled_start,
                released_at=_released_at(task, reports, clock), late=late, early=not late,
                direct_first_entry=bool(first and not has_booking), live_reform=True,
                eligibility_only=bool(not resumed and (not has_booking or not late)),
                schedule_advisory=reform_execution.schedule_advisory(config,fleet,key,clock,box=box),
                **({'resume_pending': True} if resumed else {})), live_row, ''


def missing_reason(tasks, plan, reports, occupancy, config, clock, reference, fleet, box):
    """Explain an absent generic queue entry using only the requested fleet."""
    definition = next((b for b in config['resources']['boxes'] if b['id'] == box), None)
    candidates = [t for t in tasks if t['fleet'] == fleet and not t.get('archived')
                  and t.get('resource') and definition and box_handles(definition, t)
                  and not completed(reports.get(t['id'], {}), clock)]
    if not candidates:
        return 'Não há etapa em aberto desta frota compatível com o box. Confira o recurso e o vínculo das atividades.'
    reasons = []
    for task in candidates:
        candidate, _, why = selected_entry(tasks, plan, reports, occupancy, config, clock, reference, fleet, task['id'], box)
        if candidate:
            return 'Outra etapa da frota está selecionada para entrada. Abra o apontamento da etapa desejada e confirme a entrada por ele.'
        reasons.append(why)
    return reasons[0]
