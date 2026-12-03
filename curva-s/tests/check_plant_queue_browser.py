"""Integração da fila real na Planta 3D da Oficina e no Modo TV."""

from datetime import datetime, timezone
import os
from pathlib import Path
import re
import subprocess
import sys
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

from tv_browser_options import click_tv_option

ROOT = Path(__file__).resolve().parents[1]
QUEUE = '#office-plant-queue'
QUEUE_BOX = '[data-action="plant-queue-box"]'
QUEUE_TOGGLE = 'button[aria-controls="office-plant-queue"]'
SCENE = '#office-scene canvas'
REGISTERED = {'BOX 1': 'R1953', 'BOX 2': 'R1954'}
PLANT_TV_VIEWPORTS = ((897, 624), (721, 405), (640, 480), (640, 360), (481, 400), (390, 650), (897, 624))


def login(page, url):
    page.clock.set_fixed_time(datetime(2026, 11, 26, 17, 0, tzinfo=timezone.utc))
    page.goto(url + '/#office')
    page.locator('#login-user').fill('admin')
    page.locator('#login-password').fill('admin-pass-2026')
    page.locator('.login-submit').click()
    expect(page.locator('#office-workspace')).to_be_visible()


def post(page, url, route, payload):
    response = page.request.post(url + '/api/' + route, data=payload, headers={'Origin': url})
    assert response.ok, (route, response.status, response.text())


def prepare_queue(page, url):
    current = page.request.get(url + '/api/state').json()
    config = current['config']
    zones = [zone['id'] for zone in current['plant']['zones'] if zone.get('role') != 'decoration']
    for box, zone in zip((box for box in config['resources']['boxes'] if box['id'] in REGISTERED), zones):
        box['positions'] = [zone]
    post(page, url, 'config', {'config': config, 'revision': current['revision']})
    for box, fleet in REGISTERED.items():
        post(page, url, 'reform-queue', {
            'action': 'enqueue', 'fleet': fleet, 'activity': fleet + '|2', 'box': box, 'version': 0,
            'reason': 'Espera física fictícia para homologar a planta', 'confirmed': True,
            'request_id': str(uuid4()), 'database_id': current['database_id'],
        })
    current = page.request.get(url + '/api/state').json()
    assert {fleet: current['reform_queue'][fleet]['box'] for fleet in REGISTERED.values()} == {
        fleet: box for box, fleet in REGISTERED.items()
    }
    assert all(box['positions'] for box in current['config']['resources']['boxes'] if box['id'] in REGISTERED)
    layout = current['layout']
    layout['tv'].update(playlist=['plant', 'flow'], explicitPlaylist=True, autoplay=False, progress=True)
    post(page, url, 'layout', {'layout': layout, 'revision': current['revision']})
    page.reload()


def choose_view(page, view):
    toggle = page.locator(f'[data-action="office-view"][data-id="{view}"]')
    toggle.click()
    expect(toggle).to_have_attribute('aria-pressed', 'true')


def assert_queue(queue):
    expect(queue).to_be_visible()
    for box, fleet in REGISTERED.items():
        row = queue.locator(f'.plant-queue-box[data-box="{box}"]')
        expect(row).to_have_count(1)
        expect(row).to_contain_text(fleet)
        for other in set(REGISTERED.values()) - {fleet}:
            expect(row).not_to_contain_text(other)
        expect(row).not_to_contain_text('R3001')
    estimate = queue.locator('.plant-queue-box[data-box="LAVAGEM"] [data-fleet="R3001"]')
    expect(estimate).to_contain_text('Estimativa')


def collapse_queue(page):
    toggle = page.locator(QUEUE_TOGGLE)
    scene = page.locator(SCENE)
    expanded_width = scene.bounding_box()['width']
    expect(toggle).to_have_attribute('aria-expanded', 'true')
    toggle.focus()
    toggle.press('Space')
    expect(toggle).to_be_focused()
    expect(toggle).to_have_attribute('aria-expanded', 'false')
    expect(page.locator(QUEUE)).to_be_hidden()
    page.wait_for_function(
        f"width => document.querySelector('{SCENE}').getBoundingClientRect().width > width + 80",
        arg=expanded_width,
    )


