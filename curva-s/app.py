import agenda_storage
import agenda_adherence
import date_revision
import live_agenda
import start_confirmation
import precedence_exception
import operational_permissions
import execution_log
import executor_exclusivity
import admission_staff
import command_receipt
from operational_errors import DependencyPending, EntryNotReady
import operational_policy
import shift_catalog
import activity_hours
import operational_metrics
import performance
import network_security
import mobile_diagnostics
import argparse
import errno
import functools
import getpass
import hashlib
import hmac
import json
import logging
import math
import os
import re
import ssl
import secrets
import sqlite3
import threading
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from time import monotonic, sleep
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

import catalog as catalog_ops
import actual_times
import box_time
import commitment
import costs
from cost_order_review import ENTITY as COST_ORDER_REVIEW_ENTITY
import financial_sources
import execution_fields
import state_read_cache
import config_package
import data_maintenance
import freshness
import static_delivery
import fleet_readiness
from operational_errors import BoxFull
import physical_registry
import physical_visits
import fleet_passport
import operational_state
import config_sections
import account_lifecycle
import group_owners
import mailer
import pdf_report
import report as reporting
import report_jobs
import workhours
import names
import layout as look
import office_catalog
import planning
import replan
import routine_maintenance as routine
import operational_agenda
import resource_review
import scope
import standards
import targets
import reliability
import office_assets
import data_sources
from access import (COST_PAGE, PLAN_PAGES, PLANNING_ROLES, ROLE_PAGES, ROUTES, UTILITIES, WORK_PAGES, account_access,
                    authorize, default_pages, normalize_access)
from execution_fields import executors_data, impediment_data, pause_data
from audit import record_event
import movement_audit
from box_release import operational_admission
import shift_events
from box_release import pending_exits as box_pending_exits
from backup_schedule import run_backups
from box_release import (planned_box_visits, OFFICE_TZ, baseline_release_references, box_admission, box_pressure, completed, continued_stays, displayed_positions, entry_queue, reserved_stays, running,
                         project_box_entries)
from deployment import configure_server_logging, https_origin
from excel_preview import MAX_WORKBOOK_BYTES, review_excel
from excel_import import read_catalog, prepare_catalog
from motor import (STATES, started_outside, after_record_time, box_handles, brazilian_time, completed_activities, day, dependency_limit, dependency_rule, fleet_progress, group_progress, number, physical, team_deadline_shortfalls,
                   record_time, resource_on, restriction_in_execution, schedule, staffing_resources, validate_actual)

from http_transport import BoundedServer, TransportMixin, CONTENT_SECURITY_POLICY, SECURITY_HEADERS  # noqa: F401 — reexportado para os testes
from catalog_validation import (structure_data, validate_structure_dependencies,
                                known_fleets, order_service, verify_order_service, task_data, validate_config)
from storage import (PERMISSIONS, Store, find_account, login_collisions, account_data, encode, now, password_hash, restore_database,
                     session_user, token_hash, write_account)

ROOT=Path(__file__).resolve().parent
SUBSTITUTION_DISPOSITIONS=('Adiada','Remanejada','Aguardando nova data')
def today():
    # São Paulo uses UTC-03 for the current operational calendar.
    return datetime.now(OFFICE_TZ).date()

def public_availability(record):
    resources=record.get('resources')
    if not resources or 'absences' not in resources:
        return record
    absences=[{key:row[key] for key in ('person','start','end')} for row in resources['absences']]
    return {**record,'resources':{**resources,'absences':absences}}

def activity_record(db,key,version,*,include_archived=False):
    row=db.execute('SELECT data FROM activity WHERE id=?',(key,)).fetchone()
    activity=json.loads(row['data']) if row else None
    if activity is None or (activity.get('archived') and not include_archived):
        raise ValueError('Atividade ativa não encontrada no cadastro.')
    row=db.execute('SELECT version,data FROM actual WHERE id=?',(key,)).fetchone()
    if (row['version'] if row else 0)!=version:
        raise planning.Conflict('Esta atividade foi alterada por outra pessoa. Revise os dados atuais antes de salvar.')
    return activity,json.loads(row['data']) if row else None

def processed_actual(db,key,actor,request_id):
    # A retained request ID on a later edit is not a new successful operation.
    return bool(db.execute("SELECT 1 FROM audit_event WHERE entity='Apontamento' AND record_key=? AND actor=? "
        "AND json_extract(after_data,'$.request_id')=? AND json_extract(before_data,'$.request_id') IS NOT ? LIMIT 1",
        (key,actor,request_id,request_id)).fetchone())


def save_actual(db,key,version,record,actor):
    record.update(stamp=now(),author=actor)
    db.execute('INSERT INTO actual VALUES(?,?,?) ON CONFLICT(id) '
               'DO UPDATE SET version=excluded.version,data=excluded.data',(key,version+1,encode(record)))


def execution_requirements(store,db,key,activity,record,clock):
    actual=store.actual(db)
    previous=actual.get(key,{})
    start=record['actual_start']
    waiting,after_start=[],[]
    protected=set((record.get('precedence_exception') or {}).get('protected',[]))
    # Continue a recorded execution without reopening its historical start.
    starting=bool(start and start!=previous.get('actual_start'))
    resuming=bool(start and record['status']==STATES[1] and not record.get('paused')
                  and (previous.get('paused') or (previous.get('block') and not record.get('block'))))
    if starting or resuming:
        from operational_dependencies import issues
        for dep,(failure,waived) in issues('reform',task=activity,reports=actual,record=record,moment=start if starting else clock,clock=clock).items():
            if dep in protected:
                raise DependencyPending('Dependência obrigatória protegida: '+dep+'. Conclua o vínculo antes de iniciar ou retomar; justificativa de correção não autoriza antecipação.')
            if waived:
                continue
            if failure=='pendente':
                waiting.append(dep)
            elif failure:
                after_start.append(dep)
    affected=[]
    for successor in store.tasks(db,include_archived=True):
        initial=actual.get(successor['id'],{}).get('actual_start')
        if not initial or key not in successor.get('deps',[]):
            continue
        was=restriction_in_execution(successor,key,previous,initial,clock)
        now_invalid=restriction_in_execution(successor,key,record,initial,clock)
        if now_invalid and not was and not precedence_exception.waived(successor,key,actual.get(successor['id'],{}),initial):
            if key in (actual.get(successor['id'],{}).get('precedence_exception') or {}).get('protected',[]):
                raise DependencyPending('A alteração invalidaria uma dependência obrigatória protegida de '+successor['id']+'.')
            affected.append(successor['id'])
    errors=[]
    if waiting:
        errors.append('Conclua as predecessoras exigidas antes de salvar esta atividade. Pendentes · '+', '.join(waiting)+'.')
    if after_start:
        notes=[]
        for dep in after_start:
            limit=dependency_limit(activity,dep,actual.get(dep,{}))
            notes.append(dep+(' ('+limit[0]+' real '+brazilian_time(limit[1])+'; aceito a partir de '+brazilian_time(limit[2])+')' if limit else ''))
        action='O início real' if starting else 'A retomada'
        errors.append(action+' deve respeitar o término ou início das predecessoras e a defasagem. Confira '+', '.join(notes)+'.')
    if resuming and errors:
        raise DependencyPending(' '.join(errors))
    if affected:
        errors.append('A alteração afetaria sucessoras já iniciadas · '+', '.join(affected)+'.')
    return errors


PERMANENCE_STEP_HOURS = 0.1   # 6 min: abaixo disso a permanência não muda na tela (dias com 2 casas)


def stable_permanence(records, step=PERMANENCE_STEP_HOURS):
    """Arredonda para baixo o tempo decorrido no box em passos fixos.

    Calculado ao segundo, o valor mudava em toda leitura de /api/state: o ETag nunca se repetia e cada
    navegador e TV redesenhava a página inteira a cada atualização automática. Só o tempo decorrido é
    arredondado; a presença no box continua usando o relógio exato.
    """
    result = {}
    for fleet, record in records.items():
        hours, days = record.get('actual_hours'), record.get('actual_days')
        if hours is None or not days:
            result[fleet] = record
            continue
        per_day = hours / days
        floored = math.floor(hours / step + 1e-9) * step
        result[fleet] = {**record, 'actual_hours': round(floored, 6), 'actual_days': round(floored / per_day, 6)}
    return result


def operation_blockers(tasks,actual,observed):
    """First prerequisite preventing the start of each pending activity now."""
    clock=observed.astimezone(OFFICE_TZ).strftime('%Y-%m-%dT%H:%M')
    blockers={}
    for task in tasks:
        key=task['id']
        report=actual.get(key,{})
        if completed(report,clock) or (running(report,clock) and not report.get('paused') and not report.get('block')):
            continue
        for dep,reason in precedence_exception.blockers(task,actual,clock,clock).items():
            if reason:
                kind,lag=dependency_rule(task,dep)
                blockers[key]=dict(dependency=dep,reason=reason,type=kind,lag=lag)
                break
    return blockers


def save_excel_catalog(db,config,settings,changed,changed_structure):
    for task in changed:
        db.execute('INSERT INTO activity VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data',
                   (task['id'],task['fleet'],task['stage'],encode(task)))
    for row in changed_structure:
        db.execute('INSERT INTO maintenance_structure VALUES(?,?,?) '
                   'ON CONFLICT(class_name,stage) DO UPDATE SET data=excluded.data',
                   (row['cls'],row['stage'],encode(row)))
    if changed or changed_structure or settings!=config:
        agenda_storage.write_settings(db,(encode(settings),))

def require_reform_departure(store,db,config,fleet,box,**options):
    from reform_physical import require_departure
    return require_departure(store,db,config,fleet,box,**options)


def latest_positions(db):
    from physical_occupancy import registered
    return registered(db)

def occupied_positions(db,store,config,observed=None):
    """Posições que ocupam vaga: as registradas e as inferidas por atividade em andamento sem entrada registrada."""
    base,_=store.baselines(db)
    from physical_occupancy import combined_positions
    return combined_positions(store,db,config,operational_agenda.execution_plan(config,base['plan'] if base else None),observed or datetime.now(timezone.utc))

def prioritize_queue(pressure,config):
    priorities=operational_agenda.get(config).get('priorities',{})
    for item in pressure.values():
        for r in item['waiting']: r['priority']=priorities.get(r['fleet'],0)
        item['waiting'].sort(key=lambda r:-r['priority'])


def staffed_admission(db, tasks, plan, reports, positions, occupancy, config, observed, admission=None, execution_plan=None, **options):
    from unified_admission import build
    return build(db,tasks,plan,reports,positions,occupancy,config,observed,admission,execution_plan,**options)


def admission_check(db,store,config,fleet,box,positions,payload,grants,*,report_override=None):
    import reform_admission
    import reform_execution
    base,_=store.baselines(db); approved=base['plan'] if base else None
    tasks=store.tasks(db); reports=store.actual(db); observed=datetime.now(timezone.utc)
    if report_override:
        # Only the enclosing actual command supplies its validated proposed
        # resolution. Public physical-entry payloads cannot clear an impediment.
        reports={**reports,**report_override}
    selected=reform_admission.validate_target(tasks,fleet,payload)
    config=live_agenda.project(store,db,config,observed,approved)
    plan=operational_agenda.operation_plan(config,approved)
    execution=operational_agenda.execution_plan(config,approved)
    occupancy=physical_registry.projected(db,displayed_positions(tasks,execution,reports,positions,config['resources']['boxes'],observed))
    # Confirming an inferred physical position is a correction, not a new arrival.
    suggested=occupancy.get(fleet,{})
    if suggested.get('inferred') and suggested.get('box')==box:
        return None,[],''
    reform_execution.require_attendance(config,fleet,selected)
    admission,_=staffed_admission(db,tasks,plan,reports,positions,occupancy,config,observed,execution_plan=execution,
        reform_target=(fleet,selected,box) if selected else None,entry_people=payload.get('entry_people'))
    candidate=next((e for e in admission.get(box,{}).get('operational',[]) if e['fleet']==fleet
                    and (not selected or e.get('planned_id')==selected)),None)
    reason=str(payload.get('entry_exception_reason') or '').strip()
    if reason:
        if not {'approve','entry_approve'}.intersection(grants):raise PermissionError('A entrada excepcional exige permissão de autorização de entrada.')
        if len(reason)>500:raise ValueError('Justificativa limitada a 500 caracteres.')
    if candidate and not candidate.get('routine_order') and candidate['can_enter']:
        return candidate.get('planned_id') or candidate.get('activity'),candidate['staff_people'],''
    if reason:
        return None,[],reason
    why=candidate.get('entry_reason') if candidate else admission.get(box,{}).get('requested_entry_reason')
    if not why:
        clock=observed.astimezone(OFFICE_TZ).isoformat(timespec='minutes')[:16]
        reference={r['id']:r for r in (execution or {}).get('rows',[])}
        why=reform_admission.missing_reason(tasks,plan,reports,occupancy,config,clock,reference,fleet,box)
    error=EntryNotReady('Entrada não liberada: '+str(why).rstrip('.')+'.')
    error.code=reform_execution.entry_code(why)
    # These diagnoses refer only to the requested fleet. Scoped users need the
    # same actionable explanation without receiving other fleets' queue details.
    safe_reasons={
        'Equipe selecionada incompleta: confira os executantes da etapa',
        'A equipe selecionada não está habilitada para a etapa. Selecione executantes habilitados de uma mesma equipe',
        'Há executantes selecionados ocupados, reservados ou fora da jornada. Revise a equipe da etapa',
        'Aguardando vaga', 'Aguardando executantes habilitados e disponíveis',
        'Fora do expediente da oficina', 'Reserva sem equipe completa: revise a agenda',
        'Impedimento ativo: regularize antes da entrada', 'Frota já autorizada em outra etapa',
    }
    if not candidate or why in safe_reasons:error.public_message=str(error)
    raise error


def register_entry_staff(db,location_id,fleet,key,people,reason):
    if key and people:
        db.execute('INSERT INTO entry_reservation VALUES(?,?,?)',(location_id,key,encode(people)))
        record_event(db,'Reserva de executantes',fleet,'Reservou',None,encode(dict(activity=key,people=people,location_id=location_id)))
    elif reason:
        record_event(db,'Entrada excepcional',fleet,'Autorizou',None,encode(dict(reason=reason,location_id=location_id)))


def plan_next_entries(db,store,config,observed=None):
    """Frotas entre etapas que já podem ir para o box da próxima atividade, na ordem em que ocupam as vagas.

    Só entra frota com a próxima atividade liberada, e a vaga conta quem está registrado e quem está inferido.
    """
    positions=latest_positions(db)
    base,_=store.baselines(db)
    approved=base['plan'] if base else None
    tasks,actual=store.tasks(db),store.actual(db)
    boxes=config['resources']['boxes']
    clock=observed or datetime.now(timezone.utc)
    config=live_agenda.project(store,db,config,clock,approved)
    plan=operational_agenda.operation_plan(config,approved)
    occupancy=physical_registry.projected(db,displayed_positions(tasks,operational_agenda.execution_plan(config,approved),actual,positions,boxes,clock))
    state=box_admission(tasks,plan,actual,positions,occupancy,boxes,clock)
    return [entry for box in state.values() for entry in box['automatic'][:box['free']]]


def settle_boxes(db,store,config,*,concluded=None,observed=None):
    """Physical departures are explicit movements; never infer them from completion."""
    return [], {}

def release_finished_boxes(db,store,config,*,concluded=None,observed=None):
    """Como `settle_boxes`, devolvendo as saídas com o box de destino (vazio, se a frota não entrou em outro)."""
    found,entered=settle_boxes(db,store,config,concluded=concluded,observed=observed)
    return [dict(item,to=entered.get(item['fleet'],'')) for item in found]


def fleet_class(db,fleet):
    for stored in db.execute('SELECT data FROM activity WHERE fleet=?',(fleet,)):
        task=json.loads(stored['data'])
        if not task.get('archived'):
            return task['class']
    raise ValueError('Frota sem atividades ativas no cadastro.')

def box_compatibility(config,box,fleet,classification,positions,releasing=None,allow_mismatch=False):
    physical_registry.require_consistent(positions,fleet,box)
    resource=next((item for item in config['resources']['boxes'] if item['id']==box),None)
    if not resource:
        raise ValueError('Box não cadastrado.')
    mismatch=bool(resource['classes'] and classification not in resource['classes'])
    if mismatch and not allow_mismatch:
        raise ValueError('A classe da frota não é compatível com este box.')
    current_day=str(today())
    resource=resource_on(resource,current_day)
    if resource is None:
        raise ValueError('O box está fora da vigência.')
    occupants=[name for name,row in positions.items() if name not in (fleet,releasing) and row['box']==box]
    if len(occupants)>=resource['capacity']:
        inferred=[name for name in occupants if positions[name].get('inferred')]
        if inferred:
            raise BoxFull('O box está ocupado por '+', '.join(sorted(inferred))+', que tem atividade em andamento sem entrada '
                             'registrada. Confirme a entrada ou a saída dessa frota antes.')
        raise BoxFull(f"Capacidade real do box atingida: {box}, frotas {', '.join(sorted(occupants))}.")
    return mismatch

FLEET_FIELDS=('fleet','equipment','group','class')

def known_values(db,store,config):
    """Grafias já cadastradas, usadas para que um valor digitado assuma a grafia existente."""
    tasks=store.tasks(db,include_archived=True)
    structure=store.maintenance_structure(db)
    return dict(fleets=standards.Vocabulary([*(row['fleet'] for row in config.get('equipment',[])),
                                             *(row['fleet'] for row in tasks)]),
                classes=standards.class_names(config,structure,tasks),
                groups=standards.group_names(config,tasks),
                sectors=standards.sector_names(config,structure,tasks),
                teams=standards.Vocabulary(row['id'] for row in config['resources']['teams']),
                kinds=standards.kind_names(config,tasks))

def equipment_data(item,known=None,*,editing=False):
    known=known or {}
    fresh=(lambda style:style) if known else (lambda style:None)
    return {'fleet':standards.key(item.get('fleet'),'a frota',upper=True,vocabulary=known.get('fleets'),
                                  check_delimiters=not editing),
            'equipment':standards.text(item.get('equipment'),'o equipamento',limit=standards.MAX_TEXT,style=fresh('title')),
            'group':standards.text(item.get('group'),'o grupo',vocabulary=known.get('groups'),style=fresh('category')),
            'class':standards.text(item.get('class'),'a classe operacional',vocabulary=known.get('classes'),style=fresh('category'))}


def plant_summary(plant):
    return {zone['id']:zone for zone in plant['zones']}


def plant_edit_base(config):
    return config_sections.fingerprint([office_catalog.plant_of(config), config['resources']['boxes']])


def save_plant(db, config, payload):
    """Grava a planta editada e, na mesma transação, os vínculos entre áreas e boxes."""
    before = office_catalog.plant_of(config)
    saved = office_catalog.normalize_plant(payload.get('plant'))
    saved.pop('columns',None)
    before.pop('columns',None)
    boxes = office_catalog.box_defaults(config['resources']['boxes'],before)
    links = payload.get('links') or {}
    if not isinstance(links,dict):
        raise ValueError('Confira os vínculos entre áreas e boxes.')
    available = office_catalog.positions(saved)
    by_id = {box['id']:box for box in boxes}
    if links:
        for box in boxes:
            box.setdefault('positions',[])
    for zone_id,box_id in links.items():
        if zone_id not in available:
            raise ValueError('O vínculo usa uma área que não aceita box.')
        for box in boxes:
            if zone_id in box.get('positions',[]):
                box['positions'] = [item for item in box['positions'] if item!=zone_id]
        if box_id:
            if box_id not in by_id:
                raise ValueError('O box escolhido não está cadastrado.')
            by_id[box_id]['positions'] = [*by_id[box_id].get('positions',[]),zone_id]
    boxes = office_catalog.box_defaults(boxes,saved)
    settings = {**config,'plant':saved,'resources':{**config['resources'],'boxes':boxes}}
    validate_config(settings)
    now_view, was_view = plant_summary(saved), plant_summary(before)
    changes = dict(adicionadas=[now_view[key]['name'] for key in now_view if key not in was_view],
                   removidas=[was_view[key]['name'] for key in was_view if key not in now_view],
                   alteradas=[now_view[key]['name'] for key in now_view if key in was_view and now_view[key]!=was_view[key]])
    linked_before = {box['id']:box.get('positions',[]) for box in config['resources']['boxes']}
    linked_now = {box['id']:box.get('positions',[]) for box in boxes}
    if saved!=before or linked_before!=linked_now:
        agenda_storage.write_settings(db,(encode(settings),))
        record_event(db,'Planta da oficina','Planta','Alterou',
                     encode(dict(areas=len(before['zones']),estilo=before.get('style'))),
                     encode(dict(areas=len(saved['zones']),estilo=saved['style'],**{key:value for key,value in changes.items() if value})))
        config=settings
    return {'ok':True,'base':plant_edit_base(config)}


def save_office_looks(db, config, payload):
    """Ícone e formato 3D por classe de equipamento (Administração → Cadastros)."""
    saved = office_catalog.normalize_looks(payload.get('looks'), office_assets.known(db))
    before = config.get('office_looks') or {'classes': {}}
    if saved != before:
        agenda_storage.write_settings(db,(encode({**config,'office_looks':saved}),))
        record_event(db,'Ícones e formatos 3D por classe','Equipamentos','Alterou',encode(before),encode(saved))


def save_targets(db, config, payload):
    """Metas, tolerâncias e prazos da safra (Administração → Cadastros)."""
    saved = targets.normalize(payload.get('targets'))
    before = targets.current(config)
    if saved != before:
        agenda_storage.write_settings(db,(encode({**config,'targets':saved}),))
        record_event(db,'Metas e tolerâncias','Safra','Alterou',encode(before),encode(saved))


def save_group_owners(db, config, payload, known):
    """Responsáveis por grupo, setor legado ou equipe, com cadastros independentes."""
    dimension = payload.get('dimension', 'group')
    fields = {'group': ('grupo', 'Equipamentos'), 'sector': ('setor', 'Setores'), 'team': ('equipe', 'Equipes')}
    if not isinstance(dimension, str) or dimension not in fields:
        raise ValueError('Selecione o cadastro por grupo ou por equipe.')
    field = dimension+'_owners'
    label, subject = fields[dimension]
    saved = group_owners.normalize(payload.get('owners'), known[dimension+'s'], label)
    before = group_owners.current(config, field)
    if saved != before:
        agenda_storage.write_settings(db,(encode({**config,field:saved}),))
        record_event(db,'Responsáveis por '+label,subject,'Alterou',encode(before),encode(saved))


def save_office_appearance(db, config, payload):
    kind, ident = payload.get('kind'), payload.get('id')
    if kind not in ('box','fleet') or not isinstance(ident,str):
        raise ValueError('Selecione um box ou equipamento cadastrado.')
    icon = office_catalog.icon(payload.get('icon'),kind,office_assets.known(db) if kind == 'fleet' else ())
    custom = {item['id'] for item in (config.get('office_looks') or {}).get('models', [])}
    scene_model = office_catalog.model(payload.get('model'),custom) if kind == 'fleet' else ''
    settings = dict(config)
    if kind == 'box':
        boxes = office_catalog.box_defaults(config['resources']['boxes'],office_catalog.plant_of(config))
        existing = next((box for box in boxes if box['id']==ident),None)
        if existing is None:
            raise ValueError('O box não está cadastrado.')
        name = office_catalog.box_label(payload.get('name'),office_catalog.plant_of(config))
        changed = {**existing,'name':name,'office_icon':icon}
        settings['resources']={**config['resources'],'boxes':[changed if box['id']==ident else box for box in boxes]}
        before, after = ({'nome': row['name'], 'icone': row.get('office_icon','')} for row in (existing,changed))
        entity = 'Aparência do box'
    else:
        equipment = {row['fleet']:row for row in config.get('equipment',[])}
        existing = equipment.get(ident)
        if existing is None:
            tasks = (json.loads(record['data']) for record in db.execute('SELECT data FROM activity WHERE fleet=?',(ident,)))
            task = next((row for row in tasks if not row.get('archived')),None)
            existing = {key:task[key] for key in FLEET_FIELDS} if task else None
        if existing is None or existing.get('archived'):
            raise ValueError('O equipamento não está no cadastro ativo.')
        changed = {**existing,'office_icon':icon}
        if scene_model:
            changed['office_model'] = scene_model
        else:
            changed.pop('office_model',None)
        equipment[ident] = changed
        settings['equipment'] = list(equipment.values())
        before = {'icone':existing.get('office_icon',''),'formato':existing.get('office_model','')}
        after = {'icone':icon,'formato':scene_model}
        entity = 'Ícone do equipamento'
    if before!=after:
        agenda_storage.write_settings(db,(encode(settings),))
        record_event(db,entity,ident,'Alterou',encode(before),encode(after))

