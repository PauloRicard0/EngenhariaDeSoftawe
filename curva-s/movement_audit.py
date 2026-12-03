"""Append-only corrections of physical movement events. Original IDs stay intact."""
import hashlib
import json
from collections import defaultdict
from datetime import timezone
from box_release import AUTO_ENTRY, office_datetime
from audit import record_event

SCHEMA = '''
CREATE TABLE IF NOT EXISTS location_correction (
 id INTEGER PRIMARY KEY, location_id INTEGER NOT NULL REFERENCES location(id),
 stamp TEXT NOT NULL, invalid INTEGER NOT NULL CHECK(invalid IN (0,1)),
 confirmed INTEGER NOT NULL CHECK(confirmed IN (0,1)),
 actor TEXT NOT NULL, recorded TEXT NOT NULL, reason TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS location_correction_latest ON location_correction(location_id,id);
CREATE VIEW IF NOT EXISTS location_effective AS
 SELECT l.id,l.fleet,l.author,COALESCE(c.stamp,l.stamp) AS stamp,l.box
 FROM location l LEFT JOIN location_correction c ON c.id=(SELECT MAX(id) FROM location_correction WHERE location_id=l.id)
 WHERE COALESCE(c.invalid,0)=0;
CREATE TRIGGER IF NOT EXISTS location_correction_no_update BEFORE UPDATE ON location_correction BEGIN SELECT RAISE(ABORT,'Correção protegida'); END;
CREATE TRIGGER IF NOT EXISTS location_correction_no_delete BEFORE DELETE ON location_correction BEGIN SELECT RAISE(ABORT,'Correção protegida'); END;
'''

def events(db, fleet=None):
    sql='''SELECT l.*,c.id AS correction_id,c.stamp AS corrected_stamp,COALESCE(c.invalid,0) AS invalid,
       COALESCE(c.confirmed,0) AS confirmed,c.reason,c.actor AS corrected_by,c.recorded AS corrected_at
       FROM location l LEFT JOIN location_correction c ON c.id=(SELECT MAX(id) FROM location_correction WHERE location_id=l.id)'''
    return [dict(r) for r in db.execute(sql+(' WHERE l.fleet=?' if fleet is not None else '')+' ORDER BY l.id', (fleet,) if fleet is not None else ())]

def effective_stamp(r):
    return r['corrected_stamp'] or r['stamp']

def revision(rows):
    return hashlib.sha256(json.dumps([(r['id'],r['correction_id']) for r in rows]).encode()).hexdigest()

def visit_list(rows):
    active=[r for r in rows if not r['invalid']]
    following={r['id']:active[i+1] if i+1<len(active) else None for i,r in enumerate(active)}
    result=[]
    for r in rows:
        if not r['box']: continue
        nxt=following.get(r['id'])
        entry=effective_stamp(r)
        exit=effective_stamp(nxt) if nxt else None
        flags=[]
        if not r['invalid'] and not r['confirmed']:
            if r['author']==AUTO_ENTRY: flags.append('Entrada automática antiga')
            if exit and (office_datetime(exit)-office_datetime(entry)).total_seconds()<300: flags.append('Visita inferior a 5 minutos')
        result.append(dict(id=r['id'],fleet=r['fleet'],box=r['box'],author=r['author'],entry=entry,exit=exit,
            original_entry=r['stamp'],invalid=bool(r['invalid']),confirmed=bool(r['confirmed']),flags=flags,
            direct_transfer=bool(nxt and nxt['box']),exit_id=nxt['id'] if nxt else None,
            reason=r['reason'],corrected_by=r['corrected_by'],corrected_at=r['corrected_at']))
    return result

def inspect(db, fleet=None, *, positions=None, planned_rows=(), tasks=(), actual=None, boxes=()):
    grouped=defaultdict(list)
    for r in events(db): grouped[r['fleet']].append(r)
    summaries=[]
    valid_boxes={b['id']:b for b in boxes}
    classes={t['fleet']:t['class'] for t in tasks}
    pending=defaultdict(set)
    actual=actual or {}
    for r in planned_rows:
        if actual.get(r['id'],{}).get('status')!='Encerrada' and r.get('box'):
            pending[r['fleet']].add(r['box'])
    for f in sorted(set(grouped)|set(positions or {})):
        rows=grouped[f]; visits=visit_list(rows); position=(positions or {}).get(f,{})
        flags=[]; box=position.get('box')
        if position.get('inferred'): flags.append('Atividade sem entrada confirmada')
        elif box:
            resource=valid_boxes.get(box)
            if not resource or (resource.get('classes') and classes.get(f) not in resource['classes']): flags.append('Box incompatível ou não cadastrado')
            if planned_rows and box not in pending[f]: flags.append('Box sem atividades planejadas pendentes')
        suspicious=sum(bool(v['flags']) for v in visits)
        summaries.append(dict(fleet=f,visits=len(visits),suspect=suspicious,flags=flags,box=box or '',inferred=bool(position.get('inferred'))))
    rows=grouped.get(fleet,[])
    return dict(fleets=summaries,visits=visit_list(rows),revision=revision(rows),
                corrections=[dict(r) for r in db.execute('SELECT c.* FROM location_correction c JOIN location l ON l.id=c.location_id WHERE l.fleet=? ORDER BY c.id DESC',(fleet,))] if fleet else [])

