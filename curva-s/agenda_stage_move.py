"""Move a not-started stage and its technical successors, retaining other bookings."""
from datetime import datetime,timedelta
import copy
import motor
import work_periods
import routine_maintenance as routine
from box_release import OFFICE_TZ


def propose(store,db,config,fleet,activity,date,observed):
    import operational_agenda as agenda
    entry=agenda.get(config)['entries'].get(fleet)
    if not entry or entry.get('unresolved') or entry.get('pinned'):raise ValueError('Reserva inexistente, fixa ou sem solução validada.')
    base,_=store.baselines(db); refs={r['id']:r for r in (base or {}).get('plan',{}).get('rows',[]) if r['fleet']==fleet}
    old={r['id']:r for r in entry['rows']}; actual=store.actual(db)
    if activity not in old or activity not in refs:raise ValueError('Etapa sem reserva operacional.')
    affected={activity}
    while True:
        closure=affected|{key for key,row in refs.items() if affected.intersection(row.get('deps',[]))}
        if closure==affected:break
        affected=closure
    affected&=old.keys()
    if any(actual.get(k,{}).get('status') in ('Em andamento','Encerrada') or actual.get(k,{}).get('actual_start') or actual.get(k,{}).get('pct',0) for k in affected):raise ValueError('Etapa ou sucessora já executada; use a programação do saldo.')
    target=motor.day(date); clock=observed.astimezone(OFFICE_TZ).replace(tzinfo=None)
    cal=config['calendar']; origin=routine.local(old[activity]['start']).date()
    if target<clock.date() or not work_periods.office_open(target,cal):raise ValueError('Escolha dia útil atual ou futuro.')
    last=max(routine.local(old[k]['end']).date() for k in affected)
    mapping={};d=target
    source=(base or {}).get('plan',{})
    civil_windows=motor.uses_civil_windows(cal,config['resources']['people']) or motor.uses_civil_windows(
        source.get('calendar',cal),source.get('resources',{}).get('people',()))
    if not civil_windows:
        for day in motor.dates(origin,last):
            if motor.working(day,cal):
                while not motor.working(d,cal):d+=timedelta(days=1)
                if (d-target).days>90:raise ValueError('Deslocamento de etapas excede 90 dias.')
                mapping[day]=d;d+=timedelta(days=1)
    elif (last-origin).days>90:
        raise ValueError('Deslocamento de etapas excede 90 dias.')
    def translate(value):
        v=routine.local(value)
        if civil_windows:
            if v.date()<origin:
                raise ValueError('Etapa sucessora inicia antes da etapa selecionada. Use o saldo da frota.')
            return (v+(target-origin)).isoformat()
        if v.date() not in mapping:raise ValueError('Etapa sucessora inicia antes da etapa selecionada ou fora do calendário; use o saldo da frota.')
        return datetime.combine(mapping[v.date()],v.time()).isoformat()
    result=copy.deepcopy(entry)
    for row in result['rows']:
        if row['id'] not in affected:continue
        row.update(start=translate(row['start']),end=translate(row['end']))
        row['slots']=[{**w,'start':translate(w['start']),'end':translate(w['end'])} for w in row['slots']]
        if routine.local(row['start'])<clock:raise ValueError('O horário inicial já passou.')
    rows={r['id']:r for r in result['rows']}
    # Verify all dependency events, including actual completed predecessors.
    for key,row in rows.items():
        if key not in affected and not affected.intersection(refs[key].get('deps',[])):continue
        for dep in refs[key].get('deps',[]):
            kind,lag=motor.dependency_rule(refs[key],dep)
            report=actual.get(dep,{})
            event=report.get('actual_start' if kind=='II' else 'actual_end')
            if not event:
                predecessor=rows.get(dep)
                if not predecessor:raise ValueError('Predecessora sem liberação ou reserva.')
                event=predecessor['start' if kind=='II' else 'end']
            if routine.local(row['start'])<routine.local(event)+timedelta(minutes=lag):raise ValueError('Nova data viola a dependência técnica.')
    # Same fleet cannot be simultaneously in different boxes or share a technician across overlapping stages.
    for i,left in enumerate(result['rows']):
        for right in result['rows'][i+1:]:
            if not {left['id'],right['id']}&affected:continue
            if any(routine.overlaps(routine.local(a['start']),routine.local(a['end']),routine.local(b['start']),routine.local(b['end'])) for a in left['slots'] for b in right['slots']):
                if left['box']!=right['box'] or set(left['people'])&set(right['people']):raise ValueError('Etapas da própria frota entram em conflito.')
    # Preserve continuous principal visits, including the gap created by reprogramming.
    for stay in result['stays']:
        matching=[r for k,r in old.items() if r['box']==stay['box'] and r['start']<stay['end'] and r['end']>stay['start']]
        if matching and any(r['id'] in affected for r in matching):
            new=[rows[r['id']] for r in matching]
            stay.update(start=min(r['start'] for r in new),end=max(r['end'] for r in new))
    result.update(start=min(r['start'] for r in rows.values()),end=max(r['end'] for r in rows.values()),work_days=len({w['start'][:10] for r in rows.values() for w in r['slots']}),strategy='stage_move',requested_date=str(target))
    # Do not persist ephemeral projection metadata.
    for key in ('history_rows','rolling','unresolved','resource_warning','initial_start','initial_end'):result.pop(key,None)
    return agenda.validate(store,db,config,result,observed)
