"""Shared read-side position projection. Original physical histories remain intact."""
import physical_registry
from box_release import displayed_positions


def registered(db):
    return physical_registry.current_reform(db)


def reform_positions(store,db,config,plan,observed):
    return displayed_positions(store.tasks(db),plan,store.actual(db),registered(db),config['resources']['boxes'],observed)


def combined_positions(store,db,config,plan,observed):
    return physical_registry.projected(db, reform_positions(store,db,config,plan,observed))


def record_reform(db, fleet, actor, stamp, box, *, origin=None, activities=(), queue_redirection=None, request_digest=None):
    """Single append-only writer; calling command validates eligibility in its transaction."""
    previous = registered(db).get(fleet, {})
    import reform_queue
    arrival = reform_queue.arrival_decision(db, fleet, box, activities, queue_redirection) if box else None
    location_id = db.execute('INSERT INTO location(fleet,author,stamp,box) VALUES(?,?,?,?) RETURNING id',
                            (fleet,actor,stamp,box)).fetchone()[0]
    reform_queue.after_movement(db, fleet, actor, stamp, box, origin=previous.get('box') or origin, arrival=arrival,
                                location_id=location_id, request_digest=request_digest)
    return location_id


def routine_position(order):
    if not order:return None
    visits=[s for s in order.get('stages',[]) if physical_registry.stage_present(s)]
    if not visits:return None
    return {'fleet':order['fleet'],'box':visits[-1]['box'],'order':order.get('id'), 'stamp':visits[-1].get('physical_start',visits[-1].get('actual_start'))}


def audit_routine_movement(db, previous, current, stamp):
    """Common append-only audit stream, without duplicating same-box continuity."""
    from audit import record_event
    import json
    before,after=routine_position(previous),routine_position(current)
    claims = physical_registry.claims_from_order(current)
    if physical_registry.claims_from_order(previous) != claims:
        physical_registry.append_order(db,current,'position',stamp,current.get('updated_by'),claims)
    if (before or {}).get('box')==(after or {}).get('box'):return
    fleet=current['fleet']
    def event(p):
        return json.dumps({'frota':fleet,'box':(p or {}).get('box',''),'ordem':current.get('id'),'modalidade':'Rotina','stamp':stamp},ensure_ascii=False)
    record_event(db,'Movimento de box',fleet,'Transferiu' if before and after else 'Entrou' if after else 'Saiu',event(before),event(after))
