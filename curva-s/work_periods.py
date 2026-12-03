"""Operating windows and employee shifts, measured in civil-day minutes."""
from datetime import timedelta

DAY_MINUTES = 1440


def minute(value):
    hour, rest = value.split(':')
    return int(hour) * 60 + int(rest)


def clock_text(minutes):
    return f'{minutes // 60:02d}:{minutes % 60:02d}'


def duration_minutes(first, last):
    difference = minute(last) - minute(first)
    return difference + DAY_MINUTES if difference < 0 else difference


def ordinary_day(day, calendar):
    return day.weekday() in calendar['weekdays'] and day.isoformat() not in calendar['holidays']


def day_windows(day, periods, allowed_start=None):
    """Clip shifts to a civil date, keeping the date each shift started."""
    result = []
    anchors = [(day, 0)]
    if day.toordinal() > 1:
        anchors.insert(0, (day - timedelta(days=1), -DAY_MINUTES))
    for anchor, offset in anchors:
        if allowed_start is not None and not allowed_start(anchor):
            continue
        for first, last in periods:
            start = minute(first) + offset
            end = start + duration_minutes(first, last)
            lower, upper = max(0, start), min(DAY_MINUTES, end)
            if lower < upper:
                result.append((lower, upper))
    return sorted(result)


def office_open(day, calendar):
    return bool(calendar.get('open_24h')) or ordinary_day(day, calendar)


def office_windows(day, calendar):
    if calendar.get('open_24h'):
        return [(0, DAY_MINUTES)]
    if not ordinary_day(day, calendar):
        return []
    return day_windows(day, calendar['shifts'], lambda anchor: ordinary_day(anchor, calendar))


def roster_windows(day, calendar, person, eligible=None, absent=False):
    """Keep the full shift attached to its starting day and respect a civil-day absence."""
    if absent or not office_open(day, calendar):
        return []

    def allowed_start(anchor):
        uses_cycle = calendar.get('open_24h') and person.get('scale')
        return (uses_cycle or ordinary_day(anchor, calendar)) and (eligible is None or eligible(anchor))

    return day_windows(day, person.get('shifts') or calendar['shifts'], allowed_start)
