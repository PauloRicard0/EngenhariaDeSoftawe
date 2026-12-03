"""Prévia e fila de vínculos históricos. Leitura limitada à operação do usuário."""
import hashlib
import json
from operational_integrity import valid_os, order_change
from os_policy import require_order
from planning import Conflict


def queue(store, db, user, grants, limits):
    if 'edit' not in grants:
        raise PermissionError('Regularização exige permissão de apontamento.')
    items = []
    for row in db.execute("""SELECT t.id,t.fleet,t.data AS task,a.data,a.version FROM actual a
           JOIN activity t ON t.id=a.id WHERE json_extract(a.data,'$.actual_start') IS NOT NULL"""):
        if limits and not limits.allows(row['fleet']):
            continue
        task, actual = json.loads(row['task']), json.loads(row['data'])
        os = actual.get('os') or task.get('os')
        if actual.get('actual_start') and not valid_os(os):
            items.append(dict(mode='reform',id=row['id'],subject=row['fleet'],version=row['version'],
                              os_before=task.get('os'),name=task.get('activity') or task.get('stage') or row['id']))
    for mode, table in [('routine','routine_order'),('cc','cc_service')]:
        if mode=='cc' and limits:
            continue
        for row in db.execute('SELECT id,version,data FROM '+table):
            order=json.loads(row['data'])
            if limits and not limits.allows(order.get('fleet')):
                continue
            if not valid_os(order.get('os')) and any(s.get('actual_start') for s in order.get('stages',())):
                items.append(dict(mode=mode,id=row['id'],subject=order.get('fleet') or order.get('cost_center'),
                                  version=row['version'],os_before=order.get('os'),name=order.get('description') or 'Manutenção'))
    return sorted(items,key=lambda v:(v['subject'],v['mode'],v['id']))


def impact(db, fleet, prior, new, mode, ident, version):
    from costs import order_key
    keys={order_key(prior),order_key(new)}
    rows=[]
    if fleet:
        for row in db.execute("""SELECT l.batch,l.code,l.os,o.cents FROM cost_observation_link l
                 JOIN cost_balance_observation o USING(batch,code,os) WHERE l.fleet=? ORDER BY l.batch,l.code,l.os""",(fleet,)):
            if order_key(row['os']) in keys:
                rows.append(tuple(row))
    latest={}
    for _,code,os,amount in rows:
        latest[code,order_key(os)]=amount
    digest=hashlib.sha256(json.dumps([mode,ident,version,fleet,prior,new,rows],ensure_ascii=False).encode()).hexdigest()
    return dict(token=digest,observations=len(rows),last_cents=sum(latest.values()))


def verify_impact(db,fleet,prior,new,payload,mode):
    result=impact(db,fleet,prior,new,mode,payload['id'],payload['version'])
    if result['token']!=payload.get('impact_token'):
        raise Conflict('Confira a prévia atual da correção antes de confirmar.')


def preview(store,db,payload,grants,limits,can_cost):
    mode, ident=payload.get('mode'),payload.get('id')
    fleet=None
    if mode=='reform':
        row=db.execute("""SELECT t.fleet,t.data,a.version,a.data AS actual FROM activity t
                          JOIN actual a ON a.id=t.id WHERE t.id=?""",(ident,)).fetchone()
        if row:
            fleet=row['fleet']
            actual=json.loads(row['actual'])
            before=json.loads(row['data']).get('os')
            prior=actual.get('os') or before
            started=bool(actual.get('actual_start'))
    elif mode in ('routine','cc'):
        if mode=='cc' and limits:
            raise PermissionError('O serviço exige acesso sem restrição de frotas.')
        table='routine_order' if mode=='routine' else 'cc_service'
        row=db.execute('SELECT version,data FROM '+table+' WHERE id=?',(ident,)).fetchone()
        if row:
            order=json.loads(row['data'])
            fleet=order.get('fleet')
            before=prior=order.get('os')
            started=any(s.get('actual_start') for s in order.get('stages',()))
    else:
        raise ValueError('Modalidade inválida.')
    if not row or (limits and not limits.allows(fleet)):
        raise PermissionError('Registro indisponível neste escopo.')
    if type(payload.get('version')) is not int or payload['version']!=row['version'] or payload.get('os_before')!=before:
        raise Conflict('O registro mudou. Reabra a atividade.')
    if not started:
        raise ValueError('Use a programação para uma atividade sem início real.')
    new=require_order(payload.get('os'))
    if new==prior:
        raise ValueError('Informe uma O.S. diferente da atual.')
    order_change(prior,new,started=True,grants=grants,reason=payload.get('reason'),explicit=True)
    facts=impact(db,fleet,prior,new,mode,ident,row['version'])
    return dict(token=facts['token'],message='A nova O.S. valerá nas próximas coletas. Os vínculos das coletas anteriores serão preservados.',
                **({'observations':facts['observations'],'last_cents':facts['last_cents']} if can_cost else {}))
