"""Confirmações pequenas e atômicas para reenvio de comandos versionados."""
import hashlib
import json

SCHEMA = """
CREATE TABLE IF NOT EXISTS operational_receipt(
 actor TEXT NOT NULL, digest TEXT NOT NULL, fleet TEXT, mode TEXT NOT NULL,
 permission TEXT NOT NULL, PRIMARY KEY(actor,digest));
"""
ACTUAL_SCHEMA = """
CREATE TABLE IF NOT EXISTS actual_receipt (
 actor TEXT NOT NULL, activity TEXT NOT NULL, request_id TEXT NOT NULL,
 result TEXT NOT NULL, PRIMARY KEY(actor,activity,request_id));
"""


def actual_result(db, actor, activity, request_id):
    row=db.execute('SELECT result FROM actual_receipt WHERE actor=? AND activity=? AND request_id=?',
                   (actor,activity,request_id)).fetchone()
    return json.loads(row['result']) if row else None


def remember_actual(db, actor, activity, request_id, result):
    db.execute('INSERT INTO actual_receipt VALUES(?,?,?,?)',
               (actor,activity,request_id,json.dumps(result,ensure_ascii=False,separators=(',',':'))))

# Somente comandos cujo resultado de sucesso é seguido por releitura na interface.
ROUTINE = {'enter','start','progress','finish','exit','suspend','resume','ready_return','reopen','edit_details','swap_crew'}
CC = {'cc_start','cc_progress','cc_finish','cc_suspend','cc_resume','cc_swap_crew'}
AGENDA = {'agenda_suspend','agenda_resume','agenda_reactivate','agenda_withdraw','agenda_priority'}


def inspect(store, db, payload, actor, grants, limits):
    action=payload.get('action')
    if payload.get('replay_if_committed') is not True or action not in ROUTINE|CC|AGENDA:
        return None,False
    if payload.get('database_id')!=store.identity(db):
        raise ValueError('Base mudou. Atualize a página.')
    if type(payload.get('revision' if action in AGENDA else 'version')) is not int:
        raise ValueError('Informe a revisão do registro.')
    data=json.dumps(payload,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
    digest=hashlib.sha256(data).hexdigest()
    prior=db.execute('SELECT * FROM operational_receipt WHERE actor=? AND digest=?',(actor,digest)).fetchone()
    if prior:
        from operational_permissions import allows
        permitted=prior['permission'] in grants
        if action in ('agenda_resume','agenda_reactivate'):permitted='edit' in grants
        if action in ('agenda_suspend','agenda_withdraw'):
            permitted=allows(grants,'attendance_manage') and (action!='agenda_suspend' or 'edit' in grants)
        if not permitted or (limits and (not prior['fleet'] or not limits.allows(prior['fleet']))):
            raise PermissionError('Comando indisponível no escopo atual.')
        return None,True
    if action in ROUTINE:
        row=db.execute('SELECT fleet FROM routine_order WHERE id=?',(payload.get('id'),)).fetchone()
        fleet=row['fleet'] if row else None
    else:
        fleet=payload.get('fleet') if action in AGENDA else None
    permission='plan' if action=='agenda_priority' else 'attendance_manage' if action=='agenda_withdraw' else 'edit'
    return (actor,digest,fleet,'cc' if action in CC else 'agenda' if action in AGENDA else 'routine',permission),False


def remember(db, record):
    if record:
        db.execute('INSERT INTO operational_receipt VALUES(?,?,?,?,?)',record)
