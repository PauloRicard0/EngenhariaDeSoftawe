"""Scoped analytical reads, separated from HTTP transport and workshop writes.

Inputs are the authenticated account, an explicit cutoff/observation and the
store. These functions return public data only, perform no writes, and never
publish private reconciliation tokens or another account's source inventory.
"""
import json

from catalog_validation import known_fleets
import costs
import reliability
import reliability_sources
import routine_maintenance as routine
import scope


def _financial_context(db, store, user):
    config, _ = store.config(db)
    tasks = store.tasks(db, include_archived=True)
    base, _ = store.baselines(db)
    rows = base['plan']['rows'] if base else []
    limits = scope.limits_for(user, config, tasks, rows) if scope.restricted(user) else None
    common = dict(fleets=known_fleets(config, tasks, rows), tasks=tasks, plan_rows=rows,
                  allowed=limits.allows if limits else None, everyone=limits is None,
                  physical_id=base['id'] if base else None)
    return config, common


def financial_report(store, user, cut):
    with store.db() as db:
        _, context = _financial_context(db, store, user)
        result = costs.build(db, today=cut, **context)
        # The panel needs public totals, not the private reconciliation trail or write tokens.
        result['source_summary']['records'] = [
            {key: row[key] for key in ('fleet', 'day', 'cents', 'disposition')}
            for row in result['source_summary']['records']]
        if user['role'] == 'administrador' and 'finance' in json.loads(user['permissions']):
            result['routine_costs'] = routine.cost_totals(db, context['allowed'])
    return result


def cost_order_reviews(db, store, user, cut):
    config, context = _financial_context(db, store, user)
    report = costs.build(db, today=cut, **context, review_equipment=config.get('equipment', []),
                         review_identity=store.identity(db))
    return report['order_review']


def reliability_report(store, user, payload, observed):
    may_configure = 'config' in json.loads(user['permissions']) and user['role'] != 'tv'
    if payload.get('maintenance') is True and not may_configure:
        raise PermissionError('A conferência das fontes de confiabilidade exige permissão de cadastros.')
    review = 'criteria_preview' in payload
    lookup = 'criteria_orders' in payload
    if (review or lookup) and (not may_configure or scope.restricted(user)):
        raise PermissionError('A revisão dos critérios exige permissão de cadastros e escopo completo.')
    if lookup:
        term = payload['criteria_orders']
        if not isinstance(term, str) or not 1 <= len(term.strip()) <= 80:
            raise ValueError('Informe o número da O.S. ou o código da frota.')
        term = term.strip()
        with store.db() as db:
            return {'orders': [dict(row) for row in db.execute(
                '''SELECT os,equipment FROM work_order
                   WHERE instr(lower(os),lower(?))>0 OR instr(lower(equipment),lower(?))>0
                   ORDER BY (os=?) DESC,os LIMIT 30''', (term, term, term))]}
    # Source rows, population and settings share the account's scope before any calculation.
    with store.db() as db:
        config, _ = store.config(db)
        base, _ = store.baselines(db)
        tasks = store.tasks(db, include_archived=True)
        limits = scope.limits_for(user, config, tasks,
                                  (base or {}).get('plan', {}).get('rows', []))
        options = reliability.settings(db)
        proposed = reliability.validate_settings(db, options, payload['criteria_preview']) if review else None
        rows = reliability.orders(db)
        batches = reliability.batches(db) if limits is None else []
        source_info = reliability_sources.context(db,tasks,rows,limits.allows if limits else lambda fleet: True,observed,
                                                  query=payload.get('reconciliation', payload.get('reconciliation_view')))
        if 'reconciliation' in payload:
            return {'source_info': source_info}
    if limits:
        rows = [row for row in rows if limits.allows(row['equipment'])]
        config = {**config, 'equipment': [row for row in config.get('equipment', [])
                                          if limits.allows(str(row.get('fleet')))]}
        motives = {reliability.fold(row.get('motive') or '').strip().upper() for row in rows}
        source_orders = {row['os'] for row in rows}
        groups = {row.get('group') or 'Sem grupo' for row in config['equipment']}
        options = {**options,
                   'motive_categories': {name: kind for name, kind in options.get('motive_categories', {}).items()
                                         if reliability.fold(name).strip().upper() in motives},
                   'failure_events': {order:event for order,event in options.get('failure_events',{}).items()
                                      if order in source_orders},
                   'coverage_fleets':[fleet for fleet in options.get('coverage_fleets',[]) if limits.allows(fleet)],
                   'group_targets':[target for target in options.get('group_targets',[])
                                    if target['group'] in groups],
                   'fleet_periods': '\n'.join(line for line in options.get('fleet_periods', '').splitlines()
                                             if limits.allows(line.split(';', 1)[0].strip()))}
    may_administer = limits is None and may_configure
    context = dict(settings=options, batches=batches, total=len(rows),
                   administration=dict(can_import=may_administer,can_edit_criteria=may_administer,
                                       can_clear=may_administer and user['role']=='administrador',
                                       reason='A importação e os critérios afetam toda a fonte. Exigem permissão de cadastros e escopo completo.'),
                   source_info=source_info,
                   coverage_candidates=sorted(str(row['fleet']) for row in config.get('equipment',[])
                                              if row.get('fleet') and not row.get('archived')),
                   motives=reliability.motive_summary(rows, options),
                   categories=[[key, reliability.labels(options)[key]] for key in reliability.CATEGORIES])
    if may_administer:
        context['criteria_groups'] = sorted(
            {row.get('group') or 'Sem grupo' for row in config.get('equipment', []) if row.get('fleet')} |
            {target['group'] for target in options['group_targets']})
        context['criteria_fleets'] = sorted(str(row['fleet']) for row in config.get('equipment', [])
                                            if row.get('fleet'))
    if payload.get('maintenance') is True and not review:
        return context
    filters = payload.get('filters') or {}
    if not isinstance(filters, dict) or any(
            (not isinstance(value, list) or len(value) > 500 or
             any(not isinstance(group, str) or len(group) > 120 for group in value))
            if key == 'exclude_groups' else (not isinstance(value, str) or len(value) > 120)
            for key, value in filters.items()):
        raise ValueError('Filtros inválidos.')
    start, end = reliability.period(payload, observed)
    meta = {str(row['fleet']): dict(group=row.get('group', ''), **{'class': row.get('class', '')},
                                   archived=row.get('archived', False))
            for row in config.get('equipment', []) if row.get('fleet')}
    if review:
        def summary(settings):
            report = reliability.compute(rows, settings, observed, start=start, end=end, equipment_meta=meta,
                                         filters={key: value for key, value in filters.items() if value})
            return {key: report[key] for key in ('availability','target','mttr','failures','equipment','registered')}
        return dict(before=summary(options), after=summary(proposed))
    result = reliability.compute(rows, options, observed, start=start, end=end, equipment_meta=meta,
                                 filters={key: value for key, value in filters.items() if value}) \
        if rows or options.get('coverage_start') else None
    return dict(**context, report=result, filters=reliability.options_for(rows, meta, options))
