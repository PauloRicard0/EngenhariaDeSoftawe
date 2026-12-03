"""Metas e tolerâncias da safra (Administração → Cadastros → Metas, tolerâncias e prazos).

Reúne o que o sistema precisa para avaliar o avanço em vez de só mostrá-lo:

* `tolerance`: desvio físico (em pontos percentuais) aceito antes de virar Atenção e Crítico;
* `stale_hours`: horas úteis sem apontamento para a etapa em execução ser considerada desatualizada;
* `queue_fleets` e `queue_days`: a partir de quantas frotas liberadas, ou de quantos dias de espera da mais antiga, a fila de
  um box é considerada alta;
* `block_reasons`: lista de motivos de impedimento, que também classifica as causas de atraso;
* `exit_grace_hours`: horas depois da conclusão em que a frota pode ficar no box aguardando a retirada física antes de
  virar alerta (regra R1 da 12.6: a saída é sempre confirmada por uma pessoa, nunca inferida).
"""

import standards

DEFAULT_BLOCK_REASONS = [
    'Aguardando peça ou material', 'Box ocupado', 'Falta de mão de obra', 'Ausência do executante',
    'Ferramenta ou equipamento indisponível', 'Aguardando terceiro ou fornecedor', 'Aguardando aprovação',
    'Retrabalho', 'Outro',
]
DEFAULTS = {
    'tolerance': {'attention_pp': 2.0, 'critical_pp': 5.0},
    'stale_hours': 16,
    'queue_fleets': 3,
    'queue_days': 5,
    'exit_grace_hours': 4,
    'block_reasons': DEFAULT_BLOCK_REASONS,
}
MAX_REASONS = 20
REASON_LIMIT = 40


def current(config):
    """Metas gravadas completadas pelos valores padrão (instalações antigas não têm a chave)."""
    saved = config.get('targets') if isinstance(config.get('targets'), dict) else {}
    tolerance = saved.get('tolerance') if isinstance(saved.get('tolerance'), dict) else {}
    reasons = saved.get('block_reasons')
    return {
        'tolerance': {key: float(tolerance.get(key, default)) for key, default in DEFAULTS['tolerance'].items()},
        'stale_hours': saved.get('stale_hours', DEFAULTS['stale_hours']),
        'queue_fleets': saved.get('queue_fleets', DEFAULTS['queue_fleets']),
        'queue_days': saved.get('queue_days', DEFAULTS['queue_days']),
        'exit_grace_hours': saved.get('exit_grace_hours', DEFAULTS['exit_grace_hours']),
        'block_reasons': list(reasons) if isinstance(reasons, list) and reasons else list(DEFAULT_BLOCK_REASONS),
    }


def _number(value, label, low, high, whole=False):
    try:
        result = float(str(value).replace(',', '.'))
    except (TypeError, ValueError):
        raise ValueError(f'Informe {label} como número.') from None
    if result != result or not low <= result <= high:
        raise ValueError(f'{label[0].upper() + label[1:]} deve ficar entre {low:g} e {high:g}.')
    return int(result) if whole else round(result, 2)


def normalize(value):
    """Valida as metas enviadas pela tela e devolve o registro a gravar."""
    if not isinstance(value, dict):
        raise ValueError('Configuração de metas inválida.')
    tolerance = value.get('tolerance') if isinstance(value.get('tolerance'), dict) else {}
    attention = _number(tolerance.get('attention_pp'), 'a tolerância de atenção', 0, 50)
    critical = _number(tolerance.get('critical_pp'), 'a tolerância crítica', 0, 100)
    if critical <= attention:
        raise ValueError('A tolerância crítica precisa ser maior que a de atenção.')
    reasons = value.get('block_reasons')
    if not isinstance(reasons, list):
        raise ValueError('Informe a lista de motivos de impedimento.')
    cleaned, seen = [], set()
    for item in reasons:
        reason = standards.text(item, 'o motivo de impedimento', limit=REASON_LIMIT, required=False)
        if not reason:
            continue
        if standards.fold(reason) in seen:
            raise ValueError(f'O motivo "{reason}" está repetido.')
        seen.add(standards.fold(reason))
        cleaned.append(reason)
    if not 2 <= len(cleaned) <= MAX_REASONS:
        raise ValueError(f'Informe de 2 a {MAX_REASONS} motivos de impedimento.')
    return {
        'tolerance': {'attention_pp': attention, 'critical_pp': critical},
        'stale_hours': _number(value.get('stale_hours'), 'as horas úteis do aviso de apontamento', 1, 240, whole=True),
        # Gravações antigas da tela não trazem a fila: mantém o padrão em vez de recusar.
        'queue_fleets': _number(value.get('queue_fleets', DEFAULTS['queue_fleets']), 'as frotas da fila alta', 2, 50, whole=True),
        'queue_days': _number(value.get('queue_days', DEFAULTS['queue_days']), 'os dias da fila alta', 1, 90, whole=True),
        'exit_grace_hours': _number(value.get('exit_grace_hours', DEFAULTS['exit_grace_hours']),
                                    'as horas de espera pela retirada do box', 1, 72, whole=True),
        'block_reasons': cleaned,
    }


def level(deviation_pp, targets):
    """Situação de um desvio físico em pontos percentuais: `ok`, `attention` ou `critical`.

    Desvio positivo (adiantado) e desvio dentro da tolerância de atenção ficam `ok`.
    """
    if deviation_pp is None:
        return 'ok'
    behind = -deviation_pp
    tolerance = targets['tolerance']
    if behind > tolerance['critical_pp']:
        return 'critical'
    if behind > tolerance['attention_pp']:
        return 'attention'
    return 'ok'


def verdict(deviation_pp, stale_pp, targets):
    """Situação de um grupo ou frota: `ok`, `attention`, `critical` ou `stale`.

    `stale_pp` é a parte do atraso que vem de etapas sem apontamento recente. Se o desvio só passa da tolerância por
    causa delas, o resultado é `stale` (verificar o apontamento) e não um atraso confirmado.
    """
    if level(deviation_pp, targets) == 'ok':
        return 'ok'
    confirmed = level(deviation_pp + stale_pp, targets)
    return 'stale' if confirmed == 'ok' else confirmed