def choose_scope(tasks,payload):
    ids=payload.get('ids')
    if ids is None:
        return tasks
    if not isinstance(ids,list) or any(not isinstance(key,str) or not key for key in ids):
        raise ValueError('Selecione atividades cadastradas com chaves únicas.')
    keys=set(ids)
    selected=[t for t in tasks if t['id'] in keys]
    if not keys or len(keys)!=len(ids) or len(selected)!=len(keys):
        raise ValueError('Selecione atividades cadastradas com chaves únicas.')
    return selected


def preparation_stages(store, db):
    return {(item['cls'],item['stage']) for item in store.maintenance_structure(db)
            if item['preparation']}


COST_ENTITIES=('Custo planejado','Importação de custos')
CLIENT_DISCONNECTS=(BrokenPipeError,ConnectionAbortedError,ConnectionResetError,ssl.SSLEOFError)


def hidden_entities(pages,admin=True):
    """Entidades legadas ou indisponíveis para as telas autorizadas na conta."""
    return ('Previsão de saída',)+(() if admin else ('Baseline', 'Planejamento aprovado', 'Cenário de planejamento'))+(() if 'actions' in pages else ('Prontidão e liberação técnica',))+(() if 'finance' in pages else ('Custos e materiais',))+(() if COST_PAGE in pages else COST_ENTITIES)


def excel_slot_reply(method):
    """Uma planilha por vez, e a resposta só sai depois de a vaga ser devolvida.

    O método devolve `(valor, status)` em vez de responder. Antes, as respostas de recusa (409, 401) saíam de dentro do `try`, com a
    vaga ainda ocupada: quem tentasse de novo logo em seguida recebia 429 sem haver outra planilha em conferência.
    """
    @functools.wraps(method)
    def wrapper(self,*args):
        if not self.excel_slot.acquire(blocking=False):
            return self.send_data({'error':'Uma planilha está em conferência. Tente novamente em instantes.'},429)
        try:
            value,status=method(self,*args)
        finally:
            self.excel_slot.release()
        return self.send_data(value,status)
    return wrapper

# Marca a resposta já enviada por uma rota de escrita (409, relatório, 404), em vez do resultado padrão.
RESPONDED=object()
# Perfis que veem as alocações nominais da baseline (decisão R2 da 12.6).
BASELINE_NAMED_ROLES=('administrador','planejador','encarregado')


def render_weekly_pdf(store, options, *, session=None):
    with store.db() as db:
        if session is not None:
            name, token, database_id = session
            current = session_user(db,token)
            if not current or current['name']!=name or account_lifecycle.policy(db,name)['must_change']:
                raise PermissionError('Entre novamente para solicitar o relatório.')
            if scope.restricted(current):
                raise PermissionError('O relatório completo não está disponível para contas com escopo limitado.')
            authorize('POST','/api/report.pdf',current,{})
            if store.identity(db)!=database_id:
                raise planning.Conflict('A base mudou. Atualize a Curva S antes de solicitar o relatório.')
        link=mailer.load(db)[0]['link']
    data=reporting.build(store,**options)
    return data['date'],pdf_report.render(data,link)


