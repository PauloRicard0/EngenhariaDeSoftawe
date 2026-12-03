"""Shared operational invariants. Pure projections and explicit audited commands.
Existing historical records remain in their original tables; no migration required.
"""
from operational_errors import InvalidTransition
from motor import after_record_time
from os_policy import require_order
import json


def state(record, clock=None, *, routine=False):
    """Separate execution, technical availability, and physical presence.
    Future-dated reform closure retains its live ownership until effective.
    """
    raw=record.get('status','Não iniciada')
    started=(bool(record.get('actual_start')) or (routine and raw=='Em andamento')) and not (clock and record.get('actual_start') and after_record_time(record['actual_start'],clock))
    ended=raw=='Encerrada' and not (clock and record.get('actual_end') and after_record_time(record['actual_end'],clock))
    cancelled=raw=='Cancelada'
    execution='cancelled' if cancelled else 'closed' if ended else 'running' if started and raw in ('Em andamento','Encerrada') else 'waiting'
    blocked=bool(record.get('impediment') or (record.get('block') and record.get('block_scope','total')=='total'))
    paused=bool(record.get('paused'))
    return dict(execution=execution,blocked=blocked,paused=paused,productive=execution=='running' and not blocked and not paused,
                physical=bool(record.get('exit_pending') or (not record.get('removed_from_box') and record.get('physical_start') and
                    (execution=='running' or raw=='Programada' and record.get('entry_confirmed_at')))))


COMMANDS = frozenset(('enter', 'start', 'progress', 'finish', 'swap_crew', 'suspend', 'resume',
                      'reopen', 'cancel_stage', 'exit', 'ready_return', 'register_history', 'correct_history'))


def require_transition(record, action, *, predecessors=(), mode='routine'):
    """State authority for all operational commands, with modality-specific dependencies."""
    action=action.removeprefix('cc_')
    if action not in COMMANDS:
        raise InvalidTransition('Comando operacional inválido.')
    status=record.get('status')
    if action=='enter':
        if status!='Programada' or record.get('entry_confirmed_at'):
            raise InvalidTransition('Selecione uma etapa programada ainda sem entrada física confirmada.')
    elif action=='start':
        if status not in ('Programada','Não iniciada'):
            raise InvalidTransition('Etapa já iniciada, concluída ou cancelada.')
        from operational_dependencies import issues
        if mode!='reform' and issues(mode,predecessors=predecessors):
            raise InvalidTransition('Conclua as etapas anteriores.')
    elif action in ('progress','finish','swap_crew'):
        if status!='Em andamento' or record.get('paused'):
            raise InvalidTransition('Etapa não está em execução. Retome antes de apontar.')
    elif action=='suspend':
        if status!='Em andamento':
            raise InvalidTransition('Selecione uma etapa em andamento para pausar.')
    elif action=='resume':
        if status!='Em andamento' or not record.get('paused'):
            raise InvalidTransition('Etapa não está suspensa.')
    elif action=='reopen' and status!='Encerrada':
        raise InvalidTransition('Selecione uma etapa encerrada.')
    elif action=='cancel_stage':
        if status not in ('Programada','Não iniciada'):
            raise InvalidTransition('Somente etapa ainda não iniciada pode ser cancelada.')
        if record.get('entry_confirmed_at'):
            raise InvalidTransition('Confirme a retirada física antes de cancelar a etapa.')
    elif action=='exit':
        present=not record.get('removed_from_box') and (
            status=='Em andamento' and record.get('paused') or
            status=='Programada' and record.get('entry_confirmed_at'))
        if not record.get('exit_pending') and not present:
            raise InvalidTransition('Confirme a pausa antes de retirar uma etapa em execução; não há saída pendente nesta etapa.')
    elif action=='ready_return' and (status!='Em andamento' or not record.get('paused') or not record.get('removed_from_box')):
        raise InvalidTransition('Selecione uma etapa pausada que aguarda fora do box.')
    elif action=='register_history' and record.get('actual_start'):
        raise InvalidTransition('O registro já existe. Use a correção histórica.')
    elif action=='correct_history' and not record.get('actual_start'):
        raise InvalidTransition('Não há execução histórica para corrigir.')
    return action


