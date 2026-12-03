"""Routine orders are deliberately not reform activities. Reservations share the approved calendar.
All writes must run in Store.db(write=True), including validation and insertion.
"""
from operational_errors import BoxCompatibility, CrewQualification, DependencyPending, PhysicalDecision, TeamCapacity, WorkingWindow
from datetime import datetime, timedelta
import json
from collections import defaultdict
from uuid import UUID, uuid4
import motor
import work_periods
from executor_exclusivity import busy_roster
from box_release import OFFICE_TZ
from freshness import working_hours
import admission_staff
import physical_registry
from operational_errors import CrewBusy, BoxFull
import execution_fields
import operational_calendar
import operational_dependencies
from routine_presence import (begin_physical_visit, closed_physical_visits, confirm_routine_presence,
                              release_order_box, require_routine_departure)

SCHEMA = '''
CREATE TABLE IF NOT EXISTS routine_order (
 id TEXT PRIMARY KEY, fleet TEXT NOT NULL, version INTEGER NOT NULL, data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS routine_order_fleet ON routine_order(fleet);
'''
TYPES = ('Corretiva','Preventiva')
OPEN = ('Programada','Em andamento')

def listing(db):
    orders=[dict(json.loads(r['data']), id=r['id'], fleet=r['fleet'], version=r['version']) for r in db.execute('SELECT * FROM routine_order ORDER BY id')]
    for o in orders:
        for i,s in enumerate(o['stages']):s.setdefault('stage_id',str(i))
    return orders

def active(db):
    return [(o,s) for o in listing(db) for s in o['stages'] if s['status']=='Em andamento' and not s.get('paused')]

def physical_positions(db):
    return physical_registry.projected(db, {})

def physical_visits(db):
    return [(o,s) for o in listing(db) for s in o['stages'] if physical_registry.stage_present(s)]

def text(v,label,limit=200,required=True):
    if not isinstance(v,str) or len(v.strip())>limit or (required and not v.strip()):
        raise ValueError('Confira '+label+'.')
    return v.strip()

def moment(v):
    if not isinstance(v,str) or len(v)!=16: raise ValueError('Informe data e hora completas.')
    d=datetime.fromisoformat(v)
    if d.isoformat(timespec='minutes')!=v: raise ValueError('Informe data e hora locais.')
    return d

def local(v):
    d=datetime.fromisoformat(v)
    return d.astimezone(OFFICE_TZ).replace(tzinfo=None) if d.tzinfo else d

def overlaps(a,b,c,d): return a<d and c<b

def get_plan(store,db):
    b,_=store.baselines(db)
    return b['plan'] if b else {}

def reservation_plan(store,db,observed=None):
    # Independent agenda is opt-in; legacy deployments retain the approved reservations until activation.
    import operational_agenda
    config,_=store.config(db)
    import live_agenda
    approved=get_plan(store,db)
    config=live_agenda.project(store,db,config,observed or datetime.now(OFFICE_TZ),approved)
    return operational_agenda.operation_plan(config,approved)

def reserve_segments(plan,start,end,box):
    """Approved person slots and physical stays, deduplicated by fleet for capacity."""
    for r in plan.get('rows',[]):
        if not r.get('start') or not r.get('end'): continue
        if not overlaps(start,end,local(r['start']),local(r['end'])): continue
        for slot in r.get('slots') or [r]:
            a,b=local(slot['start']),local(slot['end'])
            if overlaps(start,end,a,b):
                yield (a,b,r['fleet'],r.get('box'),set(r.get('people',[])))
    # Conservatively retain the approved fixed crew between its first and last stage
    # in the same fleet/specialty, except lubrication (the motor shares its agenda).
    continuity=defaultdict(list)
    for r in plan.get('rows',[]):
        if not r.get('start') or not r.get('end') or not r.get('sector'): continue
        key=motor.continuity_key(r)
        if motor.reserves_between_stages(key):
            for p in r.get('people',[]): continuity[(key,p)].append((local(r['start']),local(r['end'])))
    for ((fleet,sector),person),slots in continuity.items():
        if len(slots)<2: continue
        a,b=min(x[0] for x in slots),max(x[1] for x in slots)
        if overlaps(start,end,a,b): yield (a,b,fleet,None,{person})
    for r in plan.get('stays',[]):
        a,b=local(r['start']),local(r['end'])
        if overlaps(start,end,a,b): yield (a,b,r['fleet'],r['box'],set())

def effective_orders(db,config,observed, *, reform_plan=None, project_future=True, source_orders=None):
    """Project the balance of active routine stages without rewriting the order.

    Current actual work has priority; a pending exit or total impediment blocks
    the physical box without creating a fictitious release date or productive HH.
    """
    from copy import deepcopy
    orders=listing(db) if source_orders is None else deepcopy(source_orders);res=config['resources']
    clock=observed.astimezone(OFFICE_TZ).replace(tzinfo=None,second=0,microsecond=0)
    cycles=motor.work_cycles(res['people']);away=motor.absence_periods(res.get('absences',[]))
    roster={p['id'] for p in res['people']}
    for o in orders:
        for s in o['stages']:
            if s.get('exit_pending') or s['status']=='Programada' and s.get('entry_confirmed_at'):
                s['operational_hold']=True
                if s['status']=='Programada':s['operational_warning']='Entrada confirmada · aguardando início da execução'
                continue
            if s['status']!='Em andamento':continue
            if s.get('paused'):
                if s.get('resume_booked') and local(s['end'])>clock:
                    s.update(rolling=True,operational_slots=s.get('planned_slots',[]),operational_history_slots=[])
                else:
                    s.update(rolling=True,operational_slots=[],operational_history_slots=[],operational_hold=not s.get('removed_from_box'),operational_warning='Suspensa · retomar ou programar saldo',resume_booked=False)
                continue
            if s.get('impediment'):
                s.update(operational_hold=True,operational_slots=[],operational_warning='Impedimento ativo · saída sem previsão')
                continue
            old=s.get('planned_slots') or [s]
            original=sum((local(w['end'])-local(w['start'])).total_seconds()/60 for w in old)
            from maintenance_balance import remaining_hours
            left=remaining_hours(float(s.get('original_minutes',original))/60,s)*60
            future=sum(max(0,(local(w['end'])-max(clock,local(w['start']))).total_seconds()/60) for w in old)
            if not s.get('last_resumed_at') and future+0.1>=left and local(s['end'])>clock and not (s.get('remaining_hours') is not None and abs(future-left)>0.1):continue
            if not set(s['people'])<=roster:
                s.update(operational_hold=True,operational_warning='Executante atual não cadastrado · revisar saldo')
                continue
            try:
                slots=[];remaining=left
                crew_calendar=motor.crew_calendar(config,s['people'])
                civil_windows=motor.uses_civil_windows(crew_calendar)
                timeline,_=motor.build_timeline(crew_calendar,clock.date(),clock.date()+timedelta(days=89),not_before=clock)
                paused=set() if s.get('last_resumed_at') else set(s.get('skip_days') or ())
                for a,b in timeline:
                    if a.date().isoformat() in paused:continue
                    if not civil_windows and not all(motor.person_works(p,a.date().isoformat(),cycles,away) for p in s['people']):continue
                    minutes=min(remaining,(b-a).total_seconds()/60)
                    if minutes<=0:break
                    # Keep full minutes, rounding the last fraction conservatively.
                    from math import ceil
                    finish=min(b,a+timedelta(minutes=ceil(minutes)))
                    slots.append(dict(start=a.isoformat(timespec='minutes'),end=finish.isoformat(timespec='minutes'),minutes=(finish-a).total_seconds()/60))
                    remaining-=minutes
                    if remaining<=0.00001:break
                if remaining>0.00001 or not slots:raise WorkingWindow('Sem escala disponível para o saldo em 90 dias.')
                s.update(operational_slots=slots,operational_history_slots=[w for w in old if local(w['end'])<=clock],operational_start=slots[0]['start'],operational_end=slots[-1]['end'],rolling=True)
            except ValueError as exc:
                s.update(operational_hold=True,operational_warning=str(exc))
    if project_future:
        import operational_agenda
        from routine_projection import project
        if reform_plan is None: reform_plan=operational_agenda.plan(config) if operational_agenda.get(config)['enabled'] else {}
        orders=project(config,orders,clock,reform_plan,extra=cc_blocking(db))
    return orders