def expand_queue(page):
    toggle = page.locator(QUEUE_TOGGLE)
    expect(toggle).to_have_attribute('aria-expanded', 'false')
    toggle.press('Enter')
    expect(toggle).to_be_focused()
    expect(toggle).to_have_attribute('aria-expanded', 'true')
    assert_queue(page.locator(QUEUE))


def check_workspace(page):
    expect(page.locator(QUEUE)).to_be_hidden()
    choose_view(page, '3d')
    expect(page.locator(SCENE)).to_be_visible()
    queue = page.locator(QUEUE)
    assert_queue(queue)

    link = queue.locator(f'{QUEUE_BOX}[data-id="BOX 1"]')
    expect(link).to_have_count(1)
    link.focus()
    link.press('Enter')
    inspector = page.locator('#office-digital-inspector')
    heading = inspector.get_by_role('heading', name=re.compile(r'^Box 1$', re.I))
    expect(heading).to_be_focused()
    expect(link).to_have_attribute('aria-pressed', 'true')
    expect(inspector.locator('details[open] .office-inspector-queue')).to_contain_text('R1953')
    expect(inspector.locator('details[open] .office-inspector-queue')).not_to_contain_text('R1954')
    expect(page.locator(SCENE)).to_be_visible()
    expect(page.locator('[data-action="office-view"][data-id="3d"]')).to_have_attribute('aria-pressed', 'true')
    inspector.get_by_role('button', name='Limpar', exact=True).click()
    expect(link).to_be_focused()
    expect(link).to_have_attribute('aria-pressed', 'false')
    assert_queue(queue)

    box_filter = page.locator('#office-box-filter')
    box_filter.select_option('BOX 2')
    expect(queue).to_contain_text('R1954')
    expect(queue).not_to_contain_text('R1953')
    expect(link).to_have_count(0)
    box_filter.select_option('')
    search = page.get_by_role('searchbox', name='Buscar frota ou box')
    search.fill('R1953')
    expect(queue).to_contain_text('R1953')
    expect(queue).not_to_contain_text('R1954')
    search.fill('')
    assert_queue(queue)

    choose_view(page, '2d')
    expect(page.locator('#plant2d-host')).to_be_visible()
    expect(queue).to_be_hidden()
    choose_view(page, '3d')
    assert_queue(queue)
    collapse_queue(page)
    page.reload()
    choose_view(page, '3d')
    expect(page.locator(QUEUE_TOGGLE)).to_have_attribute('aria-expanded', 'false')
    expect(queue).to_be_hidden()


def check_plant_resize(page, *, queue_state):
    slide = page.locator('.tv-plant-slide')
    for width, height in PLANT_TV_VIEWPORTS:
        page.set_viewport_size({'width': width, 'height': height})
        expect(slide.locator(SCENE)).to_be_visible()
        page.wait_for_function('''() => {
            const deck = document.querySelector('.tv-deck');
            const slide = deck?.querySelector('.tv-plant-slide');
            return slide && Math.abs(slide.getBoundingClientRect().height - deck.clientHeight) <= 2;
        }''')
        bounds = slide.evaluate(f'''slide => {{
            const frame = slide.getBoundingClientRect();
            const map = slide.querySelector('{SCENE}').getBoundingClientRect();
            const layout = slide.querySelector('.digital-map-layout').getBoundingClientRect();
            const queue = slide.querySelector('{QUEUE}')?.getBoundingClientRect();
            const queueList = slide.querySelector('{QUEUE} .plant-queue-scroll')?.getBoundingClientRect();
            const toggle = slide.querySelector('{QUEUE_TOGGLE}')?.getBoundingClientRect();
            const inside = rect => rect.top >= frame.top - 2 && rect.bottom <= frame.bottom + 2
              && rect.left >= frame.left - 2 && rect.right <= frame.right + 2;
            return {{mapHeight: map.height, queueListHeight: queueList?.height, mapInFrame: inside(map),
                queueInFrame: queue && inside(queue), mapFullWidth: Math.abs(map.width - layout.width) <= 8,
                railInFrame: toggle && inside(toggle) && map.right <= toggle.left + 2,
                railWidth: layout.width - map.width,
                separated: queue && (map.right <= queue.left + 2 || map.bottom <= queue.top + 2),
                overflow: slide.scrollWidth - slide.clientWidth}};
        }}''')
        assert bounds['mapHeight'] >= 100 and bounds['mapInFrame'], (width, height, bounds)
        assert bounds['overflow'] <= 2, (width, height, bounds)
        if queue_state == 'open':
            assert bounds['queueInFrame'] and bounds['separated'], (width, height, bounds)
            assert bounds['queueListHeight'] >= 24, (width, height, bounds)
            assert_queue(slide.locator(QUEUE))
        elif queue_state == 'collapsed':
            assert bounds['railInFrame'] and bounds['railWidth'] <= 65, (width, height, bounds)
            expect(slide.locator(QUEUE)).to_be_hidden()
            expect(slide.locator(QUEUE_TOGGLE)).to_have_attribute('aria-expanded', 'false')
        else:
            assert bounds['mapFullWidth'], (width, height, bounds)
            expect(slide.locator(QUEUE)).to_have_count(0)
            expect(slide.locator(QUEUE_TOGGLE)).to_have_count(0)
        expect(page.locator('#tv-position')).to_have_text('Planta da oficina')


