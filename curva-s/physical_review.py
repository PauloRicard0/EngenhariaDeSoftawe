"""Conferência presencial de vínculos conflitantes. A decisão vale a partir da observação."""
from copy import deepcopy
import hashlib
import json

import physical_registry
from audit import record_event
from box_release import OFFICE_TZ
from physical_occupancy import audit_routine_movement, record_reform
from planning import Conflict


def cases(db):
    positions=physical_registry.projected(db,physical_registry.current_reform(db))
    versions={r['id']:r['version'] for r in db.execute('SELECT id,version FROM routine_order')}
    result=[]
    for fleet,pos in positions.items():
        if not pos.get('reconciliation'):
            continue
        choices=[]
        for claim in pos['claims']:
            routine=claim.get('routine')
            key=([claim['order'],claim['stage']] if routine else [claim['id']])
            choices.append(dict(key=key,box=claim['box'],mode='routine' if routine else 'reform',
                                version=versions.get(claim.get('order')),stamp=claim.get('stamp')))
        token=hashlib.sha256(json.dumps([fleet,choices],sort_keys=True).encode()).hexdigest()
        result.append(dict(fleet=fleet,claims=choices,token=token))
    return result


def resolve(db,payload,actor,observed):
    fleet=payload.get('fleet')
    case=next((c for c in cases(db) if c['fleet']==fleet),None)
    if not case or case['token']!=payload.get('token'):
        raise Conflict('A presença mudou. Reabra a conferência.')
    reason=payload.get('reason')
    if not isinstance(reason,str) or not 1<=len(reason.strip())<=500 or payload.get('confirmed') is not True:
        raise ValueError('Confirme a inspeção física e registre o motivo.')
    keep=payload.get('keep')
    if keep!=[] and keep not in [item['key'] for item in case['claims']]:
        raise ValueError('Selecione a origem conferida ou a ausência física.')
    stamp=observed.astimezone(OFFICE_TZ).replace(tzinfo=None).isoformat(timespec='minutes')
    orders={}
    for claim in case['claims']:
        chosen=claim['key']==keep
        if claim['mode']=='reform':
            if not chosen:record_reform(db,fleet,actor,observed.isoformat(),'')
            continue
        ident,stage_key=claim['key']
        if ident not in orders:
            row=db.execute('SELECT data FROM routine_order WHERE id=?',(ident,)).fetchone()
            if row is None:raise Conflict('A ordem vinculada mudou.')
            prior=json.loads(row[0])
            orders[ident]=(prior,deepcopy(prior))
        _,order=orders[ident]
        stage=next((s for i,s in enumerate(order['stages']) if s.get('stage_id',str(i))==stage_key),None)
        if stage is None:raise Conflict('A etapa vinculada mudou.')
        stage.setdefault('physical_reviews',[]).append(dict(stamp=stamp,actor=actor,reason=reason.strip(),present=chosen))
        if chosen:
            if not stage.get('physical_start'):
                stage.update(physical_start=stamp,physical_start_observed=True)
        else:
            stage.update(physical_end=stamp,physical_end_observed=True,exit_pending=False,removed_from_box=True)
            stage.pop('entry_confirmed_at',None)
            if stage['status']=='Em andamento':
                stage.update(paused=True,resume_booked=False,queue_since=stamp)
    for ident,(prior,order) in orders.items():
        order.update(updated_by=actor,updated_at=observed.isoformat(),version=prior['version']+1)
        changed=db.execute('UPDATE routine_order SET version=?,data=? WHERE id=? AND version=?',
                          (order['version'],json.dumps(order,ensure_ascii=False),ident,prior['version'])).rowcount
        if changed!=1:raise Conflict('A ordem vinculada mudou.')
        audit_routine_movement(db,prior,order,observed.isoformat())
    record_event(db,'Conferência de presença física',fleet,'Conferiu',
                 json.dumps(case,ensure_ascii=False),json.dumps(dict(keep=keep,reason=reason,stamp=stamp),ensure_ascii=False))
    return {'ok':True}
