"""Persisted planning scenarios and atomic baseline publication."""

import agenda_storage
import json
import logging
import secrets
import threading
from collections import defaultdict
from hashlib import sha256

import planning_process
from audit import record_event
from datetime import date, datetime, timedelta
from motor import (STATES, after_record_time, common_main_boxes, continuity_key, day, dispatch_order,
                   fleet_order, planned_end_day, schedule, staffing_resources)
from progress import progress_points


SCHEMA = """
CREATE TABLE IF NOT EXISTS planning_scenario (
    owner TEXT PRIMARY KEY REFERENCES users(name),
    id TEXT NOT NULL UNIQUE,
    state TEXT NOT NULL,
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS planning_publication (
    scenario_id TEXT PRIMARY KEY,
    owner TEXT NOT NULL REFERENCES users(name),
    baseline_id BIGINT NOT NULL REFERENCES baseline(id)
);
"""

RUNNING = ('running', 'cancelling')


class Conflict(ValueError):
    pass


def prepare_windows(tasks, config, start, mode):
    if mode not in ('fixed', 'shift'):
        raise ValueError('Selecione como aplicar as janelas do cenário.')
    if mode == 'fixed':
        return tasks, config, None
    reference = min((day(task['earliest']) for task in tasks if task.get('earliest')), default=None)
    delta = start - reference if reference else None
    info = dict(reference=str(reference) if reference else None, days=delta.days if delta else 0)
    if not delta:
        return tasks, config, info

    def shift_fields(row, fields):
        shifted = {**row}
        for field in fields:
            if shifted.get(field):
                try:
                    shifted[field] = str(day(shifted[field]) + delta)
                except OverflowError:
                    raise ValueError('O deslocamento deixa uma data de cadastro fora do calendário. Revise o início do cenário.') from None
        return shifted

    def shift_resource(record):
        shifted = shift_fields(record, ('start', 'end', 'cycle_start'))
        if 'periods' in record:
            shifted['periods'] = [shift_fields(period, ('start', 'end')) for period in record['periods']]
        return shifted

    resources = staffing_resources(config['resources'])
    for key in ('people', 'boxes', 'absences'):
        if key in resources:
            resources[key] = [shift_resource(row) for row in resources[key]]
    return [shift_fields(task, ('earliest', 'latest')) for task in tasks], {**config, 'resources': resources}, info


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def current_baseline(db):
    settings = json.loads(db.execute('SELECT data FROM settings WHERE id=1').fetchone()['data'])
    row = db.execute("SELECT id FROM baseline WHERE id>? AND json_extract(data,'$.reference_version') IS NULL "
                     "ORDER BY id DESC LIMIT 1",
                     (max(settings.get('catalog_reset_baseline', 0), settings.get('planning_reset_baseline', 0)),)).fetchone()
    return row['id'] if row else None


def unpack(row):
    return {**json.loads(row['data']), 'id': row['id'], 'owner': row['owner'], 'state': row['state']} if row else {}


def draft(db, owner):
    return unpack(db.execute('SELECT * FROM planning_scenario WHERE owner=?', (owner,)).fetchone())


def scenario(db, ident):
    return unpack(db.execute('SELECT * FROM planning_scenario WHERE id=?', (ident,)).fetchone())


def candidates(db, owner):
    result = []
    for row in db.execute("SELECT * FROM planning_scenario WHERE state='ready' AND owner!=? ORDER BY owner", (owner,)):
        entry = unpack(row)
        result.append({key: entry[key] for key in ('id', 'owner', 'start', 'end', 'revision', 'parent')})
    return result


def active_version(job, revision, parent):
    return job.get('revision') == revision and job.get('parent') == parent


def save(db, job):
    details = {key: value for key, value in job.items() if key not in ('owner', 'id', 'state')}
    db.execute('INSERT INTO planning_scenario(owner,id,state,data) VALUES(?,?,?,?) '
               'ON CONFLICT(owner) DO UPDATE SET id=excluded.id,state=excluded.state,data=excluded.data',
               (job['owner'], job['id'], job['state'], encode(details)))


