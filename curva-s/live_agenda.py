"""Read-only rolling operational agenda.

The stored booking is the user's reference; the effective projection is recalculated
from current work reports. Neither the approved plan nor actual records are written.
Only affected, unstarted reform bookings can be moved automatically. Explicit routine
orders and pinned reservations remain commitments and can require manual review.
"""
from datetime import timedelta
import copy

import work_periods
from agenda_lifecycle import deferred
import routine_maintenance as routine
from box_release import OFFICE_TZ, completed, running


def _stamp(value):
    return routine.local(value)


def _minutes(slots, cutoff):
    return sum(max(0, (_stamp(s['end']) - max(cutoff, _stamp(s['start']))).total_seconds() / 60)
               for s in slots)


def _history(entry, cutoff):
    rows = []
    for r in entry.get('rows', []):
        slots = [s for s in r.get('slots', []) if _stamp(s['end']) <= cutoff]
        if slots:
            rows.append({**r, 'start': slots[0]['start'], 'end': slots[-1]['end'], 'slots': slots,
                         'historical': True})
    return rows


def _merged(old, new, cutoff):
    return {**old, **new, 'initial_start': old.get('initial_start', old.get('start', new['start'])),
            'initial_end': old.get('initial_end', old.get('end', new['end'])),
            'history_rows': _history(old, cutoff), 'projected': True, 'rolling': True, 'unresolved': False,
            'resource_warning': ''}


