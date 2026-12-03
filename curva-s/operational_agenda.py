"""Independent operational reform reservations. Approved baseline is read-only.
Persist in relational agenda tables through the compatible settings interface.
All changes run in the same write transaction as other resource reservations.
"""
import agenda_storage
import agenda_lifecycle
from datetime import datetime, timedelta
import physical_registry
import json
import copy
import motor
import work_periods
import agenda_optimizer
import routine_maintenance as routine
from box_release import OFFICE_TZ
from planning import Conflict

KEY = 'operational_agenda'

def get(config):
    return config.get(KEY, {'enabled': False, 'entries': {}})

def plan(config, exclude=None):
    entries=get(config)['entries']
    out = {k:[r for f,e in entries.items() if f!=exclude and not e.get('unresolved') for r in e[k]] for k in ('rows','stays')}
    out['stays'].extend(h for h in get(config).get('unknown_holds', []) if h['fleet'] != exclude)
    return out

def operation_plan(config, approved=None):
    """Effective operational reservations; retain approved dependency metadata for old backups.

    Independent mode deliberately omits unreserved fleets from the operational queue.
    The source objects are never mutated. Baseline remains the KPI reference.
    """
    if not get(config)['enabled']:
        return approved
    approved = approved or {}
    reference = {r['id']: r for r in approved.get('rows', [])}
    current = plan(config)
    rows = [{**reference.get(r['id'], {}), **r, **({'resume_pending': True} if get(config)['entries'].get(r['fleet'], {}).get('resume_booked') else {})} for r in current['rows']]
    return {**approved, 'rows': rows, 'stays': current['stays'],
            'calendar': config['calendar'], 'resources': config['resources'],
            'independent_agenda': True,
            'rolling_agenda': any(e.get('rolling') for e in get(config)['entries'].values()) or bool(get(config).get('unknown_holds'))}


def execution_plan(config, approved=None):
    """Allocation lookup for actual work, including legacy work already under way.

    Never use this projection for future queue/admission decisions.
    """
    if not get(config)['enabled']:
        return approved
    operational = operation_plan(config, approved)
    rows = {r['id']: r for r in (approved or {}).get('rows', [])}
    # Unresolved projections must not erase the last known operational allocation.
    rows.update({r['id']:{**rows.get(r['id'],{}),**r} for e in get(config)['entries'].values() for r in e['rows']})
    rows.update({r['id']: r for r in operational['rows']})
    return {**operational, 'rows': list(rows.values())}


def public(config, allows=lambda f:True, *, include_cc=True):
    state = get(config)
    def visible(item):
        return include_cc if item.get('type') == 'Centro de custo' else allows(item['fleet'])
    entries = {f: e for f, e in state['entries'].items() if allows(f)}
    weeks = {w: {**v, 'items': [i for i in v['items'] if visible(i)]} for w, v in state.get('weeks', {}).items()}
    issues = [i for i in state.get('live_issues', []) if allows(i['fleet'])]
    issues.extend(dict(fleet=f, reason=e['date_review_pending']) for f, e in entries.items() if e.get('date_review_pending'))
    if not include_cc:
        def scoped_reason(item):
            return {**item, 'reason':'A programação exige revisão. Confira os recursos e a janela da sua frota.'}
        issues = [scoped_reason(item) for item in issues]
        entries = {f:{**e, **{key:'Confira os recursos e a janela da frota.'
                             for key in ('date_review_pending','unresolved') if isinstance(e.get(key),str) and e[key]}}
                   for f,e in entries.items()}
    return dict(enabled=state['enabled'], entries=entries, weeks=weeks, live_issues=issues,
                withdrawn={f: v for f, v in state.get('withdrawn', {}).items() if allows(f)},
                priorities={f: v for f, v in state.get('priorities', {}).items() if allows(f)},
                priority_details={f: v for f, v in state.get('priority_details', {}).items() if allows(f)})


