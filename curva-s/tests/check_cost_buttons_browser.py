"""Run the cost chart actions and navigation against a disposable PCM database."""
from datetime import datetime, timezone
import os
from pathlib import Path
import socket
import subprocess
import sys

from playwright.sync_api import expect, sync_playwright

from tv_browser_options import click_tv_option


ROOT = Path(__file__).resolve().parents[1]
SEED = """
with store.db(True, actor='Conferência fictícia') as db:
    db.execute('INSERT INTO cost_plan VALUES(?,?,?,?)',('QA-101',1000,'Conferência fictícia',now()))
"""
EXAMPLE_COSTS = {'QA-101': 450, 'QA-109': 300, 'QA-117': 250, 'QA-213': 200, 'QA-222': 150, 'QA-308': 100}


def with_example_costs(route, *, approved=True):
    data = route.fetch().json()
    data.update(
        plan={'QA-101': 1000} if approved else {}, cut_totals={},
        planned_days={'QA-101': {'2026-11-02': 500, '2026-12-16': 500}} if approved else {},
        real_days={fleet: {'2026-11-26': [value, 0]} for fleet, value in EXAMPLE_COSTS.items()},
        lines=[[fleet, 'QA-OS', 'Motor', 'QA-ITEM', 'Peça de teste', 1, value, 0, '2026-11-26', 'detail']
               for fleet, value in EXAMPLE_COSTS.items()],
    )
    route.fulfill(json=data)


def check_cost_buttons(page, origin):
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.clock.set_fixed_time(datetime(2026, 11, 26, 17, tzinfo=timezone.utc))
    page.goto(origin + '/#costs')
    page.locator('#login-user').fill('admin')
    page.locator('#login-password').fill('admin-pass-2026')
    page.locator('.login-submit').click()
    controls = page.locator('#cost-curve-controls')
    expect(controls).to_contain_text('Escopo com orçamento indisponível.')
    expect(controls).to_contain_text('aguarda aprovação')
    expect(controls.get_by_role('button', name='Escopo com orçamento')).to_have_count(0)
    expect(page.locator('#cost-curve')).to_contain_text('Sem custos realizados com data até 26/11/2026')

    controls.get_by_role('button', name='Abrir orçamento de trabalho').click()
    expect(page.locator('#finance-costs-root #cost-plan-form')).to_be_visible()
    expect(page.locator('button[data-id="planejado"]')).to_have_attribute('aria-pressed', 'true')
    page.go_back()
    page.get_by_role('button', name='Conferir O.S.', exact=True).click()
    expect(page.locator('#finance-cost-order-review')).to_be_visible()
    expect(page.locator('button[data-id="conferir-os"]')).to_have_attribute('aria-pressed', 'true')
    page.go_back()

    fields = page.locator('#filters')
    extra = fields.locator('#cost-filter-extra')
    expect(extra.locator('[name="search"]')).not_to_be_visible()
    extra.locator('summary').click()
    expect(extra.locator('[name="search"]')).to_be_visible()
    fields.locator('[name="group"]').select_option('Irrigação')
    fields.locator('[name="class"]').select_option('Motobombas')
    fields.locator('[name="fleet"]').select_option('QA-101')
    fields.locator('[name="curveMode"]').select_option('weekly')
    fields.locator('[name="search"]').fill('Motobomba TCA')
    fields.locator('[name="search"]').press('Enter')
    expect(controls.get_by_role('button', name='Limpar filtros dos custos')).to_be_visible()
    page.get_by_role('button', name='Conferir avanço físico').click()
    expect(page.locator('.workspace')).to_have_attribute('data-page', 'curve')
    for field, value in (('group', 'Irrigação'), ('class', 'Motobombas'), ('curveMode', 'weekly'), ('search', 'Motobomba TCA')):
        expect(fields.locator(f'[name="{field}"]')).to_have_value(value)
    expect(page.locator('#chart svg.chart')).to_be_visible()
    page.go_back()
    expect(page.locator('.workspace')).to_have_attribute('data-page', 'costs')
    expect(extra.locator('summary')).to_have_text('Mais filtros (3)')
    expect(fields.locator('[name="fleet"]')).to_have_value('QA-101')
    expect(fields.locator('[name="curveMode"]')).to_have_value('weekly')
    expect(fields.locator('[name="search"]')).to_have_value('Motobomba TCA')
    controls.get_by_role('button', name='Limpar filtros dos custos').click()
    expect(fields.locator('[name="fleet"]')).to_have_value('')
    expect(fields.locator('[name="group"]')).to_be_focused()
    expect(fields.locator('[name="curveMode"]')).to_have_value('weekly')

    with page.expect_popup() as opened:
        page.get_by_role('link', name='Manual de custos e orçamento').click()
    manual = opened.value
    expect(manual.locator('#curva-s-financeira-e-orcamento')).to_be_visible()
    manual.close()

    answer = page.request.post(origin + '/api/cost-plan', headers={'Origin': origin}, data={
        'action': 'approve_financial', 'expected_budget': {'QA-101': 1000}, 'expected': None,
        'budget_window': {'start': '2026-11-10', 'end': '2026-12-10'}, 'budget_reason': 'Cenário fictício de testes',
    })
    assert answer.ok, answer.json()
    page.reload()
    planned = controls.get_by_role('button', name='Escopo com orçamento')
    total = controls.get_by_role('button', name='Realizado total')
    expect(planned).to_have_attribute('aria-pressed', 'true')
    expect(page.locator('#cost-curve .plot-series.plot-planned')).to_be_visible()
    total.focus()
    total.press('Space')
    expect(total).to_be_focused()
    expect(total).to_have_attribute('aria-pressed', 'true')
    expect(page.locator('#cost-curve')).to_contain_text('Sem custos realizados com data')
    expect(page.locator('#cost-curve-note')).to_contain_text('consultar o planejado')
    planned.click()
    expect(page.locator('#cost-curve .plot-series.plot-planned')).to_be_visible()
    extra.locator('summary').click()
    fields.locator('[name="fleet"]').select_option('QA-109')
    expect(controls).to_contain_text('As frotas deste recorte estão sem orçamento aprovado.')
    expect(planned).to_have_count(0)
    controls.get_by_role('button', name='Limpar filtros dos custos').click()
    expect(planned).to_be_enabled()
    fields.locator('[name="search"]').fill('zz frota inexistente')
    fields.locator('[name="search"]').press('Enter')
    expect(controls).to_contain_text('Nenhuma frota corresponde aos filtros.')
    assert not errors, errors
    for width in (1366, 390, 320):
        page.set_viewport_size({'width': width, 'height': 800})
        overflow = page.evaluate('document.documentElement.scrollWidth-document.documentElement.clientWidth')
        assert overflow <= 2, (width, overflow)


