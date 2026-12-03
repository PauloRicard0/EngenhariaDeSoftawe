"""Scoped views used by scheduled editions and the administrator's preview."""
import json
from datetime import timedelta

import pdf_report
import report

TITLES = {'shift':'Programação do turno', 'changes':'Alteração da programação',
          'reliability':'Confiabilidade da frota', 'costs':'Custos da reforma',
          'company':'Síntese gerencial da unidade'}


def packet(store, kind, groups, observed, link='', event=None):
    import cost_center
    import costs
    import live_agenda
    import operational_agenda as agenda
    import routine_maintenance as routine
    from catalog_validation import known_fleets
    import reliability
    observed = observed or report.office_now()
    local = observed.replace(tzinfo=report.OFFICE_TZ) if observed.tzinfo is None else observed.astimezone(report.OFFICE_TZ)
    day = local.date().isoformat()
    lines = [TITLES[kind], 'Emissão: '+local.strftime('%d/%m/%Y %H:%M'),
             'Abrangência: '+(', '.join(groups) if groups else 'Corporativa autorizada')]
    with store.db() as db:
        config, _ = store.config(db)
        meta = {r['fleet']:r for r in config['equipment'] if not groups or r.get('group') in groups}
        def visible(fleet):
            return not groups or fleet in meta
        if kind == 'changes':
            change = db.execute('SELECT * FROM pcm_date_change WHERE id=?',(event,)).fetchone() if event else None
            if not event:
                change = next((r for r in db.execute('SELECT * FROM pcm_date_change ORDER BY id DESC')
                               if visible(r['fleet'])), None)
            if not change or not visible(change['fleet']):
                return None, None
            info = json.loads(change['detail'])
            lines += [f"Frota {change['fleet']} · etapa {change['activity']} · {change['actor']}"]
            for field, dates in info['dates'].items():
                lines.append(('Início' if field=='actual_start' else 'Fim')+' real: '+dates[0]+' → '+(dates[1] or 'removido'))
            for row in info['reservations']:
                window=row['after'] or row['before']
                if visible(window[0]):
                    def describe(w):
                        return f'{w[1]} a {w[2]} · {w[3]}' if w else 'sem reserva'
                    lines.append(f"{row['id']} · {describe(row['before'])} → {describe(row['after'])}")
            lines.append(info['issue'] or 'Cronograma atualizado.')
        if kind == 'shift':
            effective = live_agenda.project(store, db, config, local)
            base, _ = store.baselines(db)
            plan = agenda.operation_plan(effective, (base or {}).get('plan')) or {}
            windows = []
            for r in plan.get('rows', []):
                if visible(r['fleet']):
                    for w in r.get('slots', []):
                        if w['start'][:10] == day:
                            windows.append((w['start'],w['end'],r['fleet'],r.get('activity') or r['id'],r['box'],r['people']))
            for order in routine.effective_orders(db,effective,local):
                if visible(order['fleet']):
                    for s in order['stages']:
                        if s.get('status') in ('Cancelada','Encerrada') or s.get('dependency_hold') or s.get('operational_hold'):
                            continue
                        for w in s.get('operational_slots', s.get('planned_slots') or [s]):
                            if w['start'][:10] == day:
                                windows.append((w['start'],w['end'],order['fleet'],s['name'],s['box'],s['people']))
            people = {p['id']:p.get('name') or p['id'] for p in config['resources']['people']}
            lines += [f'{a} a {b} · {f} · {label} · {box} · '+', '.join(people.get(p,p) for p in crew)
                      for a,b,f,label,box,crew in sorted(windows)]
            if not windows: lines.append('Sem reservas neste dia e escopo.')
        if kind in ('reliability','company'):
            rows = [r for r in reliability.orders(db) if visible(r['equipment'])]
            end = local.replace(tzinfo=None)
            start = end - timedelta(days=7 if kind=='reliability' else 30)
            result = reliability.compute(rows,reliability.settings(db),end,start=start,end=end,equipment_meta=meta) if rows else None
            lines.append('Confiabilidade · '+start.strftime('%d/%m')+' a '+end.strftime('%d/%m'))
            if result:
                for label, key, unit in [('Disponibilidade','availability','%'),('MTBF','mtbf','h'),('MTTR','mttr','h'),('Equipamentos','equipment','')]:
                    value=result[key]
                    lines.append(label+': '+(report.pt(value) + ' '+unit if value is not None else 'sem base'))
                if kind == 'reliability':
                    lines.append('Top 10 menores disponibilidades')
                    ranked = [item for item in result['worst'] if item['availability'] is not None][:10]
                    for pos, item in enumerate(ranked, 1):
                        lines.append(f"{pos}. {item['equipment']} · {report.pt(item['availability'])}%")
            else: lines.append('Sem O.S. importadas no escopo.')
        if kind in ('costs','company'):
            base, _ = store.baselines(db)
            tasks = store.tasks(db,include_archived=True)
            rows = (base or {}).get('plan',{}).get('rows',[])
            data = costs.build(db,fleets=known_fleets(config,tasks,rows),tasks=tasks,plan_rows=rows,
                               today=local.date(),allowed=visible,everyone=not groups,physical_id=base['id'] if base else None)
            active={item['fleet'] for item in config['equipment'] if not item.get('archived')}
            active.update(task['fleet'] for task in store.tasks(db))
            totals=costs.comparison_at_cut(data,(fleet for fleet in active if visible(fleet)))
            money=lambda amount: 'indisponível' if amount is None else 'R$ '+report.pt(amount,2)
            reference=data['financial_baseline']
            ref_label=f'Versão {reference["id"]}' if reference and totals['budget'] is not None else 'Sem referência aprovada neste escopo'
            lines += ['Custos apropriados da reforma · corte '+report.br_date(data['today']),
                      ref_label,
                      'Orçamento aprovado integral: '+money(totals['budget']),
                      'Planejado até o corte · escopo orçado: '+money(totals['planned']),
                      'Realizado datado · escopo orçado: '+money(totals['comparable']),
                      'Desvio até o corte · escopo orçado: '+money(totals['deviation']),
                      'Realizado total datado: '+money(totals['real']),
                      'Realizado datado sem referência aprovada: '+money(totals['unplanned']),
                      'Realizado vinculado sem data · fora das curvas: '+money(totals['undated']),
                      f'A conciliar · fora do realizado: {money(totals["pending"])} ({totals["pending_count"]} lançamento(s))']
            if kind=='costs' and not groups:
                centers={c['code']:c['name'] for c in cost_center.centers(db)}
                for row in data['unmatched']:
                    if row['code'] in centers:
                        lines.append(f"Centro {row['code']} · {centers[row['code']]} · R$ "+report.pt(row['total'],2))
                if not any(row['code'] in centers for row in data['unmatched']):
                    lines.append('Sem lançamentos importados vinculados diretamente a um centro cadastrado.')
            if kind=='costs':
                for fleet, row in totals['rows'].items():
                    planned = row['planned'] if row['budget'] is not None else None
                    line = f'{fleet} · orçamento {money(row["budget"])} · planejado até o corte {money(planned)} · realizado datado {money(row["real"])}'
                    if row['undated']:
                        line += ' · vinculado sem data '+money(row['undated'])
                    lines.append(line)
    if kind=='company':
        summary = report.build(store,groups or None,local)
        if summary['empty']:
            lines.append('Avanço físico: sem base aprovada neste escopo.')
        else:
            lines.append(f'Avanço físico · compromisso aprovado v{summary["baseline_id"]} · '
                         f'denominador {report.pt(summary["denominator"])} h')
            lines.append(f'Planejado {report.pt(summary["planned_pct"])}% · '
                         f'Realizado {report.pt(summary["real_pct"])}% · Desvio {report.pt(summary["deviation_pp"])} p.p.')
        if summary['extraordinary']:
            lines.append(report.extras_summary(summary))
    if link: lines.append('Abrir PCM: '+link)
    pdf = None
    if kind=='company':
        doc=pdf_report.Document(TITLES[kind]);doc.heading(lines[0])
        for row in lines[1:]:doc.paragraph(row)
        pdf=doc.finish()
    return '\n'.join(lines),pdf