def reservations(orders,skip=None, *, include_future=True):
    for o in orders:
        if o['id']==skip: continue
        for s in o['stages']:
            entered=s['status']=='Programada' and bool(s.get('entry_confirmed_at'))
            if s.get('dependency_hold') and not entered or not include_future and s['status']=='Programada' and not entered:continue
            if entered:
                # Presence is real and has no guessed departure. The original
                # crew reservation remains a booking, never productive work.
                yield (local(s['physical_start']),datetime(9999,12,30,23,59),o['fleet'],s['box'],set())
                if include_future:
                    for w in s.get('planned_slots') or [s]:
                        yield (local(w['start']),local(w['end']),o['fleet'],None,set(s['people']))
                continue
            if s.get('operational_hold') or s.get('paused') and not s.get('resume_booked') and not s.get('removed_from_box'):
                # Only validation consumes this open-ended hold; it is not a release forecast.
                a=local(s.get('physical_start') or s.get('actual_start') or s['start'])
                yield (a,datetime(9999,12,30,23,59),o['fleet'],s['box'],set())
                continue
            if s['status'] in OPEN and (not s.get('paused') or s.get('resume_booked') and not s.get('operational_warning')):
                # Physical visit may outlast the productive slots; do not count twice.
                a,b=local(s['start'] if s.get('removed_from_box') else s.get('physical_start') or s['start']),local(s.get('operational_end') or s['end'])
                yield (a,b,o['fleet'],s['box'],set())
                for w in s.get('operational_slots',s.get('planned_slots') or [s]):
                    yield (local(w['start']),local(w['end']),o['fleet'],None,set(s['people']))

def cc_blocking(db, skip=None, include_future=True):
    """Executantes ocupados por serviços em centro de custo (sem frota/box)."""
    import cost_center
    return cost_center.reservations(db, skip, include_future)


def planning_reservations(db,config):
    """Immutable snapshot for a simulation; routine is never added to reform tasks."""
    classes={a['fleet']:a['class'] for a in config['equipment']}
    return [dict(start=a.isoformat(),end=b.isoformat(),fleet=f,box=k,people=sorted(p),**{'class':classes.get(f)})
            for a,b,f,k,p in (*reservations(listing(db)),*cc_blocking(db))]


def uncertain_visits(db, observed, start, end):
    """Conservatively hold affected resources until the simulation horizon."""
    limit=datetime.combine(end+timedelta(days=1),datetime.min.time())
    first=datetime.combine(start,datetime.min.time())
    clock=observed.astimezone(OFFICE_TZ).replace(tzinfo=None)
    for order,stage in physical_visits(db):
        if not stage.get('exit_pending') and local(stage['end'])>clock:
            continue
        since=max(first,local(stage.get('physical_start') or stage['actual_start']))
        if since<limit:
            productive=stage['status']=='Em andamento' and not (stage.get('exit_pending') or stage.get('paused') or stage.get('impediment'))
            yield dict(fleet=order['fleet'],box=stage['box'],people=stage['people'] if productive else [],
                       start=since.isoformat(),end=limit.isoformat())

def require_forecastable(db,observed):
    clock=observed.astimezone(OFFICE_TZ).replace(tzinfo=None)
    for o,s in physical_visits(db):
        if s.get('exit_pending') or local(s['end'])<=clock:
            raise ValueError(f"Frota {o['fleet']} com saída física pendente ou janela excedida. Confirme a saída ou revise o serviço antes de calcular/aprovar novo planejamento.")

def reservation_fingerprint(db,config):
    import hashlib
    return hashlib.sha256(json.dumps(planning_reservations(db,config),sort_keys=True).encode()).hexdigest()


def stage_slots(calendar,stage):
    """Expand an explicitly multishift stage to useful work windows (maximum 90 days)."""
    a,b=moment(stage['start']),moment(stage['end'])
    if b<=a or (b.date()-a.date()).days>90:
        raise ValueError('Informe uma etapa com duração positiva e intervalo de até 90 dias.')
    civil_windows=motor.uses_civil_windows(calendar)
    multi_shift=stage.get('multi_shift')
    if not multi_shift and not civil_windows and a.date()!=b.date():
        raise WorkingWindow('Etapa deve ocorrer em um único dia útil, ou marque vários turnos.')
    windows=[]
    # Pausa programada: dias úteis sem execução dentro do intervalo (cura, peça, terceiro, folga do executante).
    # A frota continua reservada no box; só os executantes ficam livres nesses dias.
    skip=set(stage.get('skip_days') or ())
    for day in motor.civil_days(a,b):
        if day.isoformat() in skip:
            continue
        periods=motor.calendar_day_windows(calendar,day,check_presence=False)
        for first,last in motor.window_datetimes(day,periods):
            start,end=max(a,first),min(b,last)
            if start<end: windows.append((start,end))
    spans_single_window = (len(windows)==1 if not civil_windows else b-a<=timedelta(days=1) and
                           all(left[1]==right[0] for left,right in zip(windows,windows[1:])))
    if not windows or windows[0][0]!=a or windows[-1][1]!=b or (not multi_shift and not spans_single_window):
        raise WorkingWindow('Início e término devem estar dentro de turnos úteis. Para atravessar o intervalo, marque vários turnos.')
    return windows


def skip_days(value, start, end, multi_shift):
    """Normaliza os dias sem execução de uma etapa: datas ISO estritamente entre o primeiro e o último dia."""
    if value in (None, '', []):
        return []
    if not isinstance(value, list) or len(value) > 60 or any(not isinstance(d, str) for d in value):
        raise ValueError('Informe até 60 dias sem execução.')
    if not multi_shift:
        raise ValueError('Dias sem execução exigem etapa em vários turnos ou dias.')
    first, last = moment(start).date(), moment(end).date()
    days = set()
    for raw in value:
        try:
            day = datetime.strptime(raw, '%Y-%m-%d').date()
        except ValueError:
            raise ValueError('Dia sem execução inválido.') from None
        if not first < day < last:
            raise ValueError('Os dias sem execução devem ficar entre o primeiro e o último dia da etapa.')
        days.add(day.isoformat())
    return sorted(days)


