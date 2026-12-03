// Confere no navegador as melhorias da V6.6.2: ordem de entrada no Planejamento, cores gerais da Planta 3D,
// tempo de atualização dos dados, Atrasos por setor e Cronograma semanal. Sobe tests/qa_demo_server.py com dados fictícios.
//   OFFICE_QA_DEPS=<pasta com puppeteer-core e @sparticuz/chromium> node tests/check_round_662.mjs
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
const port = 18000 + Math.floor(Math.random() * 2000);
const server = spawn('python3', [fileURLToPath(new URL('./qa_demo_server.py', import.meta.url)), String(port)],
  {stdio: ['ignore', 'pipe', 'inherit']});
await new Promise((done, fail) => {
  server.once('error', fail);
  server.once('exit', code => fail(new Error('O servidor de teste terminou com código ' + code)));
  server.stdout.on('data', chunk => String(chunk).includes('READY') && done());
});
const browser = await puppeteer.launch({executablePath, args: launchArgs, headless: true});
pinBrowserClock(browser);  // relógio fixo, o mesmo do servidor de demonstração
let step = 0;
const ok = message => console.log('OK  ' + (++step) + '. ' + message);
const problems = [];
const toast = (page, fragment) => page.waitForFunction(text => document.querySelector('#toast')?.textContent.includes(text), {timeout: 10000}, fragment);
const state = page => page.evaluate(async () => (await fetch('/api/state')).json());

