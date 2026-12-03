"""Validate a proposed routine edit with exactly the same write path, rolled back."""
import routine_maintenance as routine


def preview(store,db,payload,actor,own,grants,observed,can_cost=False):
    db.execute('SAVEPOINT pcm_preview_routine')
    try:
        proposed=routine.save(store,db,{**payload,'action':'save'},actor,own,grants,observed,can_cost=can_cost)['order']
        return {'ok':True,'validated':True,'fleet':proposed['fleet'],'stages':[{k:s[k] for k in ('name','start','end','box','people')} for s in proposed['stages'] if s['status']=='Programada']}
    finally:
        db.execute('ROLLBACK TO pcm_preview_routine')
        db.execute('RELEASE pcm_preview_routine')


def rebook(store,db,payload,actor,own,grants,observed,can_cost=False):
    import agenda_optimizer
    action=payload.get('operation')
    if action not in ('rebook_stage','rebook_balance'):raise ValueError('Operação de revisão inválida.')
    before=next((o for o in routine.listing(db) if o['id']==payload.get('id')),None)
    if not before:raise ValueError('Ordem não encontrada.')
    own(before['fleet'])
    db.execute('SAVEPOINT pcm_preview_rebook')
    try:
        after=routine.save(store,db,{**payload,'action':action,'cascade':True},actor,own,grants,observed,can_cost=can_cost)['order']
        changes=[dict(stage=i,name=new['name'],old_start=old['start'],old_end=old['end'],start=new['start'],end=new['end'])
                 for i,(old,new) in enumerate(zip(before['stages'],after['stages'])) if (old['start'],old['end'])!=(new['start'],new['end'])]
        return dict(ok=True,changes=changes,preview_token=agenda_optimizer.fingerprint(dict(changes=changes,id=before['id'],version=before['version'],operation=action,stage=payload.get('stage'),people=payload.get('people'),backlog_hours=payload.get('backlog_hours'))))
    finally:
        db.execute('ROLLBACK TO pcm_preview_rebook')
        db.execute('RELEASE pcm_preview_rebook')


def alternatives(store,db,payload,actor,own,grants,observed,can_cost=False):
    """Bounded search using the exact same rollback validation as confirmation."""
    from datetime import timedelta
    from box_release import OFFICE_TZ
    if 'plan' not in grants:raise PermissionError('Programação exige permissão de planejar.')
    if payload.get('database_id')!=store.identity(db):raise ValueError('Base mudou. Atualize a página.')
    order=next((o for o in routine.listing(db) if o['id']==payload.get('id')),None)
    if not order:raise ValueError('Ordem não encontrada.')
    own(order['fleet'])
    if order['version']!=payload.get('version'):raise ValueError('Ordem alterada. Atualize a página.')
    idx=payload.get('stage'); action=payload.get('operation')
    if type(idx) is not int or not 0<=idx<len(order['stages']) or action not in ('rebook_stage','rebook_balance'):raise ValueError('Etapa inválida.')
    stage=order['stages'][idx]
    if action=='rebook_stage' and stage['status']!='Programada' or action=='rebook_balance' and (stage['status']!='Em andamento' or not stage.get('paused')):raise ValueError('Situação incompatível com reprogramação.')
    config,_=store.config(db);cal=routine.motor.crew_calendar(config,stage['people']);step=max(15,config['calendar'].get('step',30))
    earliest=max(routine.moment(payload.get('start')),observed.astimezone(OFFICE_TZ).replace(tzinfo=None,second=0,microsecond=0))
    if idx:
        from routine_lifecycle import predecessor_end
        earliest=max(earliest,predecessor_end(order['stages'][idx-1]))
    results=[];attempts=0;reason='Sem janela validada no limite de busca.'
    for offset in range(14):
        d=earliest.date()+timedelta(days=offset)
        for a,b in routine.motor.window_datetimes(d,routine.motor.calendar_day_windows(cal,d)):
            while a<b:
                if a>=earliest:
                    attempts+=1; start=a.isoformat(timespec='minutes')
                    try:
                        proposal=rebook(store,db,{**payload,'start':start},actor,own,grants,observed,can_cost)
                    except ValueError as exc:reason=str(exc)
                    else:
                        if proposal['changes']:
                            actual_start=proposal['changes'][0]['start']
                            if not any(x['start']==actual_start for x in results):results.append(dict(start=actual_start,**proposal))
                    if len(results)>=4 or attempts>=48:return dict(alternatives=results,attempts=attempts,note='Busca limitada a 48 tentativas; confirme a alternativa antes de gravar.' if results else reason)
                a+=timedelta(minutes=step)
    return dict(alternatives=results,attempts=attempts,note='Alternativas validadas; sem gravação.' if results else reason)