def backlog_window(calendar, start, backlog_hours, crew=1, skip=(), off=None):
    """Término da etapa a partir do backlog (HH) e da quantidade de executantes, pelos turnos úteis.

    Duração = backlog ÷ executantes, contada só dentro dos turnos dos dias úteis a partir do início. Devolve o fim e se a
    etapa atravessa intervalo/turno (precisa de "vários turnos"). O início fora de turno avança para o próximo turno.
    """
    try:
        backlog = float(str(backlog_hours).replace(',', '.'))
    except ValueError:
        raise ValueError('Informe o backlog em horas.') from None
    if type(crew) is not int or not 1 <= crew <= 30:
        raise ValueError('Informe de 1 a 30 executantes.')
    if not 0 < backlog <= 2000:
        raise ValueError('O backlog deve ficar entre 0 e 2.000 horas.')
    first = moment(start)
    remaining = backlog / crew * 60
    windows = []
    skip = set(skip or ())
    passed = []
    civil_windows=motor.uses_civil_windows(calendar)
    for day in motor.dates(first.date(), first.date() + timedelta(days=90)):
        if not work_periods.office_open(day,calendar):
            continue
        if day.isoformat() in skip or (off and off(day)):
            passed.append(day.isoformat())
            continue
        periods=motor.calendar_day_windows(calendar,day)
        if civil_windows and not periods:
            passed.append(day.isoformat())
        for begin,b in motor.window_datetimes(day,periods):
            a = max(first,begin)
            if a >= b:
                continue
            take = min(remaining, (b - a).total_seconds() / 60)
            from math import ceil
            windows.append((a, a + timedelta(minutes=ceil(take))))
            remaining -= take
            if remaining <= 0.0001:
                end = windows[-1][1]
                begin = windows[0][0]
                paused = [d for d in passed if begin.date().isoformat() < d < end.date().isoformat()]
                contiguous=all(left[1]==right[0] for left,right in zip(windows,windows[1:]))
                multi=len(windows)>1 if not civil_windows else not contiguous or end-begin>timedelta(days=1)
                return dict(start=begin.isoformat(timespec='minutes'), end=end.isoformat(timespec='minutes'),
                            multi_shift=multi or bool(paused), duration_hours=round(backlog / crew, 2),
                            windows=len(windows), skip_days=paused)
    raise WorkingWindow('O backlog não cabe nos turnos úteis dos próximos 90 dias.')


def requested_skip(value):
    if value in (None, '', []):
        return ()
    if not isinstance(value, list) or len(value) > 60 or any(not isinstance(d, str) or len(d) != 10 for d in value):
        raise ValueError('Informe até 60 dias sem execução.')
    return tuple(value)


def off_days(config, people, enabled):
    """Função que diz se algum executante escolhido está de folga/ausente no dia (para pular no cálculo do backlog)."""
    if not enabled or not people:
        return None
    if not isinstance(people, list) or len(people) > 30 or any(not isinstance(p, str) for p in people):
        raise ValueError('Executantes inválidos.')
    res = config['resources']
    known = {p['id'] for p in res['people']}
    chosen = [p for p in people if p in known]
    if not chosen:
        return None
    if motor.uses_civil_windows(motor.crew_calendar(config,chosen)):
        return None
    cycles, away = motor.work_cycles(res['people']), motor.absence_periods(res.get('absences', []))
    return lambda day: not all(motor.person_works(p, day.isoformat(), cycles, away) for p in chosen)


def backlog_hint(db, fleet, name, *, allowed=None):
    """Backlog sugerido para uma etapa: mediana das etapas de mesmo nome já programadas (primeiro desta frota)."""
    from statistics import median
    from standards import fold
    key = fold(name)
    if not key:
        return dict(hours=None, count=0, source='')
    same, other = [], []
    for order in listing(db):
        if allowed is not None and not allowed(order['fleet']):
            continue
        for stage in order['stages']:
            if fold(stage.get('name')) != key or stage.get('status') == 'Cancelada':
                continue
            hours = stage.get('backlog_hours')
            if hours is None:
                minutes = sum(w.get('minutes', 0) for w in stage.get('planned_slots') or [])
                hours = minutes / 60 * max(1, len(stage.get('people') or [])) if minutes else None
            if hours:
                (same if order['fleet'] == fleet else other).append(hours)
    values, source = (same, 'desta frota') if same else (other, 'de outras frotas')
    if not values:
        return dict(hours=None, count=0, source='')
    return dict(hours=round(median(values), 2), count=len(values), source=source)


def box_specialty_matches(box, sector):
    # Legacy catalogues may spell the same specialty without accents or with
    # different case. Compare canonical keys without rewriting persisted names.
    kind = motor.fold(motor.specialty_name(box['kind']))
    return kind == motor.fold('Principal') or kind == motor.fold(motor.specialty_name(sector))


def eligible_crew(config, asset, sector, box_id, start=None, end=None):
    """Qualification only: availability is checked atomically when saving."""
    resources=config['resources']
    box=next((b for b in resources['boxes'] if b['id']==box_id),None)
    if not box:
        return dict(people=[],reason='Selecione um box cadastrado.')
    dates_to_check=[]
    if start and end:
        try:
            a,b=moment(start),moment(end)
            if a<=b and (b-a).days<=366:
                dates_to_check=list(motor.dates(a.date(),b.date()))
        except ValueError:
            pass
    effective=[motor.resource_on(box,str(d)) for d in dates_to_check] if dates_to_check else [box]
    if any(not b or b.get('capacity',0)<1 or b.get('classes') and asset['class'] not in b['classes'] for b in effective):
        return dict(people=[],reason='Box indisponível ou incompatível com a classe da frota.')
    if any(not box_specialty_matches(b, sector) for b in effective):
        return dict(people=[],reason='Especialidade incompatível com o box auxiliar selecionado.')
    task=dict(id='routine',sector=sector,group=asset['group'],**{'class':asset['class']})
    coverage=motor.staffing_coverage([task],resources)['routine']
    teams={t['id']:t for t in resources['teams']}
    ids=sorted({p for team,people in coverage.items() if motor.team_class_capacity(teams[team],asset['class'])>0 for p in people})
    return dict(people=ids,reason='' if ids else 'Nenhum executante habilitado para esta especialidade e classe.')


def crew_covers_slots(config,people,slots):
    calendar=motor.crew_calendar(config,people)
    if motor.uses_civil_windows(calendar):
        windows={day:motor.calendar_day_windows(calendar,day) for day in {a.date() for a,_ in slots}}
        return all(motor.covers_window(windows[a.date()],a,b) for a,b in slots)
    resources=config['resources']
    cycles,away=motor.work_cycles(resources['people']),motor.absence_periods(resources.get('absences',[]))
    return all(motor.person_works(p,str(a.date()),cycles,away) for a,_ in slots for p in people)


def resource_check(config,asset,s):
    res=config['resources']; slots=stage_slots(motor.crew_calendar(config,s.get('people')),s)
    a,b=moment(s['start']),moment(s['end'])
    box_record=next((x for x in res['boxes'] if x['id']==s['box']),None)
    if not box_record: raise BoxCompatibility('Box indisponível ou incompatível com a classe da frota.')
    # A physical stay continues through nights, weekends and holidays. Use the
    # most restrictive capacity for the whole reservation, never invent vacancies.
    boxes=[motor.resource_on(box_record,str(d)) for d in motor.civil_days(a,b)]
    if any(not box or box.get('capacity',0)<1 or box.get('classes') and asset['class'] not in box['classes'] for box in boxes):
        raise BoxCompatibility('Box indisponível ou incompatível com a classe da frota durante a reserva.')
    box=min(boxes,key=lambda x:x['capacity'])
    if any(not box_specialty_matches(b, s['sector']) for b in boxes):
        raise BoxCompatibility('Especialidade incompatível com o box auxiliar selecionado.')
    task={'id':'routine','sector':s['sector'],'group':asset['group'],'class':asset['class']}
    eligible=motor.staffing_coverage([task],res)['routine']; chosen=set(s['people'])
    if not chosen or not any(chosen<=people for people in eligible.values()):
        raise CrewQualification('Selecione executantes habilitados de uma mesma equipe para esta especialidade e classe.')
    people={p['id']:p for p in res['people']}; teams={t['id']:t for t in res['teams']}
    team=teams[people[next(iter(chosen))]['team']]
    if len(chosen)>motor.team_class_capacity(team,asset['class']): raise TeamCapacity('Capacidade da equipe excedida.')
    if not crew_covers_slots(config,chosen,slots):
        raise WorkingWindow('Executante ausente ou de folga em um dos dias programados.')
    return box


