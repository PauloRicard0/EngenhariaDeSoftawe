"""Nomes, posições e ilustrações da planta da oficina.

A planta é um conjunto de áreas retangulares (`zones`) numa grade. Cada área tem posição e tamanho em
unidades da grade (múltiplos de 0,25), e pode ser movida, redimensionada, repartida ou excluída pelo
editor. A planta padrão vem de `oficina-planta.json`; a versão editada fica nos cadastros do SQLite.
"""

from collections import Counter, defaultdict
import copy
import json
from pathlib import Path
import re

import standards


DEFAULT_PLANT = json.loads(Path(__file__).with_name('oficina-planta.json').read_text(encoding='utf-8'))
LAYOUT = DEFAULT_PLANT  # nome histórico; a tela lê a planta pelo estado (`plant`)

FIXTURES = {
    'floor': 'Piso livre', 'ramp': 'Rampa de lubrificação', 'bench': 'Bancada',
    'painting': 'Cabine de pintura', 'tires': 'Borracharia', 'blocked': 'Área indisponível', 'pcm': 'Prédio',
}
UNLINKED = ('blocked', 'pcm')  # estas áreas não recebem box
FONTS = {  # só pilhas locais: a rede da fábrica pode não ter acesso a fontes da internet
    'sans': 'Segoe UI, system-ui, sans-serif', 'condensed': 'Bahnschrift, "Arial Narrow", "Roboto Condensed", sans-serif',
    'humanist': 'Candara, Calibri, "Gill Sans", sans-serif', 'rounded': '"Trebuchet MS", "Segoe UI", sans-serif',
    'serif': 'Georgia, "Times New Roman", serif', 'mono': 'Consolas, "Cascadia Mono", monospace',
}
GRID_STEP = 0.25
MAX_ZONES = 80
MAX_COLUMNS, MAX_ROWS = 40, 8
HEX = re.compile(r'#[0-9a-fA-F]{6}')
SLUG = re.compile(r'[a-z0-9][a-z0-9-]{0,39}')
# Cores gerais da planta: 'auto' segue a paleta escolhida em Layout e aparência; um #RRGGBB vale para todos.
SCENE_COLORS = {
    'background': 'a cor de fundo', 'base': 'a cor da base', 'floor': 'a cor do piso', 'building': 'a cor do prédio',
    'structure': 'a cor das rampas e bancadas', 'blocked': 'a cor da área indisponível',
}
PALETTES = ('auto', 'system', 'blue', 'sand', 'graphite')
DEFAULT_STYLE = {**DEFAULT_PLANT['style'], 'palette': 'auto', **{key: 'auto' for key in SCENE_COLORS}}


def zones_of(plant=None):
    return (plant or DEFAULT_PLANT)['zones']


def positions(plant=None):
    """Áreas que aceitam box, por identificador."""
    return {zone['id']: zone for zone in zones_of(plant) if zone.get('fixture', 'floor') not in UNLINKED}


def name_key(value):
    return re.sub(r'[^a-z0-9]+', ' ', standards.fold(value)).strip()


def _tables(plant):
    """Índices de correspondência de nomes da planta informada."""
    available = positions(plant)
    groups, specific = defaultdict(list), {}
    for position, zone in available.items():
        if zone.get('box'):
            groups[zone['box']].append(position)
        for label in (position, zone['name']):
            specific[name_key(label)] = position
    canonical = {name_key(label): group for group in (*groups, *ALIASES)
                 for label in (group, *ALIASES.get(group, ()))}
    return available, groups, specific, canonical