def planning_dates(tasks, default, *, not_before=None):
    earliest=min((day(row['earliest']) for row in tasks if row.get('earliest')),default=default)
    start=max(earliest,not_before) if not_before else earliest
    return start,start+timedelta(days=min(366,(date.max-start).days))


def sequence_for(tasks, requested):
    return list(dict.fromkeys(row['fleet'] for row in dispatch_order(tasks,requested)))


def saved_group_order(tasks, initial, saved):
    order=sequence_for(tasks,initial)
    groups={row['fleet']:row['group'] for row in tasks}
    members=defaultdict(list)
    for fleet in order:
        members[groups[fleet]].append(fleet)
    for group, current in members.items():
        priority=[fleet for fleet in saved.get(group,[]) if groups.get(fleet)==group]
        ranked=set(priority)
        members[group]=iter(priority+[fleet for fleet in current if fleet not in ranked])
    return [next(members[groups[fleet]]) for fleet in order]


def move_weeks(value, rows, actual, from_day, end_day):
    if not isinstance(value, dict):
        raise ValueError('Confira as semanas de destino.')
    fleets = {row['fleet'] for row in rows}
    started = {row['fleet'] for row in rows if has_execution(actual.get(row['id']))}
    first_week = from_day - timedelta(days=from_day.weekday())
    weeks = {}
    for fleet, value_day in value.items():
        if fleet not in fleets or fleet in started:
            raise ValueError(f'A frota {fleet} precisa estar no escopo e com o início em aberto para mudar de semana.')
        if not isinstance(value_day, str):
            raise ValueError('Informe a data da semana de destino.')
        week = day(value_day)
        if week.weekday() or not first_week <= week <= end_day:
            raise ValueError(f'Frota {fleet} · semana {value_day}. Escolha uma semana a partir da semana atual, dentro do horizonte do cálculo.')
        weeks[fleet] = str(week)
    return weeks


def approved_sequence(plan):
    return plan.get('fleet_sequence') or list(dict.fromkeys(row['fleet'] for row in sorted(
        plan['rows'],key=lambda row:(row.get('start') or '9999',fleet_order(row['fleet'])))))


def execution_mark(rows, actual, positions):
    ids=sorted({row['id'] for row in rows})
    fleets=sorted({row['fleet'] for row in rows})
    versions=[[(key,actual[key]['version']) for key in ids if key in actual],
              [(fleet,positions[fleet]['id']) for fleet in fleets if fleet in positions]]
    return sha256(encode(versions).encode('utf-8')).hexdigest()


def create(db, owner, revision, start, end, allow_late, ids, replace, *, mode='fixed', shift=None,
           sequence=None, mark=None, weeks=None, prioritize_box_release=False):
    before = draft(db, owner)
    if before.get('state') in RUNNING:
        raise Conflict('Já existe um planejamento em cálculo. Aguarde ou cancele a execução.')
    if before and replace != before['id']:
        raise Conflict('Já existe um cenário salvo. Descarte-o ou confirme a substituição antes de gerar outro.')
    if before:
        discard(db, owner, before['id'], action='Substituiu')
    job = dict(state='running', id=secrets.token_hex(12), owner=owner, revision=revision,
               parent=current_baseline(db), start=str(start), end=str(end), allow_late=allow_late,
               window_mode=mode, window_shift=shift, ids=ids, progress=0,
               fleet_sequence=sequence or [], fleet_weeks=weeks or {}, execution_mark=mark,
               prioritize_box_release=prioritize_box_release)
    save(db, job)
    return job


def discard(db, owner, ident, action='Excluiu'):
    job = draft(db, owner)
    if not job or job['id'] != ident or job['state'] in RUNNING:
        raise Conflict('O cenário mudou ou ainda está em cálculo. Atualize o Planejamento e revise.')
    result = job.get('result') or {}
    snapshot = dict(situacao=job['state'], inicio=job['start'], fim=job['end'],
                    programadas=[row['id'] for row in result.get('rows', [])],
                    pendentes=[row['id'] for row in result.get('errors', [])], erro=job.get('error'))
    record_event(db, 'Planejamento simulado', ident, action, encode(snapshot))
    db.execute('DELETE FROM planning_scenario WHERE owner=? AND id=?', (owner, ident))