def execution_window(config, asset, stage, clock, plan, other, *, same_order=(), live=False):
    """Validate admission now, not the historical booking. Keep commitments unchanged.

    The remainder is projected by effective_orders after actual start. A current
    reservation, incompatible resource, shift or physical occupation is not waived.
    """
    if asset.get('archived'):raise ValueError('Frota arquivada; reative o cadastro antes de iniciar.')
    now=local(clock) if isinstance(clock,str) else clock
    if not live and now<local(stage.get('original_start') or stage['start']):
        raise WorkingWindow('Atividade ainda não liberada pelo horário programado.')
    if not live and now.date().isoformat() in (stage.get('skip_days') or []):
        raise WorkingWindow('Dia sem execução programada.')
    candidate={**stage,'start':now.isoformat(timespec='minutes'),
               'end':(now+timedelta(minutes=1)).isoformat(timespec='minutes'),
               'multi_shift':False,'skip_days':[]}
    if live:
        # Resuming productive work is not a scheduling operation. The caller
        # separately verifies current physical presence and exclusive resources.
        box=resource_check(config,asset,candidate)
        task=dict(id='routine',sector=stage['sector'],group=asset['group'],**{'class':asset['class']})
        admission_staff.check_execution_crew(config,task,set(stage['people']),now)
        return box
    return check_reservation(config,asset,candidate,plan,other,same_order=same_order)


def check_reservation(config,asset,s,plan,other, *, same_order=()):
    box=resource_check(config,asset,s); a,b=local(s['start']),local(s['end']); chosen=set(s['people'])
    seg=[r for r in (*reserve_segments(plan,a,b,s['box']),*other) if overlaps(a,b,r[0],r[1])]
    windows=stage_slots(motor.crew_calendar(config,s.get('people')),s)
    for x,y,f,station,people in seg:
        if f==asset['fleet']:
            raise CrewBusy(f'Conflito de agenda: frota {f} já reservada de {x:%d/%m %H:%M} a {y:%d/%m %H:%M}.')
        if chosen&people and any(overlaps(u,v,x,y) for u,v in windows):
            raise CrewBusy(f'Conflito de agenda: executantes selecionados já reservados de {x:%d/%m %H:%M} a {y:%d/%m %H:%M}.')
    peers=[r for r in same_order if overlaps(a,b,r[0],r[1])]
    for x,y,_,station,people in peers:
        if station and station!=s['box']:
            raise PhysicalDecision('A frota não pode ocupar dois boxes no mesmo intervalo. Ajuste as dependências ou a janela.')
        if chosen&people and any(overlaps(u,v,x,y) for u,v in windows):
            raise CrewBusy('Etapas paralelas da mesma ordem exigem executantes distintos.')
    # Sweep all changes rather than counting distinct fleets across the entire stage.
    points={a,b}|{max(a,x) for x,y,f,k,p in seg if k==s['box']}|{min(b,y) for x,y,f,k,p in seg if k==s['box']}
    for at in sorted(points)[:-1]:
        occupants={f for x,y,f,k,p in seg if k==s['box'] and x<=at<y}
        if len(occupants)>=box['capacity']: raise BoxFull(f'Capacidade programada do box atingida no intervalo: {s["box"]}, {at:%d/%m %H:%M}. Revise a programação.')
    from operational_policy import require_interval_capacity
    classes={x['fleet']:x['class'] for x in config['equipment']}
    classes.update({r['fleet']:r['class'] for r in plan.get('rows',[]) if 'class' in r})
    proposed=[(u,v,asset['fleet'],s['box'],chosen) for u,v in windows]
    require_interval_capacity(config['resources'],proposed,[*seg,*peers],classes,asset['class'])
    return box

def order_conflicts(db,config,plan,observed=None, *, projected_orders=None):
    orders=projected_orders if projected_orders is not None else effective_orders(db,config,observed,reform_plan=plan) if observed else listing(db)
    assets={x['fleet']:x for x in config['equipment']}
    extra=list(cc_blocking(db))
    result=[]
    for o in orders:
        for i,s in enumerate(o['stages']):
            if s['status'] in OPEN and (not s.get('paused') or s.get('resume_booked')):
                if s.get('dependency_hold'):
                    result.append(dict(id=o['id'],stage=i,fleet=o['fleet'],os=o['os'],name=s['name'],start=s['start'],reason=s.get('operational_warning','Etapa bloqueada')));continue
                try:
                    if o['fleet'] not in assets: raise ValueError('Frota de manutenção de rotina não está mais no cadastro.')
                    check_reservation(config,assets[o['fleet']],s,plan,[*reservations(orders,o['id']),*extra],
                        same_order=own_segments(o,i))
                except ValueError as exc: result.append(dict(id=o['id'],stage=i,fleet=o['fleet'],os=o['os'],name=s['name'],start=s['start'],reason=str(exc)))
    return result


def check_plan(db,config,plan):
    conflicts=order_conflicts(db,config,plan)
    if conflicts:
        c=conflicts[0]
        raise ValueError(f"Revisar ordem {c['fleet']} · {c['os']} · {c['name']} ({c['start']}): {c['reason']}")

def current_positions(store,db,config,plan,observed):
    from physical_occupancy import reform_positions
    return reform_positions(store,db,config,plan,observed)

def check_physical_capacity(positions, fleet, box, capacity):
    physical_registry.require_consistent(positions,fleet,box)
    occupants = sorted(f for f, position in positions.items() if f != fleet and position.get('box') == box)
    if len(occupants) >= capacity:
        raise BoxFull(f'Box fisicamente ocupado: {box}. Aguarde a saída física.')


def running_reform(store,db,plan,clock):
    if isinstance(clock, datetime):
        clock = clock.isoformat(timespec='minutes')[:16]
    planned={r['id']:r for r in (plan or {}).get('rows',[])}; tasks={r['id']:r for r in store.tasks(db)}
    return [(tasks.get(key,planned.get(key,{})).get('fleet'),busy_roster(r,planned.get(key,{}).get('people',[]),clock))
            for key,r in store.actual(db).items() if r.get('status')=='Em andamento' or busy_roster(r,planned.get(key,{}).get('people',[]),clock)]

def guard_reform(db, fleet, people=(), *, own_hold=None, own_order=None, box=None):
    if people:
        import cost_center
        cost_center.require_people_free(db, people)
    for o,s in physical_visits(db):
        if s.get('exit_pending') and o['id']==own_hold: continue
        if o['id']==own_order and s.get('box')==box:continue
        if o['fleet']==fleet or (s['status']=='Em andamento' and not s.get('paused') and not s.get('impediment') and set(people)&set(s['people'])):
            raise ValueError('Frota ou executantes em manutenção corretiva/preventiva. Conclua o serviço de rotina antes de continuar.')


def own_segments(order, skip_index=None):
    stages=[s for i,s in enumerate(order['stages']) if i!=skip_index]
    return list(reservations([{**order,'stages':stages}]))


def require_routine_entry_resources(store,db,config,plan,order,idx,observed,box,*,admission=True):
    """Common physical and crew gate for starting and resuming routine work."""
    import operational_agenda as agenda
    from unified_admission import require_routine_entry
    stage=order['stages'][idx]; fleet=order['fleet']; crew=set(stage['people'])
    stamp=observed.astimezone(OFFICE_TZ).replace(tzinfo=None).isoformat(timespec='minutes')
    execution=agenda.execution_plan(config,get_plan(store,db))
    from operational_execution import require_resources
    asset=next(a for a in config['equipment'] if a['fleet']==fleet)
    require_resources(store,db,config,execution,stamp,crew,asset['class'],exclude=('Rotina',order['id']+':'+str(stage.get('stage_id',idx))))
    if any(f==fleet for f,_ in running_reform(store,db,execution,stamp)):
        raise ValueError('Frota ou executante em atividade de reforma.')
    positions=current_positions(store,db,config,execution,observed)
    if positions.get(fleet,{}).get('box'):
        raise PhysicalDecision('Confirme a saída da frota do box da reforma antes de iniciar a manutenção.')
    positions=physical_registry.projected(db,positions)
    check_physical_capacity(positions,fleet,stage['box'],box['capacity'])
    registered=physical_registry.current_reform(db)
    if admission:require_routine_entry(db,store,config,plan,order,idx,observed,registered,positions,execution)


