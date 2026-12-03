"""Read-only fleet dossier. Authorization and projection live in the service layer.
No changes to baseline, reservations, actual records or costs.
"""
from datetime import datetime
import json
from access import authorize, account_access
from box_release import OFFICE_TZ, displayed_positions
import live_agenda
import operational_agenda
import activity_hours
import box_time
import costs
import fleet_readiness
import physical_registry
import physical_visits
import scope
from catalog_validation import known_fleets
from motor import STATES
from operational_integrity import state as execution_state

AUDIT_LIMIT=100


def routine_stage(stage, clock):
    fields = ('name', 'sector', 'box', 'status', 'pct', 'start', 'end', 'actual_start',
              'actual_end', 'people', 'impediment', 'paused')
    result = {key: stage.get(key) for key in fields}
    execution = execution_state(stage, clock, routine=True)
    return dict(result, execution=execution['execution'], productive=execution['productive'])


def history(db,fleet,ids,order_ids):
    # Indexed entity/key lookups; cap output and never disclose raw JSON audit data.
    pairs=[('Reserva operacional',fleet),('Movimento de box',fleet),('Prontidão e liberação técnica',fleet),
           ('Fila operacional de reforma',fleet)]
    pairs.extend(('Apontamento',x) for x in ids)
    pairs.extend(('Vínculo de O.S.','Reforma:'+x) for x in ids)
    pairs.extend(('Vínculo de O.S.','Rotina:'+x) for x in order_ids)
    pairs.extend(('Ordem de manutenção de rotina',x) for x in order_ids)
    events=[]
    for entity,key in pairs:
        events.extend(dict(row) for row in db.execute('SELECT id,stamp,actor,entity,record_key,action FROM audit_event '
                                                    'WHERE entity=? AND record_key=? ORDER BY id DESC LIMIT ?',
                                                    (entity,key,AUDIT_LIMIT+1)))
    events.sort(key=lambda row:row['id'],reverse=True)
    return {'events':events[:AUDIT_LIMIT],'truncated':len(events)>AUDIT_LIMIT}


