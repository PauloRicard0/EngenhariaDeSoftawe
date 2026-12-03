"""Confiabilidade a partir das ordens de serviço importadas: MTBF, MTTR, disponibilidade e backlog.

Origem: a planilha de O.S. do sistema da oficina (uma linha por O.S.: código, equipamento, oficina, motivo, agente,
datas de entrada, comunicação, previsão e saída, observação). A importação é aditiva e idempotente: uma O.S. já
importada é atualizada pelo arquivo mais novo; O.S. ausentes no arquivo continuam guardadas (um arquivo pode cobrir
só um período). Nada aqui altera reforma, baseline, apontamentos ou custos.

Metodologia (documentada na tela e em `METHOD`):

* Tempo calendário: 24 h por dia por equipamento, no período escolhido (o mesmo critério do painel em Power BI).
* Tempo parado: união dos intervalos das O.S. que contam como parada (entrada → saída; O.S. aberta vai até agora),
  recortada ao período. Duas O.S. abertas ao mesmo tempo no mesmo equipamento **não** somam duas vezes.
* Falhas: eventos vinculados explicitamente; sem vínculo, uma O.S. por evento. Só inícios no período contam no MTBF.
* MTBF = (tempo calendário − tempo parado) ÷ falhas. MTTR usa eventos encerrados no período; a coorte antiga é opcional.
* Disponibilidade = (tempo calendário − tempo parado) ÷ tempo calendário.
* Backlog: O.S. sem saída (abertas) e comunicadas sem entrada, com horas de backlog lidas da observação.
"""
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import hashlib
import json
import re

from excel_preview import clean, normalized
from standards import accentuate, display_name, fold
import reliability_contracts as contracts

SCHEMA = '''
CREATE TABLE IF NOT EXISTS work_order_batch (
 id INTEGER PRIMARY KEY, stamp TEXT NOT NULL, author TEXT NOT NULL, digest TEXT NOT NULL,
 sheet TEXT NOT NULL, rows INTEGER NOT NULL, inserted INTEGER NOT NULL, updated INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS work_order (
 os TEXT PRIMARY KEY, equipment TEXT NOT NULL, workshop TEXT NOT NULL, motive TEXT NOT NULL, agent TEXT NOT NULL,
 entered TEXT, communicated TEXT, forecast TEXT, closed TEXT, system TEXT NOT NULL, cause TEXT NOT NULL,
 backlog_hours REAL NOT NULL, notes TEXT NOT NULL, batch INTEGER NOT NULL REFERENCES work_order_batch(id)
);
CREATE INDEX IF NOT EXISTS work_order_equipment ON work_order(equipment, entered);
CREATE TABLE IF NOT EXISTS work_order_settings (id INTEGER PRIMARY KEY CHECK (id=1), data TEXT NOT NULL);
'''

FIELDS = {
    'os': ('Cod O.S.', 'Código O.S.', 'Codigo OS', 'O.S.', 'OS', 'Ordem de Serviço', 'Número OS', 'Num OS', 'Nº OS'),
    'equipment': ('Cod.Eqp/CC/Agd', 'Equipamento', 'Frota', 'Cod Equipamento', 'Código Equipamento', 'Cod. Equipamento', 'TAG'),
    'workshop': ('Oficina', 'Setor', 'Local'),
    'motive': ('Motivo', 'Tipo de Manutenção', 'Tipo Manutenção', 'Tipo'),
    'agent': ('Cab. - Agente', 'Agente', 'Cab Agente', 'Causa', 'Agente Causador'),
    'entered': ('Data de Entrada', 'Entrada', 'Data Entrada', 'Início', 'Data Início'),
    'communicated': ('Data de Comunicação', 'Comunicação', 'Data Comunicação', 'Abertura', 'Data de Abertura'),
    'forecast': ('Data de Previsão', 'Previsão', 'Data Previsão'),
    'closed': ('Data de Saída', 'Saída', 'Data Saída', 'Encerramento', 'Data de Encerramento', 'Fim'),
    'notes': ('Observação', 'Observações', 'Obs', 'Obs.'),
}
REQUIRED = ('os', 'equipment')
ALIASES = {field: {normalized(name) for name in names} for field, names in FIELDS.items()}
HEADER_ROWS = 20
MAX_ROWS = 60_000
MAX_ISSUES = 20
LIMITS = dict(os=40, equipment=40, workshop=80, motive=80, agent=80, notes=1000)

# Categorias de motivo. A ordem importa: a primeira regra que casa vence.
CATEGORIES = ('falha', 'corretiva_planejada', 'preventiva', 'reforma', 'outro')
CATEGORY_LABELS = {'falha': 'Corretiva não planejada (falha)', 'corretiva_planejada': 'Corretiva planejada',
                   'preventiva': 'Preventiva', 'reforma': 'Reforma / entressafra', 'outro': 'Outros motivos'}
CATEGORY_RULES = (
    ('reforma', ('REFORMA', 'ENTRESSAFRA')),
    ('falha', ('NAO PLANEJADA', 'NÃO PLANEJADA', 'EMERGENC', 'QUEBRA')),
    ('preventiva', ('PREVENTIVA', 'PREDITIVA', 'INSPECAO', 'LUBRIFICACAO PROGRAMADA')),
    ('corretiva_planejada', ('CORRETIVA',)),
)
def labels(options):
    return {**CATEGORY_LABELS, **options.get('category_labels', {})}