def close_impediment(stage,clock):
    for event in stage.get('impediment_history',[]):
        if not event.get('end'): event['end']=clock


def suggest(store,db,payload,own,grants,observed):
    """Bounded read-only search, including useful multi-shift windows.

    The returned limits distinguish an exhausted budget from an impossible plan.
    Orders and external reservations are built once for the complete search.
    """
    if 'plan' not in grants: raise PermissionError('Simulação exige permissão de planejar.')
    if payload.get('database_id')!=store.identity(db): raise ValueError('Base mudou. Atualize a página.')
    fleet=text(payload.get('fleet'),'frota',80); own(fleet)
    config,_=store.config(db); plan=reservation_plan(store,db,observed); orders=listing(db)
    asset=next((a for a in config['equipment'] if a['fleet']==fleet and not a.get('archived')),None)
    if not asset: raise ValueError('Frota não cadastrada.')
    raw=payload.get('stage'); count=payload.get('crew',1)
    if not isinstance(raw,dict) or type(count) is not int or not 1<=count<=30: raise ValueError('Informe a etapa e quantidade de executantes.')
    sector=text(raw.get('sector'),'especialidade'); box=text(raw.get('box'),'box')
    start,end=moment(raw.get('start')),moment(raw.get('end'))
    chosen=raw.get('people',[])
    if not isinstance(chosen,list) or any(not isinstance(p,str) for p in chosen) or len(set(chosen))!=len(chosen): raise ValueError('Executantes inválidos.')
    multi=raw.get('multi_shift') is True
    if chosen and len(chosen)!=count:raise CrewQualification('A quantidade de executantes deve corresponder à equipe selecionada.')
    if multi:
        minutes=sum((b-a).total_seconds()/60 for a,b in stage_slots(motor.crew_calendar(config,chosen),raw))
    else:minutes=(end-start).total_seconds()/60
    if not 1<=minutes<=90*24*60 or not multi and minutes>1440:raise ValueError('Informe duração válida da etapa.')
    horizon=payload.get('horizon_days',90 if multi else 14)
    if type(horizon) is not int or not 1<=horizon<=90:raise ValueError('Horizonte da busca: de 1 a 90 dias.')
    exclude=next((o for o in orders if o['id']==payload.get('id') and o['fleet']==fleet),None)
    # Do not ignore an active order's existing reservations.
    skip=exclude['id'] if exclude and all(s['status']!='Em andamento' for s in exclude['stages']) else None
    others=[*reservations(effective_orders(db,config,observed,reform_plan=plan,source_orders=orders),skip),*cc_blocking(db)]; res=config['resources']; cal=config['calendar']; roster={p['id']:p for p in res['people']}
    eligible=motor.staffing_coverage([dict(id='suggest',sector=sector,group=asset['group'],**{'class':asset['class']})],res)['suggest']
    from itertools import combinations,islice
    from math import comb
    alternatives=[]; attempts=0; combinations_limited=False; reason='Sem janela encontrada no horizonte consultado.'
    impacted=set()
    for r in plan.get('rows',[]):
        if not r.get('start') or not r.get('end') or not overlaps(start,end,local(r['start']),local(r['end'])): continue
        if (r['fleet']==fleet or r.get('box')==box or set(r.get('people',[]))&set(chosen)) and any(overlaps(start,end,local(slot['start']),local(slot['end'])) for slot in r.get('slots') or [r]):
            impacted.add(r['id'])
    impact={'coincidences':len(impacted),'note':'Coincidências no horário solicitado, não previsão de atraso. O plano não foi alterado.'}
    earliest=max(start,observed.astimezone(OFFICE_TZ).replace(tzinfo=None,second=0,microsecond=0))
    def result(stopped=False):
        return dict(alternatives=alternatives,impact=impact,
            note=('Propostas verificadas; confirme toda a ordem ao salvar.' if alternatives else reason)+' A busca limitada não prova ausência de solução.',
            search=dict(start=earliest.isoformat(timespec='minutes'),start_horizon_days=horizon,
                attempts=attempts,attempt_limit=400,combination_limit_per_team=30,result_limit=5,
                duration_minutes=round(minutes,4),multi_shift=multi,
                truncated=bool(stopped or combinations_limited),global_optimization=False))
    search_calendar=motor.crew_calendar(config,chosen) if chosen else cal
    civil_windows=motor.uses_civil_windows(search_calendar,roster.values())
    for offset in range(horizon):
        day=earliest.date()+timedelta(days=offset)
        if civil_windows:
            if chosen:
                spans=motor.calendar_day_windows(search_calendar,day)
            else:
                spans=[(a,b) for a,b,_ in motor.shift_partition(
                    motor.calendar_day_windows(motor.crew_calendar(config,[person]),day) for person in roster)]
            search_windows=motor.window_datetimes(day,spans)
        else:
            if not motor.working(day,cal):
                continue
            spans=search_calendar['shifts'] if chosen else sorted(
                {tuple(w) for person in roster.values() for w in person.get('shifts') or cal['shifts']})
            search_windows=motor.window_datetimes(day,[(work_periods.minute(a),work_periods.minute(b)) for a,b in spans])
        for a,limit in search_windows:
            while a<limit and (multi or civil_windows or a+timedelta(minutes=minutes)<=limit):
                b=a+timedelta(minutes=minutes)
                if a>=earliest:
                    first_end=a+timedelta(minutes=1) if multi else b
                    busy=set().union(*(p for x,y,f,k,p in [*reserve_segments(plan,a,first_end,box),*others] if overlaps(a,first_end,x,y)))
                    crews=[chosen] if chosen else []
                    if not chosen:
                        for pool in eligible.values():
                            ordered=sorted((p for p in pool if p not in busy),key=lambda p:(motor.person_class_rank(roster[p],asset['class']),p))
                            # Bound candidate enumeration for predictable request latency.
                            if len(ordered)>=count and comb(len(ordered),count)>30:combinations_limited=True
                            crews.extend(list(c) for c in islice(combinations(ordered,count),30))
                        crews.sort(key=lambda crew:(sum(motor.person_class_rank(roster[p],asset['class']) for p in crew),crew))
                    for crew in crews:
                        candidate=dict(sector=sector,box=box,people=crew,start=a.isoformat(timespec='minutes'),end=b.isoformat(timespec='minutes'))
                        attempts+=1
                        try:
                            if multi:
                                window=backlog_window(motor.crew_calendar(config,crew),candidate['start'],minutes/60,
                                    skip=requested_skip(raw.get('skip_days')),off=off_days(config,crew,True))
                                candidate.update(window,multi_shift=True)
                            check_reservation(config,asset,candidate,plan,others)
                        except ValueError as exc:
                            reason=str(exc)
                            if attempts>=400:return result(True)
                            continue
                        if candidate not in alternatives: alternatives.append(candidate)
                        break
                    if len(alternatives)>=5 or attempts>=400:return result(True)
                a+=timedelta(minutes=cal['step'])
    return result()