ICONS = {
    'box': [
        ('42_area_vivencia', 'Área de vivência'),
        ('41_box_servico', 'Box de serviços'),
        ('27_box_mecanica', 'Mecânica'), ('28_box_eletrica', 'Elétrica'),
        ('29_box_caldeiraria', 'Caldeiraria'), ('30_box_lubrificacao', 'Lubrificação'),
        ('31_box_pintura', 'Pintura'), ('32_box_externo', 'Área externa'),
        ('33_box_caminhoes', 'Caminhões'), ('34_box_carretel', 'Carretel irrigador'),
        ('35_box_colhedora', 'Colhedoras'), ('36_box_motobomba', 'Motobombas'),
        ('37_box_maquinas', 'Máquinas agrícolas'), ('38_box_reboques', 'Reboques'),
        ('39_box_transbordos', 'Transbordos'), ('40_box_eletrobomba', 'Eletrobombas'),
        ('05_oficina_ar_condicionado', 'Ar-condicionado'), ('11_pit_stop_borracharia', 'Borracharia'),
    ],
    'fleet': [
        ('42_area_vivencia', 'Área de vivência', 'shelter'),
        ('43_aplicador_vinhaca_nonino', 'Aplicador de vinhaça Nonino', 'applicator'),
        ('44_tanque_vinhaca', 'Tanque de vinhaça', 'vinasse-tank'),
        ('01_colhedora_cana_john_deere', 'Colhedora de cana', 'combine'),
        ('02_motobomba_tca_10_12', 'Motobomba', 'pump'),
        ('03_transbordo_santa_izabel_22t', 'Transbordo', 'trailer'),
        ('04_caminhao_atego_2730_basculante', 'Caminhão basculante', 'truck'),
        ('06_pa_carregadeira_l60w', 'Pá carregadeira', 'loader'),
        ('07_motoniveladora_caterpillar', 'Motoniveladora', 'loader'),
        ('08_escavadeira_caterpillar', 'Escavadeira', 'loader'),
        ('09_carretel_irrigabras', 'Carretel irrigador', 'reel'),
        ('10_reboque_canavieiro', 'Reboque canavieiro', 'trailer'),
        ('12_eletrobomba_casa_vinhaca', 'Eletrobomba', 'pump'),
        ('13_trator_leve', 'Trator leve', 'tractor'),
        ('14_trator_medio', 'Trator médio', 'tractor'),
        ('15_trator_pesado', 'Trator pesado', 'tractor'),
        ('16_retroescavadeira', 'Retroescavadeira', 'loader'),
        ('17_pulverizador', 'Pulverizador', 'tractor'),
        ('18_carregadeira_cana', 'Carregadeira de cana', 'loader'),
        ('19_caminhao_bau', 'Caminhão baú', 'truck'),
        ('20_caminhao_pipa', 'Caminhão pipa', 'tanker'),
        ('21_caminhao_munck', 'Caminhão Munck', 'truck'),
        ('22_caminhao_prancha', 'Caminhão prancha', 'truck'),
        ('23_caminhao_comboio', 'Caminhão comboio', 'tanker'),
        ('24_caminhao_calda', 'Caminhão de calda', 'tanker'),
        ('25_caminhao_servico', 'Caminhão de serviço', 'truck'),
        ('26_equipamento_servico', 'Equipamento de serviço', 'generic'),
    ],
}

# Formatos 3D dos equipamentos na Oficina. A chave é a mesma usada por static/office.js e static/office-shapes.js.
MODELS = [
    ('tractor', 'Trator'), ('truck', 'Caminhão carroceria'), ('tanker', 'Caminhão tanque'),
    ('trailer', 'Reboque e transbordo'), ('loader', 'Carregadeira e escavadeira'), ('combine', 'Colhedora'),
    ('pump', 'Bomba'), ('reel', 'Carretel irrigador'), ('car', 'Veículo leve'),
    ('bike', 'Motocicleta'), ('generic', 'Equipamento genérico'),
    ('shelter', 'Área de vivência'), ('applicator', 'Aplicador de vinhaça Nonino'),
    ('vinasse-tank', 'Tanque de vinhaça sobre carreta'),
]
MAX_LOOK_CLASSES = 200


MAX_CUSTOM_MODELS = 40
CUSTOM_MODEL = re.compile(r'c-[a-z0-9-]{1,40}')


def model(value, custom=()):
    if value in ('', None):
        return ''
    if not isinstance(value, str) or not (any(item[0] == value for item in MODELS) or value in custom):
        raise ValueError('Selecione um formato 3D da lista.')
    return value


