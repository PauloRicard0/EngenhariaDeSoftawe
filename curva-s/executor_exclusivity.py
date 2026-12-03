"""Operational exclusivity of active executor assignments (not a historical time audit)."""


def busy_roster(record, planned=(), clock=None):
    from operational_integrity import state
    if not state(record, clock)['productive']:
        return set()
    # Explicit empty roster means all executors were released; do not fall back.
    return set(record.get('people', planned)) | {e['person'] for e in record.get('executor_sessions',[]) if not e.get('end')}


def conflicts(key, record, reports, planned, clock=None):
    chosen=busy_roster(record,planned.get(key,{}).get('people',[]),clock)
    if not chosen:
        return []
    return [(other, sorted(chosen & busy_roster(old,planned.get(other,{}).get('people',[]),clock)))
            for other,old in sorted(reports.items()) if other!=key and chosen & busy_roster(old,planned.get(other,{}).get('people',[]),clock)]


def validate(key, record, reports, planned, clock=None, names=None):
    found=conflicts(key,record,reports,planned,clock)
    if found:
        labels=names or {}
        details='; '.join(', '.join(labels.get(p,p) for p in people)+' — '+other for other,people in found)
        raise ValueError('Executante já ocupado em outra atividade: '+details+'. Pause/conclua a atividade anterior, registre impedimento total ou retire o técnico da lista antes de transferir ou retomar.')
