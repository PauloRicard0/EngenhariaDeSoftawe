"""Small opt-in delegations; existing broad grants keep their established rights.

Grant checks never replace account scope, screen access, record versions or the
technical validations owned by the command. No account is promoted on read.
"""
LABELS = {
    'entry_approve': 'Autorizar entrada excepcional',
    'technical_approve': 'Autorizar exceções técnicas',
    'order_correct': 'Corrigir O.S. executada',
    'history_review': 'Revisar conflitos de histórico',
    'attendance_manage': 'Gerir atendimento e reservas',
}

LEGACY = {
    'entry_approve': 'approve',
    'technical_approve': 'approve',
    'order_correct': 'approve',
    'history_review': 'approve',
    'attendance_manage': 'plan',
}

PARENT_LABELS = {
    'approve': 'Aprovar planejamento (permissão ampla legada)',
    'plan': 'Planejar e programar (permissão ampla legada)',
}


def describe(grants, *, role=None, pages=None, scopes=None, device_readonly=False):
    """Explain effective grants without changing account permissions on read.

    UI checkboxes show explicit delegation. This projection separately explains
    legacy inheritance; unchecking a dedicated box is not a legacy-right revoke.
    Record scope and command-specific constraints still run on every write.
    """
    from access import WORK_PAGES
    grants = set(grants or [])
    read_only = bool(device_readonly or role == 'tv')
    screen_access = pages is None or bool(set(pages).intersection(WORK_PAGES))
    result = []
    for operation, label in LABELS.items():
        parent = LEGACY.get(operation)
        explicit = operation in grants
        inherited = parent in grants
        granted = explicit or inherited
        prerequisites = []
        if read_only:
            prerequisites.append('Perfil ou dispositivo somente leitura.')
        if not screen_access:
            prerequisites.append('Sem acesso às telas de operação.')
        if 'edit' not in grants and operation != 'attendance_manage':
            prerequisites.append('Requer Registrar apontamentos e posições.')
        if not granted:
            explanation = 'Desativada. Nenhuma delegação específica ou permissão ampla concede esta operação.'
        elif inherited:
            explanation = ('Também concedida por '+PARENT_LABELS[parent]+'. Desmarcar apenas esta autorização específica '
                           'mantém o direito herdado. Revise a permissão ampla e as delegações que deseja preservar.')
        else:
            explanation = 'Concedida explicitamente a este usuário.'
        if operation == 'attendance_manage' and granted and 'edit' not in grants:
            explanation += ' Permite retirar reservas; suspender atendimento também exige Registrar apontamentos e posições.'
        result.append(dict(operation=operation, label=label, explicit=explicit, inherited=inherited,
                           inherited_from=parent if inherited else None,
                           inherited_label=PARENT_LABELS.get(parent) if inherited else None,
                           granted=granted, available=bool(granted and not prerequisites),
                           source='explicit_and_inherited' if explicit and inherited else 'explicit' if explicit else 'inherited' if inherited else 'none',
                           prerequisites=prerequisites, explanation=explanation,
                           scope_restricted=bool(scopes), record_scope_enforced=True,
                           edit_required_for_execution=True,
                           actions=(dict(withdraw_reservation=bool(granted and not read_only and screen_access),
                                         suspend_attendance=bool(granted and 'edit' in grants and not read_only and screen_access))
                                    if operation == 'attendance_manage' else {})))
    return result


def allows(grants, operation):
    return operation in grants or LEGACY.get(operation) in grants


def require(grants, operation, *, edit=False):
    if edit and 'edit' not in grants:
        raise PermissionError('A operação exige Registrar apontamentos e posições.')
    if not allows(grants, operation):
        raise PermissionError('Esta operação exige a autorização “'+LABELS[operation]+'”. Solicite ao Administrador a liberação para seu usuário; o escopo de frotas e o acesso à tela continuam obrigatórios.')


def validate(role, grants):
    dedicated = set(LABELS).intersection(grants)
    if not dedicated:
        return
    if role not in ('administrador', 'gestor'):
        raise ValueError('Autorizações operacionais específicas estão disponíveis para Administrador e Gestor.')
    if 'edit' not in grants:
        raise ValueError('Para conceder autorizações operacionais, habilite também Registrar apontamentos e posições.')
