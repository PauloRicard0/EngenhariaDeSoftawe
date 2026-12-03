"""HTTP boundary for routine maintenance and operational agenda."""
from datetime import datetime
from box_release import OFFICE_TZ
from access import authorize, account_access
from storage import session_user
import scope
import routine_maintenance as routine
import operational_agenda

# Read-only actions must never reserve the SQLite writer lock. The three rollback
# previews intentionally remain write transactions: they invoke the actual save path.
READ_ACTIONS=frozenset(('cc_eligible','eligible_crew','backlog_window','backlog_hint','suggest',
    'agenda_preview','agenda_search','agenda_optimize','agenda_batch_preview','agenda_alternatives',
    'agenda_residual','agenda_stage_alternatives','agenda_stage_preview'))


def needs_write(method,action):
    return method=='POST' and (not isinstance(action,str) or action not in READ_ACTIONS)


def handle(self,store,token,name,payload):
    """Separate the routine / agenda API from general HTTP dispatch."""
    path='/api/routine'
    with store.db(needs_write(self.command,payload.get('action')),actor=name) as db:
        current=session_user(db,token)
        if not current: return self.send_data({'error':'Sessão expirada.'},401)
        grants=authorize(self.command,path,current,payload)
        conf,_=store.config(db)
        limits=scope.limits_for(current,conf,store.tasks(db))
        self._restricted_operation=limits is not None
        self._operational_route=True
        own=limits.require if limits else lambda *fleets:None
        can_cost=current['role']=='administrador' and 'finance' in grants and bool({'costs','finance'}&set(account_access(current,grants)['pages']))
        import command_receipt
        receipt,duplicate=command_receipt.inspect(store,db,payload,name,grants,limits)
        if duplicate:
            result={'ok':True,'duplicate':True}
        else:
            result=_execute(self,store,db,name,payload,conf,grants,limits,own,can_cost)
            command_receipt.remember(db,receipt)
    return self.send_data(result)


