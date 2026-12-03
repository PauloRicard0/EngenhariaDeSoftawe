"""Motor de programação da reforma.

O cálculo percorre o calendário em intervalos de `step` minutos, em ordem cronológica, e em cada
instante decide quais atividades começam. A ordem de despacho é: atividades em execução, atividades
produtivas por prioridade e sequência das frotas e, por último, as de preparação de box. Uma
atividade só começa quando as predecessoras terminam (término-início) ou começam (início-início,
com defasagem), e a equipe, os executantes e o box estão livres. Entre as alternativas viáveis,
vence a de menor utilização planejada (equidade). Os executantes ficam vinculados à frota até
concluir todas as etapas da sua especialidade. Na Lubrificação, o vínculo nominal permite
atender outra frota no intervalo entre etapas.

Organização deste módulo:
* funções puras de validação (`check_graph`, `check_absences`, `preflight`);
* `build_timeline`, que expande o calendário em intervalos úteis;
* `schedule`, que despacha as atividades;
* funções de apontamento e avanço físico (`validate_actual`, `physical`, `fleet_progress`).
"""
from datetime import date, datetime, time, timedelta
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation, ROUND_CEILING
from functools import cache
from graphlib import TopologicalSorter
from time import perf_counter
from math import fsum, isclose
import re
from progress import progress_points
from standards import SECTORS, Vocabulary, fold, specialty_name, team_groups
import work_periods

STATES = ('Não iniciada', 'Em andamento', 'Encerrada')
DAY = timedelta(days=1)
EXTRA_PLANNING_DAYS = 365
MAX_HORIZON_DAYS = 366
MICROSECONDS_PER_MINUTE = 60_000_000
MICROSECONDS_PER_SECOND = 1_000_000

WAIT_REASONS = {
    'team_inactive': 'Nenhuma equipe compatível',
    'people': 'Executantes disponíveis insuficientes (ocupados, ausentes ou de folga na escala)',
    'crew_reserved': 'Executantes vinculados a outra frota até concluir sua especialidade',
    'crew_unavailable': 'Executantes vinculados à frota indisponíveis para esta etapa',
    'primary_due': 'Executante reservado para a classe principal com entrada prevista',
    'team_capacity': 'Capacidade da equipe ocupada',
    'class_capacity': 'Limite simultâneo de executantes na classe atingido',
    'box_inactive': 'Box compatível fora de vigência',
    'box_capacity': 'Capacidade do box ocupada',
    'box_capacity_change': 'Vagas reservadas para a redução de capacidade do box',
    'fleet_location': 'Frota em atividade em outro box no mesmo horário',
    'box_transfer': 'Intervalo de deslocamento entre boxes',
    'routine_reserved': 'Frota reservada em manutenção corretiva ou preventiva',
}

GUIDANCE = {
    'crew': 'Confira as classes atendidas por executante, as especialidades individuais, o limite por classe e a capacidade da equipe.',
    'box': 'Confira o tipo de recurso, o box exigido e as classes que o box aceita.',
}

def day(value):
    result=date.fromisoformat(value)
    if result.isoformat()!=value:
        raise ValueError('Use a data no formato AAAA-MM-DD.')
    return result


def record_time(value):
    if re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}',value):
        return datetime.fromisoformat(value).isoformat(timespec='minutes')
    return day(value).isoformat()


def after_record_time(left, right):
    # Date-only records support ordering by day. Compare hours when both were recorded.
    if left[:10]!=right[:10] or len(left)==10 or len(right)==10:
        return left[:10]>right[:10]
    return datetime.fromisoformat(left)>datetime.fromisoformat(right)


def dependency_rule(task,key):
    rule=task.get('dependency_rules',{}).get(key,{})
    return rule.get('type','TI'),rule.get('lag',0)


def dependency_delay(stamp,lag):
    if not lag:
        return stamp
    seconds=stamp if len(stamp)>10 else stamp+'T23:59:59'
    return (datetime.fromisoformat(seconds)+timedelta(minutes=lag)).isoformat()


def dependency_limit(task,key,record):
    """Evento da predecessora, horário em que ocorreu e primeiro início aceito na sucessora, ou None sem o evento registrado."""
    kind,lag=dependency_rule(task,key)
    if kind=='II':
        point=record.get('actual_start','')
    else:
        point=record.get('actual_end','') if record.get('status')==STATES[2] and record.get('pct')==100 else ''
    if not point:
        return None
    return ('início' if kind=='II' else 'término'),point,dependency_delay(point,lag)


def brazilian_time(stamp):
    """22/11/2026 13:30 a partir de 2026-11-22T13:30; só a data quando não há hora."""
    text=str(stamp)
    return '/'.join(reversed(text[:10].split('-')))+(' '+text[11:16] if len(text)>10 else '')


def restriction_in_execution(task,key,record,start,clock):
    kind,lag=dependency_rule(task,key)
    if kind=='II':
        point=record.get('actual_start','')
    else:
        point=record.get('actual_end','') if record.get('status')==STATES[2] and record.get('pct')==100 else ''
    if not point or after_record_time(point,clock):
        return 'pendente'
    limit=dependency_delay(point,lag)
    if after_record_time(limit,start) or (lag and len(start)==10 and limit[:10]==start):
        return 'fora da ordem'
    return ''

def dates(start, end):
    for offset in range((end-start).days+1):
        yield start + offset*DAY

def working(value, calendar):
    return value.weekday() in calendar['weekdays'] and value.isoformat() not in calendar['holidays']

def number(value, minimum=0, maximum=1000000):
    try:
        result = Decimal(str(value))
        if not result.is_finite() or not minimum <= result <= maximum:
            raise ValueError()
        return result
    except (InvalidOperation, ValueError):
        raise ValueError(f'Informe um número entre {minimum} e {maximum}.')

def ceil_minute(stamp):
    minute=stamp.replace(second=0,microsecond=0)
    return minute+timedelta(minutes=1) if stamp>minute else minute

def annual_calendar():
    return dict(weekdays=[0,1,2,3,4], holidays=[], shifts=[['07:30','11:30'],['12:30','16:30']], step=30,box_move_minutes=0)

def in_period(item, d):
    return (not item.get('start') or item['start'] <= d) and (not item.get('end') or d <= item['end'])

def resource_on(item, d):
    if 'periods' in item:
        period = next((p for p in item['periods'] if in_period(p, d)), None)
        return {**item, **period} if period else None
    return item if in_period(item, d) else None

def staffing_resources(resources):
    """Remove os vínculos por vigência dos novos cálculos, preservando o cadastro e o histórico."""
    return {**{key: value for key, value in resources.items() if key != 'loans'},
            'teams': [{key: value for key, value in team.items() if key not in ('start', 'end', 'periods')}
                      for team in resources['teams']],
            'people': [{key: value for key, value in person.items() if key not in ('start', 'end', 'assignments')}
                       for person in resources['people']]}


def work_cycles(people):
    """Escalas de revezamento: `{matrícula: (dias de trabalho, dias do ciclo, dia de início)}`."""
    cycles = {}
    for person in people:
        if person.get('scale'):
            work, rest = (int(part) for part in person['scale'].split('x'))
            cycles[person['id']] = (work, work + rest, date.fromisoformat(person['cycle_start']).toordinal())
    return cycles


def absence_periods(absences):
    """`{matrícula: [(primeiro dia, último dia)]}` das ausências cadastradas."""
    periods = defaultdict(list)
    for row in absences:
        periods[row['person']].append((row['start'], row['end']))
    return periods


def person_works(ident, d, cycles, away):
    """A pessoa não está ausente nem de folga na escala no dia `d` (AAAA-MM-DD).

    A escala conta dias corridos desde o início do ciclo, inclusive dias que o calendário da
    oficina não utiliza, e vale também para datas anteriores ao início.
    """
    if any(first <= d <= last for first, last in away.get(ident, ())):
        return False
    cycle = cycles.get(ident)
    return cycle is None or (date.fromisoformat(d).toordinal() - cycle[2]) % cycle[1] < cycle[0]


def person_class_rank(person, classification):
    """Ordem de preferência: principal, cobertura da equipe, apoio, incompatível."""
    primary = person.get('classes', ())
    secondary = person.get('secondary_classes', ())
    if classification in primary:
        return 0
    if not (primary or secondary):
        return 1
    return 2 if classification in secondary else 3


def staffing_coverage(tasks, resources):
    """Equipes e matrículas elegíveis por etapa, antes de aplicar disponibilidade."""
    members = defaultdict(list)
    for person in resources['people']:
        skills = frozenset(specialty_name(skill) for skill in (person.get('skills') or ()))
        members[person['team']].append((person, skills))
    teams = [(team, team_groups(team), {specialty_name(skill) for skill in team['skills']},
              specialty_name(team.get('origin'))) for team in resources['teams']]

    @cache
    def eligible(sector, group, classification):
        options = {}
        for team, groups, skills, origin in teams:
            if team.get('classes') and classification not in team['classes']:
                continue
            within_group = not groups or group in groups
            team_skill = sector in skills
            origin_skill = team_skill and sector == origin
            qualified = frozenset(
                person['id'] for person, personal_skills in members[team['id']]
                if person_class_rank(person, classification) < 3
                and (within_group or classification in person.get('classes', ())
                     or classification in person.get('secondary_classes', ()))
                and (origin_skill or (sector in personal_skills if personal_skills else team_skill))
            )
            if qualified or (within_group and team_skill):
                options[team['id']] = qualified
        return options

    return {task['id']: eligible(specialty_name(task['sector']), task['group'], task['class']) for task in tasks}


