import {clickTvOption} from './tv_browser_options.mjs';
// Confere no navegador a V6.8.0: filtros no modo TV, "Atrasos por grupo" (impacto na Curva S, com as frotas do grupo)
// e os responsáveis por grupo definidos em Administração → Cadastros. Sobe tests/qa_demo_server.py com dados fictícios.
//   OFFICE_QA_DEPS=<pasta com puppeteer-core e @sparticuz/chromium> node tests/check_round_680.mjs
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
const port = 22000 + Math.floor(Math.random() * 2000);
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
const wait = ms => new Promise(done => setTimeout(done, ms));
const number = value => Number(String(value).replace(/\.(?=\d{3})/g, '').replace(',', '.').replace(/[^\d.+-]/g, ''));

try {
  const page = await browser.newPage();
  await page.setViewport({width: 1440, height: 1000});
  page.on('pageerror', error => problems.push(error.message));
  page.on('console', message => {
    if (['error', 'warning'].includes(message.type()) && !/favicon|GPU stall|WebGL|403|409|422/.test(message.text())) problems.push(message.text());
  });
  const text = selector => page.$eval(selector, node => node.textContent.replace(/\s+/g, ' ').trim());
  const count = selector => page.$$eval(selector, nodes => nodes.length);
  const texts = selector => page.$$eval(selector, nodes => nodes.map(node => node.textContent.replace(/\s+/g, ' ').trim()));
  const state = () => page.evaluate(async () => (await fetch('/api/state')).json());
  const ranking = async () => {
    await page.waitForFunction(() => document.querySelector('#curve-group-ranking .group-row') ||
      document.querySelector('#curve-group-ranking .empty:not(:only-child)') ||
      /Nenhum grupo/.test(document.querySelector('#curve-group-ranking')?.textContent || ''), {timeout: 20000});
  };
  await page.goto(`http://127.0.0.1:${port}/`, {waitUntil: 'networkidle0'});
  await page.type('#login-user', 'admin');
  await page.type('#login-password', 'admin-pass-2026');
  await page.click('.login-submit');
  await page.waitForSelector('#shell');
  // Os indicadores e atrasos da Curva S ficam em painéis recolhíveis (V11+); abre como o usuário faria.
  const openExtras = () => page.evaluate(() => document.querySelectorAll('details.curve-extra:not([open]) > summary').forEach(summary => summary.click()));

  // 1. Cadastros: um responsável e um substituto por grupo, com validação e salvamento.
  const initial = await state();
  const groups = [...new Set(initial.tasks.map(task => task.group).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'pt-BR'));
  assert.ok(groups.length >= 3, 'o cenário tem vários grupos');
  await page.evaluate(() => { location.hash = 'settings/responsaveis'; });
  await page.waitForSelector('#group-owners-form');
  assert.equal(await count('#group-owners-form tbody tr'), groups.length);
  assert.deepEqual(await texts('#group-owners-form tbody tr td:first-child strong'), groups);
  assert.equal(await count('.admin-nav a[href="#settings/responsaveis"]'), 1);
  const fill = (group, field, value) => page.evaluate((groupName, name, content) => {
    const input = [...document.querySelectorAll('#group-owners-form tbody tr')].find(row => row.dataset.ownerGroup === groupName).querySelector(`[name="${name}"]`);
    input.value = content;
    input.dispatchEvent(new Event('input', {bubbles: true}));
  }, group, field, value);
  const [first, second] = groups;
  await fill(first, 'owner', 'Maria Souza');
  await fill(first, 'deputy', 'maria  souza');
  await page.click('[data-action="group-owners-save"]');
  await page.waitForFunction(() => /outra pessoa/.test(document.querySelector('#group-owners-notice')?.textContent || ''));
  assert.deepEqual((await state()).config.group_owners || {}, {}, 'a validação impede o salvamento');
  await fill(first, 'deputy', 'João Lima');
  await fill(second, 'owner', 'Carlos Pereira');
  await page.click('[data-action="group-owners-save"]');
  await page.waitForFunction(name => document.querySelector(`[data-owner-group="${name}"] [name="owner"]`)?.value === 'Carlos Pereira' &&
    !document.querySelector('#group-owners-notice')?.textContent, {timeout: 15000}, second);
  assert.deepEqual((await state()).config.group_owners, {
    [first]: {owner: 'Maria Souza', deputy: 'João Lima'}, [second]: {owner: 'Carlos Pereira'}});
  ok('Cadastros: responsável e substituto por grupo, substituto igual ao responsável recusado e dados salvos');

  // 2. Curva S: ranking do maior ao menor impacto, com os números que fecham e o responsável de cada grupo.
  await page.evaluate(() => { location.hash = 'curve'; });
  await page.waitForSelector('#curve-group-ranking');
  await openExtras();
  await page.click('[data-action="curve-lens"][data-id="group"]');
  await ranking();
  const impacts = (await texts('.group-row .group-row-impact > b')).map(number);
  assert.equal(impacts.length, groups.length, 'um item por grupo');
  assert.deepEqual(impacts, [...impacts].sort((a, b) => a - b), 'do maior impacto (mais negativo) ao menor');
  const overall = number(await text('.group-rank-summary b'));
  assert.ok(Math.abs(impacts.reduce((a, b) => a + b, 0) - overall) <= 0.1 * impacts.length, 'a soma dos grupos fecha com o desvio do geral');
  const names = await texts('.group-row .group-row-name > strong');
  assert.deepEqual([...names].sort((a, b) => a.localeCompare(b, 'pt-BR')), groups);
  const owner = await page.$eval(`.group-row[data-group="${first}"] .group-owner`, node => node.textContent.replace(/\s+/g, ' ').trim());
  assert.equal(owner, 'Responsável: Maria Souza · substituto João Lima');
  assert.match(await page.$eval(`.group-row[data-group="${second}"] .group-owner`, node => node.textContent), /Carlos Pereira/);
  const without = groups.find(name => ![first, second].includes(name));
  assert.match(await page.$eval(`.group-row[data-group="${without}"] .group-owner`, node => node.textContent), /Sem responsável definido/);
  await page.evaluate(() => { location.hash = 'actions'; });
  await page.waitForSelector('.action-fleet');
  // O cartão traz o grupo; o responsável do grupo aparece na ficha da frota (V10+).
  const ownedFleet = await page.evaluate(group => [...document.querySelectorAll('.action-fleet')].find(card =>
    [...card.querySelectorAll('.fleet-context-tags div')].some(tag => tag.querySelector('dt')?.textContent === 'Grupo' && tag.querySelector('dd')?.textContent.trim() === group))?.dataset.fleet, first);
  assert.ok(ownedFleet, 'há frota do grupo ' + first + ' na lista');
  await page.click(`.action-fleet[data-fleet="${ownedFleet}"] .action-fleet-toggle`);
  await page.waitForSelector('.frota-detail .fleet-detail-metrics');
  assert.match(await text('.frota-detail .fleet-detail-metrics'), /Responsável\s*Maria Souza/, 'a ficha mostra o responsável do grupo');
  await page.click('[data-action="action-close"]');
  await page.evaluate(() => { location.hash = 'curve'; });
  await page.waitForSelector('#curve-group-ranking .group-row');
  await openExtras();
  ok('Curva S: grupos do maior ao menor impacto, soma igual ao desvio do geral e responsáveis visíveis');

  // 3. Frotas do grupo logo após: a lista abre, fecha, soma o impacto do grupo e leva às atividades vencidas.
  const target = names[0];
  const toggle = `.group-row[data-group="${target}"] [data-action="group-fleets"]`;
  assert.equal(await page.$eval(toggle, node => node.getAttribute('aria-expanded')), 'false');
  assert.equal(await page.$eval(`.group-row[data-group="${target}"] .group-fleets`, node => node.hidden), true);
  const fleetTotal = Number((await text(toggle)).match(/\((\d+)\)/)[1]);
  await page.click(toggle);
  assert.equal(await page.$eval(toggle, node => node.getAttribute('aria-expanded')), 'true');
  // Desde a V10 as frotas do grupo são cartões, cada um com desvio e impacto no grupo.
  const rows = `.group-row[data-group="${target}"] .group-fleets .stage-card`;
  assert.equal(await count(rows), fleetTotal);
  const fleetImpacts = (await page.$$eval(rows, cards => cards.map(card => [...card.querySelectorAll('.stage-meta')]
    .find(line => /Impacto/.test(line.textContent))?.querySelector('b:last-of-type')?.textContent.trim() || ''))).map(number);
  assert.deepEqual(fleetImpacts, [...fleetImpacts].sort((a, b) => a - b), 'frotas do que mais pesa ao que menos pesa');
  const groupImpact = number(await text(`.group-row[data-group="${target}"] .group-row-impact > b`));
  assert.ok(Math.abs(fleetImpacts.reduce((a, b) => a + b, 0) - groupImpact) <= 0.01 * fleetImpacts.length + 0.05, 'frotas somam o impacto do grupo');
  assert.ok(await count(`.group-row[data-group="${target}"] .group-fleets [data-action="action-overdue"]`) > 0);
  // Clicar numa frota do grupo abre o detalhe dela em Frotas (V6.9.7), não mais uma gaveta.
  const clickedFleet = await page.$eval(`.group-row[data-group="${target}"] .group-fleets [data-action="action-overdue"]`, node => node.dataset.id);
  await page.click(`.group-row[data-group="${target}"] .group-fleets [data-action="action-overdue"]`);
  await page.waitForSelector('.frota-detail .fleet-detail-metrics');
  assert.equal(await page.evaluate(() => location.hash), '#actions');
  assert.match(await text('#action-detail-title'), new RegExp('^' + clickedFleet));
  assert.equal(await count('dialog[open]'), 0);
  await page.evaluate(() => { location.hash = 'curve'; });
  await page.waitForSelector('#curve-group-ranking .group-row');
  await openExtras();
  // "Atividades vencidas" do grupo leva à lista de Frotas já filtrada pelo grupo, na lente Vencidas.
  await page.click(`.group-row[data-group="${target}"] [data-action="group-delay"]`);
  await page.waitForSelector('.fleet-ops-board .action-fleet');
  assert.equal(await page.$eval('#filters [name="group"]', node => node.value), target);
  assert.equal(await page.$eval('[data-action="action-lens"][aria-pressed="true"]', node => node.dataset.id), 'late');
  const fleetGroups = await page.$$eval('.action-fleet', cards => cards.map(card => [...card.querySelectorAll('.fleet-context-tags div')]
    .find(tag => tag.querySelector('dt')?.textContent === 'Grupo')?.querySelector('dd')?.textContent.trim() || ''));
  assert.ok(fleetGroups.length > 0 && fleetGroups.every(item => item.startsWith(target)), "só frotas do grupo: " + fleetGroups);
  await page.evaluate(() => { location.hash = 'curve'; });
  await page.waitForSelector('#curve-group-ranking .group-row');
  await openExtras();
  // O filtro da página reduz o ranking e a lista aberta continua aberta.
  await page.select('#filters [name="group"]', target);
  await page.waitForFunction(() => document.querySelectorAll('.group-row').length === 1, {timeout: 15000});
  assert.equal(await page.$eval(toggle, node => node.getAttribute('aria-expanded')), 'true', 'a lista aberta é lembrada');
  assert.ok(Math.abs(number(await text('.group-rank-summary b')) - number(await text('.group-row .group-row-impact > b'))) <= 0.1);
  ok('Frotas do grupo: lista abre, soma o impacto do grupo, abre as atividades vencidas e respeita os filtros');

  // 4. Modo TV: os filtros voltaram aos controles na 12.5.5 (começam limpos) e a TV é somente leitura.
  await page.click('[data-action="tv-start"]');
  await page.waitForSelector('.tv-controls');
  assert.equal(await page.$('.tv-filter-note'), null, 'a TV não herda o filtro da tela');
  await page.evaluate(() => { location.hash = 'curve'; });
  await page.waitForSelector('.tv-slide[data-title="Atrasos por grupo"]');
  await ranking();
  await page.waitForFunction(total => document.querySelectorAll('.tv-deck .group-row').length === total, {timeout: 15000}, groups.length);
  assert.equal(await page.$$eval('.tv-deck [data-action="promise-open"], .tv-deck [data-action="actual-edit"]', nodes => nodes.filter(node => node.getClientRects().length).length), 0,
    'na TV os botões que gravariam não aparecem');
  ok('Modo TV: começa sem o filtro da tela, mostra todos os grupos e não traz botões que gravam');

  // 5. Sair da TV não mexe nos filtros da tela normal.
  await clickTvOption(page, '[data-action="tv-exit"]');
  await page.waitForSelector('#filters');
  assert.equal(await page.$eval('#filters [name="group"]', node => node.value), target, 'o filtro da tela continua o mesmo');
  ok('Sair da TV: os filtros da tela normal ficam como estavam');

  // 6. Celular: ranking e cadastro sem rolagem horizontal.
  await page.click('#filters [data-action="clear"]');
  await ranking();
  await page.setViewport({width: 390, height: 844});
  await wait(500);
  await page.click(toggle).catch(() => {});
  await wait(300);
  let overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  assert.ok(overflow <= 1, `Curva S: rolagem horizontal de ${overflow}px em 390 px`);
  await page.evaluate(() => { location.hash = 'settings/responsaveis'; });
  await page.waitForSelector('#group-owners-form');
  await wait(400);
  overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  assert.ok(overflow <= 1, `Cadastros: rolagem horizontal de ${overflow}px em 390 px`);
  ok('Sem rolagem horizontal em 390 px na Curva S e nos Cadastros');

  assert.deepEqual(problems, [], 'sem erros no console: ' + problems.join(' | '));
  ok('Console sem erros');
} finally {
  await browser.close();
  server.kill();
}
