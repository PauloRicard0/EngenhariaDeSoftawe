"""Remaining productive duration, independent of approved physical weight."""
from math import isfinite


def revised_hours(value):
    if value is None or value == '':
        return None
    if isinstance(value, bool):
        raise ValueError('Informe o saldo em horas produtivas.')
    try:
        hours = float(str(value).replace(',', '.'))
    except (ValueError, TypeError):
        raise ValueError('Informe o saldo em horas produtivas.') from None
    if not isfinite(hours) or not 1/60 <= hours <= 10000:
        raise ValueError('Saldo deve estar entre um minuto e 10.000 horas.')
    return hours


def remaining_hours(original, record):
    if record.get('status') == 'Encerrada':
        return 0.0
    value = revised_hours(record.get('remaining_hours'))
    return value if value is not None else max(0.0, float(original)*(1-float(record.get('pct', 0))/100))
