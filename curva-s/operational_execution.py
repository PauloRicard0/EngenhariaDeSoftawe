"""Shared live executor ownership; no scheduling or persistence side effects.
Physical admission, qualifications, calendars and modality-specific transitions stay in their existing transactional services.
"""
from executor_exclusivity import busy_roster


def claims(actual, planned, routine_orders=(), cc_services=(), clock=None):
    for key, record in actual.items():
        row = planned.get(key, {})
        for person in sorted(busy_roster(record, row.get('people', ()), clock)):
            yield person, 'Reforma', key, row.get('fleet', key.split('|')[0])
    for mode, orders in (('Rotina', routine_orders), ('Centro de custo', cc_services)):
        for order in orders:
            for index, stage in enumerate(order.get('stages', ())):
                from operational_integrity import state
                if not state(stage, clock, routine=True)['productive']:
                    continue
                for person in sorted(set(stage.get('people', ()))):
                    yield person, mode, order['id'] + ':' + str(stage.get('stage_id', index)), order.get('fleet') or 'CC ' + str(order.get('cost_center', ''))


def live_claims(store, db, plan, clock):
    import routine_maintenance as routine
    import cost_center
    rows = {r['id']: r for r in (plan or {}).get('rows', ())}
    return list(claims(store.actual(db), rows, routine.listing(db), cost_center.services(db), clock))


from operational_errors import CrewBusy as ResourceConflict


def require_free(ownership, people, *, exclude=None):
    chosen = set(people)
    conflicts = [(p, mode, key, fleet) for p, mode, key, fleet in ownership if p in chosen and (mode, key) != exclude]
    if conflicts:
        raise ResourceConflict('Executante ocupado em outra atividade: ' + '; '.join(f'{p} — {mode} {key} ({fleet})' for p, mode, key, fleet in conflicts))


def resource_snapshot(store, db, config, plan, clock):
    """One live snapshot of productive assignments and unexpired entry holds.

    Call inside the existing write transaction for commands; no writes here.
    """
    import admission_staff
    assets = {a['fleet']: a['class'] for a in config.get('equipment', [])}
    tasks = {t['id']: t for t in store.tasks(db)}
    import routine_maintenance as routine
    import cost_center
    from physical_occupancy import registered
    actual = store.actual(db)
    rows = {r['id']: r for r in (plan or {}).get('rows', ())}
    positions = registered(db)
    ownership = claims(actual, rows, routine.listing(db), cost_center.services(db), clock)
    result = [(p, m, k, f, tasks.get(k, {}).get('class') or assets.get(f)) for p,m,k,f in ownership]
    for k, hold in admission_staff.active_reservations(db, positions, actual, clock, config).items():
        task = tasks.get(k, {})
        result.extend((p, 'Reforma', k, task.get('fleet'), task.get('class')) for p in hold['people'])
    return result


def require_resources(store, db, config, plan, clock, crew, classification, *, exclude=None):
    """Mandatory exclusivity and capacity gate. Exclude only the command's own stage."""
    from operational_policy import capacity_reason
    from motor import staffing_resources
    snapshot = [r for r in resource_snapshot(store, db, config, plan, clock) if (r[1], r[2]) != exclude]
    require_free((r[:4] for r in snapshot), crew)
    used = {p: cls for p, _, _, _, cls in snapshot}
    reason = capacity_reason(staffing_resources(config['resources']), crew, classification, used, used)
    if reason:
        from operational_errors import TeamCapacity
        raise TeamCapacity(reason)


def require_capacity(store, db, config, plan, clock, crew, classification, *, exclude=None):
    """Compatibility entry point for callers; enforce the complete live resource gate."""
    require_resources(store, db, config, plan, clock, crew, classification, exclude=exclude)


def crew_options(store, db, config, plan, observed, task, *, exclude=None, preferred=(), reserved=(), limit=5, details=False):
    """Advisory full-crew options for current minute; no reservation or write.
    Final execution must still pass physical, technical and reservation gates.
    """
    from itertools import combinations, islice
    from motor import staffing_resources, staffing_coverage, person_class_rank
    from operational_policy import available_people, capacity_reason
    from box_release import OFFICE_TZ
    local=observed.astimezone(OFFICE_TZ).replace(tzinfo=None) if observed.tzinfo else observed
    clock=local.isoformat(timespec='minutes')
    resources=staffing_resources(config['resources']); people={p['id']:p for p in resources['people']}
    snapshot=[r for r in resource_snapshot(store,db,config,plan,clock) if (r[1],r[2])!=exclude]
    occupied={p:cls for p,_,_,_,cls in snapshot}
    available=available_people(config,local,resources)-set(occupied)-set(reserved)
    need=max(1,int(task.get('crew',1)))
    pools=staffing_coverage([task],resources).get(task['id'],{})
    from math import comb
    options=[]; preferred=set(preferred);attempts=0;truncated=False
    for team,pool in sorted(pools.items()):
        free=sorted(pool & available,key=lambda p:(person_class_rank(people[p],task['class']),p not in preferred,p))
        if len(free)>=need and comb(len(free),need)>200:truncated=True
        for crew in islice(combinations(free,need),200):
            attempts+=1
            if capacity_reason(resources,crew,task['class'],occupied,occupied):continue
            ranks=[person_class_rank(people[p],task['class']) for p in crew]
            options.append(((not all(x==0 for x in ranks),any(x==2 for x in ranks),sum(p not in preferred for p in crew),team,crew),list(crew)))
    options.sort(key=lambda x:x[0])
    chosen=[crew for _,crew in options[:limit]]
    if details:
        return dict(options=chosen,search=dict(attempts=attempts,candidate_limit_per_team=200,result_limit=limit,
                    truncated=truncated or len(options)>limit),
                    note='Equipes elegíveis neste momento; a confirmação revalida reservas e presença física.')
    return chosen
