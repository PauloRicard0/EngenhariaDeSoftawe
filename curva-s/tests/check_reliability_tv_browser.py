"""Chromium: the reliability summary stays together with dense and empty results."""
import os
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from tv_browser_options import click_tv_option

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_reliability_scope_http import ReliabilityScope  # noqa: E402


PLAYLIST = ['reliability']


def example_report(fixture):
    status, payload = fixture.request(fixture.admin, 'reliability', {'preset': '365'})
    assert status == 200, payload
    report = payload['report']
    months = [{'month': f'2026-{month:02d}', 'availability': 89 + month / 2, 'target': 90,
               'mtbf': 120, 'mttr': 4} for month in range(1, 10)]
    groups = [{'name': f'Grupo {i:02d} · Equipamentos de transporte', 'availability': 70 + i,
               'equipment': 2, 'registered': 2, 'target': 90,
               'by_month': [None if (i + j) % 4 == 0 else 80 + i for j in range(len(months))]}
              for i in range(17)]
    fleets = [{'equipment': f'Equipamento {i:02d}', 'availability': 70 + i, 'target': 90}
              for i in range(23)]
    return {**report, 'months': months, 'groups': groups, 'fleet_availability': fleets}


def configure(fixture):
    fixture.store.user('tv.pcm', 'tv-pass-2026', 'tv')
    status, granted = fixture.request(fixture.admin, 'user', {'name': 'tv.pcm', 'role': 'tv',
                                      'access': {'pages': ['reliability'], 'utilities': ['tv']}})
    assert status == 200, granted
    status, state = fixture.request(fixture.admin, 'state')
    assert status == 200, state
    state['layout']['refresh'] = 120
    state['layout']['tv'].update(playlist=PLAYLIST, explicitPlaylist=True, progress=True, autoplay=False,
                                 profiles={'tv': {'playlist': PLAYLIST, 'autoplay': False, 'refreshSeconds': 120}})
    status, saved = fixture.request(fixture.admin, 'layout', {'layout': state['layout'], 'base': state['layout_base']})
    assert status == 200, saved


def start(page, url, fixture, paired):
    headers = {'Origin': url}
    if paired:
        status, pairing = fixture.request(fixture.admin, 'account-admin',
                                          {'action': 'pairing', 'label': 'TV de teste', 'account': 'tv.pcm'})
        assert status == 200, pairing
        response = page.request.post(url + '/api/pair', headers=headers, data={'code': pairing['code']})
    else:
        response = page.request.post(url + '/api/login', headers=headers,
                                     data={'user': 'admin', 'password': 'admin-pass-2026'})
    assert response.ok, response.text()
    session = page.request.get(url + '/api/session').json()
    assert bool(session.get('device')) == paired, session
    data = page.request.post(url + '/api/reliability', headers=headers, data={'preset': '90'})
    assert data.ok, data.text()

    page.goto(url + '/#reliability')
    if not page.locator('#shell.tv-mode').count():
        page.locator('[data-action=tv-start]').click()
    expect(page.locator('#tv-position')).to_have_text('Confiabilidade')



def check_geometry(page, width, height):
    page.set_viewport_size({'width': width, 'height': height})
    page.wait_for_function("""({width, height}) => {
        const deck = document.querySelector('.tv-deck');
        const slide = deck.querySelector('.tv-reliability-slide');
        return innerWidth === width && deck.closest('#shell').clientHeight === height &&
            slide.offsetHeight === deck.clientHeight;
    }""", arg={'width': width, 'height': height}, polling=50, timeout=12_000)
    bounds = page.evaluate("""() => {
        const deck = document.querySelector('.tv-deck');
        const summary = deck.querySelector('.rel-tv-summary');
        const groupList = summary.querySelector('.rel-group-comparison');
        return {
            horizontal: Math.max(deck.scrollWidth - deck.clientWidth,
                summary.scrollWidth - summary.clientWidth, groupList.scrollWidth - groupList.clientWidth),
            vertical: deck.scrollHeight - deck.clientHeight,
            innerVertical: summary.scrollHeight - summary.clientHeight,
            groupHeight: groupList.clientHeight
        };
    }""")
    assert bounds['horizontal'] <= 1 and bounds['vertical'] <= 1 and bounds['groupHeight'] > 40, (width, height, bounds)
    assert bounds['innerVertical'] <= 1, (width, height, bounds)
    for label in ('Disponibilidade', 'MTBF', 'MTTR', 'Disponibilidade por grupo'):
        expect(page.get_by_role('heading', name=label, exact=True)).to_be_in_viewport()


