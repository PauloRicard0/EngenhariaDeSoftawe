"""Domain validation for maintenance structures, activities and resources."""
import json
import catalog as catalog_ops
import standards
import office_catalog
from motor import number, day

def structure_data(item,position,known=None,*,editing=False):
    known=known or {}
    fresh=(lambda style:style) if known else (lambda style:None)
    fields=dict(cls=standards.text(item.get('cls'),'a classe operacional',vocabulary=known.get('classes'),style=fresh('category')),
                stage=standards.key(item.get('stage'),'a etapa',check_delimiters=not editing),
                system=standards.text(item.get('system'),'o sistema',limit=standards.MAX_TEXT,style=fresh('sentence')),
                activity=standards.text(item.get('activity'),'a atividade',limit=standards.MAX_TEXT,style=fresh('sentence')),
                sector=standards.text(item.get('sector'),'o setor de origem',vocabulary=known.get('sectors'),style=fresh('category')))
    crew=number(item.get('crew'),1,100)
    if crew!=int(crew):
        raise ValueError('Informe um número inteiro de executantes.')
    deps=list(dict.fromkeys(value.strip() for value in item.get('deps',[]) if value.strip()))
    explicit={key:item[key] for key in ('box_mode','preparation') if key in item}
    result=dict(**fields, deps=deps, dependency_rules=dependency_data(item,deps),backlog=float(number(item.get('backlog'),0,100000)),
                days=float(number(item.get('days'),0,10000)), crew=int(crew),
                effort=float(number(item.get('effort'),0,1000000)), mandatory=item.get('mandatory') is True,
                box=str(item.get('box') or '').strip(), position=position,**explicit)
    result=catalog_ops.stage_settings(result)
    if result['box_mode'] not in ('none','group','fixed') or result['box_mode']=='fixed' and not result['box']:
        raise ValueError('Escolha como vincular o box da etapa.')
    if type(result['preparation']) is not bool:
        raise ValueError('Indique se a etapa prepara a entrada no box.')
    return result


def dependency_data(item,deps):
    data=item.get('dependency_rules',{})
    if not isinstance(data,dict) or data.keys()-set(deps):
        raise ValueError('Associe a regra de dependência a uma predecessora da atividade.')
    result={}
    for key,rule in data.items():
        if (not isinstance(rule,dict) or rule.get('type') not in ('TI','II') or
                type(rule.get('lag')) is not int or not 0<=rule['lag']<=525600):
            raise ValueError('Use TI ou II e uma defasagem em minutos de até 365 dias.')
        if rule['type']!='TI' or rule['lag']:
            result[key]={'type':rule['type'],'lag':rule['lag']}
    return result

def validate_structure_dependencies(stages):
    resolved=set()
    pending={row['stage']:set(row['deps']) for row in stages}
    for stage,deps in pending.items():
        missing=deps-pending.keys()
        if missing:
            raise ValueError(f'Etapa {stage} tem predecessoras ausentes nesta classe: '+', '.join(sorted(missing)))
    while pending:
        ready={stage for stage,deps in pending.items() if deps<=resolved}
        if not ready:
            raise ValueError('As predecessoras formam uma dependência circular.')
        resolved.update(ready)
        pending={stage:deps for stage,deps in pending.items() if stage not in ready}

def known_fleets(config,tasks,rows=()):
    """Frotas conhecidas pelo PCM: atividades, cadastro de equipamentos e plano aprovado."""
    return ({task['fleet'] for task in tasks}|{item['fleet'] for item in config.get('equipment',[]) if item.get('fleet')}
            |{row['fleet'] for row in rows})


def order_service(value):
    value = standards.squash(value) or 'A DEFINIR'
    if len(value) > 120:
        raise ValueError('Informe uma ordem de serviço com até 120 caracteres.')
    return value


def verify_order_service(db,key,value):
    from os_policy import require_order
    row=db.execute('SELECT a.data actual,t.data task FROM actual a JOIN activity t ON t.id=a.id WHERE a.id=?',(key,)).fetchone()
    if row:
        record=json.loads(row['actual']); prior=record.get('os') or json.loads(row['task']).get('os')
        if record.get('actual_start'):
            try: previous=require_order(prior)
            except ValueError: previous=None
            if previous and previous!=value: raise ValueError('O.S. já vinculada à execução. A correção exige conciliação e preservação do histórico.')
    records = db.execute('SELECT data FROM finance WHERE activity=?',(key,))
    if any(record['category']=='Realizado' and record['os']!=value
           for record in (json.loads(row['data']) for row in records)):
        raise ValueError('A O.S. está vinculada a um custo realizado. A conciliação deve ser tratada antes de alterá-la.')


