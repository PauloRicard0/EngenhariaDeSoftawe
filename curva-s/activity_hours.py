"""Elapsed activity work time, distinct from presence and individual person-hours.

Individual sessions use their captured shift, rotation and absences. Multiple
executors count once in activity duration and separately in HH. Old records with
no captured calendar remain explicitly estimated from the current catalogue.
"""
from collections import defaultdict
from datetime import datetime, timedelta, time
from freshness import office_naive
from motor import STATES, work_cycles, absence_periods, person_works
from work_periods import roster_windows


def calendar_source(record):
    snapshot = record.get('calendar_snapshot') or record.get('legacy_calendar_snapshot')
    if snapshot:
        return snapshot.get('source', 'session_snapshot')
    if record.get('work_calendar_history'):
        return 'effective_history'
    if record.get('resource_snapshot'):
        return 'record_snapshot'
    return 'current_catalog_legacy'


def _context(record, calendar, resources):
    snapshot = record.get('calendar_snapshot') or record.get('legacy_calendar_snapshot')
    if snapshot:
        return snapshot.get('calendar') or calendar, snapshot.get('resources') or resources
    return record.get('calendar') or calendar, record.get('resource_snapshot') or resources


def _person_spans(person, begin, finish, calendar, resources):
    member = next((p for p in resources.get('people', []) if p['id'] == person), None)
    if member is None:
        return None
    cycles = work_cycles([member])
    away = absence_periods(resources.get('absences', []))
    def eligible(anchor):
        return person_works(person, anchor.isoformat(), cycles, away)

    spans = []
    for offset in range(max(0, (finish.date() - begin.date()).days + 1)):
        day = begin.date() + timedelta(days=offset)
        civil_absence = not person_works(person, day.isoformat(), {}, away)
        midnight = datetime.combine(day, time.min)
        finish_minute = (finish - midnight).total_seconds() / 60
        for opening, closing in roster_windows(day, calendar, member, eligible, civil_absence):
            if opening >= finish_minute:
                continue
            left = max(begin, midnight + timedelta(minutes=opening))
            right = finish if finish_minute <= closing else midnight + timedelta(minutes=closing)
            if right > left:
                spans.append((left, right))
    return spans


def _merge(spans):
    merged = []
    for left, right in sorted(spans):
        if merged and left <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], right))
        else:
            merged.append((left, right))
    return merged


def session_spans(session, calendar, resources, observed, *, record=None):
    """Captured intervals take precedence over effective history and legacy data."""
    try:
        begin = office_naive(session['start'])
        finish = min(observed, office_naive(session['end'])) if session.get('end') else observed
    except (KeyError, TypeError, ValueError):
        return None
    if finish < begin:
        return [] if begin > observed else None
    owner = record or {}
    if session.get('calendar_snapshot') or session.get('resource_snapshot'):
        cal, res = _context(session, calendar, resources)
        return _person_spans(session['person'], begin, finish, cal, res)
    history = owner.get('work_calendar_history')
    if history:
        spans = []
        covered = []
        for event in history:
            left = max(begin, office_naive(event['start']))
            right = min(finish, office_naive(event['end'])) if event.get('end') else finish
            if right <= left:
                continue
            res = event.get('resources') or event.get('resource_snapshot') or resources
            portion = _person_spans(session['person'], left, right, event.get('calendar') or calendar, res)
            if portion is None:
                return None
            spans.extend(portion)
            covered.append((left, right))
        # Do not silently fill a missing historical interval with today's shift.
        merged = _merge(covered)
        if finish > begin and (len(merged) != 1 or merged[0] != (begin, finish)):
            return None
        return spans
    cal, res = _context(owner, calendar, resources)
    return _person_spans(session['person'], begin, finish, cal, res)


def session_execution_hours(session, calendar, resources, observed, *, record=None):
    spans = session_spans(session, calendar, resources, observed, record=record)
    if spans is None:
        return None
    return round(sum((right - left).total_seconds() / 3600 for left, right in _merge(spans)), 6)


def activity_execution_hours(report, calendar, resources, observed, *, cycles=None, away=None, people=None):
    if report.get('status') not in STATES[1:]:
        return None
    if report.get('tracking_complete') and 'executor_sessions' in report:
        spans = []
        for session in report['executor_sessions']:
            portion = session_spans(session, calendar, resources, observed, record=report)
            if portion is None:
                return None
            spans.extend(portion)
        return round(sum((right - left).total_seconds() / 3600 for left, right in _merge(spans)), 6)
    start, end = report.get('actual_start'), report.get('actual_end')
    if not start or len(str(start)) <= 10 or (end and len(str(end)) <= 10):
        return None
    if report.get('status') == STATES[2] and not end:
        return None
    try:
        begin = office_naive(start)
        finish = office_naive(end) if end else observed
    except (TypeError, ValueError):
        return None
    if begin > observed or finish > observed or finish < begin:
        return None
    assigned = set(report.get('people') or [])
    if not assigned:
        return None
    spans = []
    for person in assigned:
        portion = session_spans(dict(person=person, start=start, end=end), calendar, resources, observed, record=report)
        if portion is None:
            return None
        spans.extend(portion)
    return round(sum((right - left).total_seconds() / 3600 for left, right in _merge(spans)), 6)


def by_fleet_box(tasks, actual, plan, config, observed):
    """Sum activity durations by fleet/box (all visits), with explicit coverage."""
    rows = {row['id']: row for row in (plan or {}).get('rows', [])}
    resources = config['resources']; calendar = config['calendar']
    totals = defaultdict(lambda: dict(planned=0.0, planned_count=0, actual=0.0, measured=0, started=0, total=0))
    for task in tasks:
        row = rows.get(task['id'], {}); report = actual.get(task['id'], {})
        box = row.get('box') or task.get('required_box')
        if not box:
            continue
        record = totals[task['fleet'], box]; record['total'] += 1
        duration = row.get('duration')
        if duration is not None:
            record['planned'] += float(duration); record['planned_count'] += 1
        if report.get('status') in STATES[1:] and report.get('actual_start'):
            record['started'] += 1
            hours = activity_execution_hours(report, calendar, resources, observed)
            if hours is not None:
                record['actual'] += hours; record['measured'] += 1
    result = defaultdict(dict)
    for (fleet, box), row in totals.items():
        row['planned'] = round(row['planned'], 6) if row['planned_count'] else None
        row['actual'] = round(row['actual'], 6) if row['measured'] else None
        result[fleet][box] = row
    return dict(result)