def custom_models(value):
    """Formatos 3D próprios: um formato do catálogo como base, com cor e proporções próprias."""
    if value in (None, ''):
        return []
    if not isinstance(value, list) or len(value) > MAX_CUSTOM_MODELS:
        raise ValueError(f'Informe no máximo {MAX_CUSTOM_MODELS} formatos próprios.')
    result, seen = [], set()
    for item in value:
        if not isinstance(item, dict):
            raise ValueError('Formato 3D próprio inválido.')
        ident = item.get('id')
        if not isinstance(ident, str) or not CUSTOM_MODEL.fullmatch(ident) or ident in seen:
            raise ValueError('Identificador de formato próprio inválido.')
        seen.add(ident)
        label = ' '.join(str(item.get('label') or '').split())
        if not label or len(label) > 40:
            raise ValueError('Dê um nome de até 40 caracteres ao formato.')
        base = model(item.get('base'))
        if not base:
            raise ValueError(f'Escolha o formato de base de "{label}".')
        color = str(item.get('color') or '')
        if not re.fullmatch(r'#[0-9a-fA-F]{6}', color):
            raise ValueError(f'Escolha a cor de "{label}".')
        scale = item.get('scale')
        if (not isinstance(scale, list) or len(scale) != 3 or
                any(isinstance(v, bool) or not isinstance(v, (int, float)) or not 0.5 <= v <= 2.5 for v in scale)):
            raise ValueError(f'As proporções de "{label}" devem ficar entre 0,5 e 2,5.')
        result.append(dict(id=ident, label=label, base=base, color=color.lower(), scale=[round(float(v), 2) for v in scale]))
    return result


def normalize_looks(value, assets=()):
    """Valida os ícones e formatos 3D definidos por classe de equipamento.

    A frota continua podendo ter uma escolha própria (ela vale mais que a da classe). Classe sem escolha não é gravada.
    `assets` são os ícones próprios enviados (office_assets); `models` são os formatos 3D próprios.
    """
    if value in (None, ''):
        return {'classes': {}}
    models = custom_models(value.get('models')) if isinstance(value, dict) else []
    custom = {item['id'] for item in models}
    classes = value.get('classes') if isinstance(value, dict) else None
    if not isinstance(classes, dict):
        raise ValueError('Configuração de ícones e formatos inválida.')
    if len(classes) > MAX_LOOK_CLASSES:
        raise ValueError(f'Informe no máximo {MAX_LOOK_CLASSES} classes.')
    result = {}
    for name, item in classes.items():
        label = ' '.join(name.split()) if isinstance(name, str) else ''
        if not label or len(label) > 80 or any(ord(char) < 32 for char in label):
            raise ValueError('Confira o nome da classe de equipamento.')
        if not isinstance(item, dict):
            raise ValueError('Configuração de ícones e formatos inválida.')
        chosen = {'icon': icon(item.get('icon'), 'fleet', assets), 'model': model(item.get('model'), custom)}
        if chosen['icon'] or chosen['model']:
            result[label] = {key: val for key, val in chosen.items() if val}
    looks = {'classes': dict(sorted(result.items()))}
    if models:
        looks['models'] = models
    return looks


ALIASES = {
    'Lubrificação': ('Rampa de lubrificação',),
    'Ar-condicionado': ('Ar condicionado',),
    'Reboques': ('Reboque', 'Reboques canavieiros'),
    'Veículos leves': ('Veículo leve',),
    'Caminhões': ('Caminhão',),
    'Máquinas agrícolas': ('Máquinas', 'Máquina agrícola'),
    'Motocicletas': ('Motocicleta', 'Motos'),
    'Carretel irrigador': ('Carretel', 'Carretéis'),
    'Motobomba': ('Motobombas',),
    'Transbordo': ('Transbordos',),
    'Colhedoras': ('Colhedora', 'Colheitadeiras'),
    'Eletrobomba': ('Eletrobombas',),
    'Área externa': ('Externo', 'Pátio externo'),
}


def box_suggestion(box, plant=None, *, tables=None):
    available, groups, specific, canonical = tables if tables is not None else _tables(plant)
    key = name_key(box['id'])
    if key in specific:
        position = specific[key]
        return available[position]['name'], [position]
    group = canonical.get(key)
    return group or '', groups.get(group, [])


def box_label(value, plant=None, *, tables=None):
    name = standards.text(value, 'o nome de exibição do box', style='title')
    return box_suggestion({'id': name}, plant, tables=tables)[0] or name


