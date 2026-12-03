"""The administrator can save and restore UI visibility using the regular screens."""
from pathlib import Path
import subprocess
import sys

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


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
                executable_path='/usr/bin/chromium',
                args=['--no-sandbox', '--disable-dev-shm-usage'],
            )
            page = browser.new_page(viewport={'width': 390, 'height': 844}, locale='pt-BR')
            page.goto(url + '/#settings/exibicao')
            page.locator('#login-user').fill('admin')
            page.locator('#login-password').fill('admin-pass-2026')
            page.locator('.login-submit').click()
            form = page.locator('#display-options-form')
            expect(form).to_be_visible()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
            form.locator('[data-display-option="office-plant-2d"]').select_option('hide')
            form.locator('[name="display_page"]').select_option('curve')
            form.locator('[name="display_role"]').select_option('gestor')
            form.locator('[data-display-option="graph"]').select_option('hide')
            form.locator('.display-menu-options summary').click()
            form.locator('input[name="display_menu_gantt"]').uncheck()
            with page.expect_response(lambda res: res.url.endswith('/api/layout') and res.request.method == 'POST') as pending:
                form.get_by_role('button', name='Salvar exibição').click()
            assert pending.value.ok, pending.value.text()
            expect(form.get_by_role('button', name='Salvar exibição')).to_be_disabled()
            current = page.request.get(url + '/api/state').json()
            assert current['layout']['page_content']['geral']['office']['office-plant-2d'] is False
            assert current['layout']['page_content']['gestor']['curve']['graph'] is False
            assert current['layout']['optional_modules']['gantt'] is False
            assert 'gantt' in current['pages'], 'Menu visibility must preserve authorization'
            page.goto(url + '/#office')
            expect(page.locator('[data-action="office-view"][data-id="boxes"]')).to_be_visible()
            expect(page.locator('[data-action="office-view"][data-id="2d"]')).to_have_count(0)
            expect(page.locator('[data-action="office-view"][data-id="3d"]')).to_be_visible()
            page.goto(url + '/#gantt')
            expect(page.locator('[data-page="gantt"]')).to_be_visible()
            expect(page.locator('.sidebar a[href="#gantt"]')).to_have_count(0)
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)
        server.stdout.close()
    print('Exibição salva por perfil, planta 2D oculta e acesso direto preservado.')

if __name__ == '__main__':
    main()