def check_cost_overview(page, origin):
    page.set_viewport_size({'width': 1366, 'height': 800})
    page.route('**/api/costs', with_example_costs)
    page.route('**/api/cost-order-review', lambda route: route.fulfill(json={
        'items': [{'fleet': 'QA-101', 'status': 'pending'}, {'fleet': 'QA-109', 'status': 'pending'},
                  {'fleet': 'QA-117', 'status': 'kept'}],
    }))
    page.goto(origin + '/#costs')
    page.reload()
    chart = page.locator('#cost-curve svg')
    expect(chart).to_be_visible()
    expect(page.locator('#costs-root > :first-child h2')).to_have_text('Curva S financeira')
    metrics = page.locator('#cost-curve-metrics')
    expect(metrics).to_contain_text('Realizado comparável R$ 450,00')
    expect(metrics).to_contain_text('−R$ 50,00')
    expect(page.locator('#cost-curve-note')).to_contain_text('02/11/2026 a 16/12/2026')
    days = chart.locator('g.plot-date title').all_text_contents()
    page.get_by_role('button', name='Realizado total', exact=True).click()
    expect(metrics).to_contain_text('Realizado total até o corte R$ 1.450,00')
    expect(metrics).not_to_contain_text('Desvio')
    assert chart.locator('g.plot-date title').all_text_contents() == days
    expect(chart.locator('.plot-today-label')).to_have_text('Corte')
    groups = page.locator('#cost-overview-groups')
    expect(groups.locator('tr', has_text='Irrigação')).to_contain_text('−R$ 50,00')
    expect(groups.locator('tr', has_text='Transporte')).to_contain_text('—')
    ranking = page.locator('#cost-top-body tr')
    expect(ranking.locator('visible=true')).to_have_count(4)
    toggle = page.locator('[data-action="cost-overview-more"][data-id="equipment"]')
    expect(toggle).to_have_text('Ver Top 10')
    toggle.focus()
    toggle.press('Space')
    expect(ranking.locator('visible=true')).to_have_count(6)
    expect(toggle).to_have_attribute('aria-expanded', 'true')
    expect(toggle).to_be_focused()
    expect(ranking.first).to_contain_text('QA-101')
    expect(ranking.last).to_contain_text('QA-308')
    expect(page.locator('.cost-exceptions')).to_contain_text('R$ 1.000,00 datados sem referência financeira')
    expect(page.locator('[data-cost-review-count]')).to_have_text('2 O.S. pendentes no recorte')
    page.get_by_role('button', name='Ver custos sem referência').click()
    expect(page.locator('#cost-other-details')).to_have_attribute('open', '')
    expect(page.locator('#financial-traceability')).to_contain_text('Sem referência')
    page.locator('#filters [name="group"]').select_option('Irrigação')
    expect(page.locator('[data-cost-review-count]')).to_have_text('1 O.S. pendente no recorte')
    expect(ranking).to_have_count(1)
    page.locator('#filters [name="group"]').select_option('')
    expect(ranking.locator('visible=true')).to_have_count(6)
    for width in (390, 320):
        page.set_viewport_size({'width': width, 'height': 800})
        expect(chart).to_be_visible()
        width_delta = page.evaluate('document.documentElement.scrollWidth-document.documentElement.clientWidth')
        assert width_delta <= 2, (width, width_delta)
        assert groups.locator('tr', has_text='Irrigação').locator('td').last.evaluate('''cell => {
            const range = document.createRange();
            range.selectNode(cell.lastChild);
            return range.getClientRects().length === 1;
        }'''), f'Desvio quebrado em {width}px'

    state = page.request.get(origin + '/api/state').json()
    blocks = dict.fromkeys(('kpis', 'ranking', 'group_costs', 'routine', 'exceptions'), False)
    state['layout']['page_content'] = {'geral': {'costs': blocks}}
    saved = page.request.post(origin + '/api/layout', headers={'Origin': origin}, data={
        'revision': state['revision'], 'layout': state['layout'],
    })
    assert saved.ok, saved.text()
    page.reload()
    expect(chart).to_be_visible()
    page.locator('#cost-other-details > summary').click()
    for selector in ('#cost-curve-metrics', '[data-cost-overview=equipment]', '[data-cost-overview=groups]',
                     '[data-pcm-block=cost-groups-detail]', '#routine-cost-summary', '.cost-exceptions'):
        element = page.locator(selector)
        expect(element).to_have_count(1)
        expect(element).not_to_be_visible()
    expect(page.locator('#financial-traceability')).to_be_visible()
    page.unroute_all()