def read(store,user,payload,observed=None):
    authorize('POST','/api/fleet-passport',user,payload)
    if user['role']=='tv':
        raise PermissionError('Passaporte detalhado não disponível no perfil TV.')
    fleet=payload.get('fleet')
    if not isinstance(fleet,str) or not fleet.strip() or len(fleet)>120:
        raise ValueError('Informe a frota para consulta.')
    observed=observed or datetime.now(OFFICE_TZ)
    observed=observed.astimezone(OFFICE_TZ).replace(tzinfo=None) if observed.tzinfo else observed
    with store.db() as db:
        config,_=store.config(db)
        base,_=store.baselines(db)
        plan=base['plan'] if base else None
        all_rows=(plan or {}).get('rows',[])
        all_tasks=store.tasks(db,include_archived=True)
        limits=scope.limits_for(user,config,all_tasks,all_rows) if scope.restricted(user) else None
        if limits and not limits.allows(fleet):
            raise PermissionError('Frota fora do escopo autorizado.')
        tasks=store.tasks_for_fleet(db,fleet,include_archived=True)
        equipment=next((r for r in config.get('equipment',[]) if r.get('fleet')==fleet),None)
        orders=[dict(json.loads(r['data']),id=r['id'],fleet=r['fleet'],version=r['version']) for r in db.execute('SELECT * FROM routine_order WHERE fleet=? ORDER BY id',(fleet,))]
        rows=[r for r in all_rows if r['fleet']==fleet]
        if not (equipment or tasks or orders or rows):
            raise ValueError('Frota não encontrada.')
        actual=store.actual_for_fleets(db,[fleet]); reports=[]
        by_id={r['id']:r for r in rows}
        clock = observed.isoformat(timespec='minutes')
        for task in store.describe_labels(db,tasks):
            a=actual.get(task['id'],{});r=by_id.get(task['id'],{})
            execution = execution_state(a, clock)
            reports.append({'id':task['id'],'stage':task['stage'],'activity':task.get('activity') or f"Etapa {task['stage']}",
                'sector':task.get('sector'),'os':task.get('os'),'archived':bool(task.get('archived')),
                'planned_start':r.get('start'),'planned_end':r.get('end'),'planned_duration':r.get('duration'),
                'actual_start':a.get('actual_start'),'actual_end':a.get('actual_end'),'status':a.get('status',STATES[0]),
                'paused':execution['paused'], 'execution':execution['execution'], 'productive':execution['productive'],
                'pct':a.get('pct',0),'people':a.get('people',[]),'block':a.get('block'),
                'tracked':bool(a.get('tracking_complete')),'version':a.get('version',0)})
        time=box_time.box_times({fleet},plan,(),config['calendar'],observed,detail=True,
                                readings=physical_visits.read(db,observed,{fleet}))
        visits=time['fleets'].get(fleet,[])
        work=activity_hours.by_fleet_box([t for t in tasks if not t.get('archived')],actual,plan,config,observed).get(fleet,{})
        active=[t for t in tasks if not t.get('archived')]
        at=observed.replace(tzinfo=OFFICE_TZ)
        registered=physical_registry.current_reform(db)
        position=registered.get(fleet)
        # Only an unlocated active reform can require a live allocation lookup.
        if not (position or {}).get('box') and any(a['actual_start'] for a in reports if not a['archived']):
            effective=live_agenda.project(store,db,config,at,plan)
            allocation=operational_agenda.execution_plan(effective,plan)
            registered=displayed_positions(active,allocation,actual,registered,config['resources']['boxes'],at)
        position=physical_registry.projected(db,registered).get(fleet)
        readiness=fleet_readiness.listing(db,active,actual,observed.isoformat()).get(fleet,{})
        agenda=config.get('operational_agenda',{}); reservation=agenda.get('entries',{}).get(fleet) if agenda.get('enabled') else None
        # Retain only the authorized operational attributes in the dossier.
        if reservation:
            reservation={k:reservation.get(k) for k in ('start','end','pinned','updated_at','author','unresolved')}
        asset=equipment or (tasks[0] if tasks else rows[0] if rows else {})
        display_name=(asset.get('equipment') or '').strip() if not asset.get('archived') else ''
        if not display_name:
            display_name=next((name for sources in (tasks,rows) for item in sources
                               if not item.get('archived') and (name:=(item.get('equipment') or '').strip())),
                              (asset.get('equipment') or '').strip())
        grants=json.loads(user['permissions']);pages=account_access(user,grants)['pages']
        cost=None
        try:authorize('GET','/api/costs',user,{})
        except PermissionError:pass
        else:
            accounting=costs.build(db,fleets=known_fleets(config,all_tasks,all_rows),tasks=all_tasks,plan_rows=all_rows,
                                   today=observed.date(),allowed=lambda f:f==fleet,everyone=False,physical_id=base['id'] if base else None)
            lines=accounting['lines']
            cost={'planned':accounting['plan'].get(fleet),'actual':round(sum(r[6] for r in lines),2) if lines else None,
                  'lines':len(lines),'estimated':round(sum(r[6] for r in lines if r[7]==costs.BY_WINDOW),2)}
        routine_cost=None
        if user['role']=='administrador' and 'finance' in grants and bool({'costs','finance'}&set(pages)):
            recorded=[o['costs_cents'] for o in orders if 'costs_cents' in o]
            if recorded:
                routine_cost={key:round(sum(v for r in recorded for k,v in r.items() if k.startswith(prefix))/100,2)
                              for key,prefix in [('planned','planned_'),('actual','actual_')]}
        return dict(fleet=fleet,equipment={'equipment':display_name,'group':asset.get('group'),'class':asset.get('class')},
                    observed=observed.isoformat(),baseline={'id':base['id'],'start':min((r['start'] for r in rows if r.get('start')),default=None),
                    'end':max((r['end'] for r in rows if r.get('end')),default=None)} if base and rows else None,
                    physical_position=position,
                    physical_history=physical_registry.fleet_history(db,fleet),
                    reservation=reservation,activities=reports,visits=visits,hours_per_day=time['hours_per_day'],activity_hours=work,
                    routine=[{'id':o['id'],'type':o.get('type'),'os':o.get('os'),'stages':[routine_stage(s,clock) for s in o.get('stages',[])]} for o in orders],
                    readiness={'checks':readiness.get('checks',{}),'release_status':readiness.get('release_status','unknown')},
                    history=history(db,fleet,[t['id'] for t in tasks],[o['id'] for o in orders]),cost=cost,routine_cost=routine_cost)