def correct(db, payload, actor, recorded):
    fleet=payload.get('fleet'); rows=events(db,fleet) if isinstance(fleet,str) and fleet else []
    if not rows or revision(rows)!=payload.get('revision'): raise ValueError('Histórico alterado. Reabra a auditoria antes de corrigir.')
    action=payload.get('operation'); reason=payload.get('reason')
    if action not in ('confirm','invalidate','adjust','restore') or not isinstance(reason,str) or not 1<=len(reason.strip())<=500:
        raise ValueError('Escolha uma operação e informe a justificativa (até 500 caracteres).')
    ids=payload.get('ids')
    if not isinstance(ids,list) or not ids or len(ids)>200 or any(type(i) is not int for i in ids) or len(set(ids))!=len(ids): raise ValueError('Selecione visitas válidas.')
    if action!='confirm' and len(ids)!=1: raise ValueError('Corrija ou invalide uma visita de cada vez.')
    by_id={r['id']:r for r in rows}; visits={v['id']:v for v in visit_list(rows)}
    changes={}
    for key in ids:
        v=visits.get(key)
        if not v: raise ValueError('Visita inexistente.')
        if action=='restore':
            if not v['invalid']: raise ValueError('A visita não está invalidada.')
            original=by_id[key]; correction_id=original['correction_id']
            # Restore the exact invalidation and its exclusive exit, if it was invalidated together.
            previous=[]
            for r in rows:
                prior=db.execute('SELECT * FROM location_correction WHERE location_id=? AND id<? ORDER BY id DESC LIMIT 1',(r['id'],correction_id)).fetchone()
                previous.append((r,prior))
            effective_before=[(r,c) for r,c in previous if not c or not c['invalid']]
            idx=next((i for i,(r,c) in enumerate(effective_before) if r['id']==key),None)
            if idx is None: raise ValueError('Não foi possível identificar a invalidação original.')
            changes[key]=(v['entry'],0,1)
            if idx+1<len(effective_before):
                nxt,prior=effective_before[idx+1]
                if not nxt['box']:
                    linked=db.execute('SELECT * FROM location_correction WHERE id=? AND location_id=? AND invalid=1',(correction_id+1,nxt['id'])).fetchone()
                    if not linked or nxt['correction_id']!=linked['id']:
                        raise ValueError('A saída vinculada foi alterada ou não pode ser identificada; revise o histórico.')
                    changes[nxt['id']]=(effective_stamp(nxt),0,1)
            continue
        if v['invalid']: raise ValueError('Visita invalidada.')
        if action=='confirm': changes[key]=(v['entry'],0,1); continue
        if action=='invalidate':
            changes[key]=(v['entry'],1,0)
            if v['exit_id'] and not v['direct_transfer']:
                changes[v['exit_id']]=(v['exit'],1,0)
        else:
            for field, target in [('entry',key),('exit',v['exit_id'])]:
                value=payload.get(field)
                if not value: continue
                if not isinstance(value,str) or 'T' not in value: raise ValueError('Informe data e horário válidos.')
                try: instant=office_datetime(value)
                except (TypeError,ValueError): raise ValueError('Data inválida.') from None
                if instant>office_datetime(recorded): raise ValueError('Movimentação física não pode estar no futuro.')
                if target is None: raise ValueError('Registre a saída física pelo fluxo de movimentação.')
                if field=='exit' and v['direct_transfer'] and instant!=office_datetime(v['exit']): raise ValueError('A saída coincide com a próxima entrada. Corrija a entrada da visita seguinte.')
                if field=='exit' and instant==office_datetime(v['exit']): continue
                changes[target]=(instant.astimezone(timezone.utc).isoformat(timespec='seconds'),0,1)
            if not changes: raise ValueError('Informe o horário a corrigir.')
    if action=='invalidate':
        for key in changes:
            if db.execute('SELECT 1 FROM substitution WHERE location_id=?',(key,)).fetchone(): raise ValueError('Movimento vinculado a troca de frota. Revise a troca antes de invalidar.')
    effective=[(r,changes.get(r['id'],(effective_stamp(r),r['invalid'],r['confirmed']))) for r in rows]
    if action!='confirm':
        times=[office_datetime(c[0]) for r,c in effective if not c[1]]
        if any(a>b for a,b in zip(times,times[1:])): raise ValueError('A correção inverteria a ordem cronológica das movimentações.')
    for key,(stamp,invalid,confirmed) in changes.items():
        r=by_id[key]
        db.execute('INSERT INTO location_correction(location_id,stamp,invalid,confirmed,actor,recorded,reason) VALUES(?,?,?,?,?,?,?)',(key,stamp,invalid,confirmed,actor,recorded,reason.strip()))
        record_event(db,'Correção de movimentação',fleet,action,json.dumps(dict(id=key,stamp=effective_stamp(r),invalid=r['invalid'],confirmed=r['confirmed'])),json.dumps(dict(id=key,stamp=stamp,invalid=invalid,confirmed=confirmed,reason=reason.strip())))
    return len(changes)