def check_cost_tv(page, origin):
    page.set_viewport_size({'width': 897, 'height': 624})
    state = page.request.get(origin + '/api/state').json()
    state['layout']['tv'].update(playlist=['costs'], profiles={})
    saved = page.request.post(origin + '/api/layout', headers={'Origin': origin}, data={
        'revision': state['revision'], 'layout': state['layout'],
    })
    assert saved.ok, saved.text()
    page.route('**/api/costs', with_example_costs)
    page.reload()
    page.locator('[data-action="tv-start"]').click()

    position = page.locator('#tv-position')
    slide = page.locator('.tv-deck > .tv-summary-single')
    chart = slide.locator('#cost-curve svg')
    groups = slide.locator('[data-tv-report=costs-groups]')
    equipment = slide.locator('[data-tv-report=costs-equipment]')
    ranking = equipment.locator('tbody tr')
    metrics = slide.locator('.cost-tv-curve-metrics')
    expect(page.locator('.tv-deck > .tv-slide')).to_have_count(1)
    expect(position).to_have_text('Painel de custos')
    expect(slide.get_by_role('heading', name='Curva S financeira')).to_be_visible()
    expect(chart).to_be_visible()
    for metric in ('Planejado total R$ 1.000,00', 'Realizado no escopo orçado R$ 450,00', 'Desvio −R$ 550,00 (-55%)'):
        expect(metrics).to_contain_text(metric)
    expect(slide).not_to_contain_text('Corte em')
    expect(page.locator('.tv-deck .cost-exceptions')).to_have_count(0)
    expect(page.locator('.tv-deck .financial-kpis,.tv-deck .financial-context')).to_have_count(0)
    fullscreen = page.locator('[data-action="tv-fullscreen"]')
    click_tv_option(page, '[data-action="tv-fullscreen"]')
    expect(fullscreen).to_have_attribute('aria-pressed', 'true')
    expect(chart).to_be_visible()
    click_tv_option(page, '[data-action="tv-fullscreen"]')
    expect(fullscreen).to_have_attribute('aria-pressed', 'false')
    for width, height in ((897, 624), (1366, 768), (1920, 1080), (2560, 1440), (3840, 2160), (768, 1024), (640, 480)):
        page.set_viewport_size({'width': width, 'height': height})
        page.wait_for_function('''([width,height]) => {
            const container = document.querySelector('.tv-deck');
            const deck = container.getBoundingClientRect();
            const svg = document.querySelector('#cost-curve svg');
            const chart = svg.getBoundingClientRect();
            const axes = [...svg.querySelectorAll(':scope > line.plot-grid')].slice(0, 5)
                .map(line => line.getBoundingClientRect().y);
            const axisLabels = [...svg.querySelectorAll(':scope > text, .plot-date text')];
            const dates = [...svg.querySelectorAll('.plot-date text')].map(text => text.getBoundingClientRect());
            const axisFont = parseFloat(getComputedStyle(axisLabels[0]).fontSize);
            const positions = [...container.querySelectorAll('[data-tv-report]')].map(report => ({
                heading: report.querySelector('h2').getBoundingClientRect(),
                row: report.querySelector('tbody tr').getBoundingClientRect(),
                bottom: report.getBoundingClientRect().bottom
            }));
            const root = document.documentElement;
            return root.clientWidth === width && root.clientHeight === height &&
                container.style.getPropertyValue('--tv-frame-height') === `${container.clientHeight}px` &&
                container.scrollHeight <= container.clientHeight + 1 && root.scrollWidth <= width &&
                chart.height >= Math.max(120, deck.height * .38) && chart.top >= deck.top &&
                Math.abs(chart.height - svg.viewBox.baseVal.height) <= 1 &&
                Math.max(...axes) - Math.min(...axes) >= chart.height * .55 &&
                axes.slice(1).every((y, i) => Math.abs(y - axes[i]) >= axisFont + 4) &&
                svg.querySelector('.plot-cost-axis') && axisFont >= 12 &&
                axisLabels.every(text => {
                    const box = text.getBoundingClientRect();
                    return box.left >= chart.left && box.right <= chart.right + 1 && box.bottom <= chart.bottom + 1;
                }) &&
                dates.length >= 2 && dates.slice(1).every((date, i) => date.left > dates[i].right + 2) &&
                positions.length === 2 && positions.every(item => item.heading.top >= chart.bottom &&
                    item.bottom <= deck.bottom + 1 && item.row.bottom <= item.bottom);
        }''', arg=[width,height])
        expect(position).to_have_text('Painel de custos')
    expect(groups.locator('table')).to_be_in_viewport()
    irrigacao = groups.locator('tr', has_text='Irrigação').locator('td')
    expect(irrigacao.nth(0)).to_have_text('R$ 1.000,00')
    expect(irrigacao.nth(1)).to_have_text('R$ 450,00')
    expect(irrigacao.nth(2)).to_contain_text('−R$ 550,00')
    expect(irrigacao.nth(2).locator('small')).to_have_text('(-55%)')
    assert groups.locator('tr', has_text='Irrigação').locator('th').evaluate('''cell => {
        const label = document.createRange();
        label.selectNodeContents(cell);
        return label.getClientRects().length === 1;
    }''')
    expect(groups.locator('tr', has_text='Apoio agrícola').locator('td')).to_have_text(['—', 'R$ 600,00', '—'])
    expect(ranking.first).to_be_in_viewport()
    expect(ranking).to_have_count(len(EXAMPLE_COSTS))
    expect(ranking.first).to_contain_text('QA-101')
    expect(ranking.last).to_contain_text('QA-308')
    ranking_region = equipment.get_by_role('region', name='Equipamentos mais caros')
    ranking_region.focus()
    ranking_region.press('End')
    expect(ranking.last).to_be_in_viewport()
    expect(position).to_have_text('Painel de custos')

    page.set_viewport_size({'width': 390, 'height': 620})
    expect(chart).to_be_in_viewport()
    expect(position).to_have_text('Painel de custos')
    page.wait_for_function('''() => document.documentElement.scrollWidth <= innerWidth &&
        [...document.querySelectorAll('[data-tv-report] thead')].every(head =>
            head.getBoundingClientRect().height > 10)''')
    equipment.get_by_role('heading').scroll_into_view_if_needed()
    expect(equipment.get_by_role('heading')).to_be_in_viewport()
    expect(position).to_have_text('Painel de custos')

    def without_reference(route):
        with_example_costs(route, approved=False)

    page.route('**/api/costs', without_reference)
    page.set_viewport_size({'width': 897, 'height': 624})
    page.reload()
    page.locator('[data-action="tv-start"]').click()
    expect(metrics).to_contain_text('Realizado total R$ 1.450,00')
    expect(metrics).to_contain_text('Planejado total Sem orçamento aprovado')
    expect(metrics).to_contain_text('Desvio —')
    expect(chart.locator('.plot-planned')).to_have_count(0)
    page.unroute('**/api/costs', without_reference)

    def without_costs(route):
        original = route.fetch().json()
        original.update(plan={}, planned_days={}, real_days={}, lines=[], cut_totals={})
        route.fulfill(json=original)

    page.route('**/api/costs', without_costs)
    page.set_viewport_size({'width': 897, 'height': 624})
    page.reload()
    page.locator('[data-action="tv-start"]').click()
    expect(page.locator('.tv-deck #costs-root')).to_contain_text('Sem custos datados no recorte.')
    expect(chart).to_have_count(0)
    expect(groups.locator('p.empty')).to_be_in_viewport()
    expect(equipment.locator('p.empty')).to_be_in_viewport()
    page.unroute('**/api/costs', without_costs)

    def budget_without_dated_series(route):
        original = route.fetch().json()
        original.update(plan={'QA-101': 1000}, planned_days={}, real_days={}, lines=[], cut_totals={})
        route.fulfill(json=original)

    page.route('**/api/costs', budget_without_dated_series)
    page.reload()
    page.locator('[data-action="tv-start"]').click()
    expect(metrics).to_contain_text('Planejado total R$ 1.000,00')
    expect(metrics).to_contain_text('Realizado no escopo orçado R$ 0,00')
    expect(metrics).to_contain_text('Desvio −R$ 1.000,00 (-100%)')
    expect(chart).to_have_count(0)
    page.unroute('**/api/costs', budget_without_dated_series)

    for show_groups, show_equipment in ((False, True), (True, False), (False, False)):
        state = page.request.get(origin + '/api/state').json()
        state['layout']['tv'].update(showCostGroups=show_groups, showCostEquipment=show_equipment)
        saved = page.request.post(origin + '/api/layout', headers={'Origin': origin}, data={
            'revision': state['revision'], 'layout': state['layout'],
        })
        assert saved.ok, saved.text()
        page.reload()
        page.locator('[data-action="tv-start"]').click()
        expect(position).to_have_text('Painel de custos')
        expect(page.locator('.tv-deck > .tv-slide')).to_have_count(1)
        expect(groups).to_have_count(int(show_groups))
        expect(equipment).to_have_count(int(show_equipment))
        expect(chart).to_be_visible()
        expect(page.locator('.tv-deck [role="alert"]')).to_have_count(0)
        page.locator('[data-action="tv-next"]').click()
        expect(position).to_have_text('Painel de custos')
        expect(page.locator('.tv-deck .cost-exceptions')).to_have_count(0)

    state = page.request.get(origin + '/api/state').json()
    state['layout']['tv']['playlist'] = ['costs', 'queue', 'plant']
    saved = page.request.post(origin + '/api/layout', headers={'Origin': origin}, data={
        'revision': state['revision'], 'layout': state['layout'],
    })
    assert saved.ok, saved.text()
    page.reload()
    page.locator('[data-action="tv-start"]').click()
    expect(position).to_have_text('Painel de custos')
    deck = page.locator('.tv-deck')
    deck.focus()
    page.keyboard.press('PageDown')
    expect(position).to_have_text('Fila por box')
    expect(deck).to_be_focused()
    page.keyboard.press('PageDown')
    expect(position).to_have_text('Planta da oficina')
    expect(deck).to_be_focused()
    page.keyboard.press('PageUp')
    expect(position).to_have_text('Fila por box')


