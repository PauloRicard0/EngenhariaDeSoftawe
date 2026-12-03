"""Archive catalog entries while preserving their identifiers and audit history."""

import agenda_storage
import json
from unicodedata import normalize

from planning import Conflict, current_baseline, encode
from audit import record_event
from standards import Vocabulary
from motor import check_graph


IMPORT_SECTIONS = ('fleets', 'class_rules', 'structure', 'teams', 'people', 'boxes', 'holidays')
REMOVE_SECTIONS = (*IMPORT_SECTIONS, 'activities', 'absences', 'loans')


def close_catalog_waits(db, *, activities=(), fleets=(), all_waits=False, remove_boxes=False):
    """Retiring a catalogue item ends its wait, without erasing the audited episode."""
    import reform_queue
    activities, fleets = set(activities), set(fleets)
    actor, stamp = db.execute('SELECT audit_actor(),audit_stamp()').fetchone()
    for row in db.execute('SELECT fleet,data FROM reform_queue').fetchall():
        value = json.loads(row['data'])
        if value.get('status') not in ('waiting', 'suspended'):
            continue
        if all_waits or remove_boxes or row['fleet'] in fleets or value.get('activity') in activities:
            reform_queue.close(db, row['fleet'], actor, stamp,
                               'Espera encerrada pela retirada ou pelo arquivamento do cadastro.')


def select_sections(values, allowed):
    if values is None:
        return allowed
    if (not isinstance(values, list) or not values or
            any(not isinstance(value, str) or value not in allowed for value in values)):
        raise ValueError('Selecione pelo menos uma parte válida dos cadastros.')
    return tuple(key for key in allowed if key in values)


def verify_archive(db, ids, tasks, baseline):
    if not ids:
        return
    approved = {row['id'] for row in baseline['plan']['rows']} if baseline else set()
    if approved & ids:
        raise Conflict('Há etapas no planejamento vigente. Aprove um novo plano sem essas etapas antes de arquivar.')
    downstream = next((row['id'] for row in tasks if not row.get('archived') and row['id'] not in ids and
                       ids.intersection(row.get('deps', []))), None)
    if downstream:
        raise Conflict('A etapa é predecessora de '+downstream+'. Revise essa dependência antes de arquivar.')
    for table, key in (('actual','id'), ('finance','activity'), ('substitution','planned_id')):
        linked = next((row[key] for row in db.execute(f'SELECT DISTINCT {key} FROM {table}') if row[key] in ids), None)
        if linked:
            raise Conflict('A etapa '+linked+' tem apontamentos, custos ou trocas registrados e permanece no cadastro.')


def change_archive(db, config, tasks, baseline, positions, kind, key, restore):
    if kind not in ('activity', 'equipment') or not isinstance(key, str) or not key:
        raise ValueError('Selecione uma atividade ou frota cadastrada.')
    fleet_fields = ('fleet', 'equipment', 'group', 'class')
    registered = {row['fleet']: row for row in config.get('equipment', [])}
    if kind == 'equipment':
        fleet_rows = [row for row in tasks if row['fleet'] == key]
        equipment = registered.get(key)
        if equipment is None and fleet_rows:
            equipment = {field: fleet_rows[0][field] for field in fleet_fields}
        if not equipment or bool(equipment.get('archived')) != restore:
            raise Conflict('O cadastro da frota mudou. Atualize a tela.')
        if not restore and positions.get(key, {}).get('box'):
            raise Conflict('Registre a saída da frota do box antes de arquivar.')
        target = [row for row in fleet_rows if row.get('archive_fleet')] if restore else [
            row for row in fleet_rows if not row.get('archived')]
    else:
        target = [row for row in tasks if row['id'] == key and bool(row.get('archived')) == restore]
        if not target:
            raise Conflict('A atividade mudou. Atualize o cadastro.')
        if restore and registered.get(target[0]['fleet'], {}).get('archived'):
            raise Conflict('Restaure a frota antes de restaurar esta etapa.')

    ids = {row['id'] for row in target}
    if restore:
        available = ids | {row['id'] for row in tasks if not row.get('archived')}
        missing = {dep for row in target for dep in row.get('deps', []) if dep not in available}
        if missing:
            raise Conflict('Restaure primeiro as predecessoras '+', '.join(sorted(missing))+'.')
    else:
        verify_archive(db, ids, tasks, baseline)
        close_catalog_waits(db, activities=ids, fleets=(key,) if kind == 'equipment' else ())

    for row in target:
        updated = {**row}
        if restore:
            updated.pop('archived', None)
            updated.pop('archive_fleet', None)
        else:
            updated.update(archived=True, archive_fleet=(kind == 'equipment'))
        db.execute('UPDATE activity SET data=? WHERE id=?', (encode(updated), row['id']))
        record_event(db, 'Arquivo de atividades', row['id'], 'Restaurou' if restore else 'Arquivou',
                         encode(row), encode(updated))

    if kind == 'equipment':
        updated = {**equipment}
        if restore:
            updated.pop('archived', None)
        else:
            updated['archived'] = True
        registered[key] = updated
        config = {**config, 'equipment': list(registered.values())}
        record_event(db, 'Equipamento', key, 'Restaurou' if restore else 'Arquivou',
                         encode(equipment), encode(updated))
    agenda_storage.write_settings(db, (encode(config),))


