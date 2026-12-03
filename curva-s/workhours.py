"""Conferência do horário apontado com o expediente cadastrado (turnos, dias úteis e feriados).

Só vale para início e fim reais com data e hora (AAAA-MM-DDTHH:MM): data sem hora não tem o que comparar. O aviso é de
confirmação, não de bloqueio: hora extra e apontamento atrasado são reais, e quem aponta confirma o que informou.
O mesmo critério está em static/follow-up.js (`scheduleReason`), usado no aviso ao vivo do editor.
"""
from datetime import date
from work_periods import minute, office_windows

WEEKDAY_NAMES = ('segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira', 'sexta-feira', 'sábado', 'domingo')
FIELDS = (('actual_start', 'Início real'), ('actual_end', 'Fim real'))


def reason(stamp, calendar):
    """Por que o horário não cai no expediente, ou '' quando cai (ou quando não tem hora)."""
    if len(stamp) != 16 or calendar.get('open_24h'):
        return ''
    if stamp[:10] in calendar['holidays']:
        return 'cai em feriado'
    day = date.fromisoformat(stamp[:10])
    weekday = day.weekday()
    if weekday not in calendar['weekdays']:
        return 'cai em ' + WEEKDAY_NAMES[weekday] + ', dia sem expediente'
    at = minute(stamp[11:])
    shifts = calendar['shifts']
    if any(first > last for first, last in shifts):
        return '' if any(first <= at <= last for first, last in office_windows(day, calendar)) else 'cai fora do horário padrão da oficina'
    if any(minute(first) <= at <= minute(last) for first, last in shifts):
        return ''
    if at < minute(shifts[0][0]):
        return 'é antes do início do turno (' + shifts[0][0] + ')'
    if at > minute(shifts[-1][1]):
        return 'é depois do fim do turno (' + shifts[-1][1] + ')'
    for (_, closes), (opens, _) in zip(shifts, shifts[1:]):
        if minute(closes) < at < minute(opens):
            return 'cai no intervalo entre turnos (' + closes + ' às ' + opens + ')'
    return ''


def warnings(record, previous, calendar, skip=()):
    """Horários novos ou alterados do apontamento que ficam fora do expediente. Vale só para o que mudou nesta gravação."""
    found = []
    for field, label in FIELDS:
        value = record.get(field) or ''
        if not value or field in skip or value == (previous or {}).get(field):
            continue
        why = reason(value, calendar)
        if why:
            found.append(dict(field=field, label=label, stamp=value, reason=why))
    return found
