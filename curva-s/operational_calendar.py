"""Calendários de serviço e de permanência com referências históricas explícitas.

A jornada comum da equipe mede o serviço. O calendário da oficina mede a
permanência; o tempo corrido também é exposto, sem convertê-lo em horas produtivas.
"""
from copy import deepcopy
from datetime import datetime
import motor
from freshness import working_hours
from work_periods import duration_minutes


def execution_snapshot(config, people, stamp, *, source='session_snapshot'):
    """Freeze the inputs needed for individual HH without copying the full catalogue."""
    chosen = set(people or [])
    resources = config['resources']
    return dict(version=1, captured_at=stamp, source=source,
                calendar=deepcopy(config['calendar']), resources=dict(
                    people=[{key:deepcopy(p[key]) for key in ('id','shifts','scale','cycle_start') if key in p}
                            for p in resources.get('people', []) if p['id'] in chosen],
                    absences=[{key:a[key] for key in ('person','start','end')}
                              for a in resources.get('absences', []) if a.get('person') in chosen]))


def execution_calendar_changed(before, after):
    """Only calendar inputs split sessions; unrelated catalogue edits do not."""
    def relevant(config):
        resources = config.get('resources') or {}
        calendar = config.get('calendar')
        if calendar and calendar.get('open_24h') is False:
            calendar = {key:value for key,value in calendar.items() if key!='open_24h'}
        return dict(calendar=calendar,
                    people=sorted((dict(id=p['id'], shifts=p.get('shifts'), scale=p.get('scale'),
                                        cycle_start=p.get('cycle_start')) for p in resources.get('people', [])),
                                  key=lambda p: p['id']),
                    absences=sorted(({key:a[key] for key in ('person','start','end')}
                                     for a in resources.get('absences', [])),
                                    key=lambda a:(a['person'],a['start'],a['end'])))
    return relevant(before) != relevant(after)


def local(value):
    from box_release import OFFICE_TZ
    moment = datetime.fromisoformat(value) if isinstance(value, str) else value
    return moment.astimezone(OFFICE_TZ).replace(tzinfo=None) if moment.tzinfo else moment


def resources_for(stage, config):
    resources = deepcopy(config['resources'])
    resources.update(deepcopy(stage.get('resource_snapshot') or {}))
    return resources


def service_calendar(stage, config):
    if stage.get('calendar_basis') == 'crew-v1':
        return deepcopy(stage['calendar'])
    # Registros antigos guardavam o calendário geral, mas a jornada individual
    # estava no snapshot de recursos. Reconstrua-a sem regravar o histórico.
    historical = {**config, 'calendar': stage.get('calendar') or config['calendar'],
                  'resources': resources_for(stage, config)}
    return motor.crew_calendar(historical, stage.get('people', []))


def capture(stage, config, stamp):
    people = list(stage.get('people', []))
    chosen = set(people)
    resources = config['resources']
    teams = {p['team'] for p in resources['people'] if p['id'] in chosen}
    snapshot = {
        'people': [deepcopy(p) for p in resources['people'] if p['id'] in chosen],
        'teams': [deepcopy(t) for t in resources['teams'] if t['id'] in teams],
        'boxes': [deepcopy(b) for b in resources['boxes'] if b['id'] == stage.get('box')],
        'absences': [deepcopy(a) for a in resources.get('absences', []) if a.get('person') in chosen],
    }
    calendar = motor.crew_calendar(config, people)
    history = stage.setdefault('work_calendar_history', [])
    if not history and stage.get('actual_start') and stage['actual_start'] < stamp:
        original_people = [p['id'] for p in (stage.get('resource_snapshot') or {}).get('people', [])] or people
        original_stage = {**stage, 'people':original_people}
        history.append(dict(start=stage['actual_start'], end=stamp,
                            calendar=service_calendar(original_stage, config),
                            people=original_people, resources=resources_for(stage, config)))
    if history and not history[-1].get('end'):
        previous = history[-1]
        if previous['calendar'] == calendar and previous['people'] == people and previous['resources'] == snapshot:
            return
        previous['end'] = stamp
    history.append(dict(start=stamp, calendar=deepcopy(calendar), people=people, resources=snapshot))
    stage.setdefault('physical_calendar', deepcopy(config['calendar']))
    stage.update(calendar=deepcopy(calendar), calendar_basis='crew-v1', resource_snapshot=snapshot)


