"""Read-side operational intelligence. Input is already permission-filtered.
Dates are conditional on the effective reservations, never the approved baseline alone.
"""
from collections import defaultdict
from box_release import office_datetime, OFFICE_TZ


def stamp(value):
    try: return office_datetime(value) if value else None
    except (TypeError, ValueError): return None


def delivery(state, observed):
    baseline=(state.get('baseline') or {}).get('plan',{})
    agenda=state.get('operational_agenda',{})
    actual=state.get('actual',{})
    groups=defaultdict(list); fleets=defaultdict(list)
    for row in baseline.get('rows',[]): fleets[row['fleet']].append(row)
    approved_ends={fleet:max((d for r in rows if (d:=stamp(r.get('end')))),default=None) for fleet,rows in fleets.items()}
    for row in baseline.get('errors',[]):
        if row.get('fleet'): fleets.setdefault(row['fleet'],[])
    seen={fleet:{r['id'] for r in rows} for fleet,rows in fleets.items()}
    for task in state.get('tasks',[]):
        fleet=task['fleet']
        if fleet in seen and task['id'] not in seen[fleet]:
            fleets[fleet].append(task)
            seen[fleet].add(task['id'])
    assets={a['fleet']:a for a in state['config']['equipment']}
    issues={i['fleet'] for i in agenda.get('live_issues',[])}
    errors={r.get('fleet') for r in baseline.get('errors',[])}
    result=[]
    for fleet, rows in fleets.items():
        approved=approved_ends.get(fleet)
        open_rows=[r for r in rows if not (actual.get(r['id'],{}).get('status')=='Encerrada' and (end:=stamp(actual.get(r['id'],{}).get('actual_end'))) and end<=observed)]
        entry=agenda.get('entries',{}).get(fleet,{})
        allocations={r['id']:r for r in entry.get('rows',[])}
        date=None; reason=''; state_name='Sem previsão'
        if not open_rows and rows:
            dates=[stamp(actual.get(r['id'],{}).get('actual_end')) for r in rows]
            if all(d and d<=observed for d in dates):date=max(dates);state_name='Concluída'
            else:reason='Encerramento sem data real válida'
        elif fleet in errors:reason='Escopo aprovado incompleto'
        elif any(actual.get(r['id'],{}).get('block') or actual.get(r['id'],{}).get('paused') for r in open_rows):reason='Impedimento ou suspensão'
        elif fleet in issues or entry.get('unresolved'):reason='Projeção operacional exige revisão'
        elif not agenda.get('enabled'):reason='Agenda independente não ativada'
        elif any(r['id'] not in allocations for r in open_rows) or not open_rows:reason='Saldo sem reserva integral'
        else:
            dates=[stamp(allocations[r['id']].get('end')) for r in open_rows]
            if any(not d or d<=observed for d in dates):reason='Reserva vencida ou incompleta'
            elif any(not allocations[r['id']].get('slots') for r in open_rows):reason='Sem janelas úteis completas'
            else:date=max(dates);state_name='Projetada'
        delta=(date.date()-approved.date()).days if date and approved else None
        item=dict(fleet=fleet,group=assets.get(fleet,{}).get('group') or (rows[0].get('group') if rows else None) or 'Sem grupo',approved=approved.isoformat() if approved else None,projected=date.isoformat() if date else None,status=state_name,reason=reason,delta_days=delta,remaining=len(open_rows))
        groups[item['group']].append(item);result.append(item)
    def rollup(items):
        known=[r['projected'] for r in items if r['projected']]
        missing=sum(not r['projected'] for r in items)
        return dict(total=len(items),unknown=missing,late=sum((r['delta_days'] or 0)>0 for r in items),approved=max((r['approved'] for r in items if r['approved']),default=None),projected=max(known) if known and not missing else None,known_end=max(known,default=None))
    return dict(**rollup(result),fleets=sorted(result,key=lambda r:(r['projected'] is not None,-(r['delta_days'] or 0),r['fleet'])),groups=[dict(group=g,**rollup(items)) for g,items in sorted(groups.items())],scope_limited=bool(state.get('scope')))


