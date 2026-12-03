"""Escopo de frotas por usuário.

Um encarregado ou gestor pode ficar restrito a frotas avulsas, a grupos ou a classes inteiras. A restrição vale
no servidor: os dados enviados à tela já saem filtrados e as gravações de outras frotas são recusadas.
Administrador e Planejador nunca ficam restritos.
"""
import json

RESTRICTABLE = ('encarregado', 'gestor')
KINDS = ('fleets', 'groups', 'classes')
DENIED = 'Esta frota não está entre as suas. Peça ao administrador para ajustar seu acesso.'


def attributes(config, tasks, rows=()):
    """Grupo e classe de cada frota, do cadastro de equipamentos e das atividades."""
    found = {}
    for item in [*rows, *tasks, *config.get('equipment', [])]:
        if item.get('fleet'):
            found[item['fleet']] = {'group': item.get('group') or '', 'class': item.get('class') or ''}
    return found


def known_values(config, tasks):
    """Frotas, grupos e classes cadastrados, para validar o que o administrador escolhe."""
    found = attributes(config, tasks)
    return {'fleets': set(found),
            'groups': {item['group'] for item in found.values() if item['group']},
            'classes': {item['class'] for item in found.values() if item['class']}}


def normalize(value, role, known):
    """Valida o escopo enviado pelo administrador e devolve o texto a gravar ('' = sem restrição)."""
    if value in (None, False) or (isinstance(value, dict) and not value.get('restricted')):
        return ''
    if not isinstance(value, dict):
        raise ValueError('Escopo de frotas inválido.')
    if role not in RESTRICTABLE:
        raise ValueError('Somente Encarregado e Gestor podem ter acesso restrito a frotas.')
    chosen = {}
    for kind in KINDS:
        entries = value.get(kind) or []
        if (not isinstance(entries, list) or any(not isinstance(entry, str) or not entry for entry in entries)
                or len(entries) > 2000):
            raise ValueError('Escopo de frotas inválido.')
        missing = sorted(set(entries) - known[kind])
        if missing:
            label = {'fleets': 'A frota', 'groups': 'O grupo', 'classes': 'A classe'}[kind]
            raise ValueError(f'{label} {missing[0]} não está cadastrada.')
        chosen[kind] = sorted(set(entries))
    if not any(chosen.values()):
        raise ValueError('Escolha ao menos uma frota, grupo ou classe para o acesso restrito.')
    return json.dumps(chosen, ensure_ascii=False, separators=(',', ':'))


def restricted(user):
    """A conta tem escopo gravado e um perfil que aceita restrição."""
    return bool(user['scope']) and user['role'] in RESTRICTABLE


class Limits:
    def __init__(self, raw, attrs):
        stored = json.loads(raw)
        self.fleets, self.groups, self.classes = (frozenset(stored.get(kind, [])) for kind in KINDS)
        self.attrs = attrs

    def allows(self, fleet):
        if fleet in self.fleets:
            return True
        found = self.attrs.get(fleet)
        return bool(found) and (found['group'] in self.groups or found['class'] in self.classes)

    def require(self, *fleets):
        if not all(self.allows(fleet) for fleet in fleets):
            raise PermissionError(DENIED)


def limits_for(user, config, tasks, rows=()):
    """Restrição da conta ou None quando ela enxerga todas as frotas."""
    if not restricted(user):
        return None
    return Limits(user['scope'], attributes(config, tasks, rows))


def summary(raw):
    """Contagens do escopo para a lista de usuários. None = todas as frotas."""
    return json.loads(raw) if raw else None