def before_closure(db, ident, stage):
    events=db.execute("SELECT before_data,after_data FROM audit_event WHERE entity=? AND record_key=? "
                      "AND before_data IS NOT NULL AND after_data IS NOT NULL ORDER BY id DESC",
                      ('Ordem de manutenção de rotina',ident))
    def find(raw):
        for index,item in enumerate(json.loads(raw).get('stages',[])):
            if item.get('stage_id',str(index))==stage['stage_id']:
                return item
        return {}
    for before,after in events:
        closed=find(after)
        if closed.get('status')=='Encerrada' and closed.get('actual_end')==(stage.get('closure_original_end') or stage.get('actual_end')):
            prior=find(before)
            if prior.get('status')=='Em andamento' and prior.get('actual_start')==stage.get('actual_start'):
                pct=prior.get('pct')
                if type(pct) in (int,float) and 0<=pct<100:return prior
    return None


def save(store,db,payload,actor,own,grants,observed,can_cost=False):
    if payload.get('action')=='suggest': return suggest(store,db,payload,own,grants,observed)
    config,_=store.config(db); plan=reservation_plan(store,db,observed); orders=listing(db)
    action=payload.get('action'); ident=text(payload.get('id'),'identificador',36)
    try: ident=str(UUID(ident))
    except ValueError: raise ValueError('Identificador inválido.') from None
    old=next((o for o in orders if o['id']==ident),None)
    if payload.get('database_id')!=store.identity(db): raise ValueError('Base mudou. Atualize a página.')
    if old: own(old['fleet'])
    from copy import deepcopy
    physical_before=deepcopy(old)
    history_event=None
    original_os=old.get('os') if old else None
    any_started=bool(old and any(s.get('actual_start') for s in old['stages']))
    if type(payload.get('version')) is not int or payload['version']!=(old['version'] if old else 0):
        from planning import Conflict
        raise Conflict('Ordem alterada por outro usuário. Atualize a página.')
    if action=='correct_os':
        if not old:raise ValueError('Ordem não encontrada.')
        from operational_integrity import correct_order
        order=correct_order(db,old,payload,grants,actor,observed.isoformat(),key='Rotina:'+ident)
    elif action=='cost':
        if not can_cost: raise PermissionError('Custos exigem permissão financeira e acesso à página de custos.')
        if not old: raise ValueError('Ordem não encontrada.')
        values=payload.get('costs'); keys=('planned_labor','planned_material','planned_service','actual_labor','actual_material','actual_service')
        if not isinstance(values,dict) or set(values)!=set(keys): raise ValueError('Informe os seis valores de custo.')
        from decimal import Decimal, InvalidOperation
        cost={}
        for k in keys:
            v=values[k]
            if type(v) not in (str,int,float): raise ValueError('Custo inválido.')
            try: n=Decimal(str(v))
            except InvalidOperation: raise ValueError('Custo inválido.') from None
            if not n.is_finite() or not 0<=n<=Decimal('1000000000') or n!=n.quantize(Decimal('.01')): raise ValueError('Informe valores não negativos, com até duas casas decimais.')
            cost[k]=int(n*100)
        order={**old,'costs_cents':cost}
    elif action in ('save','cancel'):
        if 'plan' not in grants: raise PermissionError('Programação exige permissão de planejar.')
        if old and any(s['status']=='Programada' and s.get('entry_confirmed_at') for s in old['stages']):
            raise PhysicalDecision('Confirme a retirada física antes de alterar ou cancelar a programação da ordem.')
        if old and (any(s['status']=='Em andamento' for s in old['stages']) or not any(s['status']=='Programada' for s in old['stages'])): raise ValueError('Finalize a etapa em execução antes de reprogramar; ordens encerradas não podem ser alteradas.')
        if action=='cancel':
            if not old: raise ValueError('Ordem não encontrada.')
            order=old
            for s in order['stages']:
                if s['status']=='Programada':
                    from operational_integrity import require_transition
                    require_transition(s,'cancel_stage')
                    s['status']='Cancelada'
        else:
            fleet=text(payload.get('fleet'),'frota',80); own(fleet)
            if old and fleet!=old['fleet']: raise ValueError('A frota da ordem não pode ser alterada.')
            asset=next((a for a in config['equipment'] if a['fleet']==fleet and not a.get('archived')),None)
            if not asset: raise ValueError('Frota não cadastrada ou arquivada.')
            if payload.get('type') not in TYPES: raise ValueError('Selecione corretiva ou preventiva.')
            priority=payload.get('priority','Normal')
            if priority not in ('Oportunidade','Normal','Alta','Urgente','Emergencial'): raise ValueError('Prioridade inválida.')
            prefix=[s for s in old['stages'] if s['status']=='Encerrada'] if old else []
            if prefix and (payload.get('type')!=old['type'] or payload.get('os')!=old['os']): raise ValueError('Modalidade e O.S. não podem mudar após execução.')
            raw=payload.get('stages'); stages=list(prefix)
            dependency_inputs=[None for s in prefix]
            existing={s['stage_id']:s for s in (old or {}).get('stages',[]) if s['status']=='Programada'}; used=set()
            if not isinstance(raw,list) or not 1<=len(raw)<=50-len(prefix): raise ValueError('Informe de 1 a 50 etapas.')
            effective=effective_orders(db,config,observed,reform_plan=plan,source_orders=orders)
            shared_reservations=[*reservations(effective,ident),*cc_blocking(db)]
            for item in raw:
                if not isinstance(item,dict): raise ValueError('Etapa inválida.')
                people=item.get('people')
                if not isinstance(people,list) or not 1<=len(people)<=30 or any(not isinstance(p,str) for p in people) or len(set(people))!=len(people): raise CrewQualification('Selecione executantes sem duplicidade.')
                s={k:text(item.get(k),k,200) for k in ('name','sector','box','start','end')}; s.update(people=people,status='Programada',pct=0,impediment='')
                key=item.get('stage_id')
                if key:
                    if not isinstance(key,str) or key not in existing or key in used:raise ValueError('Identidade de etapa inválida. Atualize a ordem.')
                    used.add(key)
                else:key=str(uuid4())
                s['stage_id']=key
                if key in existing:
                    previous=existing[key]
                    visits=closed_physical_visits(previous)
                    if visits:s['physical_visits_history']=visits
                    history=list(previous.get('booking_history',[]))
                    if any(s[k]!=previous.get(k) for k in ('start','end','people','box')):
                        history.append(dict(start=previous['start'],end=previous['end'],people=list(previous['people']),box=previous['box'],changed_at=observed.astimezone(OFFICE_TZ).isoformat(timespec='minutes')[:16]))
                    if history:s['booking_history']=history
                    if 'predecessors' in previous:s['predecessors']=list(previous['predecessors'])
                    if 'dependency_mode' in previous:s['dependency_mode']=previous['dependency_mode']
                if item.get('multi_shift') is True: s['multi_shift']=True
                paused=skip_days(item.get('skip_days'),s['start'],s['end'],s.get('multi_shift'))
                if paused: s['skip_days']=paused
                if item.get('backlog_hours') not in (None,''):
                    try: backlog=float(str(item['backlog_hours']).replace(',','.'))
                    except ValueError: raise ValueError('Backlog da etapa inválido.') from None
                    if not 0<backlog<=2000: raise ValueError('O backlog da etapa deve ficar entre 0 e 2.000 horas.')
                    s['backlog_hours']=round(backlog,2)
                try:
                    check_reservation(config,asset,s,plan,shared_reservations,
                        same_order=own_segments(dict(id=ident,fleet=fleet,stages=stages)))
                except ValueError as exc:
                    raise ValueError(f'Etapa {len(stages)+1} — {s["name"]}: {exc}') from exc
                calendar=motor.crew_calendar(config,s.get('people'))
                s['planned_day_hours']=motor.shift_hours(calendar['shifts'])
                s['planned_calendar']=deepcopy(calendar)
                s['planned_slots']=[dict(start=a.isoformat(timespec='minutes'),end=b.isoformat(timespec='minutes'),minutes=(b-a).total_seconds()/60) for a,b in stage_slots(calendar,s)]
                stages.append(s)
                inherited_sequence=key in existing and existing[key].get('dependency_mode')=='sequence' and item.get('predecessors')==existing[key].get('predecessors') and item.get('dependency_mode')!='explicit'
                dependency_inputs.append(None if inherited_sequence else item.get('predecessors'))
            operational_dependencies.normalize(stages,dependency_inputs)
            order=dict(fleet=fleet,type=payload['type'],description=text(payload.get('description'),'descrição',500),os=text(payload.get('os','A DEFINIR'),'O.S.',100),priority=priority,stages=stages)
            if old and 'costs_cents' in old: order['costs_cents']=old['costs_cents']
    elif action=='reopen':
        if 'edit' not in grants: raise PermissionError('Reabrir exige permissão de apontamento.')
        idx=payload.get('stage')
        if not old or type(idx) is not int or not 0<=idx<len(old['stages']):
            raise ValueError('Etapa inválida.')
        order=old
        stage=order['stages'][idx]
        from operational_integrity import require_transition
        require_transition(stage,'reopen')
        if any(order['stages'][i].get('actual_start') or order['stages'][i]['status'] in ('Em andamento','Encerrada') for i in operational_dependencies.descendant_indices(order['stages'],idx)):
            raise DependencyPending('Uma etapa posterior já iniciou. Confira a sequência antes de corrigir a baixa.')
        reason=text(payload.get('reason'),'o motivo da reabertura')
        previous=before_closure(db,ident,stage)
        if previous is None:
            raise ValueError('Histórico insuficiente para recuperar o avanço anterior desta etapa.')
        stamp=observed.astimezone(OFFICE_TZ).replace(tzinfo=None).isoformat(timespec='minutes')
        if not stage.get('actual_end') or stamp < stage['actual_end']:
            raise ValueError('Confira a data do encerramento antes de reabrir.')
        held=bool(stage.get('exit_pending'))
        stage.setdefault('reopen_history',[]).append(dict(closed_at=stage['actual_end'],at=stamp,actor=actor,reason=reason))
        stage.pop('actual_end')
        stage.pop('closure_original_end',None)
        if not held:stage['queue_since']=stamp
        stage.update(status='Em andamento',pct=previous['pct'],paused=True,resume_booked=False,
                     removed_from_box=not held,exit_pending=False,impediment='')
        if previous.get('remaining_hours') is not None:stage['remaining_hours']=previous['remaining_hours']
        # A correção de baixa não cria impedimento técnico fictício; a pausa e o histórico de reabertura bastam.
    elif action=='edit_details':
        if 'edit' not in grants:raise PermissionError('Alterar os dados da execução exige permissão de edição.')
        if not old:raise ValueError('Ordem não encontrada.')
        idx=payload.get('stage')
        if type(idx) is not int or not 0<=idx<len(old['stages']):raise ValueError('Etapa inválida.')
        order=old;s=order['stages'][idx]
        # Correções cadastrais são auditadas e não reabrem a execução.
        if s['status'] not in (*OPEN,'Encerrada'):raise ValueError('A atividade cancelada não pode ser editada.')
        if 'actual_end' in payload:
            if s['status']!='Encerrada':raise ValueError('Selecione uma etapa encerrada.')
            end=moment(payload['actual_end']).isoformat(timespec='minutes')
            now=observed.astimezone(OFFICE_TZ).replace(tzinfo=None).isoformat(timespec='minutes')
            lower=max([s['actual_start']]+[e['end'] for e in s.get('impediment_history',[]) if e.get('end')])
            descendants=[order['stages'][i] for i in operational_dependencies.descendant_indices(order['stages'],idx)]
            upper=min([now]+[t['actual_start'] for t in descendants if t.get('actual_start')]+([s['physical_end']] if s.get('physical_end') else []))
            if not lower<=end<=upper:raise ValueError('Término incompatível com início, impedimentos, saída física, sucessora ou horário atual.')
            s.setdefault('closure_original_end',s['actual_end'])
            s['actual_end']=end
            import historical_execution
            history_event=historical_execution.evaluate(store,db,'routine',ident+':'+str(s['stage_id']),
                physical_before['stages'][idx],s,payload,grants,actor,observed,
                allows=lambda fleet:_allowed(own,fleet))
        s['name']=text(payload.get('name'),'atividade',200)
        order['os']=text(payload.get('os') or 'A DEFINIR','O.S.',100)
    elif action in ('ready_return','suspend','rebook_balance','resume','swap_crew','rebook_stage','cancel_stage'):
        if not old: raise ValueError('Ordem não encontrada.')
        from routine_lifecycle import change
        order=old
        change(store,db,config,plan,order,payload,grants,observed,actor)
    elif action in ('enter','start','progress','finish','exit'):
        if 'edit' not in grants: raise PermissionError('Apontamento exige permissão de edição.')
        if not old: raise ValueError('Ordem não encontrada.')
        order=old; idx=payload.get('stage')
        if type(idx) is not int or not 0<=idx<len(order['stages']): raise ValueError('Etapa inválida.')
        s=order['stages'][idx]; clock=observed.astimezone(OFFICE_TZ).replace(tzinfo=None).isoformat(timespec='minutes')
        if action=='enter':
            from operational_integrity import require_transition
            require_transition(s,'enter')
            if payload.get('confirmed_entry') is not True:raise PhysicalDecision('Confirme a entrada física no box.')
            confirm_routine_presence(store,db,config,plan,order,idx,observed)
        elif action=='exit':
            from operational_integrity import require_transition
            require_transition(s,'exit')
            if payload.get('confirmed_exit') is not True: raise PhysicalDecision('Confirme a retirada física do box.')
            require_routine_departure(store,db,config,plan,order,idx,observed)
            release_order_box(order,idx,clock)
        elif action=='start':
            if payload.get('confirmed_entry') is not True:raise PhysicalDecision('Confirme a presença física e o início da execução.')
            from operational_crew import select
            select(s,payload,actor,clock)
            projected=next(o for o in effective_orders(db,config,observed,reform_plan=plan) if o['id']==ident)['stages'][idx]
            if projected.get('dependency_hold'):raise ValueError(projected['operational_warning'])
            from operational_integrity import require_transition
            require_transition(s,'start',predecessors=operational_dependencies.predecessors(order['stages'],idx))
            asset=next((a for a in config['equipment'] if a['fleet']==order['fleet']),None)
            if not asset: raise ValueError('Frota não cadastrada.')
            box=execution_window(config,asset,s,clock,plan,[*reservations(effective_orders(db,config,observed,reform_plan=plan),ident),*cc_blocking(db)],same_order=own_segments(order,idx))
            held=next((x for x in order['stages'][:idx] if x.get('exit_pending')),None)
            if held and held['box']!=s['box']: raise PhysicalDecision('Confirme a saída do box anterior antes de transferir a frota.')
            entered=bool(s.get('entry_confirmed_at'))
            resident=next((x for j,x in enumerate(order['stages']) if j!=idx and physical_registry.stage_present(x) and x['box']==s['box']),None)
            guard_reform(db,order['fleet'],own_hold=ident if held else None,own_order=ident if resident or entered else None,box=s['box'])
            require_routine_entry_resources(store,db,config,plan,order,idx,observed,box,admission=not (held or resident or entered))
            if held:
                held.update(exit_pending=False,physical_end=clock,continued_in_box=True)
            presence=s if entered else held or resident
            begin_physical_visit(s,clock,presence)
            s.update(status='Em andamento',actual_start=clock,calendar=config['calendar'],
                     resource_snapshot={k:[dict(r) for r in config['resources'][k] if (k=='people' and r['id'] in s['people']) or (k=='teams' and r['id'] in {p['team'] for p in config['resources']['people'] if p['id'] in s['people']}) or (k=='boxes' and r['id']==s['box'])] for k in ('people','teams','boxes')})
            operational_calendar.capture(s,config,clock)
        else:
            from operational_integrity import require_transition
            require_transition(s,action)
            if action=='finish':
                if (payload.get('confirmed_exit') is True)==(payload.get('keep_box') is True): raise PhysicalDecision('Confirme a saída física do box ou a permanência após conclusão.')
                if payload.get('confirmed_exit') is True:
                    require_routine_departure(store,db,config,plan,order,idx,observed)
                from execution_policy import actual_state
                actual_state('Encerrada',100,s.get('actual_start'),clock)
                close_impediment(s,clock)
                s.pop('remaining_hours',None)
                s.update(status='Encerrada',pct=100,actual_end=clock,impediment='',impediment_code='',impediment_label='',impediment_note='',exit_pending=payload.get('keep_box') is True)
                if not s['exit_pending']:release_order_box(order,idx,clock)
            else:
                pct=payload.get('pct')
                if type(pct) not in (int,float) or not 0<=pct<=99.99: raise ValueError('Avanço entre 0 e 99,99%; conclua para registrar 100%.')
                from execution_policy import actual_state
                actual_state('Em andamento',pct,s.get('actual_start'),None)
                cause=execution_fields.cause_data(payload,s,config)
                reason=cause['impediment']
                if execution_fields.cause_changed(s,cause) or reason and not s.get('impediment_history'):
                    if not reason and s.get('impediment'):
                        import cost_center
                        asset=next((a for a in config['equipment'] if a['fleet']==order['fleet']),None)
                        if not asset:
                            raise ValueError('Frota sem cadastro ativo.')
                        task=dict(id='routine',sector=s['sector'],group=asset['group'],**{'class':asset['class']})
                        admission_staff.check_execution_crew(config,task,set(s['people']),local(clock))
                        cost_center.require_people_free(db, s['people'])
                        import operational_agenda
                        execution = operational_agenda.execution_plan(config, get_plan(store, db))
                        from operational_execution import require_resources
                        require_resources(store,db,config,execution,clock,s['people'],asset['class'],exclude=('Rotina',ident+':'+str(s.get('stage_id',idx))))
                    close_impediment(s,clock)
                    if reason: s.setdefault('impediment_history',[]).append(dict(reason=reason,start=clock,
                        code=cause['impediment_code'],label=cause['impediment_label'],note=cause['impediment_note']))
                from maintenance_balance import revised_hours
                estimate=revised_hours(payload.get('remaining_hours',s.get('remaining_hours')))
                if estimate is None:s.pop('remaining_hours',None)
                else:s['remaining_hours']=estimate
                s.update(pct=pct,**cause)
                if 'notes' in payload:s['notes']=text(payload['notes'],'observações',500,False)
        if action in ('start','progress','finish'):
            if 'name' in payload:s['name']=text(payload['name'],'atividade',200)
            if 'os' in payload:order['os']=text(payload['os'] or 'A DEFINIR','O.S.',100)
            if 'notes' in payload:s['notes']=text(payload['notes'],'observações',500,False)
    else: raise ValueError('Operação inválida.')
    if action in ('start','progress','finish','resume','swap_crew'):
        from os_policy import require_order
        order['os']=require_order(payload.get('os',order.get('os')))
        order['stages'][payload['stage']]['os']=order['os']
    if action!='correct_os' and any_started and order.get('os')!=original_os:
        from operational_integrity import order_change, valid_os, record_order_change
        order_change(original_os,order.get('os'),started=True,grants=grants,reason=None)
        if valid_os(order.get('os')):
            event=record_order_change(db,"Rotina:"+ident,dict(previous=original_os,current=order['os'],reason='Regularização durante apontamento ou edição autorizada'),actor,observed.isoformat())
            order.setdefault('os_history',[]).append(event)
    if old and old.get('os_history') and 'os_history' not in order:
        order['os_history']=old['os_history']
    from operational_integrity import validate_execution
    prior_stages={str(s.get('stage_id',i)):s for i,s in enumerate((physical_before or {}).get('stages',[]))}
    for i,stage in enumerate(order['stages']):
        if stage!=prior_stages.get(str(stage.get('stage_id',i))):validate_execution(stage)
    if history_event:
        order['stages'][payload['stage']].setdefault('historical_reviews',[]).append(historical_execution.summary(history_event))
    order.update(id=ident,version=payload['version']+1,updated_by=actor,updated_at=observed.isoformat())
    db.execute('INSERT INTO routine_order VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET version=excluded.version,data=excluded.data',(ident,order['fleet'],order['version'],json.dumps(order,ensure_ascii=False,allow_nan=False)))
    from physical_occupancy import audit_routine_movement
    audit_routine_movement(db,physical_before,order,observed.isoformat())
    if history_event:
        import historical_execution
        historical_execution.record_event(db,'routine',ident+':'+str(order['stages'][payload['stage']]['stage_id']),history_event)
    return {'ok':True,'order':order if can_cost else {k:v for k,v in order.items() if k!='costs_cents'}}


