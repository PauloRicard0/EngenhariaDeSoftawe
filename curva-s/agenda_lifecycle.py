"""Operational withdrawal and suspension; never modify baseline or completed work."""
from operational_errors import CrewBusy, DependencyPending, ImpedimentPending, PhysicalDecision
import physical_registry
import json
from datetime import datetime, timezone
from audit import record_event
import execution_log
import admission_staff
from box_release import OFFICE_TZ, running


def suspension_reason(config, reason, report, clock, payload=None):
    """A suspensão já pede motivo em texto: vira o motivo da pausa (da lista, ou Outro com o texto no detalhe)."""
    from execution_fields import cause_data
    cause=cause_data(payload if payload and 'impediment_code' in payload else {'reason':reason},report,config,field='reason')
    kind,note,code=cause['impediment_label'],cause['impediment_note'],cause['impediment_code']
    history=[dict(item) for item in report.get('pause_history',[])]+[{'reason':kind,'note':note,'start':clock,'code':code,'label':kind}]
    return {'pause_code':code,'pause_reason':kind,'pause_note':note,'pause_history':history}


def deferred(state, fleet):
    return state.get('withdrawn', {}).get(fleet, {})


def withdraw(store, db, config, state, fleet, payload, actor, observed, grants):
    action=payload['action']; base,_=store.baselines(db)
    source={r['id']:r for r in (base or {}).get('plan',{}).get('rows',[]) if r['fleet']==fleet}
    source.update({r['id']:r for r in store.tasks_for_fleet(db,fleet)})
    source=list(source.values())
    if not source: raise ValueError('Frota sem etapas de reforma cadastradas.')
    reports=store.actual(db); entry=state['entries'].get(fleet)
    clock=observed.astimezone(OFFICE_TZ).isoformat(timespec='minutes')[:16]
    active={r['id'] for r in source if running(reports.get(r['id'],{}),clock)}
    reason=str(payload.get('reason') or '').strip()
    if action=='agenda_suspend' and 'impediment_code' in payload:
        from execution_fields import cause_data
        reason=cause_data(payload,{},config)['impediment']
        if not reason:raise ValueError('Informe a causa da suspensão.')
    elif not reason or len(reason)>200: raise ValueError('Informe o motivo (até 200 caracteres).')
    prior=deferred(state,fleet)
    if action=='agenda_suspend':
        if 'edit' not in grants: raise PermissionError('Suspensão exige também permissão de apontamento.')
        if type(payload.get('remove_box')) is not bool: raise PhysicalDecision('Informe se a frota saiu fisicamente.')
        # Validate the proposed suspension and physical departure before any write.
        # An already paused stage keeps its original pause/history unchanged.
        from operational_integrity import require_transition
        updates=[]; proposed=dict(reports)
        for key in active:
            require_transition(reports[key],'suspend',mode='reform')
            stored=db.execute('SELECT data,version FROM actual WHERE id=?',(key,)).fetchone()
            report=json.loads(stored['data']); version=stored['version']
            if report.get('paused'):
                continue
            previous=dict(report)
            report.update(paused=True,stamp=observed.isoformat(),author=actor,**suspension_reason(config,reason,report,clock,payload))
            execution_log.update(report,previous,{},observed,actor,report.get('people',[]),config=config)
            updates.append((key,version,report));proposed[key]=report
        if payload['remove_box']:
            import operational_agenda
            from physical_occupancy import combined_positions
            from reform_physical import require_expected_position, require_confirmation, require_departure
            registered=physical_registry.current_reform(db)
            require_expected_position(payload,registered.get(fleet,{}))
            plan=operational_agenda.execution_plan(config,base['plan'] if base else None)
            physical=combined_positions(store,db,config,plan,observed)
            box=physical.get(fleet,{}).get('box') or registered.get(fleet,{}).get('box')
            physical_registry.require_consistent(physical,fleet,box)
            require_confirmation(payload,'',box)
            require_departure(store,db,config,fleet,box,observed=observed,reports=proposed,positions=physical)
        for key,version,report in updates:
            db.execute('UPDATE actual SET data=?,version=? WHERE id=?',(json.dumps(report,ensure_ascii=False),version+1,key))
        if payload['remove_box']:
            from physical_occupancy import record_reform
            record_reform(db,fleet,actor,observed.astimezone(timezone.utc).isoformat(),'',origin=box)
        ids={r['id'] for r in source}; full=True
    else:
        if not entry: raise ValueError('Reserva não encontrada.')
        if entry.get('pinned') and payload.get('confirm_pinned') is not True: raise ValueError('Desafixe a reserva ou confirme a retirada da reserva fixada.')
        key=payload.get('activity')
        if key and (not any(r['id']==key for r in entry['rows']) or reports.get(key,{}).get('status')=='Encerrada'):
            raise ValueError('Etapa sem reserva ativa ou já concluída.')
        ids={key} if key else {r['id'] for r in source}
        if not ids<= {r['id'] for r in source}: raise ValueError('Atividade não pertence à frota.')
        # An unfinished prerequisite cannot disappear while its successors remain booked.
        while True:
            nxt=ids|{r['id'] for r in source if ids.intersection(r.get('deps',[]))}
            if nxt==ids:break
            ids=nxt
        # Withdrawing a forecast does not pause actual work or free a real box.
        full=not key
    suspending=action=='agenda_suspend'
    preserve_suspension=not suspending and prior.get('kind')=='suspended'
    if not preserve_suspension:
        ids.update(prior.get('ids',[]))
        full=full or prior.get('full',False)
    decision=dict(ids=sorted(ids),full=full,reason=reason,stamp=observed.isoformat(),author=actor,
                  kind='suspended' if suspending else 'withdrawn')
    if not preserve_suspension:
        state.setdefault('withdrawn',{})[fleet]=decision
    if action == 'agenda_suspend':
        import reform_queue
        reform_queue.suspend(db, fleet, actor, observed)
    if entry:
        rows=[r for r in entry['rows'] if r['id'] not in ids]
        if rows and not full:
            # Keep original stays conservatively for any surviving activity in the visit.
            stays=[s for s in entry['stays'] if any(r['box']==s['box'] and r['start']<s['end'] and r['end']>s['start'] for r in rows)]
            slots=[s for r in rows for s in r.get('slots',[])]
            hours=sum((datetime.fromisoformat(s['end'])-datetime.fromisoformat(s['start'])).total_seconds()/3600 for s in slots)
            state['entries'][fleet]={**entry,'rows':rows,'stays':stays,'start':min(r['start'] for r in rows),'end':max(r['end'] for r in rows),'work_hours':hours,'work_days':len({s['start'][:10] for s in slots})}
        else: state['entries'].pop(fleet,None)
    record_event(db,'Gestão da programação',fleet,'Suspendeu' if suspending else 'Retirou',
                 json.dumps(prior),json.dumps({**decision,**({'attendance_preserved':True} if preserve_suspension else {})},ensure_ascii=False))