def clear_current(db, config, expected):
    current = current_baseline(db)
    if current != expected:
        raise Conflict('O planejamento mudou. Abra a confirmação novamente.')
    if db.execute("SELECT 1 FROM planning_scenario WHERE state IN ('running','cancelling') LIMIT 1").fetchone():
        raise Conflict('Aguarde o fim dos cálculos em andamento para excluir o planejamento.')
    discarded = db.execute('DELETE FROM planning_scenario').rowcount
    if current is not None or discarded:
        config['planning_reset_baseline'] = db.execute('SELECT COALESCE(MAX(id),0) AS id FROM baseline').fetchone()['id']
        agenda_storage.write_settings(db, (encode(config),))
        record_event(db, 'Planejamento aprovado', str(current or 'cenários'), 'Excluiu programação vigente',
                     encode(dict(versao=current, cenarios=discarded)))
    return dict(ok=True, scenarios=discarded)


class SimulationWorker:
    """Calcula os cenários fora das requisições. Com `process=True` o motor roda em outro processo (veja planning_process.py),
    para não disputar o GIL com as telas; por padrão roda em uma thread do próprio servidor."""
    def __init__(self, store, process=False):
        self.store = store
        self.lock = threading.Lock()
        self.active = {}
        self.process = process

    def calculate(self, kind, args, kwargs, cancelled, progress):
        if self.process:
            try:
                return planning_process.run(kind, args, kwargs, cancelled, progress)
            except planning_process.Unavailable as error:
                logging.warning('%s Os cálculos seguem dentro do servidor até a próxima reinicialização.', error)
                self.process = False
        return planning_process.local(kind, args, kwargs, cancelled, progress)

    def recover(self):
        with self.store.db(True) as db:
            for row in db.execute("SELECT * FROM planning_scenario WHERE state IN ('running','cancelling')").fetchall():
                job = unpack(row)
                job['state'] = 'cancelled' if job['state'] == 'cancelling' else 'interrupted'
                save(db, job)

    def status(self, job):
        if job.get('state') not in RUNNING:
            return job
        with self.lock:
            control = self.active.get(job['id'])
            return {**job, 'progress': control['progress']} if control else job

    def cancel(self, ident):
        with self.lock:
            control = self.active.get(ident)
            if control:
                control['cancel'].set()

    def launch(self, job, tasks, config, start, end, preparation, *, reprogram=None):
        ident = job['id']
        control = dict(cancel=threading.Event(), progress=0)
        with self.lock:
            self.active[ident] = control

        def compute():
            with self.store.db() as db:
                if scenario(db, ident).get('state') != 'running':
                    control['cancel'].set()
            def progress(value):
                with self.lock:
                    control['progress'] = value
            if control['cancel'].is_set():
                raise InterruptedError()
            prioritize_box_release=job.get('prioritize_box_release',False)
            if reprogram is not None:
                return self.calculate('replan', (), dict(order=job['fleet_sequence'], preparation=preparation,
                                      allow_late=job['allow_late'], fleet_weeks=job.get('fleet_weeks'),
                                      prioritize_box_release=prioritize_box_release, external_reservations=job.get('routine_reservations',()), **reprogram),
                                      control['cancel'].is_set, progress)
            return self.calculate('schedule', (tasks, config['resources'], config['calendar'], start, end),
                                  dict(allow_late=job['allow_late'], preparation=preparation,
                                       fleet_sequence=job['fleet_sequence'], fleet_weeks=job.get('fleet_weeks'),
                                       prioritize_box_release=prioritize_box_release, external_reservations=job.get('routine_reservations',())),
                                  control['cancel'].is_set, progress)

        def run():
            outcome = {}
            try:
                result = compute()
                result.setdefault('season',config['season'])
                result['window_mode'] = job['window_mode']
                result['window_shift'] = job['window_shift']
                result.setdefault('preparation',sorted(preparation))
                result['fleet_sequence'] = job['fleet_sequence']
                result['fleet_weeks'] = job.get('fleet_weeks',{})
                result['prioritize_box_release'] = job.get('prioritize_box_release',False)
                if job['window_mode']=='registered' and result['rows']:
                    result['start']=min(row['start'][:10] for row in result['rows'])
                    result['end']=max(planned_end_day(row['end']) for row in result['rows'])
                # A slot-aware simulation can still conflict with a continuous stay or
                # fixed crew between stages. Never mark such a result ready.
                if job.get('routine_reservations'):
                    import routine_maintenance as routine
                    with self.store.db() as db:
                        conf,_=self.store.config(db)
                        if routine.reservation_fingerprint(db,conf)!=job.get('routine_fingerprint'):
                            raise Conflict('As reservas de rotina mudaram durante o cálculo. Gere outro cenário.')
                        if not result['errors']:
                            routine.check_plan(db,conf,result)
                    result['routine_reservation_count']=len(job['routine_reservations'])
                    # The current application still uses the active approved plan for the official physical curve.
                    # Until the reference and dispatch plan are fully separated, integrated recalculation is a scenario only.
                    result['routine_preview_only']=job.get('parent') is not None
                outcome.update(state='blocked' if result['errors'] else 'ready', progress=1, result=result)
            except InterruptedError:
                outcome['state'] = 'cancelled'
            except (ValueError, KeyError, RecursionError, Conflict) as error:
                outcome.update(state='blocked', error=str(error))
            except Exception:
                logging.exception('Falha na simulação')
                outcome.update(state='blocked', error='Falha interna na simulação.')
            try:
                with self.store.db(True, actor=job['owner']) as db:
                    current = draft(db, job['owner'])
                    if current.get('id') == ident and current['state'] in RUNNING:
                        if current['state'] == 'cancelling':
                            outcome = {'state': 'cancelled'}
                        if 'result' in outcome and current.get('parent') is not None:
                            base,_=self.store.baselines(db)
                            if base and base['id']==current['parent']:
                                outcome['group_comparison']=group_comparison(base['plan'],outcome['result'])
                                if outcome['result'].get('routine_reservation_count'):
                                    outcome['result']['routine_impact']=routine_impact(base['plan'],outcome['result'])
                        save(db, {**current, **outcome})
            except Exception:
                logging.exception('Falha ao salvar o resultado da simulação %s', ident)
            finally:
                with self.lock:
                    self.active.pop(ident, None)

        threading.Thread(target=run, daemon=True).start()


