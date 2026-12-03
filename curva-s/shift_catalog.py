"""Reusable work schedules with individual cycle start dates.

The catalogue is authoritative for linked people. Their effective ``shifts``
are materialized when configuration is explicitly saved so the scheduling
engine and existing historical snapshots keep using the same calendar format.
Reading a legacy project never creates a catalogue or changes an assignment.
"""
from copy import deepcopy
import hashlib
import json
import re
from uuid import uuid4

import standards
from work_periods import duration_minutes

KEY = 'shift_catalog'
MAX_SHIFTS = 100
IDENTIFIER = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}')


def identifier(value, *, empty=True):
    if not isinstance(value, str):
        raise ValueError('Selecione um turno cadastrado.')
    value = value.strip()
    if value or not empty:
        if not IDENTIFIER.fullmatch(value):
            raise ValueError('Identificador de turno inválido.')
    return value


def normalize_periods(raw):
    if not isinstance(raw, (str, list)) or isinstance(raw, list) and any(
            not isinstance(row, str) and not (isinstance(row, list) and len(row) == 2
                                             and all(isinstance(v, str) for v in row)) for row in raw):
        raise ValueError('Informe os períodos de trabalho do turno, um por linha.')
    periods = standards.shifts(raw)
    if not 1 <= len(periods) <= 24:
        raise ValueError('Informe de 1 a 24 períodos de trabalho por turno.')
    standards.validate_shift_periods(periods)
    return periods


def normalize_catalog(raw, previous=()):
    """Validate a complete catalogue. IDs are stable; blank new IDs are generated."""
    if not isinstance(raw, list) or len(raw) > MAX_SHIFTS:
        raise ValueError(f'Informe uma lista de até {MAX_SHIFTS} turnos.')
    result, ids, names = [], set(), set()
    previous_scales = {shift['id']: shift.get('scale') for shift in previous}
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError('Turno cadastrado inválido.')
        ident = identifier(item.get('id', '')) or 'shift_'+uuid4().hex
        name = standards.text(item.get('name'), 'o nome do turno', limit=80)
        key = standards.fold(name)
        if ident in ids:
            raise ValueError('Identificador de turno repetido.')
        if key in names:
            raise ValueError('Use um nome diferente para cada turno, inclusive os inativos.')
        active = item.get('active', True)
        if type(active) is not bool:
            raise ValueError('A situação do turno deve ser ativa ou inativa.')
        periods = normalize_periods(item.get('periods'))
        scale = standards.scale(item.get('scale', previous_scales.get(ident)))
        entry = dict(id=ident, name=name, periods=periods, active=active)
        if scale:
            entry['scale'] = scale
        result.append(entry)
        ids.add(ident)
        names.add(key)
    return result


def prepare_config(proposed, previous=None, *, importing=False):
    """Return a separate configuration with authoritative, materialized calendars.

    An omitted link is preserved for an existing linked person (older clients).
    An explicit blank link chooses the office calendar and removes the override.
    Legacy unlinked periods remain unchanged until the user chooses a catalogue
    entry. Importing a validated complete package may preserve inactive links
    that already belong to that package.
    """
    if not isinstance(proposed, dict) or previous is not None and not isinstance(previous, dict):
        raise ValueError('Configuração de turnos inválida.')
    previous = previous or {}
    result = deepcopy(proposed)
    has_catalog = KEY in result or KEY in previous
    if has_catalog:
        older_catalogue = previous.get(KEY, [])
        catalogue = normalize_catalog(result.get(KEY, older_catalogue), () if importing else older_catalogue)
        result[KEY] = catalogue
    else:
        catalogue = []
    by_id = {row['id']:row for row in catalogue}
    prior_people = {row['id']:row for row in previous.get('resources', {}).get('people', [])}
    resources = result.get('resources')
    if not isinstance(resources, dict) or not isinstance(resources.get('people', []), list):
        raise ValueError('Confira os executantes vinculados aos turnos.')
    for person in resources.get('people', []):
        if not isinstance(person, dict):
            raise ValueError('Executante inválido no cadastro de turnos.')
        prior = prior_people.get(person.get('id'), {})
        if 'shift_id' not in person:
            if not importing and prior.get('shift_id'):
                person['shift_id'] = prior['shift_id']
            else:
                continue
        ident = identifier(person['shift_id'])
        if not ident:
            person.pop('shift_id', None)
            person.pop('shifts', None)
            continue
        shift = by_id.get(ident)
        if shift is None:
            raise ValueError('Turno não encontrado ou ainda vinculado a executantes. '
                             'Transfira os vínculos antes de excluir o turno.')
        if not shift['active'] and not importing and prior.get('shift_id') != ident:
            raise ValueError('O turno está inativo. Selecione um turno ativo para novos vínculos.')
        person['shift_id'] = ident
        # Execution and snapshots use the materialized schedule.
        person['shifts'] = deepcopy(shift['periods'])
        if shift.get('scale'):
            cycle_start = standards.day(person.get('cycle_start', prior.get('cycle_start')), 'o primeiro dia de trabalho do ciclo')
            if not cycle_start:
                raise ValueError('Informe o início do ciclo do executante '+str(person.get('id') or '')+' para vincular o turno '+shift['name']+'.')
            person.update(scale=shift['scale'], cycle_start=cycle_start)
    return result


def resources_changed(previous, proposed):
    """Compare resource registrations while ignoring only ``person.shift_id``.

    Call after ``prepare_config`` materializes the catalogue's effective periods.
    Linking an identical legacy jornada then changes only catalogue metadata and
    must not reopen reservation review or flag future bookings. All other fields,
    including materialized ``shifts``, retain the existing exact comparison; this
    does not normalize calendars, discard other metadata, or mutate either input.
    """
    def comparable(resources):
        return {**resources, 'people': [
            {key: value for key, value in person.items() if key != 'shift_id'}
            for person in resources['people']]}
    return comparable(previous) != comparable(proposed)


def assignment_summary(config):
    """Administration-only view. No mutation and no automatic normalization."""
    people = config.get('resources', {}).get('people', [])
    result = []
    for shift in config.get(KEY, []):
        linked = [person['id'] for person in people if person.get('shift_id') == shift['id']]
        minutes = sum(duration_minutes(a, b) for a, b in shift['periods'])
        result.append({**deepcopy(shift), 'people':linked, 'assigned':len(linked), 'hours':round(minutes/60, 4)})
    return result


def legacy_groups(config):
    """Propose exact-period groups for an explicit conversion; never persist them."""
    grouped = {}
    for person in config.get('resources', {}).get('people', []):
        if person.get('shift_id') or not person.get('shifts'):
            continue
        periods = normalize_periods(person['shifts'])
        encoded = json.dumps(periods, separators=(',', ':'))
        key = hashlib.sha256(encoded.encode()).hexdigest()[:20]
        group = grouped.setdefault(key, dict(key=key, periods=periods, people=[], names=[]))
        group['people'].append(person['id'])
        group['names'].append(person.get('name') or person['id'])
    return list(grouped.values())
