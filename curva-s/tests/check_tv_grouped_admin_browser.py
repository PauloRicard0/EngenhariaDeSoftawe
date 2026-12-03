"""Exercita as três áreas do Layout e a configuração da TV na Administração."""
from datetime import datetime, timezone
import os
import socket
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def order(builder):
    return builder.locator('.tv-b-item').evaluate_all('items => items.map(item => item.dataset.tvId)')


def open_options(container, label):
    summary = container.locator('details.tv-layout-options > summary').filter(has_text=label)
    summary.click()
    expect(summary.locator('..')).to_have_attribute('open', '')


def assert_width(pane, width):
    geometry = pane.evaluate('node => ({right:node.getBoundingClientRect().right, '
                             'left:node.getBoundingClientRect().left, overflow:node.scrollWidth-node.clientWidth})')
    assert geometry['left'] >= -1 and geometry['right'] <= width + 1 and geometry['overflow'] <= 1, geometry


def exercise_editor(page, origin, width):
    errors = []
    posts = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda request: posts.append(request.url) if
            request.method == 'POST' and request.url.endswith('/api/layout') else None)
    page.clock.set_fixed_time(datetime(2026, 12, 2, 15, tzinfo=timezone.utc))
    headers = {'Origin': origin}
    login = page.request.post(f'{origin}/api/login', headers=headers, data={
        'user': 'admin', 'password': 'admin-pass-2026',
    })
    assert login.ok, login.status
    state = page.request.get(f'{origin}/api/state').json()
    layout = state['layout']
    layout['refresh'] = 35
    layout['page_texts']['curve'] = {'title': 'Curva do teste'}
    tv = layout['tv']
    tv.update(explicitPlaylist=True, autoplay=False, clock=False, showPlantQueue=True, showCostGroups=True,
              showCostEquipment=True, playlist=['executive', 'overview', 'queue'], profiles={
        'tv': {
            'playlist': ['executive', 'executive_groups', 'queue'],
            'durations': {'queue': 31},
            'autoplay': False,
            'schedule': [
                {'start': '08:00', 'end': '09:00', 'screen': 'executive_groups'},
                {'start': '22:00', 'end': '02:00', 'screen': 'queue'},
            ],
        },
    })
    tv['cards']['autoQueue'] = True
    seed = page.request.post(f'{origin}/api/layout', headers=headers, data={
        'layout': layout, 'base': state['layout_base'],
    })
    assert seed.ok, seed.text()

    page.goto(f'{origin}/#layout')
    area_button = {key: page.locator(f'[data-action=layout-area][data-id={key}]')
                   for key in ('tv', 'appearance', 'screens')}
    visible_areas = page.locator('[data-layout-area-panel]:visible')
    appearance = page.locator('[data-layout-area-panel=appearance]')
    screens = page.locator('[data-layout-area-panel=screens]')
    sample = page.locator('.layout-preview')
    save = page.locator('[data-action=layout-save]')
    expect(visible_areas).to_have_count(1)
    expect(visible_areas).to_have_attribute('data-layout-area-panel', 'tv')
    expect(sample).to_be_hidden()
    expect(save).to_be_disabled()

    area_button['appearance'].click()
    expect(visible_areas).to_have_attribute('data-layout-area-panel', 'appearance')
    expect(appearance.locator('.layout-preview')).to_be_visible()
    assert_width(appearance, width)
    refresh_section = appearance.locator('#layout-atualizacao')
    page.locator('[data-action=layout-jump][data-id=atualizacao]').click()
    expect(refresh_section).to_be_focused()
    refresh = refresh_section.locator('[name=refresh]')
    expect(refresh).to_have_value('35')
    area_button['screens'].click()
    expect(visible_areas).to_have_attribute('data-layout-area-panel', 'screens')
    expect(sample).to_be_hidden()
    assert_width(screens, width)
    expect(save).to_be_disabled()

    area_button['tv'].click()
    expect(visible_areas).to_have_attribute('data-layout-area-panel', 'tv')
    expect(sample).to_be_hidden()

    tv_section = page.locator('#layout-tv')
    scope = tv_section.locator('select[data-tv-scope]')
    scope.wait_for()
    scope.scroll_into_view_if_needed()
    global_playlist = tv_section.locator('.layout-tv-groups [data-tv-builder=global]')
    dedicated_profile = tv_section.locator('.tv-admin-profile:has([data-tv-builder=tv])')
    profile_playlist = dedicated_profile.locator('[data-tv-builder=tv]')
    visible_builders = tv_section.locator('[data-tv-builder]:visible')
    assert tv_section.locator('.tv-admin-profile [data-tv-builder]').count() == 5
    expect(scope).to_have_value('global')
    expect(visible_builders).to_have_count(1)
    expect(visible_builders).to_have_attribute('data-tv-builder', 'global')
    assert order(global_playlist) == ['executive', 'overview', 'queue']
    assert_width(tv_section, width)
    assert_width(global_playlist, width)

    scope.select_option('tv')
    expect(visible_builders).to_have_attribute('data-tv-builder', 'tv')
    scope.select_option('global')
    expect(save).to_be_disabled()
    search = global_playlist.locator('input[data-tv-search]')
    catalog_section = global_playlist.locator('[data-tv-catalogue]')
    search.fill('sem correspondência QA')
    expect(catalog_section.locator('[data-tv-b=add]:visible')).to_have_count(0)
    search.fill('')
    expect(save).to_be_disabled()

    area_button['appearance'].click()
    refresh.press('ArrowRight')
    expect(refresh).to_have_value('40')
    area_button['screens'].click()
    title = screens.locator('[name=copy_title_curve]')
    if title.is_hidden():
        title.locator('xpath=ancestor::details[1]/summary').click()
    expect(title).to_have_value('Curva do teste')
    title.fill('Curva S de homologação')
    area_button['tv'].click()
    expect(visible_areas).to_have_attribute('data-layout-area-panel', 'tv')
    expect(refresh).to_have_value('40')
    expect(title).to_have_value('Curva S de homologação')
    expect(save).to_be_enabled()

    global_playlist.locator('[data-tv-id=overview] [data-tv-b=remove]').click()
    expect(save).to_be_enabled()
    global_playlist.locator('[data-tv-id=executive] [data-tv-b=down]').press('Enter')
    assert order(global_playlist) == ['queue', 'executive']
    if width > 390:
        source = global_playlist.locator('.tv-b-item[data-tv-id=executive] .tv-b-handle')
        target = global_playlist.locator('.tv-b-item[data-tv-id=queue]')
        source.drag_to(target, target_position={'x': 20, 'y': 3})
    else:
        global_playlist.locator('[data-tv-id=executive] [data-tv-b=up]').press('Enter')
    assert order(global_playlist) == ['executive', 'queue']

    assert catalog_section.locator('.tv-b-group:visible').count() > 1
    assert catalog_section.evaluate('''node => ['auto','scroll'].includes(getComputedStyle(node).overflowY) &&
      node.scrollHeight > node.clientHeight + 1''')
    search.fill('CONFIABILIDADE')
    expect(catalog_section.locator('[data-tv-b=add]:visible')).to_have_count(1)
    catalog_section.locator('[data-tv-b=add][data-tv-id=reliability]').click()
    assert order(global_playlist) == ['executive', 'queue', 'reliability']
    assert_width(global_playlist, width)

    scope.select_option('tv')
    expect(visible_builders).to_have_count(1)
    expect(visible_builders).to_have_attribute('data-tv-builder', 'tv')
    expect(global_playlist).to_be_hidden()
    find_duration = profile_playlist.locator('[name=time_tv_queue]')
    expect(find_duration).to_have_value('31')
    find_duration.fill('42')
    open_options(dedicated_profile, 'Horários especiais')
    expect(dedicated_profile.locator('[name=slot_screen_tv_0]')).to_have_value('executive_groups')
    profile_playlist.locator('[data-tv-id=executive_groups] [data-tv-b=remove]').click()
    expect(dedicated_profile.locator('[name=slot_screen_tv_0]')).to_have_value('')
    expect(dedicated_profile.locator('[name=slot_screen_tv_1]')).to_have_value('queue')
    profile_playlist.locator('[data-tv-id=queue] [data-tv-b=up]').press('Enter')
    assert order(profile_playlist) == ['queue', 'executive']
    assert_width(profile_playlist, width)

    scope.select_option('gestor')
    manager_profile = tv_section.locator('.tv-admin-profile:has([data-tv-builder=gestor])')
    expect(manager_profile).to_be_visible()
    expect(manager_profile.locator('[name=profile_gestor]')).not_to_be_checked()
    expect(manager_profile.locator('[data-tv-inherited]')).to_be_visible()
    expect(manager_profile.locator('[data-tv-profile-settings]')).to_be_hidden()
    expect(dedicated_profile).to_be_hidden()
    scope.select_option('global')
    assert order(global_playlist) == ['executive', 'queue', 'reliability']
    scope.select_option('tv')
    assert order(profile_playlist) == ['queue', 'executive']
    expect(find_duration).to_have_value('42')
    expect(dedicated_profile.locator('[name=slot_screen_tv_0]')).to_have_value('')
    expect(dedicated_profile.locator('[name=slot_screen_tv_1]')).to_have_value('queue')

    find_duration.fill('301')
    scope.select_option('global')
    area_button['appearance'].click()
    save.click()
    expect(visible_areas).to_have_attribute('data-layout-area-panel', 'tv')
    expect(scope).to_have_value('tv')
    expect(find_duration).to_be_focused()
    assert find_duration.evaluate('control => control.validity.rangeOverflow')
    assert not posts, posts
    find_duration.fill('42')

    preview = dedicated_profile.locator('[data-action=tv-preview][data-id=tv]')
    preview.click()
    expect(page.locator('#shell.tv-mode')).to_be_visible()
    expect(page.locator('.tv-deck [data-tv-section=queue]').first).to_be_visible()
    unchanged = page.request.get(f'{origin}/api/state').json()['layout']
    assert unchanged['tv']['profiles']['tv']['playlist'] == ['executive', 'executive_groups', 'queue']
    assert unchanged['tv']['profiles']['tv']['durations']['queue'] == 31
    assert unchanged['refresh'] == 35 and unchanged['page_texts']['curve']['title'] == 'Curva do teste'
    exit_preview = page.locator('[data-action=tv-exit]')
    menu = page.locator('[data-tv-options-toggle]')
    if exit_preview.is_hidden() and menu.count():
        menu.click()
    exit_preview.click()
    expect(visible_areas).to_have_attribute('data-layout-area-panel', 'tv')
    expect(scope).to_have_value('tv')
    expect(preview).to_be_in_viewport(ratio=0.5)
    expect(find_duration).to_have_value('42')
    assert order(profile_playlist) == ['queue', 'executive']

    scope.select_option('global')
    open_options(tv_section, 'Exibição e rotação')
    plant_queue = tv_section.get_by_label('Mostrar fila na Planta 3D')
    cost_groups = tv_section.get_by_label('Mostrar Grupos e desvios')
    cost_equipment = tv_section.get_by_label('Mostrar Equipamentos mais caros')
    tv_clock = tv_section.locator('[name=tv_clock]')
    expect(tv_clock).to_be_visible()
    expect(tv_clock).not_to_be_checked()
    expect(plant_queue).to_be_checked()
    expect(cost_groups).to_be_checked()
    expect(cost_equipment).to_be_checked()
    plant_queue.uncheck()
    cost_groups.uncheck()
    cost_equipment.uncheck()
    card_limit = page.locator('[name=cards_autoQueue]')
    expect(card_limit).to_be_hidden()
    page.locator('#layout-cards summary').first.click()
    card_limit.uncheck()
    area_button['screens'].click()
    expect(title).to_have_value('Curva S de homologação')
    previous_form = page.locator('#layout-form').element_handle()
    save.click()
    page.get_by_text('Layout salvo para todos os usuários.', exact=True).wait_for()
    page.wait_for_function('form => !form.isConnected', arg=previous_form)
    expect(visible_areas).to_have_attribute('data-layout-area-panel', 'screens')

    saved_layout = page.request.get(f'{origin}/api/state').json()['layout']
    assert saved_layout['refresh'] == 40
    assert saved_layout['page_texts']['curve']['title'] == 'Curva S de homologação'
    saved = saved_layout['tv']
    assert saved['clock'] is False
    assert saved['explicitPlaylist'] and saved['playlist'] == ['executive', 'queue', 'reliability']
    assert saved['profiles']['tv']['playlist'] == ['queue', 'executive']
    assert saved['profiles']['tv']['durations']['queue'] == 42
    assert saved['profiles']['tv']['schedule'] == [{'start': '22:00', 'end': '02:00', 'screen': 'queue'}]
    assert not saved['cards']['autoQueue']
    assert saved['showPlantQueue'] is False
    assert saved['showCostGroups'] is False and saved['showCostEquipment'] is False

    page.reload()
    area_button['tv'].click()
    scope.select_option('global')
    expect(plant_queue).to_be_hidden()
    open_options(tv_section, 'Exibição e rotação')
    expect(plant_queue).not_to_be_checked()
    expect(cost_groups).not_to_be_checked()
    expect(cost_equipment).not_to_be_checked()
    expect(save).to_be_disabled()
    plant_queue.check()
    cost_groups.check()
    expect(save).to_be_enabled()
    save.click()
    page.get_by_text('Layout salvo para todos os usuários.', exact=True).wait_for()
    restored_layout = page.request.get(f'{origin}/api/state').json()['layout']
    assert restored_layout['refresh'] == saved_layout['refresh']
    assert restored_layout['page_texts'] == saved_layout['page_texts']
    restored = restored_layout['tv']
    assert restored['clock'] is False
    assert restored['showPlantQueue'] is True
    assert restored['showCostGroups'] is True and restored['showCostEquipment'] is False
    assert restored['playlist'] == saved['playlist']
    assert restored['profiles'] == saved['profiles']
    assert not errors, errors