def task_data(item,known=None,*,editing=False):
    known=known or {}
    fresh=(lambda style:style) if known else (lambda style:None)    # sem cadastro conhecido, nada é "nome novo"
    t={'fleet':standards.key(item.get('fleet'),'a frota',upper=True,vocabulary=known.get('fleets'),
                             check_delimiters=not editing),
       'stage':standards.key(item.get('stage'),'o ID da etapa',check_delimiters=not editing),
       'equipment':standards.text(item.get('equipment'),'o equipamento',limit=standards.MAX_TEXT,style=fresh('title')),
       'group':standards.text(item.get('group'),'o grupo',vocabulary=known.get('groups'),style=fresh('category')),
       'class':standards.text(item.get('class'),'a classe operacional',vocabulary=known.get('classes'),style=fresh('category')),
       'sector':standards.text(item.get('sector'),'o setor',vocabulary=known.get('sectors'),style=fresh('category'))}
    t['id']=t['fleet']+'|'+t['stage']
    t['os']=order_service(item.get('os'))
    t['resource']=standards.squash(item.get('resource',''))
    if item.get('required_box'):
        t['required_box']=standards.squash(item['required_box'])
    t['deps']=[standards.squash(x) for x in item.get('deps',[]) if standards.squash(x)]
    t['dependency_rules']=dependency_data(item,t['deps'])
    if 'preparation' in item:
        if type(item['preparation']) is not bool:
            raise ValueError('Indique se a atividade prepara a entrada no box.')
        t['preparation']=item['preparation']
    t['backlog']=float(number(item.get('backlog'),0,100000))
    t['duration']=float(number(item.get('duration'),0,10000))
    if t['duration']<.01:
        raise ValueError('Informe duração produtiva de pelo menos 0,01 h.')
    t['crew']=int(number(item.get('crew'),1,100))
    if number(item.get('crew'),1,100)!=t['crew']:
        raise ValueError('O tamanho da equipe deve ser inteiro.')
    priority=number(item.get('priority',0),0,100)
    if priority!=int(priority):
        raise ValueError('Informe uma prioridade inteira.')
    t['priority']=int(priority)
    for field in ('earliest','latest'):
        t[field]=standards.day(item.get(field),'o período da atividade')
    if t['earliest'] and t['latest'] and t['earliest']>t['latest']:
        raise ValueError('Fim da janela é anterior ao início.')
    return t

def validate_config(conf):
    cal=conf['calendar']
    if not cal['weekdays'] or any(x not in range(7) for x in cal['weekdays']):
        raise ValueError('Informe dias de trabalho entre 0 (segunda) e 6 (domingo).')
    for d in cal['holidays']:
        day(d)
    if type(cal.get('open_24h', False)) is not bool:
        raise ValueError('Informe se a estrutura da oficina funciona 24 horas por dia.')
    standards.validate_shift_periods(cal['shifts'])
    if not cal['shifts'] or not 5<=cal['step']<=120 or not isinstance(cal['step'],int):
        raise ValueError('Informe os turnos e um passo inteiro de 5 a 120 minutos.')
    move=cal.get('box_move_minutes',0)
    if type(move) is not int or not 0<=move<=1440:
        raise ValueError('Informe de 0 a 1.440 minutos para o deslocamento entre boxes.')
    number(conf['attention'],1,7)
    if not isinstance(conf['season'],str) or not conf['season'].strip():
        raise ValueError('Informe a safra.')
    res=conf['resources']
    occupied_positions=set()
    available_positions=office_catalog.positions(office_catalog.plant_of(conf))
    for kind in ('teams','people','boxes'):
        seen=set()
        for item in res[kind]:
            if not isinstance(item.get('id'),str) or not item['id'].strip() or standards.fold(item['id']) in seen:
                raise ValueError('Identificadores de recursos devem ser preenchidos e únicos, sem diferença de maiúsculas ou acentos.')
            seen.add(standards.fold(item['id']))
            if kind in ('teams','boxes') and (type(item['capacity']) is not int or item['capacity']<1):
                raise ValueError('Capacidade inteira positiva exigida: '+item['id'])
            if kind=='teams' and not isinstance(item['skills'],list):
                raise ValueError('Informe especialidades como uma lista.')
            if kind=='boxes':
                periods=item.get('periods')
                for i,period in enumerate(periods if periods is not None else [item]):
                    start=period.get('start') or '0001-01-01'
                    end=period.get('end') or '9999-12-31'
                    if day(start)>day(end) or type(period.get('capacity')) is not int or period['capacity']<1:
                        raise ValueError('Capacidade ou vigência inválida: '+item['id'])
                    if i and start<=(periods[i-1].get('end') or '9999-12-31'):
                        raise ValueError(f'As vigências de {item["id"]} estão sobrepostas. Use datas sem dias em comum.')
                if not item['kind'] or not isinstance(item['classes'],list):
                    raise ValueError('Informe o tipo de box e a lista de classes.')
                if 'name' in item and not isinstance(item['name'],str):
                    raise ValueError('Informe um nome válido para o box.')
                office_catalog.icon(item.get('office_icon'),'box')
                positions=item.get('positions',[])
                if not isinstance(positions,list) or any(type(key) is not str or key not in available_positions for key in positions):
                    raise ValueError('Selecione posições livres previstas na planta da oficina.')
                if occupied_positions.intersection(positions) or len(set(positions))!=len(positions):
                    raise ValueError('Cada posição na planta pode ser vinculada a apenas um box.')
                occupied_positions.update(positions)
    teams={t['id'] for t in res['teams']}
    people={p['id'] for p in res['people']}
    if any(p['team'] not in teams for p in res['people']):
        raise ValueError('A equipe habitual de cada executante deve existir.')
    for person in res['people']:
        if person.get('scale'):
            standards.scale(person['scale'])
            if not person.get('cycle_start'):
                raise ValueError(f"Informe o primeiro dia de trabalho do ciclo da escala de {person['id']}.")
            day(person['cycle_start'])
    absences=res.get('absences',[])
    for index,absence in enumerate(absences):
        if absence['person'] not in people:
            raise ValueError(f"Há ausência cadastrada para {absence['person']}, que não está entre os executantes. "
                             'Exclua a ausência antes de excluir o executante.')
        if not absence.get('kind') or day(absence['start'])>day(absence['end']):
            raise ValueError('Ausência inválida. Confira tipo e período: o último dia não pode ser anterior ao primeiro.')
        if any(absence['person']==other['person'] and absence['start']<=other['end'] and other['start']<=absence['end']
               for other in absences[:index]):
            raise ValueError('Ausências sobrepostas: '+absence['person']+'. Ajuste as datas para que não tenham dias em comum.')