def box_defaults(boxes, plant=None):
    """Completa a apresentação e só vincula posições legadas com correspondência exclusiva.

    Posições que não existem mais na planta editada são retiradas do box: o box continua cadastrado, sem posição.
    """
    tables = _tables(plant)
    available = tables[0]
    result = [dict(box) for box in boxes]
    for box in result:
        if 'positions' in box:
            box['positions'] = [position for position in box['positions'] if position in available]
    occupied = {position for box in result for position in box.get('positions', [])}
    suggestions = [box_suggestion(box, plant, tables=tables) for box in result]
    for single in (True, False):
        proposals = [(index, found) for index, (_, found) in enumerate(suggestions)
                     if 'positions' not in result[index] and found and (len(found) == 1) == single]
        claims = Counter(position for _, found in proposals for position in found if position not in occupied)
        for index, found in proposals:
            matched = [position for position in found if position not in occupied and claims[position] == 1]
            if matched:
                result[index]['positions'] = matched
        occupied.update(claims)
    for box, (recommended, _) in zip(result, suggestions):
        if standards.squash(box.get('name')):
            box['name'] = box_label(box['name'], plant, tables=tables)
        else:
            linked = [available[position] for position in box.get('positions', []) if position in available]
            groups = {zone.get('box') for zone in linked}
            name = recommended or (linked[0]['name'] if len(linked) == 1 else
                                   next(iter(groups)) if len(groups) == 1 else standards.display_name(box['id'], 'title'))
            box['name'] = name
    return result


def icon(value, kind, assets=()):
    if value in ('', None):
        return ''
    if not isinstance(value, str) or not (any(item[0] == value for item in ICONS[kind]) or value in assets):
        raise ValueError('Selecione um ícone do catálogo da oficina.')
    return value


