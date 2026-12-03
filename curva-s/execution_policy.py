"""Shared invariants for actual execution records; admission remains transactional."""
from decimal import Decimal, InvalidOperation


def progress(value, *, completed=False):
    try:
        pct=Decimal(str(value))
        if not pct.is_finite() or pct<0 or pct>100 or (not completed and pct==100):raise ValueError
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError('Avanço deve estar entre 0 e 100%; registre conclusão para atingir 100%.') from None
    return pct


def actual_state(status, pct, start, end, states=('Não iniciada','Em andamento','Encerrada')):
    if status not in states:raise ValueError('Selecione um status operacional.')
    pct=progress(pct,completed=status==states[2])
    if status==states[0] and (pct or start or end):raise ValueError('Não iniciada exige avanço zero e datas reais vazias.')
    if status!=states[0] and not start:raise ValueError('Informe o início real.')
    if status==states[2] and (pct!=100 or not end):raise ValueError('Encerrada exige fim real e 100% de avanço.')
    if status==states[1] and end:raise ValueError('Em andamento exige avanço inferior a 100% e fim real vazio.')
    # The same chronological invariant applies to reform, routine and cost centre.
    # Date-only historical records remain supported; compare hours only when both have them.
    from motor import record_time, after_record_time
    try:
        first=record_time(start) if start else None
        last=record_time(end) if end else None
    except (ValueError, TypeError):
        raise ValueError('Informe datas reais válidas.') from None
    if last and (not first or after_record_time(first,last)):
        raise ValueError('O fim real não pode ser anterior ao início real.')
