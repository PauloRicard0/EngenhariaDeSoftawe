"""Escolha de equipe no início e na retomada. A decisão usa o próprio comando transacional."""
from operational_errors import CrewQualification
from itertools import combinations, islice


def select(stage, payload, actor, stamp):
    old=stage['people']
    people=payload.get('people',old)
    if (not isinstance(people,list) or len(people)!=len(old) or
            any(not isinstance(p,str) for p in people) or len(set(people))!=len(old)):
        raise CrewQualification('Confirme a equipe completa da etapa, sem duplicar executantes.')
    if payload.get('action') in ('swap_crew','cc_swap_crew') and set(people)==set(old):
        raise CrewQualification('Escolha ao menos um executante diferente para a substituição.')
    if set(people)!=set(old):
        stage.setdefault('crew_history',[]).append(dict(previous=list(old),current=list(people),actor=actor,stamp=stamp))
        stage['people']=list(people)


def alternatives(store,db,payload,actor,own,grants,observed,restricted):
    import cost_center
    import routine_maintenance as routine
    import motor
    from planning import Conflict
    if 'edit' not in grants:
        raise PermissionError('A escolha da equipe exige permissão de apontamento.')
    operation=payload.get('operation')
    if operation not in ('start','resume','swap_crew','cc_start','cc_resume','cc_swap_crew'):
        raise ValueError('Operação de equipe inválida.')
    cc=operation.startswith('cc_')
    if cc and restricted:
        raise PermissionError('Centro de custo exige acesso sem restrição de frotas.')
    if payload.get('database_id')!=store.identity(db):
        raise Conflict('Base mudou. Atualize a página.')
    orders=cost_center.services(db) if cc else routine.listing(db)
    old=next((o for o in orders if o['id']==payload.get('id')),None)
    if not old:
        raise PermissionError('Ordem indisponível neste escopo.')
    if not cc:own(old['fleet'])
    if old['version']!=payload.get('version'):
        raise Conflict('A ordem mudou. Confira a versão atual.')
    idx=payload.get('stage')
    if type(idx) is not int or not 0<=idx<len(old['stages']):
        raise ValueError('Etapa inválida.')
    stage=old['stages'][idx]
    config,_=store.config(db)
    if cc:
        candidates=cost_center.qualified(config,stage['sector'])
    else:
        asset=next(a for a in config['equipment'] if a['fleet']==old['fleet'])
        members=motor.staffing_coverage([dict(id='stage',sector=stage['sector'],group=asset['group'],
                     **{'class':asset['class']})],motor.staffing_resources(config['resources']))['stage']
        pool=set().union(*members.values())
        person_by_id={p['id']:p for p in config['resources']['people']}
        candidates=sorted(pool,key=lambda p:(motor.person_class_rank(person_by_id[p],asset['class']),p not in stage['people'],p))
    options=[];attempts=0
    from math import comb
    possible=comb(len(candidates),len(stage['people'])) if len(candidates)>=len(stage['people']) else 0
    for crew in islice(combinations(candidates,len(stage['people'])),60):
        attempts+=1
        cmd={**payload,'action':operation,'people':list(crew)}
        if operation in ('start','resume'):
            # Preview a hypothetically confirmed command only inside the
            # rollback-only savepoint. Do not alter the caller's confirmation;
            # the real command still validates it before any execution.
            cmd['confirmed_entry']=True
        db.execute('SAVEPOINT crew_option')
        try:
            if cc:cost_center.save(store,db,cmd,actor,grants,observed,restricted)
            else:routine.save(store,db,cmd,actor,own,grants,observed)
        except ValueError:
            continue
        finally:
            db.execute('ROLLBACK TO crew_option')
            db.execute('RELEASE crew_option')
        options.append(list(crew))
        if len(options)>=5:break
    return dict(options=options,search=dict(attempts=attempts,candidate_limit=60,result_limit=5,
                truncated=attempts<possible),note='Equipes verificadas neste momento. A confirmação revalida disponibilidade; a busca limitada não prova ausência de equipe.')
