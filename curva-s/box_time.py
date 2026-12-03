"""Comparação de permanência por box, com entradas e saídas registradas."""
from collections import defaultdict
from datetime import timedelta

from box_release import planned_box_visits
from freshness import office_naive, working_hours
from motor import window_datetimes
from work_periods import office_windows, duration_minutes


def _office_day_hours(calendar):
    if calendar.get('open_24h'):
        return 24
    return sum(duration_minutes(a,b) for a,b in calendar['shifts']) / 60


def add_working_hours(start, hours, calendar, *, max_days=400):
    """Instante em que `hours` horas de turno útil se completam a partir de `start` (inverso de working_hours)."""
    if hours is None:
        return None
    remaining = hours * 3600
    day = start.date()
    for _ in range(max_days):
        for begin, end in window_datetimes(day, office_windows(day, calendar)):
            begin = max(begin, start)
            if end <= begin:
                continue
            span = (end - begin).total_seconds()
            if remaining <= span:
                return begin + timedelta(seconds=remaining)
            remaining -= span
        day += timedelta(days=1)
    return None


def recorded_visits(movements, observed):
    """Cada mudança encerra a visita anterior, inclusive uma transferência direta."""
    active = {}
    visits = defaultdict(list)
    for movement in movements:
        fleet, box = movement['fleet'], movement['box']
        stamp = office_naive(movement['stamp'])
        if stamp > observed:
            continue
        previous = active.get(fleet)
        if previous and previous[0] == box:
            continue
        if previous:
            previous_box, entered = active.pop(fleet)
            stamp = max(entered, stamp)
            visits[fleet, previous_box].append((entered, stamp))
        if box:
            active[fleet] = (box, stamp)
    for fleet, (box, entered) in active.items():
        visits[fleet, box].append((entered, None))
    return visits, active


def box_times(fleets, plan, movements, calendar, observed, *, detail, readings=None):
    calendar = plan['calendar'] if plan else calendar
    hours_per_day = _office_day_hours(calendar)

    def days(start, end):
        return working_hours(start, end, calendar, lookback_days=None) / hours_per_day

    actual, active = readings if readings is not None else recorded_visits(movements, observed)
    visible = {(fleet, box) for fleet, (box, _) in active.items()}
    if detail:
        visible.update(actual)
    planned = defaultdict(float)
    windows = defaultdict(list)
    filtered_plan = {key: [row for row in plan.get(key, []) if row['fleet'] in fleets]
                     for key in ('rows', 'stays')} if plan else None
    for box, reservations in planned_box_visits(filtered_plan).items():
        for visit in reservations:
            key = visit.fleet, box
            if detail or key in visible:
                visible.add(key)
                planned[key] += days(office_naive(visit.start), office_naive(visit.end))
                windows[key].append((office_naive(visit.start), office_naive(visit.end)))

    results = {fleet: [] for fleet in fleets}
    for fleet, box in sorted(visible):
        key = fleet, box
        periods = actual[key]
        elapsed = [days(start, end or observed) for start, end in periods]
        row = dict(box=box, planned_days=round(planned[key], 6) if key in planned else None,
                   actual_days=round(sum(elapsed), 6) if periods else None,
                   active=bool(periods and periods[-1][1] is None))
        if detail:
            row['planned_start'] = min((a for a, b in windows[key]), default=None)
            row['planned_end'] = max((b for a, b in windows[key]), default=None)
            for field in ('planned_start', 'planned_end'):
                if row[field] is not None: row[field] = row[field].isoformat()
            row['visits'] = [dict(entry=start.isoformat(), exit=end.isoformat() if end else None,
                                  days=round(duration, 6))
                             for (start, end), duration in zip(periods, elapsed)]
        results[fleet].append(row)
    for rows in results.values():
        rows.sort(key=lambda row: (row.get('planned_start') or '9999', row['box']) if detail else (not row['active'], row['actual_days'] is None))
    return dict(fleets=results, hours_per_day=hours_per_day)


def current_box_permanence(plan, movements, calendar, observed, *, visits=None,readings=None):
    """Current registered visit only; do not conflate repeat visits or inferred entries.

    Match the approved visit by entry timestamp, or by a unique visit for this
    fleet/box. Multiple unmatched visits are deliberately left without a target.
    """
    calendar = plan['calendar'] if plan else calendar
    hours_per_day = _office_day_hours(calendar)
    _, active = readings if readings is not None else recorded_visits(movements, observed)
    planned = defaultdict(list)
    for box, reservations in (planned_box_visits(plan) if visits is None else visits).items():
        for visit in reservations:
            planned[visit.fleet, box].append((office_naive(visit.start), office_naive(visit.end)))
    results = {}
    for fleet, (box, entered) in active.items():
        candidates = planned[fleet, box]
        matches = [(start, end) for start, end in candidates if start <= entered < end]
        match = matches[0] if len(matches) == 1 else candidates[0] if len(candidates) == 1 else None
        elapsed = working_hours(entered, observed, calendar, lookback_days=None) / hours_per_day if hours_per_day else None
        target = (working_hours(*match, calendar, lookback_days=None) / hours_per_day
                  if match and hours_per_day else None)
        results[fleet] = dict(box=box, entry=entered.isoformat(),
                              actual_days=round(elapsed, 6) if elapsed is not None else None,
                              planned_days=round(target, 6) if target is not None else None,
                              planned_end=match[1].isoformat() if match else None,
                              planned_start=match[0].isoformat() if match else None,
                              # Saída prevista DESTA visita: entrada real + duração planejada. A data da baseline
                              # (planned_end) pode estar meses à frente quando a frota entrou antecipada.
                              expected_exit=(lambda at: at.isoformat() if at else None)(
                                  add_working_hours(entered, target * hours_per_day, calendar)) if target is not None else None,
                              actual_hours=round(elapsed * hours_per_day, 6) if elapsed is not None else None,
                              planned_hours=round(target * hours_per_day, 6) if target is not None else None,
                              reference_reason=('matched' if match else 'no_baseline' if not plan else
                                                'no_visit' if not candidates else 'ambiguous_visit'),
                              candidate_count=len(candidates))
    return results
