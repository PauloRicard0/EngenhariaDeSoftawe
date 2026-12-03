"""Shared admission order for reform, corrective and preventive maintenance.
Released commitments are candidates during a valid working shift, even after
the booked end; live resources and physical capacity remain mandatory.
"""
from box_release import OFFICE_TZ, box_admission, box_pressure, entry_queue, operational_admission
from operational_errors import EntryNotReady
import admission_staff
import operational_agenda
import routine_maintenance as routine
from operational_dependencies import predecessors
from operational_policy import policy
from motor import box_handles, fleet_order
from box_release import completed
import reform_admission
import reform_queue
import reform_execution

PRIORITY = {'Oportunidade':-1,'Normal':0,'Alta':25,'Urgente':50,'Emergencial':100}


def build(db,tasks,plan,reports,positions,occupancy,config,observed,admission=None,execution_plan=None,*,routine_target=None,reform_target=None,entry_people=None):
    boxes=config['resources']['boxes']
    clock=observed.astimezone(OFFICE_TZ).isoformat(timespec='minutes')[:16]
    holds=admission_staff.active_reservations(db,positions,reports,clock,config)
    if admission is None:
        pressure=box_pressure(plan,tasks,reports,occupancy,boxes,observed,entries=entry_queue(plan,tasks,reports,occupancy,observed,limit=None))
        priorities=operational_agenda.get(config).get('priorities',{})
        for item in pressure.values():
            for r in item['waiting']:r['priority']=priorities.get(r['fleet'],0)
        admission=operational_admission(box_admission(tasks,plan,reports,positions,occupancy,boxes,observed),pressure,tasks,boxes)
    # Forecasts are useful for ordering and advisories, never live reform gates.
    # Generate one eligible operation per fleet; explicit stage selection below
    # replaces that suggestion without changing another fleet's physical facts.
    staffing_plan=plan
    rows={r['id']:r for r in (plan or {}).get('rows',[])}
    reference={r['id']:r for r in (execution_plan or plan or {}).get('rows',[])}
    direct=[]
    for state in admission.values():
        state['operational']=[]
    queue_records=reform_queue.valid_records(reform_queue.listing(db),tasks,reports,config,clock,occupancy)
    # An explicit episode (including a withdrawal marker) owns this fleet's
    # demand. Generic eligibility and old reservations cannot recreate it.
    seen=set(queue_records)
    started=reform_admission.physical_started(tasks,reports,reference,clock)
    entry_context=dict(tasks={t['id']:t for t in tasks},rows=rows,started=started)
    for state in admission.values():
        state['automatic']=[entry for entry in state.get('automatic',[]) if entry['fleet'] not in queue_records]
    for fleet,record in queue_records.items():
        box=record['box'];key=record['activity']
        if not record['active'] or occupancy.get(fleet,{}).get('box') or occupancy.get(fleet,{}).get('reconciliation'):
            continue
        if box not in admission:
            # A box removed/disabled after enqueue is still a visible blocked
            # demand; it cannot acquire physical capacity or authorize entry.
            admission[box]=dict(used=0,free=0,capacity=0,automatic=[],operational=[])
        candidate,row,why=reform_admission.selected_entry(tasks,plan,reports,occupancy,config,clock,reference,fleet,key,box,context=entry_context)
        if not candidate:
            candidate=dict(fleet=fleet,planned_id=key,planned_start=reference.get(key,{}).get('start'),
                           early=False,late=True,queue_block=why,live_reform=True)
            row={**entry_context['tasks'][key],**reference.get(key,{}),'box':box,'live_reform':True}
        candidate.update(**reform_queue.metadata(record,clock),released_at=record['queued_at'],
                         eligibility_only=False,direct_first_entry=False,ready=not bool(why))
        admission[box]['operational'].append(candidate)
        direct.append({**row,'id':key,'start':row.get('start') or clock,'live_reform':True})
    for task in sorted(tasks,key=lambda t:(fleet_order(t['fleet']),not bool(reports.get(t['id'],{}).get('paused')),reference.get(t['id'],{}).get('start') or '',fleet_order(t['stage']),t['id'])):
        fleet=task['fleet'];key=task['id']
        if fleet in seen or occupancy.get(fleet,{}).get('box'):
            continue
        if fleet not in started and not policy(config)['first_entry']:
            continue  # controls automatic suggestions; selected entries remain available
        compatible=[box['id'] for box in boxes if box['id'] in admission and task.get('resource') and box_handles(box,task)]
        preferred=reference.get(key,{}).get('box')
        legacy_return=bool(reports.get(key,{}).get('paused') and positions.get(fleet,{}).get('id') is not None
                           and not positions[fleet].get('box'))
        if legacy_return:
            preferred=task.get('required_box') or reports[key].get('execution_box') or preferred
            compatible.sort(key=lambda box:(box!=preferred,box))
        else:
            compatible.sort(key=lambda box:(-admission[box]['free'],box!=preferred,box))
        for box in compatible:
            candidate,row,why=reform_admission.selected_entry(tasks,plan,reports,occupancy,config,clock,reference,fleet,key,box,context=entry_context)
            if legacy_return:
                if reform_execution.attendance_suspended(config,fleet,key):
                    seen.add(fleet)
                    break
                if not candidate:
                    candidate=dict(fleet=fleet,planned_id=key,planned_start=reference.get(key,{}).get('start'),
                                   released_at='',early=False,late=True,queue_block=why,live_reform=True)
                    row={**task,**reference.get(key,{}),'box':box,'live_reform':True}
                # An old return has no queue registration clock. Its physical
                # departure can be an explicitly estimated reference; forecast
                # dates and dependency dates must never stand in for that exit.
                from box_release import office_datetime
                exit_stamp=positions[fleet].get('stamp') or ''
                try:
                    valid_exit=bool(exit_stamp and reports[key].get('actual_start') and
                        office_datetime(reports[key]['actual_start'])<=office_datetime(exit_stamp)<=observed)
                except (ValueError,TypeError):
                    valid_exit=False
                candidate.update(queue_explicit=False,queue_source='legacy_return',queued_at=None,
                    queue_reason='Retorno pendente identificado nos registros existentes',queue_version=0,
                    released_at=exit_stamp if valid_exit else '',ready=not bool(why),resume_pending=True,
                    direct_first_entry=False,eligibility_only=False)
            if candidate:
                admission[box]['operational'].append(candidate)
                direct.append({**row,'id':key,'start':row.get('start') or clock,'live_reform':True})
                seen.add(fleet)
                break
    if reform_target:
        fleet,key,box=reform_target
        candidate,row,why=reform_admission.selected_entry(tasks,plan,reports,occupancy,config,clock,reference,fleet,key,box,context=entry_context)
        # Selection changes the fleet's candidate, never the ordering/capacity
        # checks below. A blocked selection must not fall back to another stage.
        for state in admission.values():
            state['operational']=[e for e in state['operational'] if e['fleet']!=fleet]
        direct=[r for r in direct if r['fleet']!=fleet]
        if box in admission:
            admission[box]['requested_entry_reason']=why
            from reform_execution import entry_code
            admission[box]['requested_entry_code']=entry_code(why)
            if candidate:
                admission[box]['operational'].append(candidate)
                direct.append({**row,'id':key,'start':row.get('start') or clock,'live_reform':True})
    if direct:
        staffing_plan={**(plan or {}),'rows':[r for k,r in rows.items() if k not in {x['id'] for x in direct}]+direct}
    orders=routine.effective_orders(db,config,observed,reform_plan=plan or {})
    cc_segments=list(routine.cc_blocking(db))
    assets={a['fleet']:a for a in config['equipment']}
    for order in orders:
        fleet=order['fleet']
        if occupancy.get(fleet,{}).get('box'):continue
        for idx,s in enumerate(order['stages']):
            if routine_target and routine_target[0]==order['id'] and routine_target[1]!=idx:continue
            resuming=s['status']=='Em andamento' and s.get('paused') and s.get('removed_from_box')
            if not (s['status']=='Programada' or resuming) or any(x['status']!='Encerrada' for x in predecessors(order['stages'],idx)):continue
            released=(s.get('queue_since') or s.get('actual_start')) if resuming else s.get('original_start') or s['start']
            if released[:16]>clock or s['box'] not in admission:continue
            why=''
            try:
                if resuming and s.get('impediment'):raise ValueError('Resolva o impedimento antes de liberar o retorno.')
                if s.get('dependency_hold') or (s.get('operational_warning') and not resuming):raise ValueError(s.get('operational_warning') or 'Dependência pendente')
                routine.execution_window(config,assets[fleet],{**s,'skip_days':[],'original_start':s['actual_start']} if resuming else s,clock,plan or {},[*routine.reservations(orders,order['id']),*cc_segments],same_order=routine.own_segments(order,idx),live=resuming)
            except (ValueError,KeyError) as e:why=str(e)
            state=admission[s['box']]
            state['operational'].append(dict(fleet=fleet,planned_id=order['id']+':'+s['stage_id'],planned_start=s['start'],released_at=released,priority=PRIORITY.get(order.get('priority'),0),type=order['type'],routine_order=order['id'],stage_index=idx,routine_people=s['people'],classification=assets.get(fleet,{}).get('class'),routine_block=why,late=True,early=False,resume_pending=bool(resuming),emergency=order.get('priority')=='Emergencial',continuity=bool(resuming or any(x.get('actual_start') or x.get('status')=='Encerrada' for x in order['stages'][:idx])),weekly_commitment=True,hours=sum((routine.local(w['end'])-routine.local(w['start'])).total_seconds()/3600 for w in s.get('planned_slots') or [s])))
            break
    # Priority metadata derives from actual records and the operational agenda, never from the baseline alone.
    state=operational_agenda.get(config)
    task_index={t['id']:t for t in tasks}
    started={t['fleet'] for t in tasks if reports.get(t['id'],{}).get('actual_start') and reports[t['id']]['actual_start'][:16]<=clock}
    class_rules=config.get('class_rules',{})
    from collections import defaultdict
    remaining=defaultdict(float)
    for t in tasks:
        r=reports.get(t['id'],{})
        if not completed(r,clock):remaining[t['fleet']]+=float(t.get('backlog') or 0)*(100-min(100,max(0,float(r.get('pct') or 0))))/100
    for b in admission.values():
        for e in b['operational']:
            key=e.get('planned_id') or e.get('activity')
            task=task_index.get(key,{})
            classification=e.get('classification') or task.get('class') or assets.get(e['fleet'],{}).get('class')
            e['classification']=classification
            e['group_priority']=class_rules.get(classification,{}).get('priority',task.get('priority',0))
            if not e.get('routine_order'):
                booking=state.get('entries',{}).get(e['fleet'],{})
                e.update(emergency=False,continuity=e['fleet'] in started,hours=round(remaining[e['fleet']],1),
                         weekly_commitment=bool(not booking.get('unresolved') and any(r['id']==key for r in booking.get('rows',[]))),
                         priority=state.get('priorities',{}).get(e['fleet'],0))
                priority=state.get('priority_details',{}).get(e['fleet'],{})
                e.update(priority_reason=priority.get('reason',''),priority_by=priority.get('actor'),priority_at=priority.get('stamp'))
                record=queue_records.get(e['fleet'],{})
                e['box_options']=record.get('box_options',[])
    requested={reform_target[1]:entry_people} if reform_target and entry_people is not None else None
    staff=admission_staff.Staffing(tasks,staffing_plan,reports,config,observed,holds,execution_plan=execution_plan,requested_people=requested)
    for o,s in routine.active(db):
        if not s.get('impediment'):
            staff.busy.update(s['people']);staff.busy_classes.update({p:assets.get(o['fleet'],{}).get('class') for p in s['people']})
    at=routine.local(clock)
    staff.scheduled_other.update(p for start,end,_,_,people in (*routine.reservations(orders),*cc_segments) if start<=at<end for p in people)
    import cost_center
    staff.busy.update(p for _, stage in cost_center.active_assignments(db) for p in stage['people'])
    return staff.decorate(admission),holds