def plan_view(plan, limits):
    """Plano aprovado só com as frotas permitidas."""
    if not plan:
        return plan
    allowed = limits.allows
    view = dict(plan)
    visible_ids = {r['id'] for r in (*plan.get('rows', []), *plan.get('errors', []))
                   if isinstance(r, dict) and r.get('id') and allowed(r.get('fleet'))}

    def dependencies(row):
        visible = dict(row)
        for field in ('deps', 'blockers'):
            if field in row:
                visible[field] = [key for key in row[field] if key in visible_ids]
        if 'dependency_rules' in row:
            visible['dependency_rules'] = {k: v for k, v in row['dependency_rules'].items() if k in visible_ids}
        return visible

    view['rows'] = [dependencies(row) for row in plan.get('rows', []) if allowed(row['fleet'])]
    if 'fleet_weeks' in plan:
        view['fleet_weeks'] = {fleet: week for fleet, week in plan['fleet_weeks'].items() if allowed(fleet)}
    if 'stays' in plan:
        view['stays'] = [stay for stay in plan['stays'] if allowed(stay.get('fleet'))]
    if 'fleet_sequence' in plan:
        view['fleet_sequence'] = [fleet for fleet in plan['fleet_sequence'] if allowed(fleet)]
    # Reasons are useful only when the two fleets belong to the visible scope.
    if 'entry_observations' in plan:
        view['entry_observations'] = {fleet:item for fleet,item in plan['entry_observations'].items()
                                      if allowed(fleet) and allowed(item['passed_by'])}
    if 'entry_waits' in plan:
        view['entry_waits']={fleet:periods for fleet,periods in plan['entry_waits'].items() if allowed(fleet)}
    if 'entry_delays' in plan:
        view['entry_delays']={fleet:{**item,'waiting':[other for other in item.get('waiting',[]) if allowed(other)]}
                              for fleet,item in plan['entry_delays'].items() if allowed(fleet)}
    if 'deadline_alerts' in plan:
        view['deadline_alerts']=[item for item in plan['deadline_alerts']
                                 if all(allowed(fleet) for fleet in item['fleets']+item['competing'])]
    if 'capacity_details' in plan:
        ids={row['id'] for row in view['rows']}
        view['capacity_details']={key:item for key,item in plan['capacity_details'].items() if key in ids}
    if 'errors' in plan:
        view['errors'] = []
        for item in plan['errors']:
            if not isinstance(item, dict) or item.get('id') not in visible_ids:
                continue
            entry = dependencies(item)
            # Engine diagnostics can interpolate several fleets into a single sentence.
            # Recompose scoped messages from structured references that the user may see.
            if entry.get('deps'):
                entry['reason'] = 'Confira as predecessoras pendentes: ' + ', '.join(entry['deps']) + '.'
            else:
                entry['reason'] = 'Confira a janela, as precedências e os recursos desta etapa.'
            view['errors'].append(entry)
    return view


def replan_fleets(item):
    decision = item.get('decision') or {}
    return (item['fleet'], item['partner'],
            *(decision[key] for key in ('partner', 'first', 'second') if key in decision),
            *(decision.get('previous') or {}), *((item.get('applied') or {}).get('starts') or {}))