def team_deadline_shortfalls(tasks, resources, calendar, start, end):
    """Limite inferior do déficit, considerando apenas etapas com uma única equipe elegível."""
    resources=staffing_resources(resources)
    coverage=staffing_coverage(tasks,resources)
    teams={team['id']:team for team in resources['teams']}
    cycles=work_cycles(resources['people'])
    away=absence_periods(resources.get('absences',()))
    demand=defaultdict(Counter)
    people_by_team=defaultdict(set)
    for task in tasks:
        due=task.get('latest')
        if not due or not str(start)<=due<=str(end):
            continue
        eligible=[ident for ident,people in coverage[task['id']].items()
                  if task['crew']<=min(len(people),team_class_capacity(teams[ident],task['class']))]
        if len(eligible)==1:
            demand[eligible[0]][due]+=float(task['duration'])*task['crew']
    for person in resources['people']:
        people_by_team[person['team']].add(person['id'])
    people={p['id']:p for p in resources['people']}
    civil_windows=uses_civil_windows(calendar,people.values())
    result=[]
    for ident,by_date in sorted(demand.items()):
        required=available=0
        cursor=start
        worst=None
        for due in sorted(by_date):
            required+=by_date[due]
            for workday in dates(cursor,day(due)):
                if civil_windows:
                    windows=[person_day_windows(workday,calendar,people[p],cycles,away) for p in people_by_team[ident]]
                elif working(workday,calendar):
                    windows=[people[p].get('shifts') or calendar['shifts'] for p in people_by_team[ident]
                             if person_works(p,str(workday),cycles,away)]
                else:
                    continue
                available+=roster_capacity(windows,teams[ident]['capacity'])
            deficit=round(required-available,2)
            if deficit>0 and (worst is None or deficit>worst['deficit']):
                worst=dict(team=ident,deadline=due,required=round(required,2),
                           available=round(available,2),deficit=deficit)
            cursor=day(due)+DAY if due!=str(end) else end
        if worst:
            result.append(worst)
    return result


def deadline_alerts(tasks, rows, resources, coverage, calendar, work_dates):
    """Folga de mão de obra por janela, descontando os horários já alocados no cenário."""
    teams={row['id']:row for row in resources['teams']}
    cycles=work_cycles(resources['people'])
    away=absence_periods(resources.get('absences', ()))
    booked=Counter()
    team_load=Counter()
    class_load=Counter()
    fleets=defaultdict(set)
    team_fleets=defaultdict(set)
    groups=defaultdict(list)
    scheduled={row['id']:row for row in rows}
    for row in rows:
        for slot in row['slots']:
            stamp=slot['start'][:10]
            hours=slot['minutes']/60
            for person in row['people']:
                booked[person,stamp]+=hours
                fleets[person,stamp].add(row['fleet'])
            team_fleets[row['team'],stamp].add(row['fleet'])
            team_load[row['team'],stamp]+=hours*len(row['people'])
            class_load[row['team'],row['class'],stamp]+=hours*len(row['people'])
    for task in tasks:
        if task.get('latest'):
            pool=tuple(sorted((team,tuple(sorted(people))) for team,people in coverage[task['id']].items()
                              if min(len(people),team_class_capacity(teams[team],task['class']))>=task['crew']))
            groups[task['class'],task['sector'],task.get('earliest') or str(work_dates[0]),task['latest'],pool].append(task)
    alerts=[]
    people_by_id={p['id']:p for p in resources['people']}
    civil_windows=uses_civil_windows(calendar,people_by_id.values())
    @cache
    def person_window(ident,d):
        person=people_by_id[ident]
        if civil_windows:
            return person_day_windows(day(d),calendar,person,cycles,away)
        return (person.get('shifts') or calendar['shifts']) if person_works(ident,d,cycles,away) else []

    @cache
    def capacity(pool, limit, d):
        return roster_capacity([person_window(p,d) for p in pool],limit)

    def unbooked_hours(ident,d):
        windows=person_window(ident,d)
        hours=sum(b-a for a,b in windows)/60 if civil_windows else shift_hours(windows)
        return max(0,hours-booked[ident,d])

    for (cls,sector,first,last,pool),group in groups.items():
        dates_in_window=[str(d) for d in work_dates if first<=str(d)<=last]
        if not dates_in_window:
            continue
        demand=sum(row['duration']*row['crew'] for row in group)
        own=Counter()
        members={r['fleet'] for r in group}
        for task in group:
            row=scheduled.get(task['id'])
            if row:
                for slot in row['slots']:
                    own[slot['start'][:10]]+=slot['minutes']*len(row['people'])/60
        free={}
        for d in dates_in_window:
            free[d]=sum(max(0,min(capacity(people,team['capacity'],d)-team_load[ident,d],
                                  capacity(people,team_class_capacity(team,cls),d)-class_load[ident,cls,d],
                                  sum(unbooked_hours(person,d) for person in people)))
                        for ident,people in pool for team in (teams[ident],))
        remaining=demand-sum(value for d,value in own.items() if d<dates_in_window[0])
        available=sum(free.values())+sum(own[d] for d in dates_in_window)
        for d in dates_in_window:
            if remaining<=0.001:
                break
            tomorrow=available-free[d]-own[d]
            if remaining>tomorrow+0.001:
                competing=set().union(*(fleets[person,d] for _,people in pool for person in people))
                for ident,people in pool:
                    if team_load[ident,d]>=capacity(people,teams[ident]['capacity'],d):
                        competing.update(team_fleets[ident,d])
                competing=sorted(competing-members,key=fleet_order)
                alerts.append(dict(cls=cls,sector=sector,day=d,deadline=last,needed=round(remaining,1),
                                   available=round(available,1),tomorrow=round(tomorrow,1),
                                   fleets=sorted(members,key=fleet_order),competing=competing))
                break
            remaining-=own[d]
            available=tomorrow
    return alerts


def team_class_capacity(team, classification):
    return min(team['capacity'], team.get('class_capacity', {}).get(classification, team['capacity']))


def box_handles(box, task):
    return (box['kind'] == task['resource'] and
            (not task.get('required_box') or box['id'] == task['required_box']) and
            (not box['classes'] or task['class'] in box['classes']))

def fleet_order(value):
    return tuple((1,int(part)) if part.isascii() and part.isdecimal() else (0,part.casefold())
                 for part in re.split(r'([0-9]+)',value))


def support_commitment(steps, pending, running):
    """Tempo mínimo de vínculo, incluindo cadeias de término para início ainda pendentes."""
    graph = {}
    visit = list(steps)
    while visit:
        key = visit.pop()
        if key in graph:
            continue
        task = pending[key]
        deps = [dep for dep in task['deps'] if dep in pending and
                dependency_rule(task, dep)[0] == 'TI'] if key not in running else []
        graph[key] = deps
        visit.extend(deps)
    finish = {}
    minutes = {}
    for key in TopologicalSorter(graph).static_order():
        minutes[key] = (running[key][3] / MICROSECONDS_PER_MINUTE if key in running
                        else pending[key]['duration'] * 60)
        finish[key] = minutes[key] + max((finish[dep] for dep in graph[key]), default=0)
    return max(sum(minutes[key] for key in steps), max(finish[key] for key in steps))


def dispatch_order(tasks, fleet_sequence):
    ordered=sorted(tasks,key=lambda task:(-task['priority'],fleet_order(task['fleet']),task['fleet'],task['stage']))
    if not fleet_sequence:
        return ordered
    rank={fleet:index for index,fleet in enumerate(fleet_sequence)}
    groups=defaultdict(list)
    for task in ordered:
        groups[task['group']].append(task)
    # Preserve each group's places in the dispatch order and reorder its fleets.
    queues={group:iter(sorted(rows,key=lambda task:rank.get(task['fleet'],len(rank)))) for group,rows in groups.items()}
    return [next(queues[task['group']]) for task in ordered]

def continuity_key(task):
    return task['fleet'],specialty_name(task['sector'])

def reserves_between_stages(key):
    """A Lubrificação mantém a formação e compartilha a agenda entre suas etapas."""
    return fold(key[1]) != 'lubrificacao'

def shift_partition(rosters):
    """Disjoint intervals and concurrent staff, retaining every start and end boundary."""
    events = Counter()
    for shifts in rosters:
        for start, end in shifts:
            events[start] += 1
            events[end] -= 1
    count = 0
    previous = None
    for clock in sorted(events):
        if count and previous is not None:
            yield previous, clock, count
        count += events[clock]
        previous = clock


def shift_hours(shifts):
    return sum(work_periods.duration_minutes(a,b) for a,b in shifts) / 60


def roster_capacity(windows, limit):
    return sum(((b-a)/60 if isinstance(a,int) else shift_hours([(a,b)])) * min(n,limit)
               for a,b,n in shift_partition(windows))


def uses_civil_windows(calendar, people=()):
    if calendar.get('open_24h') or calendar.get('crew_windows'):
        return True
    return any(end == '24:00' or start > end
               for periods in (calendar['shifts'], *(person.get('shifts') or () for person in people))
               for start,end in periods)


def person_day_windows(value, calendar, person, cycles, away, *, check_presence=True):
    ident=person['id']
    if not check_presence:
        return work_periods.roster_windows(value,calendar,person)
    return work_periods.roster_windows(value,calendar,person,
        eligible=lambda origin:person_works(ident,str(origin),cycles,away),
        absent=any(first<=str(value)<=last for first,last in away.get(ident,())))


