"""Read model for fleet operation, separate from reservations and baseline.

A fleet is the asset; an existing physical record identifies a visit. Reform
stages and routine orders remain in their authoritative tables. This projection
joins them for navigation without creating another status authority or rewriting
history. Final commands still revalidate their transactional domain services.
"""
from datetime import datetime
from box_release import OFFICE_TZ
from operational_integrity import state as execution_state
from reform_execution import attendance_suspended


def project_fleets(config, tasks, reports, positions, queue_records, routine_orders=(), clock=None):
    clock = clock or datetime.now(OFFICE_TZ).isoformat(timespec='minutes')[:16]
    assets = {asset['fleet']: asset for asset in config.get('equipment', [])}
    by_fleet = {}
    for task in tasks:
        if task.get('archived'):
            continue
        report = reports.get(task['id'], {})
        state = execution_state(report, clock)
        by_fleet.setdefault(task['fleet'], []).append(dict(
            mode='reform', id=task['id'], label=task.get('activity') or str(task.get('stage', '')),
            execution=state['execution'], paused=state['paused'], impeded=state['blocked'],
            productive=state['productive']))
    for order in routine_orders:
        fleet = order['fleet']
        for index, stage in enumerate(order.get('stages', [])):
            state = execution_state(stage, clock, routine=True)
            if state['execution'] in ('closed', 'cancelled') and not stage.get('exit_pending'):
                continue
            by_fleet.setdefault(fleet, []).append(dict(
                mode='routine', id=str(order['id']) + ':' + str(stage.get('stage_id', index)), order=order['id'],
                stage=index, label=stage.get('name', ''), execution=state['execution'],
                paused=state['paused'], impeded=state['blocked'], productive=state['productive']))
    agenda = config.get('operational_agenda', {})
    result = {}
    for fleet in set(assets) | set(by_fleet) | set(queue_records) | set(positions):
        asset = assets.get(fleet, {})
        if asset.get('archived'):
            continue
        services = by_fleet.get(fleet, [])
        present = positions.get(fleet, {})
        queue = queue_records.get(fleet, {})
        suspended = attendance_suspended(config, fleet)
        reservation = agenda.get('entries', {}).get(fleet, {})
        physical = ('reconciliation' if present.get('reconciliation') else 'pending_confirmation'
                    if present.get('box') and present.get('inferred') else 'inside' if present.get('box') else 'outside')
        productive = sum(service['productive'] for service in services)
        paused = sum(service['paused'] and service['execution'] == 'running' for service in services)
        pending = sum(service['execution'] == 'waiting' for service in services)
        needs_reactivation = suspended or queue.get('reactivation_required', queue.get('status') == 'suspended')
        if physical == 'reconciliation':
            next_action = 'reconcile_presence'
        elif needs_reactivation:
            next_action = 'reactivate_attendance'
        elif physical == 'pending_confirmation':
            next_action = 'confirm_entry'
        elif productive:
            next_action = 'record_progress'
        elif paused:
            next_action = 'resume_execution' if physical == 'inside' else 'confirm_return'
        elif pending and physical == 'inside':
            next_action = 'start_execution'
        elif queue.get('status') == 'waiting':
            next_action = 'review_entry'
        elif pending:
            next_action = 'request_queue'
        else:
            next_action = 'review_fleet'
        result[fleet] = dict(
            fleet=fleet,
            presence=dict(state=physical, box=present.get('box'), record_id=present.get('id'),
                          confirmed=bool(present.get('box') and not present.get('inferred') and not present.get('reconciliation'))),
            reform_attendance=dict(state='suspended' if suspended else 'active', reactivation_required=bool(needs_reactivation)),
            execution=dict(productive=productive, paused=paused, pending=pending,
                           impeded=sum(service['impeded'] for service in services)),
            demand=dict(state=queue.get('status', 'unregistered'), activity=queue.get('activity'), box=queue.get('box')),
            reservation=dict(state='review' if reservation.get('unresolved') else 'reserved' if reservation.get('rows') else 'unreserved'),
            services=services, next_action=next_action, advisory=True)
    return result
