"""Conversão e atualização dos cadastros vindos de planilhas."""
from collections import defaultdict
from datetime import date, datetime
import re

import office_catalog
import standards
from catalog import IMPORT_SECTIONS, stage_settings, update_class_windows
from excel_preview import clean, normalized, sheet_records
from motor import box_handles, number, resource_on


def group_box_classes(rules, templates):
    """Uma classe com etapas só em boxes específicos não transforma seu grupo em box principal."""
    uses_group={}
    for row in templates:
        key=standards.fold(row['cls'])
        uses_group[key]=uses_group.get(key,False) or stage_settings(row)['box_mode']=='group'
    result=defaultdict(list)
    for cls,rule in rules.items():
        group=standards.fold(rule.get('group'))
        if group and uses_group.get(standards.fold(cls),True):
            result[group].append(cls)
    return result


def read_catalog(workbook, sections=IMPORT_SECTIONS):
    def fail(sheet, detail):
        raise ValueError(f'{sheet} · {detail}')

    def read(section, sheet, header, *, optional=(), **fields):
        if section not in sections or sheet not in workbook.sheetnames:
            return []
        return sheet_records(workbook, sheet, header, fields, fail,optional=optional)

    def unique(rows, *fields):
        result = {}
        for row in rows:
            key = tuple(required(row[field]) for field in fields)
            if len(key) == 1:
                key = key[0]
            if key in result:
                raise ValueError(f'Chave repetida na planilha · {key}')
            result[key] = row
        return result

    def required(value):
        value = clean(value)
        if not value or value in ('#REF!', '#N/A', '#VALUE!', '#DIV/0!', '#NAME?', '#NUM!', '#NULL!'):
            raise ValueError('Há campos obrigatórios vazios ou com erro de fórmula. Revise e salve a planilha no Excel.')
        return value

    def iso(value):
        if isinstance(value, datetime):
            return value.date().isoformat()
        if isinstance(value, date):
            return value.isoformat()
        if not clean(value):
            return ''
        try:
            return standards.day(clean(value))
        except ValueError:
            raise ValueError('Revise as células de data da planilha. Use datas do Excel ou o formato DD/MM/AAAA.') from None

    start_headers=('INÍCIO','INÍCIO DE MANUTENÇÃO','INÍCIO DA MANUTENÇÃO','DATA DE INÍCIO')
    end_headers=('FIM','FINAL DA MANUTENÇÃO','FIM DE MANUTENÇÃO','FIM DA MANUTENÇÃO','DATA DE FIM')
    windows = unique(read('class_rules', 'PLANEJAMENTO', 3, cls=('CLASSE OPERACIONAL','CLASSE'), group=('BOX DO GRUPO','GRUPO'),
                          start=start_headers,end=end_headers,priority=('PRIORIDADE CLASSE','PRIORIDADE'),
                          optional=('priority','start','end')), 'cls')
    assets = unique(read('fleets', 'FROTA_MANUTENÇÃO', 3, fleet='EQUIPAMENTO', cls='CLASSE OPERACIONAL',
                         equipment='DSC.MODELO/VERSÃO'), 'fleet')
    structure = unique(read('structure', 'ESTRUTURA_MANUTENÇÃO', 3, cls='CLASSE OPERACIONAL', stage='ID_ETAPA',
                            system='SISTEMA', activity='ATIVIDADE', sector='SETOR DE ORIGEM', pred='PREDECESSORA',
                            backlog='BACKLOG_ATIVIDADE', days='DURAÇÃO (DIAS)', crew='MÃO DE OBRA NECESSÁRIA',
                            effort='ESFORÇO MÃO DE OBRA (HH)',
                            mandatory='ETAPA OBRIGATÓRIA DA CLASSE? (S/N)', box='BOX NECESSÁRIO',
                            preparation=('PREPARAÇÃO','PREPARAÇÃO PARA BOX'),box_mode=('VÍNCULO DO BOX','VÍNCULO DE BOX'),
                            optional=('preparation','box_mode')), 'cls', 'stage')
    team_fields = dict(origin='SETOR ORIGEM',group='GRUPO DE ATENDIMENTO',capacity='PESSOAS') if 'teams' in sections else {}
    person_fields = dict(people='EXECUTANTES') if 'people' in sections else {}
    roster = read('teams' if team_fields else 'people','PADRONIZAÇÕES_OFICINA',2,id='EQUIPES',**team_fields,**person_fields)
    templates = []
    for (cls, stage), row in structure.items():
        deps = [dep for dep in re.split(r'\s*[;,]\s*', clean(row['pred'])) if dep]
        mandatory = normalized(row['mandatory'])
        if mandatory not in ('S', 'N'):
            raise ValueError(f'Informe S ou N em etapa obrigatória para {cls}, etapa {stage}.')
        crew=number(row['crew'],1,100)
        if crew!=int(crew):
            raise ValueError(f'Informe um número inteiro de pessoas para {cls}, etapa {stage}.')
        crew=int(crew)
        explicit={}
        if clean(row['preparation']):
            flag=normalized(row['preparation'])
            if flag not in ('S','N','SIM','NAO'):
                raise ValueError(f'Informe S ou N em Preparação para {cls}, etapa {stage}.')
            explicit['preparation']=flag in ('S','SIM')
        if clean(row['box_mode']):
            modes={'SEM BOX':'none','GRUPO':'group','BOX DO GRUPO':'group','ESPECIFICO':'fixed','BOX ESPECIFICO':'fixed'}
            mode=modes.get(normalized(row['box_mode']))
            if not mode or mode=='fixed' and not clean(row['box']):
                raise ValueError(f'Confira o vínculo de box de {cls}, etapa {stage}.')
            explicit['box_mode']=mode
        templates.append(dict(
            cls=cls, stage=stage, system=required(row['system']), activity=required(row['activity']),
            sector=required(row['sector']), deps=deps, backlog=float(number(row['backlog'],0,100000)),
            days=float(number(row['days'],0.00001,10000)), crew=crew,
            effort=float(number(row['effort'],0,1000000)),
            mandatory=mandatory == 'S', box=clean(row['box']),**explicit,
        ))

    boxes = defaultdict(list)
    explicit_types={}
    for row in read('boxes', 'BOX SIMULTANEO', 3, id='BOX', capacity='CAPACIDADE SIMULTÂNEA', start=start_headers,end=end_headers,
                    kind=('TIPO DE BOX','TIPO DE RECURSO'),optional=('kind',)):
        ident=required(row['id'])
        boxes[ident].append(dict(start=iso(row['start']),end=iso(row['end']),capacity=row['capacity']))
        if clean(row['kind']):
            kind='Principal' if normalized(row['kind'])=='PRINCIPAL' else clean(row['kind'])
            if ident in explicit_types and explicit_types[ident]!=kind:
                raise ValueError(f'Use o mesmo tipo de recurso em todas as vigências do box {ident}.')
            explicit_types[ident]=kind
    main_classes = group_box_classes(windows,templates)
    windows_by_name = {standards.fold(cls): row for cls, row in windows.items()}

    teams = {}
    people = {}
    for row in roster:
        team = required(row['id'])
        if team_fields:
            group = required(row['group'])
            origin = required(row['origin'])
            coverage = [] if normalized(group) == 'DIVERSOS' else standards.team_groups({'group': group})
            record = dict(id=team, origin=origin, skills=[origin], capacity=row['capacity'],
                          group='; '.join(standards.unique_list(coverage)))
            if team in teams and teams[team] != record:
                raise ValueError(f'Consolide setor, grupo e capacidade da equipe {team} em um único cadastro.')
            teams[team] = record
        if not person_fields or (not team_fields and not clean(row['people'])):
            continue
        for value in required(row['people']).split(','):
            if not value.strip():
                continue
            identifier, *name = re.split(r'\s+[–-]\s+', value.strip(), maxsplit=1)
            previous = people.get(identifier)
            if previous and previous['team'] != team:
                raise ValueError(f'A matrícula {identifier} aparece em mais de uma equipe. Use uma equipe habitual '
                                 'e configure as classes principais e de apoio no cadastro do executante.')
            people[identifier] = dict(id=identifier, team=team, name=name[0] if name else (previous or {}).get('name', ''))

    def resource_history(identifier, periods):
        ordered = sorted(periods, key=lambda row: row['start'])
        result = dict(id=identifier, **ordered[0])
        if len(ordered) > 1:
            result['periods'] = ordered
        return result

    resources = dict(teams=sorted(teams.values(), key=lambda row: row['id']),
                     boxes=[], people=sorted(people.values(), key=lambda row: row['id']))
    for identifier, periods in sorted(boxes.items()):
        group_key = standards.fold(identifier)
        resources['boxes'].append(dict(resource_history(identifier, periods),
                                       kind=explicit_types.get(identifier,'Principal' if group_key in main_classes else identifier),
                                       classes=sorted(main_classes.get(group_key, ()))
                                       if explicit_types.get(identifier,'Principal')=='Principal' else []))
    holidays,unblocked = set(),set()
    for row in read('holidays', 'FERIADOS', 2, date=('DATA_FERIADO','DATA DO FERIADO','DATA'), block=('BLOQUEIA PLANEJAMENTO?','BLOQUEIA')):
        flag=normalized(row['block'])
        if flag not in ('S','N','SIM','NAO'):
            raise ValueError('Informe S ou N para o bloqueio de cada feriado.')
        (holidays if flag in ('S','SIM') else unblocked).add(required(iso(row['date'])))
    if holidays & unblocked:
        raise ValueError('Uma data de feriado foi marcada com dois bloqueios diferentes.')

    if not (assets or templates or windows or holidays or unblocked or any(resources.values())):
        raise ValueError('A planilha não contém registros de cadastro nas partes selecionadas. Confira as abas ou use o modelo disponível no site.')
    equipment = []
    for fleet, asset in assets.items():
        cls = required(asset['cls'])
        window = windows_by_name.get(standards.fold(cls))
        equipment.append(dict(fleet=fleet,equipment=required(asset['equipment']),
                              group=required(window['group']) if window else '',**{'class':cls}))
    class_rules = {}
    for cls,row in windows.items():
        first,last = iso(row['start']),iso(row['end'])
        if first and last and first > last:
            raise ValueError(f'A janela da classe {cls} termina antes do início.')
        class_rules[cls] = dict(earliest=first,latest=last,group=row['group'] and required(row['group']) or '')
        if clean(row['priority']):
            priority=number(row['priority'],0,100)
            if priority!=int(priority):
                raise ValueError(f'Informe prioridade inteira da classe {cls}.')
            class_rules[cls]['priority']=int(priority)
    return dict(equipment=equipment, class_rules=class_rules, resources=resources,
                holidays=sorted(holidays),unblocked_holidays=sorted(unblocked),structure=templates,box_types=explicit_types)


