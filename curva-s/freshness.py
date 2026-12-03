"""Apontamento defasado e causas do atraso.

Separa o atraso confirmado do apontamento esquecido: uma etapa aberta que ninguém atualiza há mais de X horas úteis
(`targets.stale_hours`) não prova atraso nem prova avanço, e por isso aparece à parte no ranking e nos avisos.
As horas úteis seguem o calendário do plano (dias úteis, feriados e turnos); todo o cálculo fica no servidor.
"""
from datetime import date, datetime, time, timedelta, timezone

from motor import STATES, calendar_day_windows
from work_periods import minute

NO_REASON = 'Sem motivo informado'
NO_UPDATE = 'Sem apontamento recente'
UNCATEGORIZED = 'Impedimento sem categoria'
LOOKBACK_DAYS = 120
OFFICE_TZ = timezone(timedelta(hours=-3))


def office_naive(value):
    """Horário de escritório sem fuso. Aceita data, data e hora local ou carimbo ISO com fuso (UTC do servidor)."""
    text = str(value)
    if len(text) == 10:
        return datetime.fromisoformat(text)
    moment = datetime.fromisoformat(text)
    return moment.astimezone(OFFICE_TZ).replace(tzinfo=None) if moment.tzinfo else moment


def working_hours(start, end, calendar, *, lookback_days=LOOKBACK_DAYS):
    """Horas dentro dos turnos, em dias úteis, entre dois horários locais."""
    if end <= start:
        return 0.0
    if lookback_days is not None:
        start = max(start, end - timedelta(days=lookback_days))
    derived = calendar.get('crew_windows')
    if calendar.get('open_24h') and not derived:
        return (end - start).total_seconds() / 3600
    shifts = [(minute(begin), minute(finish)) for begin, finish in calendar['shifts']]
    weekdays = set(calendar['weekdays'])
    holidays = set(calendar['holidays'])
    first, last = start.date(), end.date()

    def overlap(day, windows):
        midnight = datetime.combine(day, time.min)
        lower = (start - midnight).total_seconds()
        upper = (end - midnight).total_seconds()
        return sum(max(0, min(b * 60, upper) - max(a * 60, lower)) for a, b in windows)

    if derived or any(a > b for a, b in shifts):
        return sum(overlap(day, calendar_day_windows(calendar, day))
                   for day in (first + timedelta(days=i) for i in range((last-first).days+1))) / 3600

    # Keep the fast path for historical calendars and same-day periods ending at 24:00.
    def boundary(day):
        if day.weekday() not in weekdays or day.isoformat() in holidays:
            return 0.0
        return overlap(day, shifts)

    seconds = boundary(first)
    if last == first:
        return seconds / 3600
    seconds += boundary(last)
    count = (last - first).days - 1
    if count:
        middle = first + timedelta(days=1)
        weeks, extra = divmod(count, 7)
        days = weeks * len(weekdays & set(range(7))) + sum(
            (middle.weekday() + offset) % 7 in weekdays for offset in range(extra))
        for value in holidays:
            # Only ISO strings equal to date.isoformat() were recognized before.
            if not isinstance(value, str) or len(value) != 10:
                continue
            try:
                day = date.fromisoformat(value)
            except ValueError:
                continue
            if day.isoformat() == value and first < day < last and day.weekday() in weekdays:
                days -= 1
        duration = sum(max(0, closes - opens) * 60 for opens, closes in shifts)
        seconds += days * duration
    return seconds / 3600


def is_done(report):
    return report.get('status') == STATES[2] and bool(report.get('actual_end'))


def stale_stages(rows, actual, calendar, observed, limit, commitments=None):
    """Etapas abertas, já na data de começar, sem atualização há `limit` horas úteis ou mais.

    A referência é o último apontamento ou, se nunca houve um, o início planejado. Etapa com nova data prometida em
    vigor não entra: o responsável já declarou onde ela está.
    """
    committed = {key for key, item in (commitments or {}).items() if item['status'] == 'active'}
    found = []
    for row in rows:
        report = actual.get(row['id'], {})
        if is_done(report) or row['id'] in committed or not row.get('start'):
            continue
        planned = office_naive(row['start'])
        if planned > observed:
            continue
        stamp = report.get('stamp')
        reference = max(planned, office_naive(stamp)) if stamp else planned
        hours = working_hours(reference, observed, calendar)
        if hours >= limit:
            running = bool(report.get('actual_start')) and report.get('status') != STATES[0]
            found.append(dict(id=row['id'], fleet=row['fleet'], stage=row.get('stage', ''), sector=row.get('sector', ''),
                              kind='running' if running else 'waiting', hours=int(hours),
                              last_update=stamp or ''))
    found.sort(key=lambda item: (-item['hours'], item['id']))
    return found


def delay_stages(rows, tasks, actual, commitments, stale, observed):
    """Etapas atrasadas e abertas com a causa declarada: compromisso, impedimento, ou a falta dos dois."""
    group_of = {task['id']: task.get('group') for task in tasks}
    stale_ids = {item['id'] for item in stale}
    result = []
    for row in rows:
        report = actual.get(row['id'], {})
        end = row.get('end')
        if is_done(report) or not end:
            continue
        moment = office_naive(end)
        late = moment.date() < observed.date() if len(str(end)) == 10 else moment <= observed
        if not late:
            continue
        promise = commitments.get(row['id'])
        if promise and promise['status'] in ('active', 'missed'):
            cause, source = promise['reason'], 'compromisso'
        elif report.get('block_kind'):
            cause, source = report['block_kind'], 'impedimento'
        elif report.get('block'):
            cause, source = UNCATEGORIZED, 'impedimento'
        elif report.get('paused') and report.get('pause_reason'):
            cause, source = report['pause_reason'], 'pausa'
        elif row['id'] in stale_ids:
            cause, source = NO_UPDATE, 'defasado'
        else:
            cause, source = NO_REASON, 'nenhum'
        pending = row['backlog'] * (100 - float(report.get('pct') or 0)) / 100
        result.append(dict(id=row['id'], fleet=row['fleet'], stage=row.get('stage', ''),
                           group=group_of.get(row['id']) or row.get('group') or '',
                           cause=cause, source=source, hours=round(pending, 1),
                           days_late=max(0, (observed.date() - moment.date()).days),
                           commitment=promise['status'] if promise else None,
                           promised=promise['promised_end'] if promise else '', stale=row['id'] in stale_ids))
    result.sort(key=lambda item: (-item['hours'], item['id']))
    return result
