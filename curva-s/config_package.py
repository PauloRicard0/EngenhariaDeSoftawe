"""Portable snapshot of catalogues and workshop configuration."""
import agenda_storage
import hashlib
import json
from collections import Counter, defaultdict
import re

import catalog
import layout
import office_catalog
import standards
import targets
import operational_policy
import execution_fields
import shift_catalog
from motor import box_handles, check_graph, resource_on
from storage import encode

FORMAT = 'pcm-configuracao'
VERSION = 1
MAX_BYTES = 32 * 1024 * 1024
FIELDS = ('organization','season','accent','attention','calendar','resources','equipment','class_rules',
          'fleet_sequence','group_sequences','layout','plant','office_looks','group_owners','sector_owners',
          'team_owners','targets','operational_policy','impediment_causes','shift_catalog')
REQUIRED = {'organization','season','accent','attention','calendar','resources','equipment','class_rules'}


def snapshot(db, store):
    config, _ = store.config(db)
    return dict(config={k:config[k] for k in FIELDS if k in config},
                structure=store.maintenance_structure(db), activities=store.tasks(db,include_archived=True))


def digest(value):
    raw=json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',',':'))
    return hashlib.sha256(raw.encode()).hexdigest()


def export(db, store, stamp):
    contents=snapshot(db,store)
    return dict(format=FORMAT, version=VERSION, exported_at=stamp, contents=contents, checksum=digest(contents))


def indexed(rows, keys):
    if not isinstance(rows,list):
        raise ValueError('Lista de registros inválida no pacote.')
    result={}
    for row in rows:
        key=tuple(row[k] for k in keys)
        if key in result:
            raise ValueError('Registro repetido no pacote: '+' · '.join(key))
        result[key]=row
    return result


def delta(before, after):
    return dict(added=len(after.keys()-before.keys()),removed=len(before.keys()-after.keys()),
                updated=sum(before[k]!=after[k] for k in before.keys() & after.keys()))