def standardize_catalog(catalog, config, tasks=(), structure=()):
    """Grava cada nome com uma única grafia: a já cadastrada ou, se nova, a mais usada na planilha."""
    resources = catalog['resources']
    box_ids = [row['id'] for row in resources['boxes']] + [row['id'] for row in config['resources']['boxes']]
    incoming = dict(
        classes=[row['class'] for row in catalog['equipment']] + list(catalog['class_rules']) +
                [row['cls'] for row in catalog['structure']] + [name for box in resources['boxes'] for name in box['classes']],
        groups=[row['group'] for row in catalog['equipment']] + [rule['group'] for rule in catalog['class_rules'].values()] +
               [name for team in resources['teams'] for period in team.get('periods', [team])
                for name in standards.team_groups(period)] + box_ids,
        sectors=[row['sector'] for row in catalog['structure']] + [period['origin'] for team in resources['teams']
                                                                  for period in team.get('periods', [team])])
    existing = dict(classes=standards.class_names(config, structure, tasks),
                    groups=standards.Vocabulary([*standards.group_names(config, tasks), *box_ids]),
                    sectors=standards.sector_names(config, structure, tasks))
    pick = {}
    for kind, values in incoming.items():
        fresh = standards.Vocabulary(values)
        # Um nome já cadastrado mantém a grafia guardada. Um nome novo usa a grafia mais frequente da
        # planilha, no padrão de caixa do sistema.
        pick[kind] = lambda value, kind=kind, fresh=fresh: standards.registered(existing[kind], value, 'category', fresh)
    classes, groups, sectors = pick['classes'], pick['groups'], pick['sectors']
    boxes = standards.Vocabulary(box_ids)
    kinds = standards.Vocabulary([*(box.get('kind', '') for box in resources['boxes']), *catalog.get('box_types', {}).values()])
    registered_kinds = standards.kind_names(config, tasks)

    catalog['equipment'] = [dict(row, **{'class': classes(row['class'])}, group=groups(row['group']) if row['group'] else '',
                                 equipment=standards.display_name(row['equipment'], 'title'))
                            for row in catalog['equipment']]
    catalog['class_rules'] = {classes(name): dict(rule, group=groups(rule['group']) if rule.get('group') else '')
                              for name, rule in catalog['class_rules'].items()}
    catalog['structure'] = [dict(row, cls=classes(row['cls']), sector=sectors(row['sector']),
                                 system=standards.display_name(row['system'], 'sentence'),
                                 activity=standards.display_name(row['activity'], 'sentence'),
                                 box=boxes.canonical(row['box']) if boxes.knows(row['box']) else row['box'])
                            for row in catalog['structure']]
    for team in resources['teams']:
        for period in [team, *team.get('periods', [])]:
            period['origin'] = sectors(period['origin'])
            period['group'] = '; '.join(standards.unique_list(groups(name) for name in standards.team_groups(period)))
        team['skills'] = sorted({sectors(skill) for skill in team['skills']})
    for box in resources['boxes']:
        box['classes'] = sorted({classes(name) for name in box['classes']})
        box['kind'] = standards.registered(registered_kinds, box['kind'], 'category', kinds)
    if 'box_types' in catalog:
        catalog['box_types'] = {ident: standards.registered(registered_kinds, kind, 'category', kinds)
                                for ident, kind in catalog['box_types'].items()}
    return catalog