def crew_day_windows(config, identifiers, value, *, check_presence=True):
    """Intersection of a crew's productive windows on a civil date, in minutes."""
    calendar=config['calendar']
    resources=config.get('resources',{})
    chosen=set(identifiers or ())
    crew=[person for person in resources.get('people',()) if person['id'] in chosen]
    if not crew:
        return work_periods.office_windows(value,calendar)
    cycles=work_cycles(crew)
    away=absence_periods(resources.get('absences',()))
    periods=[person_day_windows(value,calendar,person,cycles,away,check_presence=check_presence) for person in crew]
    common=[]
    for start,end,count in shift_partition(periods):
        if count != len(crew):
            continue
        if common and common[-1][1] == start:
            common[-1]=(common[-1][0],end)
        else:
            common.append((start,end))
    return common


def calendar_day_windows(calendar, value, *, check_presence=True):
    crew=calendar.get('crew_windows')
    if crew:
        return crew_day_windows(crew,[person['id'] for person in crew['resources']['people']],value,check_presence=check_presence)
    return work_periods.office_windows(value,calendar)


def window_datetimes(value, windows):
    midnight=datetime.combine(value,time())
    return [(midnight+timedelta(minutes=a),midnight+timedelta(minutes=b)) for a,b in windows]


def civil_days(first, last):
    """Dates touched by a half-open interval."""
    if first < last:
        yield from dates(first.date(),(last-timedelta(microseconds=1)).date())


def planned_end_day(last):
    """A slot ending at midnight consumes the previous civil date."""
    if len(last)==10:
        return last
    return (datetime.fromisoformat(last)-timedelta(microseconds=1)).date().isoformat()


def covers_window(windows, first, last):
    """Test uninterrupted coverage of a single civil slot, whose end can be midnight."""
    midnight=datetime.combine(first.date(),time())
    at=(first-midnight).total_seconds()/60
    finish=(last-midnight).total_seconds()/60
    for start,end in windows:
        if start>at:
            break
        at=max(at,end)
        if at>=finish:
            return True
    return False


def crew_calendar(config, identifiers):
    """Use the intersection of the productive windows for simultaneous work."""
    calendar = config['calendar']
    if identifiers is not None and (not isinstance(identifiers,(list,tuple,set)) or any(not isinstance(i,str) for i in identifiers)):
        raise ValueError('Executantes inválidos.')
    chosen = set(identifiers or ())
    crew = [p for p in config['resources']['people'] if p['id'] in chosen]
    if crew and uses_civil_windows(calendar,crew):
        people=[{key:p[key] for key in ('id','shifts','scale','cycle_start') if key in p} for p in crew]
        absences=[row for row in config['resources'].get('absences',()) if row['person'] in chosen]
        nominal=[[work_periods.clock_text(a),work_periods.clock_text(b)]
                 for a,b,n in shift_partition(
                     work_periods.day_windows(date(2026,1,1), p.get('shifts') or calendar['shifts']) for p in people)
                 if n==len(crew)]
        return {**calendar, 'shifts':nominal, 'crew_windows':{
            'calendar':calendar, 'resources':{'people':people,'absences':absences}}}
    if not any(p.get('shifts') for p in crew):
        return calendar
    windows = [p.get('shifts') or calendar['shifts'] for p in crew]
    common = [(a, b) for a, b, n in shift_partition(windows) if n == len(windows)]
    return {**calendar, 'shifts': common}


def build_timeline(calendar, start, horizon, not_before=None, *, daily_windows=None):
    """Intervalos úteis de `step` minutos entre `start` e `horizon`, mais os turnos de um dia."""
    step = int(calendar['step'])
    if not 5 <= step <= 120:
        raise ValueError('Intervalo da simulação deve estar entre 5 e 120 minutos.')
    if daily_windows is not None or uses_civil_windows(calendar):
        windows=daily_windows or (lambda value: calendar_day_windows(calendar,value))
        timeline=[]
        first_spans=[]
        for value in dates(start,horizon):
            spans=window_datetimes(value, windows(value))
            if not first_spans and spans:
                first_spans=spans
            for begin,end in spans:
                cursor=max(begin,not_before) if not_before else begin
                while cursor<end:
                    finish=min(cursor+timedelta(minutes=step),end)
                    timeline.append((cursor,finish))
                    cursor=finish
        if not timeline:
            raise ValueError('O horizonte informado não contém período útil.')
        return timeline, first_spans
    spans = []
    for first, last in calendar['shifts']:
        a, b = [datetime.combine(start, time.fromisoformat(v)) for v in (first, last)]
        if a >= b or (spans and a < spans[-1][1]):
            raise ValueError('Revise a ordem e a sobreposição dos turnos.')
        spans.append((a, b))
    timeline = []
    for d in dates(start, horizon):
        if not working(d, calendar):
            continue
        offset = d - start
        for a, b in spans:
            cursor = max(a + offset, not_before) if not_before else a + offset
            limit = b + offset
            while cursor < limit:
                finish = min(cursor + timedelta(minutes=step), limit)
                timeline.append((cursor, finish))
                cursor = finish
    if not timeline:
        raise ValueError('O horizonte informado não contém período útil.')
    return timeline, spans


def check_graph(by_id, finished, *, roots=None):
    """Rejeita predecessoras ausentes e dependências circulares, sem recursão profunda."""
    state = {}
    for root in by_id if roots is None else roots:
        if root in state or root in finished:
            continue
        stack = [(root, iter(by_id[root]['deps']))]
        state[root] = 'active'
        while stack:
            key, deps = stack[-1]
            for dep in deps:
                if dep in finished or state.get(dep) == 'done':
                    continue
                if state.get(dep) == 'active':
                    raise ValueError(f'Dependência circular em {dep}.')
                if dep not in by_id:
                    raise ValueError(f'Predecessora ausente: {dep}.')
                state[dep] = 'active'
                stack.append((dep, iter(by_id[dep]['deps'])))
                break
            else:
                state[key] = 'done'
                stack.pop()


def check_absences(absences):
    for i, a in enumerate(absences):
        if day(a['start']) > day(a['end']):
            raise ValueError(f"Período de ausência inválido para {a['person']}.")
        for b in absences[:i]:
            if a['person'] == b['person'] and a['start'] <= b['end'] and b['start'] <= a['end']:
                raise ValueError(f"Ausências sobrepostas para {a['person']}.")


def common_main_boxes(tasks, boxes):
    """Boxes que podem receber a permanência contínua de cada frota."""
    allowed = {}
    for task in tasks:
        if task['resource'] == 'Principal':
            compatible = {box['id'] for box in boxes if box_handles(box, task)}
            allowed[task['fleet']] = allowed.get(task['fleet'], compatible) & compatible
    return allowed


def preflight(tasks, resources, finished=()):
    """Impedimentos que nenhuma disponibilidade resolve, antes de percorrer o calendário.

    Devolve `{id: (tipo, motivo)}`. Considera a cobertura cadastrada, sem descontar escala ou ausências.
    """
    tasks = tuple(tasks)
    teams = {team['id']: team for team in resources['teams']}
    boxes = resources['boxes']
    main_boxes = common_main_boxes((task for task in tasks if task['id'] not in finished), boxes)
    coverage = staffing_coverage(tasks, resources)
    registered = Vocabulary([*(specialty_name(skill) for team in teams.values() for skill in team['skills']),
                             *(specialty_name(skill) for person in resources['people'] for skill in (person.get('skills') or ()))])
    sectors = Vocabulary([*SECTORS, *registered])
    found = {}
    for task in tasks:
        key = task['id']
        if key in finished:
            continue
        compatible = coverage[key]
        if not compatible:
            reason = (f"Sem equipe compatível com o setor {task['sector']}, o grupo {task['group']} "
                      f"e a classe {task['class']}.")
            sector = specialty_name(task['sector'])
            if registered.knows(sector):
                if registered.canonical(sector) != sector:
                    reason += ' Use a mesma grafia do cadastro de especialidades (maiúsculas e acentos).'
                else:
                    reason += ' Confira os grupos da equipe e as classes cadastradas como Principal ou Apoio nos executantes.'
            elif (suggestion := sectors.suggest(sector)) and suggestion != sector:
                reason += f" Você quis dizer {suggestion}?"
            found[key] = ('team', reason)
            continue
        classification = task['class']
        staff = ((ident, team_class_capacity(teams[ident], classification), len(qualified))
                 for ident, qualified in compatible.items())
        best, capacity, qualified = max(staff, key=lambda item: min(item[1], item[2]))
        ceiling = min(capacity, qualified)
        if task['crew'] > ceiling:
            staff_label = 'executante compatível' if qualified == 1 else 'executantes compatíveis'
            found[key] = ('crew', f"A etapa exige {task['crew']} executantes, mas a maior equipe compatível "
                                  f"({best}) comporta {ceiling}: capacidade {capacity} na classe "
                                  f"{classification} e {qualified} {staff_label} com a classe "
                                  f"e a especialidade {task['sector']}.")
            continue
        if task['resource'] and not any(box_handles(box, task) for box in boxes):
            reason = 'Sem box compatível: ' + (task.get('required_box') or task['resource'])
            if task.get('required_box') and not any(box['id'] == task['required_box'] for box in boxes):
                reason += '. O box exigido não está cadastrado.'
            elif any(box['kind'] == task['resource'] for box in boxes):
                reason += f". Nenhum box do tipo {task['resource']} aceita a classe {task['class']}."
            else:
                reason += f". Não há box do tipo {task['resource']}."
            found[key] = ('box', reason)
        elif task['resource'] == 'Principal' and not main_boxes[task['fleet']]:
            found[key] = ('box', 'As etapas principais desta frota não têm um box em comum para a permanência contínua.')
    return found


