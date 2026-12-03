"""Exercita recuperação, filtros e a revisão de critérios com Chromium e uma base descartável."""
import csv
import os
from pathlib import Path
import sys

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from test_reliability_scope_http import ReliabilityScope  # noqa: E402


def check(page, url, fixture):
    page.goto(url + '/#reliability')
    page.locator('#login-user').fill('admin')
    page.locator('#login-password').fill('admin-pass-2026')
    page.locator('.login-submit').click()

    context = page.locator('.rel-model-context')
    expect(context).to_contain_text('Últimos 90 dias')
    expect(page.locator('.rel-model-kpis')).to_contain_text('3 de 5 frotas cadastradas com cálculo')
    expect(page.locator('.rel-model-kpis')).to_contain_text('Cobertura parcial')
    monthly = page.locator('.rel-primary-charts .rel-monthly')
    monthly.locator('.rel-monthly-data > summary').focus()
    page.keyboard.press('Enter')
    expect(monthly.get_by_role('columnheader', name='Exposição')).to_be_visible()
    expect(monthly.locator('.rel-columns')).to_be_hidden()
    expect(monthly.locator('tbody')).to_contain_text('Meta atingida')
    page.keyboard.press('Enter')
    expect(monthly.locator('.rel-columns')).to_be_visible()

    page.locator('[data-rel-preset=custom]').click()
    start = page.locator('[data-rel-date=start]')
    end = page.locator('[data-rel-date=end]')
    start.fill('2026-11-26')
    end.fill('2026-11-20')
    page.locator('[data-rel=apply]').click()
    expect(end).to_have_attribute('aria-invalid', 'true')
    expect(end).to_be_focused()
    expect(start).to_have_value('2026-11-26')
    expect(end).to_have_value('2026-11-20')
    expect(context).to_contain_text('Últimos 90 dias')

    page.route('**/api/reliability', lambda route: route.abort())
    page.locator('[data-rel-preset="15"]').click()
    expect(page.locator('.page-error')).to_contain_text('Resultados da última consulta concluída.')
    expect(context).to_contain_text('Últimos 90 dias')
    expect(page.locator('[data-rel-preset="15"]')).to_have_attribute('aria-pressed', 'true')
    page.evaluate("location.hash = 'actions'")
    page.locator('#reliability-root').wait_for(state='detached')
    page.evaluate("location.hash = 'reliability'")
    expect(page.locator('.page-error')).to_contain_text('Resultados da última consulta concluída.')
    expect(context).to_contain_text('Últimos 90 dias')
    page.unroute('**/api/reliability')
    with page.expect_request(lambda request: request.url.endswith('/api/reliability')) as request:
        page.get_by_role('button', name='Tentar novamente').click()
    assert request.value.post_data_json['preset'] == '15'
    expect(context).to_contain_text('Últimos 15 dias')

    page.get_by_role('button', name='Conferir base do cálculo').click()
    expect(page.locator('.rel-audit')).to_be_focused()
    with page.expect_download() as export:
        page.get_by_role('button', name='Exportar indicadores e bases do cálculo').click()
    with export.value.path().open(encoding='utf-8-sig', newline='') as file:
        rows = list(csv.DictReader(file, delimiter=';'))
    assert rows[-1]['Frotas calculadas no recorte'] == '3'
    assert rows[-1]['Frotas cadastradas no recorte'] == '5'
    assert rows[-1]['Cobertura do recorte'] == 'Cobertura parcial'

    page.locator('.rel-detail > summary').click()
    sort = page.locator('.rel-fleet-page [data-rel-sort]')
    sort.select_option('asc')
    expect(sort).to_be_focused()
    page.locator('.rel-model-ranking [data-rel-fleet="30"]').click()
    expect(page.locator('.rel-fleet-history')).to_be_focused()
    expect(page.locator('.rel-fleet-history')).to_contain_text('OS-30')
    page.get_by_role('button', name='Voltar ao filtro anterior').click()
    expect(page.locator('.rel-fleet-history')).to_have_count(0)
    expect(sort).to_have_value('asc')

    page.locator('.rel-admin > summary').click()
    page.get_by_text('Classificação e vínculos', exact=True).click()
    page.get_by_role('button', name='Adicionar vínculo de O.S.').click()
    row = page.locator('[data-rel-criteria-row=event]')
    row.get_by_role('combobox', name='O.S.', exact=True).fill('OS-30')
    expect(page.locator('#rel-source-orders option[value="OS-30"]')).to_have_count(1)
    row.get_by_role('textbox', name='Identificador do evento').fill('Evento 30')
    page.get_by_role('button', name='Revisar impacto dos critérios').click()
    review = page.locator('[data-rel-criteria-review]')
    expect(review).to_contain_text('Frotas cadastradas com cálculo')
    initial = fixture.request(fixture.admin, 'reliability', {'maintenance': True})[1]
    assert not initial['settings']['failure_events']

    page.route('**/api/reliability', lambda route: route.abort())
    page.get_by_role('button', name='Confirmar e salvar critérios').click()
    expect(page.locator('[data-rel-query-status]')).to_contain_text('Critérios salvos.')
    expect(page.locator('.page-error')).to_be_visible()
    saved = fixture.request(fixture.admin, 'reliability', {'maintenance': True})[1]
    assert saved['settings']['failure_events'] == {'OS-30': 'Evento 30'}
    page.unroute('**/api/reliability')
    page.get_by_role('button', name='Tentar novamente').click()
    expect(page.locator('.page-error')).to_have_count(0)
    expect(row.get_by_role('textbox', name='Identificador do evento')).to_have_value('Evento 30')

    for width in (390,320):
        page.set_viewport_size({'width':width,'height':844})
        page.evaluate("[...document.querySelectorAll('#reliability-root details')].forEach(panel=>{panel.open=true})")
        assert page.evaluate('document.documentElement.scrollWidth === document.documentElement.clientWidth'), width
    page.route('**/api/reliability', lambda route: route.fulfill(status=403, json={'error':'Consulta sem permissão.'}))
    page.locator('[data-rel-preset="7"]').click()
    expect(page.locator('.page-error')).to_contain_text('Consulta sem permissão.')
    expect(context).to_have_count(0)


if __name__ == '__main__':
    fixture = ReliabilityScope()
    try:
        fixture.setUp()
        host, port = fixture.server.server_address
        with sync_playwright() as runner:
            browser = runner.chromium.launch(
                executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),
                args=['--no-sandbox','--disable-dev-shm-usage'],
            )
            page = browser.new_page(viewport={'width':1440,'height':1000})
            page.set_default_timeout(8_000)
            check(page, f'http://{host}:{port}', fixture)
            browser.close()
        print('Chromium: datas, recorte, retry, cobertura, CSV, histórico, revisão de critérios e largura móvel — OK')
    finally:
        fixture.doCleanups()