def reset_status(db, config, tasks, positions):
    resources = config['resources']
    fleets = {task['fleet'] for task in tasks}
    fleets.update(row['fleet'] for row in config.get('equipment', []) if not row.get('archived'))
    counts = dict(fleets=len(fleets), activities=len(tasks), class_rules=len(config['class_rules']),
                  structure=db.execute('SELECT COUNT(*) AS total FROM maintenance_structure').fetchone()['total'],
                  **{key: len(resources.get(key, [])) for key in ('teams', 'people', 'boxes', 'loans', 'absences')},
                  holidays=len(config['calendar']['holidays']))
    reason = ''
    if any(db.execute(f'SELECT 1 FROM {table} LIMIT 1').fetchone()
             for table in ('actual', 'finance', 'substitution')):
        reason = 'Esta base tem apontamentos, custos ou trocas registrados. Use uma base separada para começar com cadastros vazios.'
    elif any(db.execute(f'SELECT 1 FROM {table} LIMIT 1').fetchone()
             for table in ('commitment', 'cost_line', 'cost_plan', 'financial_baseline', 'cost_line_history')):
        reason = 'Esta base tem datas prometidas, custos importados ou custos planejados. Use uma base separada para começar com cadastros vazios.'
    elif any(row['box'] for row in positions.values()):
        reason = 'Registre a saída das frotas que ainda estão nos boxes antes de retirar os cadastros.'
    elif db.execute("SELECT 1 FROM planning_scenario WHERE state IN ('running','cancelling') LIMIT 1").fetchone():
        reason = 'Aguarde o fim do cálculo ou cancele o cenário antes de retirar os cadastros.'
    elif not any(counts.values()):
        reason = 'Os cadastros ativos já estão vazios.'
    return dict(counts=counts, reason=reason, baseline=current_baseline(db))


def reset(db, config, tasks, status, backup):
    close_catalog_waits(db, all_waits=True)
    db.execute('DELETE FROM fleet_readiness')
    db.executemany('DELETE FROM activity WHERE id=?', [(task['id'],) for task in tasks])
    db.execute('DELETE FROM maintenance_structure')
    db.execute('DELETE FROM planning_scenario')
    settings = {**config, 'resources': {**config['resources'], 'teams': [], 'people': [], 'boxes': [], 'loans': [], 'absences': []},
                'calendar': {**config['calendar'], 'holidays': []}, 'class_rules': {},
                'equipment': [row for row in config.get('equipment', []) if row.get('archived')], 'fleet_sequence': [], 'group_sequences': {}}
    if status['baseline'] is not None:
        settings['catalog_reset_baseline'] = status['baseline']
    db.execute('UPDATE database_identity SET value=lower(hex(randomblob(16))) WHERE id=1')
    agenda_storage.write_settings(db, (encode(settings),))
    record_event(db, 'Cadastros', 'Retirada em lote', 'Retirou', encode(status['counts']),
                 encode(dict(copia=backup, planejamento_encerrado=status['baseline'])))