def check_tv_layout(origin):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=os.environ.get('CHROME_PATH', '/usr/bin/chromium'),
            args=['--no-sandbox', '--disable-dev-shm-usage'],
        )
        for width, height in ((1366, 900), (390, 844)):
            page = browser.new_page(viewport={'width': width, 'height': height}, reduced_motion='reduce')
            page.set_default_timeout(8_000)
            exercise_editor(page, origin, width)
            page.close()
        restricted = browser.new_page(viewport={'width': 390, 'height': 844})
        headers = {'Origin': origin}
        login = restricted.request.post(f'{origin}/api/login', headers=headers, data={
            'user': 'editor', 'password': 'editor-pass-2026',
        })
        assert login.ok, login.status
        denied = restricted.request.post(f'{origin}/api/layout', headers=headers, data={'layout': {}})
        assert denied.status == 403, denied.status
        restricted.goto(f'{origin}/#layout')
        restricted.locator('#shell').wait_for()
        expect(restricted.locator('[data-action=layout-save]')).to_have_count(0)
        browser.close()


if __name__ == '__main__':
    fixture = Path(__file__).with_name('qa_queue_server.py')
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    with subprocess.Popen(
        [sys.executable, str(fixture), str(port)], stdout=subprocess.PIPE, text=True
    ) as server:
        try:
            assert server.stdout.readline().strip() == 'READY', 'O servidor de teste não iniciou.'
            check_tv_layout(f'http://127.0.0.1:{port}')
        finally:
            server.terminate()
    print('Layout: três áreas, rascunho compartilhado, programação de TV e permissões verificados em 1366 e 390 px.')
