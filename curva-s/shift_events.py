"""Recent workshop changes for the handover, limited to visible fleets."""
import json
from datetime import datetime, timedelta, timezone

from box_release import OFFICE_TZ


def recent(db, observed, allows, box_names):
    start = (observed - timedelta(hours=8)).astimezone(timezone.utc).isoformat(timespec='seconds')
    end = observed.astimezone(timezone.utc).isoformat(timespec='seconds')
    events = []

    def add(fleet, moment, label):
        if allows(fleet):
            local = datetime.fromisoformat(moment).astimezone(OFFICE_TZ)
            events.append(dict(fleet=fleet, time=local.isoformat(timespec='seconds'), label=label))

    for row in db.execute('SELECT fleet,box,stamp FROM location_effective WHERE stamp>? AND stamp<=?', (start, end)):
        box = row['box']
        add(row['fleet'], row['stamp'], 'Entrada em '+box_names.get(box,box) if box else 'Saída do box')
    query = """SELECT entity,record_key,action,stamp,
               CASE WHEN entity='Apontamento' OR (entity='Ordem de manutenção de rotina' AND after_data IS NULL) THEN before_data END AS before_data,
               CASE WHEN entity!='Reserva operacional' THEN after_data END AS after_data FROM audit_event
               WHERE entity IN ('Reserva operacional','Apontamento','Ordem de manutenção de rotina')
               AND stamp>? AND stamp<=? ORDER BY id"""
    for row in db.execute(query, (start, end)):
        if row['entity'] == 'Reserva operacional':
            add(row['record_key'], row['stamp'], row['action']+' reserva operacional')
        elif row['entity'] == 'Apontamento':
            before = json.loads(row['before_data'] or 'null') or {}
            after = json.loads(row['after_data'] or 'null') or {}
            if before.get('block') == after.get('block'):
                continue
            task = db.execute('SELECT fleet FROM activity WHERE id=?', (row['record_key'],)).fetchone()
            if task:
                fleet = task['fleet']
                add(fleet, row['stamp'], 'Impedimento · '+after['block'] if after.get('block') else 'Impedimento encerrado')
        else:
            order = json.loads(row['after_data'] or row['before_data'] or 'null') or {}
            if order.get('fleet'):
                add(order['fleet'],row['stamp'],row['action']+' ordem de rotina')
    return sorted(events, key=lambda event:event['time'], reverse=True)