def check_television(page):
    page.locator('[data-action="tv-start"]').first.click()
    expect(page.locator('#tv-position')).to_have_text('Planta da oficina')
    slide = page.locator('.tv-plant-slide')
    queue = slide.locator(QUEUE)
    assert_queue(queue)
    expect(queue.locator('button, a[href], [role="button"]')).to_have_count(0)
    check_plant_resize(page, queue_state='open')
    collapse_queue(page)
    check_plant_resize(page, queue_state='collapsed')
    page.locator('[data-action="tv-next"]').click()
    expect(page.locator('#tv-position')).to_have_text(re.compile(r'^Fluxo do box'))
    page.locator('[data-action="tv-prev"]').click()
    expect(page.locator('#tv-position')).to_have_text('Planta da oficina')
    expect(queue).to_be_hidden()
    page.reload()
    page.locator('[data-action="tv-start"]').first.click()
    expect(page.locator('#tv-position')).to_have_text('Planta da oficina')
    expect(queue).to_be_hidden()
    expand_queue(page)
    click_tv_option(page, '[data-action="tv-exit"]')
    choose_view(page, '3d')
    expect(page.locator(QUEUE)).to_be_hidden()
    expand_queue(page)
    choose_view(page, '2d')
    page.locator('[data-action="tv-start"]').first.click()
    expect(page.locator('#tv-position')).to_have_text('Planta da oficina')
    expect(slide.locator('#plant2d-host')).to_be_visible()
    expect(queue).to_be_hidden()


def hide_tv_queue(page, url):
    current = page.request.get(url + '/api/state').json()
    layout = current['layout']
    layout['tv'].update(playlist=['plant'], explicitPlaylist=True, showPlantQueue=False)
    post(page, url, 'layout', {'layout': layout, 'revision': current['revision']})
    saved = page.request.get(url + '/api/state').json()['layout']['tv']
    assert saved['showPlantQueue'] is False and saved['playlist'] == ['plant'], saved
    page.reload()