def candidate(store,db,config,fleet,date,observed):
    base,_=store.baselines(db)
    if not base: raise ValueError('É necessário um planejamento de reforma aprovado como referência de duração.')
    source=base['plan']; actual=store.actual(db); cal=config['calendar']
    rows=[r for r in source.get('rows',[]) if r['fleet']==fleet and actual.get(r['id'],{}).get('status')!='Encerrada']
    if not rows or any(not r.get('start') or not r.get('end') or not r.get('slots') for r in rows):
        raise ValueError('Frota sem etapas restantes integralmente planejadas. Revise o plano antes de reservar.')
    if any(actual.get(r['id'],{}).get('status')=='Em andamento' or actual.get(r['id'],{}).get('actual_start') for r in rows):
        raise ValueError('Frota já em execução. Consulte a oficina ao vivo; a reserva automática de saldo parcial ainda não está disponível.')
    target=motor.day(date); clock=observed.astimezone(OFFICE_TZ).replace(tzinfo=None)
    if target<clock.date() or not work_periods.office_open(target,cal): raise ValueError('Escolha um dia útil atual ou futuro.')
    first=min(routine.local(r['start']) for r in rows)
    last=max(routine.local(r['end']) for r in rows)
    # Map working dates, keeping the time of day, gaps and parallelism of the original plan.
    old_cal=source['calendar']; start=first.date(); mapping={}; d=target
    civil_windows=motor.uses_civil_windows(old_cal,source.get('resources',{}).get('people',())) or motor.uses_civil_windows(cal,config['resources']['people'])
    if not civil_windows:
        for original in motor.dates(start,last.date()):
            if motor.working(original,old_cal):
                while not motor.working(d,cal): d+=timedelta(days=1)
                if (d-target).days>366: raise ValueError('Reserva acima de um ano; revise o escopo.')
                mapping[original]=d;d+=timedelta(days=1)
    elif (last.date()-start).days>366:
        raise ValueError('Reserva acima de um ano; revise o escopo.')
    def translate(value):
        a=routine.local(value)
        if civil_windows:
            return (a+(target-start)).isoformat(timespec='seconds')
        if a.date() not in mapping: raise ValueError('Horário de referência fora do calendário original.')
        return datetime.combine(mapping[a.date()],a.time()).isoformat(timespec='seconds')
    result=[]
    for r in rows:
        out={k:r[k] for k in ('id','fleet','stage','activity','sector','class','group','box','people') if k in r}
        out['box']=r.get('box') or r.get('required_box');out['people']=r.get('people',[])
        out.update(start=translate(r['start']),end=translate(r['end']),slots=[{**s,'start':translate(s['start']),'end':translate(s['end'])} for s in r['slots']])
        result.append(out)
    if min(routine.local(r['start']) for r in result)<clock: raise ValueError('O primeiro horário da reserva já passou. Escolha o próximo dia útil.')
    # Retain the physical stays overlapping remaining work; clip completed prefix.
    stays=[]
    for s in source.get('stays',[]):
        if s['fleet']!=fleet: continue
        a=max(first,routine.local(s['start']));b=min(last,routine.local(s['end']))
        if a<b: stays.append(dict(fleet=fleet,box=s['box'],start=translate(a.isoformat()),end=translate(b.isoformat())))
    return dict(fleet=fleet,baseline_id=base['id'],start=min(r['start'] for r in result),end=max(r['end'] for r in result),rows=result,stays=stays,work_hours=sum((routine.local(slot['end'])-routine.local(slot['start'])).total_seconds()/3600 for r in result for slot in r['slots']),work_days=len({slot['start'][:10] for r in result for slot in r['slots']}))