def reform_transition(before, after, *, historical=None):
    """Distingue comandos produtivos de edição histórica de datas ou de metadados."""
    from motor import STATES
    previous=before or {'status':STATES[0]}
    old=previous.get('status',STATES[0])
    new=after['status']
    action=None
    if historical:
        action='register_history' if historical=='register' else 'correct_history'
    elif old==STATES[0] and new==STATES[1]:action='start'
    elif old==STATES[0] and new==STATES[2]:
        raise InvalidTransition('Use Registrar histórico para uma atividade já concluída.')
    elif old==STATES[2] and new!=old:
        raise InvalidTransition('Use a correção histórica para reabrir ou desfazer uma conclusão.')
    elif old==STATES[1]:
        if new==STATES[2]:action='finish'
        elif after.get('paused') and not previous.get('paused'):action='suspend'
        elif previous.get('paused') and not after.get('paused') and new==STATES[1]:action='resume'
        elif new==old and after.get('pct')!=previous.get('pct'):action='progress'
    if action:require_transition(previous,action,mode='reform')
    return action


def validate_execution(record, *, waiting='Programada'):
    """Validate the stored state, regardless of which page or command wrote it."""
    from execution_policy import actual_state
    status=record.get('status', waiting)
    if status=='Cancelada':
        if record.get('actual_start') or record.get('actual_end'):
            raise InvalidTransition('Etapa executada não pode ser convertida em cancelada.')
        return
    actual_state(status, record.get('pct',0), record.get('actual_start'), record.get('actual_end'),
                 states=(waiting,'Em andamento','Encerrada'))
    if record.get('paused') and status!='Em andamento':
        raise InvalidTransition('Somente etapa em andamento pode permanecer pausada.')
    if record.get('exit_pending') and status!='Encerrada':
        raise InvalidTransition('A saída pendente deve pertencer a uma etapa encerrada.')


def valid_os(value):
    try:return require_order(value)
    except ValueError:return None


def order_change(prior, proposed, *, started, grants, reason, explicit=False):
    """Normal edits may fill missing OS but never silently replace an executed OS.
    Explicit correction requires approval for a valid previous OS; scoped editors
    may regularize missing historical OS, with a reason in both cases.
    """
    if prior==proposed:return None
    if not started:return None
    old=valid_os(prior)
    if not explicit:
        if old:raise ValueError('O.S. vinculada à execução; use Regularizar / corrigir O.S.')
        return None
    new=require_order(proposed)
    from operational_permissions import require
    if old:require(grants,'order_correct',edit=True)
    elif 'edit' not in grants:raise PermissionError('Regularização de O.S. exige apontamento.')
    if not isinstance(reason,str) or not reason.strip() or len(reason.strip())>500:
        raise ValueError('Informe a justificativa da alteração de O.S. (até 500 caracteres).')
    return dict(previous=prior,current=new,reason=reason.strip())


def record_order_change(db,key,change,actor,stamp):
    from audit import record_event
    change={**change,'actor':actor,'stamp':stamp}
    record_event(db,'Vínculo de O.S.',key,'Corrigiu' if valid_os(change['previous']) else 'Regularizou',
                 json.dumps({'os':change['previous']},ensure_ascii=False),json.dumps(change,ensure_ascii=False))
    return change


def correct_order(db, order, payload, grants, actor, stamp, *, key):
    if 'edit' not in grants:raise PermissionError('Regularização de O.S. exige permissão de apontamento.')
    prior=order.get('os'); new=require_order(payload.get('os'))
    if payload.get('os_before')!=prior:
        from planning import Conflict
        raise Conflict('A O.S. foi alterada. Atualize o registro.')
    started=any(s.get('actual_start') for s in order['stages'])
    if not started:raise ValueError('Use a edição da programação para alterar uma O.S. ainda não executada.')
    change=order_change(prior,new,started=True,grants=grants,reason=payload.get('reason'),explicit=True)
    if change:
        from order_review import verify_impact
        verify_impact(db,order.get('fleet'),prior,new,payload,'routine' if key.startswith('Rotina:') else 'cc')
        # Keep the old identifier of every started stage, including legacy records
        # whose stage-level OS was implicit. Never touch costs or approved plans.
        event=record_order_change(db,key,change,actor,stamp)
        order.setdefault('os_history',[]).append(event)
        for s in order['stages']:
            if s.get('actual_start'):
                s.setdefault('os_history',[]).append({**event,'previous':s.get('os',prior)})
                s['os']=new
        order['os']=new
    return order