def has_execution(actual):
    return bool(actual and (actual.get('actual_start') or actual.get('actual_end') or actual.get('pct') or
                            actual.get('status') in ('Em andamento', 'Encerrada')))


def group_comparison(approved, scenario):
    def counts(plan):
        groups=defaultdict(lambda:dict(scheduled=0,late=0,pending=0,finish='',late_fleets=0))
        late_fleets=defaultdict(set)
        fleets={}
        for row in plan['rows']:
            group=groups[row['group']]
            fleets[row['fleet']]=row['group']
            group['scheduled']+=1
            if row.get('latest') and planned_end_day(row['end'])>row['latest']:
                group['late']+=1
                late_fleets[row['group']].add(row['fleet'])
            group['finish']=max(group['finish'],row['end'])
        for row in plan.get('errors',()):
            groups[row['group']]['pending']+=1
            fleets[row['fleet']]=row['group']
        for group, members in late_fleets.items():
            groups[group]['late_fleets']=len(members)
        order=approved_sequence(plan)
        ranks={fleet:index for index,fleet in enumerate(order)}
        entries={}
        for row in plan['rows']:
            if row.get('resource')=='Principal' and row.get('box') and row.get('start'):
                fleet=row['fleet']
                entries[fleet]=min(entries.get(fleet,row['start']),row['start'])
        entry_order=sorted(entries,key=lambda fleet:(entries[fleet],ranks.get(fleet,len(ranks)),fleet_order(fleet),fleet))
        by_priority,by_entry=defaultdict(list),defaultdict(list)
        for fleet in order:
            if fleet in fleets:
                by_priority[fleets[fleet]].append(fleet)
        for fleet in entry_order:
            by_entry[fleets[fleet]].append(fleet)
        return groups,by_priority,by_entry

    def moves(old,new):
        common=set(old).intersection(new)
        return sum(a!=b for a,b in zip((f for f in old if f in common),(f for f in new if f in common)))

    before,old_order,old_entry=counts(approved)
    after,new_order,new_entry=counts(scenario)
    return [dict(group=group, approved=before[group], scenario=after[group],
                 priority_moves=moves(old_order[group],new_order[group]),
                 entry_moves=moves(old_entry[group],new_entry[group]))
            for group in sorted(before.keys() | after.keys())]