def restore(state, fleet, *, attendance=False):
    """A new reservation clears only a withdrawn forecast, never a suspension.

    Attendance is a distinct decision. The explicit reactivation command is the
    only caller permitted to clear a suspension, in the same transaction as its
    queue episode. This also protects batch and optimized agenda saves.
    """
    previous = state.get('withdrawn', {}).get(fleet)
    if previous and (attendance or previous.get('kind') != 'suspended'):
        state['withdrawn'].pop(fleet, None)


def reactivate(db, state, fleet, payload, actor, observed):
    """Release attendance only; never resurrect a reservation or start work."""
    if payload.get('confirmed') is not True:
        raise ValueError('Confirme a reativação do atendimento. Entrada e início continuam separados.')
    previous=state.get('withdrawn',{}).get(fleet)
    import reform_queue
    queue_before = reform_queue.get(db, fleet)
    # Earlier versions could clear the attendance marker when rescheduling but
    # leave the wait suspended. Explicit reactivation repairs that pair safely.
    if not previous and (not queue_before or queue_before.get('status') != 'suspended'):
        return
    reason=payload.get('reason') or 'Reativação do atendimento confirmada pelo responsável'
    if not isinstance(reason,str) or not reason.strip() or len(reason.strip())>500:
        raise ValueError('Informe uma justificativa de até 500 caracteres.')
    restore(state,fleet,attendance=True)
    reform_queue.reactivate(db, fleet, actor, observed)
    record_event(db,'Atendimento de reforma',fleet,'Reativou',json.dumps(previous,ensure_ascii=False),
                 json.dumps(dict(reason=reason.strip(),actor=actor,stamp=observed.isoformat()),ensure_ascii=False))


