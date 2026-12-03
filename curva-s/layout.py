"""Aparência do sistema (cores, fontes, ícones, densidade e Modo TV).

A configuração fica nos cadastros do SQLite e vale para todos os usuários, inclusive a TV. O tema claro ou
escuro continua sendo uma escolha de cada pessoa. A validação aceita só valores previstos aqui: nenhuma cor,
fonte ou número chega ao CSS sem passar por esta lista.
"""

import re
import page_content

HEX = re.compile(r'#[0-9a-fA-F]{6}')

PRESETS = ('maity', 'petroleo', 'grafite', 'ambar')
FONTS = ('segoe', 'system', 'humanist', 'condensed', 'rounded', 'serif', 'mono')
DENSITIES = ('compact', 'comfortable', 'spacious')
SHADOWS = ('none', 'soft', 'strong')
ICON_SIZES = ('sm', 'md', 'lg')
ICON_CORNERS = ('round', 'square')
PLANT_PALETTES = ('system', 'blue', 'sand', 'graphite')
HEADING_WEIGHTS = (600, 700, 800)
COLOR_KEYS = ('accent', 'header', 'sidebar', 'done', 'progress', 'start', 'critical', 'free')

TV_PODIUM_SECTIONS = ('podium_team', 'podium_group')
TV_CURVE_SECTIONS = ('overview', 'groups', 'causes', 'collections', 'late', 'sectors', 'queue', 'in_boxes')
TV_PLAYLIST_VERSION = 4
DEFAULT_TV_SECTIONS = (('executive',) + TV_CURVE_SECTIONS[:1] + TV_PODIUM_SECTIONS + TV_CURVE_SECTIONS[1:]
                       + ('labor', 'losses', 'impediments', 'plant', 'flow', 'permanence', 'assets'))
TV_EXECUTIVE_DETAILS = ('executive_performance', 'executive_deliveries', 'executive_groups', 'executive_today', 'executive_week')
TV_SECTIONS = DEFAULT_TV_SECTIONS + ('fleets', 'schedule', 'costs', 'completed') + TV_EXECUTIVE_DETAILS + ('intelligence', 'forecast', 'priorities', 'adherence')
# Telas novas ficam disponíveis desmarcadas (não entram sozinhas em TVs já configuradas).
TV_SECTIONS += ('week_day', 'week_person', 'week_team', 'week_occupancy', 'reliability')
LEGACY_RELIABILITY_TV_SECTIONS = ('rel_story_balance', 'rel_story_investigate', 'rel_story_profile',
                                  'rel_times', 'rel_mix', 'rel_groups', 'rel_fleets', 'reliability_critical')
# Telas retiradas do Modo TV: somem da lista; uma programação salva que ainda as cite continua válida.
RETIRED_TV_SECTIONS = ('recorded_flow',)
TV_ROLES = ('administrador', 'planejador', 'encarregado', 'gestor', 'tv')


def _without_retired(value):
    return [key for key in value if key not in RETIRED_TV_SECTIONS] if isinstance(value, list) else value


def _tv_screen(key):
    return 'reliability' if key in LEGACY_RELIABILITY_TV_SECTIONS else key


def _tv_playlist(value):
    kept = _without_retired(value)
    if isinstance(value, list) and value and not kept:
        return list(DEFAULT_TV_SECTIONS)   # só tinha telas retiradas: volta à programação padrão
    value = kept
    if not isinstance(value, list) or not value or any(not isinstance(key, str) or _tv_screen(key) not in TV_SECTIONS for key in value):
        raise ValueError('Selecione ao menos uma tela válida para o Modo TV.')
    if len(set(value)) != len(value):
        raise ValueError('Cada tela pode aparecer uma vez na programação do Modo TV.')
    return list(dict.fromkeys(map(_tv_screen, value)))


CARD_LIMITS = {'webQueue': 3, 'webStay': 6, 'tvQueue': 3, 'tvStay': 6, 'tvOccupancy': 15}
CARD_FIELDS = {'queue': ('image', 'model', 'reason', 'progress', 'activities'),
               'permanence': ('image', 'model', 'technicians', 'progress', 'activities', 'planned', 'actual', 'gap', 'entry', 'exit', 'impediments')}
