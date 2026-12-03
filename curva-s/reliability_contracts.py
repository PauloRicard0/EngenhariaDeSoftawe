"""Explicit population, event and target contracts for the reliability indicators.

O.S. are source documents. An event is linked explicitly by the operator; overlap alone
never proves that two orders describe one failure. All additions live in the existing
versioned settings JSON and leave imported source rows intact.
"""
from collections import defaultdict
from datetime import datetime, timedelta
import math


DEFAULTS = dict(mttr_cohort='closed_period', failure_events={}, group_targets=[],
                coverage_fleets=[], coverage_confirmed_at='', coverage_batch=None)


def bounds(first, last):
    try:
        begin = datetime.strptime(first, '%Y-%m-%d') if first else datetime.min
        finish = datetime.strptime(last, '%Y-%m-%d')+timedelta(days=1) if last else datetime.max
    except (TypeError, ValueError, OverflowError):
        raise ValueError('Use datas AAAA-MM-DD nas metas por grupo.') from None
    if finish <= begin:
        raise ValueError('O fim da vigência da meta deve ser igual ou posterior ao início.')
    return begin, finish


def normalize(value):
    cohort = value.get('mttr_cohort', 'closed_period')
    if cohort not in ('closed_period', 'entered_period'):
        raise ValueError('Selecione MTTR por encerramento no período ou por coorte de entrada.')
    events = value.get('failure_events') or {}
    if not isinstance(events, dict) or len(events)>60_000:
        raise ValueError('O vínculo de eventos de falha deve relacionar O.S. e identificador do evento.')
    normalized_events = {}
    for order,event in events.items():
        if not isinstance(order, str) or not order.strip() or len(order)>40 or not isinstance(event, str) or not event.strip() or len(event)>80:
            raise ValueError('Informe uma O.S. de até 40 caracteres e um evento de até 80 caracteres.')
        if order.strip() in normalized_events:
            raise ValueError('Cada O.S. deve aparecer uma única vez no vínculo de eventos.')
        normalized_events[order.strip()] = event.strip()
    fleets = value.get('coverage_fleets') or []
    if not isinstance(fleets, list) or len(fleets)>60_000 or any(not isinstance(f, str) or not f.strip() or len(f)>40 for f in fleets):
        raise ValueError('Informe os códigos das frotas incluídas na cobertura confirmada.')
    targets = value.get('group_targets') or []
    if not isinstance(targets, list) or len(targets)>1000:
        raise ValueError('Informe até 1.000 vigências de meta por grupo.')
    cleaned, intervals = [], defaultdict(list)
    for row in targets:
        if not isinstance(row, dict) or not isinstance(row.get('group'), str) or not row['group'].strip() or len(row['group'])>120:
            raise ValueError('Informe o grupo em cada meta específica.')
        try:
            target = float(str(row.get('target')).replace(',', '.'))
        except (TypeError, ValueError):
            raise ValueError('Informe a meta do grupo em porcentagem.') from None
        if not math.isfinite(target) or not 0<target<=100:
            raise ValueError('A meta de cada grupo deve ficar acima de 0 e até 100%.')
        first, last = row.get('start', ''), row.get('end', '')
        begin, finish = bounds(first, last)
        group = row['group'].strip()
        if any(begin<old_end and old_begin<finish for old_begin,old_end in intervals[group]):
            raise ValueError('Há vigências de meta sobrepostas no grupo '+group+'.')
        intervals[group].append((begin,finish))
        cleaned.append(dict(group=group,target=round(target,2),start=first,end=last))
    return dict(mttr_cohort=cohort, failure_events=normalized_events,
                group_targets=cleaned, coverage_fleets=sorted(set(f.strip() for f in fleets)),
                coverage_confirmed_at=value.get('coverage_confirmed_at') or '',
                coverage_batch=value.get('coverage_batch'))


def target_for(group, start, end, options):
    """Time-weighted target during exposure; fallback to the global target outside vigences."""
    # compute() supplies a local options copy. Compile validity dates once and reuse
    # repeated group/month windows instead of reparsing every target for every fleet.
    cache = options.setdefault('_target_cache', {})
    key = (group,start,end)
    if key in cache:
        return cache[key]
    if '_target_intervals' not in options:
        compiled = defaultdict(list)
        for row in options.get('group_targets') or []:
            first,last = bounds(row.get('start'),row.get('end'))
            compiled[row['group']].append((first,last,float(row['target'])))
        options['_target_intervals'] = compiled
    default = float(options['target_availability'])
    duration = (end-start).total_seconds()
    if duration<=0:
        return default
    total = default*duration
    for first,last,target in options['_target_intervals'].get(group,()):
        seconds = max(0,(min(end,last)-max(start,first)).total_seconds())
        total += (target-default)*seconds
    result = round(total/duration,2)
    if len(cache)<10_000:
        cache[key] = result
    return result


def events_for(orders, options, failure_categories, category):
    groups = defaultdict(list)
    links = options.get('failure_events') or {}
    for order in orders:
        if order.get('entered') and category(order['motive'],options) in failure_categories:
            linked = links.get(order['os'])
            groups[(order['equipment'], 'event:'+linked if linked else 'os:'+order['os'])].append(order)
    events=[]
    for (fleet,key),items in groups.items():
        items.sort(key=lambda row:(row['entered'],row['os']))
        first=items[0]
        entered=datetime.fromisoformat(first['entered'])
        closed=max(datetime.fromisoformat(row['closed']) for row in items) if all(row.get('closed') for row in items) else None
        events.append(dict(key=key,equipment=fleet,entered=entered,closed=closed,orders=items,
                           representative=first['os'],workshop=first['workshop'],agent=first['agent'],
                           system=first['system'],linked=key.startswith('event:')))
    return events


def method(options):
    cohort = ('eventos encerrados no período, mesmo iniciados anteriormente'
              if options.get('mttr_cohort','closed_period')=='closed_period'
              else 'eventos iniciados no período e encerrados até o corte (coorte de entrada)')
    return ('Tempo calendário de 24 h por dia ativo, sem horímetro. Disponibilidade usa a união das paradas por frota; '
            'O.S. simultâneas não duplicam a indisponibilidade. MTBF = horas disponíveis ÷ eventos de falha iniciados '
            'no período. O.S. só formam um evento quando vinculadas explicitamente; sem vínculo, cada O.S. conta '
            'separadamente. MTTR = duração média de '+cohort+'. Essa duração mede entrada até encerramento do '
            'evento e inclui espera, peças e períodos sem trabalho; não mede exclusivamente o tempo ativo do mecânico. '
            '100% sem paradas exige cobertura confirmada para a frota e o período. Novas frotas não herdam cobertura. '
            'Metas específicas são ponderadas pela exposição e vigência; fora dela vale a meta geral. '
            'Horas por categoria podem se sobrepor e o backlog representa a situação atual.')