def partial_retirement(db, config, tasks, structure, baseline, positions, sections):
    resources = config['resources']
    active_tasks = [row for row in tasks if not row.get('archived')]
    active_fleets = {row['fleet']: row for row in config['equipment'] if not row.get('archived')}
    for row in active_tasks:
        active_fleets.setdefault(row['fleet'], {key:row[key] for key in ('fleet','equipment','class','group')})
    counts = dict(fleets=len(active_fleets), activities=len(active_tasks), class_rules=len(config['class_rules']),
                  structure=len(structure), holidays=len(config['calendar']['holidays']),
                  **{key:len(resources.get(key, ())) for key in ('teams','people','boxes','absences','loans')})
    counts = {key:counts[key] for key in sections}
    result = dict(counts=counts, reason='', sections=sections, baseline=baseline['id'] if baseline else None)
    approved = baseline['plan'] if baseline else {}
    rows = approved.get('rows', ())
    try:
        if not any(counts.values()):
            raise Conflict('As partes selecionadas já estão vazias.')
        if db.execute("SELECT 1 FROM planning_scenario WHERE state IN ('running','cancelling') LIMIT 1").fetchone():
            raise Conflict('Aguarde o fim do cálculo ou cancele o cenário antes de retirar os cadastros.')
        if counts.get('fleets'):
            if any(row['fleet'] in active_fleets for row in rows):
                raise Conflict('O plano vigente contém frotas desta seleção. Revise o plano antes de arquivá-las.')
            if any(position.get('box') for position in positions.values()):
                raise Conflict('Registre a saída das frotas dos boxes antes de arquivar o cadastro de frotas.')
            if active_tasks and 'activities' not in sections:
                raise Conflict('Inclua Atividades do escopo para arquivar as frotas com etapas cadastradas.')
        if 'activities' in sections:
            verify_archive(db, {row['id'] for row in active_tasks}, tasks, baseline)
        if counts.get('teams'):
            if resources['people'] and 'people' not in sections:
                raise Conflict('Inclua Executantes para retirar as equipes habituais.')
            if any(row.get('team') for row in rows):
                raise Conflict('O plano vigente usa equipes. Revise o plano antes de retirar essas equipes.')
        if counts.get('people'):
            if resources.get('absences') and 'absences' not in sections:
                raise Conflict('Inclua Ausências para retirar os executantes vinculados.')
            if any(row.get('people') for row in rows):
                raise Conflict('O plano vigente tem executantes atribuídos. Revise o plano antes de retirá-los.')
        if (counts.get('teams') or counts.get('people')) and resources.get('loans') and 'loans' not in sections:
            raise Conflict('Inclua Cessões antigas para retirar equipes ou executantes vinculados.')
        if counts.get('boxes'):
            if any(position.get('box') for position in positions.values()):
                raise Conflict('Registre a saída das frotas dos boxes antes de retirar os boxes.')
            if approved.get('stays') or any(row.get('box') for row in rows):
                raise Conflict('O plano vigente usa boxes. Revise o plano antes de retirar os boxes.')
            if any(row.get('required_box') for row in active_tasks) and 'activities' not in sections:
                raise Conflict('Há atividades com box específico. Revise os vínculos ou inclua Atividades do escopo.')
            if any(stage_settings(row)['box_mode']=='fixed' for row in structure) and 'structure' not in sections:
                raise Conflict('A estrutura de manutenção exige boxes específicos. Revise os vínculos ou inclua a Estrutura de manutenção.')
    except Conflict as issue:
        result['reason'] = str(issue)
        return result, config, []

    updated = {**config, 'resources': {**resources, **{key: [] for key in
                ('teams','people','boxes','loans','absences') if key in sections}}}
    if 'holidays' in sections:
        updated['calendar'] = {**config['calendar'], 'holidays': []}
    changes = []
    if 'activities' in sections:
        changes = [{**row,'archived':True,'archive_fleet':'fleets' in sections} for row in active_tasks]
    if 'class_rules' in sections:
        updated['class_rules'] = {}
        if 'activities' not in sections:
            clear_rules = {name: {'priority':0} for name in config['class_rules']}
            changes = update_class_windows(active_tasks, config['class_rules'], clear_rules)
            result['updated_windows'] = len(changes)
    if 'fleets' in sections:
        archived = [row for row in config['equipment'] if row.get('archived')]
        updated['equipment'] = archived + [{**row,'archived':True} for row in active_fleets.values()]
        updated['fleet_sequence'] = []
        updated['group_sequences'] = {}
    return result, updated, changes


