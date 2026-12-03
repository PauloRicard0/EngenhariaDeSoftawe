"""Atomic routine-stage operations; preserve progress and the approved baseline."""
from operational_errors import BoxFull, CrewQualification, DependencyPending, ImpedimentPending, PhysicalDecision, WorkingWindow
import motor
from math import ceil, isfinite
from maintenance_balance import remaining_hours
import routine_maintenance as r
from box_release import OFFICE_TZ
import execution_fields
import operational_calendar
import operational_dependencies as dependencies


def original_minutes(stage):
    return stage.get('original_minutes',sum(w.get('minutes',(r.local(w['end'])-r.local(w['start'])).total_seconds()/60) for w in stage.get('planned_slots') or [stage]))


def automatic_window(config, stage, start, minutes):
    """Use common productive shifts, skipping individual leave and days off."""
    people=stage['people']
    return r.backlog_window(motor.crew_calendar(config,people),start.isoformat(timespec='minutes'),minutes/60,
                            off=r.off_days(config,people,True))


def resume_window(config, stage, clock):
    original=original_minutes(stage)
    minutes=ceil(remaining_hours(original/60,stage)*60)
    if minutes<=0:
        raise ValueError('Confira o saldo antes de retomar a etapa.')
    window=automatic_window(config,stage,clock,minutes)
    if r.local(window['start'])!=clock:
        raise WorkingWindow('Retome dentro da jornada de todos os executantes.')
    return {**stage,**window},original


def update_booking(stage, candidate, config, stamp, original):
    windows=r.stage_slots(motor.crew_calendar(config,candidate['people']),candidate)
    stage.setdefault('original_start',stage['start'])
    stage.setdefault('original_end',stage['end'])
    stage.setdefault('booking_history',[]).append({'start':stage['start'],'end':stage['end'],'people':list(stage['people']),'changed_at':stamp})
    stage.update(start=candidate['start'],end=candidate['end'],multi_shift=candidate.get('multi_shift',True),original_minutes=original,
                 planned_slots=[dict(start=a.isoformat(timespec='minutes'),end=b.isoformat(timespec='minutes'),minutes=(b-a).total_seconds()/60) for a,b in windows],skip_days=candidate.get('skip_days',[]))
    from copy import deepcopy
    calendar=motor.crew_calendar(config,candidate['people'])
    stage['planned_calendar']=deepcopy(calendar)
    stage['planned_day_hours']=motor.shift_hours(calendar['shifts'])


def predecessor_end(stage):
    if stage.get('status')=='Encerrada' and stage.get('actual_end'):
        return r.local(stage['actual_end'])
    return r.local(max(stage['end'],stage.get('actual_end') or ''))