def require_routine_entry(db,store,config,plan,order,idx,observed,positions,occupancy,execution_plan):
    admission,_=build(db,store.tasks(db),plan,store.actual(db),positions,occupancy,config,observed,execution_plan=execution_plan,routine_target=(order['id'],idx))
    candidate=next((e for e in admission.get(order['stages'][idx]['box'],{}).get('operational',[]) if e.get('routine_order')==order['id'] and e.get('stage_index')==idx),None)
    if not candidate or not candidate['can_enter']:
        raise EntryNotReady('Entrada não liberada: '+(candidate.get('entry_reason','') if candidate else 'etapa fora da fila apta'))


def pressure_view(pressure, admission, occupancy):
    """Project waiting demand. First-entry eligibility alone starts no waiting period."""
    for box, state in admission.items():
        ranked = {entry['planned_id']: entry for entry in state['operational']
                  if not entry.get('direct_first_entry') and not entry.get('eligibility_only')}
        if not ranked and box not in pressure:
            continue
        item=pressure.setdefault(box,dict(capacity=state.get('capacity',state['used']+state['free']),occupants=sorted(f for f,p in occupancy.items() if p.get('box')==box),waiting=[]))
        previous={e.get('planned_id'):e for e in item['waiting']}
        item['waiting']=[{**previous.get(key,{}),**e} for key,e in ranked.items()]
        item['waiting'].extend(e for key,e in previous.items() if key not in ranked)
    return pressure