def retire_parts(db, status, settings, tasks, backup):
    close_catalog_waits(db, activities=(task['id'] for task in tasks if task.get('archived')),
                       fleets=(row['fleet'] for row in settings.get('equipment', [])
                               if row.get('archived') and 'fleets' in status['sections']),
                       remove_boxes='boxes' in status['sections'])
    db.executemany('UPDATE activity SET data=? WHERE id=?', [(encode(task),task['id']) for task in tasks])
    if 'structure' in status['sections']:
        db.execute('DELETE FROM maintenance_structure')
    agenda_storage.write_settings(db, (encode(settings),))
    record_event(db, 'Cadastros', 'Retirada por partes', 'Retirou', encode(status['counts']),
                 encode(dict(copia=backup, atividades_atualizadas=status.get('updated_windows',0))))


def inherit_class_window(task, previous, current):
    fields = ('earliest', 'latest')
    updated = dict(task)
    for field in fields:
        if not task.get(field) or task[field] == previous.get(field):
            updated[field] = current.get(field) or ''
    if updated['earliest'] and updated['latest'] and updated['earliest'] > updated['latest']:
        raise ValueError(f'O período da classe conflita com a janela específica da atividade {task["id"]}. Revise as datas dessa atividade.')
    return updated


def update_class_windows(tasks, previous_rules, current_rules):
    changes = []
    for task in tasks:
        if task.get('archived'):
            continue
        before = previous_rules.get(task['class'], {})
        after = current_rules.get(task['class'], {})
        if all(before.get(field,'') == after.get(field,'') for field in ('earliest','latest','priority')):
            continue
        updated = inherit_class_window(task, before, after)
        if 'priority' in after and task.get('priority',0)==before.get('priority',0):
            updated['priority']=after['priority']
        if updated != task:
            changes.append(updated)
    return changes


def stage_settings(stage):
    """Converte vínculos dos cadastros anteriores para campos explícitos."""
    def plain(value):
        return normalize('NFKD',value).encode('ascii','ignore').decode().upper()
    box=stage.get('box') or ''
    previous_mode='group' if box.upper().replace('_',' ')=='BOX GRUPO' else 'fixed' if box else 'none'
    mode=stage.get('box_mode',previous_mode)
    prior_preparation=plain(stage.get('sector',''))=='LUBRIFICACAO' and any(
        word in plain(stage.get('activity','')) for word in ('LAVAGEM','LAVAR'))
    return {**stage,'box_mode':mode,'box':box if mode=='fixed' else '',
            'preparation':stage.get('preparation',prior_preparation)}


# Campos da estrutura de manutenção. O.S., janelas, prioridades e demais dados da frota são individuais.
SCOPE_STAGE_FIELDS = ('sector','duration','backlog','crew','resource','required_box','deps','dependency_rules','preparation')


