"""Cadastros de abertura física e plantão noturno testados no fluxo normal da aplicação."""
from datetime import datetime, timezone
import os
from pathlib import Path
import subprocess
import sys

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PERSON = '390009'


def save(page, button, path):
    with page.expect_response(lambda res: res.request.method == 'POST' and res.url.endswith('/api/' + path)) as result:
        page.locator('#modal-form').get_by_role('button', name=button, exact=True).click()
    assert result.value.ok, result.value.text()
    expect(page.locator('#modal-form')).to_be_hidden()


def test_night_shift(page, url):
    page.clock.set_fixed_time(datetime(2026, 11, 28, 5, 0, tzinfo=timezone.utc))
    page.goto(url + '/#settings/calendario')
    page.locator('#login-user').fill('admin')
    page.locator('#login-password').fill('admin-pass-2026')
    page.locator('.login-submit').click()
    page.get_by_role('button', name='Editar calendário', exact=True).click()
    read_state = lambda: page.request.get(url + '/api/state').json()
    before = read_state()
    opening = page.get_by_role('checkbox', name='Oficina aberta 24 h por dia')
    expect(opening).not_to_be_checked()
    opening.check()
    save(page, 'Salvar calendário', 'config')
    current = read_state()
    calendar = current['config']['calendar']
    assert calendar['open_24h'] is True
    for field in ('shifts', 'weekdays', 'holidays'):
        assert calendar[field] == before['config']['calendar'][field], field
    assert '2026-11-28' in calendar['holidays']
    assert current['config']['resources']['people'] == before['config']['resources']['people']
    assert current['baseline'] == before['baseline']

    page.goto(url + '/#settings/turnos')
    page.get_by_role('button', name='Adicionar turno', exact=True).click()
    page.locator('[name="shift_name"]').fill('Noturno')
    page.locator('[name="shift_scale"]').fill('5x1')
    page.locator('[data-shift-start]').fill('22:00')
    page.locator('[data-shift-end]').fill('06:00')
    expect(page.locator('[data-shift-total]')).to_contain_text('8 h por plantão')
    save(page, 'Cadastrar turno', 'config')
    card = page.locator('.shift-card').filter(has_text='Noturno')
    expect(card).to_contain_text('22:00–06:00 (+1 dia)')
    expect(card).to_contain_text('Escala 5x1')
    expect(card).to_contain_text('Sem executantes vinculados')
    current = read_state()
    assert current['config']['resources']['people'] == before['config']['resources']['people']
    shift_id = next(shift['id'] for shift in current['config']['shift_catalog'] if shift['name'] == 'Noturno')

    page.goto(url + '/#settings/equipes')
    page.get_by_role('button', name='Ver os executantes da equipe EQUIPE CALDEIRARIA').click()
    page.get_by_role('button', name='Editar executante ' + PERSON).click()
    form = page.locator('#modal-form')
    expect(form.locator('[name="person_shift"]')).to_have_value('office')
    expect(form.locator('[name="cycle_start"]')).to_be_hidden()
    form.locator('[name="person_shift"]').select_option('shift:' + shift_id)
    expect(form.locator('[data-person-shift-preview]')).to_contain_text('22:00–06:00 (+1 dia)')
    expect(form.locator('[data-person-shift-scale]')).to_contain_text('5x1')
    expect(form.locator('[name="scale"]')).to_be_hidden()
    expect(form.locator('[name="scale"]')).to_be_disabled()
    expect(form.locator('[name="cycle_start"]')).to_be_visible()
    expect(form.locator('[name="cycle_start"]')).to_have_attribute('required', '')
    form.locator('[name="cycle_start"]').fill('2026-11-23')
    assert form.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    save(page, 'Salvar executante', 'config')
    people = {row['id']:row for row in read_state()['config']['resources']['people']}
    assert people[PERSON]['shifts'] == [['22:00', '06:00']]
    assert people[PERSON]['scale'] == '5x1' and people[PERSON]['cycle_start'] == '2026-11-23'
    assert all(people[row['id']] == row for row in before['config']['resources']['people'] if row['id'] != PERSON)
    page.reload()
    page.get_by_role('button', name='Ver os executantes da equipe EQUIPE CALDEIRARIA').click()
    page.get_by_role('button', name='Editar executante ' + PERSON).click()
    expect(form.locator('[name="person_shift"]')).to_have_value('shift:' + shift_id)
    expect(form.locator('[data-person-shift-scale]')).to_contain_text('5x1')
    expect(form.locator('[name="scale"]')).to_be_hidden()
    expect(form.locator('[name="cycle_start"]')).to_have_value('2026-11-23')

    page.goto(url + '/#office')
    page.locator('#office-workspace button[data-kind="queue_enqueue"]').click()
    form.locator('[name="queue_fleet"]').select_option('R3001')
    form.locator('[name="queue_box"]').select_option('LAVAGEM')
    save(page, 'Registrar espera', 'reform-queue')
    expect(page.locator('#office-decision-list [data-action="office-decide-entry"][data-id="R3001"]')).to_be_visible()
    queue = read_state()['box_admission']['LAVAGEM']['operational']
    candidate = next(entry for entry in queue if entry['fleet'] == 'R3001')
    assert candidate['can_enter'], candidate
    assert PERSON in candidate['staff_people'], candidate

    page.goto(url + '/#settings/turnos')
    card.get_by_role('button', name='Editar turno', exact=True).click()
    expect(form.locator('.shift-impact')).to_contain_text('Alterações de horários ou escala valem para todos os vínculos')
    form.locator('[name="shift_scale"]').fill('')
    save(page, 'Salvar turno', 'config')
    config = read_state()['config']
    assert 'scale' not in next(shift for shift in config['shift_catalog'] if shift['id'] == shift_id)
    person = next(row for row in config['resources']['people'] if row['id'] == PERSON)
    assert person['scale'] == '5x1' and person['cycle_start'] == '2026-11-23'


def main():
    server = subprocess.Popen(
        [sys.executable, str(ROOT / 'tests' / 'qa_queue_server.py'), '0', 'queue-review', 'night-shift'],
        cwd=ROOT, stdout=subprocess.PIPE, text=True,
    )
    try:
        ready = server.stdout.readline().split()
        assert len(ready) == 2 and ready[0] == 'READY', ready
        with sync_playwright() as runner:
            browser = runner.chromium.launch(
                executable_path=os.environ.get('CHROME_PATH', '/usr/bin/chromium'),
                args=['--no-sandbox', '--disable-dev-shm-usage'],
            )
            page = browser.new_page(viewport={'width': 390, 'height': 844}, locale='pt-BR')
            page.on('pageerror', lambda error: print(error, file=sys.stderr))
            test_night_shift(page, 'http://127.0.0.1:' + ready[1])
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)
        server.stdout.close()
    print('Abertura física independente e turno 5x1 de sexta a sábado verificados no Chromium.')


if __name__ == '__main__':
    main()
