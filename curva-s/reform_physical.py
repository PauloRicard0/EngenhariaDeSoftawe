"""Physical departure gates shared by reform commands and agenda suspension.

Execution, operational reservations and physical visits remain separate facts.
This module validates current evidence; only the calling command records movement.
"""
from datetime import datetime

from box_release import OFFICE_TZ, running
from operational_errors import PhysicalDecision
from planning import Conflict
import physical_registry


def departure_blockers(tasks, plan, reports, fleet, box, clock):
    """Return active physical work that must be paused before moving this vehicle.

    First-entry work may have a resource kind without a fixed/approved box. Its
    physical association is the vehicle's current presence, not an empty lookup.
    An active assignment to a different box is also unsafe to silently bypass.
    """
    allocations = {row['id']: row for row in (plan or {}).get('rows', []) if row.get('fleet') == fleet}
    activities = {**allocations, **{task['id']: task for task in tasks if task.get('fleet') == fleet}}
    blocked = []
    for key, task in activities.items():
        report = reports.get(key, {})
        if not running(report, clock) or report.get('paused'):
            continue
        assigned = report.get('execution_box') or task.get('required_box') or allocations.get(key, {}).get('box') or task.get('box')
        physical_box = assigned or (box if task.get('resource') else None)
        if not physical_box:
            continue
        blocked.append(dict(id=key, activity=task.get('activity') or 'Etapa '+str(task.get('stage', key)),
                            box=physical_box))
    return sorted(blocked, key=lambda item: item['id'])


def require_expected_position(payload, current, *, field='previous_id'):
    """An omitted or stale position token must not authorize a physical movement."""
    expected = payload.get(field)
    if (field not in payload or (expected is not None and type(expected) is not int)
            or expected != current.get('id')):
        raise Conflict('A posição desta frota mudou ou não foi conferida. Atualize e confira o box atual.')


def require_confirmation(payload, destination, origin):
    if destination and payload.get('confirmed_entry') is not True:
        raise PhysicalDecision('Confirme a entrada física no box de destino.')
    if origin and origin != destination and payload.get('confirmed_exit') is not True:
        raise PhysicalDecision('Confirme a saída física do box de origem.')


def require_departure(store, db, config, fleet, box, *, observed=None, reports=None, positions=None):
    """Reject inconsistent presence, routine ownership or unfinished live work.

    A caller pausing work atomically may pass the proposed reports, allowing all
    departure gates to run before any actual/history/reservation write occurs.
    """
    import operational_agenda
    import routine_maintenance as routine
    from physical_occupancy import combined_positions

    observed = observed or datetime.now(OFFICE_TZ)
    base, _ = store.baselines(db)
    plan = operational_agenda.execution_plan(config, base['plan'] if base else None)
    if positions is None:
        positions = combined_positions(store, db, config, plan, observed)
    physical_registry.require_consistent(positions, fleet, box)
    routine.guard_reform(db, fleet)
    current = positions.get(fleet, {})
    if not box or not current.get('box'):
        raise PhysicalDecision('Não há presença física neste box para confirmar a saída.')
    if current['box'] != box:
        raise Conflict('A posição desta frota mudou. Confira o box antes da retirada.')
    if reports is None:
        reports = store.actual(db)
    tasks = store.tasks_for_fleet(db, fleet, include_archived=True)
    clock = observed.astimezone(OFFICE_TZ).isoformat(timespec='minutes')[:16]
    blocked = departure_blockers(tasks, plan, reports, fleet, box, clock)
    if blocked:
        raise PhysicalDecision('Pause ou conclua as atividades em execução antes de retirar ou transferir a frota: '+
                               ', '.join(item['id'] for item in blocked)+'.')
    return current
