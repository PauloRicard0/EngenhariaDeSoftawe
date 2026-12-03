"""Serviços em centro de custo: trabalho da oficina que não é em equipamento (predial, fabricação, apoio à indústria…).

Não entram em box, admissão, posição física nem na reforma. Ocupam só executantes: por isso participam das mesmas
reservas de pessoas da rotina e do planejamento (reservations), e a ocupação aparece na programação semanal.
Todas as escritas acontecem dentro de Store.db(write=True).
"""
from operational_errors import CrewBusy, CrewQualification, DependencyPending, ImpedimentPending, WorkingWindow
import json
import re
from uuid import UUID, uuid4

import motor
import routine_maintenance as routine
from box_release import OFFICE_TZ
import execution_fields
import operational_calendar
import operational_dependencies

SCHEMA = '''
CREATE TABLE IF NOT EXISTS cost_center (
 code TEXT PRIMARY KEY, name TEXT NOT NULL, area TEXT NOT NULL DEFAULT '', archived INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS cc_service (
 id TEXT PRIMARY KEY, cost_center TEXT NOT NULL, version INTEGER NOT NULL, data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS cc_service_center ON cc_service(cost_center);
'''
CODE = re.compile(r'^[0-9A-Za-z][0-9A-Za-z.\-/ ]{0,29}$')
OPEN = ('Programada', 'Em andamento')
TYPE = 'Centro de custo'


AUDIT = (('cc_service', 'Serviço em centro de custo', 'NEW.id', '{row}.data'),
         ('cost_center', 'Centro de custo', 'NEW.code',
          "json_object('codigo',{row}.code,'nome',{row}.name,'area',{row}.area,'arquivado',{row}.archived)"))


def ensure(db):
    db.executescript(SCHEMA)
    # Histórico na mesma transação, como as ordens de rotina (audit.TABLES).
    for table, entity, key, payload in AUDIT:
        for event, action, before, after in (('INSERT', 'Criou', 'NULL', payload.format(row='NEW')),
                                             ('UPDATE', 'Alterou', payload.format(row='OLD'), payload.format(row='NEW'))):
            db.execute(f"""CREATE TRIGGER IF NOT EXISTS audit_{table}_{event.lower()} AFTER {event} ON {table}
BEGIN INSERT INTO audit_event(operation,actor,stamp,entity,record_key,action,before_data,after_data)
VALUES(audit_operation(),audit_actor(),audit_stamp(),'{entity}',{key},'{action}',{before},{after}); END""")


# ---------------------------------------------------------------- catálogo
def centers(db, include_archived=True):
    rows = db.execute('SELECT code,name,area,archived FROM cost_center ORDER BY code').fetchall()
    return [dict(code=r[0], name=r[1], area=r[2], archived=bool(r[3])) for r in rows if include_archived or not r[3]]


def _code(value):
    code = re.sub(r'\s+', ' ', str(value or '')).strip()
    if not CODE.match(code):
        raise ValueError('Código do centro de custo: até 30 letras, números, ponto, hífen ou barra.')
    return code


def _name(value, label='Nome', limit=120, required=True):
    import standards
    text = re.sub(r'\s+', ' ', str(value or '')).strip()
    if required and not text:
        raise ValueError(f'{label} do centro de custo é obrigatório.')
    if len(text) > limit:
        raise ValueError(f'{label} admite até {limit} caracteres.')
    return standards.display_name(standards.accentuate(text)) if text else ''


def save_center(db, payload):
    """Cria/edita um centro de custo, arquiva/reativa, ou importa várias linhas "código;nome;área"."""
    action = payload.get('action')
    if action == 'cc_center_import':
        raw = str(payload.get('text') or '')
        lines = [x for x in raw.splitlines() if x.strip()]
        if not 1 <= len(lines) <= 500:
            raise ValueError('Cole de 1 a 500 linhas no formato código;nome;área.')
        done = 0
        for number, line in enumerate(lines, 1):
            parts = [p.strip() for p in re.split(r'[;\t]', line)]
            if number == 1 and parts[0].casefold() in ('código', 'codigo', 'cc', 'centro de custo'):
                continue
            try:
                _upsert(db, _code(parts[0]), _name(parts[1] if len(parts) > 1 else ''), _name(parts[2] if len(parts) > 2 else '', 'Área', 80, False))
            except ValueError as exc:
                raise ValueError(f'Linha {number}: {exc}') from None
            done += 1
        return {'ok': True, 'imported': done, 'cost_centers': centers(db)}
    code = _code(payload.get('code'))
    if action == 'cc_center_archive':
        if not db.execute('SELECT 1 FROM cost_center WHERE code=?', (code,)).fetchone():
            raise ValueError('Centro de custo não encontrado.')
        archive = payload.get('archived') is True
        if archive and any(s['status'] in OPEN for o in services(db) if o['cost_center'] == code for s in o['stages']):
            raise ValueError('Há serviços programados ou em andamento neste centro de custo. Conclua ou cancele antes de arquivar.')
        db.execute('UPDATE cost_center SET archived=? WHERE code=?', (int(archive), code))
        return {'ok': True, 'cost_centers': centers(db)}
    _upsert(db, code, _name(payload.get('name')), _name(payload.get('area'), 'Área', 80, False))
    return {'ok': True, 'cost_centers': centers(db)}


