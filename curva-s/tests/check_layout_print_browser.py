"""Layout, impressão e Modo TV (12.6.3), no servidor de demonstração com custos, O.S. e centro de custo.

1. Catálogo: os blocos conhecidos de cada página são encontrados e nenhum painel com título fica fora do catálogo
   (o que for criado precisa poder ser exibido/ocultado no Layout).
2. Impressão: em mídia de impressão (A4 paisagem), nenhum texto sobre outro, nenhum conteúdo cortado por rolagem interna,
   nenhum botão que carrega informação some (indicadores, cartões da agenda, alertas, frotas da fila).
3. Personalizar esta tela: ocultar, renomear e ordenar por perfil e salvar.
4. Modo TV: telas novas na programação, pré-visualização sem perder o rascunho do Layout.
"""
import atexit, json, os, random, socket, subprocess, sys, uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from playwright.sync_api import sync_playwright

from tv_browser_options import click_tv_option

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'tests'))
from test_costs import workbook as cost_book            # noqa: E402
from test_v1261_features import workbook as os_book     # noqa: E402

with socket.socket() as sock:
    sock.bind(('127.0.0.1', 0)); port = sock.getsockname()[1]
server = subprocess.Popen([sys.executable, str(ROOT / 'tests' / 'qa_demo_server.py'), str(port)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
atexit.register(server.terminate)
assert server.stdout.readline().strip() == 'READY', 'servidor de demonstração não iniciou'
url = f'http://127.0.0.1:{port}'

# Blocos que dependem de situações ausentes na base de demonstração (aparecem com dados próprios).
CONDITIONAL = {('costs', 'import'), ('finance', 'import'), ('finance', 'status'), ('week', 'alerts'), ('week', 'suspended'), ('office', 'kpis'),
               ('office', 'risks'), ('reliability','fleet_history'), ('gantt', 'events'), ('plano-aprovado', 'history'), ('plano-aprovado', 'comparison')}
# Painéis que são a própria página ou ferramenta administrativa (não faz sentido ocultar).
EXEMPT = ('Zona de perigo', 'Transporte', 'Colheita', 'Irrigação', 'Apoio agrícola')
PAGES = ['executive', 'curve', 'costs', 'reliability', 'finance', 'actions', 'week', 'office', 'completed', 'planning', 'gantt',
         'summary', 'plano-aprovado', 'cronograma-reforma', 'resources', 'performance']

COVERAGE = r'''async () => {
 const m = await import('/page-content.js');
 const page = location.hash.slice(1), host = document.querySelector('#content');
 const found = [], covered = [];
 for (const [id, label, sel] of (m.PAGE_CONTENT[page]?.[1] || [])) { const els = m.blockElements(host, sel); els.forEach(e => covered.push(e)); found.push([id, els.length]); }
 const inside = el => covered.some(c => c === el || c.contains(el) || el.contains(c));
 const loose = [];
 for (const p of host.querySelectorAll('.panel, section')) {
   if (p.closest('.agenda-drawer, dialog, .tv-slide')) continue;
   const h = p.querySelector(':scope > h2, :scope > .panel-head h2, :scope > header h2, :scope > h3, :scope > summary, :scope > .panel-head h3');
   const t = h ? h.textContent.trim().replace(/\s+/g, ' ') : ''; if (t && !inside(p)) loose.push(t.slice(0, 60));
 }
 return {found, loose};
}'''
PRINT = r'''() => {
 const shown = el => { for (let e = el; e && e.nodeType === 1; e = e.parentElement) { const c = getComputedStyle(e); if (c.display === 'none' || c.visibility === 'hidden') return false; } return true; };
 const out = [], texts = [];
 const w = document.createTreeWalker(document.querySelector('main'), NodeFilter.SHOW_TEXT); let n;
 while ((n = w.nextNode())) { const t = n.textContent.trim(), el = n.parentElement; if (!t || !el || !shown(el)) continue;
   if (el.closest('details:not([open])') && !el.closest('summary')) continue;
   let clipped = false; for (let e = el; e && e !== document.body; e = e.parentElement) { const c = getComputedStyle(e); if (c.textOverflow === 'ellipsis' || (c.overflow === 'hidden' && c.whiteSpace === 'nowrap')) { clipped = true; break; } }
   if (clipped) continue;
   const r = document.createRange(); r.selectNodeContents(n); for (const q of r.getClientRects()) if (q.width > 2 && q.height > 2) texts.push({t: t.slice(0, 30), el, x: q.left, y: q.top + scrollY, w: q.width, h: q.height}); }
 texts.sort((a, b) => a.y - b.y);
 for (let i = 0; i < texts.length; i++) for (let j = i + 1; j < texts.length && texts[j].y < texts[i].y + texts[i].h; j++) {
   const a = texts[i], b = texts[j]; if (a.el === b.el || a.el.closest('svg') || b.el.closest('svg')) continue;
   const ix = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x), iy = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
   if (ix > 3 && iy > 3 && ix * iy > .25 * Math.min(a.w * a.h, b.w * b.h)) out.push('sobreposição: ' + a.t + ' / ' + b.t); }
 for (const el of document.querySelectorAll('main .table-wrap, main .operational-week-grid, main .agenda-resource-rail, main .rel-heat-wrap')) {
   if (!shown(el)) continue; if (el.scrollHeight - el.clientHeight > 12) out.push('cortado: ' + el.className); }
 for (const b of document.querySelectorAll('main button')) {
   if (b.closest('details:not([open])') || !b.parentElement || !shown(b.parentElement)) continue;
   // Ação (some no papel, corretamente): classes de botão ou qualquer data-* de comando. Informação: o resto.
   if (getComputedStyle(b).display !== 'none' || b.matches('.btn,.primary,.secondary,.danger,.icon-btn,.icon-only,.chip-btn,.wo-toggle,.agenda-empty-add,.agenda-day-add,[type=submit]') || [...b.attributes].some(a => a.name.startsWith('data-'))) continue;
   const t = b.textContent.trim(); if (t.length > 2) out.push('informação some: ' + t.slice(0, 40)); }
 return [...new Set(out)];
}'''


def seed(ctx):
    o = {'Origin': url}
    st = ctx.get(url + '/api/state').json(); dbid = st['database_id']; today = date.fromisoformat(st['today'])
    fleets = sorted({t['fleet'] for t in st['tasks']})
    random.seed(3)
    rows = [[f, f'OS{1000 + i}', f'P{i:04d}', f'Peça {i}', random.choice(['Motor', 'Hidráulico', 'Elétrico']), 1, round(random.uniform(80, 4000), 2)] for i, f in enumerate(fleets * 2)]
    data = cost_book(rows)
    token = ctx.post(url + '/api/cost-preview', data=data, headers={**o, 'Content-Type': 'application/octet-stream'}).json()['costs']['review']
    assert ctx.post(url + '/api/cost-import', data=data, headers={**o, 'Content-Type': 'application/octet-stream', 'X-Cost-Review': token}).ok
    orders = []
    for k, f in enumerate(fleets * 3):
        start = datetime.combine(today - timedelta(days=10 + 9 * k % 150), datetime.min.time()) + timedelta(hours=8)
        orders.append((str(9000 + k), f, 'OFICINA CAMPO', ['MANUTENCAO CORRETIVA NAO PLANEJADA', 'MANUTENCAO PREVENTIVA PLANEJADA'][k % 2],
                       ['FALHA MECANICA', 'VAZAMENTO'][k % 2], start, None, None, start + timedelta(hours=4 + k % 30), 'SISTEMA COMPROMETIDO: MOTOR'))
    data = os_book(orders)
    token = ctx.post(url + '/api/reliability-preview', data=data, headers={**o, 'Content-Type': 'application/octet-stream'}).json()['review']['token']
    assert ctx.post(url + '/api/reliability-import', data=data, headers={**o, 'Content-Type': 'application/octet-stream', 'X-Reliability-Review': token}).ok
    post = lambda body: ctx.post(url + '/api/routine', data=json.dumps({'database_id': dbid, **body}), headers={**o, 'Content-Type': 'application/json'})
    assert post({'action': 'cc_center_import', 'text': '4100;Manutenção predial;Indústria'}).ok
    mon = today - timedelta(days=today.weekday()) + timedelta(days=7)
    r = post({'action': 'cc_save', 'id': str(uuid.uuid4()), 'version': 0, 'cost_center': '4100', 'os': '1', 'description': 'Telhado',
              'stages': [{'name': 'Calhas', 'sector': 'Mecânica', 'people': ['390000'], 'start': f'{mon}T07:30', 'end': f'{mon + timedelta(days=2)}T16:30',
                          'multi_shift': True, 'skip_days': [str(mon + timedelta(days=1))]}]})
    assert r.ok, r.text()


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get('CHROME_PATH', '/usr/bin/chromium'), args=['--no-sandbox', '--disable-dev-shm-usage'])
    ctx = browser.new_context(viewport={'width': 1440, 'height': 1000})
    page = ctx.new_page(); page.set_default_timeout(15000); errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    assert page.request.post(url + '/api/login', data={'user': 'admin', 'password': 'admin-pass-2026'}, headers={'Origin': url}).ok
    seed(page.request)

    # 1. Catálogo e 2. impressão, página a página
    problems = []
    for name in PAGES:
        page.set_viewport_size({'width': 1440, 'height': 1000}); page.emulate_media(media='screen')
        page.goto(url + '/#' + name); page.wait_for_timeout(2500)
        result = page.evaluate(COVERAGE)
        problems += [f'{name}: bloco "{bid}" não encontrado' for bid, count in result['found'] if not count and (name, bid) not in CONDITIONAL]
        problems += [f'{name}: painel "{t}" fora do catálogo do Layout' for t in result['loose'] if not t.startswith(EXEMPT)]
        page.set_viewport_size({'width': 1040, 'height': 720}); page.emulate_media(media='print'); page.wait_for_timeout(500)
        problems += [f'{name} (impressão): {x}' for x in page.evaluate(PRINT)]
    assert not problems, '\n'.join(problems)
    print('Catálogo de blocos e impressão de', len(PAGES), 'páginas: OK', flush=True)

    # 3. Personalizar esta tela
    page.set_viewport_size({'width': 1440, 'height': 1000}); page.emulate_media(media='screen')
    page.goto(url + '/#reliability'); page.wait_for_selector('.rel-kpis')
    page.click('[data-action=page-edit]'); page.wait_for_selector('.pcm-edit-tools')
    page.click('[data-pcm-tools=worst] [data-pcm-edit=toggle]')
    page.select_option('[data-pcm-edit=role]', 'gestor')
    page.click('[data-pcm-tools=trend] [data-pcm-edit=rename]'); page.fill('dialog input', 'Disponibilidade por classe de frota'); page.keyboard.press('Enter')
    page.click('[data-pcm-tools=mix] [data-pcm-edit=up]')
    page.check('[data-pcm-edit=preview]'); page.wait_for_timeout(300)
    assert not page.locator('section.panel:has(h2:text-is("Top 10 equipamentos"))').is_visible()
    page.click('[data-pcm-edit=save]'); page.wait_for_selector('#pcm-edit-bar', state='detached')
    saved = page.request.get(url + '/api/state').json()['layout']
    assert saved['page_content'] == {'geral': {'reliability': {'worst': False}}}, saved['page_content']
    assert saved['block_presentation']['gestor']['reliability']['trend']['title'] == 'Disponibilidade por classe de frota'
    assert saved['block_presentation']['gestor']['reliability']['mix']['order'] == 1
    print('Personalizar esta tela: ocultar, renomear, ordenar por perfil, ver como e salvar: OK', flush=True)

    # 4. Modo TV: lista arrastável, telas novas e pré-visualização sem perder o rascunho
    page.goto(url + '/#layout'); page.wait_for_selector('[data-tv-builder=global]')
    for tid in ('reliability', 'week_occupancy'):
        page.click(f'[data-tv-builder=global] [data-tv-b=add][data-tv-id={tid}]')
    for _ in range(40):
        if page.locator('[data-tv-builder=global] .tv-b-item').first.get_attribute('data-tv-id') == 'reliability':
            break
        page.click('[data-tv-builder=global] .tv-b-item[data-tv-id=reliability] [data-tv-b=up]')
    page.click('[data-action=tv-preview][data-id=""]')
    page.wait_for_selector('.tv-summary-single[data-title="Confiabilidade"]:not(:has([aria-busy=true]))')
    click_tv_option(page, '[data-action=tv-exit]'); page.wait_for_selector('[data-tv-builder=global]')
    assert page.locator('[data-tv-builder=global] .tv-b-item').first.get_attribute('data-tv-id') == 'reliability', 'rascunho preservado'
    page.click('[data-action=layout-save]')
    page.wait_for_function("async()=>{const s=await fetch('/api/state').then(r=>r.json());return s.layout.tv.playlist[0]==='reliability'&&s.layout.tv.playlist.includes('week_occupancy')}")
    assert not errors, errors
    print('Modo TV: telas de Confiabilidade e ocupação, lista ordenada, pré-visualização e gravação: OK', flush=True)
    browser.close()