def state_view(state, limits):
    """Dados de /api/state restritos às frotas permitidas."""
    allowed = limits.allows
    def visible_entry(entry):
        result=dict(entry)
        if 'box_options' in result:
            result['box_options']=sorted(({key:value for key,value in option.items() if key not in ('occupied','free')}
                                   for option in result['box_options']),key=lambda option:option.get('box',''))
        # Joint recommendations and global capacity counters include other fleets.
        result.pop('recommended_now',None)
        return result
    by_fleet = lambda items: {fleet: value for fleet, value in items.items() if allowed(fleet)}
    view = dict(state)
    config = dict(state['config'])
    config['equipment'] = [item for item in config.get('equipment', []) if allowed(item.get('fleet'))]
    if 'fleet_sequence' in config:
        config['fleet_sequence'] = [fleet for fleet in config['fleet_sequence'] if allowed(fleet)]
    if 'group_sequences' in config:
        config['group_sequences'] = {group:visible for group,order in config['group_sequences'].items()
                                     if (visible:=[fleet for fleet in order if allowed(fleet)])}
    view['config'] = config
    view['tasks'] = [dict(task) for task in state['tasks'] if allowed(task['fleet'])]
    if 'archived_tasks' in state:
        view['archived_tasks'] = [task for task in state['archived_tasks'] if allowed(task['fleet'])]
    ids = {task['id'] for task in view['tasks']}
    baseline = state.get('baseline')
    if baseline:
        view['baseline'] = dict(baseline, plan=plan_view(baseline['plan'], limits))
        ids |= {row['id'] for row in view['baseline']['plan']['rows']}
    for task in view['tasks']:
        if 'deps' in task:
            task['deps'] = [dep for dep in task['deps'] if dep in ids]
        if 'dependency_rules' in task:
            task['dependency_rules'] = {k: v for k, v in task['dependency_rules'].items() if k in ids}
    if 'finance' in state:
        view['finance'] = [item for item in state['finance'] if item.get('activity') in ids]
    view['actual'] = {key: value for key, value in state['actual'].items() if key in ids}
    for key in ('commitments', 'stale_updates', 'delay_stages', 'box_pending_exits'):
        view[key] = [item for item in state.get(key, []) if allowed(item['fleet'])]
    view['operation_blockers'] = {
        key: (value if value['dependency'] in ids else
              {**value, 'dependency': None, 'reason': 'A etapa aguarda liberação de uma precedência.'})
        for key, value in state.get('operation_blockers', {}).items() if key in ids
    }
    for key in ('positions', 'box_positions', 'box_release_references'):
        view[key] = by_fleet(state[key])
    view['fleet_readiness'] = by_fleet(state.get('fleet_readiness', {}))
    view['reform_queue'] = {fleet:visible_entry(entry) for fleet,entry in state.get('reform_queue', {}).items() if allowed(fleet)}
    view['box_permanence'] = by_fleet(state.get('box_permanence', {}))
    view['box_activity_hours'] = by_fleet(state.get('box_activity_hours', {}))
    view['substitutions'] = [item for item in state['substitutions']
                             if allowed(item.get('replacement_fleet')) and allowed(item.get('planned_fleet'))]
    view['replan_requests'] = [item for item in state['replan_requests'] if all(allowed(fleet) for fleet in replan_fleets(item))]
    view['box_next_entries'] = {box: visible_entry(entry) for box, entry in state['box_next_entries'].items()
                                if allowed(entry.get('planned_fleet'))}
    view['box_queue'] = {box: [visible_entry(entry) for entry in queue if allowed(entry['fleet'])] for box, queue in state['box_queue'].items()}
    pressure = {}
    for box, item in state.get('box_pressure', {}).items():
        waiting = [visible_entry(entry) for entry in item['waiting'] if allowed(entry['fleet'])]
        if waiting:
            pressure[box] = dict(item, waiting=waiting, occupants=[fleet for fleet in item['occupants'] if allowed(fleet)])
    view['box_pressure'] = pressure
    view['box_admission'] = {
        box: {**item, 'used':None,'free':None,'manual_free':None,'free_slots':None,'eligible_count':None,'recommendation_count':None,
              'automatic': [visible_entry(entry) for entry in item['automatic'] if allowed(entry['fleet'])],
              'operational': [visible_entry(entry) for entry in item.get('operational',[]) if allowed(entry['fleet'])]}
        for box, item in state.get('box_admission', {}).items()
    }
    view['entry_staff'] = {key: value for key, value in state.get('entry_staff', {}).items() if key in ids}
    view['box_reserved'] = [item for item in state.get('box_reserved', []) if allowed(item['fleet'])]
    risks = []
    for risk in state['box_risks']:
        blocking = [item for item in risk.get('blocking', []) if allowed(item.get('fleet'))]
        if allowed(risk.get('planned_fleet')) and blocking:
            risks.append(dict(risk, blocking=blocking))
    view['box_risks'] = risks
    view['scope'] = dict(fleets=sorted(limits.fleets), groups=sorted(limits.groups), classes=sorted(limits.classes))
    return view