def check(page, url, fixture, report, paired):
    requests = []
    response = {'report': report}

    def answer(route):
        body = route.request.post_data_json or {}
        if route.request.method != 'POST' or 'preset' not in body or 'exclude_groups' not in body.get('filters', {}):
            route.continue_()
            return
        requests.append(body)
        route.fulfill(json=response)

    page.route('**/api/reliability', answer)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    start(page, url, fixture, paired)
    deck = page.locator('.tv-deck')
    cards = deck.locator('.rel-tv-metric')
    rows = deck.locator('.rel-group-row')
    expect(deck.locator('.tv-slide')).to_have_count(1)
    expect(cards).to_have_count(3)
    expect(cards.locator('.rel-tv-trend svg')).to_have_count(3)
    expect(rows).to_have_count(17)
    expect(rows.first).to_contain_text('Grupo 00')
    expect(rows.last).to_contain_text('Grupo 16')
    expect(deck.locator('.rel-tv-summary-context')).to_contain_text('Últimos 90 dias')
    expect(page.locator('[data-tv-jumps]')).to_have_count(0)

    for width, height in ((897, 624), (1920, 1080), (3840, 2160), (768, 1024), (640, 480), (390, 650)):
        check_geometry(page, width, height)
        if width >= 1920:
            expect(rows.last).to_be_in_viewport(ratio=.99)

    scroll = deck.get_by_role('region', name='Disponibilidade por grupo')
    scroll.press('PageDown')
    page.wait_for_function("() => document.querySelector('.tv-deck .rel-group-comparison').scrollTop > 0")
    expect(page.locator('#tv-position')).to_have_text('Confiabilidade')
    scroll.press('End')
    expect(rows.last).to_be_in_viewport()
    expect(page.locator('#tv-position')).to_have_text('Confiabilidade')
    expect(cards.first).to_be_in_viewport()

    if not paired:
        page.set_viewport_size({'width': 897, 'height': 624})
        click_tv_option(page, '[data-action=tv-filters]')
        page.locator('[name=rel_preset]').select_option('365')
        page.get_by_text('A', exact=True).filter(has=page.locator('input')).locator('input').check()
        page.get_by_role('button', name='Aplicar filtros').click()
        expect(deck.locator('.rel-tv-summary-context')).to_contain_text('Últimos 12 meses')
        expect(deck.locator('.rel-tv-summary-context')).to_contain_text('Excluídos: A')
        assert requests[-1] == {'preset': '365', 'filters': {'exclude_groups': ['A']}}
        check_geometry(page, 897, 624)
        response['report'] = None
        click_tv_option(page, '[data-action=tv-filters]')
        page.get_by_role('dialog').get_by_role('button', name='Limpar filtros').click()
        expect(deck.get_by_text('Nenhuma O.S. importada.')).to_be_visible()
        expect(deck.locator('.tv-slide')).to_have_count(1)
        expect(page.locator('#tv-position')).to_have_text('Confiabilidade')
        assert requests[-1] == {'preset': '90', 'filters': {'exclude_groups': []}}
    assert not errors, errors


if __name__ == '__main__':
    fixture = ReliabilityScope()
    try:
        fixture.setUp()
        host, port = fixture.server.server_address
        configure(fixture)
        report = example_report(fixture)
        with sync_playwright() as runner:
            browser = runner.chromium.launch(executable_path=os.environ.get('CHROME_PATH', '/usr/bin/chromium'),
                                              args=['--no-sandbox', '--disable-dev-shm-usage'])
            for paired in (False, True):
                page = browser.new_page(viewport={'width': 897, 'height': 624}, reduced_motion='reduce')
                page.set_default_timeout(8_000)
                check(page, f'http://{host}:{port}', fixture, report, paired)
                page.close()
            browser.close()
        print('Chromium: Confiabilidade em um quadro, filtros, grupos roláveis, estado vazio e TV pareada.')
    finally:
        fixture.doCleanups()
