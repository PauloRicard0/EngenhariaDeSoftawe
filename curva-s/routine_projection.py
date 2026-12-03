"""Finite-capacity, read-only displacement of affected future routine stages.
Actual activity and confirmed stays take priority. Preserve original commitment dates.
"""
from datetime import timedelta
from operational_dependencies import predecessors


def project(config, orders, clock, reform_plan, extra=()):
    import routine_maintenance as r
    import motor
    from math import ceil
    active=[{**o,'stages':[s for s in o['stages'] if s['status']!='Programada' or s.get('entry_confirmed_at')]} for o in orders]
    assets={a['fleet']:a for a in config['equipment']}
    moving=any(s.get('rolling') or s.get('operational_hold') for o in active for s in o['stages']) or any(x.get('rolling') for x in config.get('operational_agenda',{}).get('entries',{}).values()) or bool(config.get('operational_agenda',{}).get('unknown_holds')) or bool((reform_plan or {}).get('rolling_agenda'))
    # Remove the future reservation of a stage whose predecessor is blocked or suspended without a window.
    jobs=[]
    for o in orders:
        for i,s in enumerate(o['stages']):
            if s['status']=='Programada' and not s.get('entry_confirmed_at'):jobs.append((o,i,s))
    jobs.sort(key=lambda v:(v[2]['start'],v[0]['id'],v[1]))
    future=[(o,i,s) for o,i,s in jobs]
    def segment(o,s):return list(r.reservations([{**o,'stages':[s]}]))
    def prior_limit(o,i):
        limits=[]
        for p in predecessors(o['stages'],i):
            same_box_handoff=p.get('exit_pending') and p['status']=='Encerrada' and p['box']==o['stages'][i]['box']
            if p.get('dependency_hold') or p.get('operational_hold') and not same_box_handoff or p.get('paused') and not p.get('resume_booked') or p['status']=='Cancelada':return None,True
            limits.append(r.local(p.get('actual_end') or p.get('operational_end') or p['end']))
        return max(limits) if limits else None,False
    for o,i,s in jobs:
        floor,blocked=prior_limit(o,i)
        if blocked:
            s.update(dependency_hold=True,operational_warning='Etapa anterior sem liberação definida')
            continue
        if not moving and (not floor or r.local(s['start'])>=floor):
            continue
        # Keep other future bookings unless they too need displacement; never consume a slot silently.
        other=[*r.reservations(active, o['id']), *extra]
        other.extend(x for other_order,_,stage in future if other_order['id']!=o['id'] and not stage.get('dependency_hold') for x in segment(other_order,stage))
        asset=assets.get(o['fleet'])
        if not asset:continue
        try:
            if floor and r.local(s['start'])<floor:raise ValueError('Predecessora deslocada')
            r.check_reservation(config,asset,s,reform_plan,other,same_order=r.own_segments(o,i))
            continue
        except ValueError:
            pass
        if s.get('skip_days'):
            s.update(dependency_hold=True, operational_warning='Reprogramação exige revisão dos dias sem execução.')
            continue
        windows=s.get('planned_slots') or [s];minutes=ceil(sum((r.local(w['end'])-r.local(w['start'])).total_seconds()/60 for w in windows))
        start=max(clock,r.local(s['start']),floor or clock)
        crew_calendar=motor.crew_calendar(config,s['people'])
        civil_windows=motor.uses_civil_windows(crew_calendar)
        try:
            timeline,_=motor.build_timeline(crew_calendar,start.date(),start.date()+timedelta(days=89),not_before=start)
        except ValueError:timeline=[]
        found=None
        # Only consecutive useful intervals, retaining the same team/box. Limit the search to the finite horizon.
        for index,(a,_) in enumerate(timeline):
            if a<start:continue
            remaining=minutes;end=a
            for u,v in timeline[index:]:
                if not s.get('multi_shift') and (u!=end or not civil_windows and u.date()!=a.date()):break
                take=min(remaining,(v-u).total_seconds()/60);end=u+timedelta(minutes=take);remaining-=take
                if remaining<=0.00001:break
            if remaining>0.00001:continue
            candidate={**s,'start':a.isoformat(timespec='minutes'),'end':end.isoformat(timespec='minutes'),'skip_days':[]}
            try:r.check_reservation(config,asset,candidate,reform_plan,other,same_order=r.own_segments(o,i))
            except ValueError:continue
            found=candidate;break
        if found:
            s.update(original_start=s.get('original_start',s['start']),original_end=s.get('original_end',s['end']),start=found['start'],end=found['end'],rolling=True,auto_shifted=True)
            s['planned_slots']=[dict(start=a.isoformat(timespec='minutes'),end=b.isoformat(timespec='minutes'),minutes=(b-a).total_seconds()/60) for a,b in r.stage_slots(motor.crew_calendar(config,s.get('people')),s)]
            s['operational_slots']=s['planned_slots'];s['operational_history_slots']=[]
        else:
            s.update(dependency_hold=True,operational_warning='Sem janela validada em 90 dias · revisar programação')
    return orders