try {
  const page = await browser.newPage();
  await page.setViewport({width: 1440, height: 1000});
  page.on('pageerror', error => problems.push(error.message));
  page.on('console', message => {
    if (['error', 'warning'].includes(message.type()) && !/favicon|GPU stall|WebGL|403|409|422/.test(message.text())) problems.push(message.text());
  });
  await page.goto(`http://127.0.0.1:${port}/`, {waitUntil: 'networkidle0'});
  await page.type('#login-user', 'admin');
  await page.type('#login-password', 'admin-pass-2026');
  await page.click('.login-submit');
  await page.waitForSelector('#shell');

  // 1. Ordem de entrada: crescente e decrescente reordenam as frotas do grupo e avisam quando já está na ordem.
  await page.evaluate(() => { location.hash = 'planning'; });
  await page.waitForSelector('#planning-sequence .sequence-card');
  const fleets = () => page.$$eval('#planning-sequence .sequence-card[data-sequence-fleet]', cards => cards.map(card => card.dataset.sequenceFleet));
  const pressed = id => page.$eval(`[data-action="planning-order"][data-id="${id}"]`, node => node.getAttribute('aria-pressed'));
  assert.equal(await page.$$eval('.entry-order [data-action="planning-order"]', nodes => nodes.map(node => node.innerText.trim()).join('|')), 'Crescente|Decrescente');
  const numeric = list => list.map(fleet => Number(String(fleet).replace(/\D/g, '')));
  const before = await fleets();
  assert.ok(before.length > 2);
  await page.click('[data-action="planning-order"][data-id="desc"]');
  await toast(page, 'ordem decrescente');
  const descending = await fleets();
  assert.deepEqual([...descending].sort(), [...before].sort(), 'mesmas frotas, só reordenadas');
  assert.ok(numeric(descending).every((value, index, all) => !index || all[index - 1] >= value), 'decrescente: ' + descending);
  assert.equal(await pressed('desc'), 'true');
  assert.equal(await pressed('asc'), 'false');
  await page.click('[data-action="planning-order"][data-id="asc"]');
  await page.waitForFunction(() => document.querySelector('[data-action="planning-order"][data-id="asc"]')?.getAttribute('aria-pressed') === 'true');
  const ascending = await fleets();
  assert.ok(numeric(ascending).every((value, index, all) => !index || all[index - 1] <= value), 'crescente: ' + ascending);
  await page.click('[data-action="planning-order"][data-id="asc"]');
  await toast(page, 'já está em ordem crescente');
  ok('Ordem de entrada: decrescente e crescente reordenam o grupo, marcam o botão e avisam quando já está em ordem');

  // 2. Intervalo de atualização: padrão de 30 s, ajustável em Layout e aparência e refletido na barra de atualização.
  assert.equal((await state(page)).layout.refresh, 30);
  assert.equal(await page.$eval('#data-sync-progress', node => node.max), 30);
  await page.evaluate(() => { location.hash = 'layout'; });
  await page.waitForSelector('#layout-atualizacao [name="refresh"]');
  assert.equal(await page.$eval('#layout-atualizacao [name="refresh"]', node => `${node.min}-${node.max}`), '10-300');
  await page.$eval('#layout-atualizacao [name="refresh"]', node => { node.value = '60'; node.dispatchEvent(new Event('input', {bubbles: true})); });
  assert.match(await page.$eval('#layout-atualizacao output', node => node.textContent), /60/);
  await page.click('[data-action="layout-save"]');
  await toast(page, 'Layout');
  assert.equal((await state(page)).layout.refresh, 60);
  assert.equal(await page.$eval('#data-sync-progress', node => node.max), 60);
  await page.$eval('#layout-atualizacao [name="refresh"]', node => { node.value = '30'; node.dispatchEvent(new Event('input', {bubbles: true})); });
  await page.click('[data-action="layout-save"]');
  await page.waitForFunction(() => document.querySelector('#data-sync-progress')?.max === 30);
  ok('Atualização dos dados vem de Layout e aparência (10 a 300 s) e muda a contagem regressiva da barra');

  // 3. Cores gerais da planta: painel no editor, prévia no desenho e gravação no servidor.
  await page.evaluate(() => { location.hash = 'plant'; });
  await page.waitForSelector('#pe-colors-form');
  const rows = await page.$$eval('#pe-colors-form .pe-color-row', nodes => nodes.map(node => node.querySelector('strong').textContent));
  assert.ok(rows.length >= 5, 'cores: ' + rows);
  assert.ok((await page.$eval('#pe-colors-form [name="palette"]', node => [...node.options].map(option => option.value))).includes('sand'));
  const firstKey = await page.$eval('#pe-colors-form .pe-color-row input[type=color]', node => node.name);
  await page.$eval(`#pe-colors-form [name="${firstKey}Auto"]`, node => node.click());
  assert.equal(await page.$eval(`#pe-colors-form [name="${firstKey}"]`, node => node.disabled), false);
  await page.$eval(`#pe-colors-form [name="${firstKey}"]`, node => { node.value = '#aa3355'; node.dispatchEvent(new Event('input', {bubbles: true})); });
  await page.select('#pe-colors-form [name="palette"]', 'sand');
  assert.equal(await page.$eval('[data-pe="save"]', node => node.disabled), false);
  await page.click('[data-pe="save"]');
  await toast(page, 'Planta salva');
  const saved = (await state(page)).plant.style;
  assert.equal(saved.palette, 'sand');
  assert.equal(saved[firstKey], '#aa3355');
  await page.waitForFunction(() => document.querySelector('[data-pe="save"]')?.disabled === true);
  assert.equal(await page.$eval(`#pe-colors-form [name="${firstKey}"]`, node => node.value), '#aa3355', 'a tela recarregada mostra a cor gravada');
  await page.$eval('[data-pe="colors-reset"]', node => node.click());
  assert.equal(await page.$eval(`#pe-colors-form [name="${firstKey}Auto"]`, node => node.checked), true);
  await page.click('[data-pe="save"]');
  // O aviso da gravação anterior ainda pode estar na tela: espera o servidor refletir a nova gravação.
  let after = '';
  for (let tries = 0; tries < 40 && after !== 'auto'; tries++) {
    await new Promise(done => setTimeout(done, 150));
    after = (await state(page)).plant.style[firstKey];
  }
  assert.equal(after, 'auto');
  assert.equal((await state(page)).plant.style.palette, 'auto');
  ok('Cores gerais: paleta e cores próprias gravadas; "Voltar às cores automáticas" restaura');

  // 4. Atrasos por setor (agora em "Onde está o atraso", na Curva S): uma linha por setor, do mais atrasado ao menos, sem caixa com rolagem.
  await page.evaluate(() => { location.hash = 'curve'; });
  await page.waitForSelector('.sector-row');
  assert.equal(await page.$eval('#curve-sector-progress', node => getComputedStyle(node).overflowY), 'visible');
  const sectors = await page.$$eval('.sector-row', nodes => nodes.map(node => ({
    tone: node.className, hours: Number((node.querySelector('.sector-row-late')?.innerText.replace(/\./g, '').match(/·\s*(\d+)\s*h/) || [0, 0])[1]),
    bars: node.querySelectorAll('.tally-bar').length, gap: node.querySelector('.sector-row-gap b')?.textContent.trim()})));
  assert.ok(sectors.length >= 2);
  assert.ok(sectors.every(item => item.bars === 1 && /^[+-]?\d+(,\d)? pp$/.test(item.gap)), JSON.stringify(sectors));
  assert.ok(sectors.every((item, index, all) => !index || all[index - 1].hours >= item.hours), 'setores com mais horas vencidas primeiro');
  assert.match(sectors[0].tone, /is-late|is-behind/);
  assert.ok(await page.$('#chart'), 'a evolução física fica na Curva S');
  ok('Atrasos por setor: linhas ordenadas do mais atrasado, barra realizadas · pendentes · vencidas e desvio em pp, sem rolagem interna');

  // 5. Cronograma semanal: cartões com status escrito, dias com contagem e atraso, anel de ocupação.
  // Desde a V11 a página abre na Agenda semanal; o cronograma detalhado da reforma fica em #cronograma-reforma.
  await page.evaluate(() => { location.hash = 'cronograma-reforma'; });
  await page.waitForSelector('#week-view .week-entry', {timeout: 15000});
  await page.click('[data-action="week-view"][data-id="days"]');
  await page.waitForSelector('.day-board .visual-lane');
  const lanes = await page.$$eval('.day-board .visual-lane', nodes => nodes.map(node => ({
    day: node.dataset.day, title: node.querySelector('h3 span').textContent.trim(),
    entries: node.querySelectorAll('.week-entry').length,
    count: Number(node.querySelector('.lane-counts .chip:last-child').textContent.trim())})));
  assert.ok(lanes.length >= 5);
  assert.ok(lanes.every(lane => lane.entries === lane.count), JSON.stringify(lanes));
  const entry = await page.$eval('.day-board .week-entry', node => ({
    status: node.querySelector('.week-status').textContent.trim(), time: node.querySelector('.week-time').textContent.trim(),
    color: getComputedStyle(node.querySelector('.week-activity')).color, text: getComputedStyle(node).color,
    label: node.getAttribute('aria-label')}));
  assert.match(entry.status, /Atrasada|Encerrada|Em andamento|Não iniciada/);
  assert.match(entry.time, /\d{2}:\d{2}/);
  assert.equal(entry.color, entry.text, 'texto do cartão neutro; a cor fica na faixa e no status');
  assert.ok(entry.label.includes(entry.status));
  assert.ok(await page.$('.week-ring strong'));
  assert.match(await page.$eval('.week-ring', node => node.getAttribute('aria-label')), /Ocupação semanal \d/);
  assert.match(await page.$eval('.week-range', node => node.innerText), /semana \d+/i);
  await page.click('[data-action="week-view"][data-id="people"]');
  await page.waitForSelector('.week-grid .week-group-label');
  assert.ok(await page.$('.week-grid .week-entry .week-status'));
  await page.click('[data-action="week-view"][data-id="board"]');
  await page.waitForSelector('.week-board .board-column');
  ok('Cronograma: cartões com status escrito e cor só na faixa, dias com contagem e atrasos, anel de ocupação nas três visões');

  // 6. Mobile: o Cronograma e os setores não geram rolagem horizontal.
  await page.setViewport({width: 390, height: 844, isMobile: true});
  for (const route of ['week', 'actions']) {
    await page.evaluate(hash => { location.hash = hash; }, route === 'week' ? 'cronograma-reforma' : route);
    await page.waitForSelector(route === 'week' ? '#week-view .week-controls' : '.action-fleet');
    await page.evaluate(() => document.querySelectorAll('.group-fleets-toggle[aria-expanded="false"]').forEach(button => button.click()));
    await new Promise(done => setTimeout(done, 500));
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    assert.ok(overflow <= 1, `${route}: rolagem horizontal de ${overflow}px`);
  }
  ok('Sem rolagem horizontal da página em 390 px no Cronograma e em Ações e pendências');

  assert.deepEqual(problems, [], 'sem erros no console: ' + problems.join(' | '));
  ok('Console sem erros');
} finally {
  await browser.close();
  server.kill();
}
