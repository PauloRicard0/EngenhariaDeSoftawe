"""Edição concorrente dos cadastros por seção (12.6).

Todos os cadastros vivem num documento único (`settings`) com uma revisão global. Antes, qualquer gravação de outra
pessoa invalidava todas as telas abertas ("Os cadastros mudaram. Recarregue e revise"), mesmo quando cada um mexia num
assunto diferente — por exemplo, uma ausência e um box. Agora a tela informa quais seções edita e a impressão digital de
cada seção que tinha carregado. Se a revisão mudou só em outras seções, a gravação é aplicada sobre o documento atual,
trocando apenas as seções editadas; se alguém alterou a mesma seção, o conflito continua sendo recusado, com o nome dela.
"""
import hashlib
import json

SECTIONS = {
    'identity': ('Identidade da safra', ('organization', 'season', 'accent', 'attention')),
    'calendar': ('Calendário da oficina', ('calendar',)),
    'shifts': ('Turnos cadastrados', ('shift_catalog',)),
    'people': ('Executantes', ('resources', 'people')),
    'teams': ('Equipes', ('resources', 'teams')),
    'boxes': ('Boxes', ('resources', 'boxes')),
    'absences': ('Ausências', ('resources', 'absences')),
}


def _value(config, name):
    keys = SECTIONS[name][1]
    if keys[0] == 'resources':
        return (config.get('resources') or {}).get(keys[1], [])
    if len(keys) == 1:
        return config.get(keys[0])
    return {key: config.get(key) for key in keys}


def fingerprint(value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), default=str)
    return hashlib.sha256(raw.encode()).hexdigest()[:20]


def fingerprints(config):
    return {name: fingerprint(_value(config, name)) for name in SECTIONS}


def stale_sections(current, sections, base):
    """Seções pedidas que outra pessoa alterou desde a leitura (`base`). Seção desconhecida conta como conflito."""
    now = fingerprints(current)
    checked = list(dict.fromkeys(sections))
    # A catalogue edit and a person assignment form one effective calendar.
    # Observe both versions, while merge still changes only the requested section.
    if 'people' in sections and 'shifts' not in checked:
        checked.append('shifts')
    if 'shifts' in sections and 'people' not in checked:
        checked.append('people')
    return [name for name in checked if name not in SECTIONS or not isinstance(base, dict) or base.get(name) != now[name]]


def merge(current, edited, sections):
    """Documento atual com as seções `sections` trocadas pelas da tela; o resto vem do banco, não da tela antiga."""
    merged = {key: current.get(key) for key in ('organization', 'season', 'accent', 'attention', 'calendar')}
    merged['resources'] = dict(current.get('resources') or {})
    if 'shift_catalog' in current:
        merged['shift_catalog'] = current['shift_catalog']
    for name in sections:
        keys = SECTIONS[name][1]
        if keys[0] == 'resources':
            merged['resources'][keys[1]] = (edited.get('resources') or {}).get(keys[1], [])
        else:
            for key in keys:
                merged[key] = edited.get(key)
    return merged


def labels(names):
    return ', '.join(SECTIONS[name][0] if name in SECTIONS else name for name in names)