def schedule(tasks, resources, calendar, start, end, cancelled=lambda:False, progress=lambda x:None,
             validate_only=False, *, allow_late=False, preparation=(), fleet_sequence=(),
             finished=None, not_before=None, occupied=None, ongoing=(), actual_starts=None, fixed_crews=None,
             fleet_weeks=None, prioritize_box_release=False, external_reservations=()):
    limits = set()
    started = perf_counter()
    passes = 0
    while True:
        passes += 1
        plan, conflicts = _schedule(tasks, resources, calendar, start, end, cancelled, progress, validate_only,
                                    allow_late, preparation, fleet_sequence, finished, not_before, occupied,
                                    ongoing, actual_starts, fixed_crews, fleet_weeks, limits, prioritize_box_release, external_reservations)
        additional_limits = {limit for limit, _ in conflicts} - limits
        if not additional_limits:
            for _, error in conflicts:
                existing = next((item for item in plan['errors'] if item['id']==error['id']), None)
                if existing:
                    existing['reason'] += ' '+error['reason']
                else:
                    plan['errors'].append(error)
            if not validate_only:
                plan['calculation'] = dict(seconds=round(perf_counter()-started, 3), passes=passes)
            return plan
        limits.update(additional_limits)


def _schedule(tasks, resources, calendar, start, end, cancelled, progress, validate_only, allow_late,
              preparation, fleet_sequence, finished, not_before, occupied, ongoing, actual_starts,
              fixed_crews, fleet_weeks, limits, prioritize_box_release, external_reservations):
    finished=finished or {}
    if not_before is not None:
        not_before=ceil_minute(not_before)
    if not 0 <= (end-start).days <= MAX_HORIZON_DAYS:
        raise ValueError('Informe um horizonte de até 367 dias.')
    horizon = end
    if allow_late:
        horizon += min(EXTRA_PLANNING_DAYS,(date.max-end).days)*DAY
    resources = staffing_resources(resources)
    people, teams, boxes = (resources[k] for k in ('people','teams','boxes'))
    absences=resources.get('absences',[])
    cycles,away=work_cycles(people),absence_periods(absences)
    civil_windows=uses_civil_windows(calendar,people)
    custom = any(p.get('shifts') for p in people)

    @cache
    def day_availability(value):
        return {person['id']: person_day_windows(value,calendar,person,cycles,away) for person in people}

    def daily_timeline(value):
        return [(a,b) for a,b,_ in shift_partition(
            [work_periods.office_windows(value,calendar), *day_availability(value).values()])]

    scheduling_calendar = calendar
    if custom and not civil_windows:
        windows = [calendar['shifts'], *(p['shifts'] for p in people if p.get('shifts'))]
        scheduling_calendar = {**calendar, 'shifts': [(a,b) for a,b,_ in shift_partition(windows)]}
    timeline, spans = build_timeline(scheduling_calendar, start, horizon, not_before,
                                     daily_windows=daily_timeline if civil_windows else None)
    # Routine commitments are external to the reform scope. Never create reform
    # tasks or physical weights for them. Index by day and split at boundaries.
    external_by_day=defaultdict(list)
    for record in external_reservations:
        first,last=(datetime.fromisoformat(record[k]) for k in ('start','end'))
        if first.tzinfo or last.tzinfo or last<=first:
            raise ValueError('Reserva externa inválida: use horários locais e fim após início.')
        for d in dates(max(start,first.date()),min(horizon,last.date())):
            external_by_day[str(d)].append((first,last,record))
    by_id = {t['id']:t for t in tasks}
    if not tasks or len(by_id)!=len(tasks):
        raise ValueError('Cadastre um escopo com chaves únicas.')
    check_graph(by_id, finished)
    if validate_only:
        return preflight(tasks, resources, finished), []
    check_absences(absences)
    ordered=dispatch_order(tasks,fleet_sequence)
    weeks={fleet:(week,str(day(week)+6*DAY)) for fleet,week in (fleet_weeks or {}).items()}
    started_fleets=set()
    priority={t['id']:i for i,t in enumerate(ordered)}
    box_options={t['id']:[box for box in boxes if box_handles(box,t)] if t['resource'] else [None] for t in tasks}
    main_boxes=common_main_boxes(tasks,boxes)
    for task in tasks:
        if task['resource']=='Principal':
            box_options[task['id']]=[box for box in box_options[task['id']] if box['id'] in main_boxes[task['fleet']]]
    active_teams={team['id']:team for team in teams}
    team_options=staffing_coverage(tasks, resources)
    preparation=set(preparation) if allow_late else set()
    preparation_ids={t['id'] for t in tasks if allow_late and t.get('preparation',(t['class'],t['stage']) in preparation)}
    group_boxes=defaultdict(set)
    fleet_remaining=Counter(t['fleet'] for t in tasks)
    preparation_queue=defaultdict(set)
    entered_main_box=set()
    for t in tasks:
        if t['resource']=='Principal':
            group_boxes[t['group']].update(box['id'] for box in box_options[t['id']])
    waits=defaultdict(Counter)
    considered=set()
    results, errors = dict(finished), []
    pins = {}
    for t in ordered:
        if t['resource']=='Principal':
            pins.setdefault(t['fleet'],[])
            pins[t['fleet']].append(t['id'])
    main_remaining={fleet:len(keys) for fleet,keys in pins.items()}
    # Reserve a main box as a continuous stay from the first main stage until all main stages finish.
    stays = {}
    for fleet,box in (occupied or {}).items():
        keys=pins.get(fleet,())
        if keys and box in main_boxes[fleet]:
            stays[fleet]=dict(fleet=fleet,box=box,start=timeline[0][0].isoformat())
    observed_entries=set(stays)
    observed_entries.update(row['fleet'] for row in finished.values() if row.get('resource')=='Principal')
    main_orders=defaultdict(list)
    seen_main=set()
    for task in ordered:
        fleet=task['fleet']
        if fleet in pins and fleet not in seen_main:
            main_orders[task['group']].append(fleet)
            seen_main.add(fleet)
    main_ranks={fleet:index for group in main_orders.values() for index,fleet in enumerate(group)}
    entry_observations={}
    entry_waits=defaultdict(list)
    stay_log = []
    pending={t['id']:t for t in ordered}
    running={}
    scopes={task['id']:continuity_key(task) for task in ordered}
    reserves=cache(reserves_between_stages)
    specialty_tasks=defaultdict(set)
    for key,scope in scopes.items():
        specialty_tasks[scope].add(key)
    bound_crews={}
    crew_owners=defaultdict(Counter)
    fixed_crews=fixed_crews or {}

    def bind_crew(key, members):
        retained=bound_crews.get(key, ())
        added=tuple(member for member in members if member not in retained)
        bound_crews[key]=retained+added
        if reserves(key):
            for member in added:
                crew_owners[member][key[0]]+=1

    def reserved_for_other_fleet(person, fleet):
        owners=crew_owners.get(person)
        return bool(owners and fleet not in owners)

    for specialty,members in fixed_crews.items():
        if specialty in specialty_tasks and not any(reserved_for_other_fleet(person,specialty[0]) for person in members):
            bind_crew(specialty,members)

    def free_crew(key):
        members=bound_crews.pop(key)
        if not reserves(key):
            return
        for member in members:
            owners=crew_owners[member]
            owners[key[0]]-=1
            if not owners[key[0]]:
                del owners[key[0]]
            if not owners:
                del crew_owners[member]

    task_starts={**(actual_starts or {}),**{key:row['start'] for key,row in finished.items()}}
    ready={}

    # Índice de elegibilidade: só percorre, a cada intervalo, as atividades cujas predecessoras já
    # liberaram o ponto de partida. As demais aguardam um evento de término ou de início.
    successors=defaultdict(list)
    unresolved={}
    start_rules=set()
    for key,t in pending.items():
        waiting=0
        for dep in t['deps']:
            kind=dependency_rule(t,dep)[0]
            successors[dep].append((key,kind))
            released=task_starts.get(dep) if kind=='II' else results.get(dep,{}).get('end')
            waiting+=not released
            if kind=='II':
                start_rules.add(key)
        unresolved[key]=waiting
    # Atividades com regra início-início continuam visíveis: podem entrar no mesmo despacho da predecessora.
    eligible={key for key in pending if not unresolved[key] or key in start_rules}

    def release(dep,kind):
        for key,rule in successors.get(dep,()):
            if rule==kind and key in pending:
                unresolved[key]-=1
                if not unresolved[key]:
                    eligible.add(key)
    transfer=timedelta(minutes=calendar.get('box_move_minutes',0))
    last_box={}
    current_day = None
    day_minutes = sum((b-a).total_seconds()/60 for a,b in spans)
    work_dates = tuple(dict.fromkeys(first.date() for first, _ in timeline))
    reductions = []
    for box in boxes:
        previous_capacity = None
        for period in box.get('periods', [box]):
            capacity = period['capacity']
            boundary = period.get('start')
            if (box['kind']=='Principal' and boundary and str(start)<=boundary<=str(horizon)
                    and previous_capacity is not None and capacity<previous_capacity):
                reductions.append((box['id'], boundary, capacity))
            previous_capacity = capacity
    person_minutes, available_minutes, box_minutes, box_capacity_minutes = (Counter() for _ in range(4))

    def utilization(person):
        ident = person['id']
        return person_minutes[ident]/available_minutes[ident] if available_minutes[ident] else 0

    def box_utilization(box):
        return box_minutes[box['id']]/box_capacity_minutes[box['id']] if box and box_capacity_minutes[box['id']] else 0

    def available_at(task):
        key=task['id']
        if key not in ready:
            required=[]
            for dep in task['deps']:
                kind,lag=dependency_rule(task,dep)
                point=task_starts.get(dep) if kind=='II' else results.get(dep,{}).get('end')
                if not point:
                    return None
                required.append(ceil_minute(datetime.fromisoformat(dependency_delay(point,lag))))
            ready[key]=max(required,default=datetime.min)
        return ready[key]

    def observe_entry(task, a, d, failed):
        fleet=task['fleet']
        for earlier in main_orders[task['group']][:main_ranks[fleet]]:
            if earlier in observed_entries or earlier in entry_observations:
                continue
            steps=[pending[key] for key in pins[earlier] if key in pending]
            if not steps:
                continue
            reasons=set()
            for step in steps:
                key=step['id']
                week=weeks.get(earlier)
                if (week and earlier not in started_fleets and not week[0]<=d<=week[1]
                    or step.get('earliest') and d<step['earliest']
                    or not allow_late and step.get('latest') and d>step['latest']):
                    reasons.add('Fora da janela disponível para iniciar a etapa')
                    continue
                released=available_at(step)
                if released is None or released>a:
                    reasons.add('Predecessoras aguardando liberação ou defasagem')
                    continue
                observed=failed.get(key)
                if not observed:
                    # A etapa poderia ser elegível. Sem uma recusa observada, o cálculo não explica a passagem.
                    break
                reasons.update(WAIT_REASONS[cause] for cause in observed)
            else:
                entry_observations[earlier]=dict(passed_by=fleet,at=a.isoformat(),reasons=sorted(reasons))

    @cache
    def required_work(key):
        seen, stack = set(), [key]
        while stack:
            current = stack.pop()
            if current not in seen:
                seen.add(current)
                stack.extend(dep for dep in by_id[current]['deps'] if dep not in finished)
        return frozenset(seen)

    def preserves_bound_work(specialty, assigned):
        """Confere se as reservas podem ser liberadas em alguma ordem sem formar um ciclo."""
        crews={**bound_crews,specialty:assigned}
        holders=defaultdict(set)
        for scope, members in crews.items():
            if reserves(scope):
                for member in members:
                    holders[member].add(scope)
        requirements={}
        for scope in crews:
            chain=frozenset().union(*(required_work(key) for key in specialty_tasks[scope]))
            work=[]
            for key in chain & pending.keys():
                task=pending[key]
                task_scope=scopes[key]
                size=task['crew']
                fixed=set(crews.get(task_scope,fixed_crews.get(task_scope, ()))[:size])
                if key in running:
                    fixed={person['id'] for person in running[key][1]}
                pools=[qualified for ident,qualified in team_options[key].items()
                       if size<=min(len(qualified),team_class_capacity(active_teams[ident],task['class']))
                       and fixed<=qualified]
                if pools:
                    work.append((task_scope,size,fixed,pools))
            requirements[scope]=work

        def can_release(scope, kept):
            for task_scope, size, fixed, pools in requirements[scope]:
                if task_scope in crews and task_scope not in kept:
                    continue
                for pool in pools:
                    available={person for person in pool
                               if not any(owner in kept and owner[0]!=task_scope[0]
                                          for owner in holders.get(person, ()))}
                    if len(available)>=size and fixed<=available:
                        break
                else:
                    return False
            return True

        kept=set(crews)
        while kept:
            released={scope for scope in kept if can_release(scope,kept)}
            if not released:
                return False
            kept-=released
        return True

    def can_keep_crew(specialty, team, crew):
        """Evita fixar a primeira etapa em equipe que não comporte uma etapa posterior."""
        for key in specialty_tasks[specialty]:
            task=pending[key]
            size=task['crew']
            qualified=team_options[key].get(team['id'], ())
            if (size<=min(len(qualified),team_class_capacity(team,task['class']))
                    and all(person['id'] in qualified for person in crew[:size])):
                continue
            if any(size<=min(len(pool),team_class_capacity(active_teams[ident],task['class']))
                   for ident,pool in team_options[key].items()):
                return False
        return True

    @cache
    def crew_window_shortfall(key, team_id, retained, from_day, needed):
        """Estimativa de disponibilidade conjunta na janela, antes da disputa por agenda."""
        task = by_id[key]
        pool = team_options[key].get(team_id, ())
        size = task['crew']
        if size > len(pool) or not set(retained)<=pool:
            return 0  # A cobertura estrutural é avaliada separadamente.
        first = max(from_day, task.get('earliest') or from_day)
        last = task.get('latest') or str(horizon)
        for date_work in work_dates:
            stamp = str(date_work)
            if stamp < first:
                continue
            if stamp > last:
                break
            if civil_windows:
                availability=day_availability(date_work)
                present={person for person in pool if availability[person]}
            else:
                present={person for person in pool if person_works(person,stamp,cycles,away)}
            if len(present)>=size and all(person in present for person in retained):
                if civil_windows:
                    required=[availability[p] for p in retained]
                    needed-=sum(b-a for a,b,n in shift_partition(availability[p] for p in present)
                                if n>=size and all(any(x<=a and b<=y for x,y in w) for w in required))
                elif custom:
                    selectable=[persons[p].get('shifts') or calendar['shifts'] for p in present]
                    required=[persons[p].get('shifts') or calendar['shifts'] for p in retained]
                    needed-=60*sum(shift_hours([(a,b)]) for a,b,n in shift_partition(selectable)
                                   if n>=size and all(any(x<=a and b<=y for x,y in w) for w in required))
                else:
                    needed -= day_minutes
                if needed<=0:
                    return 0
        return 1

    def future_conflicts(specialty, current, team, members, from_day):
        if not (cycles or away or custom):
            return 0
        return sum(crew_window_shortfall(key,team['id'],members[:pending[key]['crew']],from_day,
                                        float(pending[key]['duration'])*60)
                   for key in sorted(specialty_tasks[specialty]-{current}))

    persons = {person['id']:person for person in people}
    primary = {}
    support_tasks = set()
    for key, pools in team_options.items():
        classification = by_id[key]['class']
        qualified = set().union(*pools.values())
        primary[key] = {ident for ident in qualified if classification in persons[ident].get('classes', ())}
        if any(classification in persons[ident].get('secondary_classes', ()) for ident in qualified):
            support_tasks.add(key)
    registered_count=Counter(person['team'] for person in people)
    capacity_details = {}
    entry_delays = {}
    queue_waits = defaultdict(dict)
    scarce_steps = defaultdict(list)
    for fleet, keys in pins.items():
        counts = {key:sum(len(pool) for pool in team_options[key].values()) / by_id[key]['crew'] for key in keys}
        smallest = min(counts.values())
        scarce_steps[fleet] = [key for key in keys if counts[key] == smallest]

    index=0
    while index<len(timeline):
        a,b=timeline[index]
        if cancelled():
            raise InterruptedError()
        if index%32==0:
            progress(index/max(1,len(timeline)))
        d=a.date().isoformat()
        stamp=a.isoformat()
        if d != current_day:
            active_boxes = {row['id']: resource_on(row, d) for row in boxes}
            admission_limits = {}
            for ident,boundary,capacity in limits:
                if d<boundary:
                    admission_limits[ident]=min(admission_limits.get(ident,capacity),capacity)
            group_capacity={group:max(1,sum(active_boxes[box]['capacity'] for box in box_ids if active_boxes[box]))
                            for group,box_ids in group_boxes.items()}
            people_by_team = defaultdict(list)
            availability=day_availability(a.date()) if civil_windows else None
            for person in people:
                team = person['team']
                present=bool(availability[person['id']]) if civil_windows else person_works(person['id'],d,cycles,away)
                if active_teams.get(team) and present:
                    people_by_team[team].append(person)
                    available_minutes[person['id']] += (sum(y-x for x,y in availability[person['id']]) if civil_windows else
                        shift_hours(person.get('shifts') or calendar['shifts'])*60 if custom else day_minutes)
            box_day_minutes=sum(y-x for x,y in daily_timeline(a.date())) if civil_windows else day_minutes
            for ident,box in active_boxes.items():
                if box:
                    box_capacity_minutes[ident] += box_day_minutes * box['capacity']
            team_by_person = {p['id']: team for team, assigned in people_by_team.items() for p in assigned}
            day_roster = people_by_team
            current_day = d
        if civil_windows:
            people_by_team=defaultdict(list,{
                team:[p for p in crew if covers_window(availability[p['id']],a,b)]
                for team,crew in day_roster.items()})
            team_by_person={p['id']:team for team,crew in people_by_team.items() for p in crew}
        elif custom:
            first, last = a.strftime('%H:%M'), b.strftime('%H:%M')
            people_by_team = defaultdict(list, {
                team: [p for p in crew if any(x <= first and last <= y for x,y in p.get('shifts') or calendar['shifts'])]
                for team, crew in day_roster.items()
            })
            team_by_person = {p['id']: team for team, crew in people_by_team.items() for p in crew}
        busy_people,busy_team,busy_box=set(),defaultdict(int),defaultdict(set)
        busy_class=defaultdict(int)
        fleet_boxes = {}
        external_fleets=set()
        external_wake=b
        external_boxes=defaultdict(set)
        for first,last,record in external_by_day.get(d,()):
            if a<first<external_wake: external_wake=first
            if a<last<external_wake: external_wake=last
            if first<=a<last:
                external_fleets.add(record['fleet'])
                if record.get('box'):
                    external_boxes[record['box']].add(record['fleet'])
                    busy_box[record['box']].add(record['fleet'])
                for ident in record.get('people',()):
                    if ident in busy_people: continue
                    busy_people.add(ident)
                    team=team_by_person.get(ident)
                    if team:
                        busy_team[team]+=1
                        busy_class[(team,record.get('class'))]+=1
        bound_fleets={key[0] for key in bound_crews}
        def order(item):
            key,t=item
            if key in running or key in ongoing:
                return (0,key not in running,priority[key])
            if key not in preparation_ids:
                fleet=t['fleet']
                if prioritize_box_release and scopes[key][1]=='Rodante/Borracharia':
                    releases_box=(t['resource']=='Principal' and fleet in stays and main_remaining[fleet]==1)
                    if releases_box or fleet_remaining[fleet]==1:
                        return (1,False,0,t.get('latest') or '',priority[key])
                return (1,fleet not in bound_fleets,1,'',priority[key])
            capacity=group_capacity.get(t['group'],1)
            queued=len(preparation_queue[t['group']])
            # Prioritize productive work and avoid accumulating preparation at full receiving boxes.
            return (2,queued>=capacity,-t['priority'],queued/capacity,priority[key])

        candidates=[]
        failed_entry={}
        wake=external_wake
        for key in eligible:
            t=pending[key]
            week=weeks.get(t['fleet'])
            if week and t['fleet'] not in started_fleets and not week[0]<=d<=week[1]:
                continue
            if t.get('earliest') and d<t['earliest']:
                continue
            if not allow_late and t.get('latest') and d>t['latest']:
                continue
            start_at=available_at(t)
            if start_at is None:
                # An início-início predecessor can enter this same dispatch.
                if any(dependency_rule(t,dep)[0]=='II' for dep in t['deps']):
                    candidates.append((key,t))
            elif start_at<=a:
                candidates.append((key,t))
            elif start_at<wake:
                wake=start_at
        candidates.sort(key=order)
        occupancy=Counter(stay['box'] for stay in stays.values())
        occupancy.update({box:len(fleets-{f for f,v in stays.items() if v['box']==box}) for box,fleets in external_boxes.items()})
        def can_enter(task):
            if not task['resource']:
                return True
            fleet=task['fleet']
            return any(active_boxes[box['id']] and
                       (stays.get(fleet,{}).get('box')==box['id'] or
                        occupancy[box['id']] < min(active_boxes[box['id']]['capacity'],
                                                    admission_limits.get(box['id'],active_boxes[box['id']]['capacity'])))
                       for box in box_options[task['id']])

        # Dentro das vagas disputadas, tente primeiro quem já pode iniciar o trabalho mais restrito.
        ready_ids={key for key,_ in candidates}
        working_people={p['id'] for _,crew,_,_,_ in running.values() for p in crew}
        entry_ready={}
        for key,task in candidates:
            fleet=task['fleet']
            if task['resource']!='Principal' or fleet in stays or fleet in entry_ready:
                continue
            entry_ready[fleet]=any(step in ready_ids and any(
                sum(person in team_by_person and not reserved_for_other_fleet(person,fleet)
                    and person not in working_people
                    for person in pool)>=by_id[step]['crew']
                for pool in team_options[step].values()) for step in scarce_steps[fleet])
        entry_positions=defaultdict(list)
        for pos,(key,task) in enumerate(candidates):
            if task['resource']=='Principal' and task['fleet'] in entry_ready and key not in ongoing and key not in running:
                entry_positions[tuple(box['id'] for box in box_options[key])].append(pos)
        for box_ids,positions in entry_positions.items():
            vacancies=sum(max(0,min(active_boxes[box]['capacity'],admission_limits.get(box,active_boxes[box]['capacity']))-occupancy[box])
                          for box in box_ids if active_boxes[box])
            competing_fleets={candidates[pos][1]['fleet'] for pos in positions}
            if not vacancies or len(competing_fleets)<=vacancies:
                continue
            ordered_entries=sorted((candidates[pos] for pos in positions),key=lambda pair:not entry_ready[pair[1]['fleet']])
            for pos,entry in zip(positions,ordered_entries):
                candidates[pos]=entry

        # Conclusão prevista da preparação já iniciada, em minutos úteis restantes.
        upcoming={}
        def forecast_preparation(dep,remaining):
            if dep not in preparation_ids and not by_id[dep].get('preparation'):
                return
            for key,rule in successors.get(dep,()):
                if key not in pending or rule!='TI' or not primary[key]:
                    continue
                task=pending[key]
                if (not can_enter(task) or dependency_rule(task,dep)[1] or
                        any(other!=dep and other not in results for other in task['deps']) or
                        task.get('earliest') and d<task['earliest'] or
                        not allow_late and task.get('latest') and d>task['latest']):
                    continue
                for person in primary[key]:
                    upcoming[person]=min(upcoming.get(person,float('inf')),remaining/MICROSECONDS_PER_MINUTE)
        for dep,(_,_,_,remaining,_) in running.items():
            forecast_preparation(dep,remaining)
        # Duas passagens permitem tentar trabalho principal viável antes de conceder apoio.
        assigned=[]
        deferred=[]
        support_retry=set()
        for key,t in candidates:
            retry=key in support_retry
            start_at=available_at(t)
            if start_at is None or start_at>a:
                if start_at is not None:
                    wake=min(wake,start_at)
                elif key not in deferred:
                    deferred.append(key)
                    candidates.append((key,t))
                continue
            considered.add(key)
            causes=set()
            if t['fleet'] in external_fleets:
                waits[key].update({'routine_reserved'})
                if t['resource']=='Principal' and t['fleet'] not in observed_entries: failed_entry[key]={'routine_reserved'}
                continue
            classification=t['class']
            if key in running:
                choices=[running[key][:3]]
            else:
                compatible=box_options[key]
                if t['resource']=='Principal' and t['fleet'] in stays:
                    compatible=[box for box in compatible if box['id']==stays[t['fleet']]['box']]
                if t['resource'] and not any(active_boxes[box['id']] for box in compatible):
                    causes.add('box_inactive')
                choices=[]
                compatible_teams=[active_teams[ident] for ident in team_options[key]]
                if not compatible_teams:
                    causes.add('team_inactive')
                specialty=scopes[key]
                fixed=bound_crews.get(specialty, fixed_crews.get(specialty, ()))
                required=fixed[:t['crew']]
                binding=len(specialty_tasks[specialty])>1 and len(fixed)<t['crew']
                for team in compatible_teams:
                    qualified=team_options[key][team['id']]
                    free=[p for p in people_by_team[team['id']]
                          if p['id'] not in busy_people and p['id'] in qualified]
                    available=[p for p in free if not reserved_for_other_fleet(p['id'],t['fleet'])]
                    def crew_rank(person):
                        members=(*required,person['id'])
                        shortfall=future_conflicts(specialty,key,team,members,d) if binding else 0
                        return shortfall,person_class_rank(person,classification),utilization(person),person['id']

                    available.sort(key=crew_rank)
                    if key in support_tasks and not retry and key not in ongoing:
                        if any(person_class_rank(person,classification)==2 and person['id'] not in required for person in available):
                            support_retry.add(key)
                        available=[person for person in available if person['id'] in required or
                                   person_class_rank(person,classification)!=2]
                    if retry and upcoming and not required:
                        commitment=support_commitment(specialty_tasks[specialty],pending,running)
                        held={person['id'] for person in available if person_class_rank(person,classification)==2
                              and upcoming.get(person['id'],float('inf'))<commitment}
                        if held:
                            causes.add('primary_due')
                            available=[person for person in available if person['id'] not in held]
                    on_hand={p['id']:p for p in available}
                    if len(available)>=t['crew'] and all(person in on_hand for person in required):
                        crew=[on_hand[person] for person in required]
                        for candidate in available:
                            if len(crew)==t['crew']:
                                break
                            if candidate['id'] in required:
                                continue
                            next_crew=[*crew,candidate]
                            if not binding or (can_keep_crew(specialty,team,next_crew) and
                                               preserves_bound_work(specialty,tuple(p['id'] for p in next_crew))):
                                crew.append(candidate)
                        if len(crew)==t['crew']:
                            choices.extend((team,crew,box) for box in compatible)
                        else:
                            causes.add('crew_reserved')
                    elif fixed:
                        causes.add('crew_unavailable')
                    elif len(free)>=t['crew']:
                        causes.add('crew_reserved')
                    else:
                        causes.add('people')
                choices.sort(key=lambda choice: (
                    future_conflicts(specialty,key,choice[0],tuple(person['id'] for person in choice[1]),d) if binding else 0,
                    sum(person_class_rank(person,classification) for person in choice[1]),
                    sum(utilization(person) for person in choice[1])/len(choice[1]),
                    box_utilization(choice[2]),choice[0]['id'],choice[2]['id'] if choice[2] else '',
                ))
            for team, crew, box in choices:
                if any(reserved_for_other_fleet(p['id'],t['fleet']) for p in crew):
                    causes.add('crew_reserved')
                    continue
                if any(team_by_person.get(p['id']) != team['id'] or p['id'] in busy_people
                       for p in crew):
                    causes.add('people')
                    continue
                if busy_team[team['id']]+len(crew)>team['capacity']:
                    available_staff=[person for person in people_by_team[team['id']] if person['id'] in
                                     team_options[key][team['id']] and person['id'] not in busy_people and
                                     not reserved_for_other_fleet(person['id'],t['fleet'])]
                    capacity_details[key]=(f"{team['id']} · {stamp[:16].replace('T',' ')} · "
                        f"{registered_count[team['id']]} cadastrados · {len(available_staff)} compatíveis livres · "
                        f"{busy_team[team['id']]}/{team['capacity']} vagas ocupadas · "+
                        ', '.join(p.get('name') or p['id'] for p in crew))
                    causes.add('team_capacity')
                    continue
                class_key=(team['id'],classification)
                if busy_class[class_key]+len(crew)>team_class_capacity(team,classification):
                    causes.add('class_capacity')
                    continue
                if box:
                    box = active_boxes[box['id']]
                    if not box:
                        causes.add('box_inactive')
                        continue
                    if fleet_boxes.get(t['fleet'],box['id']) != box['id']:
                        causes.add('fleet_location')
                        continue
                    prior=last_box.get(t['fleet'])
                    if prior and prior[0]!=box['id'] and a<prior[1]+transfer:
                        causes.add('box_transfer')
                        wake=min(wake,prior[1]+transfer)
                        continue
                    box_fleets=busy_box[box['id']].copy()
                    if box['kind']=='Principal':
                        box_fleets.update(f for f,stay in stays.items() if stay['box']==box['id'])
                    if t['fleet'] not in box_fleets and len(box_fleets)>=box['capacity']:
                        for occupant in box_fleets:
                            if occupant in stays:
                                queue_waits[occupant].setdefault(t['fleet'],stamp)
                        causes.add('box_capacity')
                        continue
                    if t['fleet'] not in box_fleets and len(box_fleets)>=admission_limits.get(box['id'],box['capacity']):
                        causes.add('box_capacity_change')
                        continue
                if key not in running:
                    # Remove floating-point noise from hours converted from catalogue days.
                    minutes=round(number(t['duration'],Decimal('.01'))*60,9).to_integral_value(rounding=ROUND_CEILING)
                    duration=int(minutes)*MICROSECONDS_PER_MINUTE
                    running[key]=(team,crew,box,duration,[])
                    forecast_preparation(key,duration)
                    started_fleets.add(t['fleet'])
                    bind_crew(scopes[key],(p['id'] for p in crew))
                    if key not in task_starts:
                        task_starts[key]=stamp
                        release(key,'II')
                    if key in preparation_ids and t['fleet'] not in entered_main_box:
                        preparation_queue[t['group']].add(t['fleet'])
                    if t['resource']=='Principal':
                        if t['fleet'] not in observed_entries:
                            observe_entry(t,a,d,failed_entry)
                            observed_entries.add(t['fleet'])
                        entered_main_box.add(t['fleet'])
                        preparation_queue[t['group']].discard(t['fleet'])
                if box:
                    busy_box[box['id']].add(t['fleet'])
                    fleet_boxes[t['fleet']] = box['id']
                    if box['kind']=='Principal':
                        stays.setdefault(t['fleet'],dict(fleet=t['fleet'],box=box['id'],start=a.isoformat()))
                for person in crew:
                    ident = person['id']
                    busy_people.add(ident)
                busy_team[team['id']]+=len(crew)
                busy_class[class_key]+=len(crew)
                support_retry.discard(key)
                assigned.append((key,t,team,crew,box))
                break
            else:
                if not retry and key in support_retry:
                    candidates.append((key,t))
                    continue
                waits[key].update(causes)
                if t['resource']=='Principal' and t['fleet'] not in observed_entries and causes:
                    failed_entry[key]=causes
        interval=round((wake-a).total_seconds()*MICROSECONDS_PER_SECOND)
        elapsed=min((running[key][3] for key,*_ in assigned),default=interval)
        elapsed=min(interval,elapsed)
        slot_end=a+timedelta(microseconds=elapsed)
        minutes=elapsed/MICROSECONDS_PER_MINUTE
        fleet_causes=defaultdict(set)
        for key, causes in failed_entry.items():
            fleet=by_id[key]['fleet']
            if fleet not in observed_entries:
                fleet_causes[fleet].update(causes)
        for fleet, causes in fleet_causes.items():
            periods=entry_waits[fleet]
            reasons=sorted(WAIT_REASONS[cause] for cause in causes)
            if periods and periods[-1]['end']==stamp and periods[-1]['reasons']==reasons:
                periods[-1]['end']=slot_end.isoformat()
                periods[-1]['minutes']+=minutes
            else:
                periods.append(dict(start=stamp,end=slot_end.isoformat(),minutes=minutes,reasons=reasons))
        for key,t,team,crew,box in assigned:
            _,_,_,remaining,slots=running[key]
            slots.append(dict(start=stamp,end=slot_end.isoformat(),minutes=minutes))
            for person in crew:
                person_minutes[person['id']]+=minutes
            if box:
                last_box[t['fleet']]=(box['id'],slot_end)
            running[key]=(team,crew,box,remaining-elapsed,slots)
            if remaining==elapsed:
                total=fsum(slot['minutes'] for slot in slots)
                for slot in slots:
                    slot['weight']=float(t['backlog'])*slot['minutes']/total
                results[key]={**t,'team':team['id'],'origin':team.get('origin',''),'people':sorted(p['id'] for p in crew),
                              'box':box['id'] if box else '', 'start':slots[0]['start'],'end':slots[-1]['end'],'slots':slots}
                if t['resource']=='Principal':
                    main_remaining[t['fleet']]-=1
                fleet_remaining[t['fleet']]-=1
                if not fleet_remaining[t['fleet']]:
                    preparation_queue[t['group']].discard(t['fleet'])
                del pending[key]
                del running[key]
                eligible.discard(key)
                release(key,'TI')
                specialty=scopes[key]
                specialty_tasks[specialty].remove(key)
                if not specialty_tasks[specialty]:
                    free_crew(specialty)
        for fleet,stay in stays.items():
            busy_box[stay['box']].add(fleet)
        interval_minutes = minutes
        for ident,fleets in busy_box.items():
            if active_boxes[ident]:
                box_minutes[ident] += interval_minutes*len(fleets-external_boxes.get(ident,set()))
        for fleet in list(stays):
            if not main_remaining[fleet]:
                stay=stays.pop(fleet)
                stay_log.append({**stay,'end':max(results[key]['end'] for key in pins[fleet])})
        if not pending:
            break
        if slot_end<b:
            timeline[index]=(slot_end,b)
        else:
            index+=1
    roots = {}
    def blockers(key):
        stack = [key]
        while stack:
            current = stack[-1]
            deps = [dep for dep in pending[current]['deps'] if dep in pending]
            unknown = next((dep for dep in deps if dep not in roots), None)
            if unknown is not None:
                stack.append(unknown)
                continue
            roots[current] = frozenset().union(*(roots[dep] for dep in deps)) if deps else frozenset([current])
            stack.pop()
        return roots[key]

    work_days = {a.date().isoformat() for a, _ in timeline}
    structural = preflight([t for t in pending.values()], resources, finished)
    for key,t in pending.items():
        deps=[dep for dep in t['deps'] if dep in pending]
        if deps:
            kind, reason = 'dependency', 'Predecessoras pendentes: '+', '.join(deps)
        elif t['fleet'] in weeks and t['fleet'] not in started_fleets:
            kind, reason = 'window', 'A frota não encontrou horário e recursos compatíveis na semana de '+weeks[t['fleet']][0]+'.'
        elif not any(in_period({'start':t.get('earliest'),'end':None if allow_late else t.get('latest')},d) for d in work_days):
            kind, reason = 'window', 'A janela da etapa não tem dia útil dentro do horizonte.'
        elif key not in considered:
            kind, reason = 'window', 'As predecessoras terminaram sem restar um horário útil para iniciar a etapa.'
        elif key in structural:
            kind, reason = structural[key]
            guidance = GUIDANCE.get(kind)
            if guidance:
                reason += ' '+guidance
        else:
            kind='availability'
            limit='até o fim do horizonte' if allow_late or not t.get('latest') or t['latest']>str(end) else 'até o prazo da etapa'
            reason=f'A etapa não foi concluída {limit}.'
            if waits[key]:
                causes=sorted(waits[key],key=lambda value:(-waits[key][value],value))
                reason+=' Restrições observadas incluem '+', '.join(WAIT_REASONS[cause].lower() for cause in causes)+'.'
        if key in capacity_details:
            reason+=' Capacidade observada: '+capacity_details[key]+'.'
        errors.append(dict(id=key, reason=reason, period=f'{start} a {horizon}', kind=kind,
                           remaining_minutes=running[key][3]/MICROSECONDS_PER_MINUTE if key in running else None,
                           deps=deps, blockers=sorted(blockers(key)) if deps else [],
                           **{field:t[field] for field in ('fleet','stage','equipment','class','group','sector','backlog','earliest','latest','duration','crew')}))
    rows=[row for key,row in results.items() if key not in finished]
    finish=max((planned_end_day(row['end']) for row in rows),default='')
    by_fleet_rows=defaultdict(list)
    for row in rows:
        by_fleet_rows[row['fleet']].append(row)
    for stay in stay_log:
        fleet=stay['fleet']
        restricted=[r for r in by_fleet_rows[fleet] if r['id'] in scarce_steps[fleet] and r['box']==stay['box']]
        if restricted:
            first=min(restricted,key=lambda r:r['start'])
            if first['start']>=stay['start']:
                entry_delays[fleet]=dict(box=stay['box'],entry=stay['start'],start=first['start'],sector=first['sector'],
                        causes=[WAIT_REASONS[cause] for cause,_ in waits[first['id']].most_common()
                                if cause not in ('box_capacity','box_transfer')],
                        waiting=sorted((other for other,stamp in queue_waits[fleet].items() if stamp<first['start']),key=fleet_order))
    conflicts = []
    for ident,boundary,capacity in reductions:
        stamp = boundary+'T00:00:00'
        def present_at_reduction(stay):
            return stay['box']==ident and (stay['start']<stamp or
                (occupied or {}).get(stay['fleet'])==ident and stamp<=timeline[0][0].isoformat())

        crossing = [stay for stay in stay_log if present_at_reduction(stay) and stamp<stay['end']]
        crossing.extend(stay for stay in stays.values() if present_at_reduction(stay))
        if len(crossing)>capacity:
            fleets = sorted(stay['fleet'] for stay in crossing)
            task = by_id[pins[fleets[0]][0]]
            reason = (f'O box {ident} passa a ter {capacity} vaga(s) em {boundary}, mas as frotas '
                      f'{", ".join(fleets)} ainda ocupam o box. Revise a ocupação antes de aprovar.')
            error = dict(id=task['id'],reason=reason,period=boundary,kind='box',deps=[],blockers=[],
                         **{field:task[field] for field in ('fleet','stage','equipment','class','group','sector',
                                                           'backlog','earliest','latest','duration','crew')})
            conflicts.append(((ident,boundary,capacity),error))
    return dict(rows=rows,errors=errors,calendar=calendar,resources=resources,stays=stay_log,dispatch_version=1,
                entry_waits=dict(entry_waits),entry_observations=entry_observations,entry_delays=entry_delays,capacity_details=capacity_details,
                deadline_alerts=deadline_alerts(tasks,rows,resources,team_options,calendar,sorted(day(d) for d in work_days)),
                start=str(start),end=max(str(end),finish),target_end=str(end),allow_late=allow_late), conflicts