DEFAULT_SETTINGS = {
    **contracts.DEFAULTS,
    'category_labels': {},
    'motive_categories': {},
    'coverage_start': '', 'coverage_end': '', 'fleet_periods': '',
    'failure': ['falha'],                                          # o que conta como falha no MTBF/MTTR
    'downtime': ['falha', 'corretiva_planejada', 'preventiva'],   # o que conta como tempo parado
    'target_availability': 80.0,                                   # meta (%), a mesma do painel em Power BI
    'universe': 'registered',                                      # relatório PCM: cadastro com evidência no período
}
OBSERVATION_KEYS = {
    'system': ('SISTEMA COMPROMETIDO',),
    'cause': ('CAUSA DA FALHA',),
    'backlog': ('BACKLOG(HH)', 'BACKLOG (HH)', 'BACKLOG'),
}
_STOP = re.compile(r'(RESPONSAVEL PELA MANUTENCAO|RESPONSÁVEL PELA MANUTENÇÃO|SISTEMA COMPROMETIDO|CAUSA DA FALHA|SC/AF|'
                   r'LOCAL/FAZENDA|BACKLOG\s*\(HH\)|STATUS DA ATIVIDADE|PRIORIZACAO|PRIORIZAÇÃO|OBS\.)\s*:', re.IGNORECASE)
AGING = ((1, '0 a 1 dia'), (5, '2 a 5 dias'), (15, '6 a 15 dias'), (25, '16 a 25 dias'), (None, 'Mais de 25 dias'))
METHOD = contracts.method(DEFAULT_SETTINGS)


def ensure(db):
    db.executescript(SCHEMA)


# ----------------------------------------------------------------------------------------------- leitura da planilha
def moment(value):
    """Data e hora local em AAAA-MM-DDTHH:MM, ou '' quando vazio. Aceita datetime, data e texto dd/mm/aaaa hh:mm."""
    if value is None or value == '':
        return ''
    if isinstance(value, datetime):
        return value.replace(tzinfo=None).isoformat(timespec='minutes')
    if hasattr(value, 'isoformat') and not isinstance(value, str):      # date
        return value.isoformat() + 'T00:00'
    text = clean(value)
    if not text:
        return ''
    match = re.fullmatch(r'(\d{1,2})/(\d{1,2})/(\d{4})(?:\s+(\d{1,2}):(\d{2})(?::\d{2})?)?', text)
    if match:
        d, m, y, hh, mm = match.groups()
        return datetime(int(y), int(m), int(d), int(hh or 0), int(mm or 0)).isoformat(timespec='minutes')
    try:
        return datetime.fromisoformat(text.replace(' ', 'T')).replace(tzinfo=None).isoformat(timespec='minutes')
    except ValueError:
        raise ValueError('data inválida: ' + text[:30]) from None


def code(value, limit):
    text = clean(value)
    return text[:limit]


def label(value, limit=80):
    """Oficina, motivo e agente chegam em MAIÚSCULAS sem acento: padroniza para exibição (Oficina de Caminhões)."""
    text = clean(value)
    return accentuate(display_name(text))[:limit] if text else 'Não informado'


def observation(text):
    """Extrai os campos que o sistema de O.S. grava dentro da observação ("SISTEMA COMPROMETIDO: … CAUSA DA FALHA: …")."""
    found = {}
    marks = [(m.start(), m.end(), m.group(1).upper()) for m in _STOP.finditer(text or '')]
    for index, (start, end, key) in enumerate(marks):
        value = (text[end:marks[index + 1][0]] if index + 1 < len(marks) else text[end:]).strip(' .:-')
        plain = key.replace('Ç', 'C').replace('Ã', 'A').replace('Á', 'A')
        for field, keys in OBSERVATION_KEYS.items():
            if any(plain.startswith(k.replace('Ç', 'C').replace('Ã', 'A')) for k in keys) and field not in found:
                found[field] = value
    hours = 0.0
    raw = found.get('backlog', '')
    match = re.match(r'\s*(\d{1,4})(?::(\d{1,2}))?', raw or '')
    if match:
        hours = int(match.group(1)) + (int(match.group(2) or 0) / 60)
    return dict(system=label(found.get('system', '')), cause=label(found.get('cause', '')), backlog_hours=round(hours, 2))


def read_workbook(workbook):
    """Primeira aba com as colunas de O.S. Devolve as linhas válidas e os problemas encontrados."""
    for sheet in workbook.worksheets:
        rows = sheet.iter_rows(values_only=True)
        header, columns = None, {}
        for number, row in enumerate(rows, 1):
            names = [normalized(cell) for cell in row]
            found = {}
            for field, aliases in ALIASES.items():
                for index, name in enumerate(names):
                    if name in aliases and field not in found:
                        found[field] = index
            if all(field in found for field in REQUIRED) and ('entered' in found or 'communicated' in found):
                header, columns = number, found
                break
            if number >= HEADER_ROWS:
                break
        if header is not None:
            return read_rows(rows, columns, header, sheet.title)
    raise ValueError('Não encontrei as colunas de O.S. Confira o cabeçalho: Cod O.S., Cod.Eqp/CC/Agd (ou Equipamento) e '
                     'Data de Entrada (ou Data de Comunicação).')


def read_rows(rows, columns, header, title):
    orders, issues, skipped, repeated = {}, [], 0, 0
    for number, row in enumerate(rows, header + 1):
        if number - header > MAX_ROWS:
            raise ValueError(f'A planilha tem mais de {MAX_ROWS:,} linhas. Divida o arquivo por período.'.replace(',', '.'))
        cells = {field: (row[index] if index < len(row) else None) for field, index in columns.items()}
        if not any(clean(value) for value in cells.values()):
            continue
        problem = None
        try:
            order = dict(os=code(cells.get('os'), LIMITS['os']), equipment=code(cells.get('equipment'), LIMITS['equipment']),
                         workshop=label(cells.get('workshop'), LIMITS['workshop']),
                         motive=label(cells.get('motive'), LIMITS['motive']),
                         agent=label(cells.get('agent'), LIMITS['agent']),
                         entered=moment(cells.get('entered')), communicated=moment(cells.get('communicated')),
                         forecast=moment(cells.get('forecast')), closed=moment(cells.get('closed')),
                         notes=clean(cells.get('notes'))[:LIMITS['notes']])
        except ValueError as error:
            order, problem = None, str(error)
        if order and not order['os']:
            problem = 'sem número de O.S.'
        elif order and not order['equipment']:
            problem = 'sem código de equipamento'
        elif order and not (order['entered'] or order['communicated']):
            problem = 'sem data de entrada nem de comunicação'
        elif order and order['entered'] and order['closed'] and order['closed'] < order['entered']:
            problem = 'saída antes da entrada'
        if problem:
            skipped += 1
            if len(issues) < MAX_ISSUES:
                issues.append(f'Linha {number}: {problem}; ignorada.')
            continue
        order.update(observation(order['notes']))
        if order['os'] in orders:
            repeated += 1        # o mesmo arquivo repete a O.S.: vale a última linha (a mais recente no relatório)
        orders[order['os']] = order
    if not orders:
        raise ValueError('A planilha não tem O.S. válidas.')
    if repeated:
        issues.append(f'{repeated} O.S. repetida(s) no arquivo: valeu a última linha de cada uma.')
    return dict(orders=list(orders.values()), issues=issues, skipped=skipped, sheet=title)


