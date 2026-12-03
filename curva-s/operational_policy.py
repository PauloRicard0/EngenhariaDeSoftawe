"""Live workshop policy. Defaults are compatible with existing settings; no schema migration."""
DEFAULTS = dict(first_entry=True, combined_entry=True, reservation_minutes=30)


def policy(config):
    return {**DEFAULTS, **config.get('operational_policy', {})}


def validate(raw):
    if not isinstance(raw, dict) or set(raw) != set(DEFAULTS):
        raise ValueError('Política operacional inválida.')
    if any(type(raw[k]) is not bool for k in ('first_entry', 'combined_entry')) or type(raw['reservation_minutes']) is not int or not 5 <= raw['reservation_minutes'] <= 240:
        raise ValueError('Validade da reserva: 5 a 240 minutos. Confira as opções.')
    return dict(raw)


def capacity_reason(resources, crew, classification, occupied, classes):
    """Count actual and held people once, by team and by known activity class."""
    from motor import team_class_capacity
    people = {p['id']: p for p in resources['people']}
    teams = {t['id']: t for t in resources['teams']}
    crew = set(crew)
    if not crew <= people.keys():
        return 'Executante sem cadastro ativo'
    for ident in {people[p]['team'] for p in crew}:
        team = teams.get(ident)
        if not team:
            return 'Equipe sem cadastro ativo'
        members = {p for p in crew | set(occupied) if p in people and people[p]['team'] == ident}
        if len(members) > team['capacity']:
            return 'Capacidade simultânea da equipe atingida: '+ident
        same = {p for p in members if p in crew or classes.get(p) == classification}
        if classification and len(same) > team_class_capacity(team, classification):
            return 'Limite simultâneo da equipe para a classe atingido: '+ident
    return ''


PRIORITY_LABELS = (
    'Emergências operacionais', 'Continuidade das atividades iniciadas',
    'Prioridade operacional justificada', 'Prioridade dos grupos de equipamentos', 'Compromissos da programação semanal',
    'Atendimento do grupo principal', 'Maior tempo de espera', 'Atendimento de apoio',
)


def priority_prefix(entry):
    """Lexicographic, not additive: a lower criterion cannot outweigh a higher one."""
    return (not bool(entry.get('emergency')), not bool(entry.get('continuity')),
            -int(entry.get('priority') or 0), -int(entry.get('group_priority') or 0), not bool(entry.get('weekly_commitment')))


def priority_key(entry, crew_ranks=()):
    from box_release import office_datetime
    from motor import fleet_order
    ranks = tuple(crew_ranks)
    principal = bool(ranks) and all(r == 0 for r in ranks)
    support = any(r == 2 for r in ranks)
    since = entry.get('released_at') or entry.get('planned_start') or '9999-12-31T00:00'
    return (*priority_prefix(entry), not principal, office_datetime(since), support,
            -int(entry.get('priority') or 0), fleet_order(entry['fleet']), entry['fleet'],
            entry.get('planned_id') or entry.get('activity') or '')


def available_people(config, local, resources=None):
    """Live roster, based on individual shift/absence/cycle and workshop calendar."""
    from motor import staffing_resources, work_cycles, absence_periods, person_day_windows
    resources = resources if resources is not None else staffing_resources(config['resources'])
    cal = config['calendar']
    cycles = work_cycles(resources['people'])
    away = absence_periods(resources.get('absences', []))
    at = local.hour * 60 + local.minute
    return {person['id'] for person in resources['people']
            if any(first <= at < last for first, last in person_day_windows(local.date(), cal, person, cycles, away))}


def require_interval_capacity(resources, proposed, existing, classes, classification):
    """Intervals are half open. Only changes during the proposed team's work matter."""
    from operational_errors import TeamCapacity
    proposed=[seg for seg in proposed if seg[4]]
    if not proposed:
        return
    start=min(seg[0] for seg in proposed)
    end=max(seg[1] for seg in proposed)
    existing=[seg for seg in existing if seg[4] and seg[0]<end and start<seg[1]]
    points=sorted({bound for seg in [*proposed,*existing] for bound in seg[:2] if start<=bound<end})
    for at in points:
        crew={p for a,b,_,_,members in proposed if a<=at<b for p in members}
        if not crew:
            continue
        occupied={p:classes.get(fleet) for a,b,fleet,_,members in existing if a<=at<b for p in members}
        reason=capacity_reason(resources,crew,classification,occupied,occupied)
        if reason:
            raise TeamCapacity(reason)