def crew_hours(start, end, calendar, resources, people):
    first, last = local(start), local(end)
    if last <= first:
        return 0.0
    civil_crew = bool(calendar.get('crew_windows'))
    cycles = motor.work_cycles(resources.get('people', [])) if not civil_crew else {}
    away = motor.absence_periods(resources.get('absences', [])) if not civil_crew else {}
    hours = 0.0
    for day in motor.dates(first.date(), last.date()):
        if not civil_crew and not all(motor.person_works(p, str(day), cycles, away) for p in people):
            continue
        intervals=motor.window_datetimes(day,motor.calendar_day_windows(calendar,day))
        hours += sum(max(0, (min(last,end)-max(first,start)).total_seconds()) for start,end in intervals) / 3600
    return hours


def elapsed_service_hours(stage, config, end):
    if not stage.get('actual_start'):
        return None
    first, last = local(stage['actual_start']), local(end)
    events = stage.get('work_calendar_history') or [dict(
        start=stage['actual_start'], calendar=service_calendar(stage, config),
        people=stage.get('people', []), resources=resources_for(stage, config))]
    return sum(crew_hours(max(first, local(e['start'])),
                          min(last, local(e['end'])) if e.get('end') else last,
                          e['calendar'], e['resources'], e['people']) for e in events)


def metrics(stage, config, observed):
    service = service_calendar(stage, config)
    physical = stage.get('physical_calendar') or (
        config['calendar'] if stage.get('calendar_basis') == 'crew-v1' else stage.get('calendar') or config['calendar'])
    day_hours = (24 if service.get('open_24h') and not service.get('crew_windows') else
                 sum(duration_minutes(a,b) for a,b in service['shifts']) / 60)
    physical_day = 24 if physical.get('open_24h') else sum(duration_minutes(a,b) for a,b in physical['shifts']) / 60
    planned_hours = (sum(w['minutes'] for w in stage['planned_slots']) / 60 if 'planned_slots' in stage
                     else working_hours(local(stage['start']), local(stage['end']), service, lookback_days=None))
    result = dict(planned_working_hours=round(planned_hours, 6),
                  planned_days=round(planned_hours/(stage.get('planned_day_hours') or day_hours), 6) if day_hours else None,
                  service_calendar_source='snapshot' if stage.get('resource_snapshot') else 'current_catalog')
    if not stage.get('actual_start') and not stage.get('physical_start'):
        return result
    end = stage.get('actual_end') or observed
    actual = elapsed_service_hours(stage, config, end) if stage.get('actual_start') else 0
    result.update(actual_working_hours=round(actual, 6),
                  actual_days=round(actual/day_hours, 6) if day_hours else None)
    first = local(stage.get('physical_start') or stage['actual_start'])
    last = local(stage.get('physical_end') or (observed if stage['status']=='Em andamento' or stage.get('exit_pending') or stage.get('entry_confirmed_at') else end))
    physical_hours = working_hours(first, last, physical, lookback_days=None)
    physical_planned = working_hours(local(stage.get('physical_planned_start') or stage['start']), local(stage['end']), physical, lookback_days=None)
    result.update(physical_working_hours=round(physical_hours, 6),
                  physical_elapsed_hours=round(max(0, (last-first).total_seconds()/3600), 6),
                  physical_planned_days=round(physical_planned/physical_day, 6) if physical_day else None,
                  physical_days=round(physical_hours/physical_day, 6) if physical_day else None)
    return result