def validate(store,db,config,entry,observed,*,live=False,prioritize_active=False):
    fleet=entry['fleet'];asset=next((a for a in config['equipment'] if a['fleet']==fleet and not a.get('archived')),None)
    if not asset: raise ValueError('Frota não cadastrada ou arquivada.')
    other=plan(config,exclude=fleet);orders=[*routine.reservations(routine.effective_orders(db,config,observed,project_future=not prioritize_active),include_future=not prioritize_active),*routine.cc_blocking(db,include_future=not prioritize_active)]
    # Every copied work slot must fit the CURRENT calendar/skills/scale, not the former calendar.
    for r in entry['rows']:
        if not r.get('box') or not r['people']: raise ValueError('Etapa sem box ou executantes definidos.')
        for slot in r['slots']:
            stage=dict(sector=r['sector'],box=r['box'],people=r['people'],start=slot['start'][:16],end=slot['end'][:16])
            routine.check_reservation(config,asset,stage,other,orders)
    for stay in entry['stays']:
        a,b=routine.local(stay['start']),routine.local(stay['end']);box=next((x for x in config['resources']['boxes'] if x['id']==stay['box']),None)
        if not box: raise ValueError('Box da permanência não existe mais.')
        seg=[r for r in (*routine.reserve_segments(other,a,b,stay['box']),*orders) if routine.overlaps(a,b,r[0],r[1])]
        points={a,b}|{max(a,x) for x,y,f,k,p in seg if k==stay['box']}|{min(b,y) for x,y,f,k,p in seg if k==stay['box']}
        caps=[motor.resource_on(box,str(d)) for d in motor.civil_days(a,b)]
        if any(not x or x.get('capacity',0)<1 or x.get('classes') and asset['class'] not in x['classes'] for x in caps): raise ValueError('Box indisponível durante a permanência.')
        for at in sorted(points)[:-1]:
            occupants = sorted({f for x,y,f,k,p in seg if k == stay['box'] and x <= at < y})
            if len(occupants) >= min(x['capacity'] for x in caps):
                end = min(y for x,y,f,k,p in seg if k == stay['box'] and x <= at < y)
                raise ValueError(f"Capacidade do box {stay['box']} atingida entre {at:%d/%m %H:%M} e {min(end,b):%d/%m %H:%M}. Revise a programação.")
        if any(f==fleet for x,y,f,k,p in seg): raise ValueError('Frota já possui outro serviço reservado nesse período.')
    # Continuity is a reservation too: check crew holds between stages, not only visible slots.
    a,b=routine.local(entry['start']),routine.local(entry['end'])
    candidate_segments=list(routine.reserve_segments(entry,a,b,None))
    existing=[r for r in (*routine.reserve_segments(other,a,b,None),*orders) if routine.overlaps(a,b,r[0],r[1])]
    for x,y,f,k,crew in candidate_segments:
        if any(routine.overlaps(x,y,u,v) and (fleet==other_fleet or crew&other_crew) for u,v,other_fleet,other_box,other_crew in existing):
            raise ValueError('Conflito de agenda ou continuidade de executante entre etapas.')
    from operational_policy import require_interval_capacity
    classes={v['fleet']:v['class'] for v in config['equipment']}
    require_interval_capacity(config['resources'],candidate_segments,existing,classes,asset['class'])
    # Real occupation is not a forecast. Reject current conflicts on today's booking;
    # future bookings are planned reservations, subject to revalidation at execution.
    clock=observed.astimezone(OFFICE_TZ).replace(tzinfo=None)
    today_end=datetime.combine(clock.date()+timedelta(days=1),datetime.min.time())
    if a<today_end and b>clock:
        execution=execution_plan(config,routine.get_plan(store,db))
        current=routine.current_positions(store,db,config,execution,observed)
        physical=physical_registry.projected(db,current)
        active=routine.running_reform(store,db,execution,clock)
        active.extend((o['fleet'],set(s['people'])) for o,s in routine.active(db) if not s.get('impediment'))
        for stay in entry['stays']:
            if routine.local(stay['start'])>=today_end or routine.local(stay['end'])<=clock:continue
            box=next(x for x in config['resources']['boxes'] if x['id']==stay['box'])
            cap=(motor.resource_on(box,str(clock.date())) or {}).get('capacity',0)
            physical_registry.require_consistent(physical,fleet,stay['box'])
            if len({f for f,p in physical.items() if f!=fleet and stay['box'] in physical_registry.boxes(p)})>=cap:raise ValueError('Box atualmente ocupado, sem vaga física confirmada.')
        for r in entry['rows']:
            if not any(routine.local(s['start'])<today_end and routine.local(s['end'])>clock for s in r['slots']):continue
            if any((f!=fleet or not live) and (f==fleet or set(r['people'])&p) for f,p in active):raise ValueError('Frota ou técnico já em serviço hoje. Revise a saída ou escolha outra data.')
            box=next(x for x in config['resources']['boxes'] if x['id']==r['box'])
            cap=(motor.resource_on(box,str(clock.date())) or {}).get('capacity',0)
            physical_registry.require_consistent(physical,fleet,r['box'])
            if len({f for f,p in physical.items() if f!=fleet and r['box'] in physical_registry.boxes(p)})>=cap:raise ValueError('Box atualmente ocupado, sem vaga física confirmada.')
    return entry

