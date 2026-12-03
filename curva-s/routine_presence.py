"""Explicit routine arrivals and departures, independent from productive execution.

Call inside the order command's existing transaction. Public compatibility names
remain available through routine_maintenance; no database schema change is needed.
"""
from copy import deepcopy
from datetime import timedelta

import motor
import physical_registry
from box_release import OFFICE_TZ
from operational_errors import BoxCompatibility, BoxFull, EntryNotReady, PhysicalDecision, WorkingWindow


def release_order_box(order, index, stamp):
    """Release one physical vehicle only after every resident activity is stopped."""
    stage=order['stages'][index]
    present=[s for s in order['stages'] if physical_registry.stage_present(s)]
    blockers=[s.get('name') or s.get('stage_id') for s in present
              if s.get('status')=='Em andamento' and not s.get('paused')]
    if blockers:
        raise PhysicalDecision('Pause as outras etapas em execução antes de retirar a frota do box: '+', '.join(blockers)+'.')
    if any(s['box']!=stage['box'] for s in present):
        raise PhysicalDecision('Há posições físicas diferentes nesta ordem. Confira a presença antes de retirar.')
    for s in [stage,*[p for p in present if p is not stage]]:
        s.update(exit_pending=False,physical_end=stamp)
        s.pop('entry_confirmed_at',None)
        if s['status'] in ('Programada','Em andamento'):
            s.update(removed_from_box=True,queue_since=stamp)


def require_routine_departure(store,db,config,plan,order,idx,observed):
    """Use the current physical evidence, including cross-modality conflicts."""
    import routine_maintenance as r
    stage=order['stages'][idx]
    positions=physical_registry.projected(db,r.current_positions(store,db,config,plan,observed))
    physical_registry.require_consistent(positions,order['fleet'],stage['box'])
    position=positions.get(order['fleet'],{})
    if position.get('box')!=stage['box'] or position.get('order')!=order['id']:
        raise PhysicalDecision('A presença física mudou. Atualize a manutenção e confira o box antes de retirar.')


def closed_physical_visits(stage):
    """Archive a closed visit with its original box before changing the booking."""
    history=deepcopy(stage.get('physical_visits_history',[]))
    if stage.get('physical_start') and stage.get('physical_end'):
        visit=dict(start=stage['physical_start'],end=stage['physical_end'],box=stage['box'])
        if not history or history[-1]!=visit:history.append(visit)
    return history


def begin_physical_visit(stage,stamp,presence=None):
    """Keep prior visits and keep a resident vehicle's arrival when work starts."""
    history=closed_physical_visits(stage)
    if history:stage['physical_visits_history']=history
    stage['physical_start']=(presence or {}).get('physical_start') or stamp
    stage['physical_planned_start']=(presence or {}).get('physical_planned_start') or stage['start']
    stage['entry_confirmed_at']=(presence or {}).get('entry_confirmed_at') or stamp
    stage.pop('physical_end',None)
    stage['removed_from_box']=False


