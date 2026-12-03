import {clickTvOption} from './tv_browser_options.mjs';
// Confere no navegador a V6.9.2: cobrança por equipamento, os mesmos cliques no modo TV e Ações e pendências com Atrasos por setor e por
// grupo no lugar da Fila de trabalho. Sobe tests/qa_demo_server.py com dados fictícios.
//   OFFICE_QA_DEPS=<pasta com puppeteer-core e @sparticuz/chromium> node tests/check_round_692.mjs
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
const port = 26000 + Math.floor(Math.random() * 2000);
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

try {
  const page = await browser.newPage();
  await page.setViewport({width: 1440, height: 1000});
  page.on('pageerror', error => problems.push(error.message));
  page.on('console', message => {
    if (['error', 'warning'].includes(message.type()) && !/favicon|GPU stall|WebGL|403|409|422|Failed to load resource/.test(message.text())) problems.push(message.text());
  });
  const text = selector => page.$eval(selector, node => node.textContent.replace(/\s+/g, ' ').trim());
  const count = selector => page.$$eval(selector, nodes => nodes.length);
  const texts = selector => page.$$eval(selector, nodes => nodes.map(node => node.textContent.replace(/\s+/g, ' ').trim()));
  const open = async (hash, ready) => {
    await page.evaluate(value => { location.hash = value; }, hash);
    await page.waitForSelector(ready, {timeout: 20000});
  };
  const closeDialog = async () => {
    if (await page.$('dialog[open]')) await page.keyboard.press('Escape');
    await page.waitForFunction(() => !document.querySelector('dialog[open]'));
  };

  await page.goto(`http://127.0.0.1:${port}/`, {waitUntil: 'networkidle0'});
  await page.type('#login-user', 'admin');
  await page.type('#login-password', 'admin-pass-2026');
  await page.click('.login-submit');
  await page.waitForSelector('#shell');

  // 1. Frotas (V10+): cartões de frota com lentes, sem Fila de trabalho à parte e com o painel recolhível Onde está o atraso.
  await open('actions', '.action-fleet');
  const titles = await page.$$eval('.actions-page h2', nodes => nodes.map(node => node.textContent.replace(/\s+/g, ' ').trim()));
  assert.ok(titles.some(title => /^Cartões de frota \d+$/.test(title)), titles.join(' | '));
  assert.ok(!titles.includes('Fila de trabalho') && !titles.includes('Atrasos por setor') && !titles.includes('Atrasos por grupo'), 'setor e grupo ficam na Curva S: ' + titles);
  assert.equal(await count('#action-queue'), 0);
  assert.equal(await count('.actions-page > .panel:not(#frota-where) .group-row, .frota-split .group-row'), 0, 'o ranking de grupos não é um painel à parte em Frotas');
  assert.equal(await count('#frota-where'), 1, 'Onde está o atraso é um painel só, recolhível');
  assert.ok(titles.includes('Onde está o atraso'), titles.join(' | '));
  assert.deepEqual(await texts('button[data-action="action-lens"][aria-pressed]').then(list => list.map(item => item.replace(/\s*\d+$/, ''))),
    ['Todas', 'Pendências críticas', 'Impedimentos ativos', 'Em execução', 'Vencidas', 'Sem apontamento', 'Na fila']);
  ok('Frotas: cartões de frota com sete lentes, sem Fila de trabalho e com o painel recolhível Onde está o atraso');

  // 2. O cartão traz grupo e setor; "Etapas" abre a ficha com o período aprovado e cada etapa com o prazo.
  const cards = '.action-fleet';
  assert.ok(await count(cards) >= 1);
  assert.match(await text(`${cards} .fleet-context-tags`), /Grupo/, 'grupo na identidade do cartão');
  await page.$eval(`${cards} .action-fleet-toggle`, node => node.click());
  await page.waitForSelector('.frota-detail .stage-workspace .stage-card');
  assert.match(await text('.frota-detail .frota-detail-head'), /Período aprovado · \d{2}\/\d{2}\/\d{4} a \d{2}\/\d{2}\/\d{4}/, 'a ficha mostra a janela da reforma');
  const stage = await text('.stage-workspace .stage-card .stage-meta');
  assert.match(stage, /Prazo \d{2}\/\d{2}\/\d{4}/, 'cada etapa mostra o prazo: ' + stage);
  assert.equal(await count('.frota-detail'), 1, 'uma frota aberta por vez');
  await page.click('[data-action="action-close"]');
  ok('O cartão traz grupo e setor; Etapas abre a ficha com o período aprovado e o prazo de cada etapa');

  // O aviso de etapas sem apontamento também é por equipamento: lente própria, um cartão por frota.
  await page.evaluate(() => { location.hash = 'curve'; });
  await open('actions', '.action-fleet');
  await page.click('[data-action="action-lens"][data-id="stale"]');
  await page.waitForSelector('.action-fleet');
  const staleFleets = await page.$$eval('.action-fleet .action-fleet-toggle', nodes => nodes.map(node => node.dataset.id));
  assert.ok(staleFleets.length >= 1);
  assert.equal(new Set(staleFleets).size, staleFleets.length, 'um cartão por frota');
  await page.$eval('.action-fleet .action-fleet-toggle', node => node.click());
  await page.waitForSelector('.frota-detail .fleet-detail-metrics');
  ok('Sem apontamento recente por equipamento: um cartão por frota, com as etapas na ficha');

  // 3. A Curva S não repete a cobrança: ela fica em Ações (uma frota por cartão) e na TV.
  await open('curve', '#curve-group-ranking .group-row');
  assert.equal(await count('.collection-block'), 0, 'a Curva S não traz a cobrança em lista');
  assert.equal(await count('.collection-fleet'), 0);
  ok('Curva S sem a lista de cobrança repetida: ela vive em Ações e no modo TV');

  // 4. Modo TV (V11+): somente leitura. Só os comandos da própria TV respondem; o resto não abre diálogos nem grava.
  await page.click('[data-action="tv-start"]');
  await page.waitForSelector('.tv-deck .tv-slide');
  await page.evaluate(() => { location.hash = 'curve'; });
  await page.waitForSelector('.tv-deck .tv-slide[data-title="Cobrança de prazos"]');
  const inert = await page.$$eval('.tv-deck [data-action]:not([data-action^="tv-"])', nodes => nodes.slice(0, 6).map(node => node.dataset.action));
  for (const action of inert) {
    await page.$eval(`.tv-deck [data-action="${action}"]`, node => node.click());
    await new Promise(done => setTimeout(done, 200));
    assert.equal(await page.$('dialog[open]'), null, `na TV o clique em ${action} não abre diálogo`);
  }
  ok('Modo TV: somente leitura, os cliques fora dos controles da TV não abrem diálogos (' + inert.length + ' verificados)');

  // 5. A conta da TV também só lê: a TV dela não traz botões que gravam.
  await clickTvOption(page, '[data-action="tv-exit"]');
  await page.waitForSelector('#filters, .curve-dashboard');
  const context = await browser.createBrowserContext();
  try {
    const viewer = await context.newPage();
    await viewer.setViewport({width: 1440, height: 1000});
    await viewer.goto(`http://127.0.0.1:${port}/`, {waitUntil: 'networkidle0'});
    await viewer.waitForSelector('#login-user');
    await viewer.type('#login-user', 'tv');
    await viewer.type('#login-password', 'tv-pass-2026-xx');
    await viewer.click('.login-submit');
    await viewer.waitForSelector('#shell');
    await viewer.evaluate(() => { location.hash = 'curve'; });
    if (!(await viewer.$('.tv-deck'))) await viewer.click('[data-action="tv-start"]');
    await viewer.waitForSelector('.tv-deck .tv-slide');
    await viewer.evaluate(() => { location.hash = 'curve'; });
    await viewer.waitForSelector('.tv-deck .tv-slide[data-title="Cobrança de prazos"] .collection-fleet');
    assert.equal(await viewer.$$eval('.tv-deck [data-action="promise-open"], .tv-deck [data-action="actual-edit"]', nodes => nodes.length), 0,
      'a conta da TV não tem botões que gravam');
  } finally {
    await context.close();
  }
  ok('A conta da TV vê a cobrança por frota, sem Nova data prometida nem Apontar');

  assert.deepEqual(problems, []);
  ok('Console sem erros');
} finally {
  await browser?.close();
  server.kill();
}