def validate_actual(value, today, clock=None):
    pct=number(value.get('pct'),0,100)
    state=value.get('status')
    parsed = {}
    for field, label in (('actual_start', 'Início real'), ('actual_end', 'Fim real')):
        try:
            parsed[field] = record_time(value[field]) if value.get(field) else None
        except ValueError:
            raise ValueError('Informe uma data válida para o '+label.lower()+', com hora no formato HH:MM quando preenchida.') from None
    start,end=parsed['actual_start'],parsed['actual_end']
    if end and (not start or after_record_time(start,end)):
        raise ValueError('O fim informado exige início e não pode ser anterior a ele.')
    from execution_policy import actual_state
    actual_state(state,pct,start,end,STATES)
    reference=clock or today.isoformat()
    return [value for value in (start,end) if value and after_record_time(value,reference)]

def physical(plan, actual, cut, calendar, *, include_plan=True, as_of=None, history=None):
    planned, real = defaultdict(float), defaultdict(float)
    issues=[]
    denominator=sum(t['backlog'] for t in plan)
    reference=as_of or cut.isoformat()
    for t in plan:
        if include_plan and not t.get('outside'):
            if not t['slots']:
                issues.append(t['id']+' sem cargas diárias aprovadas.')
            for slot in t['slots']:
                planned[slot['start'][:10]]+=slot['weight']
        percent=0
        for stamp,value in progress_points((history or {}).get(t['id']),actual.get(t['id'],{})):
            if after_record_time(stamp,reference):
                break
            real[stamp[:10]]+=t['backlog']*(value-percent)/100
            percent=value
    return dict(planned=planned,real=real,denominator=denominator,issues=issues)