# --------------------------------------------------------------------------------------------- gravação e leitura
def settings(db):
    row = db.execute('SELECT data FROM work_order_settings WHERE id=1').fetchone()
    saved = json.loads(row[0]) if row else {}
    return {**DEFAULT_SETTINGS, **{k: v for k, v in saved.items() if k in DEFAULT_SETTINGS}, 'universe': 'registered'}


def date_bounds(first, last):
    try:
        begin = datetime.strptime(first, '%Y-%m-%d') if first else datetime.min
        finish = datetime.strptime(last, '%Y-%m-%d') + timedelta(days=1) if last else datetime.max
    except (ValueError, OverflowError, TypeError):
        raise ValueError('Informe datas válidas no formato AAAA-MM-DD.') from None
    if begin >= finish:
        raise ValueError('A data final deve ser igual ou posterior à inicial.')
    return begin, finish


def fleet_periods(text):
    periods = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        fields = [field.strip() for field in line.split(';')]
        if len(fields) != 3 or not fields[0] or fields[0] in periods or not any(fields[1:]):
            raise ValueError('Use uma linha por frota: código;primeiro dia ativo;último dia ativo.')
        periods[fields[0]] = date_bounds(*fields[1:])
    return periods


def normalize_settings(value):
    if not isinstance(value, dict):
        raise ValueError('Configuração de confiabilidade inválida.')
    result = {}
    aliases = value.get('category_labels', {})
    if not isinstance(aliases, dict) or any(k not in CATEGORIES or not isinstance(v, str) or len(v.strip()) > 48 for k,v in aliases.items()):
        raise ValueError('Use nomes de até 48 caracteres para as categorias cadastradas.')
    result['category_labels'] = {k:v.strip() for k,v in aliases.items() if v.strip()}
    mappings = value.get('motive_categories', {})
    if not isinstance(mappings, dict) or len(mappings) > 2000:
        raise ValueError('Informe até 2.000 motivos para classificação.')
    normalized = {}
    result['motive_categories'] = {}
    for motive, kind in mappings.items():
        if not isinstance(motive, str) or not motive.strip() or len(motive) > 160 or kind not in CATEGORIES:
            raise ValueError('Classifique cada motivo em uma categoria válida.')
        key = fold(motive).strip().upper()
        if key in normalized and normalized[key] != kind:
            raise ValueError('O mesmo motivo possui classificações diferentes.')
        normalized[key] = kind
        result['motive_categories'][motive.strip()] = kind
    if len({name.casefold() for name in labels(result).values()}) != len(CATEGORIES):
        raise ValueError('Use um nome diferente para cada categoria.')
    for key in ('failure', 'downtime'):
        items = value.get(key)
        if not isinstance(items, list) or any(item not in CATEGORIES for item in items):
            raise ValueError('Escolha as categorias da lista.')
        result[key] = [item for item in CATEGORIES if item in items]
    if not result['failure']:
        raise ValueError('Marque pelo menos uma categoria como falha.')
    try:
        target = float(str(value.get('target_availability')).replace(',', '.'))
    except ValueError:
        raise ValueError('Informe a meta de disponibilidade em %.') from None
    if not 0 < target <= 100:
        raise ValueError('A meta de disponibilidade deve ficar entre 0 e 100%.')
    result['target_availability'] = round(target, 1)
    for key in ('coverage_start', 'coverage_end', 'fleet_periods'):
        result[key] = value.get(key, '')
        if not isinstance(result[key], str):
            raise ValueError('Configuração de cobertura inválida.')
    if bool(result['coverage_start']) != bool(result['coverage_end']):
        raise ValueError('Informe início e fim da cobertura confirmada.')
    date_bounds(result['coverage_start'], result['coverage_end'])
    fleet_periods(result['fleet_periods'])
    result.update(contracts.normalize(value))
    result['universe'] = 'registered'
    return result


def validate_settings(db, before, value):
    data = normalize_settings({**before, **value} if isinstance(value, dict) else value)
    source = {row['os']:row['equipment'] for row in db.execute('SELECT os,equipment FROM work_order')}
    unknown = set(data['failure_events'])-set(source)
    if unknown:
        raise ValueError('Há vínculo de evento para O.S. não importada: '+', '.join(sorted(unknown)[:5])+'.')
    event_fleets = defaultdict(set)
    for order,event in data['failure_events'].items():
        event_fleets[event].add(source[order])
    if any(len(fleets)>1 for fleets in event_fleets.values()):
        raise ValueError('Um evento de falha deve conter O.S. de uma única frota.')
    if data['coverage_start'] and not data['coverage_fleets']:
        raise ValueError('Informe as frotas cuja cobertura integral foi conferida; o intervalo não vale automaticamente para novos cadastros.')
    return data