def _upsert(db, code, name, area):
    db.execute('INSERT INTO cost_center(code,name,area,archived) VALUES(?,?,?,0) '
               'ON CONFLICT(code) DO UPDATE SET name=excluded.name,area=excluded.area', (code, name, area))


# ---------------------------------------------------------------- serviços
def services(db):
    return [json.loads(r[0]) for r in db.execute('SELECT data FROM cc_service ORDER BY rowid')]


def label(db, code):
    row = db.execute('SELECT name FROM cost_center WHERE code=?', (code,)).fetchone()
    return f'CC {code}' + (f' · {row[0]}' if row else '')


def reservations(db, skip=None, include_future=True):
    """Janelas de executantes ocupadas por serviços de centro de custo, no formato de routine.reservations."""
    try:
        rows = services(db)
    except Exception:            # bases antigas antes do ensure (leitura somente)
        return []
    found = []
    for o in rows:
        if o['id'] == skip:
            continue
        for s in o['stages']:
            if s['status'] not in OPEN or s.get('paused') or s.get('impediment') or (not include_future and s['status'] == 'Programada'):
                continue
            for w in s.get('planned_slots') or []:
                found.append((routine.local(w['start']), routine.local(w['end']), 'CC ' + o['cost_center'], None, set(s['people'])))
    return found


def active_assignments(db):
    from operational_integrity import state
    return [(o['cost_center'], s) for o in services(db) for s in o['stages']
            if state(s,routine=True)['productive']]


def require_people_free(db, people):
    chosen = set(people)
    for code, stage in active_assignments(db):
        overlap = chosen.intersection(stage['people'])
        if overlap:
            raise CrewBusy(f"Executante {', '.join(sorted(overlap))} em atividade no CC {code}.")


def qualified(config, sector):
    """Executantes habilitados na especialidade, de qualquer equipe (centro de custo não tem classe nem box)."""
    res = config['resources']
    wanted = motor.specialty_name(sector)
    teams = {t['id']: {motor.specialty_name(x) for x in t.get('skills') or ()} for t in res['teams']}
    people = []
    for p in res['people']:
        own = {motor.specialty_name(x) for x in p.get('skills') or ()}
        if (wanted in own) if own else (wanted in teams.get(p['team'], ())):
            people.append(p['id'])
    return sorted(people)


def eligible(config, sector):
    ids = qualified(config, routine.text(sector, 'especialidade', 200))
    return dict(people=ids, reason='' if ids else 'Nenhum executante habilitado nesta especialidade.')


def _check_stage(db, config, plan, s, ident, observed, own_windows):
    res = config['resources']
    windows = routine.stage_slots(motor.crew_calendar(config,s.get('people')),s)
    chosen = set(s['people'])
    allowed = set(qualified(config, s['sector']))
    if not chosen <= allowed:
        raise CrewQualification('Selecione executantes habilitados na especialidade.')
    for p in chosen:
        for first,last in windows:
            if not routine.crew_covers_slots(config,[p],[(first,last)]):
                raise WorkingWindow(f'Executante {_person(config, p)} de folga ou ausente em {first:%d/%m}. Marque o dia como sem execução ou troque o executante.')
    a, b = routine.local(s['start']), routine.local(s['end'])
    seg = [*routine.reserve_segments(plan, a, b, None),
           *routine.reservations(routine.effective_orders(db, config, observed, reform_plan=plan)),
           *reservations(db, ident), *own_windows]
    seg = [r for r in seg if routine.overlaps(a, b, r[0], r[1])]
    for x, y, fleet, _, crew in seg:
        clash = chosen & crew
        if clash and any(routine.overlaps(u, v, x, y) for u, v in windows):
            names = ', '.join(_person(config, p) for p in sorted(clash))
            where = fleet if str(fleet).startswith('CC ') else f'frota {fleet}'
            raise CrewBusy(f'Conflito de agenda: {names} reservado(s) para {where} de {x:%d/%m %H:%M} a {y:%d/%m %H:%M}.')
    from operational_policy import require_interval_capacity
    proposed=[(u,v,'',None,chosen) for u,v in windows]
    require_interval_capacity(res,proposed,seg,{},None)
    return windows