def started_outside(plan_rows, tasks, actual, reference, allowed=None):
    """Atividades fora do plano aprovado que já têm avanço apontado.

    O trabalho feito permanece no escopo operacional consolidado e no detalhamento de extras. Estas linhas não
    alteram o denominador da Curva S do compromisso aprovado; são apropriadas separadamente, sem cargas planejadas.
    """
    approved = {row['id'] for row in plan_rows}
    found = []
    for task in tasks:
        record = actual.get(task['id']) or {}
        start = record.get('actual_start')
        if (task['id'] in approved or not start or after_record_time(start, reference)
                or not (record.get('pct') or 0) > 0 or (allowed and not allowed(task['fleet']))):
            continue
        found.append({**task, 'slots': [], 'outside': True})
    return found


NO_GROUP = 'Sem grupo'


def completed_activities(rows, actual, reference):
    count = 0
    for row in rows:
        record = actual.get(row['id'], {})
        end = record.get('actual_end')
        if record.get('status') == STATES[2] and end and not after_record_time(end, reference):
            count += 1
    return count


def group_progress(rows, tasks, actual, cut, calendar, as_of=None, history=None, stale=()):
    """Avanço físico até a data de corte por grupo de equipamentos e, dentro do grupo, por frota.

    O grupo vem do cadastro atual da atividade (o mesmo que a tela usa nos filtros); sem cadastro vale o grupo da linha
    aprovada. As horas são aditivas por atividade: a soma dos grupos é o total da Curva S, e a diferença entre realizado
    e previsto de cada frota mostra quanto ela pesa nesse total.

    `stale_behind_hours` é a parte dessa diferença que vem de etapas sem apontamento recente (`stale`), para separar o
    atraso confirmado do apontamento esquecido.
    """
    group_of = {task['id']: task.get('group') for task in tasks}
    cut_day = str(cut)
    groups = defaultdict(lambda: defaultdict(list))
    for row in rows:
        groups[group_of.get(row['id']) or row.get('group') or NO_GROUP][row['fleet']].append(row)
    result = {}
    reference = as_of or cut_day
    for group, fleets in groups.items():
        entry = dict(planned_hours=0.0, realized_hours=0.0, denominator=0.0, stale_behind_hours=0.0,
                     completed_activities=0, fleets={}, daily_planned=defaultdict(float), daily_real=defaultdict(float))
        for fleet, items in sorted(fleets.items()):
            progress = physical(items, actual, cut, calendar, as_of=as_of, history=history)
            entry['completed_activities'] += completed_activities(items, actual, reference)
            behind = 0.0
            for row in items:
                if row['id'] in stale:
                    single = physical([row], actual, cut, calendar, as_of=as_of, history=history)
                    behind += max(0.0, fsum(h for d, h in single['planned'].items() if d <= cut_day)
                                  - fsum(h for d, h in single['real'].items() if d <= cut_day))
            item = dict(planned_hours=fsum(hours for day, hours in progress['planned'].items() if day <= cut_day),
                        realized_hours=fsum(hours for day, hours in progress['real'].items() if day <= cut_day),
                        denominator=progress['denominator'],
                        stale_behind_hours=behind)
            entry['fleets'][fleet] = item
            for day, hours in progress['planned'].items():
                if day <= cut_day: entry['daily_planned'][day] += hours
            for day, hours in progress['real'].items():
                if day <= cut_day: entry['daily_real'][day] += hours
            for key in ('planned_hours', 'realized_hours', 'denominator', 'stale_behind_hours'):
                entry[key] += item[key]
        # Six weekly accumulated points from the same physical appropriation as the current curve.
        # These are retrospective allocations, not immutable snapshots recorded in each week.
        today = date.fromisoformat(cut_day)
        monday = today - timedelta(days=today.weekday())
        points = [min(today, monday - timedelta(weeks=i) + timedelta(days=6)) for i in range(5, -1, -1)]
        den = entry['denominator']
        planned, real = entry.pop('daily_planned'), entry.pop('daily_real')
        first = min((*planned, *real), default=None)
        entry['weekly'] = [dict(cut=d.isoformat(), deviation_pp=(round(100*(fsum(v for k,v in real.items() if k<=d.isoformat())-fsum(v for k,v in planned.items() if k<=d.isoformat()))/den, 2) if den and first and d.isoformat()>=first else None)) for d in points]
        result[group] = entry
    return result


