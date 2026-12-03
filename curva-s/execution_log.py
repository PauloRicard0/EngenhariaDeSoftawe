"""Versioned operational events stored with the activity; baseline is untouched.
Events are prospective, recorded at the server clock. Legacy hours remain separate.
"""
from copy import deepcopy
import json
from freshness import office_naive, working_hours
from motor import STATES, work_cycles, absence_periods
from activity_hours import calendar_source, session_execution_hours
from operational_calendar import execution_snapshot


def stamp(value):
    return office_naive(value).isoformat(timespec='seconds')


def _freeze_legacy(record, config, moment):
    """Keep a legacy estimate stable, explicitly identifying the cutover assumption."""
    if not config:
        return
    if record.get('actual_start') and not record.get('legacy_calendar_snapshot') and not record.get('work_calendar_history') and not record.get('resource_snapshot'):
        chosen = set(record.get('people') or [])
        chosen.update(s['person'] for s in record.get('executor_sessions', []))
        record['legacy_calendar_snapshot'] = execution_snapshot(config, chosen, moment, source='legacy_catalog_at_cutover')
    for event in record.get('executor_sessions', []):
        if not event.get('calendar_snapshot') and not record.get('work_calendar_history') and not record.get('resource_snapshot'):
            event['calendar_snapshot'] = execution_snapshot(config, [event['person']], moment, source='legacy_catalog_at_cutover')
    for event in record.get('impediment_events', []):
        event.setdefault('calendar_snapshot', dict(calendar=deepcopy(config['calendar']), captured_at=moment,
                                                   source='legacy_catalog_at_cutover'))


def roll_calendar_records(db, before, after, clock, actor):
    """Atomic calendar boundary; existing session history never uses later shifts.

    The caller already owns the settings transaction. Version increments protect
    any open editor; the original execution stamp is deliberately preserved.
    """
    moment = stamp(clock)
    rows = list(db.execute('SELECT id,version,data FROM actual'))
    for row in rows:
        original = json.loads(row[2]); record = deepcopy(original)
        if not record.get('actual_start') and not record.get('executor_sessions') and not record.get('impediment_events'):
            continue
        _freeze_legacy(record, before, moment)
        sessions = record.get('executor_sessions', [])
        active = record.get('status') == STATES[1] and not record.get('paused') and not (
            record.get('block') and record.get('block_scope', 'total') == 'total')
        opened = []
        for event in sessions:
            if event.get('end'):
                continue
            boundary = max(event['start'], moment)
            event.update(end=boundary, closed_by=actor, calendar_boundary=True)
            if active:
                opened.append(dict(person=event['person'], start=boundary, end=None, opened_by=actor,
                                   calendar_boundary=True,
                                   calendar_snapshot=execution_snapshot(after, [event['person']], boundary)))
        sessions.extend(opened)
        events = record.get('impediment_events', [])
        opened = []
        for event in events:
            if event.get('end'):
                continue
            boundary = max(event['start'], moment)
            continuation = {k:deepcopy(v) for k,v in event.items() if k not in ('end','closed_by','calendar_snapshot')}
            event.update(end=boundary, closed_by=actor, calendar_boundary=True)
            continuation.update(start=boundary, end=None, opened_by=actor, calendar_boundary=True,
                                calendar_snapshot=dict(calendar=deepcopy(after['calendar']), captured_at=boundary,
                                                       source='session_snapshot'))
            if record.get('block') and record.get('status') != STATES[2]:
                opened.append(continuation)
        events.extend(opened)
        if record != original:
            record.update(calendar_updated_at=moment, calendar_updated_by=actor)
            db.execute('UPDATE actual SET version=?,data=? WHERE id=?',
                       (row[1]+1, json.dumps(record, ensure_ascii=False, allow_nan=False), row[0]))