def check_hidden_tv_queue(page, url):
    click_tv_option(page, '[data-action="tv-exit"]')
    page.set_viewport_size({'width': 1280, 'height': 720})
    choose_view(page, '3d')
    expect(page.locator(SCENE)).to_be_visible()
    page.evaluate('window.plantFloorLabels.length = 0')
    page.locator('[data-action="tv-start"]').first.click()
    expect(page.locator('#tv-position')).to_have_text('Planta da oficina')
    slide = page.locator('.tv-plant-slide')
    scene = slide.locator(SCENE)
    expect(scene).to_be_visible()
    page.wait_for_function('window.plantFloorLabels.some(label => /em fila/i.test(label))')
    initial_width = scene.bounding_box()['width']

    click_tv_option(page, '[data-action="tv-exit"]')
    hide_tv_queue(page, url)
    choose_view(page, '3d')
    expect(page.locator(SCENE)).to_be_visible()
    assert_queue(page.locator(QUEUE))
    page.evaluate('window.plantFloorLabels.length = 0')
    page.locator('[data-action="tv-start"]').first.click()
    expect(page.locator('#tv-position')).to_have_text('Planta da oficina')
    expect(scene).to_be_visible()
    expect(slide.locator(QUEUE)).to_have_count(0)
    expect(slide.get_by_role('button', name='Fluxo de frotas')).to_have_count(0)
    page.wait_for_function('window.plantFloorLabels.some(label => /box 1/i.test(label))')
    assert not page.evaluate('window.plantFloorLabels.some(label => /em fila/i.test(label))')
    scene_width = scene.bounding_box()['width']
    layout_width = slide.locator('.digital-map-layout').bounding_box()['width']
    assert scene_width > initial_width and abs(scene_width - layout_width) <= 8, (initial_width, scene_width, layout_width)
    check_plant_resize(page, queue_state='disabled')

    page.evaluate('window.plantFloorLabels.length = 0')
    click_tv_option(page, '[data-action="tv-exit"]')
    expect(page.locator(SCENE)).to_be_visible()
    assert_queue(page.locator(QUEUE))
    page.wait_for_function('window.plantFloorLabels.some(label => /em fila/i.test(label))')

    page.set_viewport_size({'width': 390, 'height': 650})
    menu = page.get_by_role('button', name='Alternar menu')
    menu.click()
    page.locator('[data-action="menu-tv-start"]').click()
    expect(page.locator('#tv-position')).to_have_text('Planta da oficina')
    expect(scene).to_be_visible()
    click_tv_option(page, '[data-action="tv-exit"]')
    expect(menu).to_be_focused()


def check_canvas_fallback(browser, url):
    page = browser.new_page(viewport={'width': 897, 'height': 624}, reduced_motion='reduce')
    page.add_init_script('''
        const native = HTMLCanvasElement.prototype.getContext;
        HTMLCanvasElement.prototype.getContext = function (kind, ...options) {
            return kind.startsWith('webgl') ? null : native.call(this, kind, ...options);
        };
    ''')
    login(page, url)
    choose_view(page, '3d')
    canvas = page.locator(SCENE)
    expect(canvas).to_be_visible()
    assert canvas.evaluate('canvas => Boolean(canvas.getContext("2d"))')
    assert_queue(page.locator(QUEUE))
    page.close()


def main():
    server = subprocess.Popen(
        [sys.executable, str(ROOT / 'tests/qa_queue_server.py'), '0', 'queue-review'],
        cwd=ROOT, stdout=subprocess.PIPE, text=True,
    )
    try:
        ready = server.stdout.readline().split()
        assert len(ready) == 2 and ready[0] == 'READY', ready
        url = 'http://127.0.0.1:' + ready[1]
        with sync_playwright() as runner:
            browser = runner.chromium.launch(
                executable_path=os.environ.get('CHROME_PATH', '/usr/bin/chromium'),
                args=['--no-sandbox', '--disable-dev-shm-usage', '--enable-unsafe-swiftshader'],
            )
            page = browser.new_page(viewport={'width': 897, 'height': 624}, reduced_motion='reduce')
            # Os rótulos do piso são gerados como texturas Canvas, sem nós de texto no DOM.
            page.add_init_script('''
                window.plantFloorLabels = [];
                const fillText = CanvasRenderingContext2D.prototype.fillText;
                CanvasRenderingContext2D.prototype.fillText = function(label, ...args) {
                    window.plantFloorLabels.push(String(label));
                    return fillText.call(this, label, ...args);
                };
            ''')
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            login(page, url)
            prepare_queue(page, url)
            check_workspace(page)
            check_television(page)
            check_hidden_tv_queue(page, url)
            check_canvas_fallback(browser, url)
            assert not errors, errors
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)
        server.stdout.close()
    print('Planta 3D: espera real, seleção, filtros, 2D, fila lateral recolhível por teclado, persistência Web/TV, redimensionamento e alternativa Canvas confirmados.')


if __name__ == '__main__':
    main()
