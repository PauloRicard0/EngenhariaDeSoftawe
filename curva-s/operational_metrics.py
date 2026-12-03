"""Optional cumulative measurements; never inferred from elapsed time or physical backlog."""
from motor import number


def measurements(payload, previous, reasons):
    previous = previous or {}
    result = {}
    for field in ('reported_hh', 'reported_loss_h'):
        value = payload.get(field, previous.get(field))
        if value not in (None, ''):
            if isinstance(value, bool):
                raise ValueError('Informe um número válido de horas.')
            result[field] = float(number(value, 0, 1000000))
    reason = payload.get('reported_loss_reason', previous.get('reported_loss_reason', ''))
    if not isinstance(reason, str):
        raise ValueError('Motivo de perda inválido.')
    reason = reason.strip()
    if reason and reason not in reasons and reason != previous.get('reported_loss_reason'):
        raise ValueError('Selecione um motivo de perda cadastrado.')
    if result.get('reported_loss_h', 0) > 0:
        if not reason:
            raise ValueError('Informe o motivo das horas de perda.')
        result['reported_loss_reason'] = reason
    return result
