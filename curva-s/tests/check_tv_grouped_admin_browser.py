"""Exercita as listas da apresentação da TV na Administração."""
import os
import socket
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright


def check_tv_layout(origin):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=os.environ.get('CHROME_PATH', '/usr/bin/chromium'),
            args=['--no-sandbox', '--disable-dev-shm-usage'],
        )
        page = browser.new_page(viewport={'width': 1366, 'height': 900})
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        headers = {'Origin': origin}
        login = page.request.post(f'{origin}/api/login', headers=headers, data={
            'user': 'admin', 'password': 'admin-pass-2026',
        })
        assert login.ok, login.status
        state = page.request.get(f'{origin}/api/state').json()
        tv = state['layout']['tv']
        tv.update(explicitPlaylist=True, playlist=['executive', 'overview', 'queue'], profiles={
            'tv': {
                'playlist': ['executive', 'executive_groups', 'queue'],
                'schedule': [{'start': '08:00', 'end': '09:00', 'screen': 'executive_groups'}],
            },
        })
        seed = page.request.post(f'{origin}/api/layout', headers=headers, data={
            'layout': state['layout'], 'base': state['layout_base'],
        })
        assert seed.ok, seed.text()

        page.goto(f'{origin}/#layout')
        page.locator('#layout-form').wait_for()
        global_playlist = page.locator('.layout-tv-groups [data-tv-builder="global"]')
        dedicated_profile = page.locator('.tv-admin-profile:has([data-tv-builder="tv"])')
        assert global_playlist.count() == 1
        assert page.locator('.tv-admin-profile .tv-builder').count() == 5
        assert global_playlist.locator('.tv-b-item').evaluate_all('items => items.map(item => item.dataset.tvId)') == [
            'executive', 'overview', 'queue',
        ]

        save = page.locator('[data-action=layout-save]')
        assert save.is_disabled()
        global_playlist.locator('[data-tv-id=overview] [data-tv-b=remove]').click()
        assert save.is_enabled(), 'Editar somente a lista de telas deve habilitar a gravação.'
        global_playlist.locator('[data-tv-id=executive] [data-tv-b=down]').click()
        assert global_playlist.locator('.tv-b-item').first.get_attribute('data-tv-id') == 'queue'
        global_playlist.locator('[data-tv-id=executive] [data-tv-b=up]').click()

        dedicated_profile.locator('summary').click()
        assert dedicated_profile.locator('[name=slot_screen_tv_0]').input_value() == 'executive_groups'
        dedicated_profile.locator('[data-tv-id=executive_groups] [data-tv-b=remove]').click()
        assert dedicated_profile.locator('[name=slot_screen_tv_0]').input_value() == ''
        page.locator('[name=cards_autoQueue]').uncheck()
        plant_queue = page.locator('#layout-tv').get_by_label('Mostrar fila na Planta 3D')
        assert plant_queue.is_checked()
        plant_queue.uncheck()
        cost_groups = page.locator('#layout-tv').get_by_label('Mostrar Grupos e desvios')
        cost_equipment = page.locator('#layout-tv').get_by_label('Mostrar Equipamentos mais caros')
        assert cost_groups.is_checked() and cost_equipment.is_checked()
        cost_groups.uncheck()
        cost_equipment.uncheck()
        save.click()
        page.get_by_text('Layout salvo para todos os usuários.', exact=True).wait_for()

        saved = page.request.get(f'{origin}/api/state').json()['layout']['tv']
        assert saved['explicitPlaylist'] and saved['playlist'] == ['executive', 'queue']
        assert saved['profiles']['tv']['playlist'] == ['executive', 'queue']
        assert not saved['profiles']['tv']['schedule']
        assert not saved['cards']['autoQueue']
        assert saved['showPlantQueue'] is False
        assert saved['showCostGroups'] is False and saved['showCostEquipment'] is False
        page.reload()
        plant_queue.wait_for()
        assert not plant_queue.is_checked()
        assert not cost_groups.is_checked() and not cost_equipment.is_checked()
        assert save.is_disabled()
        plant_queue.check()
        cost_groups.check()
        assert save.is_enabled()
        save.click()
        page.get_by_text('Layout salvo para todos os usuários.', exact=True).wait_for()
        restored = page.request.get(f'{origin}/api/state').json()['layout']['tv']
        assert restored['showPlantQueue'] is True
        assert restored['showCostGroups'] is True and restored['showCostEquipment'] is False
        assert restored['playlist'] == ['executive', 'queue']
        assert not errors, errors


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
    print('Modo TV: ordem global, personalização por perfil, horários, cartões e fila da Planta 3D verificados.')