def _execute(self,store,db,name,payload,conf,grants,limits,own,can_cost):
    if self.command=='GET':
        return {'orders':[o for o in routine.public_orders(db,conf,datetime.now(OFFICE_TZ),routine.reservation_plan(store,db),can_cost=can_cost,restricted=bool(limits)) if not limits or limits.allows(o['fleet'])]}
    if payload.get('action')=='crew_alternatives':
        from operational_crew import alternatives
        return alternatives(store,db,payload,name,own,grants,datetime.now(OFFICE_TZ),bool(limits))
    if payload.get('action')=='cc_eligible':
        if limits: raise PermissionError('Serviços em centro de custo exigem acesso sem restrição de frotas.')
        if 'plan' not in grants: raise PermissionError('Programação exige permissão de planejar.')
        import cost_center
        return cost_center.eligible(conf,payload.get('sector'))
    if str(payload.get('action') or '').startswith('cc_'):
        import cost_center
        return cost_center.save(store,db,payload,name,grants,datetime.now(OFFICE_TZ),restricted=limits is not None)
    if payload.get('action')=='eligible_crew':
        if 'plan' not in grants: raise PermissionError('Programação exige permissão de planejar.')
        fleet=routine.text(payload.get('fleet'),'frota',80); own(fleet)
        asset=next((a for a in conf['equipment'] if a['fleet']==fleet and not a.get('archived')),None)
        if not asset: raise ValueError('Frota não cadastrada ou arquivada.')
        stage=payload.get('stage')
        if not isinstance(stage,dict): raise ValueError('Etapa inválida.')
        return routine.eligible_crew(conf,asset,routine.text(stage.get('sector'),'especialidade',200),routine.text(stage.get('box'),'box',200),stage.get('start'),stage.get('end'))
    if payload.get('action') in ('backlog_window','backlog_hint'):
        if 'plan' not in grants: raise PermissionError('Programação exige permissão de planejar.')
        if payload['action']=='backlog_window':
            return routine.backlog_window(routine.motor.crew_calendar(conf,payload.get('people')),payload.get('start'),payload.get('backlog_hours'),payload.get('crew',1),
                                                         skip=routine.requested_skip(payload.get('skip_days')),off=routine.off_days(conf,payload.get('people'),payload.get('skip_off') is True))
        fleet=routine.text(payload.get('fleet'),'frota',80,required=False)
        if fleet: own(fleet)
        return routine.backlog_hint(db,fleet,str(payload.get('name') or '')[:200],allowed=limits.allows if limits else None)
    if payload.get('action')=='agenda_cause':
        return classify_cause(store,db,conf,payload,name,own,grants)
    if payload.get('action') in ('agenda_enable','agenda_preview','agenda_save','agenda_remove','agenda_search','agenda_freeze','agenda_optimize','agenda_save_optimized','agenda_pin','agenda_batch_preview','agenda_batch_save','agenda_alternatives','agenda_residual','agenda_save_residual','agenda_suspend','agenda_withdraw','agenda_priority','agenda_resume','agenda_reactivate','agenda_stage_alternatives','agenda_stage_preview','agenda_stage_save'):
        result=operational_agenda.handle(store,db,payload,name,own,grants,datetime.now(OFFICE_TZ),unrestricted=limits is None)
    elif payload.get('action')=='rebook_alternatives':
        from routine_preview import alternatives
        result=alternatives(store,db,payload,name,own,grants,datetime.now(OFFICE_TZ),can_cost)
    elif payload.get('action')=='preview_rebook':
        from routine_preview import rebook
        result=rebook(store,db,payload,name,own,grants,datetime.now(OFFICE_TZ),can_cost)
    elif payload.get('action')=='preview_routine':
        from routine_preview import preview
        result=preview(store,db,payload,name,own,grants,datetime.now(OFFICE_TZ),can_cost)
    else:
        observed=datetime.now(OFFICE_TZ)
        if payload.get('action') in ('rebook_stage','rebook_balance'):
            from routine_preview import rebook
            from planning import Conflict
            if not isinstance(payload.get('preview_token'),str) or not payload['preview_token']:raise Conflict('Calcule e confirme a proposta antes de reprogramar.')
            preview=rebook(store,db,{**payload,'operation':payload['action']},name,own,grants,observed,can_cost)
            if preview['preview_token']!=payload['preview_token']:raise Conflict('A proposta mudou. Calcule e confira novamente.')
        result=routine.save(store,db,payload,name,own,grants,observed,can_cost=can_cost)
    return result



def classify_cause(store, db, conf, payload, actor, own, grants):
    """Classifica por que um compromisso da programação semanal não foi cumprido. Fica no histórico; nada é sobrescrito."""
    import json
    import agenda_adherence
    import targets
    from audit import record_event
    if 'plan' not in grants: raise PermissionError('Classificar causas exige permissão de planejar.')
    key=routine.text(payload.get('id'),'compromisso',200)
    reasons=targets.current(conf)['block_reasons']
    kind=payload.get('cause')
    if kind not in reasons: raise ValueError('Escolha um motivo da lista.')
    note=str(payload.get('note') or '').strip()
    if len(note)>200: raise ValueError('O detalhe admite até 200 caracteres.')
    if kind=='Outro' and not note: raise ValueError('Descreva o motivo quando escolher Outro.')
    approved,_=store.baselines(db)
    item=next((r for r in agenda_adherence.history(db,conf,store.actual(db),approved['plan'] if approved else None) if r['id']==key),None)
    if not item: raise ValueError('Compromisso não encontrado na programação auditada.')
    own(item['fleet'])
    before=agenda_adherence.classified(db).get(key)
    after=dict(motivo=kind,detalhe=note,autor=actor,frota=item['fleet'],prazo=item['end'])
    record_event(db,agenda_adherence.CAUSE_ENTITY,key,'Classificou',json.dumps(before,ensure_ascii=False) if before else None,json.dumps(after,ensure_ascii=False))
    return {'ok':True,'cause':kind}