def _number(value, label, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value:
        raise ValueError(f'Informe {label} como número.')
    if not low <= value <= high:
        raise ValueError(f'{label[0].upper() + label[1:]} deve ficar entre {low:g} e {high:g}.')
    snapped = round(value / GRID_STEP) * GRID_STEP
    if abs(snapped - value) > 1e-6:
        raise ValueError(f'{label[0].upper() + label[1:]} usa múltiplos de {GRID_STEP:g} da grade.')
    return int(snapped) if snapped == int(snapped) else snapped


def _color(value, label, allow_auto=True):
    if value in ('', None) or (allow_auto and value == 'auto'):
        return 'auto' if allow_auto else ''
    if not isinstance(value, str) or not HEX.fullmatch(value):
        raise ValueError(f'Informe {label} no formato #RRGGBB.')
    return value.lower()


def normalize_style(value):
    """Estilo dos textos e das placas da planta 3D."""
    value = {**DEFAULT_STYLE, **(value if isinstance(value, dict) else {})}
    font = value['font']
    if font not in FONTS:
        raise ValueError('Escolha uma fonte da lista.')
    if value['weight'] not in (500, 600, 700, 800, 900):
        raise ValueError('Escolha um peso de fonte da lista.')
    flags = ('uppercase', 'plates', 'percent', 'technicians', 'machines', 'shadows')
    if any(type(value[flag]) is not bool for flag in flags):
        raise ValueError('Confira as opções de exibição da planta.')
    if value['palette'] not in PALETTES:
        raise ValueError('Escolha uma paleta da lista.')
    scale = value['scale']
    if isinstance(scale, bool) or not isinstance(scale, (int, float)) or not 0.6 <= scale <= 1.8:
        raise ValueError('O tamanho do texto deve ficar entre 60% e 180%.')
    return {'font': font, 'weight': value['weight'], 'scale': round(float(scale), 2),
            'color': _color(value['color'], 'a cor do texto'), 'outline': _color(value['outline'], 'a cor do contorno'),
            'palette': value['palette'], **{key: _color(value[key], label) for key, label in SCENE_COLORS.items()},
            **{flag: value[flag] for flag in flags}}


def normalize_plant(value):
    """Valida a planta editada: áreas dentro da grade, sem sobreposição e com identificadores únicos."""
    if not isinstance(value, dict) or not isinstance(value.get('zones'), list):
        raise ValueError('Planta inválida: envie a lista de áreas.')
    raw = value['zones']
    if not 1 <= len(raw) <= MAX_ZONES:
        raise ValueError(f'A planta aceita de 1 a {MAX_ZONES} áreas.')
    icons = {item[0] for item in ICONS['box']}
    zones, seen = [], set()
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError('Área da planta inválida.')
        ident = item.get('id')
        if not isinstance(ident, str) or not SLUG.fullmatch(ident):
            raise ValueError('Identificador de área inválido. Use letras minúsculas, números e hífen.')
        if ident in seen:
            raise ValueError(f'O identificador {ident} está repetido na planta.')
        seen.add(ident)
        fixture = item.get('fixture') or 'floor'
        if fixture not in FIXTURES:
            raise ValueError('Escolha um tipo de área da lista.')
        zone = {'id': ident, 'name': standards.text(item.get('name'), 'o nome da área', limit=40),
                'x': _number(item.get('x'), 'a coluna da área', 0, MAX_COLUMNS - 0.5),
                'y': _number(item.get('y'), 'a fileira da área', 0, MAX_ROWS - 0.5),
                'w': _number(item.get('w'), 'a largura da área', 0.5, 12),
                'h': _number(item.get('h'), 'a profundidade da área', 0.5, MAX_ROWS), 'fixture': fixture}
        if zone['x'] + zone['w'] > MAX_COLUMNS or zone['y'] + zone['h'] > MAX_ROWS:
            raise ValueError(f'A área {zone["name"]} ultrapassa o limite da planta.')
        for field in ('box', 'kind'):
            text = standards.text(item.get(field), 'o texto da área', limit=standards.MAX_NAME, required=False)
            if text and fixture not in UNLINKED:
                zone[field] = text
        if item.get('icon') and fixture not in UNLINKED:
            if item['icon'] not in icons:
                raise ValueError('Selecione um ícone do catálogo da oficina.')
            zone['icon'] = item['icon']
        tint = _color(item.get('color'), 'a cor da área', allow_auto=False)
        if tint:
            zone['color'] = tint
        label = item.get('label')
        if isinstance(label, dict) and (label.get('show') is False or label.get('scale') not in (None, 1)):
            show, scale = label.get('show', True), label.get('scale', 1)
            if type(show) is not bool or isinstance(scale, bool) or not isinstance(scale, (int, float)) or not 0.5 <= scale <= 2:
                raise ValueError('Confira o rótulo da área.')
            zone['label'] = {'show': show, 'scale': round(float(scale), 2)}
        zones.append(zone)
    for index, a in enumerate(zones):
        for b in zones[index + 1:]:
            if a['x'] < b['x'] + b['w'] and b['x'] < a['x'] + a['w'] and a['y'] < b['y'] + b['h'] and b['y'] < a['y'] + a['h']:
                raise ValueError(f'As áreas {a["name"]} e {b["name"]} se sobrepõem. Mova ou redimensione uma delas.')
    columns = max(zone['x'] + zone['w'] for zone in zones)
    blocks, ids = [], set()
    for block in (value.get('blocks') if isinstance(value.get('blocks'), list) else []) or []:
        if not isinstance(block, dict) or len(blocks) >= 6:
            raise ValueError('Confira os blocos da planta (até 6).')
        ident = block.get('id')
        if not isinstance(ident, str) or not SLUG.fullmatch(ident.lower()) or ident in ids:
            raise ValueError('Identificador de bloco inválido ou repetido.')
        ids.add(ident)
        x0 = _number(block.get('x0'), 'o início do bloco', 0, MAX_COLUMNS)
        x1 = _number(block.get('x1'), 'o fim do bloco', 0, MAX_COLUMNS)
        if x0 >= x1:
            raise ValueError('O bloco precisa terminar depois do início.')
        blocks.append({'id': ident, 'label': standards.text(block.get('label'), 'o nome do bloco', limit=30), 'x0': x0, 'x1': x1})
    return {'version': 2, 'blocks': blocks, 'style': normalize_style(value.get('style')), 'zones': zones,
            'columns': columns}


def plant_of(config):
    """Planta vigente: a editada, quando existir, ou a padrão."""
    saved = config.get('plant') if isinstance(config, dict) else None
    return copy.deepcopy(saved) if saved else copy.deepcopy(DEFAULT_PLANT)