def fleet_progress(fleets, tasks, actual, cut, calendar, approved=None, *, as_of=None, history=None):
    """Consolidate physical progress using one scope and one cutoff per fleet."""
    catalog=defaultdict(list)
    baseline=defaultdict(list)
    for task in tasks:
        if task['fleet'] in fleets:
            catalog[task['fleet']].append(task)
    if approved:
        for task in approved['rows']:
            if task['fleet'] in fleets:
                baseline[task['fleet']].append(task)
    result={}
    cut_day=str(cut)
    for fleet in sorted(catalog.keys()|baseline.keys()):
        committed=baseline[fleet]
        extra=started_outside(committed,catalog[fleet],actual,as_of or cut_day) if committed else []
        rows=committed if committed else catalog[fleet]
        source='baseline' if committed else 'catalog'
        approved_ids={row['id'] for row in committed}
        progress=physical(rows,actual,cut,approved['calendar'] if committed else calendar,
                          include_plan=bool(committed),as_of=as_of,history=history)
        extras=physical(extra,actual,cut,calendar,include_plan=False,as_of=as_of,history=history)
        extra_real=fsum(hours for slot_day,hours in extras['real'].items() if slot_day<=cut_day)
        backlog=progress['denominator']
        planned=fsum(hours for slot_day,hours in progress['planned'].items() if slot_day<=cut_day) if committed else None
        realized=fsum(progress['real'].values())
        planned_pct=100*planned/backlog if backlog and planned is not None else None
        realized_pct=100*realized/backlog if backlog else None
        deviation=None
        if planned_pct is not None and realized_pct is not None:
            deviation=0 if isclose(realized_pct,planned_pct,rel_tol=0,abs_tol=1e-8) else realized_pct-planned_pct
        result[fleet]=dict(basis=source,backlog_hours=backlog,planned_hours=planned,realized_hours=realized,
                           planned_pct=planned_pct,realized_pct=realized_pct,deviation_pp=deviation,
                           outside_activity_count=sum(task['id'] not in approved_ids for task in catalog[fleet]) if committed else 0,
                           outside_counted=len(extra), scope='approved_fixed' if committed else 'catalog_current',
                           extra_backlog_hours=extras['denominator'], extra_realized_hours=extra_real,
                           operational_backlog_hours=backlog+extras['denominator'],
                           operational_realized_hours=realized+extra_real,
                           operational_realized_pct=(100*(realized+extra_real)/(backlog+extras['denominator'])
                                                     if backlog+extras['denominator'] else None),
                           issues=progress['issues'])
    return dict(cut=cut_day,fleets=result)
