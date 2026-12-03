"""Bounded operational scheduling using the approved scope and the existing finite capacity motor.
No baseline or actual writes. Standard compact mode is for unstarted fleets; residual mode reserves estimated future work only.
"""
from datetime import datetime, time, timedelta
import hashlib,json
import motor
import routine_maintenance as routine
from box_release import OFFICE_TZ


def fingerprint(entry):
    return hashlib.sha256(json.dumps(entry,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()).hexdigest()


def compact(store,db,config,fleet,date,observed,existing_plan, *, residual=False, allow_current=False, excluded=(), allow_paused=False, prioritize_active=False, close_block_on_resume=False):
    base,_=store.baselines(db)
    if not base: raise ValueError('Aprove o planejamento da reforma antes de calcular a agenda.')
    rows=[r for r in base['plan'].get('rows',[]) if r['fleet']==fleet and r['id'] not in excluded]
    actual=store.actual(db)
    if not rows: raise ValueError('Frota sem escopo aprovado.')
    if any(r.get('fleet')==fleet for r in base['plan'].get('errors',[])):
        raise ValueError('Frota possui etapas não resolvidas na referência aprovada. Revise o escopo antes de recalcular.')
    if not residual and any(actual.get(r['id'],{}).get('status') in ('Em andamento','Encerrada') or actual.get(r['id'],{}).get('actual_start') or actual.get(r['id'],{}).get('pct',0) for r in rows):
        raise ValueError('Compactação disponível somente antes do início da reforma. O saldo em execução exige revisão técnica.')
    required={'id','fleet','stage','equipment','group','class','sector','resource','deps','backlog','duration','crew','priority'}
    if any(not required<=r.keys() or not r.get('slots') or not r.get('box') for r in rows):
        raise ValueError('Referência incompleta para otimização. Utilize a programação de referência ou revise o escopo.')
    existing_own=next((e.get('rows',[]) for f,e in config.get('operational_agenda',{}).get('entries',{}).items() if f==fleet),[])
    # Use original dependencies, durations and crew counts, not dates from baseline.
    tasks=[]; finished={}; fixed={}; actual_starts={}; active_rows={}; residual_versions={}
    for r in rows:
        t={k:r[k] for k in required};t.update(earliest=None,latest=None,required_box=r.get('required_box'),dependency_rules=r.get('dependency_rules',{}),activity=r.get('activity',r['stage']),system=r.get('system',''),os=r.get('os','A DEFINIR'),preparation=r.get('preparation',False))
        if residual:
            a=actual.get(r['id'],{}); status=a.get('status'); residual_versions[r['id']]=a.get('version',0)
            if status=='Encerrada':
                if not a.get('actual_start') or not a.get('actual_end'):raise ValueError('Etapa encerrada sem datas reais; regularize antes de recalcular.')
                finished[r['id']]={**r,'start':routine.local(a['actual_start']).isoformat(),'end':routine.local(a['actual_end']).isoformat()};continue
            if status=='Em andamento':
                if not a.get('actual_start') or not isinstance(a.get('pct'),(int,float)) or not 0<=a['pct']<100:raise ValueError('Informe início real e avanço válido antes de recalcular o saldo.')
                if (a.get('block') and not (close_block_on_resume and a.get('paused'))) or (a.get('paused') and not allow_paused):raise ValueError('Há impedimento ativo na etapa em andamento. Regularize a condição antes de reservar saldo.')
                crew=a.get('people')
                if not isinstance(crew,list) or len(set(crew))!=r['crew']:raise ValueError('Confirme os executantes atuais antes de recalcular o saldo.')
                prior=next((x for x in existing_own if x['id']==r['id']),r)
                box=prior.get('box') or r.get('box');t['required_box']=box
                from maintenance_balance import remaining_hours
                t['duration']=max(1/60,remaining_hours(r['duration'],a))
                t['backlog']=float(r['backlog'])*(1-a['pct']/100)
                actual_starts[r['id']]=routine.local(a['actual_start']).isoformat()
                key=motor.continuity_key(t)
                if key in fixed and set(fixed[key])!=set(crew):raise ValueError('Equipes atuais incompatíveis com a continuidade.')
                fixed[key]=crew;active_rows[r['id']]=(set(crew),box)
            elif a.get('actual_start') or a.get('pct',0):raise ValueError('Apontamento inconsistente; regularize antes de recalcular.')
        tasks.append(t)
    if not tasks:raise ValueError('Não há saldo de reforma a programar.')
    target=motor.day(date); clock=observed.astimezone(OFFICE_TZ).replace(tzinfo=None)
    if target<clock.date():raise ValueError('Escolha uma data atual ou futura.')
    if residual and not allow_current and target<=clock.date():raise ValueError('Para saldo em execução, escolha um dia útil futuro; a ocupação atual não será alterada.')
    end=target+timedelta(days=89); a=clock.replace(hour=0,minute=0,second=0,microsecond=0) if target==clock.date() else datetime.combine(target,time())
    b=datetime.combine(end+timedelta(days=1),time())
    classes={r['fleet']:r['class'] for r in config['equipment']}
    external=[]
    for x,y,f,box,people in (*routine.reserve_segments(existing_plan,a,b,None),*routine.reservations(routine.effective_orders(db,config,observed,project_future=not prioritize_active),include_future=not prioritize_active),*routine.cc_blocking(db,include_future=not prioritize_active)):
        if x>=b or y<=a:continue
        external.append(dict(start=x.isoformat(),end=y.isoformat(),fleet=f,box=box,people=sorted(people),**{'class':classes.get(f)}))
    # Physical occupation without an established release is not an available slot today.
    # Keep the standard final physical validation; future forecasts remain conditional.
    result=motor.schedule(tasks,config['resources'],config['calendar'],target,end,not_before=clock,external_reservations=external,finished=finished,actual_starts=actual_starts,fixed_crews=fixed,ongoing=tuple(active_rows))
    if result['errors'] or len(result['rows'])!=len(tasks):
        msg=result['errors'][0]['reason'] if result['errors'] else 'Escopo incompleto.'
        raise ValueError('Sem solução completa em até 90 dias. '+msg)
    for r in result['rows']:
        if r['id'] in active_rows and (set(r['people']),r['box'])!=active_rows[r['id']]:raise ValueError('O saldo exige mudança da equipe ou do box atual. Revise os recursos antes de confirmar.')
    out=[]
    for r in result['rows']:
        out.append({k:r[k] for k in ('id','fleet','stage','activity','sector','class','group','box','people','start','end','slots') if k in r})
    stays=[{k:s[k] for k in ('fleet','box','start','end')} for s in result['stays']]
    if residual and active_rows:
        positions=routine.current_positions(store,db,config,routine.get_plan(store,db),observed)
        position=positions.get(fleet,{})
        if position.get('box') and not position.get('inferred'):
            box=position['box'];active_here=[r for r in out if r['id'] in active_rows and r['box']==box]
            if not active_here:raise ValueError('Posição física confirmada diverge da etapa ativa; regularize antes de reprogramar.')
            # Preserve the confirmed physical hold across the gap before the future work.
            # A stable start for the current day keeps the confirmation fingerprint deterministic.
            hold_start=clock.date().isoformat()+'T00:00:00'
            hold_end=max(r['end'] for r in active_here)
            matching=[s for s in stays if s['box']==box and s['start']<=hold_end]
            if matching:
                first=min(matching,key=lambda s:s['start']);first['start']=min(first['start'],hold_start)
            else:stays.append(dict(fleet=fleet,box=box,start=hold_start,end=hold_end))
    original={r['id']:set(r.get('people',[])) for r in rows}
    return dict(fleet=fleet,baseline_id=base['id'],start=min(r['start'] for r in out),end=max(r['end'] for r in out),rows=out,stays=stays,work_hours=sum((routine.local(s['end'])-routine.local(s['start'])).total_seconds()/3600 for r in out for s in r['slots']),work_days=len({s['start'][:10] for r in out for s in r['slots']}),strategy='residual' if residual else 'compact',requested_date=str(target),residual_versions=residual_versions if residual else {},changed_crews=sum(set(r['people'])!=original[r['id']] for r in out))