def _person(config, pid):
    return next((p.get('name') or p['id'] for p in config['resources']['people'] if p['id'] == pid), pid)


def save(store, db, payload, actor, grants, observed, restricted=False):
    action = payload.get('action')
    if restricted:
        raise PermissionError('Serviços em centro de custo exigem acesso sem restrição de frotas.')
    if action in ('cc_center_save', 'cc_center_archive', 'cc_center_import'):
        if 'plan' not in grants:
            raise PermissionError('Cadastrar centros de custo exige permissão de planejar.')
        return save_center(db, payload)
    config, _ = store.config(db)
    try:
        ident = str(UUID(str(payload.get('id') or '')))
    except ValueError:
        raise ValueError('Identificador inválido.') from None
    if payload.get('database_id') != store.identity(db):
        raise ValueError('Base mudou. Atualize a página.')
    row = db.execute('SELECT data FROM cc_service WHERE id=?', (ident,)).fetchone()
    old = json.loads(row[0]) if row else None
    from copy import deepcopy
    previous_order=deepcopy(old)
    original_os=old.get('os') if old else None
    any_started=bool(old and any(s.get('actual_start') for s in old['stages']))
    if type(payload.get('version')) is not int or payload['version'] != (old['version'] if old else 0):
        from planning import Conflict
        raise Conflict('Serviço alterado por outro usuário. Atualize a página.')
    plan = routine.reservation_plan(store, db, observed)
    clock = observed.astimezone(OFFICE_TZ).replace(tzinfo=None).isoformat(timespec='minutes')
    if action == 'cc_save':
        if 'plan' not in grants:
            raise PermissionError('Programação exige permissão de planejar.')
        code = _code(payload.get('cost_center'))
        center = db.execute('SELECT archived FROM cost_center WHERE code=?', (code,)).fetchone()
        if not center or center[0]:
            raise ValueError('Centro de custo não cadastrado ou arquivado.')
        if old and old['cost_center'] != code:
            raise ValueError('O centro de custo do serviço não pode ser alterado.')
        kept = [s for s in (old or {}).get('stages', []) if s['status'] != 'Programada']
        raw = payload.get('stages')
        if not isinstance(raw, list) or not 1 <= len(raw) <= 30 - len(kept):
            raise ValueError('Informe de 1 a 30 etapas.')
        existing = {s['stage_id'] for s in (old or {}).get('stages', []) if s['status'] == 'Programada'}
        stages = list(kept)
        dependency_inputs=[None for _ in kept]
        mine = [(routine.local(w['start']), routine.local(w['end']), 'CC ' + code, None, set(s['people']))
                for s in kept if s['status'] in OPEN for w in s.get('planned_slots', [])]
        for n, item in enumerate(raw, 1):
            if not isinstance(item, dict):
                raise ValueError('Etapa inválida.')
            people = item.get('people')
            if not isinstance(people, list) or not 1 <= len(people) <= 30 or len(set(people)) != len(people) or any(not isinstance(p, str) for p in people):
                raise ValueError(f'Etapa {n}: selecione executantes sem duplicidade.')
            s = {k: routine.text(item.get(k), k, 200) for k in ('name', 'sector', 'start', 'end')}
            s.update(people=people, status='Programada', pct=0)
            key = item.get('stage_id')
            s['stage_id'] = key if isinstance(key, str) and key in existing else str(uuid4())
            if item.get('multi_shift') is True:
                s['multi_shift'] = True
            paused = routine.skip_days(item.get('skip_days'), s['start'], s['end'], s.get('multi_shift'))
            if paused:
                s['skip_days'] = paused
            if item.get('backlog_hours') not in (None, ''):
                try:
                    backlog = float(str(item['backlog_hours']).replace(',', '.'))
                except ValueError:
                    raise ValueError(f'Etapa {n}: backlog inválido.') from None
                if not 0 < backlog <= 2000:
                    raise ValueError(f'Etapa {n}: o backlog deve ficar entre 0 e 2.000 horas.')
                s['backlog_hours'] = round(backlog, 2)
            try:
                windows = _check_stage(db, config, plan, s, ident, observed, mine)
            except ValueError as exc:
                raise ValueError(f'Etapa {n} — {s["name"]}: {exc}') from exc
            mine.extend((u, v, 'CC ' + code, None, set(people)) for u, v in windows)
            s['planned_slots'] = [dict(start=u.isoformat(timespec='minutes'), end=v.isoformat(timespec='minutes'),
                                       minutes=(v - u).total_seconds() / 60) for u, v in windows]
            stages.append(s)
            dependency_inputs.append(item.get('predecessors'))
        operational_dependencies.normalize(stages,dependency_inputs,sequential=False)
        order = dict(cost_center=code, os=routine.text(payload.get('os') or 'A DEFINIR', 'O.S.', 100),
                     description=routine.text(payload.get('description'), 'descrição', 500), stages=stages)
    else:
        if not old:
            raise ValueError('Serviço não encontrado.')
        order = old
        if action == 'cc_correct_os':
            from operational_integrity import correct_order
            order=correct_order(db,order,payload,grants,actor,observed.isoformat(),key='Centro de custo:'+ident)
        elif action == 'cc_cancel':
            if 'plan' not in grants:
                raise PermissionError('Cancelar exige permissão de planejar.')
            if not any(s['status'] == 'Programada' for s in order['stages']):
                raise ValueError('Não há etapas programadas para cancelar.')
            for s in order['stages']:
                if s['status'] == 'Programada':
                    from operational_integrity import require_transition
                    require_transition(s,'cancel_stage',mode='cc')
                    s['status'] = 'Cancelada'
        elif action in ('cc_start','cc_progress','cc_finish','cc_suspend','cc_resume','cc_swap_crew'):
            if 'edit' not in grants:
                raise PermissionError('Apontamento exige permissão de edição.')
            idx = payload.get('stage')
            if type(idx) is not int or not 0 <= idx < len(order['stages']):
                raise ValueError('Etapa inválida.')
            s = order['stages'][idx]
            if action in ('cc_start','cc_resume','cc_swap_crew'):
                from operational_crew import select
                select(s,payload,actor,clock)
            if action == 'cc_suspend':
                from operational_integrity import require_transition
                require_transition(s,'suspend')
                if s.get('paused'):raise ValueError('A etapa já está pausada.')
                cause=execution_fields.cause_data(payload,s,config,field='reason')
                reason=routine.text(cause['impediment'],'motivo',500)
                routine.close_impediment(s,clock)
                s.update(paused=True,**cause)
                s.setdefault('impediment_history',[]).append(dict(reason=reason,start=clock,actor=actor,
                    code=cause['impediment_code'],label=cause['impediment_label'],note=cause['impediment_note']))
            elif action in ('cc_resume','cc_swap_crew'):
                from operational_integrity import require_transition
                from operational_execution import require_resources
                from operational_policy import available_people
                require_transition(s,action.removeprefix('cc_'))
                if action=='cc_resume' and payload.get('resolved') is not True:raise ImpedimentPending('Confirme a resolução do impedimento.')
                if action=='cc_swap_crew' and s.get('impediment'):raise ImpedimentPending('Resolva o impedimento antes de substituir a equipe.')
                if operational_dependencies.issues('cc',predecessors=operational_dependencies.predecessors(order['stages'],idx,sequential=False)):
                    raise DependencyPending('Conclua ou regularize as predecessoras antes de retomar.')
                chosen=set(s['people'])
                if not chosen or not chosen<=set(qualified(config,s['sector'])):
                    raise CrewQualification('Selecione executantes habilitados na especialidade.')
                if not chosen<=available_people(config,routine.local(clock)):
                    raise WorkingWindow('Retome dentro da jornada e da escala dos executantes selecionados.')
                import operational_agenda
                execution=operational_agenda.execution_plan(config,routine.get_plan(store,db))
                require_resources(store,db,config,execution,clock,s['people'],None,exclude=('Centro de custo',ident+':'+str(s.get('stage_id',idx))))
                s.setdefault('execution_actions',[]).append(dict(action=action,at=clock,actor=actor,programme_changed=False))
                operational_calendar.capture(s,config,clock)
                if action=='cc_resume':
                    routine.close_impediment(s,clock)
                    s.update(paused=False,impediment='',impediment_code='',impediment_label='',impediment_note='',last_resumed_at=clock)
            elif action == 'cc_start':
                from operational_integrity import require_transition
                require_transition(s,'start',mode='cc',predecessors=operational_dependencies.predecessors(order['stages'],idx,sequential=False))
                now = routine.local(clock)
                windows = routine.stage_slots(motor.crew_calendar(config, s['people']), s)
                if not any(start <= now < end for start, end in windows):
                    raise WorkingWindow('Inicie dentro da janela produtiva da etapa ou reprograme o serviço.')
                # Check today's actual slot against current qualifications, calendar and reservations.
                start, end = next(w for w in windows if w[0] <= now < w[1])
                candidate = {**s, 'start': start.isoformat(timespec='minutes'), 'end': end.isoformat(timespec='minutes')}
                _check_stage(db, config, plan, candidate, ident, observed, [])
                import operational_agenda
                execution = operational_agenda.execution_plan(config, routine.get_plan(store, db))
                from operational_execution import require_resources
                require_resources(store,db,config,execution,clock,s['people'],None)
                s.update(status='Em andamento', actual_start=clock)
                operational_calendar.capture(s,config,clock)
            else:
                from operational_integrity import require_transition
                require_transition(s,action.removeprefix('cc_'))
            if action == 'cc_finish':
                from execution_policy import actual_state
                actual_state('Encerrada', 100, s.get('actual_start'), clock)
                routine.close_impediment(s,clock)
                s.update(status='Encerrada', pct=100, actual_end=clock,impediment='',impediment_code='',impediment_label='',impediment_note='')
            elif action == 'cc_progress':
                pct = payload.get('pct')
                if type(pct) not in (int, float) or not 0 <= pct <= 99.99:
                    raise ValueError('Avanço entre 0 e 99,99%; conclua para registrar 100%.')
                from execution_policy import actual_state
                actual_state('Em andamento', pct, s.get('actual_start'), None)
                s['pct'] = pct
                cause=execution_fields.cause_data(payload,s,config)
                if s.get('impediment') and not cause['impediment']:
                    from operational_execution import require_resources
                    now=routine.local(clock)
                    candidate={**s,'start':clock,'end':(now+routine.timedelta(minutes=1)).isoformat(timespec='minutes'),'multi_shift':False,'skip_days':[]}
                    _check_stage(db,config,plan,candidate,ident,observed,[])
                    require_resources(store,db,config,plan,clock,s['people'],None,exclude=('Centro de custo',ident+':'+str(s.get('stage_id',idx))))
                if execution_fields.cause_changed(s,cause) or cause['impediment'] and not s.get('impediment_history'):
                    routine.close_impediment(s,clock)
                    if cause['impediment']:
                        s.setdefault('impediment_history',[]).append(dict(reason=cause['impediment'],start=clock,actor=actor,
                            code=cause['impediment_code'],label=cause['impediment_label'],note=cause['impediment_note']))
                s.update(cause)
        else:
            raise ValueError('Operação inválida.')
    if action in ('cc_start','cc_progress','cc_finish','cc_resume','cc_swap_crew'):
        from os_policy import require_order
        order['os']=require_order(payload.get('os',order.get('os')))
        order['stages'][payload['stage']]['os']=order['os']
    if action!='cc_correct_os' and any_started and order.get('os')!=original_os:
        from operational_integrity import order_change, valid_os, record_order_change
        order_change(original_os,order.get('os'),started=True,grants=grants,reason=None)
        if valid_os(order.get('os')):
            event=record_order_change(db,"Centro de custo:"+ident,dict(previous=original_os,current=order['os'],reason='Regularização durante apontamento ou edição autorizada'),actor,observed.isoformat())
            order.setdefault('os_history',[]).append(event)
    if old and old.get('os_history') and 'os_history' not in order:
        order['os_history']=old['os_history']
    from operational_integrity import validate_execution
    before={str(s.get('stage_id',i)):s for i,s in enumerate((previous_order or {}).get('stages',[]))}
    for i,s in enumerate(order['stages']):
        if s!=before.get(str(s.get('stage_id',i))):validate_execution(s)
    order.update(id=ident, version=payload['version'] + 1, updated_by=actor, updated_at=observed.isoformat())
    db.execute('INSERT INTO cc_service VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET version=excluded.version,data=excluded.data',
               (ident, order['cost_center'], order['version'], json.dumps(order, ensure_ascii=False, allow_nan=False)))
    return {'ok': True, 'service': order}


def public(db, observed):
    """Serviços para a tela, com o nome do centro de custo e sinal de janela perdida."""
    now = observed.astimezone(OFFICE_TZ).replace(tzinfo=None).isoformat(timespec='minutes')
    names = {c['code']: c['name'] for c in centers(db)}
    rows = services(db)
    for o in rows:
        o['label'] = f"CC {o['cost_center']}" + (f" · {names[o['cost_center']]}" if names.get(o['cost_center']) else '')
        for s in o['stages']:
            if s['status'] == 'Programada' and s['end'] <= now:
                s['missed_window'] = True
    return rows