def main():
    fixture = ROOT / 'tests' / 'qa_demo_server.py'
    wrapper = (f'from pathlib import Path\np=Path({str(fixture)!r})\n'
               f'source=p.read_text().replace("server = BoundedServer",{SEED + chr(10) + "server = BoundedServer"!r},1)\n'
               'exec(compile(source,str(p),"exec"),{"__file__":str(p),"__name__":"__main__"})')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    origin = f'http://127.0.0.1:{port}'
    with subprocess.Popen([sys.executable, '-c', wrapper, str(port)], cwd=ROOT, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True) as server:
        try:
            assert server.stdout.readline().strip() == 'READY', 'Servidor fictício não iniciou'
            with sync_playwright() as runner:
                browser = runner.chromium.launch(executable_path=os.environ.get('CHROME_PATH', '/usr/bin/chromium'),
                                                 args=['--no-sandbox', '--disable-dev-shm-usage'])
                page = browser.new_page(viewport={'width': 1366, 'height': 800}, reduced_motion='reduce')
                check_cost_buttons(page, origin)
                check_cost_overview(page, origin)
                check_cost_tv(page, origin)
                browser.close()
        finally:
            server.terminate()
            server.wait(timeout=10)
    print('Chromium: visão geral, recorte, exceções, filtros e retorno, escopos por teclado, manual, O.S. e páginas de TV conferidos.')


if __name__ == '__main__':
    main()