def resume(store,db,config,state,fleet,payload,actor,observed,grants):
    """Resume actual work with live resources; never invoke any agenda optimizer.

    Versions protect the exact stages reviewed by the operator. A selected crew
    and explicit arrival are revalidated in the existing write transaction.
    """
    import copy
    import operational_agenda as agenda
    import routine_maintenance as routine
    import reform_execution
    from planning import Conflict
    from motor import box_handles, resource_on
    from os_policy import require_order
    from operational_integrity import require_transition, valid_os, order_change, record_order_change
    from catalog_validation import verify_order_service
    from operational_execution import require_resources
    from physical_occupancy import combined_positions, record_reform
    from reform_physical import require_expected_position
    if 'edit' not in grants: raise PermissionError('Retomada exige permissão de apontamento.')
    clock=observed.astimezone(OFFICE_TZ).replace(tzinfo=None,second=0,microsecond=0)
    stamp=clock.isoformat(timespec='minutes')
    reports=store.actual(db)
    approved=routine.get_plan(store,db)
    execution=agenda.execution_plan(config,approved)
    reference={r['id']:r for r in (execution or {}).get('rows',[])}
    tasks={t['id']:{**reference.get(t['id'],{}),**t} for t in store.tasks_for_fleet(db,fleet)}
    keys={key for key in tasks if reports.get(key,{}).get('paused') and reports[key].get('status')=='Em andamento'}
    selected=payload.get('activity')
    if selected is not None:
        if not isinstance(selected,str) or selected not in keys:raise ValueError('A etapa selecionada não está pausada nesta frota.')
        keys={selected}
    if not keys:raise ValueError('Não há etapa suspensa para retomar.')
    for key in keys:
        reform_execution.require_attendance(config,fleet,key)
        require_transition(reports[key],'resume',mode='reform')
    versions=payload.get('versions')
    if not isinstance(versions,dict) or any(type(versions.get(key)) is not int or versions[key]!=reports[key]['version'] for key in keys):
        raise Conflict('Os apontamentos mudaram ou não foram conferidos. Atualize e confirme as etapas a retomar.')
    if payload.get('start_roster_confirmed') is not True:
        raise ValueError('Confirme os executantes reais das etapas antes de retomar.')
    if any(reports[key].get('block') for key in keys) and payload.get('close_impediment') is not True:
        raise ImpedimentPending('Confirme que os impedimentos foram resolvidos antes de retomar.')
    roster=payload.get('people_by_activity',{})
    if not isinstance(roster,dict) or set(roster)-keys:
        raise ValueError('Confira os executantes de cada etapa selecionada.')
    if 'people' in payload and len(keys)!=1:
        raise ValueError('Selecione os executantes por etapa para retomar atividades paralelas.')
    if 'os' in payload and len(keys)!=1:
        raise ValueError('Regularize a O.S. de cada etapa antes de retomar várias atividades.')
    registered=physical_registry.current_reform(db)
    positions=combined_positions(store,db,config,execution,observed)
    physical_registry.require_consistent(positions,fleet,positions.get(fleet,{}).get('box'))
    prepared=[]; crews=set(); boxes=set()
    from box_release import is_released
    for key in sorted(keys):
        task=tasks[key]; record=reports[key]
        people=roster.get(key,payload.get('people',record.get('people',reference.get(key,{}).get('people',[]))))
        if not isinstance(people,list) or not people or any(not isinstance(p,str) for p in people) or len(people)!=len(set(people)):
            raise ValueError('Selecione executantes válidos, sem repetições, para cada etapa.')
        crew=set(people)
        if crew&crews:raise CrewBusy('Etapas simultâneas compartilham executantes.')
        admission_staff.check_execution_crew(config,task,crew,clock)
        if not is_released(task,reports,stamp):raise DependencyPending('Há predecessora não liberada para retomada.')
        box=reform_execution.target_box(config,task,reference.get(key,{}),registered.get(fleet),record,requested=payload.get('entry_box'))
        if task.get('resource') and not box:
            box=payload.get('box')
        if task.get('resource') or box:
            definition=next((b for b in config['resources']['boxes'] if b['id']==box),None)
            if not definition or not box_handles(definition,task) or not resource_on(definition,str(clock.date())):
                raise PhysicalDecision('Confirme um box vigente e compatível com a etapa a retomar.')
            boxes.add(box)
        prior_order=record.get('os') or task.get('os')
        order=require_order(payload.get('os',prior_order))
        change=None
        if order!=prior_order:
            if valid_os(prior_order):raise ValueError('Use Regularizar / corrigir O.S. e confira a prévia antes de trocar uma O.S. válida já executada.')
            if 'os_before' not in payload or (payload.get('os_before') or '')!=(prior_order or ''):raise Conflict('A O.S. foi alterada. Atualize a etapa antes de regularizar.')
            reason=payload.get('os_reason')
            if not isinstance(reason,str) or len(reason.strip())<3:raise ValueError('Informe a justificativa para regularizar a O.S. ausente (3 a 500 caracteres).')
            change=order_change(prior_order,order,started=True,grants=grants,reason=reason,explicit=True)
            verify_order_service(db,key,order)
        crews.update(crew)
        prepared.append(dict(id=key,task=task,people=people,box=box,os=order,order_change=change))
    if len(boxes)>1:raise PhysicalDecision('As etapas exigem boxes diferentes. Retome apenas as etapas do box confirmado.')
    routine.guard_reform(db,fleet)
    # All chosen stages belong to one fleet/class. Aggregate capacity prevents two
    # individually valid parallel rosters exceeding the team's live capacity.
    require_resources(store,db,config,execution,stamp,crews,prepared[0]['task']['class'])
    destination=next(iter(boxes),None)
    must_enter=False
    if destination:
        position=positions.get(fleet,{})
        if position.get('box') not in (None,'',destination):raise PhysicalDecision('A frota está em outro box. Confirme a saída antes do retorno.')
        definition=next(b for b in config['resources']['boxes'] if b['id']==destination)
        routine.check_physical_capacity(positions,fleet,destination,resource_on(definition,str(clock.date()))['capacity'])
        must_enter=registered.get(fleet,{}).get('box')!=destination or position.get('inferred')
        if must_enter:
            require_expected_position(payload,registered.get(fleet,{}))
            if payload.get('confirmed_entry') is not True:raise PhysicalDecision('Confirme a entrada física para retomar.')
    updates=[]
    for row in prepared:
        key=row['id'];record=copy.deepcopy(reports[key]);record.pop('version',None);previous=copy.deepcopy(record)
        record.update(paused=False,people=row['people'],author=actor,stamp=observed.isoformat(),
                      block='',block_kind='',block_note='',impediment_code='',impediment_label='',impediment_note='',os=row['os'])
        if row['box']:record['execution_box']=row['box']
        history=[dict(item) for item in record.get('pause_history',[])]
        if history and not history[-1].get('end'):
            history[-1]['end']=stamp;record['pause_history']=history
        for field in ('pause_code','pause_reason','pause_note'):record.pop(field,None)
        execution_log.update(record,previous,{'people':row['people']},observed,actor,row['people'],config=config)
        updates.append((key,reports[key]['version']+1,record))
    # No write occurs until every selected stage, resource and physical token passes.
    if must_enter:
        record_reform(db,fleet,actor,observed.astimezone(timezone.utc).isoformat(),destination,
                      activities=keys,queue_redirection=payload.get('queue_redirection'))
    for row in prepared:
        if row['order_change']:
            event=record_order_change(db,'Reforma:'+row['id'],row['order_change'],actor,observed.isoformat())
            record=next(record for key,_,record in updates if key==row['id'])
            record.setdefault('os_history',[]).append(event)
            task=json.loads(db.execute('SELECT data FROM activity WHERE id=?',(row['id'],)).fetchone()['data'])
            task['os']=row['os'];db.execute('UPDATE activity SET data=? WHERE id=?',(json.dumps(task,ensure_ascii=False),row['id']))
    for key,version,record in updates:
        db.execute('UPDATE actual SET data=?,version=? WHERE id=?',(json.dumps(record,ensure_ascii=False),version,key))
    entry=state.get('entries',{}).get(fleet)
    if entry and not any(r.get('paused') for key,r in reports.items() if key.startswith(fleet+'|') and key not in keys):
        entry.pop('resume_booked',None)
    record_event(db,'Atendimento de reforma',fleet,'Retomou',None,json.dumps(dict(
        activities=sorted(keys),box=destination,people_by_activity={r['id']:r['people'] for r in prepared},
        stamp=observed.isoformat(),programme_changed=False),ensure_ascii=False))
    import reform_queue
    reform_queue.observe_execution(db, fleet, actor, observed)