def require_arrival_priority(store,db,config,plan,order,idx,observed,positions,execution):
    """Keep eligible predecessors' physical slots without requiring this crew yet."""
    from operational_policy import priority_key
    from unified_admission import PRIORITY, build
    stage=order['stages'][idx]
    admission,_=build(db,store.tasks(db),plan,store.actual(db),physical_registry.current_reform(db),
                      positions,config,observed,execution_plan=execution,routine_target=(order['id'],idx))
    state=admission.get(stage['box'],{})
    entries=state.get('operational',[])
    target=next((e for e in entries if e.get('routine_order')==order['id'] and e.get('stage_index')==idx),None)
    if target:
        earlier=[e for e in entries if e['can_enter'] and e['rank']<target['rank']]
    else:
        # A vehicle may arrive while its technical predecessor is unfinished.
        # That target is absent from the execution queue; use its canonical
        # policy key with no eligible crew, without making execution eligible.
        asset=next(a for a in config['equipment'] if a['fleet']==order['fleet'])
        target=dict(fleet=order['fleet'],planned_id=order['id']+':'+stage['stage_id'],
                    released_at=stage.get('original_start') or stage['start'],
                    priority=PRIORITY.get(order.get('priority'),0),emergency=order.get('priority')=='Emergencial',
                    continuity=any(s.get('actual_start') or s.get('status')=='Encerrada' for s in order['stages'][:idx]),
                    weekly_commitment=True,group_priority=config.get('class_rules',{}).get(asset['class'],{}).get('priority',0))
        people={p['id']:p for p in motor.staffing_resources(config['resources'])['people']}
        earlier=[e for e in entries if e['can_enter'] and priority_key(e,[
            motor.person_class_rank(people[p],e.get('classification')) for p in e.get('staff_people',[])])<priority_key(target)]
    if earlier and len(earlier)>=state.get('free',0):
        names=', '.join(e['fleet'] for e in earlier)
        raise EntryNotReady('Entrada física aguarda prioridade já liberada no box '+stage['box']+': '+names+'.')


def confirm_routine_presence(store,db,config,plan,order,idx,observed):
    """Confirm arrival without assigning productive people or starting the job."""
    import routine_maintenance as r
    stage=order['stages'][idx];fleet=order['fleet']
    clock=observed.astimezone(OFFICE_TZ).replace(tzinfo=None,second=0,microsecond=0)
    asset=next((a for a in config['equipment'] if a['fleet']==fleet and not a.get('archived')),None)
    if not asset:raise ValueError('Frota não cadastrada ou arquivada.')
    if clock<r.local(stage.get('original_start') or stage['start']):
        raise WorkingWindow('Entrada ainda não liberada pelo horário programado.')
    registered=next((b for b in config['resources']['boxes'] if b['id']==stage['box']),None)
    box=motor.resource_on(registered,str(clock.date())) if registered else None
    if not box or box.get('capacity',0)<1 or box.get('classes') and asset['class'] not in box['classes'] or not r.box_specialty_matches(box,stage['sector']):
        raise BoxCompatibility('Box indisponível ou incompatível com a frota e a especialidade.')
    import operational_agenda
    execution=operational_agenda.execution_plan(config,r.get_plan(store,db))
    if any(f==fleet for f,_ in r.running_reform(store,db,execution,clock)):
        raise PhysicalDecision('Frota em atividade de reforma. Confira a modalidade antes de registrar a entrada.')
    positions=physical_registry.projected(db,r.current_positions(store,db,config,execution,observed))
    r.check_physical_capacity(positions,fleet,stage['box'],box['capacity'])
    current=positions.get(fleet,{})
    if current.get('box') and (current.get('order')!=order['id'] or current['box']!=stage['box']):
        raise PhysicalDecision('Confirme a saída física anterior antes de registrar entrada em outra ordem ou box.')
    end=clock+timedelta(minutes=1)
    others=[*r.reserve_segments(plan,clock,end,stage['box']),
            *r.reservations(r.effective_orders(db,config,observed,reform_plan=plan),order['id'])]
    occupied={f for a,b,f,k,_ in others if a<=clock<b and k==stage['box'] and f!=fleet}
    if len(occupied)>=box['capacity']:
        raise BoxFull('Capacidade programada do box atingida. Revise a janela de entrada.')
    if any(f==fleet and a<=clock<b for a,b,f,_,_ in others):
        raise PhysicalDecision('Frota reservada para outra manutenção neste horário.')
    if not current.get('box'):
        require_arrival_priority(store,db,config,plan,order,idx,observed,positions,execution)
    resident=next((p for p in order['stages'] if physical_registry.stage_present(p) and p['box']==stage['box']),None)
    begin_physical_visit(stage,clock.isoformat(timespec='minutes'),resident)
    stage.setdefault('physical_calendar',deepcopy(config['calendar']))