def weekly_items(store,db,config,week):
    """Snapshot distinct stages with a planned work slot in the selected week.
    The immutable snapshot is a reference, not a second operational reservation.
    """
    a=motor.day(week)
    if a.weekday()!=0: raise ValueError('Selecione uma semana iniciada na segunda-feira.')
    first=str(a); last=str(a+timedelta(days=7)); result=[]
    def include(r,slots):
        return any(first<=s['start'][:10]<last for s in slots)
    for r in plan(config)['rows']:
        slots=r.get('slots') or [r]
        if include(r,slots):result.append(dict(id=r['id'],fleet=r['fleet'],type='Reforma',name=r.get('activity',r.get('stage','')),start=r['start'],end=r['end'],box=r.get('box'),people=r.get('people',[])))
    for o in routine.listing(db):
        for i,r in enumerate(o['stages']):
            if r['status']!='Cancelada' and include(r,r.get('planned_slots') or [r]):
                result.append(dict(id=o['id']+':'+str(i),fleet=o['fleet'],type=o['type'],name=r['name'],start=r['start'],end=r['end'],box=r['box'],people=r['people']))
    import cost_center
    for service in cost_center.services(db):
        for stage in service['stages']:
            if stage['status'] != 'Cancelada' and include(stage, stage.get('planned_slots', [])):
                result.append(dict(id=service['id'] + ':' + stage['stage_id'], fleet='CC ' + service['cost_center'],
                                   type=cost_center.TYPE, name=stage['name'], start=stage['start'], end=stage['end'],
                                   box=None, people=stage['people']))
    return sorted(result,key=lambda r:(r['start'],r['fleet'],r['id']))


def find_window(store,db,config,fleet,date,observed):
    """Bounded search using the existing duration/continuity-preserving candidate.
    Does not compact the plan or substitute personnel; each candidate is validated.
    """
    start=motor.day(date); last_error='Nenhuma janela compatível.'
    for offset in range(90):
        day=start+timedelta(days=offset)
        if not work_periods.office_open(day,config['calendar']):continue
        try:
            entry=validate(store,db,config,candidate(store,db,config,fleet,str(day),observed),observed)
            return {'entry':{**entry,'requested_date':str(day)},'preview_token':agenda_optimizer.fingerprint(entry),'note':'Primeira janela validada nos próximos 90 dias; sem alterar a baseline.'}
        except ValueError as exc: last_error=str(exc)
    raise ValueError('Nenhuma janela validada nos próximos 90 dias. Última restrição: '+last_error)



def alternatives(store,db,config,fleet,date,observed):
    """Return distinct, server-validated options. Bounded attempts; no writes."""
    target=motor.day(date); options=[]; signatures=set(); errors=[]
    previous=get(config)['entries'].get(fleet,{})
    if previous.get('pinned'):raise ValueError('Desafixe a reserva antes de reprogramar.')
    for offset in (0,1,3,5,7):
        d=target+timedelta(days=offset)
        if not work_periods.office_open(d,config['calendar']):continue
        for strategy in ('reference','compact'):
            try:
                e=candidate(store,db,config,fleet,str(d),observed) if strategy=='reference' else agenda_optimizer.compact(store,db,config,fleet,str(d),observed,plan(config,exclude=fleet))
                e=validate(store,db,config,e,observed)
            except ValueError as exc:errors.append(str(exc));continue
            sig=agenda_optimizer.fingerprint([e['rows'],e['stays']])
            if sig in signatures:continue
            signatures.add(sig)
            reference_end=previous.get('end')
            if not reference_end:
                base,_=store.baselines(db)
                ends=[r['end'] for r in (base or {}).get('plan',{}).get('rows',[]) if r['fleet']==fleet]
                reference_end=max(ends,default=None)
            impact=None
            if reference_end:
                delta=routine.local(e['end'])-routine.local(reference_end)
                impact=dict(reference_end=reference_end,delivery_delta_minutes=int(delta.total_seconds()/60),other_reservations_displaced=0)
            options.append({'entry':{**e,'requested_date':str(d)},'preview_token':agenda_optimizer.fingerprint(e),'strategy':strategy,'impact':impact})
    if not options:raise ValueError('Nenhuma alternativa validada. '+(errors[-1] if errors else 'Revise data e recursos.'))
    # Retain the earliest completion first, then include useful distinct objectives.
    # Ranking is metadata only; the preview token still covers the unchanged reservation.
    finish=lambda o:(o['entry']['end'],o['entry'].get('changed_crews',0),o['entry']['start'])
    options.sort(key=finish)
    ranked=[]
    def mark(option,label):
        if option not in ranked: ranked.append(option)
        option.setdefault('criteria',[]).append(label)
    mark(options[0],'Menor prazo')
    mark(min(options,key=lambda o:(o['entry'].get('changed_crews',0),*finish(o))),'Preservar equipe')
    mark(min(options,key=lambda o:(o['entry']['work_days'],o['entry']['work_hours'],*finish(o))),'Menor duração em dias de serviço')
    for option in options:
        if option not in ranked: ranked.append(option)
    return {'alternatives':ranked[:5], 'note':'Alternativas viáveis no recorte pesquisado; não deslocam outras reservas. Critérios não representam otimização global.'}

