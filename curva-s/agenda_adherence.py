"""Operational adherence from immutable booking audit, not from rolling forecasts."""
import json
import routine_maintenance as routine


def committed_hh(row, people):
    """Use the first recorded productive windows; missing coverage stays unknown."""
    slots=row.get('slots') or row.get('planned_slots')
    if not slots or not row.get('people'):
        return None, {}
    try:
        hours=sum((routine.local(w['end'])-routine.local(w['start'])).total_seconds()/3600 for w in slots)
    except (ValueError, KeyError, TypeError):
        return None, {}
    if hours<=0:return None, {}
    by_team={}
    for p in set(row['people']):
        team=people.get(p,{}).get('team') or 'Sem equipe'
        by_team[team]=by_team.get(team,0)+hours
    return hours*len(set(row['people'])),by_team


CAUSE_ENTITY='Causa de não cumprimento'
NO_CAUSE='Sem causa registrada'
RESCHEDULED='Reprogramada sem motivo'


def _reason(text, reasons):
    """Texto livre vira um motivo da lista; o que não é da lista entra como Outro, com o texto no detalhe."""
    text=str(text or '').strip()
    if not text:return None
    return (text,'') if text in reasons else ('Outro',text)


def classified(db):
    """Última classificação manual de cada compromisso (o histórico guarda todas)."""
    result={}
    for event in db.execute('SELECT record_key,after_data FROM audit_event WHERE entity=? ORDER BY id',(CAUSE_ENTITY,)):
        try:value=json.loads(event['after_data'] or 'null')
        except ValueError:value=None
        if isinstance(value,dict) and value.get('motivo'):result[event['record_key']]=value
    return result


def cause_of(item, report, stage, manual, reasons):
    """Causa de um compromisso: classificação manual, cancelamento, impedimento, reprogramação ou nenhuma.

    A ordem vai do mais explícito ao mais fraco. Só a classificação manual é escolhida pelo planejador; as outras
    vêm do que já foi registrado na ordem ou no apontamento, sem inventar motivo.
    """
    if manual:
        return dict(cause=manual['motivo'],note=manual.get('detalhe',''),source='classificada',author=manual.get('autor',''))
    stage=stage or {}
    for source,text in (('cancelamento',stage.get('cancel_reason')),
                        ('impedimento',(stage.get('impediment_history') or [{}])[-1].get('reason') or stage.get('impediment')),
                        ('impedimento',report.get('block_kind') or report.get('block')),
                        ('pausa',report.get('pause_reason') or ((report.get('pause_history') or [{}])[-1].get('reason')))):
        found=_reason(text,reasons)
        if found:return dict(cause=found[0],note=found[1],source=source,author='')
    if item.get('changes'):
        return dict(cause=RESCHEDULED,note='',source='reprogramação',author='')
    return dict(cause=NO_CAUSE,note='',source='nenhuma',author='')


def history(db, config, actual, approved, allows=lambda f:True):
    reference={r['id']:r for r in (approved or {}).get('rows',[])}
    assets={a['fleet']:a for a in config['equipment']}
    people={p['id']:p for p in config['resources']['people']}
    first={}; current={}; changes={}
    def rows(entity, value):
        if not value:return []
        if entity=='Reserva operacional':return [{**r,'type':'Reforma','commit_stamp':value.get('updated_at')} for r in value.get('rows',[])]
        return [{**s,'id':value['id']+':'+str(s.get('stage_id',i)),'fleet':value['fleet'],'type':value['type'],'commit_stamp':value.get('updated_at')} for i,s in enumerate(value.get('stages',[]))]
    for event in db.execute("SELECT entity,stamp,before_data,after_data FROM audit_event WHERE entity IN ('Reserva operacional','Ordem de manutenção de rotina') ORDER BY id"):
        before={r['id']:r for r in rows(event['entity'],json.loads(event['before_data'] or 'null'))}
        after={r['id']:r for r in rows(event['entity'],json.loads(event['after_data'] or 'null'))}
        for key,r in {**before,**after}.items():
            if not allows(r['fleet']):continue
            if key not in first and r.get('start') and r.get('end'):
                original=before.get(key,r)
                first[key]={**original,'commit_stamp':original.get('commit_stamp') or event['stamp']}
            a,b=before.get(key),after.get(key)
            if a and b and (a.get('start'),a.get('end'),a.get('box'),a.get('people'))!=(b.get('start'),b.get('end'),b.get('box'),b.get('people')):changes[key]=changes.get(key,0)+1
            elif a and not b:changes[key]=changes.get(key,0)+1
            current[key]=b
    # Imported/legacy reservations with no audit are deliberately not presented as commitments.
    import targets
    reasons=targets.current(config)['block_reasons']; manual=classified(db)
    result=[]
    for key,r in first.items():
        if not r.get('end'):continue
        ref=reference.get(key,{})
        fleet=r['fleet']; group=r.get('group') or ref.get('group') or assets.get(fleet,{}).get('group') or 'Sem grupo'
        report=actual.get(key,{}) if r['type']=='Reforma' else (current.get(key) or {})
        latest=current.get(key); teams=sorted({people[p]['team'] for p in r.get('people',[]) if p in people})
        # A withdrawn reform can still be completed outside the agenda; actual wins.
        ended=report.get('actual_end') if report.get('status')=='Encerrada' else None
        cancelled=not ended and (latest is None or latest.get('status')=='Cancelada')
        try: stamp=routine.local(r['commit_stamp']).isoformat()
        except (TypeError,ValueError):stamp=''
        hh,team_hh=committed_hh(r,people)
        result.append(dict(hh=hh,team_hh=team_hh,id=key,fleet=fleet,type=r['type'],name=r.get('activity') or r.get('name') or r.get('stage',''),sector=r.get('sector') or ref.get('sector') or 'Sem setor',group=group,teams=teams,people=r.get('people',[]),box=r.get('box') or ref.get('box'),start=r['start'],end=r['end'],created=stamp,actual_end=ended,latest_end=(latest or {}).get('end'),cancelled=bool(cancelled),changes=changes.get(key,0)))
        result[-1].update(cause_of(result[-1],report,latest if r['type']!='Reforma' else None,manual.get(key),reasons))
    return result