def change(store, db, config, plan, order, payload, grants, observed, actor=None):
    action=payload['action']; idx=payload.get('stage')
    if type(idx) is not int or not 0<=idx<len(order['stages']): raise ValueError('Etapa inválida.')
    if ('edit' not in grants if action in ('suspend','resume','swap_crew','ready_return') else 'plan' not in grants):
        raise PermissionError('Operação exige autorização de programação e, para execução, apontamento.')
    s=order['stages'][idx]; fleet=order['fleet']; clock=observed.astimezone(OFFICE_TZ).replace(tzinfo=None,second=0,microsecond=0); stamp=clock.isoformat(timespec='minutes')
    later=[order['stages'][i] for i in dependencies.descendant_indices(order['stages'],idx)]
    if action=='cancel_stage':
        from operational_integrity import require_transition
        require_transition(s,'cancel_stage')
        reason=r.text(payload.get('reason'),'motivo',200)
        # Preserve ordinal identity and do not accidentally bypass a dependency.
        for stage in [s,*later]:
            if stage['status']!='Programada': raise DependencyPending('Há etapa sucessora já executada.')
            require_transition(stage,'cancel_stage')
            stage.update(status='Cancelada',cancel_reason=reason,cancelled_at=stamp)
        return
    if action=='ready_return':
        from operational_integrity import require_transition
        require_transition(s,'ready_return')
        if s.get('ready_at'):
            raise ValueError('Selecione uma etapa pausada que aguarda fora do box.')
        r.close_impediment(s,stamp)
        s.update(ready_at=stamp,impediment='',impediment_code='',impediment_label='',impediment_note='')
        return
    if action=='suspend':
        from operational_integrity import require_transition
        require_transition(s,'suspend')
        if s.get('paused') and not s.get('resume_booked') and s.get('removed_from_box'): raise ValueError('Etapa não está em execução ou já está fora do box.')
        if type(payload.get('remove_box')) is not bool: raise PhysicalDecision('Confirme a situação física do box.')
        if payload['remove_box']:
            r.require_routine_departure(store,db,config,plan,order,idx,observed)
        cause=execution_fields.cause_data(payload,s,config,field='reason')
        reason=r.text(cause['impediment'],'motivo',500)
        r.close_impediment(s,stamp);s.setdefault('impediment_history',[]).append(dict(reason=reason,start=stamp,
            code=cause['impediment_code'],label=cause['impediment_label'],note=cause['impediment_note']))
        s.update(paused=True,resume_booked=False,**cause)
        if payload['remove_box']:
            r.release_order_box(order,idx,stamp)
        elif s.get('removed_from_box'): raise PhysicalDecision('Frota fora do box; reprograme e confirme a entrada.')
        return
    if action in ('rebook_balance','rebook_stage'):
        balance=action=='rebook_balance'
        if balance and (s['status']!='Em andamento' or not s.get('paused')) or not balance and s['status']!='Programada': raise ValueError('Situação da etapa incompatível com reprogramação.')
        if not balance and s.get('entry_confirmed_at'):
            raise PhysicalDecision('Confirme a retirada física antes de reprogramar uma etapa que já está no box.')
        if any(t.get('status')=='Programada' and t.get('entry_confirmed_at') for t in later):
            raise PhysicalDecision('Há etapa sucessora com entrada física confirmada. Registre a retirada antes de reprogramar a sequência.')
        start=r.moment(payload.get('start'))
        if start<clock: raise WorkingWindow('Escolha data e hora futuras.')
        for prior in dependencies.predecessors(order['stages'],idx):
            if prior['status']=='Cancelada':raise DependencyPending('Regularize a predecessora cancelada.')
            if start<predecessor_end(prior):raise DependencyPending('Janela da predecessora ainda não liberada.')
        asset=next(a for a in config['equipment'] if a['fleet']==fleet)
        original=original_minutes(s)
        needed=ceil(remaining_hours(original/60,s)*60) if balance else original
        if payload.get('end'):
            end=r.moment(payload['end'])
            candidate={**s,'start':start.isoformat(timespec='minutes'),'end':end.isoformat(timespec='minutes'),'multi_shift':True,'skip_days':[]}
        else:
            candidate={**s,**automatic_window(config,s,start,needed)}
            end=r.local(candidate['end'])
        editing = 'people' in payload or 'backlog_hours' in payload
        if editing:
            people = payload.get('people')
            if not isinstance(people, list) or not 1 <= len(people) <= 30 or any(not isinstance(p, str) for p in people) or len(set(people)) != len(people):
                raise CrewQualification('Selecione de um a 30 executantes, sem duplicidade.')
            if not payload.get('end'):
                raise ValueError('Informe o término da nova janela.')
            backlog = payload.get('backlog_hours')
            if backlog not in (None, ''):
                try:
                    backlog = float(str(backlog).replace(',', '.'))
                except (TypeError, ValueError):
                    raise ValueError('Informe o backlog em HH.') from None
                if not isfinite(backlog) or not 0 < backlog <= 2000:
                    raise ValueError('O backlog deve estar entre 0 e 2.000 HH.')
            candidate.update(people=people, skip_days=[d for d in s.get('skip_days', []) if candidate['start'][:10] <= d <= candidate['end'][:10]])
        windows=r.stage_slots(motor.crew_calendar(config,candidate.get('people')),candidate)
        minutes=sum((b-a).total_seconds()/60 for a,b in windows)
        if balance and len(candidate['people'])<len(s['people']):
            raise CrewQualification('A retomada exige a equipe completa da etapa.')
        if (not editing or balance and backlog in (None,'')) and minutes!=needed: raise ValueError(f'Intervalo deve conter {needed:g} minutos úteis de saldo.')
        affected=[]; replacements={s['stage_id']:candidate}
        for successor in later:
            if successor['status']!='Programada':continue
            successor_index=order['stages'].index(successor)
            prior=[replacements.get(t['stage_id'],t) for t in dependencies.predecessors(order['stages'],successor_index)]
            cursor=max((predecessor_end(t) for t in prior),default=end)
            if cursor>r.local(successor['start']):
                if payload.get('cascade') is not True:raise ValueError('Há etapas seguintes afetadas. Confirme o deslocamento em cascata.')
                duration=original_minutes(successor)
                moved={**successor,**automatic_window(config,successor,cursor,duration)}
                affected.append((successor,moved,duration));replacements[successor['stage_id']]=moved
        others=[*r.reservations(r.effective_orders(db,config,observed,reform_plan=plan),order['id']),*r.cc_blocking(db)]
        for changed in replacements.values():
            changed['planned_slots']=[dict(start=a.isoformat(timespec='minutes'),end=b.isoformat(timespec='minutes'),
                minutes=(b-a).total_seconds()/60) for a,b in r.stage_slots(motor.crew_calendar(config,changed['people']),changed)]
        proposed={**order,'stages':[replacements.get(t['stage_id'],t) for t in order['stages']]}
        r.check_reservation(config,asset,candidate,plan,others,same_order=r.own_segments(proposed,idx))
        for successor,moved,_ in affected:
            r.check_reservation(config,asset,moved,plan,others,same_order=r.own_segments(proposed,order['stages'].index(successor)))
        # Continuous physical hold while paused in the box; no fictitious vacancy.
        if balance and not s.get('removed_from_box'):
            box=next(b for b in config['resources']['boxes'] if b['id']==s['box'])
            a,b=clock,end
            segments=[v for v in (*r.reserve_segments(plan,a,b,s['box']),*others) if v[3]==s['box'] and r.overlaps(a,b,v[0],v[1])]
            for at in {a}|{max(a,v[0]) for v in segments}:
                if len({v[2] for v in segments if v[0]<=at<v[1]})>= (motor.resource_on(box,str(at.date())) or {}).get('capacity',0): raise BoxFull('Permanência física conflita com outra reserva.')
        update_booking(s,candidate,config,stamp,original)
        if editing:
            s['booking_history'][-1]['backlog_hours'] = s.get('backlog_hours')
            s['people'] = list(candidate['people'])
            if backlog in (None, ''):
                s.pop('backlog_hours', None)
            else:
                s['backlog_hours'] = backlog
            if balance:
                s['remaining_hours'] = minutes / 60
            else:
                s['original_minutes'] = minutes
            cal = motor.crew_calendar(config, s['people'])
            s['planned_day_hours'] = motor.shift_hours(cal['shifts'])
        for successor,moved,duration in affected:update_booking(successor,moved,config,stamp,duration)
        if balance:s['resume_booked']=True
        return
    if action in ('resume','swap_crew'):
        from operational_integrity import require_transition
        require_transition(s,action)
        if action=='swap_crew' and (s.get('impediment') or s.get('removed_from_box')):
            raise ImpedimentPending('Resolva o impedimento e confirme a presença antes de substituir a equipe.')
        if s.get('removed_from_box') and s.get('impediment'):raise ImpedimentPending('Resolva o impedimento e marque a frota pronta para retornar.')
        if s.get('impediment') and not s.get('removed_from_box') and payload.get('resolved') is not True:
            raise ImpedimentPending('Confirme a resolução do impedimento antes de retomar.')
        if action=='resume' and payload.get('confirmed_entry') is not True:raise PhysicalDecision('Confirme presença física no box.')
        asset=next(a for a in config['equipment'] if a['fleet']==fleet)
        from operational_crew import select
        select(s,payload,actor,stamp)
        if dependencies.issues('routine',predecessors=dependencies.predecessors(order['stages'],idx)):
            raise DependencyPending('Conclua ou regularize as predecessoras antes de retomar.')
        # A resume/swap command records the actual crew and current work. It
        # never consumes a future booking or moves successors implicitly.
        box=r.execution_window(config,asset,s,clock,plan,(),live=True)
        for o,other in r.active(db):
            if o['id']!=order['id'] and o['fleet']==fleet:raise ValueError('Frota ou equipe em outra rotina.')
        if any(o['id']!=order['id'] and o['fleet']==fleet for o,_ in r.physical_visits(db)):raise PhysicalDecision('Frota fisicamente vinculada a outra ordem.')
        resident=next((t for j,t in enumerate(order['stages']) if j!=idx and r.physical_registry.stage_present(t) and t.get('box')==s['box']),None)
        r.require_routine_entry_resources(store,db,config,plan,order,idx,observed,box,admission=False)
        s.setdefault('execution_actions',[]).append(dict(action=action,at=stamp,actor=actor,programme_changed=False))
        operational_calendar.capture(s,config,stamp)
        if action=='swap_crew':return
        r.close_impediment(s,stamp)
        s['last_resumed_at']=stamp
        if s.get('removed_from_box'):
            r.begin_physical_visit(s,stamp,resident)
        s.pop('ready_at',None)
        s.pop('queue_since',None)
        s.update(paused=False,removed_from_box=False,resume_booked=False,impediment='',impediment_code='',impediment_label='',impediment_note='')
        return
    raise ValueError('Operação inválida.')
