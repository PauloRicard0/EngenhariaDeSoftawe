"""Prontidão declarada e liberação técnica: não altera avanço nem agenda."""
import hashlib
import json
from motor import STATES, after_record_time

SCHEMA = '''
CREATE TABLE IF NOT EXISTS fleet_readiness (
 fleet TEXT PRIMARY KEY, version INTEGER NOT NULL, data TEXT NOT NULL
);
'''
FIELDS = ('scope','work_order','materials','tools','inspection','functional_test')
OPTIONS = ('unknown','pending','ready','not_applicable')


def fingerprint(tasks, actual, fleet):
    rows = sorted((t for t in tasks if t['fleet']==fleet and not t.get('archived')), key=lambda t:t['id'])
    content = [(r, actual.get(r['id'],{})) for r in rows]
    return hashlib.sha256(json.dumps(content,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def complete(tasks, actual, fleet, clock):
    rows = [t for t in tasks if t['fleet']==fleet and not t.get('archived')]
    return bool(rows) and all((a:=actual.get(r['id'],{})).get('status')==STATES[2] and a.get('actual_start') and a.get('actual_end') and not after_record_time(a['actual_start'],a['actual_end']) and a.get('pct')==100 and not a.get('block') and not after_record_time(a['actual_end'],clock) for r in rows)


def listing(db, tasks, actual, clock):
    result={}
    groups={}
    for task in tasks: groups.setdefault(task['fleet'],[]).append(task)
    for row in db.execute('SELECT fleet,version,data FROM fleet_readiness'):
        fleet=row['fleet']
        if fleet not in groups: continue
        record=json.loads(row['data']); release=record.get('release')
        status='not_released'
        if release:
            status='released' if release['fingerprint']==fingerprint(groups[fleet],actual,fleet) and complete(groups[fleet],actual,fleet,clock) else 'review'
        result[fleet]={**record,'version':row['version'],'release_status':status}
    return result


def save(db, payload, tasks, actual, clock, author, stamp, *, can_release=False):
    fleet=payload.get('fleet')
    if not isinstance(fleet,str) or not any(t['fleet']==fleet and not t.get('archived') for t in tasks):
        raise ValueError('Frota ativa não encontrada.')
    old=db.execute('SELECT version,data FROM fleet_readiness WHERE fleet=?',(fleet,)).fetchone()
    version=old['version'] if old else 0
    if type(payload.get('version')) is not int or payload['version']!=version:
        raise ValueError('Registro alterado por outro usuário. Reabra a consulta.')
    current=json.loads(old['data']) if old else {}
    action=payload.get('action')
    note=payload.get('note','')
    if not isinstance(note,str) or len(note.strip())>1500 or not note.strip():
        raise ValueError('Informe justificativa ou evidência (1 a 1500 caracteres).')
    if action=='checklist':
        if current.get('release') and not can_release:
            raise PermissionError('Somente o administrador pode revisar uma liberação registrada.')
        checks=payload.get('checks')
        if not isinstance(checks,dict) or set(checks)!=set(FIELDS) or any(v not in OPTIONS for v in checks.values()):
            raise ValueError('Confira todos os itens de prontidão.')
        # Any checklist change invalidates the previous sign-off, which remains in audit history.
        record={'checks':checks,'note':note.strip(),'author':author,'stamp':stamp,'release':None}
    elif action in ('release','revoke'):
        if not can_release: raise PermissionError('Liberação e revogação exclusivas do administrador.')
        record={**current}
        if action=='release':
            if not complete(tasks,actual,fleet,clock): raise ValueError('Todas as atividades ativas devem estar encerradas, sem impedimento e com término válido.')
            checks=current.get('checks',{})
            if any(checks.get(k) not in ('ready','not_applicable') for k in FIELDS) or any(checks.get(k)!='ready' for k in ('inspection','functional_test')):
                raise ValueError('Conclua a prontidão, inspeção e teste funcional antes de liberar.')
            record['release']={'author':author,'stamp':stamp,'note':note.strip(),'fingerprint':fingerprint(tasks,actual,fleet)}
        else:
            if not current.get('release'): raise ValueError('Não há liberação para revogar.')
            record['release']=None;record['revocation']={'author':author,'stamp':stamp,'note':note.strip()}
    else: raise ValueError('Ação inválida.')
    db.execute('INSERT INTO fleet_readiness(fleet,version,data) VALUES(?,?,?) ON CONFLICT(fleet) DO UPDATE SET version=excluded.version,data=excluded.data',(fleet,version+1,json.dumps(record,ensure_ascii=False)))
    return {'ok':True,'version':version+1}
