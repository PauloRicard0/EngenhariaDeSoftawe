"""Regressão da fila e da confirmação física em uma base local de demonstração."""
from datetime import datetime, timezone
import os
from pathlib import Path
import subprocess
import sys

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]

def open_flow(page, url, account=None):
    page.clock.set_fixed_time(datetime(2026, 11, 26, 17, 0, tzinfo=timezone.utc))
    page.goto(url + "/#office")
    if account:
        page.locator("#login-user").fill(account[0])
        page.locator("#login-password").fill(account[1])
        page.locator(".login-submit").click()
    page.locator('[data-action="office-view"][data-id="movements"]').click()
    flow = page.locator(".office-flow-panel")
    flow.wait_for()
    return flow

def open_card(flow, box, fleet):
    row = flow.locator(f'.flow-row[data-box="{box}"]')
    opener = row.locator(".flow-box-name[aria-pressed=false]")
    if opener.count():
        opener.click()
    card = row.locator(f'.flow-fleet[data-fleet="{fleet}"]')
    fold = card.locator(".flow-fleet-more:not([open]) > summary")
    if fold.count():
        fold.click()
    return card

def test_workspace(context, url):
    page = context.new_page()
    page.clock.set_fixed_time(datetime(2026, 11, 26, 17, 0, tzinfo=timezone.utc))
    page.goto(url + "/#office")
    page.locator("#login-user").fill("admin")
    page.locator("#login-password").fill("admin-pass-2026")
    page.locator(".login-submit").click()
    expect(page.locator("#office-boxes")).to_be_visible()
    expect(page.locator("#office-scene")).to_have_count(0)
    query = page.get_by_role("searchbox", name="Buscar frota ou box")
    query.fill("r100")
    expect(page.locator("#office-workspace-result")).to_have_text("1 box encontrado")
    query.press("Enter")
    expect(page.locator("#office-box-detail-title")).to_be_focused()
    expect(page.locator("#office-box-detail")).to_contain_text("R100")
    page.locator("#office-box-filter").select_option("BOX 1")
    for view in ["2d", "3d", "movements", "boxes"]:
        control = page.locator(f'[data-action="office-view"][data-id="{view}"]')
        control.focus()
        control.press("Space")
        expect(control).to_have_attribute("aria-pressed", "true")
        expect(control).to_be_focused()
        expect(query).to_have_value("r100")
        expect(page.locator("#office-box-filter")).to_have_value("BOX 1")
    expect(page.locator("#office-box-detail")).to_contain_text("R100")
    print("Oficina abre em Boxes, aceita teclado e mantém busca, filtro e seleção nas quatro visões")

def test_queue(context, url):
    page = context.new_page()
    flow = open_flow(page, url, ("admin", "admin-pass-2026"))
    toggle = flow.locator('button[data-action="reform-queue"][data-kind="queue_enqueue"]').first
    toggle.click()
    form = page.locator("#modal-form")
    fleet = form.locator('[name=queue_fleet]')
    box = form.locator('[name=queue_box]')
    note = form.locator('[name=queue_reason]')
    save = form.locator('button.primary')
    expect(fleet).to_have_value("")
    fleet.select_option("R1953")
    expect(form.locator('.queue-consequence')).to_contain_text("aparece por previsão")
    expect(box).to_have_value("")
    box.select_option("BOX 1")
    note.fill("Rascunho mantido por frota")
    fleet.select_option("R1954")
    expect(note).to_have_value("")
    fleet.select_option("R1953")
    expect(note).to_have_value("Rascunho mantido por frota")
    expect(box).to_have_value("BOX 1")
    assert save.bounding_box()["y"] + save.bounding_box()["height"] <= 844
    save.click()
    expect(form).to_be_hidden()
    toggle.click()
    assert "R1953" not in fleet.locator("option").evaluate_all("(items)=>items.map(item=>item.value)")
    page.keyboard.press("Escape")
    card = open_card(flow, "BOX 1", "R1953")
    card.get_by_role("button", name="Alterar espera", exact=True).click()
    expect(box).to_have_value("BOX 1")
    note.fill("Rascunho da aba inicial")
    other = context.new_page()
    second_flow = open_flow(other, url)
    second_card = open_card(second_flow, "BOX 1", "R1953")
    second_card.get_by_role("button", name="Alterar espera", exact=True).click()
    other_form = other.locator("#modal-form")
    other_form.locator('[name=queue_reason]').fill("Nova observação do servidor")
    other_form.locator('button.primary').click()
    expect(other_form).to_be_hidden()
    save.click()
    panel = form.locator('.queue-conflict')
    expect(panel).to_contain_text("Rascunho da aba inicial")
    expect(panel).to_contain_text("Nova observação do servidor")
    expect(save).to_be_hidden()
    panel.get_by_role("button", name="Revisar com o registro atual").click()
    expect(note).to_have_value("Rascunho da aba inicial")
    save.click()
    expect(form).to_be_hidden()
    print("Formulário móvel e conflito em duas abas passaram")