def routine_impact(approved,scenario):
    """Scenario deltas (not causal attribution, not critical-path analysis)."""
    from freshness import working_hours
    old={r['id']:r for r in approved.get('rows',[]) if r.get('end')}
    new={r['id']:r for r in scenario.get('rows',[]) if r.get('end')}
    calendar=approved['calendar']
    def delta(a,b):
        a,b=datetime.fromisoformat(a),datetime.fromisoformat(b)
        return round(working_hours(min(a,b),max(a,b),calendar,lookback_days=None)*(1 if b>=a else -1),2)
    delays=[{'id':i,'fleet':new[i]['fleet'],'end_before':old[i]['end'],'end_after':new[i]['end'],'hours':delta(old[i]['end'],new[i]['end'])} for i in sorted(old.keys()&new.keys())]
    finish_before=max((r['end'] for r in old.values()),default='');finish_after=max((r['end'] for r in new.values()),default='')
    return {'delayed':sum(r['hours']>0 for r in delays),'advanced':sum(r['hours']<0 for r in delays),'unmatched':len(old.keys()^new.keys()),
            'finish_before':finish_before,'finish_after':finish_after,'finish_delta_hours':delta(finish_before,finish_after) if finish_before and finish_after else None,
            'largest_delays':sorted((r for r in delays if r['hours']>0),key=lambda r:-r['hours'])[:20]}


def review(job, revision, base, actual, positions=None):
    if not job:
        raise Conflict('O cenário foi alterado ou descartado. Reabra o Planejamento.')
    result = job.get('result') or {}
    if job['state'] != 'ready' or not result.get('rows') or result.get('errors'):
        raise Conflict('O cenário precisa concluir a programação de todas as atividades selecionadas.')
    if result.get('resources', {}).get('loans'):
        raise Conflict('Este cenário foi calculado com cessões antigas. Gere um novo cenário antes de aprovar.')
    resources = result.get('resources', {})
    if (any(team.get('periods') or team.get('start') or team.get('end') for team in resources.get('teams', []))
            or any(person.get('assignments') or person.get('start') or person.get('end')
                   for person in resources.get('people', []))):
        raise Conflict('Este cenário foi calculado com vínculos por vigência. Gere um novo cenário antes de aprovar.')
    parent = base['id'] if base else None
    if not active_version(job, revision, parent):
        raise Conflict('O planejamento vigente ou os cadastros mudaram após o cálculo. Gere um cenário com os dados atuais.')
    if job.get('execution_mark') and job['execution_mark']!=execution_mark(base['plan']['rows'],actual,positions or {}):
        raise Conflict('Os apontamentos ou as posições dos boxes mudaram. Recalcule a sequência com os dados atuais.')
    old = {row['id']: row for row in base['plan']['rows']} if base else {}
    next_rows = {row['id']: row for row in result['rows']}
    removed = sorted(old.keys() - next_rows.keys())
    fields = ('start', 'end', 'backlog', 'duration', 'crew', 'deps', 'dependency_rules', 'box', 'team', 'people', 'slots')
    changed = [row for ident, row in next_rows.items() if ident not in old or
               any(row.get(key) != old[ident].get(key) for key in fields)]
    protected = {key for key in old if has_execution(actual.get(key))}
    added = len(next_rows.keys() - old.keys())
    lost_execution = [key for key in removed if key in protected]
    changed_work = sorted(key for key in protected & next_rows.keys() if (
                          next_rows[key]['backlog'] != old[key]['backlog'] or
                          set(next_rows[key].get('deps', [])) != set(old[key].get('deps', [])) or
                          next_rows[key].get('dependency_rules',{})!=old[key].get('dependency_rules',{})))
    return dict(id=job['id'], owner=job['owner'], baseline=parent, added=added, changed=len(changed)-added,
                removed=removed, changes=changed[:40], scheduled=len(next_rows), start=result['start'],
                end=result['end'], outside=sum(bool(row.get('latest') and planned_end_day(row['end']) > row['latest'])
                                               for row in next_rows.values()), protected_removed=lost_execution,
                execution_count=len(protected), protected_changed=changed_work,
                prioritize_box_release=result.get('prioritize_box_release',False),
                group_comparison=group_comparison(base['plan'],result) if base else [])


