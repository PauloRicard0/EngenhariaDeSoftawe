"""Rules shared by live reform entry and actual execution.

The weekly programme is a forecast. It neither reserves physical occupancy nor
owns an idle person. Explicit attendance suspension, physical facts, technical
dependencies and live resources are independent checks.
"""
from operational_errors import AttendanceSuspended


def attendance_suspended(config, fleet, key=None):
    state = config.get('operational_agenda', {}).get('withdrawn', {}).get(fleet, {})
    return bool(state.get('kind') == 'suspended' and
                (state.get('full') or key is None or key in state.get('ids', [])))


def require_attendance(config, fleet, key=None):
    if attendance_suspended(config, fleet, key):
        raise AttendanceSuspended(AttendanceSuspended.public_message)


def schedule_advisory(config, fleet, key, clock, *, box=None):
    """Informational discrepancy only; no side effect and no authorization."""
    state = config.get('operational_agenda', {})
    deferred = state.get('withdrawn', {}).get(fleet, {})
    if deferred and (deferred.get('full') or key in deferred.get('ids', [])):
        if deferred.get('kind') == 'suspended':
            return 'Atendimento suspenso; confirme a reativação para voltar à operação.'
        return 'Reserva retirada da programação. A execução real continua disponível, sem recriar a reserva.'
    booking = state.get('entries', {}).get(fleet, {})
    if booking.get('unresolved'):
        return 'A previsão tem pendência de recursos. A entrada e a execução revalidam os recursos reais agora.'
    row = next((r for r in booking.get('rows', []) if r['id'] == key), None)
    if not row:
        return 'Sem reserva semanal para esta etapa. A operação é permitida pelos recursos reais e preserva o plano aprovado.'
    if box and row.get('box') and row['box'] != box:
        return 'Box real diferente da previsão. O box confirmado deve ser compatível; a reserva e a baseline permanecem preservadas.'
    if row.get('start', '')[:16] > clock:
        return 'Execução antecipada em relação à reserva semanal. A data real será registrada sem alterar a previsão.'
    if row.get('end') and row['end'][:16] <= clock:
        return 'A janela prevista terminou. A continuidade depende da presença, da equipe e das dependências reais.'
    return ''


def target_box(config, task, row, position=None, record=None, *, requested=None):
    """Prefer a confirmed compatible presence over a merely forecast box.

    Discard an outdated forecast and suggest a unique compatible alternative
    within the stage's current technical requirements.
    """
    from datetime import datetime
    from box_release import OFFICE_TZ
    from motor import box_handles, resource_on
    present = (position or {}).get('box')
    compatible = {b['id']: b for b in config['resources']['boxes']
                  if task.get('resource') and box_handles(b, task)}
    if requested:
        from operational_errors import BoxCompatibility, PhysicalDecision
        if not isinstance(requested,str):raise BoxCompatibility('Selecione um box cadastrado e compatível com a etapa.')
        if present and present!=requested:raise PhysicalDecision('A frota está em outro box. Confirme a saída antes de selecionar a nova entrada.')
        if requested not in compatible:
            raise BoxCompatibility('O box escolhido não atende ao recurso, à classe ou ao vínculo obrigatório da etapa.')
        return requested
    if present in compatible:
        return present
    if not compatible:
        return None
    day = datetime.now(OFFICE_TZ).date().isoformat()
    available = [key for key, box in compatible.items() if resource_on(box, day)]
    for candidate in ((record or {}).get('execution_box'), row.get('box')):
        if candidate in available:
            return candidate
    return available[0] if len(available) == 1 else None


def entry_code(reason):
    text = (reason or '').lower()
    if not text:return ''
    if 'atendimento está suspenso' in text:return 'ATTENDANCE_SUSPENDED'
    if 'predecessor' in text or 'dependência' in text:return 'DEPENDENCY_PENDING'
    if 'impedimento' in text:return 'IMPEDIMENT_PENDING'
    if 'vaga' in text:return 'BOX_CAPACITY'
    if 'expediente' in text or 'jornada' in text or 'escala' in text:return 'WORKING_WINDOW'
    if 'habilitad' in text or 'incompleta' in text or 'cadastro' in text:return 'CREW_QUALIFICATION'
    if 'executante' in text or 'equipe' in text:return 'CREW_BUSY'
    if 'box' in text or 'recurso' in text:return 'BOX_COMPATIBILITY'
    return 'ENTRY_NOT_READY'
