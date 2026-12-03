"""Chromium: each reliability visual fits a TV frame and continuations retain the report context."""
import os
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_reliability_scope_http import ReliabilityScope  # noqa: E402


PLAYLIST = ['rel_groups', 'rel_times', 'reliability', 'rel_fleets', 'rel_story_investigate']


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
    expect(page.locator('#tv-position')).to_contain_text('Disponibilidade por grupo')


def click_dot(page, key):
    button = page.locator(f'.tv-dots [data-tv-page="{key}"]')
    button.click()
    expect(button).to_have_attribute('aria-current', 'true')


def check_geometry(page, width, height):
    page.set_viewport_size({'width': width, 'height': height})
    page.wait_for_function('''({width, height}) => {
        const deck = document.querySelector('.tv-deck');
        return innerWidth === width && deck.closest('#shell').clientHeight === height &&
            deck.querySelector('.rel-tv-frame')?.style.minHeight === `${deck.clientHeight}px`;
    }''', arg={'width': width, 'height': height}, polling=50, timeout=20_000)
    bounds = page.evaluate('''() => {
        const deck = document.querySelector('.tv-deck');
        return [...deck.querySelectorAll('.rel-tv-frame')].map(node => {
            const report = node.querySelector('.rel-tv');
            return {panel: node.closest('.tv-slide').dataset.title, content: report.children.length - 1,
                width: report.lastElementChild.clientWidth / report.clientWidth,
                height: node.offsetHeight, available: deck.clientHeight,
                overflows: [...node.querySelectorAll('.rel-tv,.panel,.table-wrap')].map(el => el.scrollWidth - el.clientWidth),
                scrolls: [...node.querySelectorAll('.table-wrap')].map(el => el.scrollHeight - el.clientHeight)};
        });
    }''')
    failures = [frame for frame in bounds if frame['content'] != 1 or frame['width'] < .99 or
                frame['height'] != frame['available'] or max(frame['overflows'], default=0) > 1 or
                max(frame['scrolls'], default=0) > 1]
    assert bounds and not failures, (width, height, failures[:3])


def check(page, url, fixture, report, paired):
    requests = []

    def answer(route):
        body = route.request.post_data_json or {}
        if route.request.method != 'POST' or 'preset' not in body or 'exclude_groups' not in body.get('filters', {}):
            route.continue_()
            return
        requests.append(body)
        route.fulfill(json={'report': report})

    page.route('**/api/reliability', answer)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    start(page, url, fixture, paired)
    decks = page.locator('.tv-deck')
    frames = decks.locator('.rel-tv-frame')
    expect(frames.first).to_be_visible()

    availability = decks.locator('[data-tv-page=rel_groups]')
    matrices = decks.locator('[data-tv-page=rel_groups_monthly]')
    expect(availability.locator('.rel-group-row')).to_have_count(17)
    expect(availability.locator('table')).to_have_count(0)
    expect(matrices.locator('.rel-group-row')).to_have_count(0)
    expect(matrices.locator('tbody tr')).to_have_count(34)
    assert matrices.locator('table').count() > 2
    assert availability.locator('.rel-tv-frame').count() > 1
    for key in ('rel_times', 'rel_mttr', 'rel_availability_monthly', 'rel_fleets',
                'rel_story_investigate', 'rel_story_fleets'):
        expect(decks.locator(f'[data-tv-page={key}] .rel-tv-frame').first).to_be_visible()
    expect(decks.locator('[data-tv-page=rel_fleets] .rel-col')).to_have_count(23)
    assert all('Últimos 90 dias' in content for content in frames.locator('.rel-tv-context').all_text_contents())

    check_geometry(page, 897, 624)
    click_dot(page, 'rel_groups_monthly')
    label = page.locator('#tv-position')
    expect(label).to_contain_text('Disponibilidade mensal por grupo · 1/')
    page.locator('[data-action=tv-next]').click()
    expect(label).to_contain_text('Disponibilidade mensal por grupo · 2/')
    page.locator('[data-action=tv-prev]').click()
    expect(label).to_contain_text('Disponibilidade mensal por grupo · 1/')
    click_dot(page, 'rel_times')
    expect(label).to_have_text('MTBF mês a mês')
    page.locator('[data-action=tv-next]').click()
    expect(label).to_have_text('MTTR mês a mês')

    if not paired:
        click_dot(page, 'rel_groups_monthly')
        page.locator('[data-action=tv-filters]').click()
        page.locator('[name=rel_preset]').select_option('365')
        page.get_by_text('A', exact=True).filter(has=page.locator('input')).locator('input').check()
        page.get_by_role('button', name='Aplicar filtros').click()
        expect(label).to_contain_text('Disponibilidade mensal por grupo')
        expect(frames.locator('.rel-tv-context').first).to_contain_text('Últimos 12 meses')
        expect(frames.locator('.rel-tv-context').first).to_contain_text('Excluídos: A')
        assert requests[-1] == {'preset': '365', 'filters': {'exclude_groups': ['A']}}
        check_geometry(page, 768, 600)
        check_geometry(page, 1920, 1080)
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
        print('Chromium: painéis separados, navegação, filtros e paginação sem cortes na apresentação e na TV pareada.')
    finally:
        fixture.doCleanups()