def elapsed_plan_slots(row, cutoff):
    kept=[]
    for slot in row.get('slots',()):
        start=datetime.fromisoformat(slot['start'])
        if start>=cutoff:
            continue
        end=datetime.fromisoformat(slot['end'])
        if end<=cutoff:
            kept.append(slot)
        elif end>start:
            minutes=(cutoff-start).total_seconds()/60
            kept.append({**slot,'end':cutoff.isoformat(),'minutes':minutes,
                         'weight':slot['weight']*minutes/slot['minutes']})
    return kept


def resource_inputs(resources):
    """Compara o que afeta o cálculo, sem usar nomes de exibição ou a planta."""
    fields = {
        'teams': ('id', 'origin', 'skills', 'group', 'classes', 'capacity', 'class_capacity'),
        'people': ('id', 'team', 'skills', 'classes', 'secondary_classes', 'scale', 'cycle_start','shifts'),
        'boxes': ('id', 'kind', 'classes', 'capacity', 'start', 'end', 'periods'),
        'absences': ('person', 'start', 'end'),
    }
    return {kind: sorted(json.dumps({key: row[key] for key in keys if row.get(key) not in (None, '', [], {})},
                                    sort_keys=True) for row in resources.get(kind, ()))
            for kind, keys in fields.items()}


def calendar_changed(plan, current):
    def inputs(calendar):
        return (sorted(calendar['weekdays']), sorted(calendar['holidays']), calendar['shifts'],
                calendar['step'], calendar.get('box_move_minutes', 0), bool(calendar.get('open_24h')))
    return inputs(plan['calendar']) != inputs(current)


def resources_changed(plan, current):
    return resource_inputs(plan['resources']) != resource_inputs(current)