def batch_preview(store,db,config,fleets,date,own,observed):
    """Ordered, all-or-nothing proposal, at most ten fleets. No displacement."""
    if not isinstance(fleets,list) or not 1<=len(fleets)<=10:
        raise ValueError('Selecione entre 1 e 10 frotas para o lote.')
    fleets=[routine.text(f,'frota',80) for f in fleets]
    if len(set(fleets))!=len(fleets):raise ValueError('Frotas repetidas no lote.')
    for fleet in fleets:own(fleet)
    working=copy.deepcopy(config);state=get(working);entries=[]
    from operational_policy import priority_prefix
    assets={a['fleet']:a for a in config.get('equipment',[])}
    tasks=store.tasks(db);actual=store.actual(db)
    started={t['fleet'] for t in tasks if actual.get(t['id'],{}).get('actual_start')}
    def order(fleet):
        classification=assets.get(fleet,{}).get('class')
        booking=state['entries'].get(fleet,{})
        return priority_prefix(dict(continuity=fleet in started,group_priority=config.get('class_rules',{}).get(classification,{}).get('priority',0),weekly_commitment=bool(booking.get('rows') and not booking.get('unresolved'))))
    for fleet in sorted(fleets,key=order):
        # Retain other existing reservations until their turn; never displace unselected fleets.
        if state['entries'].get(fleet,{}).get('pinned'):
            raise ValueError('Desafixe a reserva antes de incluir a frota no lote: '+fleet)
        try:entry=validate(store,db,working,agenda_optimizer.compact(store,db,working,fleet,date,observed,plan(working,exclude=fleet)),observed)
        except ValueError as exc:raise ValueError('Lote não confirmado. Frota '+fleet+': '+str(exc)) from exc
        state['entries'][fleet]=entry;entries.append(entry)
    return entries