def project(store, db, config, observed, approved=None):
    """Return an effective config for reads and server-side reservation validation.

    No-op for legacy mode. Recalculate at calendar-step boundaries, not every second.
    A failed proposal keeps its original booking visible, marked as unresolved, and
    does not claim that the resources are actually available.
    """
    import operational_agenda as agenda
    import agenda_optimizer

    raw = agenda.get(config)
    if not raw['enabled']:
        return config
    if approved is None:
        approved = routine.get_plan(store, db)
    if not approved or not approved.get('rows'):
        return config
    actual = store.actual(db)
    clock = observed.astimezone(OFFICE_TZ).replace(tzinfo=None)
    step = max(1, int(config['calendar'].get('step', 30)))
    cutoff = clock.replace(second=0, microsecond=0) - timedelta(minutes=clock.minute % step)
    at = cutoff.replace(tzinfo=OFFICE_TZ)
    stamp = clock.isoformat(timespec='minutes')
    base_rows = approved['rows']
    source = {r['id']: r for r in base_rows}
    active = {}
    started = set()
    for key, report in actual.items():
        row = source.get(key)
        if not row:
            continue
        if row['id'] in deferred(raw,row['fleet']).get('ids',[]):
            continue
        if running(report, stamp):
            active.setdefault(row['fleet'], []).append((row, report))
            started.add(row['fleet'])
        elif completed(report, stamp):
            started.add(row['fleet'])
    work = {**config, agenda.KEY: copy.deepcopy(raw)}
    state = agenda.get(work)
    entries = state['entries']
    positions = routine.current_positions(store, db, config, agenda.execution_plan(config, approved), observed)
    # A confirmed stay is independent of productive slots. Unknown release dates are
    # conservative holds for validation only (never displayed as a predicted date).
    state['unknown_holds'] = []
    state['live_issues'] = []
    state['live_conflicts'] = []
    pending = set()
    for fleet, active_rows in active.items():
        old = entries.get(fleet, {})
        allocated = {r['id']: r for r in old.get('rows', [])}
        for row, report in active_rows:
            r = allocated.get(row['id'])
            try:
                from maintenance_balance import remaining_hours
                remaining = remaining_hours(row['duration'], report) * 60
            except (KeyError, TypeError, ValueError):
                remaining = 0
            future = _minutes((r or {}).get('slots', []), cutoff)
            if old.get('resume_booked') and report.get('paused') and not report.get('block') and r and _stamp(r['end'])>cutoff:
                continue
            if (not r or _stamp(r['end']) <= cutoff or remaining > future + 0.1
                    or (report.get('remaining_hours') is not None and abs(remaining-future)>0.1)
                    or report.get('paused') or report.get('block')):
                pending.add(fleet)
                break
    # Early conclusions release future productive slots but do not assert physical exit.
    for fleet, entry in entries.items():
        original = entry['rows']
        closed = {r['id'] for r in original if completed(actual.get(r['id'], {}), stamp)}
        if closed:
            entry['history_rows'] = _history(entry, cutoff)
            entry['rows'] = [r for r in original if r['id'] not in closed]
            entry['stays'] = [s for s in entry['stays'] if any(r['box'] == s['box'] and
                              r['start'] < s['end'] and r['end'] > s['start'] for r in entry['rows'])]
            if entry['rows']:
                entry['start'] = min(r['start'] for r in entry['rows'])
                entry['end'] = max(r['end'] for r in entry['rows'])
    # Reserve unknown physical occupancy for active impediments or no remaining visit.
    def hold(fleet, box):
        if box and not any(h['fleet'] == fleet for h in state['unknown_holds']):
            state['unknown_holds'].append(dict(fleet=fleet, box=box,
                start=cutoff.isoformat(), end='9999-12-30T23:59:00', unknown_release=True))

    def issue(fleet, message, *, unresolved=False):
        state['live_issues'].append({'fleet': fleet, 'reason': str(message)})
        if fleet in entries:
            entries[fleet]['resource_warning'] = str(message)
            if unresolved:
                entries[fleet]['unresolved'] = True

    for fleet, p in positions.items():
        box = p.get('box')
        if not box:
            continue
        old = entries.get(fleet, {})
        open_stay = any(s['box'] == box and _stamp(s['end']) > cutoff for s in old.get('stays', []))
        blocked = any(a.get('block') or (a.get('paused') and not old.get('resume_booked')) for _, a in active.get(fleet, []))
        if blocked or deferred(state,fleet).get('full') or (not open_stay and fleet not in pending):
            hold(fleet, box)
            if blocked or not old.get('rows'):
                issue(fleet, 'Box ocupado, liberação física sem previsão confirmada.')
    routine_changed = any(s.get('rolling') or s.get('operational_hold') for o in routine.effective_orders(db,config,observed) for s in o['stages'])
    if not pending and not routine_changed and not state['unknown_holds']:
        return work

    # Prioritize actual work. Retain pinned and already-started reservations; temporarily
    # lift unstarted reservations and reinsert unchanged unless capacity now conflicts.
    movable = {f: e for f, e in entries.items() if f not in started and not e.get('pinned') and e.get('rows')
               and _stamp(e['end']) > cutoff}
    for f in movable:
        entries.pop(f)
    for fleet in sorted(pending, key=lambda f: (min(a['actual_start'] for _, a in active[f]), f)):
        old = entries.get(fleet, {})
        physical = positions.get(fleet, {}).get('box')
        if any(a.get('paused') or a.get('block') for _, a in active[fleet]):
            hold(fleet, physical)
            issue(fleet, 'Atividade pausada ou impedida; técnico não é reservado automaticamente. Revisar saldo após liberação.', unresolved=True)
            continue
        try:
            e = agenda_optimizer.compact(store, db, work, fleet, str(cutoff.date()), at,
                                          agenda.plan(work, exclude=fleet), residual=True, allow_current=True, prioritize_active=True, excluded=deferred(state,fleet).get('ids',[]))
            # The physical visit must not be silently moved into another box.
            if physical and not any(r['box'] == physical for r in e['rows'] if r['id'] in {r['id'] for r, _ in active[fleet]}):
                raise ValueError('O box físico diverge do saldo calculado.')
            agenda.validate(store, db, work, e, at, live=True, prioritize_active=True)
            entries[fleet] = _merged(raw['entries'].get(fleet, old), e, cutoff)
        except (ValueError, KeyError) as exc:
            hold(fleet, physical)
            issue(fleet, 'Saldo automático não encontrado: '+str(exc), unresolved=True)
    # Keep existing appointment dates whenever possible. Only conflicting future
    # bookings are sent through the finite-capacity motor again.
    for fleet, old in sorted(movable.items(), key=lambda pair: (pair[1]['start'][:10], -state.get('priorities',{}).get(pair[0],0), pair[1]['start'], pair[0])):
        try:
            agenda.validate(store, db, work, old, at, live=True)
            entries[fleet] = old
        except ValueError:
            try:
                target = max(cutoff.date(), _stamp(old['start']).date())
                # An active physical visit may preclude today's second shift. Try the
                # following working date rather than falsely releasing the box today.
                for attempt in range(2):
                    e = agenda_optimizer.compact(store, db, work, fleet, str(target), at,
                                                  agenda.plan(work, exclude=fleet), excluded=deferred(state,fleet).get('ids',[]))
                    try:
                        agenda.validate(store, db, work, e, at, live=True)
                        break
                    except ValueError:
                        if attempt or target > cutoff.date():
                            raise
                        target += timedelta(days=1)
                        for _ in range(90):
                            if work_periods.office_open(target, config['calendar']):break
                            target += timedelta(days=1)
                        else:raise ValueError('Sem dia útil nos próximos 90 dias.')
                entries[fleet] = _merged(raw['entries'][fleet], e, cutoff)
            except (ValueError, KeyError) as exc:
                entries[fleet] = old
                issue(fleet, 'Reserva afetada pelo saldo; não há nova janela validada: '+str(exc), unresolved=True)
                state['live_conflicts'].append(fleet)
    return work