def save_settings(db, value):
    before = settings(db)
    data = validate_settings(db, before, value)
    # Audit provenance is stamped by the server, never accepted from a submitted form.
    data['coverage_confirmed_at'] = before.get('coverage_confirmed_at','')
    data['coverage_batch'] = before.get('coverage_batch')
    coverage_changed = any(data.get(key)!=before.get(key) for key in ('coverage_start','coverage_end','coverage_fleets','fleet_periods'))
    if coverage_changed or value.get('confirm_coverage') is True:
        batch = db.execute('SELECT id FROM work_order_batch ORDER BY id DESC LIMIT 1').fetchone()
        data['coverage_batch'] = batch[0] if batch and data['coverage_start'] else None
        data['coverage_confirmed_at'] = datetime.now(timezone.utc).isoformat(timespec='seconds') if data['coverage_start'] else ''
    db.execute('INSERT INTO work_order_settings(id,data) VALUES(1,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data',
               (json.dumps(data, ensure_ascii=False),))
    return data


def review(db, data):
    known = {row[0]: tuple(row[1:]) for row in db.execute(
        'SELECT os,equipment,entered,closed,motive FROM work_order')}
    inserted = updated = same = 0
    for order in data['orders']:
        old = known.get(order['os'])
        if old is None:
            inserted += 1
        elif old != (order['equipment'], order['entered'] or None, order['closed'] or None, order['motive']):
            updated += 1
        else:
            same += 1
    options = settings(db)
    categories = Counter(category(order['motive'], options) for order in data['orders'])
    dates = sorted(order['entered'] or order['communicated'] for order in data['orders'])
    return dict(sheet=data['sheet'], rows=len(data['orders']), inserted=inserted, updated=updated, unchanged=same,
                skipped=data['skipped'], issues=data['issues'], first=dates[0][:10], last=dates[-1][:10],
                equipment=len({order['equipment'] for order in data['orders']}),
                open=sum(1 for order in data['orders'] if not order['closed']),
                categories={CATEGORY_LABELS[key]: categories.get(key, 0) for key in CATEGORIES if categories.get(key)},
                motives=sorted(Counter(order['motive'] for order in data['orders']).items(), key=lambda kv: -kv[1])[:12])


def review_token(digest, summary):
    return hashlib.sha256((digest + json.dumps(summary, sort_keys=True, ensure_ascii=False)).encode()).hexdigest()


def import_orders(db, data, author, stamp, digest, summary):
    batch = db.execute('INSERT INTO work_order_batch(stamp,author,digest,sheet,rows,inserted,updated) VALUES(?,?,?,?,?,?,?)',
                       (stamp, author, digest, data['sheet'], summary['rows'], summary['inserted'], summary['updated'])).lastrowid
    db.executemany('''INSERT INTO work_order(os,equipment,workshop,motive,agent,entered,communicated,forecast,closed,system,cause,
                      backlog_hours,notes,batch) VALUES(:os,:equipment,:workshop,:motive,:agent,:entered,:communicated,:forecast,
                      :closed,:system,:cause,:backlog_hours,:notes,:batch)
                      ON CONFLICT(os) DO UPDATE SET equipment=excluded.equipment,workshop=excluded.workshop,motive=excluded.motive,
                      agent=excluded.agent,entered=excluded.entered,communicated=excluded.communicated,forecast=excluded.forecast,
                      closed=excluded.closed,system=excluded.system,cause=excluded.cause,backlog_hours=excluded.backlog_hours,
                      notes=excluded.notes,batch=excluded.batch''',
                   [{**order, 'entered': order['entered'] or None, 'communicated': order['communicated'] or None,
                     'forecast': order['forecast'] or None, 'closed': order['closed'] or None, 'batch': batch}
                    for order in data['orders']])
    return batch


def clear(db):
    removed = db.execute('SELECT COUNT(*) FROM work_order').fetchone()[0]
    db.execute('DELETE FROM work_order')
    db.execute('DELETE FROM work_order_batch')
    save_settings(db, {**settings(db), 'coverage_start':'', 'coverage_end':'', 'coverage_fleets':[], 'failure_events':{}})
    return removed


def orders(db):
    return [dict(row) for row in db.execute('SELECT * FROM work_order')]


def batches(db, limit=5):
    return [dict(row) for row in db.execute('SELECT id,stamp,author,sheet,rows,inserted,updated FROM work_order_batch '
                                            'ORDER BY id DESC LIMIT ?', (limit,))]


# ------------------------------------------------------------------------------------------------------- cálculo
def category(motive, options=None):
    text = fold(motive).upper()
    for name, kind in (options or {}).get('motive_categories', {}).items():
        if fold(name).strip().upper() == text.strip():
            return kind
    plain = text.replace('Ã', 'A')
    for key, words in CATEGORY_RULES:
        if any(fold(word).upper() in plain for word in words):
            return key
    return 'outro'


def motive_summary(rows, options):
    """Editable classification inventory; never changes imported source text."""
    mapped = {fold(name).strip().upper() for name in options.get('motive_categories', {})}
    counts = Counter(row.get('motive') or '' for row in rows)
    return [dict(motive=motive, category=category(motive, options), count=count,
                 override=fold(motive).strip().upper() in mapped,
                 default_category=category(motive))
            for motive, count in sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))]


def parse(value):
    return datetime.fromisoformat(value) if value else None


def merge(intervals):
    """União de intervalos [início, fim): devolve a lista sem sobreposição e as horas que se sobrepunham."""
    result, overlap = [], 0.0
    for start, end in sorted(intervals):
        if result and start < result[-1][1]:
            overlap += (min(end, result[-1][1]) - start).total_seconds() / 3600
            result[-1] = (result[-1][0], max(result[-1][1], end))
        else:
            result.append((start, end))
    return result, overlap


def hours(intervals, start, end):
    total = 0.0
    for a, b in intervals:
        a, b = max(a, start), min(b, end)
        if b > a:
            total += (b - a).total_seconds() / 3600
    return total


def ratio(a, b):
    return round(a / b, 2) if b else None