def handle(store,db,payload,actor,own,grants,observed,unrestricted=False):
    action=payload['action']
    operational=action in ('agenda_resume','agenda_reactivate','agenda_suspend','agenda_withdraw')
    if action in ('agenda_resume','agenda_reactivate'):
        if 'edit' not in grants:raise PermissionError('A operação exige permissão de apontamento.')
    elif action in ('agenda_suspend','agenda_withdraw'):
        from operational_permissions import require
        require(grants,'attendance_manage',edit=action=='agenda_suspend')
    elif 'plan' not in grants:raise PermissionError('Programação exige permissão de planejar.')
    if payload.get('database_id')!=store.identity(db):raise Conflict('Base mudou. Atualize a página.')
    raw_config,rev=store.config(db);state=get(raw_config);action=payload['action']
    before_resume=copy.deepcopy(state) if action=='agenda_resume' else None
    import live_agenda
    config=raw_config if operational or action=='agenda_priority' else live_agenda.project(store,db,raw_config,observed)
    if config is raw_config:
        config=copy.deepcopy(raw_config)
    if action!='agenda_resume' and payload.get('revision')!=rev:raise Conflict('A programação ou os cadastros mudaram. Atualize a página.')
    if action=='agenda_enable':
        if not unrestricted:raise PermissionError('A ativação global exige planejador sem restrição de frota.')
        if state['enabled']:return {'ok':True}
        if payload.get('confirmed') is not True:raise ValueError('Confirme a transição para as reservas operacionais independentes.')
        state={**state,'enabled':True,'entries':{},'weeks':state.get('weeks',{})}
    elif action in ('agenda_batch_preview','agenda_batch_save'):
        if not state['enabled']:raise ValueError('Ative primeiro a agenda independente.')
        entries=batch_preview(store,db,config,payload.get('fleets'),payload.get('date',''),own,observed)
        token=agenda_optimizer.fingerprint(entries)
        if action=='agenda_batch_preview':return {'entries':entries,'preview_token':token}
        if token!=payload.get('preview_token'):raise Conflict('O lote mudou. Calcule e confira novamente.')
        for entry in entries:
            state['entries'][entry['fleet']]={**entry,'author':actor,'updated_at':observed.isoformat()}
            agenda_lifecycle.restore(state,entry['fleet'])
    elif action=='agenda_freeze':
        if not unrestricted:raise PermissionError('Congelamento exige planejador sem restrição de frota.')
        if not state['enabled']:raise ValueError('Ative primeiro a agenda independente.')
        week=str(motor.day(payload.get('week',''))); weeks=state.setdefault('weeks',{})
        if week in weeks:raise ValueError('A referência desta semana já foi congelada.')
        if len(weeks)>=520:raise ValueError('Limite de referências semanais alcançado; consulte a administração.')
        weeks[week]={'created_at':observed.isoformat(),'author':actor,'items':weekly_items(store,db,config,week)}
    else:
        if not state['enabled'] and not operational and action!='agenda_priority':raise ValueError('Ative primeiro a agenda independente.')
        fleet=routine.text(payload.get('fleet'),'frota',80);own(fleet)
        previous=state['entries'].get(fleet)
        if action in ('agenda_suspend','agenda_withdraw'):
            agenda_lifecycle.withdraw(store,db,raw_config,state,fleet,payload,actor,observed,grants)
        elif action=='agenda_resume':
            agenda_lifecycle.resume(store,db,config,state,fleet,payload,actor,observed,grants)
        elif action=='agenda_reactivate':
            agenda_lifecycle.reactivate(db,state,fleet,payload,actor,observed)
        elif action=='agenda_priority':
            priority=payload.get('priority')
            if type(priority) is not int or not 0<=priority<=100:
                raise ValueError('Informe uma prioridade inteira entre 0 e 100.')
            archived=any(asset['fleet']==fleet and asset.get('archived') for asset in raw_config.get('equipment',[]))
            if archived or not any(not task.get('archived') for task in store.tasks_for_fleet(db,fleet)):
                raise ValueError('Selecione uma frota ativa com etapas de reforma.')
            from audit import record_event
            before=state.setdefault('priorities',{}).get(fleet,0)
            reason=payload.get('reason','')
            prior_detail=state.setdefault('priority_details',{}).get(fleet,dict(priority=before))
            if not isinstance(reason,str) or len(reason.strip())>500:
                raise ValueError('Justifique a alteração da prioridade (3 a 500 caracteres).')
            reason=reason.strip()
            changed=priority!=before or bool(reason and reason!=prior_detail.get('reason'))
            if changed and len(reason)<3:
                raise ValueError('Justifique a alteração da prioridade (3 a 500 caracteres).')
            if changed:
                detail=dict(priority=priority,reason=reason,actor=actor,stamp=observed.isoformat())
                state['priorities'][fleet]=priority
                state['priority_details'][fleet]=detail
                record_event(db,'Prioridade operacional de reforma',fleet,'Alterou',json.dumps(prior_detail,ensure_ascii=False),json.dumps(detail,ensure_ascii=False))
        elif action=='agenda_pin':
            if not previous:raise ValueError('Reserva não encontrada.')
            if type(payload.get('pinned')) is not bool:raise ValueError('Informe se a reserva deve ficar fixa.')
            previous['pinned']=payload['pinned'];previous['updated_at']=observed.isoformat();previous['author']=actor
        elif action=='agenda_alternatives':return alternatives(store,db,config,fleet,payload.get('date',''),observed)
        elif action=='agenda_search':return find_window(store,db,config,fleet,payload.get('date',''),observed)
        elif action=='agenda_remove':
            if fleet not in state['entries']:raise ValueError('Reserva não encontrada.')
            if previous.get('pinned') and payload.get('confirm_pinned') is not True:raise ValueError('Desafixe a reserva ou confirme a retirada da reserva fixada.')
            if any(store.actual(db).get(r['id'],{}).get('status')=='Em andamento' for r in previous['rows']):raise ValueError('Reserva com serviço em execução. Revise o apontamento antes de retirar.')
            agenda_lifecycle.withdraw(store,db,raw_config,state,fleet,{**payload,'reason':payload.get('reason') or 'Retirada da programação'},actor,observed,grants)
        elif action=='agenda_stage_alternatives':
            from agenda_stage_move import propose
            from datetime import timedelta
            first=max(motor.day(payload.get('date','')),observed.astimezone(OFFICE_TZ).date())
            options=[];reason='Nenhuma data útil encontrada.'
            for offset in range(14):
                target=first+timedelta(days=offset)
                if not work_periods.office_open(target,config['calendar']):continue
                try:entry=propose(store,db,config,fleet,payload.get('activity'),str(target),observed)
                except ValueError as exc:reason=str(exc);continue
                options.append(dict(date=str(target),entry=entry,preview_token=agenda_optimizer.fingerprint(entry)))
                if len(options)>=3:break
            return dict(alternatives=options,note='Alternativas validadas; sem gravação.' if options else reason)
        elif action in ('agenda_stage_preview','agenda_stage_save'):
            from agenda_stage_move import propose
            entry=propose(store,db,config,fleet,payload.get('activity'),payload.get('date',''),observed)
            token=agenda_optimizer.fingerprint(entry)
            if action=='agenda_stage_preview':return {'entry':entry,'preview_token':token,'note':'Etapa e sucessoras deslocadas; demais reservas preservadas.'}
            if token!=payload.get('preview_token'):raise Conflict('A proposta mudou. Calcule novamente.')
            state['entries'][fleet]={**entry,'author':actor,'updated_at':observed.isoformat()}
        elif action in ('agenda_optimize','agenda_save_optimized','agenda_residual','agenda_save_residual'):
            if previous and previous.get('pinned'):raise ValueError('Desafixe a reserva antes de reprogramar.')
            entry=validate(store,db,config,agenda_optimizer.compact(store,db,config,fleet,payload.get('date',''),observed,plan(config,exclude=fleet),residual=action in ('agenda_residual','agenda_save_residual'),allow_paused=bool(agenda_lifecycle.deferred(state,fleet) or (previous or {}).get('resume_booked'))),observed)
            if any(store.actual(db).get(r['id'],{}).get('paused') for r in entry['rows']): entry['resume_booked']=True
            token=agenda_optimizer.fingerprint(entry)
            if action in ('agenda_optimize','agenda_residual'):return {'entry':entry,'preview_token':token,'note':'Janela recalculada; não desloca outras reservas nem altera a baseline.'}
            if token!=payload.get('preview_token'):raise Conflict('A proposta mudou. Calcule e confira novamente antes de confirmar.')
            state['entries'][fleet]={**entry,'author':actor,'updated_at':observed.isoformat()}
            agenda_lifecycle.restore(state,fleet)
        else:
            if previous and previous.get('pinned'):raise ValueError('Desafixe a reserva antes de reprogramar.')
            entry=validate(store,db,config,candidate(store,db,config,fleet,payload.get('date',''),observed),observed)
            if action=='agenda_preview':return {'entry':entry,'preview_token':agenda_optimizer.fingerprint(entry),'note':'Reserva proposta; não altera a baseline nem confirma presença física.'}
            if action!='agenda_save':raise ValueError('Operação inválida.')
            if payload.get('preview_token')!=agenda_optimizer.fingerprint(entry):raise Conflict('A proposta mudou. Calcule e confira novamente.')
            state['entries'][fleet]={**entry,'author':actor,'updated_at':observed.isoformat()}
            agenda_lifecycle.restore(state,fleet)
    raw_config[KEY]=state
    if action!='agenda_resume' or state!=before_resume:
        agenda_storage.write_settings(db,(json.dumps(raw_config,ensure_ascii=False,allow_nan=False),))
    return {'ok':True}