def display_queue_plan(config, approved, actual, positions, observed, effective):
    """Display-only demand reference. Admission always uses effective reservations.

    Preserve already-due operational requests when a delay moves a reservation, and
    recover legacy work between stages without turning every baseline row into a booking.
    """
    import operational_agenda as agenda
    if not agenda.get(config)['enabled'] or not approved:
        return effective
    rows = {r['id']: r for r in (effective or {}).get('rows', [])}
    baseline = {r['id']: r for r in approved.get('rows', [])}
    clock = observed.astimezone(OFFICE_TZ).isoformat(timespec='minutes')[:16]
    state = agenda.get(config)
    raw = state['entries']
    rows = {k:r for k,r in rows.items() if k not in deferred(state,r['fleet']).get('ids',[])}
    for key,r in list(rows.items()):
        if raw.get(r['fleet'],{}).get('resume_booked') and actual.get(key,{}).get('paused'):
            rows[key]={**r,'resume_pending':True}
    for entry in raw.values():
        for r in entry['rows']:
            if r['id'] not in deferred(state,r['fleet']).get('ids',[]) and r.get('start') and r['start'][:16] <= clock and not completed(actual.get(r['id'], {}), clock) and not entry.get('resume_booked'):
                rows[r['id']] = {**baseline.get(r['id'], {}), **r}
    # Only existing execution (not all unreserved future baseline assets).
    started = {r['fleet'] for key, r in baseline.items() if completed(actual.get(key, {}), clock) or running(actual.get(key, {}), clock)}
    started.update(f for f, p in positions.items() if p.get('box'))
    for r in baseline.values():
        if r['id'] in deferred(state,r['fleet']).get('ids',[]) or r['fleet'] not in started or r['fleet'] in raw or r['id'] in rows or not r.get('box'):
            continue
        if completed(actual.get(r['id'], {}), clock) or running(actual.get(r['id'], {}), clock):
            continue
        # The predecessor completion or registered arrival is a real demand anchor.
        dep_dates = [actual.get(d, {}).get('actual_end') for d in r.get('deps', [])]
        anchor = max((x for x in dep_dates if x), default=None)
        anchor = anchor or positions.get(r['fleet'], {}).get('stamp')
        if anchor:
            rows[r['id']] = {**r, 'start': _stamp(anchor).isoformat(), 'unreserved': True}
    return {**(effective or {}), 'rows': list(rows.values())}