def compute(rows, options, now, *, start, end, equipment_meta=None, filters=None):
    """Indicadores do período [start, end) para as O.S. e o filtro escolhidos. Tudo em horas e em %."""
    options = {**DEFAULT_SETTINGS, **options}
    meta = equipment_meta or {}
    filters = filters or {}
    failure, downtime = set(options['failure']), set(options['downtime'])
    excluded_groups = set(filters.get('exclude_groups') or [])
    end = min(end, now) if end > now else end

    def wanted(order):
        info = meta.get(order['equipment'], {})
        return ((info.get('group') or 'Sem grupo') not in excluded_groups and
                (not filters.get('workshop') or order['workshop'] == filters['workshop']) and
                (not filters.get('group') or (info.get('group') or 'Sem grupo') == filters['group']) and
                (not filters.get('class') or info.get('class') == filters['class']) and
                (not filters.get('equipment') or order['equipment'] == filters['equipment']) and
                (not filters.get('category') or category(order['motive'], options) == filters['category']))

    # None preserves the standalone calculator; an explicitly empty catalog means no eligible fleet.
    scoped = equipment_meta is not None
    registered = [order for order in rows if order['equipment'] in meta] if scoped else rows
    def evidence(order):
        entered, closed = parse(order['entered']), parse(order['closed'])
        return bool(start < end and entered and entered < end and
                    (entered >= start or (closed or now) > start or
                     (options.get('mttr_cohort')=='closed_period' and closed==start)))
    chosen = [order for order in registered if wanted(order)]
    universe = {order['equipment'] for order in chosen if not scoped or evidence(order)}
    if scoped:
        chosen = [order for order in chosen if order['equipment'] in universe]
    registered_scope = {fleet for fleet, info in meta.items()
                        if (info.get('group') or 'Sem grupo') not in excluded_groups
                        and (not filters.get('group') or (info.get('group') or 'Sem grupo') == filters['group'])
                        and (not filters.get('class') or info.get('class') == filters['class'])
                        and (not filters.get('equipment') or fleet == filters['equipment'])}
    days = max((end - start).total_seconds() / 86400, 0)
    active = fleet_periods(options.get('fleet_periods', ''))
    coverage_fleets = set(options.get('coverage_fleets') or [])
    first, last = date_bounds(options.get('coverage_start'), options.get('coverage_end'))
    windows = {}
    confirmed = set()
    observed_fleets = universe.copy()
    inactive = 0
    for fleet in registered_scope if scoped else universe:
        begin, finish = active.get(fleet, (start, end))
        a, b = max(start, begin), min(end, finish)
        if b <= a or (meta.get(fleet, {}).get('archived') and fleet not in active):
            inactive += 1
            continue
        if fleet in coverage_fleets and options.get('coverage_start') and first <= a < b <= last:
            confirmed.add(fleet)
        if fleet in observed_fleets or fleet in confirmed:
            windows[fleet] = (a, b)
    universe = set(windows)
    chosen = [order for order in registered if order['equipment'] in universe and wanted(order)]
    def exposure(fleet, a, b):
        left, right = windows[fleet]
        return max(0, (min(b, right) - max(a, left)).total_seconds()/3600)
    calendar = sum(exposure(fleet,start,end) for fleet in universe)

    stops, quality = defaultdict(list), Counter()
    distribution = Counter()
    distribution_hours = Counter()
    fails, repairs, open_failures = [], [], 0
    by_month = defaultdict(lambda: dict(fails=0, repair=0.0, closed=0))
    agents, systems, workshops = Counter(), Counter(), defaultdict(lambda: dict(fails=0, stop=0.0, orders=0))
    per_equipment = defaultdict(lambda: dict(fails=0, repair=0.0, closed=0, orders=0))
    for order in chosen:
        entered, closed = parse(order['entered']), parse(order['closed'])
        kind = category(order['motive'], options)
        if entered:
            distribution_hours[kind] += hours([(entered, closed or now)], *windows[order['equipment']])
        if entered and kind in downtime:
            a, b = windows[order['equipment']]
            if max(a,entered) < min(b,closed or now):
                stops[order['equipment']].append((max(a,entered), min(b,closed or now)))
        if not entered:
            quality['sem entrada'] += 1
        if entered and windows[order['equipment']][0] <= entered < windows[order['equipment']][1]:
            distribution[kind] += 1
            workshops[order['workshop']]['orders'] += 1
            per_equipment[order['equipment']]['orders'] += 1
    # Failure counts belong to explicit events, independently of the source document count.
    # Never collapse overlapping O.S. automatically: the operator must identify the same incident.
    events = contracts.events_for(chosen,options,failure,category)
    event_by_order = {}
    cohort = options.get('mttr_cohort','closed_period')
    for event in events:
        fleet,entered,closed = event['equipment'],event['entered'],event['closed']
        left,right = windows[fleet]
        counted_failure = left <= entered < right
        counted_repair = bool(closed and entered<=closed and
                             (left <= closed < right if cohort=='closed_period'
                              else counted_failure and closed<=end))
        duration = (closed-entered).total_seconds()/3600 if counted_repair else None
        for order in event['orders']:
            event_by_order[order['os']] = dict(event=event['key'],representative=event['representative'],
                linked=event['linked'],failure_counted=counted_failure,repair_counted=counted_repair,repair_hours=duration)
        if counted_failure:
            fails.append(event)
            by_month[entered.strftime('%Y-%m')]['fails'] += 1
            agents[event['agent']] += 1
            systems[event['system']] += 1
            workshops[event['workshop']]['fails'] += 1
            per_equipment[fleet]['fails'] += 1
            if not closed or closed>=end:
                open_failures += 1
        if counted_repair:
            repairs.append(duration)
            repair_month = (closed if cohort=='closed_period' else entered).strftime('%Y-%m')
            by_month[repair_month]['repair'] += duration
            by_month[repair_month]['closed'] += 1
            per_equipment[fleet]['repair'] += duration
            per_equipment[fleet]['closed'] += 1
    stopped, overlap_hours, overlapping = 0.0, 0.0, 0
    stopped_by_equipment = {}
    for equipment, intervals in stops.items():
        merged, overlap = merge(intervals)
        if overlap > 0:
            overlapping += 1
            overlap_hours += max(0.0, hours([(a, b) for a, b in intervals], start, end) - hours(merged, start, end))
        value = hours(merged, start, end)
        stopped_by_equipment[equipment] = value
        stopped += value
    # Horas paradas por oficina (cada O.S. pela sua duração no período; serve para comparar oficinas).
    for order in chosen:
        entered, closed = parse(order['entered']), parse(order['closed'])
        if entered and category(order['motive'], options) in downtime:
            workshops[order['workshop']]['stop'] += hours([(entered, closed or now)], *windows[order['equipment']])
    up = max(calendar - stopped, 0.0)
    failures = len(fails)
    month_rows = []
    group_months = defaultdict(list)
    group_targets_by_month = defaultdict(list)
    merged_stops = {fleet: merge(intervals)[0] for fleet, intervals in stops.items()}
    cursor = datetime(start.year, start.month, 1)
    while cursor < end:
        nxt = datetime(cursor.year + (cursor.month == 12), cursor.month % 12 + 1, 1)
        a, b = max(cursor, start), min(nxt, end)
        totals = defaultdict(lambda: [0.0, 0.0, 0.0])
        for fleet in universe:
            group = meta.get(fleet, {}).get('group') or 'Sem grupo'
            duration = exposure(fleet,a,b)
            left,right = windows[fleet]
            totals[group][0] += duration
            totals[group][1] += hours(merged_stops.get(fleet, ()), a, b)
            totals[group][2] += contracts.target_for(group,max(a,left),min(b,right),options)*duration
        for group, (available, lost, target_weight) in totals.items():
            group_months[group].append(round(100 * max(available - lost, 0) / available, 2) if available else None)
            group_targets_by_month[group].append(round(target_weight/available,2) if available else contracts.target_for(group,a,b,options))
        cal = sum(v[0] for v in totals.values())
        down = sum(v[1] for v in totals.values())
        info = by_month.get(cursor.strftime('%Y-%m'), dict(fails=0, repair=0.0, closed=0))
        month_rows.append(dict(month=cursor.strftime('%Y-%m'), calendar=round(cal, 1), stopped=round(down, 1),
                               operating_hours=round(max(cal-down,0), 1), repair_hours=round(info['repair'],2), closed_failures=info['closed'],
                               failures=info['fails'], mtbf=ratio(max(cal - down, 0), info['fails']),
                               mttr=ratio(info['repair'], info['closed']),
                               availability=round((cal - down) / cal * 100, 2) if cal else None,
                               target=round(sum(values[2] for values in totals.values())/cal,2) if cal else options['target_availability']))
        cursor = nxt
    # Composição do tempo parado por mês e tipo de O.S. (cada tipo com seus intervalos unidos por equipamento).
    by_kind = defaultdict(lambda: defaultdict(list))
    for order in chosen:
        entered, closed = parse(order['entered']), parse(order['closed'])
        if entered:
            a,b = windows[order['equipment']]
            if max(a,entered) < min(b,closed or now):
                by_kind[category(order['motive'], options)][order['equipment']].append((max(a,entered),min(b,closed or now)))
    for row in month_rows:
        a = max(datetime.strptime(row['month'], '%Y-%m'), start)
        nxt = datetime(a.year + (a.month == 12), a.month % 12 + 1, 1)
        b = min(nxt, end)
        row['mix'] = {kind: round(sum(hours(merge(v)[0], a, b) for v in equipments.values()), 1)
                      for kind, equipments in by_kind.items()}
    # Backlog is intentionally a current operational snapshot, separate from the historical KPIs.
    open_now = [order for order in chosen if order['entered'] and not order['closed']]
    communicated = [order for order in chosen if not order['entered'] and order['communicated'] and not order['closed']]
    aging = Counter()
    for order in open_now:
        age = (now - parse(order['entered'])).days
        aging[next(lbl for limit, lbl in AGING if limit is None or age <= limit)] += 1
    equipment_rows = []
    for equipment in universe:
        cal = exposure(equipment,start,end)
        down = stopped_by_equipment.get(equipment, 0.0)
        info = per_equipment.get(equipment, dict(fails=0, repair=0.0, closed=0, orders=0))
        target = contracts.target_for(meta.get(equipment,{}).get('group') or 'Sem grupo',*windows[equipment],options)
        availability = round((cal-down)/cal*100,2) if cal else None
        equipment_rows.append(dict(equipment=equipment, group=meta.get(equipment, {}).get('group', ''),
                                   cls=meta.get(equipment, {}).get('class', ''), orders=info['orders'],
                                   exposure_hours=round(cal,1), closed_failures=info['closed'],
                                   failures=info['fails'], stopped=round(down, 1),
                                   no_recorded_stop=equipment in confirmed and down == 0,
                                   availability=availability,target=target,
                                   target_deviation_pp=round(availability-target,2) if availability is not None else None,
                                   coverage_confirmed=equipment in confirmed,
                                   mtbf=ratio(max(cal - down, 0), info['fails']), mttr=ratio(info['repair'], info['closed']),
                                   open=sum(1 for order in open_now if order['equipment'] == equipment)))
    equipment_rows.sort(key=lambda row: (row['availability'] if row['availability'] is not None else 101, -row['failures'], row['equipment']))
    group_totals = defaultdict(lambda: dict(equipment=0, calendar=0.0, stopped=0.0, failures=0, repair=0.0, closed=0,target_weight=0.0))
    for fleet in universe:
        name = meta.get(fleet, {}).get('group') or 'Sem grupo'
        g = group_totals[name]
        info = per_equipment.get(fleet, {})
        g['equipment'] += 1
        g['calendar'] += exposure(fleet,start,end)
        g['target_weight'] += contracts.target_for(name,*windows[fleet],options)*exposure(fleet,start,end)
        g['stopped'] += stopped_by_equipment.get(fleet, 0.0)
        g['failures'] += info.get('fails', 0)
        g['repair'] += info.get('repair', 0.0)
        g['closed'] += info.get('closed', 0)
    group_catalog = Counter(meta[fleet].get('group') or 'Sem grupo' for fleet in registered_scope)
    groups = []
    for name in set(group_totals) | set(group_catalog):
        g = group_totals[name]
        target = round(g['target_weight']/g['calendar'],2) if g['calendar'] else contracts.target_for(name,start,end,options)
        availability = ratio(max(g['calendar']-g['stopped'],0)*100,g['calendar'])
        groups.append(dict(name=name, by_month=group_months.get(name, [None]*len(month_rows)),
                           targets_by_month=group_targets_by_month.get(name,[target]*len(month_rows)),
                           target=target,target_deviation_pp=round(availability-target,2) if availability is not None else None,
                           equipment=g['equipment'], registered=group_catalog[name],
                           exposure_hours=round(g['calendar'], 2), stopped_hours=round(g['stopped'], 2),
                           operating_hours=round(max(g['calendar']-g['stopped'], 0), 2),
                           failures=g['failures'], closed_failures=g['closed'], repair_hours=round(g['repair'], 2),
                           availability=availability,
                           mtbf=ratio(max(g['calendar']-g['stopped'], 0), g['failures']), mttr=ratio(g['repair'], g['closed'])))
    groups.sort(key=lambda g: (g['availability'] is None, g['availability'] or 0, g['name']))
    rankings = {key: sorted((r for r in equipment_rows if r[key] is not None),
                            key=lambda r: ((-1 if key=='mttr' else 1)*r[key], r['equipment']))[:10]
                for key in ('availability', 'mtbf', 'mttr')}
    total_orders = sum(distribution.values())
    total_distribution_hours = sum(distribution_hours.values())
    history = []
    try:
        history_page = max(0, int(filters.get('history_page') or 0))
    except (TypeError, ValueError):
        raise ValueError('Página de histórico inválida.') from None
    if filters.get('equipment'):
        for order in chosen:
            event = event_by_order.get(order['os'],{})
            representative = event.get('representative')==order['os']
            if not evidence(order) and not (representative and (event.get('failure_counted') or event.get('repair_counted'))):
                continue
            entered, closed = parse(order['entered']), parse(order['closed'])
            left, right = windows[order['equipment']]
            kind = category(order['motive'], options)
            counted_failure = representative and event.get('failure_counted',False)
            counted_repair = representative and event.get('repair_counted',False)
            history.append(dict(os=order['os'], entered=order['entered'], closed=order['closed'],
                                motive=order['motive'], workshop=order['workshop'], category=kind,
                                failure_counted=counted_failure, repair_counted=counted_repair,
                                failure_event=event.get('event'), event_representative=representative,
                                linked_event=event.get('linked',False),event_repair_counted=event.get('repair_counted',False),
                                repair_hours=round(event['repair_hours'],2) if counted_repair else None,
                                stopped_hours=round(hours([(entered, closed or now)], left, right), 2) if kind in downtime else 0,
                                open_at_cut=bool(entered < end and (not closed or closed > end))))
        history.sort(key=lambda o: (o['entered'], o['os']), reverse=True)
    history_pages = max(1, (len(history)+199)//200)
    history_page = min(history_page, history_pages-1)
    # A disjoint accounting of all supplied source rows makes exclusions reviewable.
    # The caller passes the authorized dataset, so these counts do not broaden access.
    dispositions = Counter()
    for order in rows:
        if scoped and order['equipment'] not in meta:
            dispositions['outside_catalog'] += 1
        elif not wanted(order):
            dispositions['filtered_out'] += 1
        elif not parse(order['entered']):
            dispositions['without_entry'] += 1
        elif order['equipment'] not in windows:
            dispositions['without_exposure'] += 1
        else:
            entered, closed = parse(order['entered']), parse(order['closed'])
            left, right = windows[order['equipment']]
            dispositions['included' if left <= entered < right or entered < left < (closed or now) else 'outside_period'] += 1
    # Mapa de calor: disponibilidade mês a mês dos equipamentos mais críticos do período.
    for row in equipment_rows[:15]:
        intervals = merge(stops.get(row['equipment'], []))[0]
        cells = []
        for m in month_rows:
            a = max(datetime.strptime(m['month'], '%Y-%m'), start)
            nxt = datetime(a.year + (a.month == 12), a.month % 12 + 1, 1)
            b = min(nxt, end)
            cal = exposure(row['equipment'],a,b)
            cells.append(round((cal - hours(intervals, a, b)) / cal * 100, 1) if cal > 0 else None)
        row['by_month'] = cells

    def pareto(counter, limit=12):
        total = sum(counter.values())
        rows, running = [], 0
        for name, count in counter.most_common(limit):
            running += count
            rows.append(dict(name=name, count=count, share=round(count / total * 100, 1) if total else 0,
                             cumulative=round(running / total * 100, 1) if total else 0))
        return rows
    return dict(
        period=dict(start=start.isoformat(timespec='minutes'), end=end.isoformat(timespec='minutes'), days=round(days, 2)),
        confirmed=len(confirmed), no_stop=sum(stopped_by_equipment.get(f,0)==0 for f in confirmed), inactive=inactive, unconfirmed=len(registered_scope-confirmed)-inactive if scoped else 0, equipment=len(universe), calendar_hours=round(calendar, 1), stopped_hours=round(stopped, 1),
        failures=failures, open_failures=open_failures,
        mtbf=ratio(up, failures), mttr=ratio(sum(repairs), len(repairs)),
        availability=round(up / calendar * 100, 2) if calendar else None,
        target=round(sum(g['target_weight'] for g in group_totals.values())/calendar,2) if calendar else options['target_availability'],
        target_default=options['target_availability'], target_method='exposure_weighted_group_validity',
        backlog=dict(open=len(open_now), communicated=len(communicated),
                     hours=round(sum(order['backlog_hours'] or 0 for order in open_now + communicated), 1),
                     aging=[dict(label=lbl, count=aging.get(lbl, 0)) for _, lbl in AGING],
                     oldest=sorted(({'os': order['os'], 'equipment': order['equipment'], 'workshop': order['workshop'],
                                     'motive': order['motive'], 'entered': order['entered'],
                                     'days': (now - parse(order['entered'])).days} for order in open_now),
                                   key=lambda row: -row['days'])[:15]),
        months=month_rows, agents=pareto(agents), systems=pareto(systems),
        workshops=sorted((dict(name=name, orders=info['orders'], failures=info['fails'], stopped=round(info['stop'], 1))
                          for name, info in workshops.items()), key=lambda row: -row['stopped'])[:20],
        fleet_availability=[dict(equipment=r['equipment'], availability=r['availability'],target=r['target']) for r in equipment_rows if r['availability'] is not None],
        worst=equipment_rows[:20], groups=groups, rankings=rankings, equipment_metrics=equipment_rows,
        registered=len(registered_scope) if scoped else len(universe),
        distribution=[dict(key=k, label=labels(options)[k], count=distribution[k],
                           share=ratio(distribution[k]*100,total_orders) or 0,
                           hours=round(distribution_hours[k], 1),
                           hour_share=ratio(distribution_hours[k]*100,total_distribution_hours) or 0) for k in CATEGORIES],
        total_orders=total_orders, distribution_hours=round(total_distribution_hours, 1),
        history=history[history_page*200:(history_page+1)*200], history_total=len(history),
        history_page=history_page, history_pages=history_pages, history_limit=200,
        criticality=sorted(({k: row[k] for k in ('equipment', 'group', 'failures', 'mtbf', 'mttr', 'availability', 'stopped')}
                            for row in equipment_rows if row['failures'] and row['mttr'] is not None),
                           key=lambda row: -row['stopped'])[:400],
        quality=dict(overlapping_equipment=overlapping, overlap_hours=round(overlap_hours, 1),
                     without_entry=quality['sem entrada'],
                     unknown_equipment=len({o['equipment'] for o in rows if o['equipment'] not in meta}) if scoped else None,
                     excluded_orders=sum(o['equipment'] not in meta for o in rows) if scoped else 0),
        method=contracts.method(options), method_id='calendar_24h_explicit_events', source='imported_work_orders',
        mttr_cohort=cohort,mttr_basis='elapsed_event_entry_to_closure_including_waits',
        audit=dict(calculated_at=now.isoformat(timespec='minutes'), cutoff=end.isoformat(timespec='minutes'),
                   period_end_exclusive=True, source_orders=len(rows),
                   order_disposition={key:dispositions[key] for key in ('included','outside_catalog','filtered_out','without_entry','without_exposure','outside_period')},
                   population=dict(registered=len(registered_scope) if scoped else len(universe), eligible=len(universe),
                                   confirmed=len(confirmed), evidence_only=len(universe-confirmed), inactive=inactive,
                                   insufficient=max(0,len(registered_scope-universe)-inactive) if scoped else 0),
                   coverage=dict(start=options.get('coverage_start',''),end=options.get('coverage_end',''),
                                 fleet_count=len(coverage_fleets),confirmed_at=options.get('coverage_confirmed_at',''),
                                 source_batch=options.get('coverage_batch'),
                                 requires_population_confirmation=bool(options.get('coverage_start') and not coverage_fleets)),
                   failure_events=dict(explicit=sum(event['linked'] for event in events),
                                       unlinked=sum(not event['linked'] for event in events),
                                       source_failure_orders=sum(len(event['orders']) for event in events),
                                       count_rule='explicit_event_otherwise_one_order'),
                   mttr_cohort=cohort,
                   denominators=dict(exposure_hours=round(calendar, 2), stopped_hours=round(stopped, 2),
                                     operating_hours=round(up, 2), failures=failures,
                                     closed_failures=len(repairs), repair_hours=round(sum(repairs), 2)),
                   failure_categories=sorted(failure), downtime_categories=sorted(downtime),
                   filters={key:value for key,value in filters.items() if key in ('workshop','group','class','equipment','category','exclude_groups')}),
        classification=dict(overridden=sum(category(o['motive'], options)!=category(o['motive']) for o in chosen),
                            unclassified=sum(category(o['motive'], options)=='outro' for o in chosen)))


def options_for(rows, meta, settings=None):
    """Valores dos filtros da tela."""
    return dict(workshops=sorted({row['workshop'] for row in rows if row['equipment'] in meta}),
                equipment=sorted(meta),
                groups=sorted({info.get('group') or 'Sem grupo' for info in meta.values()}),
                classes=sorted({info.get('class') for info in meta.values() if info.get('class')}),
                categories=[[key, labels(settings or {})[key]] for key in CATEGORIES])


def period(payload, now):
    """Período pedido pela tela: 30/90/365 dias, ano corrente ou intervalo de datas."""
    preset = payload.get('preset', '90')
    if preset == 'custom':
        try:
            start = datetime.fromisoformat(payload['start'][:10])
            end = datetime.fromisoformat(payload['end'][:10]) + timedelta(days=1)
        except (KeyError, TypeError, ValueError):
            raise ValueError('Informe o início e o fim do período.') from None
        if end <= start or (end - start).days > 1100:
            raise ValueError('Período inválido (até 3 anos).')
        return start, end
    if preset == 'year':
        return datetime(now.year, 1, 1), now
    days = {'7': 7, '15': 15, '30': 30, '90': 90, '180': 180, '365': 365}.get(str(preset))
    if not days:
        raise ValueError('Período inválido.')
    return now - timedelta(days=days), now