def queue(state, observed):
    # Do not derive vacancy dates from a scoped view; hidden occupants may exist.
    if state.get('scope'):return {}
    positions={f:p for f,p in state.get('box_positions',{}).items() if p.get('box')}
    holds=defaultdict(list); blockers=set(); pending=set()
    for f,e in state.get('operational_agenda',{}).get('entries',{}).items():
        if e.get('unresolved') or e.get('resource_warning'): blockers.add(f);continue
        for s in e.get('stays',[]):holds[f,s['box']].append(s)
    for t in state.get('tasks',[]):
        a=state.get('actual',{}).get(t['id'],{})
        if a.get('status')=='Em andamento' and (a.get('block') or a.get('paused')):blockers.add(t['fleet'])
    for o in state.get('routine_orders',[]):
        for s in o['stages']:
            if s.get('exit_pending'):
                pending.add(o['fleet']);positions[o['fleet']]={'box':s['box']}
            if s.get('status')!='Em andamento' or s.get('removed_from_box'):continue
            positions[o['fleet']]={'box':s['box']}
            if s.get('paused') or s.get('impediment') or s.get('operational_warning'):blockers.add(o['fleet'])
            holds[o['fleet'],s['box']].append(dict(start=s.get('operational_start') or s['start'],end=s.get('operational_end') or s['end']))
    pending.update(e['fleet'] for e in state.get('box_pending_exits',[]))
    result={}
    for box,a in state.get('box_admission',{}).items():
        ends=[]; unknown=0
        for fleet,p in positions.items():
            if p['box']!=box:continue
            dates=[end for s in holds[fleet,box] if (start:=stamp(s.get('start'))) and start<=observed and (end:=stamp(s.get('end'))) and end>observed]
            if p.get('inferred') or fleet in pending or fleet in blockers or not dates:unknown+=1
            else:ends.append(max(dates))
        # Capacity is observed now. Estimate only the first possible vacancy, not each queue entry.
        unknown+=max(0,a.get('used',0)-len(ends)-unknown)
        free=a.get('free',0); need=max(1,a.get('used',0)-a.get('capacity',a.get('used',0)+free)+1)
        estimate=sorted(ends)[need-1] if not free and not unknown and len(ends)>=need else None
        result[box]=dict(free=free,first_vacancy=estimate.isoformat() if estimate else None,unknown=unknown,reason='Vaga disponível agora; validar admissão' if free else 'Saída estimada, sujeita a confirmação' if estimate else 'Saída sem previsão segura')
    return result