def review(db, store, package, validators, positions, today):
    if not isinstance(package,dict) or package.get('format')!=FORMAT or package.get('version')!=VERSION:
        raise ValueError('Selecione um pacote de configuração PCM versão 1.')
    incoming=package.get('contents')
    if not isinstance(incoming,dict) or set(incoming)!={'config','structure','activities'} or digest(incoming)!=package.get('checksum'):
        raise ValueError('O pacote está incompleto ou foi modificado. Exporte uma nova cópia.')
    current,revision=store.config(db)
    before=snapshot(db,store)
    source=incoming['config']
    if not REQUIRED<=source.keys() or source.keys()-set(FIELDS):
        raise ValueError('Configuração incompleta ou incompatível.')
    config={**{k:v for k,v in current.items() if k not in FIELDS},**source}
    if 'plant' in source:
        office_catalog.normalize_plant(source['plant'])
    if 'layout' in source:
        layout.normalize_layout(source['layout'])
    if 'office_looks' in source:
        office_catalog.normalize_looks(source['office_looks'])
    if 'targets' in source:
        targets.normalize(source['targets'])
    if 'operational_policy' in source:
        operational_policy.validate(source['operational_policy'])
    elif 'operational_policy' in current:
        config['operational_policy']=current['operational_policy']
    if 'impediment_causes' in source:
        config['impediment_causes']=execution_fields.normalize_impediment_catalog(
            source['impediment_causes'],source['impediment_causes'])
    elif 'impediment_causes' in current:
        config['impediment_causes']=current['impediment_causes']
    if 'shift_catalog' not in source and 'shift_catalog' in current:
        config['shift_catalog']=current['shift_catalog']
    config=shift_catalog.prepare_config(config,current,importing=True)
    validate,stage_data,check_stages,task_data,equipment_data=validators
    standards.text(config['organization'],'a organização',limit=standards.MAX_TEXT,required=False)
    standards.text(config['season'],'a safra',limit=20)
    if not re.fullmatch(r'#[0-9a-fA-F]{6}',config['accent']):
        raise ValueError('Cor principal inválida.')
    validate(config)
    standards.normalize_calendar(config['calendar'])
    standards.normalize_resources(config['resources'],source['class_rules'].keys())
    equipment=indexed(config['equipment'],('fleet',))
    for row in equipment.values():
        equipment_data(row,editing=True)
        office_catalog.icon(row.get('office_icon'),'fleet')
        office_catalog.model(row.get('office_model'))
    for rules in source['class_rules'].values():
        first=standards.day(rules.get('earliest'),'o início da janela')
        last=standards.day(rules.get('latest'),'o fim da janela')
        if first and last and first>last or 'priority' in rules and not (type(rules['priority']) is int and 0<=rules['priority']<=100):
            raise ValueError('Janela ou prioridade por classe inválida.')
    for order in [source.get('fleet_sequence',[]),*source.get('group_sequences',{}).values()]:
        if not isinstance(order,list) or any(not isinstance(f,str) for f in order) or len(order)!=len(set(order)):
            raise ValueError('Sequência de frotas inválida no pacote.')
    stages=indexed(incoming['structure'],('cls','stage'))
    previous_stages=indexed(before['structure'],('cls','stage'))
    by_class=defaultdict(list)
    boxes={row['id']:row for row in config['resources']['boxes']}
    for row in stages.values():
        stage_data(row,row['position'],editing=True)
        if row.get('box_mode')=='fixed' and row['box'] not in boxes:
            raise ValueError('Box ausente na estrutura: '+row['box'])
        by_class[row['cls']].append(row)
    for rows in by_class.values():
        check_stages(rows)
    activities=indexed(incoming['activities'],('id',))
    old=indexed(before['activities'],('id',))
    for (key,),row in activities.items():
        if task_data(row,editing=True)['id']!=key:
            raise ValueError('A chave da atividade diverge da frota e da etapa.')
        if not row.get('archived') and row.get('required_box') and (
                row['required_box'] not in boxes or not box_handles(boxes[row['required_box']],row)):
            raise ValueError('Box ausente ou incompatível na atividade '+key)
    active={key:row for (key,),row in activities.items() if not row.get('archived')}
    check_graph(active,{})
    base,_=store.baselines(db)
    retired={k[0] for k in old if k not in activities or
             not old[k].get('archived') and activities[k].get('archived')}
    catalog.verify_archive(db,retired,list(active.values()),base)
    linked=set(store.actual(db))
    for query in ('SELECT activity FROM commitment','SELECT activity FROM finance','SELECT planned_id FROM substitution'):
        linked.update(r[0] for r in db.execute(query))
    locked=sorted(k for k in linked if (k,) in old and activities.get((k,))!=old[(k,)])
    if locked:
        raise ValueError('Atividade com operação registrada no destino diverge do pacote: '+', '.join(locked[:8]))
    occupancy=Counter()
    for fleet,position in positions.items():
        box=position.get('box')
        if not box:
            continue
        item=equipment.get((fleet,))
        if not item:
            item=next((a for a in active.values() if a['fleet']==fleet),None)
        if not item or item.get('archived') or box not in boxes or boxes[box]['classes'] and item['class'] not in boxes[box]['classes']:
            raise ValueError(f'A frota {fleet} ocupa o box {box} no destino. Confira a classe e a posição.')
        occupancy[box]+=1
    for box,count in occupancy.items():
        if (resource_on(boxes[box],today) or {}).get('capacity',0)<count:
            raise ValueError(f'O box {box} tem {count} frotas no destino e a capacidade importada é insuficiente.')
    stats={'Frotas':delta(indexed(before['config']['equipment'],('fleet',)),equipment),
           'Estrutura de manutenção':delta(previous_stages,stages),'Atividades do escopo':delta(old,activities)}
    for k,title in [('teams','Equipes'),('people','Executantes'),('boxes','Boxes')]:
        stats[title]=delta(indexed(current['resources'][k],('id',)),indexed(config['resources'][k],('id',)))
    stats['Janelas por classe']=delta(current['class_rules'],source['class_rules'])
    settings=[k for k in FIELDS if before['config'].get(k)!=source.get(k)]
    changed=bool(settings or any(any(counts.values()) for counts in stats.values()))
    token=digest([store.identity(db),revision,digest(before),package['checksum']])
    summary=dict(stats=stats,fields=settings,changed=changed,review=token)
    return summary,(config,previous_stages,stages,old,activities)


def apply(db,changes):
    config,previous,stages,old,activities=changes
    for key in old.keys()-activities.keys():
        db.execute('DELETE FROM activity WHERE id=?',key)
    for key in previous.keys()-stages.keys():
        db.execute('DELETE FROM maintenance_structure WHERE class_name=? AND stage=?',key)
    for key,row in stages.items():
        if previous.get(key)!=row:
            db.execute('INSERT INTO maintenance_structure VALUES(?,?,?) ON CONFLICT(class_name,stage) DO UPDATE SET data=excluded.data',
                       (*key,encode(row)))
    for key,row in activities.items():
        if old.get(key)!=row:
            db.execute('INSERT INTO activity VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data',
                       (row['id'],row['fleet'],row['stage'],encode(row)))
    agenda_storage.write_settings(db,(encode(config),))