def test_entry(context, url):
    page = context.new_page()
    page.set_viewport_size({"width": 1440, "height": 1000})
    flow = open_flow(page, url, ("fila-limitada", "fila-limitada-2026"))
    state = page.request.get(url + "/api/state").json()
    assert state["scope"]
    assert not {"approve", "entry_approve"}.intersection(state["grants"])
    assert not {"R100", "R101"}.intersection(state["positions"])
    assert state["box_admission"]["BOX 1"]["free_slots"] is None
    assert "R5550" not in state.get("reform_queue_followup", {})
    expect(flow.get_by_text("R100", exact=True)).to_have_count(0)
    expect(page.locator('[data-followup-fleet="R5550"]')).to_have_count(0)
    full = open_card(flow, "BOX 1", "R1953")
    expect(full.locator('button[data-action="box-enter"]')).to_have_count(0)
    page.locator('[data-action="office-view"][data-id="boxes"]').click()
    page.locator('#office-workspace button[data-kind="queue_enqueue"]').click()
    form = page.locator("#modal-form")
    form.locator('[name="queue_fleet"]').select_option("R3001")
    form.locator('[name="queue_box"]').select_option("LAVAGEM")
    form.get_by_role("button", name="Registrar espera", exact=True).click()
    expect(form).to_be_hidden()
    action = page.locator('#office-decision-list button[data-action="office-decide-entry"][data-id="R3001"]')
    action.focus()
    action.press("Enter")
    dialog = page.locator('dialog.detail-drawer')
    expect(dialog).to_contain_text("Frota R3001")
    expect(dialog).to_contain_text("Lavagem")
    dialog.get_by_role("checkbox", name="Confirmo que a frota chegou").check()
    writes = []
    page.on("request", lambda req: writes.append(req.post_data_json) if req.method == "POST" and req.url.endswith("/api/location") else None)
    page.route("**/api/state", lambda route: route.abort())
    dialog.get_by_role("button", name="Registrar somente a entrada", exact=True).click()
    receipt = page.locator("#pcm-operation-feedback")
    expect(receipt).to_contain_text("Entrada da frota R3001 registrada em Lavagem")
    expect(receipt).to_contain_text("A gravação já foi confirmada")
    assert len(writes) == 1 and writes[0]["entry_activity"] == "R3001|1"
    page.unroute("**/api/state")
    receipt.get_by_role("button", name="Atualizar a tela").click()
    expect(receipt).to_have_count(0)
    assert len(writes) == 1
    state = page.request.get(url + "/api/state").json()
    assert state["positions"]["R3001"]["box"] == "LAVAGEM"
    assert not state["actual"].get("R3001|1")
    print("Box cheio sem ação e entrada gravada com erro de leitura passaram")

def test_pointing(context, url):
    page = context.new_page()
    page.clock.set_fixed_time(datetime(2026, 11, 26, 17, 0, tzinfo=timezone.utc))
    page.goto(url + "/#actions")
    page.locator("#login-user").fill("admin")
    page.locator("#login-password").fill("admin-pass-2026")
    page.locator(".login-submit").click()
    page.locator('.action-fleet-toggle[data-id="R3001"]').click()
    def open_pointing():
        page.locator('.stage-card[data-activity="R3001|1"] [data-action="maintenance-manage"]').click()
        page.get_by_role("button", name="Editar registro", exact=True).click()
    open_pointing()
    editor = page.locator(".actual-compact-editor")
    select_action = editor.locator('[name="pointing_action"]')
    expect(select_action).to_have_value("start")
    select_action.select_option("record")
    editor.locator("[name=actual_start_time]").fill("13:23")
    select_action.select_option("start")
    select_action.select_option("record")
    expect(editor.locator("[name=actual_start_time]")).to_have_value("13:23")
    editor.locator(".actual-compact-fold > summary").last.click()
    for width, height in [(320, 460), (390, 844), (768, 900)]:
        page.set_viewport_size({"width": width, "height": height})
        result = editor.evaluate("""form => {
            const scroll=form.querySelector('.actual-compact-scroll');
            const action=form.querySelector('button[type=submit]').getBoundingClientRect();
            return {fits:action.bottom<=innerHeight && action.right<=innerWidth,
                    noOverflow:scroll.scrollWidth<=scroll.clientWidth+1,
                    scrolls:scroll.scrollHeight>scroll.clientHeight};
        }""")
        assert result["fits"] and result["noOverflow"], (width, result)
        if width == 320:
            assert result["scrolls"], result
    page.set_viewport_size({"width": 390, "height": 844})
    keyboard = editor.evaluate("""form => {
        Object.defineProperty(visualViewport,'height',{value:280,configurable:true});
        visualViewport.dispatchEvent(new Event('resize'));
        const fits=form.querySelector('button[type=submit]').getBoundingClientRect().bottom<=280;
        delete visualViewport.height;
        visualViewport.dispatchEvent(new Event('resize'));
        return fits;
    }""")
    assert keyboard, "A confirmação ficou coberta quando a área visível diminuiu"
    select_action.select_option("start")
    editor.locator('[name="confirm_start_roster"]').check()
    with page.expect_response(lambda res: res.request.method == "POST" and res.url.endswith("/api/actual")) as started:
        editor.get_by_role("button", name="Confirmar início", exact=True).click()
    assert started.value.ok, started.value.text()
    expect(editor).to_be_hidden()
    open_pointing()
    select_action.select_option("pause")
    expect(editor.locator('input[name="pause_presence"][value="keep"]')).to_be_checked()
    expect(editor.locator('[name="os"]')).to_have_count(0)
    editor.locator('[name="pause_reason"]').select_option(index=1)
    with page.expect_response(lambda res: res.request.method == "POST" and res.url.endswith("/api/actual")) as paused:
        editor.get_by_role("button", name="Confirmar pausa", exact=True).click()
    assert paused.value.ok, paused.value.text()
    state = page.request.get(url + "/api/state").json()
    assert state["actual"]["R3001|1"]["paused"] and state["positions"]["R3001"]["box"] == "LAVAGEM"
    print("Modelo 1 mantém confirmação em 320, 390 e 768 px, preserva rascunho e grava início e pausa sem liberar o box")