def diagnostics(state, observed):
    """Read-only operational consistency checks over the permission-filtered snapshot."""
    from operational_execution import claims
    from precedence_exception import blockers
    from motor import person_day_windows, person_works, work_cycles, absence_periods, uses_civil_windows, working
    issues={}; crews=defaultdict(list); visits=defaultdict(set)
    clock=observed.astimezone(OFFICE_TZ).isoformat()[:16]
    def add(fleet,kind,detail,activity='',severity='attention'):
        key=(fleet,kind,detail,activity,severity)
        if key not in issues:
            issues[key]=dict(fleet=fleet,kind=kind,detail=detail,activity=activity,severity=severity)
    def chronology(f,name,key,r):
        status=r.get('status');start=stamp(r.get('actual_start'));end=stamp(r.get('actual_end'))
        if status in ('Em andamento','Encerrada') and not start:add(f,'Início real ausente ou inválido',name,key,'critical')
        if start and end and (end.date()<start.date() or (len(str(r.get('actual_start')))>10 and len(str(r.get('actual_end')))>10 and end<start)):add(f,'Cronologia inválida',name,key,'critical')
        if status=='Em andamento' and r.get('actual_end'):add(f,'Fim real em atividade aberta',name,key,'critical')
        if status=='Encerrada':
            for session in r.get('executor_sessions') or ():
                if not session.get('end'):
                    add(f,'Intervalo de executante aberto após encerramento',str(session.get('person') or name),key,'critical')
            if r.get('pct')!=100 or not end:add(f,'Encerramento inconsistente',name,key,'critical')
            if r.get('remaining_hours') not in (None,'',0,0.0):add(f,'Encerramento com saldo técnico',name,key,'critical')
            if r.get('block') or r.get('impediment') or any(not i.get('end') for i in r.get('impediment_history',[])):add(f,'Impedimento aberto após encerramento',name,key,'critical')
        elif r.get('pct')==100:add(f,'Avanço integral sem encerramento',name,key,'critical')
    actual=state.get('actual',{}); positions=state.get('positions',{}); rows={r['id']:r for r in (state.get('baseline') or {}).get('plan',{}).get('rows',[])}
    for t in state.get('tasks',[]):rows.setdefault(t['id'],t)
    agenda=state.get('operational_agenda',{})
    for e in agenda.get('entries',{}).values():rows.update({r['id']:r for r in e.get('rows',[])})
    for t in state.get('tasks',[]):
        a=actual.get(t['id'],{});f=t['fleet'];r=rows.get(t['id'],t); status=a.get('status'); name=t.get('activity') or t.get('stage','')
        chronology(f,name,t['id'],a)
        if status=='Em andamento' and stamp(a.get('actual_start')) and stamp(a['actual_start'])<=observed:
            box=r.get('box') or t.get('required_box')
            if box and positions.get(f,{}).get('box')!=box:add(f,'Entrada física a conferir',name,t['id'])
            if box and not a.get('paused'):visits[f].add(box)
            if not a.get('paused') and not (a.get('block') and a.get('block_scope','total')=='total'):
                from executor_exclusivity import busy_roster
                if not busy_roster(a,r.get('people',[]),clock):add(f,'Equipe não identificada',name,t['id'],'critical')
        if a.get('actual_start') and stamp(a['actual_start']) and (r.get('deps') or t.get('deps')) and not state.get('scope'):
            try:
                if blockers(r,actual,a['actual_start'],clock):add(f,'Precedência de execução a conferir',name,t['id'],'critical')
            except (ValueError,TypeError):add(f,'Precedência com data inválida',name,t['id'],'critical')
    routines=state.get('routine_orders',[]); cc=state.get('cc_services',[])
    for orders in (routines,cc):
        for o in orders:
            f=o.get('fleet') or 'CC '+str(o.get('cost_center',''))
            for idx,s in enumerate(o.get('stages',[])):
                key=o['id']+':'+str(s.get('stage_id',idx)); name=s.get('name','');status=s.get('status')
                chronology(f,name,key,s)
                if status=='Em andamento' and not s.get('paused') and not s.get('impediment') and not s.get('people'):add(f,'Equipe não identificada',name,key,'critical')
                if s.get('exit_pending'):add(f,'Saída física pendente',name,key)
                if s.get('resource_warning'):add(f,'Reserva exige revisão',s['resource_warning'],key)
                if o.get('fleet') and s.get('box') and (s.get('exit_pending') or status=='Em andamento' and not s.get('removed_from_box')):visits[f].add(s['box'])
    for f,p in positions.items():
        if p.get('box'):visits[f].add(p['box'])
    for f,boxes in visits.items():
        if len(boxes)>1:add(f,'Possível divergência de posição física',', '.join(sorted(boxes)),severity='critical')
    safe_actual={k:a for k,a in actual.items() if stamp(a.get('actual_start')) and (not a.get('actual_end') or stamp(a['actual_end']))}
    for p,mode,key,f in claims(safe_actual,rows,routines,cc,clock):crews[p].append((mode,key,f))
    for p,work in crews.items():
        if len(work)>1:
            for mode,key,f in work:add(f,'Possível conflito de executante',p+' · '+mode,key,'critical')
    config=state.get('config',{}); resources=config.get('resources',{});calendar=config.get('calendar',{})
    if calendar.get('weekdays') is not None and resources.get('people') is not None:
        people={p['id']:p for p in resources['people']};cycles=work_cycles(people.values());away=absence_periods(resources.get('absences',[]))
        civil=bool(calendar.get('shifts')) and uses_civil_windows(calendar,people.values())
        def check_reservations(f,key,r,windows):
            for w in windows:
                start=stamp(w.get('start'))
                if not start or start.date()<observed.date():continue
                day=start.date().isoformat()
                for p in set(r.get('people',[])):
                    if p not in people: add(f,'Executante da reserva não cadastrado',p,key,'critical');continue
                    person=people[p]
                    if civil:
                        at=start.hour*60+start.minute
                        available=any(first<=at<last for first,last in person_day_windows(start.date(),calendar,person,cycles,away))
                    else:
                        available=working(start.date(),calendar) and person_works(p,day,cycles,away)
                    if not available or (person.get('start') and day<person['start']) or (person.get('end') and day>person['end']):
                        add(f,'Reserva fora da escala ou ausência',p+' · '+day,key)
        for f,e in agenda.get('entries',{}).items():
            for r in e.get('rows',[]):
                if actual.get(r['id'],{}).get('status')!='Encerrada':check_reservations(f,r['id'],r,r.get('slots') or [])
        for orders in (routines,cc):
            for o in orders:
                for idx,s in enumerate(o.get('stages',[])):
                    if s.get('status') in ('Programada','Em andamento'):check_reservations(o.get('fleet') or 'CC '+str(o.get('cost_center','')),o['id']+':'+str(s.get('stage_id',idx)),s,s.get('planned_slots') or [])
    for e in state.get('box_pending_exits',[]):add(e['fleet'],'Saída física pendente','Conferir movimentação registrada')
    for e in agenda.get('live_issues',[]):add(e['fleet'],'Projeção exige revisão',e['reason'])
    return sorted(issues.values(),key=lambda r:(r['severity']!='critical',r['kind'],r['fleet'],r['activity']))