def prepare_catalog(store, db, config, catalog, validate_config, validate_structure, today, positions, *,
                    sections=IMPORT_SECTIONS):
    catalog = standardize_catalog(catalog, config, store.tasks(db, include_archived=True), store.maintenance_structure(db))
    settings = {**config, 'resources': dict(config['resources']), 'calendar': dict(config['calendar'])}
    totals = []
    def count(label, old, new):
        created = len(new.keys() - old.keys())
        updated = sum(old[key] != new[key] for key in old.keys() & new.keys())
        totals.append(dict(label=label, created=created, updated=updated, unchanged=len(new) - created - updated))

    tasks = store.tasks(db,include_archived=True)
    old_equipment = {row['fleet']:row for row in config['equipment']}
    for task in tasks:
        old_equipment.setdefault(task['fleet'],{key:task[key] for key in ('fleet','equipment','group','class')})
    incoming_equipment = {}
    for row in catalog['equipment']:
        prior=old_equipment.get(row['fleet'],{})
        if prior.get('archived'):
            continue
        group=row['group'] or config['class_rules'].get(row['class'],{}).get('group') or (prior.get('group') if prior.get('class')==row['class'] else '')
        if not group:
            raise ValueError(f'Informe o grupo de atendimento da classe {row["class"]} na aba PLANEJAMENTO.')
        incoming_equipment[row['fleet']]={**row,'group':group}
        for field in ('office_icon','office_model'):
            if field in prior:
                incoming_equipment[row['fleet']][field]=prior[field]
    if 'fleets' in sections:
        count('Frotas', old_equipment, incoming_equipment)
        settings['equipment'] = list({**old_equipment,**incoming_equipment}.values())
    changes = {}
    for task in tasks:
        equipment=incoming_equipment.get(task['fleet'])
        if not equipment or task.get('archived'):
            continue
        if task['class']!=equipment['class']:
            raise ValueError(f'Edite a classe da frota {task["fleet"]} no site. Ela tem atividades no escopo.')
        updated={**task,**{key:value for key,value in equipment.items() if key not in ('office_icon','office_model')}}
        if updated!=task:
            changes[task['id']]=updated

    rules = config['class_rules']
    if 'class_rules' in sections:
        count('Janelas e prioridade por classe', rules, catalog['class_rules'])
        settings['class_rules'] = {**rules,**catalog['class_rules']}
    inherited = update_class_windows((changes.get(task['id'],task) for task in tasks),
                                     rules,settings['class_rules'])
    if inherited:
        totals.append(dict(label='Janelas de atividades',created=0,updated=len(inherited),unchanged=0))
    changes.update({task['id']:task for task in inherited})
    existing_structure = {(row['cls'], row['stage']):row for row in store.maintenance_structure(db)}
    incoming_structure = {}
    position=max((row['position'] for row in existing_structure.values()),default=0)
    for row in catalog['structure']:
        key=row['cls'],row['stage']
        prior=existing_structure.get(key)
        if prior is None:
            position+=1
        stage={**row,'position':prior['position'] if prior else position}
        if prior and 'preparation' not in stage:
            stage['preparation']=prior['preparation']
        incoming_structure[key]=stage_settings(stage)
    if 'structure' in sections:
        count('Estrutura de manutenção por classe', existing_structure, incoming_structure)
        by_class=defaultdict(list)
        for row in {**existing_structure,**incoming_structure}.values():
            by_class[row['cls']].append(row)
        for rows in by_class.values():
            validate_structure(rows)
    registered_kinds=standards.kind_names(config,tasks) if 'boxes' in sections else None
    for key, label in (('teams', 'Equipes'), ('people', 'Executantes'), ('boxes', 'Boxes')):
        if key not in sections:
            continue
        old = {row['id']: row for row in config['resources'][key]}
        new = {row['id']: row for row in catalog['resources'][key]}
        if key in ('teams', 'people'):
            previous = {standards.fold(identifier): row for identifier, row in old.items()}
            for identifier, record in new.items():
                saved = previous.get(standards.fold(identifier), {})
                fields = ('classes', 'class_capacity') if key == 'teams' else (
                    'classes', 'secondary_classes', 'skills', 'scale', 'cycle_start', 'shift_id', 'shifts')
                record.update({field: saved[field] for field in fields if field in saved})
                if key == 'teams' and saved.get('skills') and saved['skills'] != [saved.get('origin')]:
                    # A planilha informa apenas a origem. Preserve a cobertura escolhida no cadastro.
                    record['skills'] = saved['skills']
        if key == 'people':
            names=standards.Vocabulary(row['id'] for row in settings['resources']['teams'])
            for record in new.values():
                if not names.knows(record['team']):
                    raise ValueError(f'Cadastre a equipe {record["team"]} ou importe Equipes junto com Executantes.')
                record['team']=names.canonical(record['team'])
        if key == 'boxes':
            templates={**existing_structure,**incoming_structure}
            main_classes=group_box_classes(settings['class_rules'],templates.values())
            types=catalog.get('box_types',{})
            for identifier,record in new.items():
                classes=sorted(main_classes.get(standards.fold(identifier),()))
                existing=old.get(identifier,{})
                inferred='Principal' if classes else standards.registered(registered_kinds,identifier,'category')
                record['kind']=types.get(identifier,existing.get('kind',inferred))
                record['classes']=(classes if record['kind']=='Principal' else []) or existing.get('classes',[])
                for field in ('name','positions','office_icon'):
                    if field in existing:
                        record[field]=existing[field]
        count(label, old, new)
        settings['resources'][key] = list({**old, **new}.values())
    if 'holidays' in sections:
        old = set(config['calendar']['holidays'])
        new = set(catalog['holidays'])
        count('Feriados bloqueantes', dict.fromkeys(old), dict.fromkeys(new))
        unblocked=set(catalog.get('unblocked_holidays',()))
        totals[-1]['removed']=len(old & unblocked)
        settings['calendar']['holidays'] = sorted((old | new)-unblocked)
    validate_config(settings)
    if 'boxes' in sections and catalog['resources']['boxes']:
        settings['resources']['boxes']=office_catalog.box_defaults(settings['resources']['boxes'],office_catalog.plant_of(settings))
        active_boxes = {row['id']: resource_on(row, today) for row in settings['resources']['boxes']}
        types=catalog.get('box_types',{})
        new_boxes={row['id']:row for row in settings['resources']['boxes']}
        old_boxes={row['id']:row for row in config['resources']['boxes']}
        for task in tasks:
            ident=task.get('required_box')
            if ident in types and ident in old_boxes and box_handles(old_boxes[ident],task) and not box_handles(new_boxes[ident],task):
                raise ValueError(f'Revise o tipo no box {ident} ou o vínculo da atividade {task["id"]} no cadastro.')
        occupancy = defaultdict(int)
        for position in positions.values():
            if position['box']:
                occupancy[position['box']] += 1
        for box, occupants in occupancy.items():
            resource = active_boxes.get(box)
            if resource is None or occupants > resource['capacity']:
                raise ValueError(f'O box {box} tem ocupação real incompatível com a capacidade ou vigência resultante.')
    changed_structure = [row for key,row in incoming_structure.items() if existing_structure.get(key) != row]
    return settings, list(changes.values()), totals, changed_structure