DEFAULT_CARDS = {'autoQueue': True, 'limits': CARD_LIMITS, 'fields': {key: {field: True for field in fields} for key, fields in CARD_FIELDS.items()}}

DEFAULT_LAYOUT = {
    'page_content': {},
    'optional_modules': {},
    'page_texts': {},
    'block_presentation': {},
    'preset': 'maity',
    # 'auto' usa o valor do tema escolhido. Cores próprias valem nos temas claro e escuro.
    'colors': {'accent': 'auto', 'header': 'auto', 'sidebar': 'auto',
               'done': '#1f9d6b', 'progress': '#e0912b', 'start': '#3b82c4', 'critical': '#d64545', 'free': '#8aa39a'},
    'font': {'family': 'segoe', 'scale': 100, 'tvScale': 112, 'headings': 700, 'tabular': True},
    'icons': {'stroke': 1.7, 'size': 'md', 'corner': 'round'},
    'density': 'comfortable',
    'radius': 8,
    'shadow': 'soft',
    'plant': {'palette': 'system'},
    'refresh': 30,  # segundos entre as consultas de dados de todas as telas, inclusive a TV
    'tv': {'dwell': 15, 'idle': 30, 'autoplay': True, 'clock': True, 'progress': True, 'showPlantQueue': True,
           'showCostGroups': True, 'showCostEquipment': True,
           'playlist': list(DEFAULT_TV_SECTIONS), 'playlist_version': TV_PLAYLIST_VERSION, 'explicitPlaylist': False, 'profiles': {}, 'cards': DEFAULT_CARDS},
}
OPTIONS = {
    'presets': PRESETS, 'fonts': FONTS, 'densities': DENSITIES, 'shadows': SHADOWS,
    'iconSizes': ICON_SIZES, 'iconCorners': ICON_CORNERS, 'plantPalettes': PLANT_PALETTES,
    'headings': HEADING_WEIGHTS,
}


def _choice(value, allowed, label):
    if value not in allowed:
        raise ValueError(f'Escolha {label} da lista.')
    return value


def _number(value, label, low, high, whole=True):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value:
        raise ValueError(f'Informe {label} como número.')
    if not low <= value <= high:
        raise ValueError(f'{label[0].upper() + label[1:]} deve ficar entre {low:g} e {high:g}.')
    return int(round(value)) if whole else round(float(value), 2)


def _flag(value, label):
    if type(value) is not bool:
        raise ValueError(f'Confira a opção {label}.')
    return value


def _color(value, key):
    if value == 'auto' and key in ('accent', 'header', 'sidebar'):
        return value
    if not isinstance(value, str) or not HEX.fullmatch(value):
        raise ValueError('Informe as cores no formato #RRGGBB.')
    return value.lower()


def _section(value, name):
    base = DEFAULT_LAYOUT[name]
    if value is None:
        return dict(base)
    if not isinstance(value, dict):
        raise ValueError('Configuração de aparência inválida.')
    return {**base, **value}


