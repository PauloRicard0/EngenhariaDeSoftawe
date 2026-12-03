// Confere no navegador a fila por box (V6.9.5): painel "Fila por box" na Curva S, realizadas e pendentes nos cartões de grupo e de setor,
// frota liberada antes do planejado no cartão de Ações, Fila da oficina, metas da fila alta e telas sem rolagem horizontal.
// Sobe tests/qa_queue_server.py (box ocupado por frota parada, três frotas atrasadas e duas antecipadas pela lavagem).
//   OFFICE_QA_DEPS=<pasta com puppeteer-core e @sparticuz/chromium> node tests/check_box_queue.mjs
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
const port = 30000 + Math.floor(Math.random() * 2000);
const server = spawn('python3', [fileURLToPath(new URL('./qa_queue_server.py', import.meta.url)), String(port)],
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
  await page.setViewport({width: 1366, height: 900});
  page.on('pageerror', error => problems.push(error.message));
  page.on('console', message => {
    if (['error', 'warning'].includes(message.type()) && !/favicon|GPU stall|WebGL|403|409|422|Failed to load resource/.test(message.text())) problems.push(message.text());
  });
    const text = selector => page.$eval(selector, node => node.innerText.replace(/\s+/g, ' ').trim());
  const texts = selector => page.$$eval(selector, nodes => nodes.map(node => node.innerText.replace(/\s+/g, ' ').trim()));
  const count = selector => page.$$eval(selector, nodes => nodes.length);
  const api = (path, body) => page.evaluate(async (url, payload) => {
    const response = await fetch('/api/' + url, payload === undefined ? {} : {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)});
    return {status: response.status, body: await response.json()};
  }, path, body);
  const noSideScroll = async label => {
    const wide = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    assert.ok(wide <= 1, label + ': rolagem horizontal de ' + wide + 'px');
  };
  const open = async hash => {
    await page.evaluate(value => { location.hash = value; }, hash);
    await wait(600);
  };
  const boxRow = box => page.evaluateHandle(name => [...document.querySelectorAll('.box-queue-row')]
    .find(row => row.querySelector('strong')?.textContent.trim() === name), box);

  await page.goto(`http://127.0.0.1:${port}/`, {waitUntil: 'networkidle0'});
  await page.type('#login-user', 'admin');
  await page.type('#login-password', 'admin-pass-2026');
  await page.click('.login-submit');
  await page.waitForSelector('#shell');

  // 1. O servidor manda a fila por box: quem espera, desde quando, e o que é antecipada.
  const state = (await api('state')).body;
  const pressure = state.box_pressure;
  assert.deepEqual(Object.keys(pressure).sort(), ['BOX 1', 'BOX 2', 'LAVAGEM']);
  assert.deepEqual(pressure['BOX 1'].waiting.map(item => item.fleet).sort(), ['R1953', 'R1955', 'R2004']);
  assert.deepEqual(pressure['BOX 1'].occupants, ['R100']);
  const early = pressure['BOX 1'].waiting.find(item => item.fleet === 'R2004');
  assert.deepEqual([early.early, early.late], [true, false]);
  assert.match(early.released_at, /^\d{4}-\d\d-\d\dT\d\d:\d\d$/);
  assert.deepEqual(state.config.targets && [state.config.targets.queue_fleets, state.config.targets.queue_days], [3, 5]);
  ok('O servidor informa as frotas liberadas por box, a antecipada pela lavagem e as metas da fila alta');

  // 2. Curva S: faixa Fluxo do box, com nível, ocupante, frotas esperando e o critério da fila alta escrito.
  await open('curve');
  await page.waitForSelector('.queue-ticket');
  assert.equal(await count('.queue-station'), 3);
  assert.equal(await count('.queue-station[data-level="high"]'), 2);
  assert.equal(await count('.queue-ticket:not(.wait-unknown)'), 6);
  assert.match(await text('.queue-station[data-box="BOX 1"]'), /R2004/);
  assert.match(await text('.wait-legend'), /2 d 12 h.*5 d/);
  // Os indicadores secundários da Curva S ficam no painel recolhível; abre como o usuário faria.
  if (!await page.$eval('details.curve-extra', node => node.open)) await page.click('details.curve-extra > summary');
  assert.match(await text('.kpi-link:nth-child(5)'), /Boxes com fila alta\s*2 de 3 boxes com frota esperando/);
  ok('Curva S: Box 1 e Box 2 em fila alta, ocupante, vaga livre em Lavagem e critério da fila alta escrito');

  // 3. Grupo e setor trazem realizadas e pendentes junto das vencidas (alternância Grupo / Setor de "Onde está o atraso").
  await page.click('[data-action="curve-lens"][data-id="group"]');
  const tally = await texts('.group-row .tally');
  assert.deepEqual(tally.length, 1);
  assert.match(tally[0], /^8 realizadas · 16 pendentes \(\d+ vencidas?\)$/);
  await page.click('[data-action="curve-lens"][data-id="sector"]');
  const sectors = await page.$$eval('.sector-row', rows => rows.map(row => [row.dataset.sector, row.querySelector('.sector-row-bar small').innerText.replace(/\s+/g, ' ').trim()]));
  // Desde a V11 o atraso é agrupado por equipe: a EQUIPE CALDEIRARIA atende Caldeiraria (1 · 15) e Lavagem (7 · 1).
  const bySector = Object.fromEntries(sectors);
  assert.deepEqual(Object.keys(bySector), ['EQUIPE CALDEIRARIA']);
  assert.match(bySector['EQUIPE CALDEIRARIA'], /^8 realizadas · 16 pendentes \(\d+ vencidas\)$/);
  assert.equal(bySector['EQUIPE CALDEIRARIA'], tally[0], 'equipe e grupo somam as mesmas etapas');
  const bar = await page.$eval('.group-row .tally-bar', node => ({label: node.getAttribute('aria-label'), parts: [...node.children].map(child => child.className)}));
  assert.match(bar.label, /8 realizadas · 16 pendentes .* de 24 no plano/);
  assert.deepEqual(bar.parts, ['is-done', 'is-open', 'is-late']);
  ok('Grupo e setor mostram realizadas, pendentes e vencidas, com barra e texto alternativo');

  // 4. Ações e pendências: a frota antecipada aparece como liberada e pode ser apontada; a atrasada diz há quanto espera.
  await open('actions');
  await page.waitForSelector('.action-fleet', {timeout: 30000});
  // Desde a V10 o cartão identifica a frota em data-fleet; o título é o equipamento.
  const card = fleet => page.evaluate(name => {
    const found = document.querySelector(`.action-fleet[data-fleet="${name}"]`);
    return found ? {text: found.innerText.replace(/\s+/g, ' '),
      button: found.querySelector('.frota-card-actions [data-action="stage-quick"]')?.textContent.trim()} : null;
  }, fleet);
  const r2004 = await card('R2004');
  assert.match(r2004.text, /Na fila do box/);
  assert.match(r2004.text, /Liberada para Box 1 há \d+ d/);
  assert.doesNotMatch(r2004.text, /Programada/);
  assert.equal(r2004.button, 'Iniciar', 'liberada antes do planejado, a frota já pode ser iniciada');
  const r1953 = await card('R1953');
  assert.match(r1953.text, /Liberada para Box 1 há \d+ d/);
  assert.match(r1953.text, /atrasad|vencida/i, 'a liberada fora do prazo mostra o atraso');
  assert.match((await card('R3001')).text, /Aguardando entrada em Lavagem há \d+ d/);
  await page.click('[data-action="action-lens"][data-id="queue"]');
  assert.equal(await count('.action-fleet'), 6, 'a lente "Na fila" lista as 6 frotas que esperam box');
  ok('Cartão da frota: liberada aparece "Na fila do box" com o box e a espera e pode ser iniciada; sem predecessoras diz "Aguardando entrada"; a lente "Na fila" as reúne');

  // 5. Clicar na frota do quadro de fluxo abre o detalhe dela em Frotas, com a liberação para o box.
  await open('office');
  await page.waitForSelector('[data-action="office-section"][data-id="fila"]', {timeout: 30000});
  await page.click('[data-action="office-section"][data-id="fila"]');
  await page.waitForSelector('.flow-row[data-box="BOX 1"]');
  // O quadro é compacto: a fila de cada box aparece ao abrir o box.
  if (!await page.$('.flow-row[data-box="BOX 1"].is-selected')) await page.click('.flow-row[data-box="BOX 1"] .flow-box-name');
  await page.waitForSelector('.flow-row[data-box="BOX 1"].is-selected [data-action="queue-fleet"][data-id="R2004"]');
  await page.click('.flow-row[data-box="BOX 1"] [data-action="queue-fleet"][data-id="R2004"]');
  await page.waitForSelector('#passport-host .passport-detail');
  assert.equal(await page.evaluate(() => location.hash), '#office');
  assert.match(await text('#dialog-title'), /R2004/);
  assert.match(await text('#passport-host'), /Fila operacional.*Box 1.*\dª de \d/i);
  await page.click('dialog [data-action="close"]');
  ok('A frota da fila abre seu passaporte e conserva o box selecionado ao fechar');

  // 6. Fluxo do box: KPIs, antecipada e atrasadas com o tempo de liberação, um box por cartão.
  await page.waitForSelector('.flow-row', {timeout: 30000});
  // 12.5.5+: indicadores do painel "Situação agora".
  const kpis = await texts('.twin-live-kpis > div');
  assert.equal(kpis.length, 7, 'sete indicadores do painel Situação agora');
  assert.match(kpis[4], /^Frotas na fila\s*6\b/);
  // O quadro é compacto (V10.3+): a fila de cada box aparece ao abrir o box. Percorre os três.
  assert.equal(await count('.flow-row'), 3);
  const opened = {};
  for (const box of ['BOX 1', 'BOX 2', 'LAVAGEM']) {
    if (!await page.$(`.flow-row[data-box="${box}"].is-selected`)) await page.click(`.flow-row[data-box="${box}"] .flow-box-name`);
    await page.waitForSelector(`.flow-row[data-box="${box}"].is-selected`);
    opened[box] = {
      text: await text(`.flow-row[data-box="${box}"]`),
      fleets: await texts(`.flow-row[data-box="${box}"] .flow-fleet`),
      late: await count(`.flow-row[data-box="${box}"] .flow-fleet.is-late`),
      enter: await count(`.flow-row[data-box="${box}"] [data-action="box-enter"]`),
      // A fila aparece uma vez só: na coluna do cartão, não no painel do box embutido.
      repeated: await count(`.flow-row[data-box="${box}"] .office-queue-detail, .flow-row[data-box="${box}"] .queue-ticket`),
    };
  }
  const rows = Object.values(opened).flatMap(item => item.fleets);
  assert.ok(rows.some(row => /R2004.*liberada há \d+ d.* · antecipada/.test(row)), 'a antecipada tem texto próprio');
  assert.ok(rows.some(row => /R1953.*liberada há \d+ d/.test(row)));
  assert.equal(Object.values(opened).reduce((sum, item) => sum + item.late, 0), 4);
  assert.match(opened['BOX 1'].text, /Aguardando vaga/);
  assert.match(opened['BOX 1'].text, /Saída a confirmar/);
  // Com o relógio fixo (quinta, 14:00) a oficina está no expediente; com PCM_QA_REAL_CLOCK=1, fora dele a frota não entra agora e o cartão diz o motivo.
  if (/Fora do expediente da oficina/.test(opened['LAVAGEM'].text)) {
    assert.match(opened['LAVAGEM'].text, /R3001.*Fora do expediente da oficina/);
    assert.equal(opened['LAVAGEM'].enter, 0, 'fora do expediente não há Entrar');
  } else {
    assert.match(opened['LAVAGEM'].text, /Pode entrar agora.*R3001/i);
    assert.equal(opened['LAVAGEM'].enter, 1, 'a primeira da fila entra pelo botão se a automática não ocorrer');
  }
  assert.equal(opened['BOX 1'].enter, 0, 'box cheio não oferece Entrar');
  for (const [box, item] of Object.entries(opened)) assert.equal(item.repeated, 0, box + ': a fila não se repete no painel do box');
  ok('Fluxo do box: KPIs, antecipada e atrasadas com o tempo de liberação, vaga livre com Entrar só onde cabe');

  // 7. As metas mudam o nível: com limite alto, o Box 1 deixa de ser fila alta.
  const current = (await api('state')).body;
  const targets = {...current.config.targets, queue_fleets: 5, queue_days: 30};
  assert.equal((await api('targets', {targets, revision: current.revision})).status, 200);
  assert.equal((await api('targets', {targets: {...targets, queue_fleets: 1}, revision: current.revision + 1})).status, 422);
  await page.reload({waitUntil: 'networkidle0'});
  await page.waitForSelector('#shell');
  await open('curve');
  await page.waitForSelector('.queue-station');
  assert.equal(await count('.queue-station[data-level="high"]'),0);
  assert.match(await text('.wait-legend'), /15 d.*30 d/);
  ok('Metas da fila alta (frotas e dias) mudam o nível do box e o critério escrito na tela');

  // 8. Sem rolagem horizontal.
  for (const width of [1366, 768, 390]) {
    await page.setViewport({width, height: 900});
    for (const hash of ['curve', 'actions']) {
      await open(hash);
      await wait(500);
      await noSideScroll(hash + ' a ' + width + ' px');
    }
  }
  ok('Curva S e Ações sem rolagem horizontal a 1366, 768 e 390 px');

  await api('logout', {});
  assert.deepEqual(problems, [], 'sem erros no console');
  console.log('check_box_queue: todos os testes passaram');
} finally {
  await browser.close();
  server.kill();
}