def replan_sequence(plan, order, preparation, *, actual, history, observed, occupied, previous_plan=None,
                    allow_late=True, cancelled=lambda:False, progress=lambda value:None, fleet_weeks=None,
                    prioritize_box_release=None, external_reservations=()):
    if prioritize_box_release is None:
        prioritize_box_release=plan.get('prioritize_box_release',False)
    rules=plan.get('preparation')
    if rules is not None:
        preparation=[tuple(rule) for rule in rules]
    scheduled={row['id']:row for row in plan['rows']}
    previous={row['id']:row for row in (previous_plan or plan)['rows']}
    observed_crews=defaultdict(list)
    finished,pending,ongoing,actual_starts={},[],set(),{}
    clock=observed.isoformat(timespec='seconds')
    for key,row in scheduled.items():
        report=actual.get(key,{})
        start=report.get('actual_start') or ''
        end=report.get('actual_end') or ''
        if start and not after_record_time(start,clock):
            assigned=tuple(dict.fromkeys(report.get('people') or previous.get(key,row).get('people',())))
            if assigned:
                observed_crews[continuity_key(row)].append((report.get('status')==STATES[1],start,key,assigned))
        if report.get('status')==STATES[2] and end and not after_record_time(end,clock):
            finished[key]=dict(start=start,end=end)
            continue
        points=progress_points(history.get(key),report)
        done=[percent for stamp,percent in points if not after_record_time(stamp,clock)]
        remaining=1-(done[-1] if done else 0)/100
        if remaining<=0:
            remaining=1
        if start and not after_record_time(start,clock):
            ongoing.add(key)
            actual_starts[key]=start
        pending.append({**row,'duration':max(.01,row['duration']*remaining),'backlog':row['backlog']*remaining})
    start,target=planning_dates(pending,day(plan['start']),not_before=observed.date())
    completed=[]
    for key in finished:
        source=scheduled[key]
        assignment={field:previous[key][field] for field in ('team','origin','people') if field in previous.get(key,{})}
        completed.append({**source,**assignment})
    if not pending:
        return {**plan,'reprogrammed_at':clock,'rows':completed,'errors':[],'fleet_sequence':order,
                'prioritize_box_release':prioritize_box_release}
    if occupied and previous_plan is not None:
        former_boxes=common_main_boxes(pending,previous_plan['resources']['boxes'])
        current_boxes=common_main_boxes(pending,plan['resources']['boxes'])
        for fleet,box in sorted(occupied.items()):
            if box in former_boxes.get(fleet, ()) and box not in current_boxes.get(fleet, ()):
                raise ValueError(f'A frota {fleet} está no box {box}, que deixou de atender às suas etapas '
                                 'principais. Atualize a posição real da frota ou o cadastro do box para recalcular.')
    retained={}
    for specialty, observations in sorted(observed_crews.items(),key=lambda item:max(item[1]),reverse=True):
        active, _, _, latest=max(observations)
        compatible=[record for record in observations if set(latest).issubset(record[-1])]
        largest=set(max(compatible,key=lambda record:len(record[-1]))[-1])
        ordered=[*latest] if active and len(latest)<len(largest) else []
        for _, _, _, members in sorted(observations,key=lambda record:record[1:3]):
            if set(members)<=largest:
                ordered.extend(members)
        retained[specialty]=tuple(dict.fromkeys(ordered))
    result=schedule(pending,plan['resources'],plan['calendar'],start,target,cancelled,progress,allow_late=allow_late,
                    preparation=preparation,fleet_sequence=order,finished=finished,not_before=observed,
                    occupied=occupied,ongoing=ongoing,actual_starts=actual_starts,
                    fixed_crews=retained,fleet_weeks=fleet_weeks,prioritize_box_release=prioritize_box_release,
                    external_reservations=external_reservations)
    rows=completed
    for row in result['rows']:
        source=scheduled[row['id']]
        past=elapsed_plan_slots(source,observed.replace(second=0,microsecond=0)) if row['id'] in ongoing else []
        remaining=max(0,source['backlog']-sum(slot['weight'] for slot in past))
        minutes=sum(slot['minutes'] for slot in row['slots'])
        future=[{**slot,'weight':remaining*slot['minutes']/minutes} for slot in row['slots']]
        slots=past+future
        rows.append({**row,'remaining_duration':row['duration'],'remaining_backlog':row['backlog'],
                     'start':slots[0]['start'],'slots':slots,'duration':source['duration'],'backlog':source['backlog']})
    calendar_cut=observed.replace(second=0,microsecond=0).isoformat()
    elapsed_stays=[{**stay,'end':min(stay['end'],calendar_cut)} for stay in plan.get('stays',())
                   if stay['start']<calendar_cut]
    return {**plan,**result,'rows':rows,'stays':elapsed_stays+result['stays'],'reprogrammed_at':clock,
            'preparation':sorted(preparation),'fleet_sequence':order,'prioritize_box_release':prioritize_box_release}


def add_plan_version(db, plan, author, stamp):
    row = db.execute('INSERT INTO baseline(approved,author,data) VALUES(?,?,?) RETURNING id',
                     (stamp, author, encode(plan))).fetchone()
    return row['id']


def publish(db, job, author, stamp):
    ident = add_plan_version(db,job['result'],author,stamp)
    db.execute('INSERT INTO planning_publication VALUES(?,?,?)', (job['id'], job['owner'], ident))
    db.execute('DELETE FROM planning_scenario WHERE owner=? AND id=?', (job['owner'], job['id']))
    return {'ok': True, 'id': ident}