def scope_from_catalog(config, tasks, templates, normalize_task, *, optional=False, classification="",
                       synchronize=False, protected=()):
    """Prepare a revisão do escopo sem gravar atividades."""
    existing = {task['id']:task for task in tasks}
    archived = {task['id'] for task in tasks if task.get('archived')}
    classes = {}
    for stage in templates:
        classes.setdefault(stage['cls'], {})[stage['stage']] = stage
    boxes = {box['id']:box for box in config['resources']['boxes']}
    box_names=Vocabulary(boxes)
    from work_periods import duration_minutes
    hours_per_day = sum(duration_minutes(start,end) for start,end in config['calendar']['shifts'])/60
    additions, updates, retained, outside, excluded = [], [], [], [], []
    defaults={'required_box':'','dependency_rules':{}}
    missing = set()
    classification = Vocabulary(row['class'] for row in config['equipment']).canonical(classification) if classification else ''
    fleets = {row['fleet']:row for row in config['equipment'] if not row.get('archived')
              and (not classification or row['class']==classification)}
    if synchronize:
        outside = [row['id'] for row in tasks if not row.get('archived') and
                   (not classification or row['class']==classification) and
                   (row['fleet'] not in fleets or row['stage'] not in classes.get(fleets[row['fleet']]['class'], {}))]
    for key,fleet in fleets.items():
        cls = fleet['class']
        stages = classes.get(cls)
        if not stages:
            missing.add(cls)
            continue
        selected = set(stages) if optional else {ident for ident,row in stages.items() if row['mandatory']}
        if synchronize:
            selected.update(ident for ident in stages if (activity_id:=f'{key}|{ident}') in existing
                            and activity_id not in archived and activity_id not in protected)
        queue = list(selected)
        while queue:
            for dep in stages[queue.pop()]['deps']:
                if dep not in stages:
                    raise ValueError(f'A classe {cls} tem uma predecessora sem cadastro: etapa {dep}.')
                if dep not in selected:
                    selected.add(dep)
                    queue.append(dep)
        for ident,row in stages.items():
            activity_id=f'{key}|{ident}'
            previous=existing.get(activity_id)
            if previous and not synchronize:
                continue
            if ident not in selected and not (synchronize and activity_id in protected and previous):
                continue
            if activity_id in archived:
                excluded.append(activity_id)
                continue
            row=stage_settings(row)
            box_id = row['box']
            resource = ''
            if row['box_mode']=='group':
                group_box=box_names.canonical(fleet['group'])
                box_id=group_box if group_box in boxes else ''
                resource = 'Principal'
            elif box_id:
                box_id=box_names.canonical(box_id)
                if box_id not in boxes:
                    if activity_id in protected:
                        retained.append(activity_id)
                        continue
                    raise ValueError(f'Cadastre o box {box_id} da classe {cls}, etapa {ident}, antes de atualizar o escopo.')
                resource = boxes[box_id]['kind']
            deps = [f'{key}|{dep}' for dep in row['deps']]
            dependency_rules={f'{key}|{dep}':rule for dep,rule in row.get('dependency_rules',{}).items()}
            rules = {field:value for field,value in config['class_rules'].get(cls,{}).items()
                     if field in ('earliest','latest','priority')}
            activity = normalize_task(dict(**fleet, **rules, stage=ident, sector=row['sector'],
                duration=row['days']*hours_per_day, backlog=row['backlog'], crew=row['crew'],
                resource=resource, required_box=box_id, deps=deps,dependency_rules=dependency_rules,
                preparation=row['preparation']))
            if previous is None:
                additions.append(activity)
            else:
                fields=[field for field in SCOPE_STAGE_FIELDS
                        if activity.get(field, defaults.get(field)) != previous.get(field, defaults.get(field))]
                if not fields:
                    continue
                if activity_id in protected:
                    retained.append(activity_id)
                    continue
                updated={**previous}
                for field in fields:
                    if field in activity:
                        updated[field]=activity[field]
                    else:
                        updated.pop(field,None)
                updates.append((updated,fields))
            if len(additions)+len(updates)>20000:
                raise ValueError('A revisão passa de 20.000 atividades. Atualize uma classe por vez.')
    changes=additions+[row for row,_ in updates]
    for activity in changes:
        if archived.intersection(activity['deps']):
            raise ValueError(f'Restaure as predecessoras arquivadas de {activity["id"]} antes de atualizar o escopo.')
    if synchronize and changes:
        active={key:row for key,row in existing.items() if key not in archived}
        active.update((row['id'],row) for row in changes)
        roots=[row['id'] for row in additions]+[row['id'] for row,fields in updates if 'deps' in fields]
        check_graph(active, (), roots=roots)
    return additions, updates, dict(missing=sorted(missing), protected=sorted(retained),
                                    outside=sorted(outside), archived=sorted(excluded))