def _allowed(require,fleet):
    try:require(fleet)
    except PermissionError:return False
    return True


def public_orders(db,config,observed,plan=None,can_cost=False,restricted=False):
    current=observed.astimezone(OFFICE_TZ).replace(tzinfo=None)
    orders=effective_orders(db,config,observed,reform_plan=plan)
    warnings={(c['id'],c['stage']):c['reason'] for c in order_conflicts(db,config,plan,observed,projected_orders=orders)} if plan is not None else {}
    for o in orders:
        if not can_cost: o.pop('costs_cents',None)
        for i,s in enumerate(o['stages']):
            if restricted and s.get('operational_warning'):
                s['operational_warning']='Confira a sequência e os recursos da ordem.'
            if (o['id'],i) in warnings:
                s['resource_warning']=('Recurso indisponível. Confira a equipe, o box e a janela da atividade.'
                                       if restricted else warnings[(o['id'],i)])
            calendar=s.get('physical_calendar') or (config['calendar'] if s.get('calendar_basis')=='crew-v1' else s.get('calendar',config['calendar']))
            s.update(operational_calendar.metrics(s,config,current))
            if (s['status']=='Em andamento' or s.get('exit_pending')) and current>local(s['end']):
                s['overrun_hours']=round(working_hours(local(s['end']),current,calendar,lookback_days=None),4)
            if s['status']=='Programada' and current>=local(s.get('original_end') or s['end']):
                s['missed_window']=True
            for event in s.get('impediment_history',[]):
                event['hours']=round(operational_calendar.crew_hours(local(event['start']),local(event['end']) if event.get('end') else current,
                    operational_calendar.service_calendar(s,config),operational_calendar.resources_for(s,config),s.get('people',[])),4)
    return orders


def cost_totals(db,allows=None):
    """Manual costs in integer cents, independent of the reform's accounting."""
    result={t:{'orders':0,'with_cost':0,'planned_cents':0,'actual_cents':0} for t in TYPES}
    for o in listing(db):
        if allows and not allows(o['fleet']):continue
        total=result[o['type']];total['orders']+=1
        if 'costs_cents' in o:
            total['with_cost']+=1
            total['planned_cents']+=sum(v for k,v in o['costs_cents'].items() if k.startswith('planned_'))
            total['actual_cents']+=sum(v for k,v in o['costs_cents'].items() if k.startswith('actual_'))
    return result
