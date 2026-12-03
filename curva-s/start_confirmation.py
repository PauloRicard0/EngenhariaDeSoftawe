"""Explicit confirmation of the real crew on the first actual start.
The approved allocation is an audit reference, never overwritten here.
"""
from motor import staffing_coverage, staffing_resources


def confirm(record, previous, payload, task, planned, reserved, config, actor, clock):
    previous = previous or {}
    if previous.get('actual_start'):
        if previous.get('start_confirmation'):
            record['start_confirmation'] = previous['start_confirmation']
        return
    if not record.get('actual_start'):
        return
    if payload.get('start_roster_confirmed') is not True or 'people' not in payload:
        raise ValueError('Confirme os executantes reais da etapa antes de registrar o início.')
    chosen = record.get('people', [])
    required = max(1, int(task.get('crew', 1)))
    if len(set(chosen)) < required:
        raise ValueError(f'Confirme pelo menos {required} executante(s) para iniciar esta etapa.')
    resources = staffing_resources(config['resources'])
    coverage = staffing_coverage([task], resources).get(task['id'], {})
    eligible = set().union(*coverage.values()) if coverage else set()
    if not set(chosen) <= eligible:
        raise ValueError('Há executante(s) sem habilitação para esta etapa: '+', '.join(sorted(set(chosen)-eligible))+'. Revise a equipe real.')
    record['start_confirmation'] = dict(by=actor, at=clock, actual_start=record['actual_start'],
                                       planned=list(planned), reserved=list(reserved), people=list(chosen))
