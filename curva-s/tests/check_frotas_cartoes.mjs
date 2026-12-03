import {clickTvOption} from './tv_browser_options.mjs';
// Cenário integrado da Curva S, dos cartões de frota e das gravações rápidas no SQLite.
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {createRequire} from 'node:module';
import {join, resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {pinBrowserClock} from './browser_clock.mjs';

const moduleRequire = createRequire(process.env.OFFICE_QA_DEPS
  ? join(resolve(process.env.OFFICE_QA_DEPS), 'package.json') : import.meta.url);
const load = async name => (await import(pathToFileURL(moduleRequire.resolve(name)))).default;
const puppeteer = await load('puppeteer-core');
const executablePath = process.env.CHROME_PATH || await (await load('@sparticuz/chromium')).executablePath();
const launchArgs = process.env.CHROME_PATH ? ['--no-sandbox', '--disable-gpu'] : (await load('@sparticuz/chromium')).args;
const port = 32000 + Math.floor(Math.random() * 2000);
const server = spawn('python3', [fileURLToPath(new URL('./qa_queue_server.py', import.meta.url)), String(port)],
  {stdio: ['ignore', 'pipe', 'inherit']});
await new Promise((done, fail) => {
  server.once('error', fail);
  server.once('exit', code => fail(new Error('O servidor de teste terminou com código ' + code)));
  server.stdout.on('data', chunk => String(chunk).includes('READY') && done());
});

const browser = await puppeteer.launch({executablePath, args: launchArgs, headless: true});
pinBrowserClock(browser);  // relógio fixo, o mesmo do servidor de demonstração
const errors = [];
const base = `http://127.0.0.1:${port}`;
const selector = (fleet, kind) => `.frota-card[data-fleet="${fleet}"] [data-kind="${kind}"]`;
const state = page => page.evaluate(() => fetch('/api/state').then(response => response.json()));

async function login(user) {
  const page = await (await browser.createBrowserContext()).newPage();
  await page.setViewport({width: 1440, height: 960});
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(base);
  await page.waitForSelector('#login-user');
  await page.type('#login-user', user);
  await page.type('#login-password', user + '-pass-2026');
  await page.click('.login-submit');
  await page.waitForSelector('#shell');
  return page;
}
async function saveByClick(page, control, expected) {
  const response = page.waitForResponse(res => res.url().endsWith('/api/actual') && res.request().method() === 'POST');
  await page.click(control);
  const saved = await response;
  assert.equal(saved.status(), 200, await saved.text());
  await page.waitForFunction((id, values) => fetch('/api/state').then(res => res.json()).then(data =>
    Object.entries(values).every(([key, value]) => data.actual[id]?.[key] === value)), {}, expected.id, expected.values);
}
async function confirmCommand(page, control, expected) {
  await page.click(control);
  const confirmation = 'dialog[open] button[value="ok"]';
  await page.waitForSelector(confirmation);
  await saveByClick(page, confirmation, expected);
}
// Iniciar uma etapa abre a confirmação da equipe (executantes pré-preenchidos pela programação).
async function startStage(page, control, id) {
  await page.click(control);
  await page.waitForSelector('dialog[open] .start-roster-modal, dialog[open]');
  assert.match(await page.$eval('dialog[open]', node => node.textContent), /Confirmar equipe e iniciar/);
  await saveByClick(page, 'dialog[open] button.primary', {id, values: {pct: 0, status: 'Em andamento'}});
  await page.waitForSelector('dialog:not([open])');
}

try {
  const admin = await login('admin');
  // A tela inicial do administrador é Cadastros; a Curva S fica em #curve.
  await admin.evaluate(() => { location.hash = 'curve'; });
  await admin.waitForSelector('#chart .chart');
  assert.equal(await admin.$$eval('.forecast, .group-row-forecast, #curve-forecast', nodes => nodes.length), 0);
  assert.equal(await admin.$eval('html', node => node.dataset.theme), 'dark');
  const normal = await admin.$eval('#chart .chart', node => node.getBoundingClientRect().height);
  assert.ok(normal > 350);
  await admin.click('[data-action="tv-start"]');
  // A TV começa pelo Resumo geral (V11+); a Curva S é a etapa seguinte da rotação.
  await admin.waitForSelector('.tv-deck .tv-slide');
  await admin.evaluate(() => { location.hash = 'curve'; });
  await admin.waitForSelector('.tv-slide:first-child #chart .chart');
  const television = await admin.$eval('#chart .chart', node => node.getBoundingClientRect().height);
  assert.ok(television > 350);
  // A visão geral da TV traz o gráfico e as comparações (Frotas e Atividades); os indicadores ficam na tela normal.
  assert.equal(await admin.$$eval('.tv-overview .curve-comparison', cards => cards.length), 2);
  await clickTvOption(admin, '[data-action="tv-exit"]');
  await admin.evaluate(() => { location.hash = 'actions'; });
  await admin.waitForSelector('.frota-card');
  assert.equal(await admin.$$eval('.frota-card', nodes => nodes.length), 8);
  assert.equal(await admin.$$eval('.actions-page table, .view-switch, .action-fleet-main', nodes => nodes.length), 0);
  assert.equal(await admin.$$eval('#frota-where .bottleneck-metric', nodes => nodes.length), 3);
  // Desde a V11 o atraso é por equipe: o destaque filtra a lista pela equipe programada.
  await admin.click('#frota-where [data-key="team"]');
  assert.equal(await admin.$eval('select[name="team"]', field => field.value), 'EQUIPE CALDEIRARIA');
  assert.equal(await admin.$eval('.lens-tabs [data-id="late"]', button => button.getAttribute('aria-pressed')), 'true');

  const editor = await login('editor');
  await editor.waitForSelector('.frota-card[data-fleet="R100"]');
  await editor.waitForSelector('[data-box-time-summary="R100"]:not([hidden])');
  for (const width of [390, 768, 1024, 1440]) {
    await editor.setViewport({width, height: 960});
    assert.ok(await editor.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), `Rolagem horizontal em ${width} px`);
    assert.ok(await editor.$$eval('.frota-card', cards => cards.every(card => {
      const box = card.getBoundingClientRect();
      return [...card.querySelectorAll('button')].every(button => {
        const rect = button.getBoundingClientRect();
        return rect.left >= box.left && rect.right <= box.right + 1;
      });
    })));
  }
  const initial = await state(editor);
  const planId = initial.snapshot[0];
  const progress = await editor.evaluate(({today, snapshot, revision}) => fetch('/api/fleet-progress', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({fleets: ['R100'], cut: today, snapshot, revision})
  }).then(response => response.json()), initial);
  const expectedPct = new Intl.NumberFormat('pt-BR', {minimumFractionDigits: 1, maximumFractionDigits: 1})
    .format(progress.fleets.R100.realized_pct) + '%';
  await editor.waitForFunction(expected => document.querySelector('.frota-card[data-fleet="R100"] .stage-gauge b')?.textContent === expected, {}, expectedPct);
  // Pausar pede o motivo (mesma lista do impedimento) antes de gravar.
  await editor.click(selector('R100', 'pause'));
  await editor.waitForSelector('dialog[open] select[name="pause_reason"]');
  await editor.select('dialog[open] select[name="pause_reason"]', 'Box ocupado');
  await saveByClick(editor, 'dialog[open] button.primary', {id: 'R100|2', values: {paused: true, pct: 30, pause_reason: 'Box ocupado'}});
  await editor.waitForSelector('dialog:not([open])');
  await editor.waitForSelector(selector('R100', 'resume'));
  assert.equal((await state(editor)).box_positions.R100.box, initial.box_positions.R100.box);
  await editor.click('.lens-tabs [data-id="critical"]');
  await editor.waitForSelector('.frota-card[data-fleet="R100"].is-late');
  await editor.click('.lens-tabs [data-id="all"]');
  await confirmCommand(editor, selector('R100', 'resume'), {id: 'R100|2', values: {pct: 30}});
  assert.ok(!(await state(editor)).actual['R100|2'].paused);

  await editor.click('.frota-card[data-fleet="R100"] [data-action="action-fleet"]');
  await editor.waitForSelector('[data-box-time-detail="R100"] .box-time-card');
  // Um cartão por box da reforma (os planejados também aparecem): um deles é o box em que a frota está agora.
  assert.match((await editor.$$eval('.box-time-card', cards => cards.map(card => card.textContent))).join(' | '), /No box agora/);
  await editor.setViewport({width:390,height:960});
  assert.ok(await editor.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
  await editor.setViewport({width:1440,height:960});
  await editor.waitForSelector('.stage-card[data-activity="R100|2"] [data-action="stage-progress"]');
  assert.match(await editor.$eval('.stage-card[data-activity="R100|2"] .stage-meta', node => node.textContent),
    /Executantes no plano aprovado/);
  assert.equal(await editor.$$eval('#action-detail table, #action-detail .action-stage-list', nodes => nodes.length), 0);
  await editor.click('.stage-card[data-activity="R100|2"] [data-action="stage-progress"]');
  await editor.$eval('dialog [name="pct"]', field => { field.value = '65'; });
  assert.equal(await editor.$$eval('dialog[open] [name="notes"]', fields => fields.length), 0);
  await saveByClick(editor, 'dialog[open] button.primary', {id: 'R100|2', values: {pct: 65}});
  assert.equal((await state(editor)).actual['R100|2'].notes || '', initial.actual['R100|2'].notes || '');
  await editor.waitForSelector('dialog:not([open])');
  await confirmCommand(editor, '.stage-card[data-activity="R100|2"] [data-kind="finish"]',
    {id: 'R100|2', values: {pct: 100, status: 'Encerrada'}});
  const finished = await state(editor);
  assert.ok(finished.actual['R100|2'].actual_end);
  assert.equal(finished.snapshot[0], planId);
  assert.ok(finished.box_positions.R100.box);
  await editor.waitForSelector('.stage-card[data-activity="R100|3"] [data-kind="start"]');
  await startStage(editor, '.stage-card[data-activity="R100|3"] [data-kind="start"]', 'R100|3');
  await editor.waitForSelector('.stage-card[data-activity="R100|3"] [data-kind="finish"]');
  await confirmCommand(editor, '.stage-card[data-activity="R100|3"] [data-kind="finish"]',
    {id: 'R100|3', values: {pct: 100, status: 'Encerrada'}});
  // R1 (12.6): concluir não retira a frota do box; ela passa a "aguardar retirada" até alguém registrar a saída.
  const done = await state(editor);
  assert.equal(done.positions.R100.box, 'BOX 1');
  assert.ok(done.box_pending_exits.some(item => item.fleet === 'R100'));


  await editor.click('[data-action="action-close"]');
  await editor.waitForSelector(selector('R3001', 'start'));
  await startStage(editor, selector('R3001', 'start'), 'R3001|1');
  assert.ok((await state(editor)).actual['R3001|1'].actual_start);
  assert.deepEqual(errors, []);
  console.log('OK — Curva S e TV, filtros, responsividade, pausa, retomada, avanço, conclusão e início.');
} finally {
  await browser.close();
  server.kill();
}