def test_followup(context, url):
    page = context.new_page()
    open_flow(page, url, ("admin", "admin-pass-2026"))
    read_state = lambda: page.request.get(url + "/api/state").json()
    before = read_state()
    record = before["reform_queue_followup"]["R5550"]
    assert record["activity"] == "R5550|5" and record["box"] == "LAVAGEM", record
    assert "queued_at" not in record and "R5550" not in before["reform_queue"]
    assert "R5550" not in before["positions"] and "R5550|5" not in before["actual"]
    followup = page.locator("#office-queue-followup")
    if followup.get_attribute("open") is None:
        followup.locator("summary").click()
    parked = followup.locator('[data-followup-fleet="R101"]')
    expect(parked).to_contain_text("Em um box")
    expect(parked.get_by_role("button", name="Registrar espera", exact=False)).to_have_count(0)
    row = followup.locator('[data-followup-fleet="R5550"]')
    expect(row).to_contain_text("Etapa 5")
    expect(row).to_contain_text("Lavagem")
    row.get_by_role("button", name="Registrar espera da frota R5550").click()
    form = page.locator("#modal-form")
    expect(form.locator('[name=queue_activity]')).to_have_value("R5550|5")
    expect(form.locator('[name=queue_box]')).to_have_value("LAVAGEM")
    form.locator("button.primary").click()
    expect(form).to_be_hidden()
    expect(row).to_have_count(0)
    after = read_state()
    assert "R5550" not in after["reform_queue_followup"]
    queue = after["reform_queue"]["R5550"]
    assert queue["activity"] == "R5550|5" and queue["box"] == "LAVAGEM" and queue["queued_at"], queue
    assert "R5550" not in after["positions"] and "R5550|5" not in after["actual"]
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    print("Reforma legada 1–4 concluída apareceu fora da fila e só ganhou espera após confirmação")

def main():
    fixture = ROOT / "tests" / "qa_queue_server.py"
    server = subprocess.Popen(
        [sys.executable, str(fixture), "0", "queue-review", "queue-followup"],
        stdout=subprocess.PIPE, text=True, cwd=ROOT,
    )
    try:
        ready = server.stdout.readline().split()
        assert len(ready) == 2 and ready[0] == "READY", ready
        url = "http://127.0.0.1:" + ready[1]
        with sync_playwright() as runner:
            browser = runner.chromium.launch(
                executable_path=os.environ.get("CHROME_PATH", "/usr/bin/chromium"),
                args=["--no-sandbox", "--disable-dev-shm-usage"],
            )
            with browser.new_context(viewport={"width": 1440, "height": 1000}, locale="pt-BR") as context:
                test_workspace(context, url)
            with browser.new_context(viewport={"width": 390, "height": 844}, locale="pt-BR") as context:
                test_queue(context, url)
            with browser.new_context(locale="pt-BR") as context:
                test_entry(context, url)
            with browser.new_context(viewport={"width": 390, "height": 844}, locale="pt-BR") as context:
                test_pointing(context, url)
            with browser.new_context(viewport={"width": 390, "height": 844}, locale="pt-BR") as context:
                test_followup(context, url)
            browser.close()
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()
        server.stdout.close()


if __name__ == "__main__":
    main()