def _tv_schedule(value, playlist):
    if not isinstance(value,list) or len(value)>3:
        raise ValueError('Informe até três horários especiais por perfil.')
    used=set(); result=[]
    for slot in value:
        screen = _tv_screen(slot.get('screen')) if isinstance(slot, dict) else None
        if screen not in playlist:
            raise ValueError('Escolha uma tela da programação deste perfil.')
        start,end=slot.get('start'),slot.get('end')
        if not all(isinstance(v,str) and re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',v) for v in (start,end)) or start==end:
            raise ValueError('Horário especial inválido: início e fim precisam ser diferentes.')
        minute=lambda v:int(v[:2])*60+int(v[3:])
        a,b=minute(start),minute(end)
        minutes=set(range(a,b)) if a<b else set(range(a,1440))|set(range(b))
        if used & minutes: raise ValueError('Horários especiais não podem se sobrepor.')
        used.update(minutes); result.append({'start':start,'end':end,'screen':screen})
    return result


def _tv_durations(value, original_playlist):
    if not isinstance(value, dict):
        raise ValueError('Duração de TV inválida.')
    durations = {}
    for key, duration in value.items():
        if key in RETIRED_TV_SECTIONS:
            continue
        if _tv_screen(key) not in TV_SECTIONS:
            raise ValueError('Duração de TV inválida.')
        durations[key] = _number(duration, 'tempo por tela', 5, 300)
    if 'reliability' not in durations:
        legacy = next((key for key in original_playlist if key in LEGACY_RELIABILITY_TV_SECTIONS and key in durations), None)
        if legacy is not None:
            durations['reliability'] = durations[legacy]
    return {key: duration for key, duration in durations.items() if key not in LEGACY_RELIABILITY_TV_SECTIONS}


def _tv_profiles(value):
    if not isinstance(value, dict) or any(key not in TV_ROLES for key in value):
        raise ValueError('Perfis de TV inválidos.')
    profiles = {}
    for role, raw in value.items():
        if not isinstance(raw, dict):
            raise ValueError('Perfil de TV inválido.')
        original = raw.get('playlist')
        playlist = _tv_playlist(original)
        profiles[role] = {'playlist': playlist,
                          'durations': _tv_durations(raw.get('durations', {}), original),
                          'refreshSeconds': _number(raw.get('refreshSeconds', 30), 'atualização da TV', 10, 300),
                          'autoplay': _flag(raw.get('autoplay', True), 'rotação automática'),
                          'contrast': _flag(raw.get('contrast', False), 'alto contraste'),
                          'compactHeader': _flag(raw.get('compactHeader', True), 'cabeçalho compacto'),
                          'schedule': _tv_schedule([slot for slot in raw.get('schedule', []) if not (isinstance(slot, dict) and slot.get('screen') in RETIRED_TV_SECTIONS)]
                                                   if isinstance(raw.get('schedule', []), list) else raw.get('schedule'), playlist)}
    return profiles


def _cards(value):
    if value is None:
        value = {}
    if not isinstance(value, dict) or set(value) - {'limits', 'fields', 'autoQueue'}:
        raise ValueError('Configuração de cartões inválida.')
    limits, fields = value.get('limits', {}), value.get('fields', {})
    if not isinstance(limits, dict) or set(limits) - set(CARD_LIMITS) or not isinstance(fields, dict) or set(fields) - set(CARD_FIELDS):
        raise ValueError('Configuração de cartões inválida.')
    result = {'autoQueue': _flag(value.get('autoQueue', True), 'fila automática'), 'limits': {key: _number(limits.get(key, default), 'quantidade de cartões', 1, 60) for key, default in CARD_LIMITS.items()}, 'fields': {}}
    for key, names in CARD_FIELDS.items():
        saved = fields.get(key, {})
        if not isinstance(saved, dict) or set(saved) - set(names):
            raise ValueError('Campo de cartão inválido.')
        result['fields'][key] = {name: _flag(saved.get(name, True), 'visibilidade do cartão') for name in names}
    return result


OPTIONAL_MODULES=('executive','curve','costs','reliability','finance','actions','week','office','completed',
                  'planning','gantt','summary','plano-aprovado','cronograma-reforma','resources',
                  'plant','history','performance')

def normalize_optional_modules(value):
    if value is None:return {}
    if not isinstance(value,dict) or any(k not in OPTIONAL_MODULES or type(v) is not bool for k,v in value.items()):
        raise ValueError('Configuração de módulos opcionais inválida.')
    return {k:v for k,v in value.items() if not v}

def normalize_layout(value):
    """Valida a aparência recebida e completa o que faltar com o padrão."""
    if value is None:
        value = {}
    if not isinstance(value, dict):
        raise ValueError('Configuração de aparência inválida.')
    colors = _section(value.get('colors'), 'colors')
    font = _section(value.get('font'), 'font')
    icons = _section(value.get('icons'), 'icons')
    plant = _section(value.get('plant'), 'plant')
    tv = _section(value.get('tv'), 'tv')
    return {
        'page_content': page_content.normalize(value.get('page_content')),
        'optional_modules': normalize_optional_modules(value.get('optional_modules')),
        'page_texts': page_content.normalize_texts(value.get('page_texts')),
        'block_presentation': page_content.normalize_presentation(value.get('block_presentation')),
        'preset': _choice(value.get('preset', DEFAULT_LAYOUT['preset']), PRESETS, 'o tema'),
        'colors': {key: _color(colors[key], key) for key in COLOR_KEYS},
        'font': {'family': _choice(font['family'], FONTS, 'a fonte'),
                 'scale': _number(font['scale'], 'o tamanho da fonte (%)', 85, 130),
                 'tvScale': _number(font['tvScale'], 'o tamanho da fonte na TV (%)', 90, 160),
                 'headings': _choice(font['headings'], HEADING_WEIGHTS, 'o peso dos títulos'),
                 'tabular': _flag(font['tabular'], 'números alinhados')},
        'icons': {'stroke': _number(icons['stroke'], 'a espessura dos ícones', 1.25, 2.5, whole=False),
                  'size': _choice(icons['size'], ICON_SIZES, 'o tamanho dos ícones'),
                  'corner': _choice(icons['corner'], ICON_CORNERS, 'o acabamento dos ícones')},
        'density': _choice(value.get('density', DEFAULT_LAYOUT['density']), DENSITIES, 'a densidade'),
        'radius': _number(value.get('radius', DEFAULT_LAYOUT['radius']), 'o arredondamento', 0, 20),
        'shadow': _choice(value.get('shadow', DEFAULT_LAYOUT['shadow']), SHADOWS, 'a sombra'),
        'plant': {'palette': _choice(plant['palette'], PLANT_PALETTES, 'a paleta da planta')},
        'refresh': _number(value.get('refresh', DEFAULT_LAYOUT['refresh']), 'a atualização dos dados (s)', 10, 300),
        'tv': {'dwell': _number(tv['dwell'], 'o tempo por tela (s)', 5, 300),
               'idle': _number(tv['idle'], 'a retomada após o toque (s)', 5, 300),
               'autoplay': _flag(tv['autoplay'], 'rolagem automática'),
               'clock': _flag(tv['clock'], 'relógio'),
               'progress': _flag(tv['progress'], 'barra de progresso'),
               'showPlantQueue': _flag(tv['showPlantQueue'], 'mostrar fila na Planta 3D'),
               'showCostGroups': _flag(tv['showCostGroups'], 'mostrar grupos e desvios na TV'),
               'showCostEquipment': _flag(tv['showCostEquipment'], 'mostrar equipamentos mais caros na TV'),
               'playlist': _tv_playlist(tv['playlist']), 'playlist_version': TV_PLAYLIST_VERSION,
               'explicitPlaylist': _flag(tv.get('explicitPlaylist', False), 'programação explícita'),
               'profiles': _tv_profiles(tv.get('profiles', {})), 'cards': _cards(tv.get('cards'))},
    }


def current(config):
    """Aparência vigente dos cadastros (a padrão quando nada foi salvo)."""
    saved = config.get('layout') if isinstance(config, dict) else None
    normalized = normalize_layout(saved)
    saved_tv = (saved or {}).get('tv') or {}
    # A versão gravada distingue uma programação antiga de uma em que os pódios foram desmarcados.
    if 'playlist' in saved_tv and saved_tv.get('playlist_version') not in (2, 3, TV_PLAYLIST_VERSION):
        playlist = normalized['tv']['playlist']
        anchor = 'overview' if 'overview' in playlist else next((key for key in playlist if key in TV_CURVE_SECTIONS), None)
        if anchor:
            after = playlist.index(anchor) + 1
            playlist[after:after] = [key for key in TV_PODIUM_SECTIONS if key not in playlist]
    # Version 2 playlists retain custom order. Offer new sections adjacent to existing anchors.
    if 'playlist' in saved_tv and saved_tv.get('playlist_version') == 2:
        playlist = normalized['tv']['playlist']
        for anchor, additions in (('overview', ('labor', 'losses')), ('assets', ('permanence',))):
            if anchor in playlist:
                index = playlist.index(anchor) + 1
                playlist[index:index] = [key for key in additions if key not in playlist]
    return normalized
