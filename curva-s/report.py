"""Relatório gerencial: o mesmo cálculo das telas, montado no servidor para o PDF e para os e-mails."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from math import fsum

import commitment
import freshness
import group_owners
import planning
import standards
import targets
from motor import NO_GROUP, group_progress, physical, started_outside

OFFICE_TZ = timezone(timedelta(hours=-3))
LIST_LIMIT = 15


def pt(value, digits=1):
    return f'{value:.{digits}f}'.replace('.', ',')


def br_date(value):
    return f'{value[8:10]}/{value[5:7]}/{value[0:4]}' if value else '—'


def office_now():
    return datetime.now(OFFICE_TZ).replace(tzinfo=None)


def build(store, groups=None, observed=None, *, ids=None, snapshot=None, filters=None, database_id=None):
    """Compromisso físico no corte. Grupos servem aos relatórios por destinatário; IDs ao recorte da curva."""
    observed = observed or office_now()
    if observed.tzinfo is not None:
        observed = observed.astimezone(OFFICE_TZ).replace(tzinfo=None)
    cut = observed.date()
    as_of = observed.isoformat(timespec='seconds')
    wanted = {standards.fold(name) for name in groups} if groups else None
    selected = set(ids) if ids is not None else None
    with store.db() as db:
        if database_id is not None and store.identity(db) != database_id:
            raise planning.Conflict('A base mudou. Atualize a Curva S antes de solicitar o relatório.')
        config, _ = store.config(db)
        base, _ = store.baselines(db)
        tasks = store.tasks(db, include_archived=True)
        actual = store.actual(db)
        baseline_id = base['id'] if base else None
        if snapshot is not None and snapshot != [baseline_id, sum(a['version'] for a in actual.values())]:
            raise planning.Conflict('O plano ou os apontamentos mudaram. Atualize a Curva S antes de baixar o PDF.')
        goals = targets.current(config)
        promises = commitment.latest(db, actual, cut)
        plan = base['plan'] if base else {'rows': [], 'calendar': config['calendar']}
        group_of = {task['id']: task.get('group') for task in tasks}
        def included(row):
            return (selected is None or row['id'] in selected) and (
                wanted is None or standards.fold(group_of.get(row['id']) or row.get('group') or NO_GROUP) in wanted)
        rows = [row for row in plan['rows'] if included(row)]
        extra = [row for row in started_outside(plan['rows'], store.tasks(db), actual, as_of) if included(row)]
        history = store.progress_history(db, {row['id'] for row in rows + extra})
    calendar = plan['calendar']
    total = physical(rows, actual, cut, calendar, as_of=as_of, history=history)
    extra_total = physical(extra, actual, cut, calendar, as_of=as_of, history=history)
    data = dict(date=cut.isoformat(), generated=observed.isoformat(timespec='minutes'), scope=sorted(groups) if groups else [],
                filters=filters, baseline_id=baseline_id, targets=goals, empty=not total['denominator'],
                denominator=total['denominator'], extra_hours=extra_total['denominator'],
                extra_realized=fsum(extra_total['real'].values()),
                extraordinary=[{'fleet':r['fleet'],'id':r['id']} for r in extra])
    if data['empty']:
        return data
    planned = fsum(hours for day, hours in total['planned'].items() if day <= cut.isoformat())
    realized = fsum(total['real'].values())
    denominator = total['denominator']
    planned_pct = 100 * planned / denominator
    real_pct = 100 * realized / denominator
    promises = {key: value for key, value in promises.items() if key in {row['id'] for row in rows}}
    stale = freshness.stale_stages(rows, actual, calendar, observed, goals['stale_hours'], promises)
    delays = freshness.delay_stages(rows, tasks, actual, promises, stale, observed)
    data.update(
        planned_pct=planned_pct, real_pct=real_pct, deviation_pp=real_pct - planned_pct, denominator=denominator,
        series=curve(total, denominator, cut), stale=stale, owners=group_owners.current(config))
    raw = group_progress(rows, tasks, actual, cut, calendar, as_of, history, {item['id'] for item in stale})
    ranking = []
    for name, entry in raw.items():
        base_hours = entry['denominator'] or 1
        deviation = 100 * (entry['realized_hours'] - entry['planned_hours']) / base_hours
        stale_pp = 100 * entry['stale_behind_hours'] / base_hours
        ranking.append(dict(group=name, planned_pct=100 * entry['planned_hours'] / base_hours,
                            real_pct=100 * entry['realized_hours'] / base_hours, deviation_pp=deviation, stale_pp=stale_pp,
                            impact_pp=100 * (entry['realized_hours'] - entry['planned_hours']) / (denominator or 1),
                            verdict=targets.verdict(deviation, stale_pp, goals), fleets=len(entry['fleets'])))
    ranking.sort(key=lambda item: (item['impact_pp'], standards.fold(item['group'])))
    data['ranking'] = ranking
    data['causes'] = pareto(delays)
    data['delays'] = len(delays)
    data['commitments'] = summarize(delays, promises)
    owner_of = lambda group: (data['owners'].get(group) or {}).get('owner', '')
    cobrar = [item for item in delays if item['commitment'] in (None, 'missed')]
    data['uncommitted'] = [dict(item, owner=owner_of(item['group'])) for item in cobrar if item['commitment'] is None]
    data['broken'] = [dict(item, owner=owner_of(item['group'])) for item in cobrar if item['commitment'] == 'missed']
    for item in data['stale']:
        item['group'] = group_of.get(item['id']) or ''
        item['owner_group'] = owner_of(item['group'])
    return data


def curve(total, denominator, cut):
    """Curva S acumulada em % do escopo: um ponto por dia com carga prevista ou realizada."""
    if not denominator:
        return []
    days = sorted(set(total['planned']) | set(total['real']))
    planned = realized = 0.0
    points = []
    for day in days:
        planned += total['planned'].get(day, 0.0)
        realized += total['real'].get(day, 0.0)
        points.append((day, 100 * planned / denominator, 100 * realized / denominator if day <= cut.isoformat() else None))
    return points


def pareto(delays):
    """Causas do atraso por horas pendentes, da maior para a menor, com o percentual acumulado."""
    by_cause = defaultdict(lambda: dict(stages=0, hours=0.0))
    for item in delays:
        by_cause[item['cause']]['stages'] += 1
        by_cause[item['cause']]['hours'] += item['hours']
    ordered = sorted(by_cause.items(), key=lambda entry: (-entry[1]['hours'], entry[0]))
    whole = fsum(entry['hours'] for _, entry in ordered) or 1
    running, result = 0.0, []
    for cause, entry in ordered:
        running += entry['hours']
        result.append(dict(cause=cause, stages=entry['stages'], hours=round(entry['hours'], 1), share=100 * entry['hours'] / whole,
                           cumulative=100 * running / whole))
    return result


def summarize(delays, promises):
    """Situação das etapas atrasadas diante das datas prometidas e o histórico de promessas cumpridas."""
    counts = defaultdict(int)
    for item in delays:
        counts[item['commitment'] or 'none'] += 1
    closed = [item for item in promises.values() if item['status'] in ('met', 'met_late')]
    return dict(none=counts['none'], active=counts['active'], missed=counts['missed'],
                met=sum(1 for item in closed if item['status'] == 'met'), met_late=sum(1 for item in closed if item['status'] == 'met_late'),
                renegotiated=sum(1 for item in promises.values() if item['count'] > 1))


VERDICT_LABEL = dict(ok='Dentro da tolerância', attention='Atenção', critical='Crítico', stale='Verificar apontamento')
def link_line(link):
    return f'\nAbrir o sistema: {link}\n' if link else ''


def outside_text(data):
    extra = data.get('extraordinary', [])
    if extra:
        lines = ['Execução fora do escopo aprovado · sem base para percentual.', extras_summary(data)]
        lines.extend(f"Frota {r['fleet']} · {r['id']}" for r in extra[:LIST_LIMIT])
        if len(extra)>LIST_LIMIT:
            lines.append(f'Outras {len(extra)-LIST_LIMIT} etapas adicionais na Curva S.')
        return '\n'.join(lines)+'\n'
    return 'Sem base física aprovada com carga neste recorte.\n'


def scope_text(data):
    filters = data.get('filters')
    if filters is not None:
        return 'Recorte da Curva S · Grupo: '+(filters.get('group') or 'Todos') + (
            ' · Classe: '+(filters.get('class') or 'Todas')) + (
            ' · Busca: '+filters['search'] if filters.get('search') else '')
    return 'Grupos: '+', '.join(data['scope']) if data['scope'] else 'Todos os grupos de equipamentos'


def extras_summary(data):
    return (f'{len(data["extraordinary"])} etapa(s) adicional(is) · {pt(data["extra_hours"])} h de escopo · '
            f'{pt(data["extra_realized"])} h equivalentes realizadas. Leitura separada do compromisso aprovado.')


def weekly_text(data, link=''):
    if data['empty']:
        return outside_text(data)
    goals = data['targets']
    lines = [f'Relatório semanal da manutenção · {br_date(data["date"])}', '']
    lines += [scope_text(data),
              f'Compromisso aprovado v{data["baseline_id"]} · denominador {pt(data["denominator"])} h', '']
    lines += [f'Planejado até hoje: {pt(data["planned_pct"])}%', f'Realizado: {pt(data["real_pct"])}%',
              f'Desvio: {pt(data["deviation_pp"])} pp (tolerância de atenção {pt(goals["tolerance"]["attention_pp"])} pp, crítica {pt(goals["tolerance"]["critical_pp"])} pp)',
              '']
    lines.append('Grupos por impacto na Curva S:')
    for item in data['ranking'][:8]:
        extra = f' · {pt(item["stale_pp"])} pp em etapas sem apontamento recente' if item['stale_pp'] >= 0.05 else ''
        lines.append(f'- {item["group"]}: {pt(item["deviation_pp"])} pp · {VERDICT_LABEL[item["verdict"]]}{extra}')
    lines += ['', f'Etapas atrasadas: {data["delays"]}']
    for item in data['causes'][:5]:
        lines.append(f'- {item["cause"]}: {item["stages"]} etapa(s), {pt(item["hours"], 0)} h pendentes')
    commitments = data['commitments']
    if data['extraordinary']:
        lines += ['', extras_summary(data)]
    lines += ['', f'Datas prometidas: {commitments["active"]} em vigor · {commitments["missed"]} vencidas · {commitments["none"]} atrasos sem data prometida',
              f'Sem apontamento há {goals["stale_hours"]} h úteis ou mais: {len(data["stale"])} etapa(s)']
    return '\n'.join(lines) + '\n' + link_line(link) + '\nO PDF em anexo traz o detalhe.\n'


def daily_text(data, link=''):
    """Cobrança diária. Devolve `None` quando não há nada a cobrar, para não enviar e-mail vazio."""
    if data['empty'] or not (data['uncommitted'] or data['broken'] or data['stale']):
        return None
    goals = data['targets']
    lines = [f'Cobrança de apontamentos e prazos · {br_date(data["date"])}', '']
    if data['scope']:
        lines += [f'Grupos: {", ".join(data["scope"])}', '']

    def block(title, items, describe):
        if not items:
            return
        lines.append(f'{title} ({len(items)}):')
        lines.extend('- ' + describe(item) for item in items[:LIST_LIMIT])
        if len(items) > LIST_LIMIT:
            lines.append(f'- … e mais {len(items) - LIST_LIMIT}.')
        lines.append('')

    place = lambda item: f'Frota {item["fleet"]} · etapa {item["stage"]}' + (f' · {item["group"]}' if item['group'] else '')
    who = lambda item: f' · responsável do grupo: {item["owner"]}' if item.get('owner') else ''
    block('Atrasos sem nova data prometida', data['uncommitted'],
          lambda item: f'{place(item)} · {item["days_late"]} d de atraso · {pt(item["hours"], 0)} h pendentes{who(item)}')
    block('Datas prometidas que venceram', data['broken'],
          lambda item: f'{place(item)} · prometida para {br_date(item["promised"])}{who(item)}')
    block(f'Sem apontamento há {goals["stale_hours"]} h úteis ou mais', data['stale'],
          lambda item: f'Frota {item["fleet"]} · etapa {item["stage"]} · {item["hours"]} h úteis'
                       + (f' · responsável do grupo: {item["owner_group"]}' if item.get('owner_group') else ''))
    lines.append('O que fazer: atualizar o apontamento da etapa ou registrar a nova data prometida e o motivo do atraso.')
    return '\n'.join(lines) + '\n' + link_line(link)
