"""Simulate a change inside the caller's SQLite savepoint."""
import hashlib
import json

import agenda_optimizer
import agenda_storage
import live_agenda
import motor
import operational_agenda as agenda
import routine_maintenance as routine
from agenda_lifecycle import deferred


def changed(before, after):
    return {key: [before[key], after.get(key, '')] for key in ('actual_start', 'actual_end')
            if before.get(key) and before[key] != after.get(key, '')}


def view(store, db, config, observed, allows):
    effective = live_agenda.project(store, db, config, observed)
    state = agenda.get(effective)
    bookings = {}
    for fleet, entry in state['entries'].items():
        if not allows(fleet):
            continue
        for r in entry.get('rows', []):
            bookings[r['id']] = [fleet, r['start'], r['end'], r['box'], sorted(r['people']),
                                 [(s['start'], s['end']) for s in r['slots']]]
    for order in routine.effective_orders(db, effective, observed):
        fleet = order['fleet']
        if not allows(fleet):
            continue
        for index, stage in enumerate(order['stages']):
            if stage['status'] not in routine.OPEN or stage.get('dependency_hold') or stage.get('operational_hold'):
                continue
            slots = stage.get('operational_slots', stage.get('planned_slots') or [stage])
            bookings[f"{order['id']}|{index+1}"] = [fleet, slots[0]['start'], slots[-1]['end'], stage['box'],
                                                   sorted(stage['people']), [(w['start'], w['end']) for w in slots]]
    return bookings


def reconcile(store, db, config, fleet, key, record, observed):
    state = agenda.get(config)
    entry = state['entries'].get(fleet)
    if not state['enabled'] or not entry:
        return 'Sem reserva operacional para esta frota.'
    base, _ = store.baselines(db)
    refs = {r['id']: r for r in (base or {}).get('plan', {}).get('rows', [])}
    actual = store.actual(db)
    def pending(message):
        entry['date_review_pending'] = message
        agenda_storage.write_settings(db, (json.dumps(config, ensure_ascii=False),))
        return message

    incompatible = False
    for row in entry['rows']:
        task = refs.get(row['id'], {})
        if key not in task.get('deps', []):
            continue
        limit = motor.dependency_limit(task, key, record)
        start = actual.get(row['id'], {}).get('actual_start') or row['start']
        if limit and motor.after_record_time(limit[2], start):
            if actual.get(row['id'], {}).get('actual_start'):
                return pending('Sucessora já iniciada. PCM deve revisar a divergência histórica.')
            incompatible = True
    if not incompatible:
        if entry.pop('date_review_pending',None):
            agenda_storage.write_settings(db, (json.dumps(config, ensure_ascii=False),))
        return ''
    if entry.get('pinned'):
        return pending('Reserva fixa incompatível. PCM deve revisar a janela.')
    try:
        new = agenda_optimizer.compact(store, db, config, fleet, str(observed.date()), observed,
            agenda.plan(config, exclude=fleet), residual=True, allow_current=True,
            excluded=deferred(state, fleet).get('ids', []))
        agenda.validate(store, db, config, new, observed, live=True)
    except ValueError as error:
        return pending('Sem janela validada. Revisar saldo: ' + str(error))
    state['entries'][fleet] = {**entry, **new}
    state['entries'][fleet].pop('date_review_pending',None)
    agenda_storage.write_settings(db, (json.dumps(config, ensure_ascii=False),))
    return ''


def preview(before, after, dates, reason, revision, version, key, fleet=None):
    differences = []
    for ident in sorted(before.keys() | after.keys()):
        old, new = before.get(ident), after.get(ident)
        if old != new:
            differences.append(dict(id=ident, before=old, after=new))
    result = dict(dates=dates, reservations=differences, issue=reason, revision=revision, version=version, id=key)
    def release(windows):
        return max((w[2] for w in windows.values() if w[0]==fleet),default='')
    result['release_changed'] = release(before) != release(after) or 'actual_end' in dates
    result['token'] = hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()
    return result