def update(record, previous, payload, clock, actor, planned=(), *, config=None):
    previous = deepcopy(previous or {})
    moment = stamp(clock)
    _freeze_legacy(previous, config, moment)
    for field in ('legacy_calendar_snapshot','work_calendar_history','resource_snapshot','calendar_updated_at','calendar_updated_by'):
        if field in previous:
            record[field] = deepcopy(previous[field])
    events = [dict(e) for e in previous.get('impediment_events', [])]
    sessions = [dict(e) for e in previous.get('executor_sessions', [])]
    old_block = previous.get('block', '')
    scope = payload.get('block_scope') or previous.get('block_scope') or 'total'
    if scope not in ('total', 'partial'):
        raise ValueError('Selecione parada total ou parcial.')
    # Closing a stage closes any open stop, without retaining an active alert.
    if record['status'] == STATES[2]:
        record.update(block='', block_kind='', block_note='', impediment_code='', impediment_label='', impediment_note='')
    current = record.get('block', '')
    open_event = next((e for e in reversed(events) if not e.get('end')), None)
    same_cause = bool(open_event) and (open_event['code'] == record['impediment_code']
        if open_event.get('code') and record.get('impediment_code') else open_event['reason'] == record.get('block_kind'))
    if open_event and (not current or not same_cause or open_event.get('note','') != record.get('block_note','') or open_event['scope'] != scope):
        open_event.update(end=moment, closed_by=actor)
        open_event = None
    if old_block and not current and not events:
        events.append(dict(reason=previous.get('block_kind') or old_block, code=previous.get('impediment_code',''),
                           label=previous.get('impediment_label') or previous.get('block_kind') or old_block,
                           note=previous.get('block_note',''), scope=previous.get('block_scope','total'), start=moment,end=moment,closed_by=actor,legacy_start_unknown=True))
    if current and not open_event:
        events.append(dict(reason=record.get('block_kind') or current, code=record.get('impediment_code',''),
                           label=record.get('impediment_label') or record.get('block_kind') or current,
                           note=record.get('block_note',''), scope=scope,
                           start=moment, end=None, opened_by=actor, legacy_start_unknown=bool(old_block and not previous.get('impediment_events'))))
        if config:
            events[-1]['calendar_snapshot'] = dict(calendar=deepcopy(config['calendar']), captured_at=moment,
                                                   source='session_snapshot')
    record.update(impediment_events=events, block_scope=scope)
    # Explicit selection is authoritative; legacy quick-start can use the approved roster,
    # but is flagged as unconfirmed until the editor confirms it.
    explicit = 'people' in payload
    roster = list(dict.fromkeys(record.get('people', planned)))
    confirmed = explicit or previous.get('roster_confirmed', False)
    record['roster_confirmed'] = bool(confirmed)
    active = record['status'] == STATES[1] and not record.get('paused') and not (current and scope=='total')
    start = record.get('actual_start')
    active = active and bool(start and len(start)>10 and office_naive(start)<=office_naive(clock))
    wanted = set(roster if active and confirmed else [])
    for event in sessions:
        if not event.get('end') and event['person'] not in wanted:
            # A real finish can be earlier than the save time; never create a negative interval.
            end = moment
            if record['status']==STATES[2] and len(record.get('actual_end',''))>10:
                end = min(moment, stamp(record['actual_end']))
            event.update(end=max(event['start'],end), closed_by=actor)
    opened = {e['person'] for e in sessions if not e.get('end')}
    for person in sorted(wanted-opened):
        sessions.append(dict(person=person,start=moment,end=None,opened_by=actor))
        if config:
            sessions[-1]['calendar_snapshot'] = execution_snapshot(config, [person], moment)
    record['executor_sessions'] = sessions
    # Completeness is conservative: no retrospective roster or shift is inferred.
    if not previous.get('actual_start') and not previous.get('executor_sessions'):
        complete = bool(record['status']==STATES[1] and confirmed and roster and start and len(start)>10 and
                        stamp(start)[:16]==moment[:16])
    else:
        complete = bool(previous.get('tracking_complete'))
    if active and (not confirmed or not roster):
        complete=False
    if previous.get('actual_start') and previous.get('actual_start')!=start:
        complete=False
    record['tracking_complete']=complete
    return record


def execution_context(config):
    resources=config['resources']
    return dict(cycles=work_cycles(resources.get('people',[])),
                away=absence_periods(resources.get('absences',[])),
                people={p['id'] for p in resources.get('people',[])})


def summarize(record, config, observed, *, context=None):
    from execution_fields import impediment_catalog
    events=[]; full={}; partial={}; full_codes={}; partial_codes={}
    catalogue={c['code']:c['label'] for c in impediment_catalog(config)}; labels={}
    calendar=config['calendar']; resources=config['resources']
    context=execution_context(config) if context is None else context
    for e in record.get('impediment_events', []):
        begin=office_naive(e['start']); end=min(observed,office_naive(e['end'])) if e.get('end') else observed
        # Stop duration is workshop useful time, not person-hours.
        captured = e.get('calendar_snapshot') or {}
        h=round(working_hours(begin,end,captured.get('calendar') or calendar,lookback_days=None),6)
        events.append({**e,'hours':h,'calendar_source':captured.get('source','current_catalog_legacy')})
        target=partial if e['scope']=='partial' else full
        code=e.get('code') or 'legacy:'+e['reason']
        label=catalogue.get(code) or e.get('label') or e['reason']
        labels.setdefault(code,label)
        target[label]=target.get(label,0)+h
        coded=partial_codes if e['scope']=='partial' else full_codes
        coded[code]=coded.get(code,0)+h
    sessions=[]; hh=0; valid=True; sources=set()
    for e in record.get('executor_sessions', []):
        h=session_execution_hours(e,calendar,resources,observed,record=record)
        if h is None: valid=False
        else: hh+=h
        source=calendar_source(e) if e.get('calendar_snapshot') or e.get('resource_snapshot') else calendar_source(record)
        sources.add(source)
        sessions.append({**e,'hours':h,'calendar_source':source})
    calendar_complete=bool(sessions and not sources.intersection({'current_catalog_legacy','legacy_catalog_at_cutover'}))
    return dict(impediment_history=events, loss_by_reason=full, partial_loss_by_reason=partial,
                loss_by_code=full_codes, partial_loss_by_code=partial_codes, cause_labels=labels,
                executor_history=sessions, tracked_hh=round(hh,6) if sessions and valid else None,
                tracking_complete=bool(record.get('tracking_complete') and valid),
                calendar_history_complete=calendar_complete,
                tracked_hh_basis='captured_calendar' if calendar_complete else 'legacy_estimate',
                tracked_hh_sources=sorted(sources),
                tracked_hh_note=('HH calculado pelos turnos individuais e calendários registrados em cada sessão.' if calendar_complete else
                                 'Estimativa: há intervalo antigo sem calendário histórico comprovado. O contexto disponível é identificado por sessão.'))
