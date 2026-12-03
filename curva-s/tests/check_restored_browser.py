"""Validate the restored main routes and physical chart against a synthetic database."""
import csv
from datetime import datetime, timezone
import os
from pathlib import Path
import socket
import subprocess
import sys

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ROUTES = {
    'executive': 'executive', 'curve': 'curve', 'costs': 'costs', 'actions': 'actions',
    'office': 'office', 'completed': 'completed', 'planning': 'planning', 'week': 'week',
    'gantt': 'gantt', 'summary': 'summary', 'plano-aprovado': 'plano-aprovado',
    'cronograma-reforma': 'week', 'resources': 'resources', 'finance': 'finance',
    'reliability': 'reliability', 'settings': 'settings', 'layout': 'layout', 'plant': 'plant',
    'history': 'history', 'performance': 'performance', 'security': 'performance',
    'settings/usuarios': 'settings', 'settings/boxes': 'settings', 'settings/perigo': 'settings',
}


def navigate(page, origin, route):
    page.goto(origin + '/#' + route)
    expect(page.locator('.workspace')).to_have_attribute('data-page', ROUTES[route])
    page.wait_for_load_state('networkidle')
    expect(page.locator('#content .page-error')).to_have_count(0)


def check_management(page, origin):
    navigate(page, origin, 'executive')
    expect(page.locator('.pcm-exceptions')).to_contain_text('1971', use_inner_text=False)
    page.locator('#executive-filters select[name=group]').select_option('COLHEITA')
    expect(page.locator('.exec-context')).to_contain_text('COLHEITA')
    expect(page.locator('.pcm-exceptions')).not_to_contain_text('1971', use_inner_text=False)

    navigate(page, origin, 'curve')
    chart = page.locator('#chart .chart')
    chart.focus()
    chart.press('Home')
    current = page.locator('#chart .physical-tip strong').text_content()
    scope = page.locator('[data-action=physical-scope][data-id=operational]')
    scope.click()
    expect(scope).to_have_attribute('aria-pressed', 'true')
    expect(scope).to_be_focused()
    expect(page.locator('#chart .physical-tip strong')).to_have_text(current)

    page.locator('.curve-data-table summary').click()
    expect(page.locator('.curve-data-table table')).to_be_visible()
    with page.expect_download() as response:
        page.get_by_role('button', name='Baixar dados em CSV').click()
    with response.value.path().open(encoding='utf-8-sig') as data:
        rows = list(csv.reader(data, delimiter=';'))
    assert rows[0] == ['Escopo', 'Escopo operacional consolidado']
    assert rows[1] == ['Corte', '2026-11-26']
    assert ['Início do período', 'Fim do período', 'Planejado (%)', 'Realizado (%)'] in rows
    assert page.request.get(origin + '/manual-geral.html').ok


def main():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    origin = f'http://127.0.0.1:{port}'
    command = [sys.executable, str(ROOT / 'tests/qa_replan_server.py'), str(port), 'dashboard']
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) as server:
        try:
            assert server.stdout.readline().strip() == 'READY', 'Servidor fictício não iniciou'
            with sync_playwright() as runner:
                browser = runner.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),
                                                 args=['--no-sandbox', '--disable-dev-shm-usage'])
                page = browser.new_page(viewport={'width': 1351, 'height': 850})
                page.add_init_script("localStorage.setItem('curva-oficina-vista','2d')")
                page.clock.set_fixed_time(datetime(2026, 11, 26, 17, tzinfo=timezone.utc))
                page.goto(origin + '/#executive')
                page.locator('#login-user').fill('admin')
                page.locator('#login-password').fill('admin-pass-2026')
                page.locator('.login-submit').click()
                page.locator('#content').wait_for()
                check_management(page, origin)
                print('Chrome: grupo, foco, data, tabela, CSV e manual conferidos.', flush=True)
                for width in (1351, 768, 390, 320):
                    page.set_viewport_size({'width': width, 'height': 850})
                    for route in ROUTES:
                        navigate(page, origin, route)
                        overflow = page.evaluate('document.documentElement.scrollWidth-document.documentElement.clientWidth')
                        assert overflow <= 2, (width, route, overflow)
                    print(f'Chrome: {len(ROUTES)} rotas e variantes a {width} px.', flush=True)
                browser.close()
        finally:
            server.terminate()
            server.wait(timeout=10)


if __name__ == '__main__':
    main()
