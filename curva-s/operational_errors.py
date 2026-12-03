"""Código de bloqueio independente da tradução. Detalhes internos seguem o escopo."""
class OperationalBlock(ValueError):
    code = 'OPERATION_BLOCKED'
    public_message = 'Confira a situação da atividade antes de confirmar.'


class CrewBusy(OperationalBlock):
    code = 'CREW_BUSY'
    public_message = 'Executante ocupado ou reservado. Selecione outro executante habilitado ou revise o horário.'


class BoxFull(OperationalBlock):
    code = 'BOX_CAPACITY'
    public_message = 'O box está ocupado. Confira a saída física ou selecione um box com vaga.'


class OrderRequired(OperationalBlock):
    code = 'ORDER_REQUIRED'
    public_message = 'Informe uma O.S. válida antes de apontar a atividade.'


class InvalidTransition(OperationalBlock):
    code = 'INVALID_TRANSITION'

    @property
    def public_message(self):
        return str(self)


class TeamCapacity(OperationalBlock):
    code='TEAM_CAPACITY'
    public_message='Capacidade simultânea da equipe ou da classe atingida. Revise a equipe ou a janela.'


class CrewQualification(OperationalBlock):
    code = 'CREW_QUALIFICATION'
    public_message = 'Confira o tamanho da equipe, a especialidade e a classe atendida. Selecione uma equipe habilitada.'


class WorkingWindow(OperationalBlock):
    code = 'WORKING_WINDOW'
    public_message = 'Confira os turnos, as folgas e a janela da atividade. Escolha um horário disponível para toda a equipe.'


class PhysicalDecision(OperationalBlock):
    code = 'PHYSICAL_CONFIRMATION'
    public_message = 'Confira onde a frota se encontra e confirme a entrada, a permanência ou a saída correspondente.'


class ImpedimentPending(OperationalBlock):
    code = 'IMPEDIMENT_PENDING'
    public_message = 'Confira o impedimento da etapa e confirme a resolução antes de prosseguir.'


class DependencyPending(OperationalBlock):
    code = 'DEPENDENCY_PENDING'
    public_message = 'Confira a sequência e a liberação da etapa anterior antes de prosseguir.'


class BoxCompatibility(OperationalBlock):
    code = 'BOX_COMPATIBILITY'
    public_message = 'Selecione um box vigente que atenda à classe e à especialidade durante toda a reserva.'


class EntryNotReady(OperationalBlock):
    code = 'ENTRY_NOT_READY'
    public_message = 'Confira a liberação da etapa, a vaga no box e a equipe disponível antes de confirmar a entrada.'


class AttendanceSuspended(OperationalBlock):
    code = 'ATTENDANCE_SUSPENDED'
    public_message = 'O atendimento está suspenso. Confirme a reativação do atendimento; isso não exige reprogramação nem altera o plano aprovado.'
