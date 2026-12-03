"""Evolução física a partir dos apontamentos auditados."""
from datetime import datetime, timedelta, timezone

OFFICE_TIMEZONE=timezone(timedelta(hours=-3))


def local_stamp(value):
    stamp=datetime.fromisoformat(value)
    if stamp.tzinfo:
        stamp=stamp.astimezone(OFFICE_TIMEZONE).replace(tzinfo=None)
    return stamp.isoformat(timespec='seconds')


def progress_points(history, latest):
    """Retorna os percentuais observados em ordem, incluindo antigos registros sem histórico."""
    points=[]
    previous=0
    for recorded_at,record in history or [(latest.get('stamp'),latest)]:
        percent=record.get('pct',0) or 0
        started=record.get('actual_start') or ''
        finished=record.get('actual_end') or ''
        observed=local_stamp(recorded_at) if recorded_at else started
        if percent==previous:
            # Mesmo percentual com data corrigida: o avanço já lançado passa para a data certa em vez de ficar na antiga.
            if points and percent:
                corrected=finished if finished else max(observed,started)
                floor=points[-2][0] if len(points)>1 else ''
                if floor<=corrected<points[-1][0]:
                    points[-1]=(corrected,percent)
            continue
        day=finished if finished and (not points or finished[:10]>=points[-1][0][:10]) else max(observed,started,finished)
        if points:
            day=max(day,points[-1][0])
        if day:
            points.append((day,percent))
            previous=percent
    return points
