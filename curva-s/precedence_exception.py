"""Audited exceptions bound to one execution and an exact technical revision.

Scheduling dates never invalidate a technical decision. New authorizations have
an explicit validity to begin execution; once consumed, they remain evidence for
that execution. Legacy grants retain their rights and are identified as unbounded.
"""
import hashlib
import json
from datetime import timedelta
from freshness import office_naive
from motor import dependency_rule, restriction_in_execution, STATES


def technical_revision(task):
    # Every caller supplies the activity id and dependency rules. Optional
    # presentation/catalogue fields differ between a planned row and the task;
    # they must not cancel an unchanged authorization. Physical/resource guards
    # continue to enforce class, box and crew independently of this waiver.
    scope = dict(activity_id=task.get('id'))
    scope['dependencies'] = {dep:list(dependency_rule(task, dep)) for dep in sorted(task.get('deps', []))}
    return hashlib.sha256(json.dumps(scope, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def describe(task, record, moment):
    grant = record.get('precedence_exception') or {}
    state = grant.get('state', 'none')
    result = dict(state=state, active=False, expires_at=grant.get('expires_at'),
                  legacy=bool(grant and not grant.get('scope_version')),
                  baseline_id=grant.get('baseline_id'), reason='', scope='Esta etapa e suas regras técnicas.')
    if state != 'authorized':
        result['reason'] = 'Autorização revogada.' if state == 'revoked' else 'Sem autorização excepcional ativa.'
        return result
    if not moment or len(str(moment)) < 16:
        result.update(state='invalid_time', reason='Informe data e hora para avaliar a autorização.')
        return result
    try:
        selected = office_naive(moment)
        authorized = office_naive(grant.get('at', ''))
        expires = office_naive(grant['expires_at']) if grant.get('expires_at') else None
        consumed = office_naive(grant['used_at']) if grant.get('used_at') else None
    except (TypeError, ValueError):
        result.update(state='invalid_time', reason='A autorização contém data inválida; solicite revisão.')
        return result
    if selected < authorized:
        result.update(state='not_yet_valid', reason='A data informada antecede a autorização.')
        return result
    scope = grant.get('execution_scope') or {}
    if grant.get('scope_version') and (scope.get('activity_id') != task.get('id') or
                                      scope.get('technical_revision') != technical_revision(task)):
        result.update(state='scope_changed', reason='O escopo ou as regras técnicas mudaram. Avalie uma nova autorização.')
        return result
    attendance = scope.get('attendance_id')
    if attendance and record.get('attendance_id') != attendance:
        result.update(state='scope_changed', reason='A autorização pertence a outro atendimento.')
        return result
    if consumed and record.get('actual_start') and office_naive(record['actual_start']) != consumed:
        result.update(state='execution_changed', reason='O início real foi alterado após o uso da autorização. Revise o registro técnico.')
        return result
    # The expiry controls the beginning, not the continuation, of this execution.
    check = consumed or selected
    if expires and check > expires:
        result.update(state='expired', reason='Prazo para iniciar expirado. Registre uma nova avaliação técnica.')
        return result
    if consumed:
        result.update(state='used', active=True, reason='Utilizada nesta execução; preservada como evidência histórica.')
    elif result['legacy']:
        result.update(state='legacy_authorized', active=True,
                      reason='Autorização legada sem validade ou revisão de escopo registrada. Os direitos existentes foram preservados; revise antes de reutilizar.')
    else:
        result.update(active=True, reason='Válida para iniciar até a data informada, enquanto as regras técnicas permanecerem iguais.')
    return result


def applicable(task, record, moment):
    grant = record.get('precedence_exception') or {}
    if not describe(task, record, moment)['active']:
        return {}
    return {dep:rule for dep,rule in grant.get('dependencies', {}).items()
            if dep not in grant.get('protected', []) and dep in task.get('deps', []) and list(dependency_rule(task, dep)) == rule}


def waived(task, dep, record, moment):
    return dep in applicable(task, record, moment)


def change(task, actual, record, action, reason, actor, clock, selected=None, *, expires_at=None,
           baseline_id=None, attendance_id=None):
    if record.get('actual_start') or record.get('status', STATES[0]) != STATES[0] or (record.get('precedence_exception') or {}).get('used_at'):
        raise ValueError('A autorização só pode ser registrada ou revogada antes do início real.')
    previous = record.get('precedence_exception') or {}
    active = describe(task, record, clock)['active']
    if action == 'revoke':
        if previous.get('state') != 'authorized':
            raise ValueError('Não há liberação excepcional ativa.')
        return {**previous, 'state':'revoked', 'revoked_at':clock, 'revoked_by':actor}
    protected = set(previous.get('protected', []))
    if selected is not None and (not isinstance(selected, list) or not selected or any(not isinstance(d, str) or d not in task.get('deps', []) for d in selected)):
        raise ValueError('Selecione predecessoras válidas desta atividade.')
    if action in ('protect', 'unprotect'):
        if active:
            raise ValueError('Revogue a liberação ativa antes de classificar a dependência.')
        if not selected or not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 500:
            raise ValueError('Selecione a dependência e justifique a classificação.')
        protected = protected.union(selected) if action == 'protect' else protected.difference(selected)
        return {**previous, 'state':'classified', 'protected':sorted(protected), 'at':clock, 'author':actor, 'reason':reason.strip()}
    if action not in ('authorize', 'independent'):
        raise ValueError('Operação de liberação inválida.')
    if active:
        raise ValueError('Já existe uma autorização. Revogue antes de registrar outra.')
    if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 500:
        raise ValueError('Informe a justificativa da liberação (até 500 caracteres).')
    if action == 'independent' and not selected:
        raise ValueError('Selecione a dependência tecnicamente independente.')
    if selected and protected.intersection(selected):
        raise ValueError('Dependência obrigatória protegida: não pode ser antecipada.')
    deps = {dep:list(dependency_rule(task, dep)) for dep in task.get('deps', [])
            if dep not in protected and (selected is None or dep in selected) and (action == 'independent' or restriction_in_execution(task, dep, actual.get(dep, {}), clock, clock))}
    if not deps:
        raise ValueError('Não há predecessora bloqueando esta atividade agora.')
    current = office_naive(clock)
    try:
        expires = office_naive(expires_at) if expires_at else current + timedelta(hours=24)
    except (TypeError, ValueError):
        raise ValueError('Informe data e hora válidas para a autorização.') from None
    if not current < expires <= current + timedelta(days=7):
        raise ValueError('A validade deve ser futura e limitada a sete dias. O padrão é 24 horas.')
    scope = dict(activity_id=task.get('id'), fleet=task.get('fleet'), technical_revision=technical_revision(task))
    if attendance_id:
        scope['attendance_id'] = attendance_id
    result = dict(state='authorized', at=clock, author=actor, reason=reason.strip(), dependencies=deps,
                  protected=sorted(protected), mode='independent' if action=='independent' else 'flexible',
                  scope_version=1, execution_scope=scope, expires_at=expires.isoformat(timespec='minutes'),
                  baseline_id=baseline_id, validity_basis='start_execution')
    if previous:
        result['supersedes_at'] = previous.get('at')
        result['supersedes_state'] = describe(task, record, clock)['state']
    return result


def blockers(task, reports, start, clock):
    from operational_dependencies import issues
    found=issues('reform',task=task,reports=reports,record=reports.get(task.get('id'),{}),moment=start,clock=clock)
    return {dep:reason for dep,(reason,waived) in found.items() if not waived}