class API(TransportMixin, BaseHTTPRequestHandler):
    excel_slot=threading.BoundedSemaphore(1)
    hash_slots=threading.BoundedSemaphore(4)
    limited_hash_slot=threading.BoundedSemaphore(1)

    def require(self,grants,permission):
        if permission not in grants:
            raise PermissionError('Seu perfil não tem permissão para esta operação.')

    def login_failures(self,name,record=False):
        client_ip=self.client_ip()
        with self.server.login_lock:
            stamp=monotonic()
            attempts={key:[t for t in times if stamp-t<60] for key,times in self.server.attempts.items()
                      if times and stamp-times[-1]<60}
            self.server.attempts=attempts
            limits=((('ip',client_ip),60),(('conta',name.casefold()),12),(('total','login'),240))
            limited=any(len(attempts.get(key,()))>=limit for key,limit in limits)
            if record:
                for key,limit in limits:
                    attempts[key]=(attempts.get(key,[])+[stamp])[-limit:]
            return limited

    @contextmanager
    def password_slot(self,name):
        limited=self.login_failures(name)
        slots=self.limited_hash_slot if limited else self.hash_slots
        if not slots.acquire(blocking=False):
            yield None
            return
        try:
            yield limited
        finally:
            slots.release()

    def password_failed(self,name,limited):
        self.login_failures(name,record=True)
        if limited:
            # Limit repeated guesses in the shared lane while still verifying valid credentials.
            sleep(2)

    def check_password(self,record,password):
        salted=record['hash'] if record else '0'*32+':'+'0'*64
        match=hmac.compare_digest(salted,password_hash(password,salted.split(':')[0]))
        return bool(match and record and record['active'])

    def confirm_identity(self,store,token,user,payload):
        password=payload.get('password')
        if not isinstance(password,str) or not 1<=len(password)<=256:
            raise ValueError('Informe sua senha atual.')
        name=user['name']
        with self.server.login_lock:
            current=monotonic()
            attempts=self.server.attempts
            keys=((('identity-account',name),5),(('identity-ip',self.client_ip()),30))
            active=[(key,limit,[t for t in attempts.get(key,()) if current-t<60]) for key,limit in keys]
            exhausted=any(len(stamps)>=limit for _,limit,stamps in active)
            if not exhausted:
                for key,_,stamps in active:
                    attempts[key]=[*stamps,current]
        if exhausted:
            return self.send_data({'error':'Aguarde um minuto antes de confirmar novamente.'},429)
        with self.password_slot(name) as limited:
            if limited is not False:
                return self.send_data({'error':'Aguarde antes de tentar novamente.'},429)
            if not self.check_password(user,password):
                self.password_failed(name,False)
                self._security_kind='identity_confirmation_failed'
                return self.send_data({'error':'Confira sua senha atual.'},422)
        digest=token_hash(token)
        with store.db(True,actor=name) as db:
            current=session_user(db,token)
            if not current or not hmac.compare_digest(current['hash'],user['hash']):
                return self.send_data({'error':'Entre novamente antes de continuar.'},401)
            account_lifecycle.confirm_identity(db,digest)
            record_event(db,'Segurança de sessão',name,'Confirmou identidade',None,None)
        self._security_kind='identity_confirmation_ok'
        return self.send_data({'ok':True})

    def login(self,store,token,payload):
        name,password=payload.get('user',''),payload.get('password','')
        if not isinstance(name,str) or not isinstance(password,str) or len(name)>80 or len(password)>256:
            raise ValueError('Dados de acesso inválidos.')
        failure={'error':'Confira o usuário e a senha para entrar.'}
        wait={'error':'Aguarde antes de tentar acessar novamente.'}
        with self.password_slot(name) as limited:
            if limited is None:
                return self.send_data(wait,429)
            with store.db() as db:
                record=find_account(db,name,'name,hash,active')
                if record and account_lifecycle.locked(db,record['name']):
                    return self.send_data({'error':'Muitas tentativas para esta conta. Aguarde 10 minutos ou peça uma senha temporária ao administrador.'},429)
            if record:
                name=record['name']   # grafia cadastrada: sessão, auditoria e limitador usam o login canônico
            if not self.check_password(record,password):
                self.password_failed(name,limited)
                if record:
                    with store.db(True,actor='Sistema') as db:
                        account_lifecycle.login_failed(db,name)
                if not limited:
                    with store.db() as db:
                        if account_lifecycle.setup_status(db)=='no_accounts':
                            failure={'error':'Nenhuma conta cadastrada. Crie o administrador no PCM Server (Acesso e rede → Contas de administrador).','setup_required':True}
                return self.send_data(wait,429) if limited else self.send_data(failure,401)
        new=secrets.token_urlsafe(32)
        with store.db(True,actor=name) as db:
            current=db.execute('SELECT hash,active FROM users WHERE name=?',(name,)).fetchone()
            if not current or not current['active'] or current['hash']!=record['hash']:
                return self.send_data(failure,401)
            if account_lifecycle.temporary_expired(db,name):
                return self.send_data({'error':'Sua senha temporária expirou. Peça uma nova ao administrador.'},401)
            stamp=now()
            db.execute('DELETE FROM session WHERE expires<=? OR token=?',(stamp,token_hash(token)))
            account_lifecycle.start_session(db,token_hash(new),name)
            account_lifecycle.login_succeeded(db,name,self.client_ip())
            must_change=bool(account_lifecycle.policy(db,name)['must_change'])
        secure='; Secure' if self.server.secure else ''
        self._metric_user=name
        return self.send_data({'ok':True,'must_change':must_change},
                              cookie=f'curvas={new}; Path=/; HttpOnly; SameSite=Strict; Max-Age={account_lifecycle.cookie_age()}'+secure)

    def recover(self,store,token,payload):
        """Administrador sem senha: código de recuperação de uso único + nova senha (12.6). Sem sessão."""
        name,code,new=payload.get('user',''),payload.get('code',''),payload.get('new_password','')
        if not all(isinstance(v,str) for v in (name,code,new)) or len(name)>80 or len(code)>40 or not 12<=len(new)<=256:
            raise ValueError('Informe usuário, código de recuperação e uma nova senha de pelo menos 12 caracteres.')
        failure={'error':'Usuário ou código de recuperação inválido.'}
        with self.password_slot(name) as limited:
            if limited is None or limited:
                if limited: self.password_failed(name,limited)
                return self.send_data({'error':'Aguarde antes de tentar novamente.'},429)
            with store.db(True,actor='Recuperação de acesso') as db:
                record=find_account(db,name,'name,role,active')
                if not record or not record['active'] or record['role']!='administrador':
                    account_lifecycle.dummy_check(code)   # mesmo custo de uma conferência: não revela se a conta existe
                    ok=False
                elif not account_lifecycle.use_recovery_code(db,record['name'],code):
                    ok=False
                else:
                    ok=True
                    db.execute('UPDATE users SET hash=? WHERE name=?',(password_hash(new),record['name']))
                    db.execute('DELETE FROM session WHERE name=?',(record['name'],))
                    account_lifecycle.clear_temporary(db,record['name'])
                    remaining=db.execute('SELECT count(*) FROM recovery_code WHERE name=? AND used IS NULL',(record['name'],)).fetchone()[0]
                    record_event(db,'Segurança de conta',record['name'],'Recuperou acesso com código',None,encode({'codigos_restantes':remaining}))
            if not ok:
                self.password_failed(name,limited)
                return self.send_data(failure,401)
        self._security_kind='account_recovered'; self._security_target=record['name']
        return self.send_data({'ok':True,'remaining_codes':remaining})

    def pair(self,store,token,payload):
        """TV entra com o código de 6 dígitos gerado pelo administrador; recebe sessão de dispositivo (12.6)."""
        code=payload.get('code','')
        if not isinstance(code,str) or len(code)>12:
            raise ValueError('Código de pareamento inválido.')
        with self.password_slot('pareamento-tv') as limited:
            if limited is None or limited:
                if limited: self.password_failed('pareamento-tv',limited)
                return self.send_data({'error':'Aguarde antes de tentar novamente.'},429)
            new=secrets.token_urlsafe(32)
            with store.db(True,actor='Pareamento de TV') as db:
                result=account_lifecycle.redeem_pairing(db,code)
                if result:
                    device,account=result
                    db.execute('DELETE FROM session WHERE token=?',(token_hash(token),))
                    account_lifecycle.start_session(db,token_hash(new),account,kind='device',device=device)
            if not result:
                self.password_failed('pareamento-tv',limited)
                return self.send_data({'error':'Código inválido ou expirado. Gere outro na Central de Administração.'},401)
        secure='; Secure' if self.server.secure else ''
        self._metric_user=account
        return self.send_data({'ok':True,'device':device},
                              cookie=f'curvas={new}; Path=/; HttpOnly; SameSite=Strict; Max-Age={account_lifecycle.cookie_age("device")}'+secure)

    def change_profile(self,store,token,user,payload):
        """Cada pessoa troca o próprio nome de exibição. O login continua sendo a identificação nos registros."""
        display=standards.text(payload.get('display'),'o nome de exibição',limit=80,required=False)
        with store.db(True,actor=user['name']) as db:
            if not session_user(db,token):
                return self.send_data({'error':'Sua sessão expirou. Acesse sua conta.'},401)
            db.execute('UPDATE users SET display=? WHERE name=?',(display,user['name']))
        return self.send_data({'ok':True})

    def change_password(self,store,token,user,payload):
        old,new=payload.get('current_password'),payload.get('new_password')
        if not isinstance(old,str) or len(old)>256 or not isinstance(new,str) or not 12<=len(new)<=256:
            raise ValueError('Informe a senha atual e uma nova senha de pelo menos 12 caracteres.')
        wait={'error':'Aguarde antes de tentar novamente.'}
        with self.password_slot(user['name']) as limited:
            if limited is None:
                return self.send_data(wait,429)
            if not self.check_password(user,old):
                self.password_failed(user['name'],limited)
                if limited:
                    return self.send_data(wait,429)
                raise ValueError('Confira a senha atual.')
            updated=password_hash(new)
        with store.db(True,actor=user['name']) as db:
            current=session_user(db,token)
            if not current or current['hash']!=user['hash']:
                raise planning.Conflict('A sessão mudou. Entre novamente para trocar a senha.')
            db.execute('UPDATE users SET hash=? WHERE name=?',(updated,user['name']))
            db.execute('DELETE FROM session WHERE name=? AND token<>?',(user['name'],token_hash(token)))
            account_lifecycle.clear_temporary(db,user['name'])
        return self.send_data({'ok':True})

    def handle(self):
        try:
            super().handle()
        except CLIENT_DISCONNECTS as error:
            self.close_connection=True
            method,path=self.request_target()
            logging.getLogger('pcm.http').info('Conexão encerrada durante %s %s (%s).',
                                               method,path,type(error).__name__)

    def do_GET(self):
        self.handle_request()
    def do_POST(self):
        self.handle_request()
    def handle_request(self):
        monitor=getattr(getattr(self,'server',None),'monitor',None)
        _,path=self.request_target()
        tracked=isinstance(monitor,performance.Monitor) and path.startswith('/api/')
        self._metric_status=None; self._metric_user=None; self._metric_busy=False
        started=monitor.begin() if tracked else None
        self._security_rx=self._security_tx=0
        self._security_kind=self._security_target=None
        self._restricted_operation=False
        self._operational_route=False
        sec=None
        try:
            if isinstance(getattr(self,'server',None),BoundedServer):
                sec=self.server.security_monitor()
                ip=self.client_ip()
                raw_path=self.path.partition('?')[0]
                proxy_missing=bool(getattr(self.server,'public_origin',None) and self.client_address[0]=='127.0.0.1' and ip=='127.0.0.1')
                if getattr(self.server,'lan_http',False):
                    from hosting_manager import private_ipv4
                    try: private_ipv4(ip)
                    except ValueError:
                        self._security_kind='network_denied'
                        return self.send_data({'error':'HTTP operacional restrito a IPv4 privado.'},403)
                if raw_path!='/healthz' and not sec.permits(ip,proxy_missing):
                    self._security_kind='network_denied'
                    return self.send_data({'error':'Rede não autorizada.'},403)
                if raw_path=='/api/login' and sec.blocked(ip):
                    self._security_kind='login_blocked'
                    return self.send_data({'error':'Aguarde antes de tentar acessar novamente.'},429)
            self.route()
        except CLIENT_DISCONNECTS:
            # A conexão já foi encerrada. Não há como enviar uma resposta 500.
            self._metric_status=None
            raise
        except planning.Conflict as e:
            response={'error':getattr(e,'public_message','A versão ou a programação mudou. Atualize a atividade e confira os recursos.') if self._restricted_operation else str(e),'code':'VERSION_CONFLICT'}
            if hasattr(e,'review'):
                response.update(code='HISTORICAL_REVIEW',historical_review=e.review)
            if hasattr(e,'queue_redirection'):
                response.update(code='QUEUE_REDIRECTION_REQUIRED',queue_redirection=e.queue_redirection)
            self.send_data(response,409)
        except mailer.smtp_secret.CredentialUnavailable as e:
            self.send_data({'error':str(e),'code':'SMTP_SECRET_UNAVAILABLE'},503)
        except account_lifecycle.IdentityConfirmationRequired as e:
            self.send_data({'error':str(e),'code':'IDENTITY_CONFIRMATION_REQUIRED'},428)
        except PermissionError as e:
            self.send_data({'error':str(e),'code':'ACCESS_DENIED'},403)
        except (ValueError,KeyError,TypeError,OverflowError,RecursionError,sqlite3.IntegrityError) as e:
            message=str(e) if isinstance(e,ValueError) else 'Confira os campos e as referências informadas.'
            cause=e
            while cause.__cause__ is not None and not hasattr(cause,'code'):
                cause=cause.__cause__
            if getattr(self,'_restricted_operation',False):
                message=getattr(cause,'public_message','Confira a O.S., a equipe, a janela e a situação física desta atividade.')
            code=getattr(cause,'code',None)
            if not code and getattr(self,'_operational_route',False):code='OPERATION_VALIDATION'
            self.send_data({'error':message,**({'code':code} if code else {})},422)
        except Exception as error:
            if performance.is_busy(error):
                self._metric_busy=True
                self.send_data({'error':'Banco temporariamente ocupado. Confira o estado da atividade antes de tentar novamente.'},503)
            else:
                method,failed_path=self.request_target()
                logging.getLogger('pcm.http').exception('Falha na requisição %s %s',method,failed_path)
                self.send_data({'error':'Não foi possível concluir a operação.'},500)
        finally:
            if tracked:
                monitor.finish(started,path,self._metric_status,self._metric_user,self.command,self._metric_busy)
            if sec is not None:
                raw=self.path.partition('?')[0]
                label=path if path!='-' else ('/api/(desconhecida)' if raw.startswith('/api/') else 'estático/outro')
                if self._metric_status is not None:
                    self.server.connection_event('network_denied' if self._security_kind=='network_denied' else 'http_response',self.client_ip(),self._metric_status)
                if raw!='/healthz' and not (label in network_security.POLL_ROUTES and self._metric_status==200):
                    sec.record(self.client_ip(),self._metric_user,self.command,label,self._metric_status,self._security_rx,self._security_tx,self._security_kind,self._security_target)

    def account_admin(self,store,token,name,payload):
        """Ações da Central de Administração sobre contas e dispositivos (12.6). Só Administrador com Usuários."""
        action=payload.get('action')
        with store.db(True,actor=name) as db:
            current=session_user(db,token)
            if not current: return self.send_data({'error':'Sua sessão expirou. Acesse sua conta.'},401)
            authorize(self.command,'/api/account-admin',current,payload)
            target=payload.get('name')
            if action in ('temporary_password','revoke_sessions') and (not isinstance(target,str) or target==name):
                raise ValueError('Selecione outra conta. Para a sua, use Minha conta.')
            if action in ('temporary_password','revoke_sessions') and not db.execute('SELECT 1 FROM users WHERE name=?',(target,)).fetchone():
                raise ValueError('Conta não encontrada.')
            if action=='overview':
                return self.send_data({'accounts':account_lifecycle.overview(db),'devices':account_lifecycle.devices(db),
                                       'collisions':login_collisions(db)})
            if action=='temporary_password':
                alphabet='ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789'
                temporary='-'.join(''.join(secrets.choice(alphabet) for _ in range(4)) for _ in range(4))
                db.execute('UPDATE users SET hash=? WHERE name=?',(password_hash(temporary),target))
                db.execute('DELETE FROM session WHERE name=?',(target,))
                account_lifecycle.mark_temporary(db,target)
                record_event(db,'Segurança de conta',target,'Gerou senha temporária',None,encode({'validade_horas':24}))
                return self.send_data({'ok':True,'password':temporary,'expires_hours':24})
            if action=='revoke_sessions':
                count=db.execute('DELETE FROM session WHERE name=?',(target,)).rowcount
                record_event(db,'Segurança de sessão',target,'Revogou sessões',None,encode({'quantidade':count}))
                return self.send_data({'ok':True,'revoked':count})
            if action=='pairing':
                code=account_lifecycle.new_pairing(db,payload.get('label'),payload.get('account'),name)
                return self.send_data({'ok':True,'code':code,'minutes':int(account_lifecycle.PAIRING_TTL.total_seconds()//60)})
            if action=='revoke_device':
                return self.send_data({'ok':True,'revoked':account_lifecycle.revoke_device(db,str(payload.get('id','')))})
        raise ValueError('Ação de conta desconhecida.')

    def handle_routine(self,store,token,name,payload):
        from routine_api import handle
        return handle(self,store,token,name,payload)

    def read_state(self,store,name,role,grants,user,token=None):
        with store.db() as db:
            # Permissions and the cached payload belong to the same SQLite read snapshot.
            if token is not None:
                user=session_user(db,token)
                if not user:
                    return self.send_data({'error':'Sua sessão expirou. Acesse sua conta.'},401)
                if account_lifecycle.policy(db,user['name'])['must_change']:
                    return self.send_data({'error':'Troque a senha temporária para continuar.','must_change':True},403)
                name,role=user['name'],user['role']
                grants=authorize('GET','/api/state',user,{})
            admin=role=='administrador'
            access=account_access(user,grants)
            pages=access['pages']
            users_admin=admin and 'settings' in pages and 'users' in grants
            planning_role=role in PLANNING_ROLES
            catalog_visible='settings' in pages
            can_read_absences=catalog_visible and planning_role and 'config' in grants
            can_plan=planning_role and any(page in pages for page in PLAN_PAGES) and bool({'plan','approve'}&set(grants))
            state_cache=getattr(self.server,'state_cache',None)
            observed_at=datetime.now(timezone.utc)
            state_key=state_read_cache.key(db,user,observed_at) if state_cache else None
            cached=state_cache.get(state_key) if state_cache else None
            if cached is not None:
                delta=getattr(self.server,'state_delta',None)
                if token and delta and self.headers.get('X-PCM-Delta')=='1':
                    return self.send_data(delta.envelope(token,cached,self.headers.get('X-PCM-State-Base','')))
                return self.send_data(cached,conditional=True)
            config,rev=store.config(db)
            base,history=store.baselines(db)
            tasks=store.tasks(db,include_archived=True)
            active_tasks=[row for row in tasks if not row.get('archived')]
            actual=store.actual(db)
            readiness=fleet_readiness.listing(db,active_tasks,actual,datetime.now(OFFICE_TZ).replace(tzinfo=None).isoformat()) if set(pages)&{'actions','curve','office'} else {}
            if 'actions' not in pages or role=='tv':
                readiness={fleet:{'release_status':record['release_status'],'checks':record.get('checks',{})} for fleet,record in readiness.items()}
            snapshot=[base['id'] if base else None,sum(a['version'] for a in actual.values())]
            positions=latest_positions(db)
            observed_at=datetime.now(timezone.utc)
            plan=base['plan'] if base else None
            boxes=config['resources']['boxes']
            raw_config=config
            projection_cache=getattr(self.server,'projection_cache',None)
            build_projection=lambda:live_agenda.project(store,db,raw_config,observed_at,plan)
            config=projection_cache.get(store,db,rev,base['id'] if base else None,observed_at,build_projection) if projection_cache else build_projection()
            op_plan=operational_agenda.operation_plan(config,plan)
            exec_plan=operational_agenda.execution_plan(config,plan)
            displayed=displayed_positions(active_tasks,exec_plan,actual,positions,boxes,observed_at)
            cache=getattr(self.server,'visit_cache',None)
            visits=cache.get((store.identity(db),base['id'],rev),lambda:planned_box_visits(plan)) if cache and base else planned_box_visits(plan)
            op_visits=planned_box_visits(op_plan) if operational_agenda.get(config)['enabled'] else visits
            next_entries,box_risks=project_box_entries(op_plan,boxes,positions,observed_at,displayed=displayed,visits=op_visits)
            occupancy=physical_registry.projected(db,displayed)
            box_queue=entry_queue(op_plan,active_tasks,actual,occupancy,observed_at,limit=None)
            pressure=box_pressure(op_plan,active_tasks,actual,occupancy,boxes,observed_at,entries=box_queue)
            prioritize_queue(pressure,config)
            admission=operational_admission(box_admission(active_tasks,op_plan,actual,positions,occupancy,boxes,observed_at),pressure,active_tasks,boxes)
            admission,entry_holds=staffed_admission(db,active_tasks,op_plan,actual,positions,occupancy,config,observed_at,admission,execution_plan=exec_plan)
            from unified_admission import pressure_view
            pressure=pressure_view(pressure,admission,occupancy)
            display_plan=live_agenda.display_queue_plan(raw_config,plan,actual,occupancy,observed_at,op_plan)
            if display_plan is not op_plan:
                box_queue=entry_queue(display_plan,active_tasks,actual,occupancy,observed_at,limit=None)
            # Expose waiting demand even when its new operational slot is not yet released.
            for box, queue in box_queue.items():
                priority=operational_agenda.get(raw_config).get('priorities',{})
                ranks={e['planned_id']:e['rank'] for e in admission.get(box,{}).get('operational',[])}
                queue.sort(key=lambda item: (not item['ready'],not item.get('awaiting_entry'),ranks.get(item.get('planned_id'),999999),not item['late'],-priority.get(item['fleet'],0)))
                valid={r['fleet'] for r in admission.get(box,{}).get('operational',[])}
                for item in queue:
                    if item['fleet'] not in valid and item['ready'] and item['late'] and not item.get('awaiting_entry'):
                        item['needs_reservation']=True
            import reform_queue
            queue_clock=observed_at.astimezone(OFFICE_TZ).isoformat(timespec='minutes')[:16]
            reform_waits=reform_queue.valid_records(reform_queue.listing(db),active_tasks,actual,config,queue_clock,occupancy)
            box_queue,pressure=reform_queue.project_views(box_queue,pressure,admission,occupancy,
                reform_waits,active_tasks,actual,config,queue_clock)
            limits=scope.limits_for(user,config,tasks,(plan or {}).get('rows',[]))
            queue_followup={}
            if set(pages).intersection(WORK_PAGES):
                can_enqueue='edit' in grants and role!='tv' and not dict(user).get('device_readonly')
                queue_followup=reform_queue.project_followup(active_tasks,actual,config,queue_clock,occupancy,
                    reform_waits,box_queue,admission,op_plan,exec_plan,can_edit=can_enqueue,
                    allows=limits.allows if limits is not None else None)
            reserved=reserved_stays(active_tasks,exec_plan,actual,positions,boxes,observed_at)
            references=baseline_release_references(plan,positions,observed_at,visits=visits)
            # Read-only: registered current visit, measured with the approved working calendar.
            wall=observed_at.astimezone(OFFICE_TZ).replace(tzinfo=None)
            permanence=box_time.current_box_permanence(plan,(),config['calendar'],wall,
                visits=visits,readings=physical_visits.read(db,wall))
            permanence=stable_permanence(permanence)
            # R1 (12.6): conclusão não move a frota; a retirada física pendente fica visível com prazo de alerta.
            pending_exits=box_pending_exits(active_tasks,actual,positions,boxes,observed=observed_at,plan=plan,
                                            grace_hours=targets.current(raw_config)['exit_grace_hours'])
            box_activity_hours=activity_hours.by_fleet_box(active_tasks,actual,plan,config,observed_at.astimezone(OFFICE_TZ).replace(tzinfo=None))
            substitutions=[dict(id=r['id'],baseline=r['baseline_id'],planned_id=r['planned_id'],
                replacement_fleet=r['replacement_fleet'],location_id=r['location_id'],**json.loads(r['data']))
                for r in db.execute('SELECT * FROM substitution ORDER BY id DESC')]
            structure=store.maintenance_structure(db)
            titles={}
            for stage in structure:
                titles.setdefault(stage['cls'],{})[stage['stage']]=stage['activity']
            own=db.execute('SELECT id FROM planning_scenario WHERE owner=?',(name,)).fetchone() if can_plan else None
            if base and not can_read_absences:
                base={**base,'plan':public_availability(base['plan'])}
            plant=office_catalog.plant_of(config)
            config={**config,'resources':{**config['resources'],'boxes':office_catalog.box_defaults(boxes,plant)}}
            config={**config,'targets':targets.current(config),'operational_policy':operational_policy.policy(config)}
            execution_context=execution_log.execution_context(config)
            actual={key:{**record,**execution_log.summarize(record,config,observed_at.astimezone(OFFICE_TZ).replace(tzinfo=None),context=execution_context)}
                    for key,record in actual.items()}
            exception_tasks={row['id']:row for row in tasks}
            for key,record in actual.items():
                if record.get('precedence_exception') and key in exception_tasks:
                    record['precedence_exception_status']=precedence_exception.describe(exception_tasks[key],record,
                        observed_at.astimezone(OFFICE_TZ).replace(tzinfo=None).isoformat(timespec='minutes'))
            public_config={k:v for k,v in config.items() if k!=operational_agenda.KEY}
            finance_links={r['id']:r for r in financial_sources.listing(db,tasks,fleets=known_fleets(config,tasks,()))} if 'finance' in pages else {}
            state=dict(config=public_config if can_read_absences else public_availability(public_config),revision=rev,tasks=active_tasks,
               database_id=store.identity(db),fleet_readiness=readiness,reform_queue=reform_waits,
               reform_queue_followup=queue_followup,impediment_catalog=execution_fields.impediment_catalog(config),
               draft_id=own['id'] if own else None, plant=plant,plant_default=office_catalog.DEFAULT_PLANT,plant_options=dict(fixtures=office_catalog.FIXTURES,fonts=list(office_catalog.FONTS),unlinked=office_catalog.UNLINKED),
               layout=look.current(config),layout_defaults=look.DEFAULT_LAYOUT,layout_options=look.OPTIONS,office_icons=office_catalog.ICONS,office_models=office_catalog.MODELS,office_assets=office_assets.listing(db),
               office_box_aliases=office_catalog.ALIASES,
               archived_tasks=[row for row in tasks if row.get('archived')] if can_read_absences else [],
               baseline=base,history=history if admin and ('plano-aprovado' in pages or 'history' in pages) else [],
               planning_resources_changed=bool(can_plan and plan and planning.resources_changed(plan,config['resources'])),
               planning_calendar_changed=bool(can_plan and plan and planning.calendar_changed(plan,config['calendar'])),
               actual=actual,operation_blockers=operation_blockers(active_tasks,actual,observed_at),
               snapshot=snapshot,positions=positions,box_positions=occupancy,substitutions=substitutions,
               replan_requests=replan.listing(db),
               maintenance_structure=structure if catalog_visible else [],activity_titles=titles,
               planning_candidates=planning.candidates(db,name) if can_plan and admin and 'approve' in grants else [],
               specialty_options=standards.unique_list(standards.specialty_name(name)
                   for name in standards.sector_names(config,structure)) if catalog_visible else [],
               specialty_aliases=standards.SPECIALTY_ALIASES,
               box_next_entries=next_entries,box_queue=box_queue,box_pressure=pressure,box_admission=admission,entry_staff={k:r['people'] for k,r in entry_holds.items()},box_reserved=reserved,box_pending_exits=pending_exits,box_risks=box_risks,box_release_references=references,box_permanence=permanence,box_activity_hours=box_activity_hours,
               finance=[dict(id=r['id'],activity=r['activity'],**json.loads(r['data']),reconciliation=finance_links.get(r['id'])) for r in db.execute('SELECT * FROM finance')] if 'finance' in pages else [],
               today=str(today()),user=name,role=role,grants=grants,**access,users=[],
               user_names={u['name']:u['display'] for u in db.execute("SELECT name,display FROM users WHERE display<>''")})
            state['effective_operations']=operational_permissions.describe(grants,role=role,pages=pages,scopes=scope.summary(user['scope']))
            state['operational_permission_rules']=dict(labels=operational_permissions.LABELS,inherited=operational_permissions.LEGACY,
                parent_labels=operational_permissions.PARENT_LABELS,work_pages=['actions','office','week','curve','gantt'])
            office_now=datetime.now(OFFICE_TZ).replace(tzinfo=None)
            promises=commitment.latest(db,actual,today())
            rows=plan['rows'] if plan else []
            stale=freshness.stale_stages(rows,actual,plan['calendar'],office_now,config['targets']['stale_hours'],promises) if plan else []
            state.update(commitments=list(promises.values()),stale_updates=stale,
                         delay_stages=freshness.delay_stages(rows,tasks,actual,promises,stale,office_now) if plan else [])
            if can_read_absences:
                state['mail']=mailer.public(db)
                state['config_sections']=config_sections.fingerprints(raw_config)
            if 'config' in grants and 'layout' in pages:
                state['layout_base']=config_sections.fingerprint(look.current(raw_config))
            if 'config' in grants and 'plant' in pages:
                state['plant_base']=plant_edit_base(raw_config)
            if users_admin:
                state['users']=[dict(name=u['name'],display=u['display'],role=u['role'],active=u['active'],
                    permissions=json.loads(u['permissions']),scope=scope.summary(u['scope']),**account_access(u),
                    effective_operations=operational_permissions.describe(json.loads(u['permissions']),role=u['role'],pages=account_access(u)['pages'],scopes=scope.summary(u['scope'])))
                    for u in db.execute('SELECT name,display,role,permissions,active,scope,access FROM users ORDER BY name')]
                state['access_profiles']={profile:dict(pages=allowed,defaults=default_pages(profile,PERMISSIONS[profile]),
                    permissions=PERMISSIONS[profile],utilities=UTILITIES) for profile,allowed in ROLE_PAGES.items()}
            state=scope.state_view(state,limits) if limits else state
            if set(pages)&{'week','office','curve','actions','gantt'}:
                if 'week' in pages:
                    state['shift_events']=shift_events.recent(db,observed_at,limits.allows if limits else lambda fleet:True,
                        {box['id']:box['name'] for box in config['resources']['boxes']})
                state['operational_agenda']=operational_agenda.public(config,limits.allows if limits else lambda f:True, include_cc=not limits)
                state['agenda_commitments']=agenda_adherence.history(db,raw_config,actual,plan,limits.allows if limits else lambda f:True)
                state['routine_orders']=[o for o in routine.public_orders(db,config,observed_at,operational_agenda.plan(config) if operational_agenda.get(config)['enabled'] else plan or {},can_cost=admin and 'finance' in grants and bool({'costs','finance'}&set(pages)),restricted=bool(limits)) if not limits or limits.allows(o['fleet'])]
                import cost_center
                state['cost_centers']=[] if limits else cost_center.centers(db)
                state['cc_services']=[] if limits else cost_center.public(db,observed_at)
                from operational_context import project_fleets
                state['operational_context']=project_fleets({**state['config'],operational_agenda.KEY:state['operational_agenda']},
                    state['tasks'],state['actual'],state['box_positions'],state['reform_queue'],state['routine_orders'],
                    observed_at.astimezone(OFFICE_TZ).replace(tzinfo=None).isoformat(timespec='seconds'))
                if can_plan and plan and (planning.resources_changed(plan,config['resources']) or planning.calendar_changed(plan,config['calendar'])):
                    state['resource_review']=resource_review.future_conflicts(config,plan,actual,office_now,limits.allows if limits else lambda fleet:True)
            # Compute after permission filtering; do not expose other fleets through derived insights.
            if set(pages)&{'week','office','curve'}:
                import operational_insights
                state['delivery_projection']=operational_insights.delivery(state,observed_at)
                state['queue_forecast']=operational_insights.queue(state,observed_at)
            if admin and 'settings' in pages and 'config' in grants:
                import operational_insights
                if 'routine_orders' not in state:
                    state_for_diagnosis={**state,'routine_orders':[o for o in routine.public_orders(db,config,observed_at,op_plan or {},restricted=bool(limits)) if not limits or limits.allows(o['fleet'])],
                                         'operational_agenda':operational_agenda.public(config,limits.allows if limits else lambda f:True,include_cc=not limits)}
                else:state_for_diagnosis=state
                if not limits and 'cc_services' not in state_for_diagnosis:
                    import cost_center
                    state_for_diagnosis={**state_for_diagnosis,'cc_services':cost_center.public(db,observed_at)}
                state['operational_diagnostics']=operational_insights.diagnostics(state_for_diagnosis,observed_at)
            if role not in BASELINE_NAMED_ROLES:
                state['baseline']=operational_state.baseline_reference(state.get('baseline'))
            if state_cache:
                state_cache.put(state_key,state)
            delta=getattr(self.server,'state_delta',None)
            if token and delta and self.headers.get('X-PCM-Delta')=='1':
                return self.send_data(delta.envelope(token,state,self.headers.get('X-PCM-State-Base','')))
            return self.send_data(state,conditional=True)

    def read_history(self,store,path,url,pages,can_cost=False,admin=True):
        params=parse_qs(url.query)
        hidden=hidden_entities(pages,admin)+(() if can_cost else (COST_ORDER_REVIEW_ENTITY,))
        with store.db() as db:
            if path.endswith('/detail'):
                event_id=int(params.get('id',['0'])[0])
                row=db.execute('SELECT * FROM audit_event WHERE id=?',(event_id,)).fetchone()
                if not row or row['entity'] in hidden:
                    return self.send_data({'error':'Evento não encontrado.'},404)
                event=dict(row)
                for field in ('before_data','after_data'):
                    event[field]=json.loads(event[field]) if event[field] else None
                    if event['entity']=='Ordem de manutenção de rotina' and not can_cost and isinstance(event[field],dict):
                        event[field].pop('costs_cents',None)
                if event['entity']=='Importação de custos' and (event['after_data'] or {}).get('tipo')=='order_review':
                    return self.send_data({'error':'Evento não encontrado.'},404)
                return self.send_data(event)
            visibility=("entity NOT IN ("+','.join("'"+name+"'" for name in hidden)+")",) if hidden else ()
            visibility+=("(entity<>'Importação de custos' OR COALESCE(json_extract(after_data,'$.tipo'),'')<>'order_review')",)
            where, values = list(visibility), []
            for field in ('actor','entity','action'):
                value=params.get(field,[''])[0]
                if value:
                    where.append(field+'=?')
                    values.append(value)
            period={}
            for field in ('from','to'):
                value=params.get(field,[''])[0]
                if not value:
                    continue
                try:
                    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',value):
                        raise ValueError
                    period[field]=datetime.fromisoformat(value).replace(tzinfo=OFFICE_TZ)
                    boundary=period[field]+timedelta(days=1) if field=='to' else period[field]
                    values.append(boundary.astimezone(timezone.utc).isoformat(timespec='seconds'))
                except (ValueError,OverflowError) as exc:
                    raise ValueError('Informe datas válidas no filtro do histórico.') from exc
                where.append('stamp<?' if field=='to' else 'stamp>=?')
            if 'from' in period and 'to' in period and period['from']>period['to']:
                raise ValueError('A data final deve ser igual ou posterior à inicial.')
            reference=params.get('reference',[''])[0].strip()
            if reference:
                if len(reference)>120:
                    raise ValueError('Use até 120 caracteres na referência.')
                where.append('instr(lower(record_key),lower(?))>0')
                values.append(reference)
            cursor=int(params.get('before',['0'])[0])
            if cursor:
                where.append('id<?')
                values.append(cursor)
            sql='SELECT id,actor,stamp,entity,record_key,action FROM audit_event'
            sql+=(' WHERE '+' AND '.join(where)) if where else ''
            events=[dict(row) for row in db.execute(sql+' ORDER BY id DESC LIMIT 51',values)]
            options={field:[row[field] for row in db.execute(
                'SELECT DISTINCT '+field+' FROM audit_event WHERE '+' AND '.join(visibility)+' ORDER BY '+field)] for field in ('actor','entity','action')}
            return self.send_data(dict(events=events[:50],next=events[49]['id'] if len(events)>50 else None,options=options))

    @excel_slot_reply
    def excel_catalog(self,store,path,name,token,payload,size):
        importing=path=='/api/excel-import'
        data=self.read_body(size,'O arquivo chegou incompleto. Selecione-o novamente.')
        raw_sections=self.headers.get('X-Excel-Sections')
        sections=catalog_ops.select_sections(raw_sections.split(',') if raw_sections is not None else None,
                                             catalog_ops.IMPORT_SECTIONS)
        fingerprint=hashlib.sha256(','.join(sections).encode()+b'\0'+data).hexdigest()
        reviewed=self.headers.get('X-Excel-Review','')
        stale={'error':'A planilha, a seleção ou os cadastros mudaram. Analise o arquivo novamente.'}
        if importing and reviewed.rpartition('.')[2]!=fingerprint:
            return stale,409
        catalog=review_excel(data,lambda workbook:read_catalog(workbook,sections))
        error=None
        with store.db(importing,actor=name) as db:
            config,rev=store.config(db)
            session=session_user(db,token)
            if not session:
                return {'error':'Sua sessão expirou. Acesse sua conta.'},401
            authorize(self.command,path,session,payload)
            if importing and reviewed!=f'{rev}.{fingerprint}':
                return stale,409
            try:
                settings,changed,totals,changed_structure=prepare_catalog(
                    store,db,config,catalog,validate_config,validate_structure_dependencies,
                    today().isoformat(),latest_positions(db),sections=sections)
            except ValueError as exc:
                error=str(exc)
            if importing:
                if error:
                    raise ValueError(error)
                save_excel_catalog(db,config,settings,changed,changed_structure)
                result={'ok':True,'totals':totals}
            else:
                result={'catalog':{'error':error} if error else {
                    'review':f'{rev}.{fingerprint}','totals':totals,'fleets':len(catalog['equipment']),
                    'sections':sections}}
        return result,200

    def read_costs(self,store,user):
        import indicator_queries
        return self.send_data(indicator_queries.financial_report(store,user,today()),conditional=True)

    def cost_order_reviews(self,store,path,token,user,payload):
        import cost_order_review
        from indicator_queries import cost_order_reviews
        editing=self.command=='POST'
        with store.db(editing,actor=user['name']) as db:
            if editing:
                user=session_user(db,token)
                if not user:
                    return self.send_data({'error':'Sua sessão expirou. Acesse sua conta.'},401)
                authorize(self.command,path,user,payload)
            review=cost_order_reviews(db,store,user,today())
            result=cost_order_review.apply(db,payload,review,user['name'],now()) if editing else review
        return self.send_data(result)

    def transfer_config(self,store,path,token,name,payload):
        if self.command=='GET':
            with store.db() as db:
                package=config_package.export(db,store,now())
            content=encode(package).encode()
            self.send_response(200)
            self.send_header('Content-Type','application/json; charset=utf-8')
            self.send_header('Content-Disposition',f'attachment; filename="PCM-configuracao-{today()}.json"')
            self.send_header('Cache-Control','no-store')
            self.send_header('Content-Length',str(len(content)))
            self.end_headers()
            return self.write_body(content)
        action=payload.get('action')
        if action not in ('review','apply'):
            raise ValueError('Escolha revisar ou aplicar o pacote.')
        applying=action=='apply'
        with store.db(applying,actor=name) as db:
            current=session_user(db,token)
            if not current:
                return self.send_data({'error':'Sua sessão expirou. Acesse sua conta.'},401)
            authorize(self.command,path,current,payload)
            if scope.restricted(current):
                raise PermissionError('A transferência exige acesso à base completa.')
            config,_=store.config(db)
            positions=occupied_positions(db,store,config)
            validators=(validate_config,structure_data,validate_structure_dependencies,task_data,equipment_data)
            try:
                result,changes=config_package.review(db,store,payload.get('package'),validators,positions,str(today()))
            except (TypeError,KeyError,AttributeError,IndexError) as error:
                raise ValueError('O pacote possui campos ausentes ou inválidos.') from error
            if applying:
                if payload.get('confirmed') is not True or payload.get('review')!=result['review']:
                    raise planning.Conflict('A base ou o pacote mudou. Revise a importação novamente.')
                if result['changed']:
                    directory=store.path.resolve().parent/'backups'
                    directory.mkdir(exist_ok=True)
                    filename='antes-importar-configuracao-'+datetime.now(OFFICE_TZ).strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(3)+'.sqlite3'
                    store.backup(directory/filename)
                    config_package.apply(db,changes)
                    result['backup']=filename
                    record_event(db,'Cadastros','Pacote de configuração','Importou',None,encode(result))
        return self.send_data(result)

    def maintain_data(self,store,path,token,name,payload):
        database=store.path.resolve()
        action=payload.get('action')
        if action not in ('review','clean'):
            raise ValueError('Selecione uma ação de manutenção válida.')
        try:
            if action=='review':
                review,_=data_maintenance.review(database,payload.get('ids'))
                return self.send_data(review)
            if payload.get('confirmed') is not True:
                raise ValueError('Confirme a retirada dos arquivos selecionados.')
            with store.db(True,actor=name) as db:
                user=session_user(db,token)
                if not user:
                    return self.send_data({'error':'Sua sessão expirou. Acesse sua conta.'},401)
                authorize(self.command,path,user,payload)
                result=data_maintenance.clean(database,payload.get('ids'),payload.get('review'))
                if result['removed']:
                    record_event(db,'Manutenção da base','Arquivos locais','Retirou',None,
                                 encode(dict(arquivos=[item['id'] for item in result['removed']],bytes=result['size'])))
        except data_maintenance.StaleReview as issue:
            raise planning.Conflict(str(issue)) from None
        return self.send_data(result)

    @excel_slot_reply
    def cost_upload(self,store,path,name,token,payload,size):
        importing=path=='/api/cost-import'
        url = None
        if payload.get('source') == 'saved_link':
            with store.db() as db:
                url = data_sources.cost_link(db)
            data = data_sources.fetch({'mode': 'link', 'url': url})
        else:
            data=self.read_body(size,'O arquivo chegou incompleto. Selecione-o novamente.')
        reading=review_excel(data,costs.read_workbook)
        requested=self.headers.get('X-Cost-Mode','auto')
        if requested not in ('auto','snapshot'): raise ValueError('Modo de importação inválido.')
        if requested=='snapshot' and reading['mode']!='balance': reading['mode']='snapshot'
        digest=hashlib.sha256(data).hexdigest()
        with store.db(importing,actor=name) as db:
            session=session_user(db,token)
            if not session:
                return {'error':'Sua sessão expirou. Acesse sua conta.'},401
            authorize(self.command,path,session,payload)
            config,revision=store.config(db)
            tasks=store.tasks(db,include_archived=True)
            base,_=store.baselines(db)
            rows=base['plan']['rows'] if base else []
            if url is not None and data_sources.cost_link(db) != url:
                return {'error':'A fonte de custos mudou. Analise o link novamente.'},409
            summary=costs.review(db,reading,known_fleets(config,tasks,rows),tasks,rows)
            review_digest=hashlib.sha256((digest+encode(summary)+(url or '')).encode()).hexdigest()
            token_review=costs.review_token(db,review_digest,revision)
            if importing:
                if self.headers.get('X-Cost-Review')!=token_review:
                    return {'error':'A planilha ou a base de custos mudaram. Analise o arquivo novamente.'},409
                costs.import_lines(db,reading,name,now(),digest,summary)
                result={'ok':True,'summary':summary}
            else:
                result={'costs':dict(summary,review=token_review)}
        return result,200

    @excel_slot_reply
    def reliability_upload(self,store,path,name,token,payload,size):
        """Planilha de O.S. para os indicadores de confiabilidade: conferência e depois importação."""
        importing=path=='/api/reliability-import'
        data=self.read_body(size,'O arquivo chegou incompleto. Selecione-o novamente.')
        reading=review_excel(data,reliability.read_workbook)
        digest=hashlib.sha256(data).hexdigest()
        with store.db(importing,actor=name) as db:
            session=session_user(db,token)
            if not session:
                return {'error':'Sua sessão expirou. Acesse sua conta.'},401
            authorize(self.command,path,session,payload)
            if scope.restricted(session):
                raise PermissionError('A importação de confiabilidade exige acesso ao escopo completo da fonte.')
            summary=reliability.review(db,reading)
            token_review=reliability.review_token(digest,summary)
            if importing:
                if self.headers.get('X-Reliability-Review')!=token_review:
                    return {'error':'A planilha ou as O.S. guardadas mudaram. Analise o arquivo novamente.'},409
                batch=reliability.import_orders(db,reading,name,now(),digest,summary)
                record_event(db,'Ordens de serviço (confiabilidade)',str(batch),'Importou',None,
                             encode({k:summary[k] for k in ('sheet','rows','inserted','updated','unchanged','skipped')}))
                return {'ok':True,'summary':summary},200
        return {'review':dict(summary,token=token_review)},200

    def reliability_report(self,store,payload,user):
        import indicator_queries
        observed=datetime.now(OFFICE_TZ).replace(tzinfo=None,second=0,microsecond=0)
        return self.send_data(indicator_queries.reliability_report(store,user,payload,observed))

    def reliability_write(self,store,path,name,payload,token):
        with store.db(True,actor=name) as db:
            current=session_user(db,token)
            if not current:
                return self.send_data({'error':'Sua sessão expirou. Acesse sua conta.'},401)
            authorize(self.command,path,current,payload)
            if scope.restricted(current):
                raise PermissionError('Os critérios e a cobertura de confiabilidade são corporativos e exigem acesso ao escopo completo.')
            if path=='/api/reliability-clear':
                if payload.get('confirmed') is not True:
                    raise ValueError('Confirme a exclusão das O.S. importadas.')
                removed=reliability.clear(db)
                record_event(db,'Ordens de serviço (confiabilidade)','Todas','Excluiu',encode({'quantidade':removed}),None)
                result={'ok':True,'removed':removed}
            else:
                before=reliability.settings(db)
                saved=reliability.save_settings(db,payload.get('settings'))
                record_event(db,'Confiabilidade · critérios','Critérios','Alterou',encode(before),encode(saved))
                result={'ok':True,'settings':saved}
        return self.send_data(result)

    def data_source(self,store,name,payload):
        """Fonte automática das planilhas (OneDrive/SharePoint): consultar, configurar e buscar agora."""
        action=payload.get('action','list')
        dataset=payload.get('dataset')
        if action=='save':
            with store.db(True,actor=name) as db:
                before=next((x['config'] for x in data_sources.listing(db) if x['dataset']==dataset),None)
                result=data_sources.save(db,dataset,payload.get('config'))
                after=next(x['config'] for x in result if x['dataset']==dataset)
                def audit_config(config):
                    if not config or not config.get('url'):
                        return config
                    return {**config, 'url': 'Link cadastrado', 'url_sha256': hashlib.sha256(config['url'].encode()).hexdigest()}
                record_event(db,'Fonte automática de planilha',str(dataset),'Alterou',encode(audit_config(before)) if before else None,encode(audit_config(after)))
                runs=data_sources.recent_runs(db)
            return self.send_data({'sources':result,'runs':runs})
        if action=='run':
            if dataset not in data_sources.DATASETS: raise ValueError('Conjunto de dados desconhecido.')
            status=data_sources.run(store,dataset,force=True,slot=self.excel_slot,background=payload.get('background') is True)
            with store.db() as db:
                return self.send_data({'status':status,'sources':data_sources.listing(db),'runs':data_sources.recent_runs(db)})
        with store.db() as db:
            return self.send_data({'sources':data_sources.listing(db),'intervals':list(data_sources.INTERVALS),'runs':data_sources.recent_runs(db)})

    def mail_test(self,store,payload,actor):
        """Diagnóstico de e-mail passo a passo, envio de teste para qualquer endereço e prévia do conteúdo."""
        action=payload.get('action')
        if action=='reconcile':
            if not mailer.LOCK.acquire(blocking=False):
                raise planning.Conflict('Há um envio em andamento. Aguarde a confirmação antes de conciliar.')
            try:
                with store.db(True,actor=actor) as db:
                    mailer.reconcile_delivery(db,payload)
            finally:
                mailer.LOCK.release()
            return self.send_data({'ok':True})
        if action=='preview':
            kind=payload.get('kind')
            if kind not in mailer.REPORTS:
                raise ValueError('Escolha o envio para a prévia.')
            address = payload.get('recipient')
            groups = None
            if address:
                with store.db() as db:
                    settings,_ = mailer.load(db)
                recipient = next((r for r in settings['recipients'] if r['email']==address),None)
                if not recipient or not (recipient.get('groups') or recipient.get('corporate')):
                    raise ValueError('O destinatário precisa de um escopo autorizado.')
                groups = recipient['groups']
            return self.send_data(mailer.preview(store,kind,groups))
        if action not in ('diagnose','send'):
            raise ValueError('Escolha o teste.')
        if action=='send' and getattr(self.server,'environment','producao')=='homologacao':
            raise PermissionError('Envio de e-mail desativado no ambiente de homologação.')
        to=standards.squash(payload.get('email'))
        if to and not mailer.EMAIL.fullmatch(to):
            raise ValueError('Informe um e-mail válido para o teste.')
        if action=='send' and not to:
            raise ValueError('Informe o e-mail que vai receber o teste.')
        with store.db() as db:
            settings,_=mailer.load(db)
        steps=mailer.diagnose(settings,to,send=action=='send')
        ok=all(item['ok'] for item in steps)
        if action=='send':
            with store.db(True,actor='Sistema') as db:
                db.execute('INSERT INTO mail_log(stamp,kind,recipient,subject,status,detail) VALUES(?,?,?,?,?,?)',
                           (mailer.utc_stamp(),'test',to,'Teste de envio do PCM','sent' if ok else 'failed',
                            '' if ok else next((item['detail'] for item in steps if not item['ok']),'')[:300]))
        return self.send_data({'ok':ok,'steps':steps})

    def cost_write(self,store,path,name,token,payload):
        with store.db(True,actor=name) as db:
            session=session_user(db,token)
            if not session:
                return self.send_data({'error':'Sua sessão expirou. Acesse sua conta.'},401)
            authorize(self.command,path,session,payload)
            if path=='/api/cost-clear':
                if payload.get('confirmed') is not True:
                    raise ValueError('Confirme a exclusão dos custos importados.')
                result={'ok':True,'removed':costs.clear_lines(db,name,now())}
            else:
                config,_=store.config(db)
                tasks=store.tasks(db,include_archived=True)
                base,_=store.baselines(db)
                if payload.get('action')=='approve_financial':
                    if session['role']!='administrador' or not {'finance','approve'}.issubset(json.loads(session['permissions'])) or scope.restricted(session):
                        raise PermissionError('Aprovação financeira exige administrador sem restrição de grupo e permissões de finanças e aprovação.')
                    import finance_integrity
                    independent_budget=payload.get('budget_window') is not None or payload.get('budget_days') is not None
                    if not independent_budget and payload.get('physical_id')!=(base['id'] if base else None):
                        raise ValueError('A baseline física mudou. Atualize a página.')
                    current_budget={r['fleet']:r['amount'] for r in db.execute('SELECT fleet,amount FROM cost_plan')}
                    if payload.get('expected_budget')!=current_budget: raise ValueError('O orçamento de trabalho mudou. Atualize a página.')
                    ident=finance_integrity.approve(db,base,name,now(),stage_values=payload.get('stage_values'),expected=payload.get('expected'),
                        budget_days=payload.get('budget_days'),budget_window=payload.get('budget_window'),budget_reason=payload.get('budget_reason',''))
                    result={'ok':True,'id':ident}
                else:
                    values=payload.get('values')
                    expected=payload.get('expected_values')
                    if expected is not None:
                        if not isinstance(values,dict) or len(values)>costs.MAX_PLAN_VALUES or not isinstance(expected,dict) or expected.keys()!=values.keys():
                            raise ValueError('Confira os valores de origem do orçamento.')
                        if payload.get('database_id')!=store.identity(db):
                            raise planning.Conflict('A base mudou. Confira o orçamento da base atual antes de salvar.')
                        current={r['fleet']:r['amount'] for r in db.execute('SELECT fleet,amount FROM cost_plan')}
                        if any(current.get(fleet)!=value for fleet,value in expected.items()):
                            raise planning.Conflict('O orçamento de trabalho mudou. Compare os valores antes de salvar.')
                    saved=costs.save_plans(db,values,known_fleets(config,tasks,base['plan']['rows'] if base else []),name,now())
                    result={'ok':True,'saved':saved}
        # A resposta só sai depois de gravar: quem pede os custos logo em seguida já enxerga a mudança.
        return self.send_data(result)

    @staticmethod
    def scenario_scope(db, store, config, payload):
        tasks=store.tasks(db)
        base,_=store.baselines(db,labels=True)
        plan=base['plan'] if base else None
        reprogram=payload.get('action')=='resequence'
        if reprogram and (not base or payload.get('baseline')!=base['id']):
            raise planning.Conflict('Atualize o planejamento aprovado antes de alterar a sequência.')
        rows=(plan['rows'] if reprogram else choose_scope(tasks,payload))
        if not rows:
            raise ValueError('Inclua atividades no escopo para gerar o planejamento.')
        default=planning.approved_sequence(plan) if plan else config.get('fleet_sequence',[])
        available={row['fleet'] for row in tasks+((plan or {}).get('rows') or [])}
        default=planning.saved_group_order(rows, default, config.get('group_sequences', {}))
        order=payload.get('fleet_sequence',[fleet for fleet in default if fleet in available])
        if (not isinstance(order,list) or any(not isinstance(fleet,str) or fleet not in available for fleet in order)
                or len(set(order))!=len(order)):
            raise ValueError('Confira a sequência e as frotas disponíveis no escopo.')
        sequence=planning.sequence_for(rows,order)
        return rows,sequence,base

    def simulation(self,store,name,token,path,payload):
        action=payload.get('action','start')
        if action=='status':
            with store.db() as db:
                job=planning.draft(db,name)
            return self.send_data(self.server.planning.status(job))
        reprogram=None
        with store.db(True,actor=name) as db:
            current=session_user(db,token)
            if not current:
                return self.send_data({'error':'Sua sessão expirou. Acesse sua conta.'},401)
            authorize(self.command,path,current,payload)
            if action=='delete':
                if payload.get('confirmed') is not True:
                    raise ValueError('Confirme o descarte do cenário.')
                planning.discard(db,name,payload.get('id'))
                job={}
            elif action=='cancel':
                job=planning.draft(db,name)
                if not job or job['id']!=payload.get('id') or job['state'] not in planning.RUNNING:
                    raise planning.Conflict('O cenário mudou ou o cálculo já terminou. Atualize o Planejamento.')
                job['state']='cancelling'
                planning.save(db,job)
            elif action in ('start','resequence'):
                config,rev=store.config(db)
                if 'revision' in payload and payload['revision']!=rev:
                    raise planning.Conflict('Os cadastros mudaram. Atualize o escopo para gerar outro cenário.')
                rows,sequence,base=self.scenario_scope(db,store,config,payload)
                prior_plan=base['plan'] if base else {}
                allow_late=payload.get('allow_late',prior_plan.get('allow_late',False)) is True
                default_priority=base['plan'].get('prioritize_box_release',False) if action=='resequence' else False
                prioritize_box_release=payload.get('prioritize_box_release',default_priority) is True
                preparation=preparation_stages(store,db)
                clock=datetime.now(OFFICE_TZ)
                observed=clock.replace(tzinfo=None)
                mode,shift,mark='registered',None,None
                resources_changed=False
                if action=='resequence':
                    actual=store.actual(db)
                    positions=latest_positions(db)
                    mark=planning.execution_mark(rows,actual,positions)
                    approved=base['plan']
                    resources_changed=(planning.resources_changed(approved,config['resources']) or
                                       planning.calendar_changed(approved,config['calendar']))
                    plan={**approved,'rows':rows,'resources':staffing_resources(config['resources']),
                          'calendar':config['calendar']}
                    occupied=displayed_positions(rows,approved,actual,positions,approved['resources']['boxes'],clock)
                    reprogram=dict(plan=plan,previous_plan=approved,actual=actual,
                                   history=store.progress_history(db,{row['id'] for row in rows}),
                                   observed=observed,occupied={fleet:pos['box'] for fleet,pos in occupied.items() if pos['box']})
                    tasks=rows
                    start,end=planning.planning_dates(rows,observed.date(),not_before=observed.date())
                else:
                    validate_config(config)
                    tasks=store.describe_schedule(db,rows)
                    start,end=planning.planning_dates(tasks,observed.date())
                    if 'start' in payload or 'end' in payload:
                        start,end=day(payload['start']),day(payload['end'])
                        mode=payload.get('window_mode','fixed')
                        tasks,config,shift=planning.prepare_windows(tasks,config,start,mode)
                    schedule(tasks,config['resources'],config['calendar'],start,end,validate_only=True,allow_late=allow_late)
                records=actual if reprogram else store.actual(db)
                fleets={row['fleet'] for row in rows}
                started={row['fleet'] for row in rows if planning.has_execution(records.get(row['id']))}
                inherited={fleet:week for fleet,week in prior_plan.get('fleet_weeks',{}).items()
                           if fleet in fleets and fleet not in started}
                weeks=planning.move_weeks(payload.get('fleet_weeks',inherited),rows,records,observed.date(),end)
                if (reprogram and prior_plan.get('dispatch_version',0)>=1 and weeks==inherited and allow_late==prior_plan.get('allow_late',False) and not resources_changed and not base['plan']['resources'].get('loans') and not routine.planning_reservations(db,config)
                        and prioritize_box_release==base['plan'].get('prioritize_box_release',False)
                        and sequence==planning.sequence_for(rows,planning.approved_sequence(base['plan']))):
                    raise ValueError('Altere os recursos, a posição, a semana de uma frota ou a prioridade da Borracharia para atualizar.')
                ids=payload.get('ids') if action=='start' else [row['id'] for row in rows]
                job=planning.create(db,name,rev,start,end,allow_late,ids,payload.get('replace'),
                                    mode=mode,shift=shift,sequence=sequence,mark=mark,weeks=weeks,
                                    prioritize_box_release=prioritize_box_release)
                job['routine_reservations']=routine.planning_reservations(db,config)
                job['routine_reservations'].extend(routine.uncertain_visits(db,clock,start,end))
                job['routine_fingerprint']=routine.reservation_fingerprint(db,config)
                planning.save(db,job)
            else:
                raise ValueError('Ação de planejamento inválida.')
        if action=='cancel':
            self.server.planning.cancel(job['id'])
        elif action in ('start','resequence'):
            self.server.planning.launch(job,tasks,config,start,end,preparation,reprogram=reprogram)
        return self.send_data(job)

    def send_report(self,store,user,token,url,payload=None):
        if scope.restricted(user):
            raise PermissionError('O relatório completo não está disponível para contas com escopo limitado.')
        if payload is None:
            query=parse_qs(url.query,keep_blank_values=True)
            if 'job' in query:
                return self.read_report_job(store,user,token,query)
            groups=[value for value in query.get('group',[]) if value] or None
            return self.write_report_pdf(*render_weekly_pdf(store,dict(groups=groups)))
        ids=payload.get('ids')
        if not isinstance(ids,list) or any(not isinstance(key,str) or not key for key in ids):
            raise ValueError('Confira as atividades do recorte antes de exportar.')
        observed=reporting.office_now()
        cut=payload.get('cut')
        if not isinstance(cut,str):
            raise ValueError('Confira a data de corte antes de exportar.')
        if day(cut)!=observed.date():
            raise planning.Conflict('A data de corte mudou. Atualize a Curva S antes de baixar o PDF.')
        snapshot=payload.get('snapshot')
        if not isinstance(snapshot,list) or len(snapshot)!=2:
            raise ValueError('Atualize a Curva S antes de baixar o PDF.')
        filters=payload.get('filters',{})
        if not isinstance(filters,dict) or any(
            not isinstance(filters.get(key,''),str) or len(filters.get(key,''))>240
            for key in ('group','class','search')
        ):
            raise ValueError('Confira os filtros da Curva S antes de exportar.')
        options=dict(observed=observed,ids=ids,snapshot=snapshot,filters=filters)
        if payload.get('async') is not True:
            return self.write_report_pdf(*render_weekly_pdf(store,options))
        owner=self.report_job_owner(store,user,token)
        database_id=owner[1]
        if payload.get('database_id')!=database_id:
            raise planning.Conflict('A base mudou. Atualize a Curva S antes de solicitar o relatório.')
        options['database_id']=database_id
        render=functools.partial(render_weekly_pdf,store,options,session=(user['name'],token,database_id))
        try:
            job=report_jobs.jobs.submit(owner,render)
        except report_jobs.QueueFull:
            return self.send_data({'error':'A geração de PDFs está ocupada. Aguarde alguns instantes e tente novamente.'},503)
        return self.send_data(job,202)

    @staticmethod
    def report_job_owner(store,user,token):
        with store.db() as db:
            identity=store.identity(db)
        return store.path.resolve(),identity,user['name'],token_hash(token)

    def read_report_job(self,store,user,token,query):
        owner=self.report_job_owner(store,user,token)
        found=report_jobs.jobs.read(query['job'][0],owner)
        if found is None:
            return self.send_data({'error':'Relatório não encontrado ou expirado. Solicite uma nova geração.'},404)
        status,result=found
        if query.get('download')==['1']:
            if result is None:
                return self.send_data({'error':status.get('error','O relatório ainda está sendo gerado.')},409)
            return self.write_report_pdf(*result)
        return self.send_data(status)

    def write_report_pdf(self,cut,body):
        self.send_response(200)
        self.send_header('Content-Type','application/pdf')
        self.send_header('Content-Disposition',f'attachment; filename="relatorio-semanal-{cut}.pdf"')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.write_body(body)

    def send_actual_times(self,store):
        observed=datetime.now(OFFICE_TZ).replace(tzinfo=None,second=0,microsecond=0)
        with store.db() as db:
            config,_=store.config(db)
            baseline,_=store.baselines(db,labels=True)
            tasks=store.describe_labels(db,store.tasks(db,include_archived=True))
            actual=store.actual(db)
        body=actual_times.render(tasks,actual,baseline,config,observed)
        self.send_response(200)
        self.send_header('Content-Type','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        self.send_header('Content-Disposition',f'attachment; filename="tempos-reais-{observed.date()}.xlsx"')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.write_body(body)

    def send_mail(self,store,payload):
        """Envio manual de e-mail (teste de conexão, relatório semanal ou cobrança), fora de qualquer transação de gravação."""
        action=payload.get('action')
        with store.db() as db:
            settings,_=mailer.load(db)
        if action=='test':
            typed=standards.fold(payload.get('email'))
            address=next((item['email'] for item in settings['recipients'] if item['email'].casefold()==typed),None)
            if not address:
                raise ValueError('Escolha um destinatário cadastrado.')
            error=mailer.send_test(store,address)
            if error:
                raise ValueError('Não foi possível enviar: '+error)
            return self.send_data({'ok':True})
        if action not in mailer.REPORTS:
            raise ValueError('Escolha o envio.')
        if not any(action in item['reports'] for item in settings['recipients']):
            raise ValueError('Nenhum destinatário recebe este envio.')
        return self.send_data({'ok':True,**mailer.send_now(store,action,wait=False)})

    def report_box_time(self,store,payload,user):
        fleets = payload.get('fleets')
        if (not isinstance(fleets,list) or not 1<=len(fleets)<=200
                or any(not isinstance(fleet,str) or not fleet for fleet in fleets)):
            raise ValueError('Selecione até 200 frotas para consultar o tempo nos boxes.')
        fleets = set(fleets)
        with store.db() as db:
            config,_ = store.config(db)
            baseline,_ = store.baselines(db)
            plan = baseline['plan'] if baseline else None
            if scope.restricted(user):
                limits = scope.limits_for(user,config,store.tasks(db,include_archived=True),(plan or {}).get('rows',[]))
                fleets = {fleet for fleet in fleets if limits.allows(fleet)}
            observed = datetime.now(OFFICE_TZ).replace(tzinfo=None)
            readings=physical_visits.read(db,observed,fleets)
            activity_totals = activity_hours.by_fleet_box([t for fleet in sorted(fleets) for t in store.tasks_for_fleet(db,fleet)],store.actual_for_fleets(db,fleets),plan,config,observed)
        result = box_time.box_times(fleets,plan,(),config['calendar'],observed,readings=readings,
                                    detail=payload.get('detail') is True)
        result['activity_hours'] = activity_totals
        return self.send_data(result)

    def report_progress(self,store,path,payload,user):
        cut=day(payload['cut'])
        observed=datetime.now(OFFICE_TZ).replace(tzinfo=None)
        if cut>observed.date():
            raise ValueError('A data de corte não pode ser posterior a hoje.')
        cutoff=observed.isoformat(timespec='seconds') if cut==observed.date() else None
        with store.db() as db:
            config,revision=store.config(db)
            base,_=store.baselines(db)
            actual=store.actual(db)
            snapshot=[base['id'] if base else None,sum(a['version'] for a in actual.values())]
            limits=scope.limits_for(user,config,store.tasks(db,include_archived=True),
                                    (base['plan'] if base else {}).get('rows',[])) if scope.restricted(user) else None
            if ('snapshot' in payload and payload['snapshot']!=snapshot) or (
                    path=='/api/fleet-progress' and 'revision' in payload and payload['revision']!=revision):
                return self.send_data({'error':'O plano ou os apontamentos mudaram. Atualize os dados para recalcular.'},409)
            if path=='/api/fleet-progress':
                fleets=payload.get('fleets')
                if not isinstance(fleets,list) or any(not isinstance(fleet,str) or not fleet for fleet in fleets):
                    raise ValueError('Selecione frotas cadastradas para consultar o avanço.')
                fleets={fleet for fleet in fleets if not limits or limits.allows(fleet)}
                tasks=store.tasks(db)
                plan=base['plan'] if base else None
                selected={row['id'] for row in tasks+(plan['rows'] if plan else []) if row['fleet'] in fleets}
                return self.send_data(fleet_progress(fleets,tasks,actual,cut,config['calendar'],plan,
                                                     as_of=cutoff,history=store.progress_history(db,selected)))
            selected=set(payload['ids'])
            plan=base['plan'] if base else {'rows':[],'calendar':config['calendar']}
            catalog=store.tasks(db)
            if limits:
                selected={row['id'] for row in plan['rows']+catalog if row['id'] in selected and limits.allows(row['fleet'])}
            rows=[row for row in plan['rows'] if row['id'] in selected]
            # O compromisso aprovado tem denominador fixo. Adicionais e escopo
            # operacional permanecem consultáveis, sem diluir o desvio principal.
            outside=[row for row in started_outside(plan['rows'],catalog,actual,cutoff or cut.isoformat(),
                                                    limits.allows if limits else None) if row['id'] in selected]
            history=store.progress_history(db,selected)
            result=physical(rows,actual,cut,plan['calendar'],as_of=cutoff,history=history)
            result['basis']='approved_scope'
            result['baseline_id']=base['id'] if base else None
            result['approved_scope']={'denominator':result['denominator'],'planned':sum(v for k,v in result['planned'].items() if k<=cut.isoformat()),'realized':sum(result['real'].values())}
            result['operational_scope']=physical(rows+outside,actual,cut,plan['calendar'],as_of=cutoff,history=history)
            result['operational_scope']['basis']='approved_plus_started_extras'
            if outside:
                counted=physical(outside,actual,cut,plan['calendar'],as_of=cutoff,history=history)
                result['outside']=dict(count=len(outside),backlog=counted['denominator'],realized=sum(counted['real'].values()))
                result['extras_scope']={**counted,'activities':[{'id':row['id'],'fleet':row['fleet'],'stage':row.get('stage'),'backlog':row['backlog']} for row in outside]}
            if payload.get('by_sector') is True:
                sectors={}
                for row in rows:
                    sectors.setdefault(row.get('sector') or 'Setor não informado',[]).append(row)
                result['sectors']={key:dict(physical(group,actual,cut,plan['calendar'],as_of=cutoff,history=history),
                                            completed_activities=completed_activities(group,actual,cutoff or cut.isoformat()))
                                   for key,group in sectors.items()}
            if payload.get('by_team') is True:
                teams={}
                for row in rows:
                    if row.get('team') and not row.get('outside'):
                        teams.setdefault(row['team'],[]).append(row)
                result['teams']={key:dict(physical(items,actual,cut,plan['calendar'],as_of=cutoff,history=history),
                                          completed_activities=completed_activities(items,actual,cutoff or cut.isoformat()))
                                 for key,items in teams.items()}
            goals=targets.current(config)
            if payload.get('by_group') is True:
                stale_ids=set()
                if cutoff:
                    promises=commitment.latest(db,actual,observed.date())
                    stale_ids={item['id'] for item in freshness.stale_stages(rows,actual,plan['calendar'],observed,
                                                                             goals['stale_hours'],promises)}
                result['groups']=group_progress(rows,store.tasks(db,include_archived=True),actual,cut,plan['calendar'],cutoff,history,
                                                stale=stale_ids)
            return self.send_data(result)

    def write_record(self,store,path,name,token,payload):
        account=None
        if path=='/api/user':
            account=account_data(payload['name'].strip(),payload.get('password'),payload['role'],payload.get('permissions'),keep_password=True)
        with store.db(True,actor=name) as db:
            config,rev=store.config(db)
            current=session_user(db,token)
            if not current:
                return self.send_data({'error':'Sua sessão expirou. Acesse sua conta.'},401)
            grants=authorize(self.command,path,current,payload)
            if path in ('/api/actual','/api/commitment') and (
                    'database_id' in payload or 'queue_user' in payload):
                if payload.get('database_id')!=store.identity(db) or payload.get('queue_user')!=current['name']:
                    raise planning.Conflict('O apontamento pertence a outra base ou conta. Confira antes de registrar.')
            limits=scope.limits_for(current,config,store.tasks(db,include_archived=True),
                                    ((store.baselines(db)[0] or {}).get('plan') or {}).get('rows',[])) if scope.restricted(current) else None
            self._restricted_operation=limits is not None
            self._operational_route=path in ('/api/actual','/api/location','/api/substitution','/api/replan','/api/location-audit','/api/reform-queue')
            own=limits.require if limits else (lambda *fleets:None)
            handler=self.WRITE_ROUTES.get(path)
            if handler is None:
                return self.send_error(404)
            responded,result=handler(self,(store,path,name,token,payload,account,db,config,rev,current,grants,limits,own))
            if responded is RESPONDED:
                return result
        secure='; Secure' if self.server.secure else ''
        return self.send_data(result,cookie='curvas=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0'+secure if path=='/api/logout' else None)

    # Escritas da API: uma função por rota, todas dentro da mesma transação aberta por write_record.
    def _write_logout(self,ctx):
        """/api/logout"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        db.execute('DELETE FROM session WHERE token=?',(token_hash(token),))
        result={'ok':True}
        return None,result

    def _write_user(self,ctx):
        """/api/user"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        target=account[0]
        if target==name:
            raise ValueError('Para trocar sua senha, use Alterar minha senha.')
        chosen=None
        if 'scope' in payload:
            chosen=scope.normalize(payload['scope'],account[2],scope.known_values(config,store.tasks(db,include_archived=True)))
        elif account[2] not in scope.RESTRICTABLE:
            chosen=''
        configured=normalize_access(payload['access'],account[2]) if 'access' in payload else None
        display=standards.text(payload['display'],'o nome de exibição',limit=80,required=False) if 'display' in payload else None
        write_account(db,account,chosen,configured,display)
        if account[1] is not None and payload.get('temporary') is True:
            account_lifecycle.mark_temporary(db,target)   # senha definida pelo administrador: troca no primeiro acesso
        result={'ok':True}
        return None,result

    def _write_user_status(self,ctx):
        """/api/user-status"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        target,active=payload.get('name'),payload.get('active')
        if target==name or type(active) is not bool:
            raise ValueError('Selecione outra conta para alterar o acesso.')
        prior=db.execute('SELECT active FROM users WHERE name=?',(target,)).fetchone()
        if not prior:
            raise ValueError('Conta não encontrada.')
        if bool(prior['active'])!=active:
            db.execute('UPDATE users SET active=? WHERE name=?',(int(active),target))
            db.execute('DELETE FROM session WHERE name=?',(target,))
            record_event(db,'Conta de usuário',target,'Reativou' if active else 'Desativou',
                         encode({'ativa':bool(prior['active'])}),encode({'ativa':active}))
        result={'ok':True}
        return None,result

    def _write_config(self,ctx):
        """/api/config"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        if 'impediment_causes' in payload:
            if current['role']!='administrador' or limits:
                raise PermissionError('O catálogo de causas exige administração sem restrição de grupos.')
            if payload.get('revision')!=rev:
                raise planning.Conflict('O catálogo mudou. Atualize a tela antes de salvar.')
            previous=execution_fields.impediment_catalog(config)
            updated=execution_fields.normalize_impediment_catalog(payload['impediment_causes'],previous)
            agenda_storage.write_settings(db,(encode({**config,'impediment_causes':updated}),))
            record_event(db,'Causas de impedimento','Oficina','Alterou',encode(previous),encode(updated))
            return None,{'ok':True,'impediment_catalog':updated}
        if 'operational_policy' in payload:
            if current['role']!='administrador' or limits:
                raise PermissionError('A política operacional exige administração sem restrição de grupos.')
            if payload.get('revision')!=rev:raise planning.Conflict('Os cadastros mudaram. Atualize a tela.')
            updated=operational_policy.validate(payload['operational_policy'])
            agenda_storage.write_settings(db,(encode({**config,'operational_policy':updated}),))
            record_event(db,'Política operacional','Oficina','Alterou',encode(operational_policy.policy(config)),encode(updated))
            return None,{'ok':True}
        if payload['revision']!=rev:
            sections=payload.get('sections')
            if not isinstance(sections,list) or not sections or not all(isinstance(item,str) for item in sections):
                return RESPONDED,self.send_data({'error':'Os cadastros mudaram. Recarregue e revise.'},409)
            stale=config_sections.stale_sections(config,sections,payload.get('base_sections'))
            if stale:
                return RESPONDED,self.send_data({'error':f'Outra pessoa alterou {config_sections.labels(stale)} enquanto você editava. Recarregue e revise.','sections':stale},409)
            # Só outras seções mudaram: aplica a edição sobre o documento atual (12.6).
            payload={**payload,'config':config_sections.merge(config,payload['config'],sections)}
        settings={key:payload['config'][key] for key in ('organization','season','accent','attention','calendar','resources')}
        for field in ('equipment','class_rules','catalog_reset_baseline','planning_reset_baseline','fleet_sequence','group_sequences','names_standard','layout','plant','office_looks','group_owners','sector_owners','team_owners','targets','operational_agenda','operational_policy','impediment_causes'):
            if field in config:
                settings[field]=config[field]
        sections=payload.get('sections')
        if shift_catalog.KEY in payload['config'] and (not sections or 'shifts' in sections):
            settings[shift_catalog.KEY]=payload['config'][shift_catalog.KEY]
        elif shift_catalog.KEY in config:
            settings[shift_catalog.KEY]=config[shift_catalog.KEY]
        # Materialize registered periods before validating reservations and availability.
        settings=shift_catalog.prepare_config(settings,config)
        settings['organization']=standards.text(settings['organization'],'a organização',limit=standards.MAX_TEXT,required=False)
        settings['season']=standards.text(settings['season'],'a safra',limit=20)
        if not isinstance(settings['accent'],str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',settings['accent']):
            raise ValueError('Escolha a cor principal em formato #RRGGBB.')
        if config['calendar'].get('open_24h') and 'open_24h' not in settings['calendar']:
            settings['calendar']={**settings['calendar'],'open_24h':True}
        settings['calendar']=standards.normalize_calendar(settings['calendar'])
        registered_names=known_values(db,store,config)
        edited_resources={key:value for key,value in settings['resources'].items() if key!='loans'}
        settings['resources']=standards.normalize_resources(edited_resources,registered_names['classes'],registered_names)
        if 'loans' in config['resources']:
            settings['resources']['loans']=config['resources']['loans']
        else:
            settings['resources'].pop('loans',None)
        validate_config(settings)
        settings['resources']['boxes']=office_catalog.box_defaults(settings['resources']['boxes'],office_catalog.plant_of(settings))
        prior_boxes={box['id']:box for box in config['resources']['boxes']}
        next_boxes={box['id']:box for box in settings['resources']['boxes']}
        changed_boxes={key for key,box in prior_boxes.items() if key not in next_boxes or
                       any(box[field]!=next_boxes[key][field] for field in ('kind','classes'))}
        if changed_boxes:
            for task in store.tasks(db):
                key=task.get('required_box')
                if key in changed_boxes and box_handles(prior_boxes[key],task) and (
                        key not in next_boxes or not box_handles(next_boxes[key],task)):
                    raise ValueError(f'Altere primeiro o box específico da etapa {task["id"]}, vinculada ao box {key}.')
        occupancy=Counter(position['box'] for position in physical_registry.projected(db,latest_positions(db)).values() if position['box'])
        current_day=str(today())
        for key,count in occupancy.items():
            if key not in prior_boxes:
                continue
            prior_capacity=(resource_on(prior_boxes[key],current_day) or {}).get('capacity',0)
            next_capacity=(resource_on(next_boxes.get(key,{}),current_day) or {}).get('capacity',0)
            if next_capacity<count and (next_capacity<prior_capacity or key not in next_boxes):
                raise ValueError(f'O box {key} tem {count} frota(s) registradas. Mantenha uma vigência ativa com capacidade suficiente ou registre as saídas em Oficina 3D.')
        availability_changed=(shift_catalog.resources_changed(config['resources'],settings['resources']) or
                              settings['calendar']!=config['calendar'])
        if availability_changed:
            conflicts=routine.order_conflicts(db,settings,routine.reservation_plan(store,db))
            if conflicts and payload.get('confirm_resource_review') is not True:
                c=conflicts[0]
                raise ValueError(f"REVISÃO DE ROTINA: {len(conflicts)} etapa(s) afetada(s). {c['fleet']} · {c['name']}: {c['reason']}. A programação anterior permanecerá registrada e novas entradas incompatíveis serão bloqueadas.")
            if payload.get('confirm_resource_review') is not True:
                plan=routine.get_plan(store,db); actual=store.actual(db); observed=datetime.now(OFFICE_TZ).replace(tzinfo=None)
                old_review={r['id']:set(r['reasons']) for r in resource_review.future_conflicts(config,plan,actual,observed)}
                affected=[r for r in resource_review.future_conflicts(settings,plan,actual,observed) if set(r['reasons'])-old_review.get(r['id'],set())]
                if affected:
                    r=affected[0]
                    raise ValueError(f"REVISÃO DE RECURSOS: {len(affected)} etapa(s) de reforma com novas incompatibilidades. {r['fleet']} · {', '.join(r['reasons'])}. A baseline e o realizado permanecerão preservados; gere um cenário para revisar a programação.")
        if availability_changed and operational_agenda.get(settings)['enabled']:
            # Keep reservations rather than silently rewriting their dates when rosters change.
            observed=datetime.now(OFFICE_TZ)
            for entry in operational_agenda.get(settings)['entries'].values():
                if entry['end']>=observed.astimezone(OFFICE_TZ).replace(tzinfo=None).isoformat():
                    entry['resource_warning']='Cadastros alterados. Valide novamente a reserva antes da execução.'
        agenda_storage.write_settings(db,(encode(settings),))
        result={'ok':True}
        return None,result

    def _write_office_appearance(self,ctx):
        """/api/office-appearance"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        if payload.get('revision')!=rev:
            raise planning.Conflict('Os cadastros mudaram. Atualize a tela e revise a aparência.')
        save_office_appearance(db,config,payload)
        result={'ok':True}
        return None,result

    def _write_office_looks(self,ctx):
        """/api/office-looks"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        if payload.get('revision')!=rev:
            raise planning.Conflict('Os cadastros mudaram. Atualize a tela e revise os ícones e formatos.')
        save_office_looks(db,config,payload)
        result={'ok':True}
        return None,result

    def _write_commitment(self,ctx):
        """/api/commitment"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        key=payload.get('activity')
        base,_=store.baselines(db)
        row=next((item for item in (base['plan']['rows'] if base else []) if item['id']==key),None)
        if not row:
            raise ValueError('Etapa não encontrada no plano aprovado.')
        own(row['fleet'])
        report=store.actual(db).get(key,{})
        if not freshness.delay_stages([row],[],{key:report},{},[],datetime.now(OFFICE_TZ).replace(tzinfo=None)):
            raise ValueError('Só etapas atrasadas e abertas recebem nova data prometida.')
        saved,duplicate=commitment.add(db,payload,row,report,targets.current(config)['block_reasons'],name,now(),today())
        result={'ok':True,'id':saved,'duplicate':duplicate}
        return None,result

    def _write_mail(self,ctx):
        """/api/mail"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        if limits:
            raise PermissionError('A distribuição de relatórios exige acesso corporativo.')
        previous,_ = mailer.load(db)
        protected = {'costs','company'}
        def finance_scope(items):
            return sorted((str(r.get('email','')),sorted(r.get('groups',[])),bool(r.get('corporate')),sorted(protected.intersection(r.get('reports',[])))) for r in items if protected.intersection(r.get('reports',[])))
        incoming = payload.get('mail')
        if not isinstance(incoming,dict) or not isinstance(incoming.get('recipients'),list) or not all(isinstance(r,dict) and isinstance(r.get('reports'),list) and isinstance(r.get('groups',[]),list) and all(isinstance(g,str) for g in r.get('groups',[])) and all(isinstance(k,str) for k in r['reports']) for r in incoming['recipients']):
            raise ValueError('Informe uma lista válida de destinatários e relatórios.')
        if finance_scope(previous['recipients']) != finance_scope(payload.get('mail',{}).get('recipients',[])):
            self.require(grants,'finance')
        mailer.save(db,payload,known_values(db,store,config)['groups'])
        result={'ok':True}
        return None,result

    def _write_targets(self,ctx):
        """/api/targets"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        if payload.get('revision')!=rev:
            raise planning.Conflict('Os cadastros mudaram. Atualize a tela e revise as metas.')
        save_targets(db,config,payload)
        result={'ok':True}
        return None,result

    def _write_group_owners(self,ctx):
        """/api/group-owners"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        if payload.get('revision')!=rev:
            raise planning.Conflict('Os cadastros mudaram. Atualize a tela e revise os responsáveis.')
        save_group_owners(db,config,payload,known_values(db,store,config))
        result={'ok':True}
        return None,result

    def _write_layout(self,ctx):
        """/api/layout"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        before_layout=look.current(config)
        base=payload.get('base')
        stale=base!=config_sections.fingerprint(before_layout) if base is not None else payload.get('revision')!=rev
        if stale:
            raise planning.Conflict('Outra pessoa alterou o layout. Compare com a versão atual antes de editar novamente.')
        saved_layout=look.normalize_layout(payload.get('layout'))
        if saved_layout!=before_layout:
            agenda_storage.write_settings(db,(encode({**config,'layout':saved_layout}),))
            record_event(db,'Layout e aparência','Sistema','Alterou',encode(before_layout),encode(saved_layout))
        result={'ok':True,'base':config_sections.fingerprint(saved_layout)}
        return None,result

    def _write_plant(self,ctx):
        """/api/plant"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        base=payload.get('base')
        stale=base!=plant_edit_base(config) if base is not None else payload.get('revision')!=rev
        if stale:
            raise planning.Conflict('Outra pessoa alterou a planta ou os boxes. Compare com a versão atual antes de editar novamente.')
        result=save_plant(db,config,payload)
        return None,result

    def _write_equipment(self,ctx):
        """/api/equipment"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        if payload.get('revision')!=rev:
            return RESPONDED,self.send_data({'error':'Os cadastros mudaram. Recarregue e revise.'},409)
        item=equipment_data(payload,known_values(db,store,config),editing=bool(payload.get('editing')))
        fleet=item['fleet']
        registered={row['fleet']:row for row in config.get('equipment',[])}
        if registered.get(fleet,{}).get('archived'):
            raise planning.Conflict('Restaure a frota arquivada antes de editar.')
        rows=[json.loads(row['data']) for row in db.execute('SELECT data FROM activity WHERE fleet=?',(fleet,))]
        existing=rows[0] if rows else registered.get(fleet)
        if bool(existing)!=bool(payload.get('editing')):
            raise ValueError('Frota já cadastrada.' if existing else 'Frota não encontrada.')
        if existing and item['class']!=existing['class']:
            position=latest_positions(db).get(fleet)
            box=next((row for row in config['resources']['boxes'] if row['id']==(position or {}).get('box')),None)
            if box and box['classes'] and item['class'] not in box['classes']:
                raise ValueError('A nova classe é incompatível com o box atual da frota. Registre a saída primeiro.')
        for row in rows:
            updated={**row,**item}
            if updated!=row:
                db.execute('UPDATE activity SET data=? WHERE id=?',(encode(updated),row['id']))
        prior={key:existing[key] for key in FLEET_FIELDS} if existing else None
        former_icon=registered.get(fleet,{}).get('office_icon','')
        icon=office_catalog.icon(payload.get('office_icon',former_icon),'fleet',office_assets.known(db))
        scene_model=office_catalog.model(payload.get('office_model',registered.get(fleet,{}).get('office_model','')),
                                         {item['id'] for item in (config.get('office_looks') or {}).get('models',[])})
        entry={**item,'office_icon':icon} if icon or 'office_icon' in registered.get(fleet,{}) else dict(item)
        if scene_model:
            entry['office_model']=scene_model
        registered[fleet]=entry
        settings={**config,'equipment':list(registered.values())}
        agenda_storage.write_settings(db,(encode(settings),))
        if prior!=item:
            record_event(db,'Equipamento',fleet,'Alterou' if prior else 'Criou',
                         encode(prior) if prior else None,encode(item))
        if former_icon!=icon:
            record_event(db,'Ícone do equipamento',fleet,'Alterou',encode({'icone':former_icon}),encode({'icone':icon}))
        result={'ok':True}
        return None,result

    def _write_catalog_archive(self,ctx):
        """/api/catalog-archive"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        if payload.get('confirmed') is not True:
            raise ValueError('Confirme a operação no cadastro.')
        if payload.get('revision')!=rev:
            raise planning.Conflict('O cadastro mudou. Atualize a tela e revise.')
        base,_=store.baselines(db)
        if payload.get('restore') is not True and any(any(s['status'] in routine.OPEN or s.get('exit_pending') for s in o['stages']) for o in routine.listing(db)):
            raise ValueError('Conclua ou cancele ordens de rotina abertas antes de arquivar cadastros.')
        catalog_ops.change_archive(db,config,store.tasks(db,include_archived=True),base,latest_positions(db),
                               payload.get('kind'),payload.get('id'),payload.get('restore') is True)
        result={'ok':True}
        return None,result

    def _write_catalog_reset(self,ctx):
        """/api/catalog-reset"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        if payload.get('action')!='preview' and any(any(s['status'] in routine.OPEN or s.get('exit_pending') for s in o['stages']) for o in routine.listing(db)):
            raise ValueError('Conclua ou cancele ordens de rotina abertas antes de retirar cadastros.')
        tasks=store.tasks(db)
        positions=latest_positions(db)
        partial='sections' in payload
        if partial:
            sections=catalog_ops.select_sections(payload['sections'] if payload['sections'] is not None else [],
                                                 catalog_ops.REMOVE_SECTIONS)
            base,_=store.baselines(db)
            status,settings,changed=catalog_ops.partial_retirement(
                db,config,store.tasks(db,include_archived=True),store.maintenance_structure(db),base,positions,sections)
        else:
            status=catalog_ops.reset_status(db,config,tasks,positions)
        if payload.get('action')=='preview':
            return RESPONDED,self.send_data({**status,'revision':rev})
        if payload.get('revision')!=rev:
            raise planning.Conflict('Os cadastros mudaram. Abra a revisão novamente.')
        if payload.get('confirmation')!='RETIRAR CADASTROS':
            raise ValueError('Digite RETIRAR CADASTROS para confirmar.')
        if status['reason']:
            raise planning.Conflict(status['reason'])
        path_backup=store.path.resolve().parent/'backups'
        stamp=datetime.now(OFFICE_TZ).strftime('%Y%m%d-%H%M%S')
        filename=f'antes-retirar-cadastros-{stamp}-{secrets.token_hex(3)}.sqlite3'
        try:
            path_backup.mkdir(exist_ok=True)
            store.backup(path_backup/filename)
        except (ValueError,OSError,sqlite3.Error):
            raise ValueError('Falha ao salvar a cópia do banco. Confira a pasta backups antes de retirar os cadastros.') from None
        if partial:
            catalog_ops.retire_parts(db,status,settings,changed,filename)
        else:
            catalog_ops.reset(db,config,tasks,status,filename)
        result={'ok':True,'backup':'backups/'+filename}
        return None,result

    def _write_names(self,ctx):
        """/api/names"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        state=names.survey(db,store)
        current_id=planning.current_baseline(db)
        row=db.execute('SELECT data FROM baseline WHERE id=?',(current_id,)).fetchone() if current_id else None
        keep=payload.get('keep',[])
        if (not isinstance(keep,list) or len(keep)>5000 or
                any(not isinstance(item,list) or len(item)!=2 or item[0] not in names.LABELS or
                    not isinstance(item[1],str) or len(item[1])>300 for item in keep)):
            raise ValueError('Lista de nomes mantidos inválida.')
        outcome=names.standardize(state,json.loads(row['data']) if row else None,keep=names.keep_set(keep))
        report=names.summary(state,outcome)
        busy=db.execute("SELECT 1 FROM planning_scenario WHERE state IN ('running','cancelling') LIMIT 1").fetchone()
        report.update(revision=rev,pending=names.pending(outcome,bool(config.get('names_standard'))),
                      blocked='Aguarde o fim do cálculo ou cancele o cenário antes de padronizar os nomes.' if busy else '')
        if payload.get('action')=='preview':
            return RESPONDED,self.send_data(report)
        if payload.get('revision')!=rev:
            raise planning.Conflict('Os cadastros mudaram. Abra a revisão novamente.')
        if payload.get('confirmed') is not True:
            raise ValueError('Confirme a padronização na tela.')
        if report['blocked']:
            raise planning.Conflict(report['blocked'])
        if report['conflicts']:
            raise planning.Conflict(report['conflicts'][0])
        if not report['pending']:
            raise ValueError('Os nomes já estão padronizados.')
        path_backup=store.path.resolve().parent/'backups'
        stamp=datetime.now(OFFICE_TZ).strftime('%Y%m%d-%H%M%S')
        filename=f'antes-padronizar-nomes-{stamp}-{secrets.token_hex(3)}.sqlite3'
        try:
            path_backup.mkdir(exist_ok=True)
            store.backup(path_backup/filename)
        except (ValueError,OSError,sqlite3.Error):
            raise ValueError('Falha ao salvar a cópia do banco. Confira a pasta backups antes de padronizar os nomes.') from None
        names.apply(db,state,outcome,now())
        after=names.verify(db,store,state)
        validate_config(after['config'])
        by_class={}
        for class_name,_,data in after['stages']:
            by_class.setdefault(class_name,[]).append(data)
        for rows in by_class.values():
            validate_structure_dependencies(rows)
        record_event(db,'Padronização de nomes','Cadastros','Padronizou',None,
                     encode(dict(ocorrencias=report['occurrences'],registros=report['records'],copia=filename)))
        result={'ok':True,'backup':'backups/'+filename,'occurrences':report['occurrences']}
        return None,result

    def _write_class_window(self,ctx):
        """/api/class-window"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        if payload.get('revision')!=rev:
            raise planning.Conflict('Os cadastros mudaram. Abra o período da classe novamente.')
        classification=payload.get('class')
        tasks=store.tasks(db)
        previous=config['class_rules']
        known=set(previous)
        known.update(record['class'] for record in config['equipment'] if not record.get('archived'))
        known.update(record['class'] for record in tasks)
        known.update(record['cls'] for record in store.maintenance_structure(db))
        if isinstance(classification,str):
            classification=standards.Vocabulary(known).canonical(classification)
        if not isinstance(classification,str) or classification not in known:
            raise ValueError('Selecione uma classe operacional cadastrada.')
        first=standards.day(payload.get('earliest'),'o início permitido')
        last=standards.day(payload.get('latest'),'o fim permitido')
        if first and last and first>last:
            raise ValueError('O fim do período deve ser igual ou posterior ao início.')
        rule={**previous.get(classification,{}),'earliest':first,'latest':last}
        if payload.get('priority') not in ('',None):
            priority=number(payload['priority'],0,100)
            if priority!=int(priority):
                raise ValueError('Informe uma prioridade inteira.')
            rule['priority']=int(priority)
        rules={**previous,classification:rule}
        changed=catalog_ops.update_class_windows(tasks,previous,rules)
        if changed or previous!=rules:
            db.executemany('UPDATE activity SET data=? WHERE id=?',
                           [(encode(task),task['id']) for task in changed])
            agenda_storage.write_settings(db,
                       (encode({**config,'class_rules':rules}),))
        result={'ok':True,'activities':len(changed)}
        return None,result

    def _write_catalog_scope(self,ctx):
        """/api/catalog-scope"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        if payload.get('revision')!=rev:
            raise planning.Conflict('O cadastro mudou. Abra a preparação do escopo novamente.')
        synchronize=payload.get('synchronize') is True
        protected=set()
        if synchronize:
            protected={row['id'] for row in db.execute('SELECT id FROM actual')}
            protected.update(row['activity'] for row in db.execute('SELECT DISTINCT activity FROM commitment'))
        additions,updates,report=catalog_ops.scope_from_catalog(
            config,store.tasks(db,include_archived=True),store.maintenance_structure(db),
            lambda item:task_data(item,editing=True),optional=payload.get('optional') is True,
            classification=payload.get('class',''),synchronize=synchronize,protected=protected)
        changes=[row for row,_ in updates]
        result={**report,'activities':len(additions),'updated':len(updates),
                'fleets':len({row['fleet'] for row in additions+changes}),
                'fields':dict(Counter(field for _,fields in updates for field in fields)),
                'examples':[{'id':row['id'],'fields':fields} for row,fields in updates[:12]]}
        if synchronize:
            result['review']=hashlib.sha256(encode([rev,additions,updates,report]).encode()).hexdigest()
        if payload.get('preview') is not True:
            if synchronize and payload.get('review')!=result['review']:
                raise planning.Conflict('O impacto no escopo mudou. Confira as atividades novamente antes de aplicar.')
            db.executemany('INSERT INTO activity VALUES(?,?,?,?)',
                           [(task['id'],task['fleet'],task['stage'],encode(task)) for task in additions])
            db.executemany('UPDATE activity SET data=? WHERE id=?',[(encode(row),row['id']) for row in changes])
            if additions or updates:
                db.execute('UPDATE settings SET revision=revision+1')
        return None,result

    def _write_maintenance_structure(self,ctx):
        """/api/maintenance-structure"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        if payload.get('revision')!=rev:
            return RESPONDED,self.send_data({'error':'Os cadastros mudaram. Recarregue e revise.'},409)
        known=known_values(db,store,config)
        editing=bool(payload.get('editing')) or payload.get('action')=='delete'
        cls=standards.text(payload.get('cls'),'a classe operacional',vocabulary=known['classes'])
        templates=store.maintenance_structure(db)
        stage=standards.key(payload.get('stage'),'a etapa',check_delimiters=not editing,
                            vocabulary=standards.Vocabulary(row['stage'] for row in templates if row['cls']==cls))
        prior=next((row for row in templates if (row['cls'],row['stage'])==(cls,stage)),None)
        if payload.get('action')=='delete':
            if payload.get('confirmed') is not True:
                raise ValueError('Confirme a exclusão da etapa da estrutura.')
            if prior is None:
                raise planning.Conflict('A etapa da estrutura mudou. Atualize o cadastro.')
            if any(row['cls']==cls and stage in row['deps'] for row in templates):
                raise planning.Conflict('A etapa é predecessora de outra etapa da classe.')
            if any(row['class']==cls and row['stage']==stage for row in store.tasks(db,include_archived=True)):
                raise planning.Conflict('A etapa está vinculada a atividades de frota e continua na estrutura.')
            db.execute('DELETE FROM maintenance_structure WHERE class_name=? AND stage=?',(cls,stage))
        else:
            if bool(prior)!=bool(payload.get('editing')):
                raise ValueError('Etapa já cadastrada nesta classe.' if prior else 'Etapa não encontrada.')
            position=prior['position'] if prior else max((row['position'] for row in templates),default=0)+1
            item=structure_data({**payload,'cls':cls,'stage':stage},position,known,editing=editing)
            stages=[row for row in templates if row['cls']==cls and row['stage']!=stage]
            validate_structure_dependencies([*stages,item])
            db.execute('INSERT INTO maintenance_structure VALUES(?,?,?) '
                       'ON CONFLICT(class_name,stage) DO UPDATE SET data=excluded.data',(cls,stage,encode(item)))
        db.execute('UPDATE settings SET revision=revision+1')
        result={'ok':True}
        return None,result

    def _write_task(self,ctx):
        """/api/task"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        known=known_values(db,store,config)
        default_priority=config['class_rules'].get(known['classes'].canonical(payload.get('class')),{}).get('priority',0)
        t=task_data({'priority':default_priority,**payload},known,editing='revision' in payload)
        t=catalog_ops.inherit_class_window(t,{},config['class_rules'].get(t['class'],{}))
        registered=next((row for row in config.get('equipment',[]) if row['fleet']==t['fleet']),None)
        if registered and registered.get('archived'):
            raise planning.Conflict('Restaure a frota antes de cadastrar novas etapas.')
        if registered and any(t[key]!=registered[key] for key in FLEET_FIELDS):
            raise ValueError('Use Equipamentos, grupos e classes para alterar a identificação da frota.')
        if t['id'] in t['deps']:
            raise ValueError('Uma etapa não pode ser predecessora de si mesma.')
        for predecessor in t['deps']:
            row=db.execute('SELECT data FROM activity WHERE id=?',(predecessor,)).fetchone()
            if row and json.loads(row['data']).get('archived'):
                raise planning.Conflict('Restaure a predecessora arquivada '+predecessor+' antes de vincular.')
        other=db.execute('SELECT data FROM activity WHERE fleet=? AND id!=? LIMIT 1',(t['fleet'],t['id'])).fetchone()
        if other and any(t[k]!=json.loads(other['data'])[k] for k in ('equipment','group','class')):
            raise ValueError('Equipamento, grupo e classe devem coincidir para a mesma frota.')
        previous=db.execute('SELECT data FROM activity WHERE id=?',(t['id'],)).fetchone()
        prior=json.loads(previous['data']) if previous else {}
        if prior.get('archived'):
            raise planning.Conflict('Restaure esta etapa arquivada antes de editar.')
        if previous and payload.get('revision')!=rev:
            return RESPONDED,self.send_data({'error':'Chave duplicada ou cadastro alterado. Revise frota e etapa.'},409)
        if 'required_box' not in payload and prior.get('required_box') and t['resource']==prior.get('resource'):
            t['required_box']=prior['required_box']
        key=t.get('required_box')
        if key and any(t.get(field)!=prior.get(field) for field in ('required_box','resource','class')):
            box=next((entry for entry in config['resources']['boxes'] if entry['id']==key),None)
            if not box or not box_handles(box,t):
                raise ValueError('Selecione um box específico compatível com o tipo de recurso e a classe da atividade.')
        if previous:
            if prior['os']!=t['os']:
                if 'os_before' in payload and payload['os_before']!=prior['os']:
                    raise planning.Conflict('A O.S. mudou. Reabra a atividade para editar o registro atual.')
                verify_order_service(db,t['id'],t['os'])
            db.execute('UPDATE activity SET data=? WHERE id=?',(encode(t),t['id']))
        else:
            db.execute('INSERT INTO activity VALUES(?,?,?,?)',(t['id'],t['fleet'],t['stage'],encode(t)))
        db.execute('UPDATE settings SET revision=revision+1')
        result={'ok':True}
        return None,result

    def _write_planning_order(self,ctx):
        """/api/planning-order"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        if payload.get('revision')!=rev:
            raise planning.Conflict('Os cadastros ou a sequência mudaram. Confira o grupo atualizado antes de salvar.')
        group,order=payload.get('group'),payload.get('order')
        if not isinstance(group,str) or not isinstance(order,list) or any(not isinstance(f,str) for f in order):
            raise ValueError('Selecione um grupo e a sequência de suas frotas.')
        members={row['fleet'] for row in store.tasks(db) if row['group']==group}
        if len(order)!=len(members) or not members or set(order)!=members:
            raise ValueError('A sequência precisa conter uma vez cada frota ativa do grupo.')
        own(*order)
        orders=config.get('group_sequences',{})
        before=orders.get(group)
        if before!=order:
            agenda_storage.write_settings(db,
                       (encode({**config,'group_sequences':{**orders,group:order}}),))
            record_event(db,'Sequência por grupo',group,'Salvou',encode(before),encode(order))
        result={'ok':True,'revision':rev+(before!=order),'group':group,'order':order}
        return None,result

    def _write_planning_clear(self,ctx):
        """/api/planning-clear"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        if payload.get('confirmation')!='EXCLUIR PLANEJAMENTO':
            raise ValueError('Digite EXCLUIR PLANEJAMENTO para confirmar.')
        if payload.get('revision')!=rev:
            raise planning.Conflict('O planejamento ou os cadastros mudaram. Abra a confirmação novamente.')
        result=planning.clear_current(db,config,payload.get('baseline'))
        return None,result

    def _write_approve(self,ctx):
        """/api/approve"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        ident=payload.get('id')
        reviewing=payload.get('action')=='review'
        if not reviewing and payload.get('confirmed') is not True:
            raise ValueError('Confirme a aprovação do planejamento.')
        published=db.execute('SELECT baseline_id FROM planning_publication WHERE scenario_id=?',(ident,)).fetchone()
        if published and not reviewing:
            return RESPONDED,self.send_data({'ok':True,'id':published['baseline_id'],'already_published':True})
        job=planning.scenario(db,ident)
        base,_=store.baselines(db)
        positions=latest_positions(db) if job.get('execution_mark') else None
        impact=planning.review(job,rev,base,store.actual(db),positions)
        if 'routine_fingerprint' in job and routine.reservation_fingerprint(db,config)!=job['routine_fingerprint']:
            raise planning.Conflict('Reservas de rotina alteradas após simulação. Gere novo cenário.')
        if reviewing:
            conflicts=routine.order_conflicts(db,config,job['result'])
            return RESPONDED,self.send_data({**impact,'reservation_conflicts':conflicts,'routine_preview_only':bool(job['result'].get('routine_preview_only'))})
        if job['result'].get('routine_preview_only'):
            raise planning.Conflict('Cenário integrado apenas para análise. A referência oficial da Curva S permanece protegida até separar o plano de despacho.')
        if payload.get('baseline')!=impact['baseline']:
            raise planning.Conflict('O planejamento aprovado mudou. Reabra a revisão antes de aprovar.')
        if impact['protected_removed'] or impact['protected_changed']:
            raise planning.Conflict('Há etapas com execução registrada que seriam retiradas ou teriam backlog ou predecessoras alterados. Revise o escopo.')
        if impact['removed'] and payload.get('allow_removals') is not True:
            raise planning.Conflict('Confirme as retiradas de atividades do plano vigente.')
        routine.require_forecastable(db,datetime.now(OFFICE_TZ))
        routine.check_plan(db,config,job['result'])
        result=planning.publish(db,job,name,now())
        replan.mark_applied(db,job['result'],result['id'],now())
        if job.get('execution_mark'):
            record_event(db,'Sequência de reforma',str(result['id']),'Reprogramou',
                         encode(dict(versao=base['id'],ordem=planning.approved_sequence(base['plan']))),
                         encode(dict(versao=result['id'],ordem=job['fleet_sequence'],semanas=job.get('fleet_weeks',{}))))
        db.execute('UPDATE settings SET revision=revision+1')
        return None,result

    def _write_actual(self,ctx):
        """/api/actual"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        key,version=payload['id'],payload.get('version')
        # Reenvio da fila offline: se o envio anterior chegou e só a resposta se perdeu, o servidor reconhece e não duplica.
        sent=payload.get('request_id')
        if sent is not None:
            if not isinstance(sent,str) or not re.fullmatch(r'[0-9A-Za-z-]{16,64}',sent):
                raise ValueError('Identificador do envio inválido.')
            task=db.execute('SELECT data FROM activity WHERE id=?',(key,)).fetchone()
            if task:
                own(json.loads(task['data'])['fleet'])
            prior=command_receipt.actual_result(db,name,key,sent)
            if task and (prior or processed_actual(db,key,name,sent)):
                result=prior or {'ok':True,'released':[]}
                if limits:
                    result['released']=[row for row in result['released'] if limits.allows(row['fleet'])]
                return RESPONDED,self.send_data({**result,'duplicate':True})
        activity,previous=activity_record(db,key,version,include_archived=payload.get('action')=='correct_os')
        own(activity['fleet'])
        if payload.get('action')=='crew_options':
            from operational_execution import crew_options
            observed=datetime.now(OFFICE_TZ)
            base,_=store.baselines(db)
            approved=base['plan'] if base else None
            execution=operational_agenda.execution_plan(config,approved)
            planned=next((r.get('people',[]) for r in (execution or {}).get('rows',[]) if r['id']==key),[])
            choices=crew_options(store,db,config,execution,observed,activity,exclude=('Reforma',key),preferred=(previous or {}).get('people',planned),details=True)
            return None,{'ok':True,**choices}
        if payload.get('action')=='correct_os':
            from operational_integrity import order_change, record_order_change
            from os_policy import require_order
            if not previous or not previous.get('actual_start'):
                raise ValueError('Use a edição do escopo para alterar O.S. ainda não executada.')
            prior=previous.get('os') or activity.get('os')
            if payload.get('os_before')!=activity.get('os'):
                raise planning.Conflict('A O.S. foi alterada. Atualize o registro.')
            service=require_order(payload.get('os'))
            change=order_change(prior,service,started=True,grants=grants,reason=payload.get('reason'),explicit=True)
            if change:
                from order_review import verify_impact
                verify_impact(db,activity['fleet'],prior,service,payload,'reform')
                # Legacy manual realised entries need a separate accounting correction.
                if any(json.loads(r['data']).get('category')=='Realizado' and json.loads(r['data']).get('os')!=service
                       for r in db.execute('SELECT data FROM finance WHERE activity=?',(key,))):
                    raise ValueError('Há lançamento financeiro manual nesta etapa. Concilie-o antes de corrigir a O.S.')
                event=record_order_change(db,'Reforma:'+key,change,name,now())
                record={**previous,'os':service,'os_history':[*previous.get('os_history',[]),event]}
                if sent:record['request_id']=sent
                db.execute('UPDATE activity SET data=? WHERE id=?',(encode({**activity,'os':service}),key))
                save_actual(db,key,version,record,name)
            return None,{'ok':True,'released':[]}
        if 'exception_action' in payload:
            from operational_permissions import require
            require(grants,'technical_approve',edit=True)
            base,_=store.baselines(db)
            record=dict(previous or dict(status=STATES[0],pct=0,actual_start='',actual_end='',notes=''))
            before=record.get('precedence_exception')
            clock=datetime.now(OFFICE_TZ).isoformat(timespec='minutes')[:16]
            grant=precedence_exception.change(activity,store.actual(db),record,payload['exception_action'],payload.get('exception_reason'),name,clock,payload.get('exception_dependencies'),
                expires_at=payload.get('exception_expires_at'),baseline_id=base['id'] if base else None,attendance_id=record.get('attendance_id'))
            record['precedence_exception']=grant
            save_actual(db,key,version,record,name)
            record_event(db,'Liberação excepcional',key,'Autorizou' if grant['state']=='authorized' else 'Revogou' if grant['state']=='revoked' else 'Classificou dependência',encode(before) if before else None,encode(grant))
            return RESPONDED,self.send_data({'ok':True,'exception':grant})
        if ((previous or {}).get('paused') and (previous or {}).get('block')
                and payload.get('paused') is False and payload.get('status')==STATES[1]
                and payload.get('close_impediment') is not True):
            from operational_errors import ImpedimentPending
            raise ImpedimentPending('Confirme a resolução do impedimento antes de retomar a execução.')
        if payload.get('close_impediment') is True:
            payload={**payload,'keep_impediment':False,'block':'','block_kind':'','block_note':'',
                     'impediment_code':'','impediment_label':'','impediment_note':''}
        a={k:str(payload.get(k) or '') for k in ('status','actual_start','actual_end','notes')}
        if (previous or {}).get('execution_box'):a['execution_box']=previous['execution_box']
        if (previous or {}).get('os_history'):
            a['os_history']=previous['os_history']
        if (previous or {}).get('historical_reviews'):
            a['historical_reviews']=list(previous['historical_reviews'])
        if (previous or {}).get('precedence_exception'):
            a['precedence_exception']=previous['precedence_exception']
        # O responsável da frota vem do grupo (Cadastros). O campo antigo só é mantido, não mais pedido no apontamento.
        a['owner']=str(payload['owner'] or '') if 'owner' in payload else str((previous or {}).get('owner') or '')
        if payload.get('keep_impediment') is True:
            a.update({field:(previous or {}).get(field,'') for field in ('block','block_kind','block_note','impediment_code','impediment_label','impediment_note')})
        else:
            a.update(impediment_data(payload,previous,targets.current(config)['block_reasons'],config))
        a.update(executors_data(payload,previous,config['resources']['people']))
        from execution_fields import impediment_catalog
        a.update(operational_metrics.measurements(payload,previous,[c['label'] for c in impediment_catalog(config) if c['active']]))
        if sent is not None:
            a['request_id']=sent
        a['pct']=float(number(payload.get('pct'),0,100))
        from maintenance_balance import revised_hours
        if a['status']==STATES[1]:
            estimate=revised_hours(payload.get('remaining_hours',(previous or {}).get('remaining_hours')))
            if estimate is not None:a['remaining_hours']=estimate
        observed=datetime.now(OFFICE_TZ).replace(tzinfo=None)
        clock=observed.isoformat(timespec='minutes')
        # A tela Hoje não depende do relógio do aparelho: pede ao servidor o início ou o fim "agora".
        moment=payload.get('now') or ''
        if moment not in ('','start','end'):
            raise ValueError('Momento do apontamento inválido.')
        generated=set()
        if moment and not a['actual_start']:
            a['actual_start']=clock
            generated.add('actual_start')
        if moment=='end':
            a['actual_end']=clock
            generated.add('actual_end')
        pause=payload.get('paused',(previous or {}).get('paused',False))
        if type(pause) is not bool:
            raise ValueError('Informe uma pausa válida.')
        if payload.get('paused') is True and a['status']!=STATES[1]:
            raise ValueError('Só é possível pausar uma etapa em andamento.')
        if pause and a['status']==STATES[1]:
            if not a['actual_start'] or after_record_time(a['actual_start'],clock):
                raise ValueError('A etapa precisa ter iniciado para ser pausada.')
            a['paused']=True
        a.update(pause_data(payload,previous,bool(a.get('paused')),targets.current(config)['block_reasons'],clock,config))
        future=validate_actual(a,observed.date(),clock)
        import historical_execution
        history_event=historical_execution.evaluate(store,db,'reform',key,previous,a,payload,grants,name,observed,
            allows=limits.allows if limits else None)
        from operational_integrity import reform_transition
        reform_transition(previous,a,historical=history_event['action'] if history_event else None)
        if history_event:
            a.setdefault('historical_reviews',[]).append(historical_execution.summary(history_event))
        if a['actual_start'] and a['actual_start']!=(previous or {}).get('actual_start'):
            approved,_=store.baselines(db)
            row=next((r for r in (operational_agenda.execution_plan(config,approved['plan'] if approved else None) or {}).get('rows',[]) if r['id']==key),activity)
            reports=store.actual(db)
            waived=[dep for dep in activity.get('deps',[]) if restriction_in_execution(activity,dep,reports.get(dep,{}),a['actual_start'],clock) and precedence_exception.waived(activity,dep,a,a['actual_start'])]
            if waived:
                a['precedence_exception']={**a['precedence_exception'],'used_at':a['actual_start']}
                if after_record_time(a['actual_start'],clock):
                    raise ValueError('O início excepcional não pode ser programado no futuro.')
                from reform_execution import target_box as live_target_box
                box=live_target_box(config,activity,row,latest_positions(db).get(activity['fleet']),previous,requested=payload.get('entry_box'))
                if box:
                    position=latest_positions(db).get(activity['fleet'],{})
                    combined=payload.get('confirmed_physical_entry') is True and operational_policy.policy(config)['combined_entry'] and not position.get('box')
                    if position.get('box')!=box and not combined:
                        raise ValueError('Confirme a entrada física no box '+box+' antes de iniciar a atividade excepcional.')
                    box_compatibility(config,box,activity['fleet'],activity['class'],occupied_positions(db,store,config))
                chosen=a.get('people',row.get('people',[]))
                if not chosen:
                    raise ValueError('Informe os executantes reais antes de iniciar a atividade excepcional.')
                from motor import person_works, work_cycles, absence_periods, working, crew_day_windows, uses_civil_windows
                resources=config['resources']; d=day(a['actual_start'][:10]); calendar=config['calendar']
                roster={p['id']:p for p in resources['people']}
                known=roster.keys() >= set(chosen)
                if known and uses_civil_windows(calendar, (roster[p] for p in chosen)):
                    windows=crew_day_windows(config,chosen,d)
                    if len(a['actual_start'])==16:
                        start_at=datetime.fromisoformat(a['actual_start'])
                        at=start_at.hour*60+start_at.minute
                        available=any(start<=at<end for start,end in windows)
                    else:
                        available=bool(windows)
                else:
                    cycles=work_cycles(resources['people']); away=absence_periods(resources.get('absences',[]))
                    available=known and working(d,calendar) and all(person_works(p,d.isoformat(),cycles,away) for p in chosen)
                if not available:
                    raise ValueError('Há executante fora da escala, ausente ou dia sem expediente para esta liberação.')
                planned_rows={r['id']:r for r in (operational_agenda.execution_plan(config,approved['plan'] if approved else None) or {}).get('rows',[])}
                live_tasks={t['id']:t for t in store.tasks_for_fleet(db,activity['fleet'])}
                live_position=latest_positions(db).get(activity['fleet'])
                for other,report in reports.items():
                    if other==key or report.get('status')!=STATES[1] or report.get('paused') or not report.get('actual_start') or after_record_time(report['actual_start'],clock):
                        continue
                    other_row=planned_rows.get(other,{})
                    other_task=live_tasks.get(other,other_row)
                    other_box=live_target_box(config,other_task,other_row,live_position,report)
                    if box and other_task.get('fleet')==activity['fleet'] and other_box and other_box!=box:
                        raise ValueError('Pause ou conclua a atividade em andamento no outro box: '+other+'.')
        errors=execution_requirements(store,db,key,activity,a,clock)
        reason=str(payload.get('correction_reason') or '').strip()
        if reason:
            self.require(grants,'approve')
            if len(reason)>500:
                raise ValueError('A justificativa admite até 500 caracteres.')
            a['correction_reason']=reason
        if errors and (not reason or (a.get('actual_start') and not (previous or {}).get('actual_start'))):
            raise DependencyPending(' '.join(errors) + (' Use a autorização específica de antecipação ou paralelismo antes do primeiro início.' if reason else ''))
        # Horário fora dos turnos, de dia sem expediente ou feriado: o que mudou nesta gravação pede confirmação.
        # O que o relógio do servidor preencheu ("agora") não é conferido.
        off_hours=workhours.warnings(a,previous,config['calendar'],generated)
        dates = date_revision.changed(previous or {}, a)
        if not dates and (future or off_hours) and payload.get('confirmed') is not True:
            return RESPONDED,self.send_data({name:found for name,found in (('future',future),('schedule',off_hours)) if found},409)
        if dates:
            at = observed.replace(tzinfo=OFFICE_TZ)
            allows = limits.allows if limits else lambda fleet: True
            before = date_revision.view(store, db, config, at, allows)
            db.execute('SAVEPOINT revise_actual')
        if 'os' in payload:
            if 'os_before' in payload and (payload['os_before'] or '')!=(activity.get('os') or ''):
                raise planning.Conflict('A O.S. foi alterada por outra pessoa. Revise o registro atual.')
            service=order_service(payload['os'])
            if service!=activity.get('os'):
                verify_order_service(db,key,service)
                prior_order=(previous or {}).get('os') or activity.get('os')
                from operational_integrity import valid_os, order_change, record_order_change
                inline_resume=bool((previous or {}).get('paused') and payload.get('paused') is False and a['status']==STATES[1])
                if (previous or {}).get('actual_start') and not valid_os(prior_order) and (inline_resume or payload.get('os_reason')):
                    reason=payload.get('os_reason')
                    if not isinstance(reason,str) or len(reason.strip())<3:
                        raise ValueError('Informe a justificativa para regularizar a O.S. ausente (3 a 500 caracteres).')
                    change=order_change(prior_order,service,started=True,grants=grants,reason=reason,explicit=True)
                    event=record_order_change(db,'Reforma:'+key,change,name,now())
                    a.setdefault('os_history',[]).append(event)
                db.execute('UPDATE activity SET data=? WHERE id=?',(encode({**activity,'os':service}),key))
        from os_policy import require_order
        if a['status'] in STATES[1:3]:
            if not a.get('paused') or a.get('pct')!=(previous or {}).get('pct') or a.get('actual_start')!=(previous or {}).get('actual_start'):
                a['os']=require_order(payload.get('os',activity.get('os')))
            elif (previous or {}).get('os'): a['os']=previous['os']
        previous=previous or {}
        if a['status']==STATES[2]:
            if previous.get('status')!=STATES[2]:
                position=db.execute('SELECT id,box FROM location_effective WHERE fleet=? ORDER BY id DESC LIMIT 1',
                                    (activity['fleet'],)).fetchone()
                a['completion_location_id']=position['id'] if position and position['box'] else None
            else:
                a['completion_location_id']=previous.get('completion_location_id')
        approved,_=store.baselines(db)
        planned_rows={r['id']:r for r in (operational_agenda.execution_plan(config,approved['plan'] if approved else None) or {}).get('rows',[])}
        programmed=planned_rows.get(key,{}).get('people',[])
        holds=admission_staff.active_reservations(db,latest_positions(db),store.actual(db),clock,config)
        if key in holds and 'people' not in a and 'people' not in payload:
            a['people']=holds[key]['people']
        start_confirmation.confirm(a,previous,payload,activity,programmed,
            holds.get(key,{}).get('people',[]),config,name,observed.isoformat(timespec='seconds'))
        execution_log.update(a,previous,payload,observed,name,programmed,config=config)
        admission_staff.validate_reservations(key,a,programmed,clock,holds)
        crew=executor_exclusivity.busy_roster(a,programmed,clock)
        if crew:
            from operational_execution import require_resources
            require_resources(store,db,config,{'rows':list(planned_rows.values())},clock,crew,activity['class'],exclude=('Reforma',key))
        if crew or (a.get('status')==STATES[1] and not a.get('paused')):
            routine.guard_reform(db,activity['fleet'])
            from reform_execution import target_box as live_target_box
            target_box=live_target_box(config,activity,planned_rows.get(key,{}),latest_positions(db).get(activity['fleet']),previous,requested=payload.get('entry_box'))
            if target_box and any(p['box']==target_box for p in routine.physical_positions(db).values()):
                box_compatibility(config,target_box,activity['fleet'],activity['class'],occupied_positions(db,store,config))
        if a.get('actual_start')!=previous.get('actual_start') and a.get('actual_start') and after_record_time(a['actual_start'],clock):
            raise ValueError('O início real está no futuro. Use a programação para reservar uma data futura.')
        previous_crew=executor_exclusivity.busy_roster(previous,programmed,clock)
        entering=a['status']==STATES[1] and not a.get('paused') and (
            previous.get('status')!=STATES[1] or previous.get('paused') or
            (previous.get('block') and not a.get('block')))
        if entering or (a['status']==STATES[1] and crew-previous_crew):
            if after_record_time(a['actual_start'],clock):
                raise ValueError('O início real está no futuro. Use a programação para reservar uma data futura.')
            import reform_execution
            reform_execution.require_attendance(config,activity['fleet'],key)
            box=reform_execution.target_box(config,activity,planned_rows.get(key,{}),latest_positions(db).get(activity['fleet']),previous,requested=payload.get('entry_box'))
            if box or activity.get('resource'):
                positions=latest_positions(db)
                position=positions.get(activity['fleet'],{})
                registered=position.get('box')
                if payload.get('confirmed_physical_entry') is True:
                    from reform_physical import require_expected_position
                    require_expected_position(payload,position,field='entry_previous_id')
                if not box:
                    actual_box=next((b for b in config['resources']['boxes'] if b['id']==registered),None)
                    if not actual_box or not box_handles(actual_box,activity):
                        from operational_errors import BoxCompatibility
                        error=BoxCompatibility('Registre a entrada em um box compatível com '+activity['resource']+'.')
                        error.public_message=str(error)
                        raise error
                    box=registered
                if registered!=box and payload.get('confirmed_physical_entry') is True and operational_policy.policy(config)['combined_entry']:
                    if registered:raise ValueError('Registre a saída do box anterior antes de confirmar a nova entrada.')
                    physical=occupied_positions(db,store,config)
                    physical_registry.require_consistent(physical,activity['fleet'],box)
                    box_compatibility(config,box,activity['fleet'],activity['class'],physical)
                    candidate,_,_=admission_check(db,store,config,activity['fleet'],box,positions,
                        {'entry_activity':key,'entry_people':sorted(crew)},grants,
                        report_override={key:{**previous,'block':'','block_kind':'','block_note':'',
                            'impediment_code':'','impediment_label':'','impediment_note':''}}
                            if previous.get('paused') and payload.get('close_impediment') is True else None)
                    if candidate!=key:raise ValueError('A etapa selecionada não é a próxima entrada liberada. Confira as dependências.')
                    from physical_occupancy import record_reform
                    record_reform(db,activity['fleet'],name,now(),box,activities=(key,),
                                  queue_redirection=payload.get('queue_redirection'))
                    registered=box
                if registered!=box:
                    raise ValueError('Confirme a entrada física da frota '+activity['fleet']+' no box '+box+' antes de iniciar ou retomar.')
                box_compatibility(config,box,activity['fleet'],activity['class'],occupied_positions(db,store,config))
            if not crew and not a.get('block'):
                raise ValueError('Confirme a equipe completa antes de iniciar ou retomar.')
            if crew:
                admission_staff.check_execution_crew(config,activity,crew,observed)
            if box:a['execution_box']=box
        pause_exit='pause_exit_id' in payload
        if pause_exit:
            from operational_errors import PhysicalDecision
            fleet=activity['fleet']
            authorize('POST','/api/location',current,{'fleet':fleet,'box':''})
            if payload.get('confirmed_exit') is not True:
                raise PhysicalDecision('Confirme a saída física junto à pausa.')
            if payload.get('paused') is not True or not a.get('paused') or previous.get('paused') or previous.get('status')!=STATES[1]:
                raise ValueError('A saída junto à pausa exige uma etapa em execução.')
            pos=latest_positions(db).get(fleet,{})
            if type(payload['pause_exit_id']) is not int or not pos.get('box') or pos.get('id')!=payload['pause_exit_id']:
                raise planning.Conflict('A posição mudou. Confira a presença e registre a pausa novamente.')
            from reform_execution import target_box as live_target_box
            assigned=live_target_box(config,activity,planned_rows.get(key,{}),pos,previous)
            if assigned and assigned!=pos['box']:
                raise ValueError('O box desta etapa difere da presença registrada.')
            physical_registry.require_consistent(occupied_positions(db,store,config),fleet,pos['box'])
            routine.guard_reform(db,fleet)
            require_reform_departure(store,db,config,fleet,pos['box'],
                observed=observed.replace(tzinfo=OFFICE_TZ),reports={**store.actual(db),key:a})
        save_actual(db,key,version,a,name)
        released=[]
        if pause_exit:
            from physical_occupancy import record_reform
            record_reform(db,fleet,name,now(),'')
            released.append(dict(fleet=fleet,box=pos['box'],to=''))

        if a['status']==STATES[2] and not future:
            # concluded='' não dá saída a ninguém (edição de uma conclusão antiga).
            fresh=(previous.get('status')!=STATES[2] or (a.get('completion_location_id') is not None and
                                                          a['actual_end']!=previous.get('actual_end')))
            exits,entered=settle_boxes(db,store,config,concluded=key if fresh else '')
            released=[dict(fleet=item['fleet'],box=item['box'],to=entered.get(item['fleet'],'')) for item in exits]
            left={item['fleet'] for item in exits}
            if fresh:
                # A frota que concluiu e segue no mesmo box (a próxima etapa dele já está liberada) continua a visita.
                base,_=store.baselines(db)
                released+=[dict(fleet=item['fleet'],box=item['box'],to=item['box']) for item in
                           continued_stays(store.tasks(db),store.actual(db),latest_positions(db),
                                           config['resources']['boxes'],concluded=key,
                                           plan=operational_agenda.execution_plan(config,base['plan'] if base else None))]
            released+=[dict(fleet=fleet,box='',to=box) for fleet,box in entered.items() if fleet not in left]
        if dates:
            issue = date_revision.reconcile(store, db, config, activity['fleet'], key, a, at)
            after = date_revision.view(store, db, config, at, allows)
            review = date_revision.preview(before, after, dates, issue, rev, version, key, activity['fleet'])
            if payload.get('date_token') != review['token'] or payload.get('confirmed') is not True:
                db.execute('ROLLBACK TO revise_actual')
                db.execute('RELEASE revise_actual')
                return RESPONDED, self.send_data({'error':'Revise a correção de datas e seu impacto na programação.', 'date_review':review,'future':future,'schedule':off_hours},409)
            db.execute('RELEASE revise_actual')
            event = db.execute('INSERT INTO pcm_date_change(stamp,fleet,activity,group_name,actor,detail) VALUES(?,?,?,?,?,?)',
                       (clock,activity['fleet'],key,activity.get('group',''),name,encode(review)))
            mail, _ = mailer.load(db)
            if mail['enabled']:
                crews = set(a.get('people',[])) | set(previous.get('people',[])) | set(programmed)
                for delta in review['reservations']:
                    for window in (delta['before'],delta['after']):
                        if window:
                            crews.update(window[4])
                teams = {person['team'] for person in config['resources']['people'] if person['id'] in crews}
                recipients = [r['email'].casefold() for r in mail['recipients'] if 'changes' in r['reports']
                              and (r.get('corporate') or activity.get('group') in r.get('groups', []))
                              and (not r.get('team') or r['team'] in teams)
                              and (r.get('role') != 'COA' or review['release_changed'])]
                db.executemany("INSERT INTO pcm_mail_delivery VALUES('changes',?,?,'queued',0,?)",
                               [(str(event.lastrowid), recipient, mailer.utc_stamp()) for recipient in recipients])
            record_event(db,'Retificação de datas',key,'Confirmou',encode(dates),encode(review))
        historical_execution.record_event(db,'reform',key,history_event)
        import reform_queue
        reform_queue.observe_execution(db,activity['fleet'],name,observed)
        if a['status'] == STATES[2] and previous.get('status') != STATES[2] and not future and not history_event:
            reform_queue.after_completion(db, activity['fleet'], name, observed)
        from reform_execution import schedule_advisory
        result={'ok':True,'released':released,'schedule_advisory':schedule_advisory(config,activity['fleet'],key,clock,box=a.get('execution_box'))}
        if limits:
            result['released']=[row for row in released if limits.allows(row['fleet'])]
        if sent:
            result['receipt']=dict(request_id=sent,activity=key,version=version+1,recorded_at=a['stamp'])
            command_receipt.remember_actual(db,name,key,sent,result)
        return None,result

    def _write_location_audit(self,ctx):
        """/api/location-audit"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        if scope.restricted(current):
            raise PermissionError('A auditoria exige acesso à base completa.')
        fleet=payload.get('fleet')
        if fleet is not None and not isinstance(fleet,str):
            raise ValueError('Frota inválida.')
        import physical_review
        if payload.get('operation')=='reconcile':
            if current['role']!='administrador' or 'config' not in grants:
                raise PermissionError('A conferência exige permissão administrativa.')
            return None,physical_review.resolve(db,payload,name,datetime.now(OFFICE_TZ))
        if payload.get('operation'):
            if not isinstance(fleet,str) or not fleet:
                raise ValueError('Selecione uma frota.')
            routine.guard_reform(db,fleet)
            previous=latest_positions(db).get(fleet,{}).get('box')
            changed=movement_audit.correct(db,payload,name,now())
            positions=latest_positions(db)
            box=positions.get(fleet,{}).get('box')
            if box and box!=previous:
                box_compatibility(config,box,fleet,fleet_class(db,fleet),occupied_positions(db,store,config))
        else:
            changed=0
        base,_=store.baselines(db)
        tasks=store.tasks(db)
        result=movement_audit.inspect(db,fleet,positions=occupied_positions(db,store,config),
            planned_rows=(base['plan']['rows'] if base else []),tasks=tasks,actual=store.actual(db),boxes=config['resources']['boxes'])
        result['physical_cases']=[item for item in physical_review.cases(db) if not fleet or item['fleet']==fleet]
        result['changed']=changed
        return None,result

    def _write_reform_queue(self,ctx):
        """/api/reform-queue: reversible waiting demand, separate from admission."""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        import reform_queue
        return None, reform_queue.handle(db, store, payload, name, datetime.now(timezone.utc), own=own)

    def _write_location(self,ctx):
        """/api/location"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        fleet,box=payload['fleet'],payload.get('box','')
        own(fleet)
        routine.guard_reform(db,fleet)
        classification=fleet_class(db,fleet)
        positions=latest_positions(db)
        latest=positions.get(fleet,{})
        import reform_queue
        if box:
            replay=reform_queue.replay_location_arrival(db,fleet,name,payload,latest)
            if replay:
                return None,replay
        from reform_physical import require_expected_position, require_confirmation
        require_expected_position(payload,latest)
        physical=occupied_positions(db,store,config)
        origin=physical.get(fleet,{}).get('box') or latest.get('box')
        physical_registry.require_consistent(physical,fleet,origin)
        if box:physical_registry.require_consistent(physical,fleet,box)
        require_confirmation(payload,box,origin)
        if payload.get('suggested_activity'):
            base,_=store.baselines(db)
            tasks=[task for task in store.tasks(db) if task['fleet']==fleet]
            proposed=displayed_positions(tasks,operational_agenda.execution_plan(config,base['plan'] if base else None),store.actual(db),
                                         positions,config['resources']['boxes'],datetime.now(timezone.utc)).get(fleet,{})
            if proposed.get('activity')!=payload['suggested_activity'] or proposed.get('box')!=box:
                raise planning.Conflict('A posição sugerida mudou. Atualize a Oficina e confirme a nova entrada.')
        if latest.get('box','')==box and not (origin and origin!=box):
            return RESPONDED,self.send_data({'ok':True,'position':latest or None,
                'location_id':latest.get('id'),'staff_people':[]})
        if origin and origin!=box:
            require_reform_departure(store,db,config,fleet,origin,positions=physical)
        reserved_key,crew,entry_reason=None,[],''
        arrival_activity=None
        if box:
            base,_=store.baselines(db)
            rows=[r for r in (operational_agenda.execution_plan(config,base['plan'] if base else None) or {}).get('rows',[]) if r['fleet']==fleet]
            tasks={task['id']:task for task in store.tasks_for_fleet(db,fleet)}
            reports=store.actual(db)
            clock=datetime.now(OFFICE_TZ).isoformat(timespec='minutes')[:16]
            exceptional=any(r.get('box')==box and not reports.get(r['id'],{}).get('actual_start') and
                            precedence_exception.applicable(tasks.get(r['id'],r),reports.get(r['id'],{}),clock) for r in rows)
            if exceptional and any(r.get('box') and r['box']!=box and reports.get(r['id'],{}).get('status')==STATES[1] and not reports.get(r['id'],{}).get('paused') for r in rows):
                raise ValueError('Pause ou conclua a atividade em andamento no outro box antes da movimentação excepcional.')
            box_compatibility(config,box,fleet,classification,physical)
            entry_payload=payload
            if not any(field in payload for field in ('entry_activity','entry_people','suggested_activity')):
                waiting=reform_queue.get(db,fleet) or {}
                task=tasks.get(waiting.get('activity'))
                definition=next((item for item in config['resources']['boxes'] if item['id']==box),None)
                if waiting.get('status')=='waiting' and waiting.get('box')!=box and task and definition and box_handles(definition,task):
                    entry_payload={**payload,'entry_activity':task['id']}
            reserved_key,crew,entry_reason=admission_check(db,store,config,fleet,box,positions,entry_payload,grants)
            arrival_activity=reserved_key or entry_payload.get('entry_activity') or payload.get('suggested_activity')
        from physical_occupancy import record_reform
        location_id=record_reform(db,fleet,name,now(),box,origin=origin,
            activities=(arrival_activity,) if arrival_activity else (),queue_redirection=payload.get('queue_redirection'),
            request_digest=reform_queue.arrival_request_digest(payload) if payload.get('queue_redirection') else None)
        register_entry_staff(db,location_id,fleet,reserved_key,crew,entry_reason)
        result={'ok':True,'staff_people':crew,'entry_activity':reserved_key,
                'location_id':location_id,'position':latest_positions(db).get(fleet)}
        return None,result

    def _write_substitution(self,ctx):
        """/api/substitution"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        request_id=payload['request_id']
        if not isinstance(request_id,str):
            raise ValueError('Identificador da troca inválido. Feche e abra o formulário.')
        try:
            request_id=str(UUID(request_id))
        except ValueError:
            raise ValueError('Identificador da troca inválido. Feche e abra o formulário.') from None
        planned_id=payload['planned_id']
        replacement=payload['replacement_fleet']
        reason=payload['reason']
        reason=reason.strip() if isinstance(reason,str) else ''
        disposition=payload['disposition']
        baseline_id=payload['baseline']
        if not all(isinstance(v,str) and v for v in (planned_id,replacement)) or type(baseline_id) is not int:
            raise ValueError('Selecione a atividade planejada e a frota que entrou.')
        if not 1<=len(reason)<=500:
            raise ValueError('Informe o motivo da troca com até 500 caracteres.')
        if disposition not in SUBSTITUTION_DISPOSITIONS:
            raise ValueError('Informe a situação da frota prevista.')
        stored=db.execute('SELECT * FROM substitution WHERE request_id=?',(request_id,)).fetchone()
        if stored:
            audit=json.loads(stored['data'])
            own(audit.get('planned_fleet'),stored['replacement_fleet'])
            if (stored['baseline_id'],stored['planned_id'],stored['replacement_fleet'],audit['reason'],audit['disposition'],audit['author']) != (
                    baseline_id,planned_id,replacement,reason,disposition,name):
                return RESPONDED,self.send_data({'error':'Este registro já foi usado para outra troca. Feche e abra o formulário.'},409)
            return RESPONDED,self.send_data({'ok':True,'id':stored['id']})
        base,_=store.baselines(db)
        if not base or base['id']!=baseline_id:
            return RESPONDED,self.send_data({'error':'O planejamento aprovado mudou. Recarregue e confira a alocação prevista.'},409)
        rows=base['plan']['rows']
        planned=next((r for r in rows if r['id']==planned_id and r.get('box')),None)
        if not planned:
            raise ValueError('Selecione uma atividade com box no plano vigente.')
        fleet,box=planned['fleet'],planned['box']
        own(fleet,replacement)
        if replacement==fleet:
            raise ValueError('Selecione uma frota diferente da prevista para registrar a troca.')
        classification=fleet_class(db,replacement)
        positions=latest_positions(db)
        arrived=positions.get(replacement,{})
        from reform_physical import require_expected_position, require_confirmation
        require_expected_position(payload,positions.get(fleet,{}),field='planned_previous_id')
        require_expected_position(payload,arrived,field='replacement_previous_id')
        if arrived.get('box')==box and db.execute(
                'SELECT 1 FROM substitution WHERE location_id=? AND baseline_id=? AND planned_id=?',
                (arrived['id'],baseline_id,planned_id)).fetchone():
            return RESPONDED,self.send_data({'error':'A entrada dessa frota já está vinculada à atividade prevista.'},409)
        routine.guard_reform(db,fleet)
        routine.guard_reform(db,replacement)
        physical=occupied_positions(db,store,config)
        physical_registry.require_consistent(physical,fleet,box)
        physical_registry.require_consistent(physical,replacement,box)
        departing=physical.get(fleet,{}).get('box')==box
        replacement_origin=physical.get(replacement,{}).get('box') or arrived.get('box')
        require_confirmation(payload,box,replacement_origin)
        if departing:
            require_confirmation(payload,'',box)
            require_reform_departure(store,db,config,fleet,box,positions=physical)
        if replacement_origin and replacement_origin!=box:
            require_reform_departure(store,db,config,replacement,replacement_origin,positions=physical)
        warning=box_compatibility(config,box,replacement,classification,physical,releasing=fleet,allow_mismatch=True)
        stamp=now()
        released=departing
        if released:
            from physical_occupancy import record_reform
            record_reform(db,fleet,name,stamp,'',origin=box)
        if arrived.get('box')==box:
            location_id=arrived['id']
        else:
            from physical_occupancy import record_reform
            location_id=record_reform(db,replacement,name,stamp,box,
                                      queue_redirection=payload.get('queue_redirection'))
        audit=dict(planned_fleet=fleet,box=box,reason=reason,disposition=disposition,stamp=stamp,
                   author=name,planned_start=planned['start'],planned_end=planned['end'],
                   replacement_in_baseline=any(r['fleet']==replacement for r in rows),
                   compatibility_warning=warning,planned_departure=released)
        recorded=db.execute('INSERT INTO substitution(request_id,baseline_id,planned_id,replacement_fleet,location_id,data) '
                            'VALUES(?,?,?,?,?,?) RETURNING id',
                            (request_id,baseline_id,planned_id,replacement,location_id,encode(audit))).fetchone()
        result={'ok':True,'id':recorded['id']}
        return None,result

    def _write_replan(self,ctx):
        """/api/replan"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        action=payload.get('action')
        base,_=store.baselines(db)
        if not base:
            raise planning.Conflict('Não há planejamento aprovado. Aprove um planejamento antes de pedir mudanças.')
        if limits and action in ('cancel', 'decide'):
            request = replan.unpack(replan.load(db, payload.get('id')))
            own(*scope.replan_fleets(request))
            if action == 'decide' and payload.get('decision') == 'adjust':
                own(payload.get('partner'))
        if action=='create':
            self.require(grants,'edit')
            if payload.get('baseline')!=base['id']:
                raise planning.Conflict('O planejamento aprovado mudou. Atualize a tela e confira as datas.')
            own(payload.get('fleet'),payload.get('partner'))
            result={'ok':True,'id':replan.create(db,name,base['plan'],base['id'],payload,now())}
        elif action=='cancel':
            replan.cancel(db,name,grants,payload,now())
            result={'ok':True}
        elif action=='decide':
            self.require(grants,'approve')
            replan.decide(db,name,base['plan'],payload,now(),actual=store.actual(db))
            result={'ok':True}
        else:
            raise ValueError('Ação do pedido inválida.')
        return None,result

    def _write_fleet_readiness(self,ctx):
        """/api/fleet-readiness"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        if not isinstance(payload.get('fleet'),str): raise ValueError('Informe a frota.')
        own(payload['fleet'])
        if payload.get('database_id')!=store.identity(db):
            raise planning.Conflict('Base alterada. Reabra a consulta.')
        result=fleet_readiness.save(db,payload,store.tasks(db),store.actual(db),datetime.now(OFFICE_TZ).replace(tzinfo=None).isoformat(),name,now(),can_release=current['role']=='administrador')
        return None,result

    def _write_finance(self,ctx):
        """/api/finance"""
        store,path,name,token,payload,account,db,config,rev,current,grants,limits,own=ctx
        if payload.get('action')=='reconcile':
            if payload.get('database_id')!=store.identity(db):
                raise planning.Conflict('Base alterada. Reabra a conciliação.')
            tasks=store.tasks(db,include_archived=True)
            result=financial_sources.reconcile(db,payload,tasks,known_fleets(config,tasks,()),name,now(),
                                               limits.allows if limits else None)
            return None,{'ok':True,'reconciliation':result}
        t=db.execute('SELECT data FROM activity WHERE id=?',(payload['id'],)).fetchone()
        if not t or json.loads(t['data']).get('archived'):
            raise ValueError('Atividade ativa não encontrada no cadastro.')
        own(json.loads(t['data'])['fleet'])
        category=payload['category']
        if category not in ('Orçamento','Planejado','Comprometido','Realizado','Material'):
            raise ValueError('Selecione uma categoria.')
        os=json.loads(t['data'])['os']
        if category=='Realizado' and (not os or os.upper()=='A DEFINIR'):
            raise ValueError('Cadastre uma O.S. real para vincular este custo.')
        amount=None if payload.get('amount') in (None,'') else float(number(payload['amount'],0,1000000000))
        record=dict(label=str(payload.get('label','')).strip(),category=category,amount=amount,os=os,
                    date=record_time(payload['date']),author=name,stock=str(payload.get('stock','')))
        if not record['label']:
            raise ValueError('Informe o material ou a descrição do custo.')
        if category=='Realizado' and amount is None:
            raise ValueError('Informe o valor do custo realizado para conciliá-lo.')
        saved=db.execute('INSERT INTO finance(activity,data) VALUES(?,?)',(payload['id'],encode(record))).lastrowid
        result={'ok':True,'id':saved,'needs_reconciliation':category=='Realizado'}
        return None,result


    WRITE_ROUTES={
        '/api/logout':_write_logout,
        '/api/user':_write_user,
        '/api/user-status':_write_user_status,
        '/api/config':_write_config,
        '/api/office-appearance':_write_office_appearance,
        '/api/office-looks':_write_office_looks,
        '/api/commitment':_write_commitment,
        '/api/mail':_write_mail,
        '/api/targets':_write_targets,
        '/api/group-owners':_write_group_owners,
        '/api/layout':_write_layout,
        '/api/plant':_write_plant,
        '/api/equipment':_write_equipment,
        '/api/catalog-archive':_write_catalog_archive,
        '/api/catalog-reset':_write_catalog_reset,
        '/api/names':_write_names,
        '/api/class-window':_write_class_window,
        '/api/catalog-scope':_write_catalog_scope,
        '/api/maintenance-structure':_write_maintenance_structure,
        '/api/task':_write_task,
        '/api/planning-order':_write_planning_order,
        '/api/planning-clear':_write_planning_clear,
        '/api/approve':_write_approve,
        '/api/actual':_write_actual,
        '/api/location-audit':_write_location_audit,
        '/api/location':_write_location,
        '/api/reform-queue':_write_reform_queue,
        '/api/substitution':_write_substitution,
        '/api/replan':_write_replan,
        '/api/fleet-readiness':_write_fleet_readiness,
        '/api/finance':_write_finance,
    }

    def route(self):
        url=urlsplit(self.path)
        path=url.path
        store=self.server.store
        if path=='/healthz' and self.command=='GET':
            with store.db() as db:
                db.execute('SELECT 1').fetchone()
            return self.send_data({'ok':True})
        if self.command=='GET' and not path.startswith('/api/'):
            return static_delivery.serve(self, ROOT/'static', url, CONTENT_SECURITY_POLICY)
        from http_transport import operational_transport_allowed
        if not operational_transport_allowed(self.server,self.client_address[0]):
            self.close_connection=True
            return self.send_data({'error':'HTTPS obrigatório para acesso operacional em rede. Consulte a TI.'},403)
        if path not in ROUTES.get(self.command,{}):
            return self.send_data({'error':'Operação não encontrada.'},404)
        payload={}
        if self.command=='POST':
            is_excel=path in ('/api/excel-preview','/api/excel-import','/api/cost-preview','/api/cost-import','/api/reliability-preview','/api/reliability-import')
            cost_link_request = (path in ('/api/cost-preview','/api/cost-import')
                                and self.headers.get_content_type() == 'application/json')
            is_excel = is_excel and not cost_link_request
            if self.headers.get_content_type()!=('application/octet-stream' if is_excel else 'application/json'):
                return self.send_data({'error':'Envie um arquivo Excel.' if is_excel else 'Envie JSON.'},415)
            self.check_origin()
            size=self.body_length()
            max_size=MAX_WORKBOOK_BYTES if is_excel else (config_package.MAX_BYTES if path=='/api/config-package' else 1_000_000)
            if not 0<size<=max_size:
                self.close_connection=True
                return self.send_data({'error':'Selecione um arquivo Excel de até 12 MiB.' if is_excel else 'Conteúdo inválido ou grande demais.'},413)
            if not is_excel:
                payload=json.loads(self.read_body(size,'Os dados chegaram incompletos. Tente novamente.'))
                if not isinstance(payload,dict):
                    raise ValueError('Dados inválidos.')
                if cost_link_request and payload != {'source': 'saved_link'}:
                    raise ValueError('Selecione a fonte de custos cadastrada.')
        cookie=SimpleCookie(self.headers.get('Cookie',''))
        token=cookie['curvas'].value if 'curvas' in cookie else ''
        if path=='/api/login':
            return self.login(store,token,payload)
        if path=='/api/recover':
            return self.recover(store,token,payload)
        if path=='/api/pair':
            return self.pair(store,token,payload)
        with store.db() as db:
            user=session_user(db,token)
            meta=db.execute('SELECT * FROM session_meta WHERE token=?',(token_hash(token),)).fetchone() if user else None
            must_change=bool(user and account_lifecycle.policy(db,user['name'])['must_change'])
            if path=='/api/session' and self.command=='GET':
                return self.send_data(dict(user=user['name'] if user else None,setup=account_lifecycle.setup_status(db),
                                           must_change=must_change,device=bool(meta and meta['kind']=='device'),
                                           environment=getattr(self.server,'environment',None) or 'producao'))
        if not user:
            return self.send_data({'error':'Acesse sua conta.'},401)
        name,role=user['name'],user['role']
        self._metric_user=name
        if account_lifecycle.renewal(meta):        # sessão deslizante: grava no máximo a cada 5 min por sessão
            with store.db(True,actor=name) as db:
                account_lifecycle.touch(db,token_hash(token))
        if must_change and path not in ('/api/password','/api/logout','/api/session'):
            return self.send_data({'error':'Troque a senha temporária para continuar.','must_change':True},403)
        grants=authorize(self.command,path,user,payload)
        if path=='/api/confirm-identity':
            return self.confirm_identity(store,token,user,payload)
        sensitive=(path in ('/api/user','/api/user-status','/api/my-recovery-codes','/api/security-revoke','/api/mail','/api/mail-send') or
                   path=='/api/account-admin' and payload.get('action')!='overview' or
                   path=='/api/mail-test' and payload.get('action') in ('send','reconcile'))
        if sensitive:
            with store.db() as db:
                account_lifecycle.require_recent_identity(db,token_hash(token))
        if path in ('/api/tv-status','/api/tv-refresh','/api/tv-heartbeat'):
            registry=getattr(self.server,'tv_registry',None)
            if registry is None:return self.send_data({'error':'Monitoramento de TV indisponível.'},503)
            if path=='/api/tv-status':return self.send_data({'devices':registry.listing()})
            if path=='/api/tv-refresh':
                if not isinstance(payload.get('id'),str):raise ValueError('TV inválida.')
                return self.send_data(registry.refresh(payload['id']))
            if 'tv' not in account_access(user,grants)['utilities']:raise PermissionError('Modo TV não autorizado.')
            return self.send_data(registry.heartbeat(token,name,role,payload.get('tab'),payload.get('section',''),payload.get('ack',''),payload.get('healthy',True)))
        if path=='/api/performance' and self.command=='GET':
            if not isinstance(getattr(self.server,'monitor',None),performance.Monitor):
                return self.send_data({'error':'Monitoramento indisponível nesta instância.'},503)
            automations='config' in grants and 'settings' in account_access(user,grants)['pages'] and not scope.restricted(user)
            return self.send_data(performance.report(self.server,include_health=True,include_automations=automations))
        if path=='/api/security' and self.command=='GET':
            sec=self.server.security_monitor()
            result=sec.report()
            with store.db() as db:
                result['sessions']=[dict(r) for r in db.execute('SELECT s.name AS account, count(*) AS sessions, max(s.expires) AS expires FROM session s JOIN users u ON u.name=s.name WHERE s.expires>? AND u.active=1 GROUP BY s.name ORDER BY s.name',(now(),))]
            result['current_account']=name
            result['certificate']=performance.report(self.server)['security']['certificate']
            result['transport']='iis' if getattr(self.server,'public_origin',None) else 'direct' if getattr(self.server,'tls_enabled',False) else 'http' if getattr(self.server,'lan_http',False) else 'local'
            return self.send_data(result)
        if path=='/api/security-export' and self.command=='GET':
            self._security_kind='export'
            result=self.server.security_monitor().report(network_security.MAX_HISTORY)
            if not result['history_available']:
                return self.send_data({'error':'Histórico indisponível.'},503)
            return self.send_data({'exported_at':now(),'history':result['history'],'retention_days':result['retention_days']})
        if path=='/api/security-revoke' and self.command=='POST':
            target=payload.get('account')
            if not isinstance(target,str) or not target or len(target)>80 or target==name:
                raise ValueError('Selecione outra conta para revogar as sessões.')
            with store.db(True,actor=name) as db:
                current=session_user(db,token)
                if not current: return self.send_data({'error':'Sua sessão expirou.'},401)
                authorize(self.command,path,current,payload)
                if not db.execute('SELECT 1 FROM users WHERE name=?',(target,)).fetchone():
                    raise ValueError('Conta não encontrada.')
                count=db.execute('DELETE FROM session WHERE name=?',(target,)).rowcount
                record_event(db,'Segurança de sessão',target,'Revogou sessões',None,encode({'quantidade':count}))
            self._security_kind='session_revoked'; self._security_target=target
            return self.send_data({'ok':True,'revoked':count})
        if path=='/api/outbox-receipts':
            records=payload.get('records')
            if not isinstance(records,list) or len(records)>100:
                raise ValueError('Consulte até 100 envios por vez.')
            confirmed=[]
            with store.db() as db:
                if store.identity(db)!=payload.get('database_id') or name!=payload.get('user'):
                    raise ValueError('Conta ou base incompatível.')
                limits=None
                if scope.restricted(user):
                    config,_=store.config(db)
                    base,_=store.baselines(db)
                    limits=scope.limits_for(user,config,store.tasks(db,include_archived=True),(base or {}).get('plan',{}).get('rows',[]))
                for item in records:
                    if not isinstance(item,dict):
                        raise ValueError('Registro inválido.')
                    key,rid,kind=item.get('key'),item.get('id'),item.get('path')
                    if not isinstance(key,str) or not isinstance(rid,str) or len(key)>256 or not re.fullmatch(r'[0-9A-Za-z-]{16,64}',rid):
                        continue
                    task=db.execute('SELECT fleet FROM activity WHERE id=?',(key,)).fetchone()
                    if not task or (limits and not limits.allows(task['fleet'])):
                        continue
                    if kind=='actual':
                        found=processed_actual(db,key,name,rid)
                    elif kind=='commitment':
                        found=db.execute('SELECT 1 FROM commitment WHERE activity=? AND author=? AND request_id=?',(key,name,rid)).fetchone()
                    else:
                        continue
                    if found:
                        confirmed.append(item)
            return self.send_data(dict(confirmed=confirmed))
        if path=='/api/fleet-qr':
            import fleet_labels
            with store.db() as db:
                config,_=store.config(db)
                limits=scope.limits_for(user,config,store.tasks(db,include_archived=True),
                                        ((store.baselines(db)[0] or {}).get('plan') or {}).get('rows',[])) if scope.restricted(user) else None
            known={item.get('fleet') for item in config.get('equipment',[])}
            return self.send_data({'labels':fleet_labels.labels(payload.get('origin'),payload.get('fleets'),
                                    lambda fleet:fleet in known and (not limits or limits.allows(fleet)))})
        if path=='/api/account-overview' and self.command=='GET':
            with store.db() as db:
                return self.send_data({'accounts':account_lifecycle.overview(db),'devices':account_lifecycle.devices(db),
                                       'collisions':login_collisions(db)})
        if path=='/api/account-admin':
            return self.account_admin(store,token,name,payload)
        if path=='/api/my-recovery-codes':
            with store.db(True,actor=name) as db:
                if not session_user(db,token): return self.send_data({'error':'Sua sessão expirou.'},401)
                codes=account_lifecycle.new_recovery_codes(db,name,name)
            return self.send_data({'codes':codes})
        if path=='/api/routine':
            return self.handle_routine(store,token,name,payload)
        if path=='/api/password':
            return self.change_password(store,token,user,payload)
        if path=='/api/profile':
            return self.change_profile(store,token,user,payload)
        if path=='/api/office-asset' and self.command=='GET':
            ident=parse_qs(url.query).get('id',[''])[0]
            with store.db() as db:
                row=office_assets.read(db,ident)
            if not row:
                return self.send_data({'error':'Ícone não encontrado.'},404)
            body=bytes(row['data'])
            self.send_response(200)
            self.send_header('Content-Type',row['mime'])
            self.send_header('Cache-Control','private, max-age=600')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            return self.write_body(body)
        if path=='/api/state' and self.command=='GET':
            return self.read_state(store,name,role,grants,user,token)
        if self.command=='GET' and path in ('/api/history','/api/history/detail'):
            pages=account_access(user,grants)['pages']
            return self.read_history(store,path,url,pages,admin=role=='administrador',can_cost=role=='administrador' and 'finance' in grants and bool({'costs','finance'}&set(pages)))
        if path=='/api/report.pdf':
            return self.send_report(store,user,token,url,payload if self.command=='POST' else None)
        if path=='/api/actual-times.xlsx' and self.command=='GET':
            return self.send_actual_times(store)
        if path=='/api/costs' and self.command=='GET':
            return self.read_costs(store,user)
        if path=='/api/cost-order-review':
            return self.cost_order_reviews(store,path,token,user,payload)
        if path=='/api/config-package':
            if scope.restricted(user):
                raise PermissionError('A transferência exige acesso à base completa.')
            return self.transfer_config(store,path,token,name,payload)
        if path=='/api/data-maintenance':
            if self.command=='GET':
                inventory,_=data_maintenance.scan(store.path.resolve())
                return self.send_data(inventory)
            return self.maintain_data(store,path,token,name,payload)
        if self.command!='POST':
            return self.send_error(404)
        if path=='/api/mail-send':
            if scope.restricted(user):
                raise PermissionError('A distribuição de relatórios exige acesso corporativo.')
            if payload.get('action') in ('costs','company') or payload.get('kind') in ('costs','company'):
                self.require(grants,'finance')
            return self.send_mail(store,payload)
        if path in ('/api/excel-preview','/api/excel-import'):
            return self.excel_catalog(store,path,name,token,payload,size)
        if path in ('/api/cost-preview','/api/cost-import'):
            return self.cost_upload(store,path,name,token,payload,size)
        if path in ('/api/reliability-preview','/api/reliability-import'):
            return self.reliability_upload(store,path,name,token,payload,size)
        if path=='/api/reliability':
            return self.reliability_report(store,payload,user)
        if path in ('/api/reliability-settings','/api/reliability-clear'):
            return self.reliability_write(store,path,name,payload,token)
        if path=='/api/mail-test':
            if scope.restricted(user):
                raise PermissionError('A distribuição de relatórios exige acesso corporativo.')
            if payload.get('action') in ('costs','company') or payload.get('kind') in ('costs','company'):
                self.require(grants,'finance')
            return self.mail_test(store,payload,name)
        if path=='/api/data-source':
            return self.data_source(store,name,payload)
        if path=='/api/office-asset' and self.command=='POST':
            with store.db(True,actor=name) as db:
                result=office_assets.change(db,payload,name,now())
                if result.get('deleted'):
                    config,_=store.config(db)
                    cleaned=office_assets.drop_references(config,result['id'])
                    if cleaned!=config:
                        agenda_storage.write_settings(db,(encode(cleaned),))
                record_event(db,'Ícones próprios da oficina',result['id'],{'upload':'Enviou','rename':'Renomeou','replace':'Trocou','delete':'Excluiu'}[payload['action']],None,
                             encode({'nome':payload.get('label','')}))
            return self.send_data({'ok':True,**result})
        if path in ('/api/cost-plan','/api/cost-clear'):
            return self.cost_write(store,path,name,token,payload)
        if path=='/api/validate':
            with store.db() as db:
                config,_=store.config(db)
                tasks=store.describe_schedule(db,choose_scope(store.tasks(db),payload))
            validate_config(config)
            start,end=planning.planning_dates(tasks,today())
            if 'start' in payload or 'end' in payload:
                start,end=day(payload['start']),day(payload['end'])
                tasks,config,_=planning.prepare_windows(tasks,config,start,payload.get('window_mode','fixed'))
            issues=schedule(tasks,config['resources'],config['calendar'],start,end,
                            validate_only=True,allow_late=payload.get('allow_late') is True)
            capacity=team_deadline_shortfalls(tasks,config['resources'],config['calendar'],start,end)
            if issues:
                listed=[dict(id=key,kind=kind,reason=reason) for key,(kind,reason) in sorted(issues.items())]
                sample=' '.join(f"{row['id']} · {row['reason']}" for row in listed[:3])
                return self.send_data({'message':f'Estrutura válida, mas {len(listed)} atividade(s) não podem ser programadas com os recursos cadastrados. '+sample,
                                       'issues':listed[:100],'capacity':capacity})
            return self.send_data({'message':'Estrutura válida. Execute a simulação para verificar a disponibilidade dos recursos.','capacity':capacity})
        if path in ('/api/baseline-version','/api/approved-schedule'):
            # R2 (12.6): baseline aprovada por perfil. Planejador vê a versão completa; gestor e TV recebem a
            # referência sem nomes; escopo por frota continua valendo para perfis restritos.
            # O cronograma aprovado também alimenta a tela "Cronograma semanal" do Modo TV; perfis de consulta o recebem
            # sem os nomes (abaixo). A página dedicada continua só no menu do Administrador e do Planejador.
            with store.db() as db:
                config,_=store.config(db)
                pages=account_access(user,grants)['pages']
                if 'plano-aprovado' not in pages:
                    base,_=store.baselines(db)
                    if not base or payload['id']!=base['id']:
                        raise PermissionError('O histórico de versões é exclusivo de quem tem acesso ao planejamento.')
                row=db.execute('SELECT id,approved,author,data FROM baseline WHERE id=?',(payload['id'],)).fetchone()
                if not row:
                    raise ValueError('Versão do planejamento não encontrada.')
                plan=store.read_plan(db,row,labels=payload.get('labels') is True)
                if 'settings' not in pages or 'config' not in grants:
                    plan=public_availability(plan)
                limits=scope.limits_for(user,config,store.tasks(db,include_archived=True),plan['rows']) if scope.restricted(user) else None
                if limits:
                    plan=scope.plan_view(plan,limits)
                result=dict(id=row['id'],approved=row['approved'],author=row['author'],plan=plan)
                if role not in BASELINE_NAMED_ROLES:
                    result=operational_state.baseline_reference(result)
                return self.send_data(result)
        if path=='/api/simulation':
            return self.simulation(store,name,token,path,payload)
        if path=='/api/box-time':
            return self.report_box_time(store,payload,user)
        if path=='/api/order-review':
            import order_review
            with store.db() as db:
                current=session_user(db,token)
                if not current:
                    raise PermissionError('Sessão expirada.')
                grants=authorize('POST',path,current,payload)
                config,_=store.config(db)
                limits=scope.limits_for(current,config,store.tasks(db,include_archived=True))
                if payload.get('action')=='queue':
                    return self.send_data({'items':order_review.queue(store,db,current,grants,limits)})
                if payload.get('action')!='preview':
                    raise ValueError('Operação inválida.')
                can_cost=current['role']=='administrador' and 'finance' in grants and bool({'costs','finance'}&set(account_access(current,grants)['pages']))
                return self.send_data(order_review.preview(store,db,payload,grants,limits,can_cost))
        if path=='/api/fleet-passport':
            return self.send_data(fleet_passport.read(store,user,payload))
        if path in ('/api/physical','/api/fleet-progress'):
            return self.report_progress(store,path,payload,user)
        return self.write_record(store,path,name,token,payload)


def session_housekeeping(store,stop,interval=3600):
    """Remove sessões vencidas e códigos de pareamento expirados de hora em hora (antes, só no login)."""
    while not stop.wait(interval if interval else 0):
        try:
            with store.db(True,actor='Sistema') as db:
                account_lifecycle.purge(db)
        except Exception:
            logging.exception('Falha na faxina de sessões.')


def main(argv=None):
    cli=argparse.ArgumentParser(description='PCM - Planejamento e Controle da Manutenção | Oficina Agrícola - Maity')
    cli.add_argument('action',choices=['serve','user','admin','recovery-codes','accounts','backup','restore'],nargs='?',default='serve',
                     help='admin: cria o primeiro administrador ou redefine a senha de um administrador (acesso local ao servidor); '
                          'recovery-codes: gera 10 códigos de recuperação; accounts: lista as contas')
    cli.add_argument('--db')
    cli.add_argument('--bind',default='127.0.0.1')
    cli.add_argument('--port',type=int,default=8080)
    cli.add_argument('--open-browser',action='store_true',help='Abre o navegador na instância local')
    cli.add_argument('--secure-cookie',action='store_true')
    cli.add_argument('--lan-http',action='store_true',help='HTTP sem TLS para diagnóstico ou homologação isolada (produção exige HTTPS)')
    cli.add_argument('--public-origin',type=https_origin,help='Origem HTTPS do IIS no mesmo servidor')
    cli.add_argument('--name')
    cli.add_argument('--display',help='Nome de exibição (admin)')
    cli.add_argument('--environment',choices=['producao','homologacao','teste'],default='producao',
                     help='Selo exibido na tela de entrada (homologação e teste aparecem em âmbar)')
    cli.add_argument('--role',choices=PERMISSIONS,default='administrador')
    cli.add_argument('--grants',nargs='*')
    cli.add_argument('--file')
    cli.add_argument('--backup-replica',help='Diretório autorizado para a segunda cópia diária')
    cli.add_argument('--backup-retention',type=int,default=14,help='Quantidade de cópias diárias mantidas')
    cli.add_argument('--no-daily-backup',action='store_true',help='Não grava a cópia diária própria (o supervisor do PCM Server faz as cópias)')
    cli.add_argument('--tls-cert', help='Certificado HTTPS em PEM com cadeia intermediária')
    cli.add_argument('--tls-key', help='Chave privada correspondente em PEM')

    args=cli.parse_args(argv)
    if args.backup_retention<1:
        cli.error('Mantenha pelo menos uma cópia diária.')
    if bool(args.tls_cert)!=bool(args.tls_key):
        cli.error('Forneça certificado e chave TLS juntos.')
    if args.lan_http:
        from hosting_manager import private_ipv4
        try: private_ipv4(args.bind)
        except ValueError as exc: cli.error(str(exc))
        if args.action!='serve' or args.secure_cookie or args.tls_cert or args.tls_key or args.public_origin: cli.error('--lan-http não pode combinar com TLS ou IIS.')
    if args.public_origin and (args.action!='serve' or args.bind!='127.0.0.1'):
        cli.error('--public-origin requer serve com --bind 127.0.0.1.')
    if args.open_browser and (args.action!='serve' or args.bind!='127.0.0.1' or args.secure_cookie or
                              args.tls_cert or args.public_origin):
        cli.error('A abertura do navegador requer a instância HTTP local em 127.0.0.1.')
    path=Path(args.db or ROOT/'dados'/'oficina.sqlite3')
    if args.action=='restore':
        if path.exists() or not args.file or not Path(args.file).is_file():
            cli.error('Informe cópia existente e um novo caminho de banco.')
        try:
            path.parent.mkdir(parents=True,exist_ok=True)
            restore_database(args.file,path)
        except (ValueError,OSError,sqlite3.Error) as error:
            cli.error(str(error))
        return
    if args.action=='serve' and args.bind not in ('127.0.0.1','::1') and not args.tls_cert and not args.lan_http:
        cli.error('Use HTTPS ao disponibilizar a aplicação na rede.')
    if args.action=='backup' and not path.is_file():
        cli.error('Banco de origem não encontrado.')
    try:
        path.parent.mkdir(parents=True,exist_ok=True)
        if args.action=='serve':
            configure_server_logging(path)
        store=Store(path)
    except (ValueError,OSError,sqlite3.Error) as error:
        if args.action=='serve':
            logging.error('Falha ao abrir o banco da oficina: %s',error)
        cli.error(str(error))
    if args.action=='backup':
        if not args.file:
            cli.error('Informe --file.')
        store.backup(args.file)
        return
    if args.action=='user':
        if not args.name:
            cli.error('Informe --name.')
        store.user(args.name,getpass.getpass('Senha (mínimo 12 caracteres): '),args.role,args.grants)
        return
    if args.action in ('admin','recovery-codes','accounts'):
        import local_admin
        try:
            if args.action=='accounts':
                for row in local_admin.accounts(store): print(local_admin.describe(row))
            elif args.action=='admin':
                if not args.name: cli.error('Informe --name.')
                password=getpass.getpass('Nova senha (mínimo 12 caracteres): ')
                if password!=getpass.getpass('Confirme a senha: '): cli.error('As senhas não conferem.')
                result=local_admin.set_admin(store,args.name,password,display=args.display or '')
                print(('Administrador criado: ' if result['created'] else 'Senha redefinida: ')+result['name'])
                print('\n'.join(['Códigos de recuperação (guarde em local seguro; cada um vale uma vez):']+result['codes']))
            else:
                if not args.name: cli.error('Informe --name.')
                print('\n'.join(local_admin.recovery_codes(store,args.name)))
        except ValueError as error:
            cli.error(str(error))
        return
    try:
        server=BoundedServer((args.bind,args.port),API)
    except OSError as error:
        logging.error('Falha ao abrir a porta %s: %s',args.port,error)
        if error.errno==errno.EADDRINUSE or getattr(error,'winerror',None)==10048:
            cli.error(f'A porta {args.port} já está em uso. Se a oficina já estiver aberta, acesse o endereço no navegador.')
        raise
    if args.tls_cert:
        context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version=ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(args.tls_cert,args.tls_key)
        original=server.get_request
        def tls_request():
            socket,address=original()
            try:
                return context.wrap_socket(socket,server_side=True,do_handshake_on_connect=False),address
            except BaseException:
                socket.close()
                raise
        server.get_request=tls_request
    server.login_lock,server.attempts=threading.Lock(),{}
    server.tls_enabled=bool(args.tls_cert)
    server.tls_cert=args.tls_cert
    server.public_origin=args.public_origin
    server.lan_http=args.lan_http
    server.environment=args.environment
    server.store,server.secure=store,bool(args.secure_cookie or args.tls_cert or args.public_origin)
    try:
        server.security_monitor()
    except (OSError,ValueError) as error:
        server.server_close()
        cli.error(f'Política de segurança inválida ou pasta inacessível: {error}')
    try:
        server.connection_log=mobile_diagnostics.ConnectionLog(store.path)
        server.connection_event("server_started")
    except OSError:
        logging.warning("Telemetria de conexão indisponível.")
    server.planning=planning.SimulationWorker(store,process=planning.planning_process.enabled())
    server.planning.recover()
    service_stop=threading.Event()
    backups=threading.Thread(target=run_backups,args=(store,today,service_stop,args.backup_retention,args.backup_replica),
                             daemon=True)
    mails=threading.Thread(target=mailer.run_mail,args=(store,service_stop),daemon=True)
    housekeeping=threading.Thread(target=session_housekeeping,args=(store,service_stop),daemon=True)
    data_sources.recover_interrupted(store)
    sources=threading.Thread(target=data_sources.loop,args=(store,service_stop,API.excel_slot),daemon=True)
    if not args.no_daily_backup:
        backups.start()
    mails.start()
    housekeeping.start()
    sources.start()
    protocol='https' if args.tls_cert else 'http'
    url=f'{protocol}://{args.bind}:{server.server_port}'
    logging.info('PCM iniciado em %s. SQLite %s. Origem do IIS: %s.',
                 url,sqlite3.sqlite_version,args.public_origin or 'desativada')
    print(f'Curva S disponível em {url}',flush=True)
    try:
        if args.open_browser:
            import webbrowser
            threading.Thread(target=webbrowser.open,args=(url,),daemon=True).start()
        # Supervisor Windows: CTRL_BREAK encerra pelo mesmo caminho de Ctrl+C.
        import signal
        if hasattr(signal, "SIGBREAK") and threading.current_thread() is threading.main_thread():
            signal.signal(signal.SIGBREAK, signal.default_int_handler)
        # Local supervisor stop request, scoped to the child instance token.
        control_path=os.environ.get('PCM_SUPERVISOR_STOP_FILE')
        control_token=os.environ.get('PCM_SUPERVISOR_TOKEN')
        if control_path and control_token:
            def monitor_stop():
                while not service_stop.wait(0.5):
                    try:
                        if json.loads(Path(control_path).read_text(encoding='utf-8')).get('token')==control_token:
                            server.shutdown()
                            return
                    except (OSError,ValueError):
                        pass
            threading.Thread(target=monitor_stop,daemon=True).start()
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        service_stop.set()
        if backups.is_alive(): backups.join(timeout=5)
        mails.join(timeout=5)
        server.server_close()

if __name__=='__main__':
    main()
