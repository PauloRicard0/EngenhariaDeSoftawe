import {clickTvOption} from './tv_browser_options.mjs';
// Confere no navegador a Oficina 3D (V6.7.0, reunida em uma tela na V6.9.9): indicadores, quadro de fluxo, cor da planta por Fila, Ocupação e Avanço.
// Sobe tests/qa_demo_server.py com dados fictícios.
//   OFFICE_QA_DEPS=<pasta com puppeteer-core e @sparticuz/chromium> node tests/check_round_670.mjs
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
const port = 20000 + Math.floor(Math.random() * 2000);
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
    if (['error', 'warning'].includes(message.type()) && !/favicon|GPU stall|WebGL|403|409|422/.test(message.text())) problems.push(message.text());
  });
  const text = selector => page.$eval(selector, node => node.textContent.replace(/\s+/g, ' ').trim());
  const count = selector => page.$$eval(selector, nodes => nodes.length);
  const state = () => page.evaluate(async () => (await fetch('/api/state')).json());
  const open = async section => {
    await page.click(`[data-action="office-section"][data-id="${section}"]`);
    await page.waitForFunction(id => document.querySelector(`[data-action="office-section"][data-id="${id}"]`)?.getAttribute('aria-pressed') === 'true' &&
      document.querySelector('#office-scene canvas, #plant2d-host:not([hidden]) .pz'), {timeout: 15000}, section);
  };
  await page.goto(`http://127.0.0.1:${port}/`, {waitUntil: 'networkidle0'});
  await page.type('#login-user', 'admin');
  await page.type('#login-password', 'admin-pass-2026');
  await page.click('.login-submit');
  await page.waitForSelector('#shell');
  await page.evaluate(() => { location.hash = 'office'; });
  await page.waitForSelector('.flow-row');

  // 1. Ocupação: indicadores coerentes e cartão da frota nos detalhes do box, abertos na linha dele.
  assert.equal(await text('.page-head h1'), 'Oficina 3D');  // 12.6: título igual ao menu
  const total = Number(await text('.twin-live-kpis > div:nth-child(1) strong'));
  const occupied = Number(await text('.twin-live-kpis > div:nth-child(2) strong'));
  assert.ok(total >= occupied && occupied > 0, 'ocupadas de uma quantidade maior ou igual de vagas');
  const rate = await count('.flow-row') + await count('.flow-idle-box');
  assert.ok(rate >= total, 'o quadro tem um cartão por box com movimento e os livres na faixa (' + rate + ' de ' + total + ' boxes)');
  await page.waitForSelector('#office-scene canvas');
  const boxSelect = '[name="officeBox"]';
  const occupiedBox = await page.$$eval(`${boxSelect} option`, options => options.find(option => /Caminh/.test(option.textContent)).value);
  await page.select(boxSelect, occupiedBox);
  await page.waitForSelector('.flow-row.is-selected #office-detail .office-fleet-card');
  const card = await text('.office-fleet-card');
  assert.match(card, /Frota QA-\d+/);
  assert.match(card, /Entrada (registrada|sugerida)/);
  assert.match(card, /Próxima etapa|Todas as etapas/);
  assert.match(await text('.office-box-slots'), /^\d+ de \d+ vagas? ocupadas?$/);
  await page.waitForFunction(() => /^\d+(,\d+)?%$/.test(document.querySelector('.office-fleet-card-pct strong')?.textContent || ''));
  ok('Indicadores de boxes e vagas, uma linha por box e cartão da frota com entrada e próxima etapa nos detalhes do box');

  // 2. Fluxo do box: indicadores, um cartão por box, cada frota em uma única fila e atrasadas antes das antecipadas.
  const data = await state();
  const queued = new Map();
  for (const [box, list] of Object.entries(data.box_queue)) for (const item of list) queued.set(item.fleet, {...item, box});
  assert.ok(queued.size >= 3, 'o cenário tem fila de entrada');
  assert.equal(queued.size, Object.values(data.box_queue).reduce((sum, list) => sum + list.length, 0), 'uma entrada por frota');
  const waiting = Object.values(data.box_pressure).flatMap(item => item.waiting.map(entry => entry.fleet));
  const blocked = [...queued.values()].filter(entry => !entry.ready).map(entry => entry.fleet);
  await open('fila');
  const titles = await page.$$eval('.twin-live-kpis > div > small:first-child', nodes => nodes.map(node => node.textContent.trim()));
  assert.deepEqual(titles, ['Vagas físicas', 'Ocupação confirmada', 'A confirmar', 'Vagas livres', 'Frotas na fila', 'Saídas indeterminadas', 'Impedimentos ativos']);
  assert.match(await text('.twin-live-kpis > div:nth-child(5) strong'), /^\d+$/);
  const fleetsInQueues = await page.$$eval('.flow-fleet [data-action="queue-fleet"]', nodes => nodes.map(node => node.dataset.id));
  assert.deepEqual([...fleetsInQueues].sort(), [...waiting].sort(), 'cada frota liberada aparece na fila de um só box');
  assert.equal(new Set(fleetsInQueues).size, fleetsInQueues.length);
  const lateFirst = await page.$$eval('.flow-queue', lists => lists.every(list => {
    const marks = [...list.children].map(item => item.classList.contains('is-late'));
    return marks.every((late, index) => late || marks.slice(index).every(next => !next));
  }));
  assert.ok(lateFirst, 'em cada fila, as atrasadas vêm antes das antecipadas');
  const blockedShown = await page.$$eval('.flow-blocked [data-action="queue-fleet"]', nodes => nodes.map(node => node.dataset.id));
  assert.ok(blockedShown.every(fleet => blocked.includes(fleet)) && blockedShown.length <= blocked.length);
  assert.ok(!blockedShown.some(fleet => fleetsInQueues.includes(fleet)), 'quem espera predecessora não entra na fila do box');
  assert.equal(await count('.queue-row'), 0, 'a lista antiga de entradas saiu da tela');
  ok('Fluxo do box: indicadores, uma fila por box com cada frota só uma vez, atrasadas primeiro e as que esperam predecessora à parte');

  // 3. Clicar na frota abre a ficha; a legenda da planta só destaca; "Entrar" aparece apenas na primeira da fila com vaga livre.
  const firstFleet = await page.$eval('.flow-fleet [data-action="queue-fleet"]', node => node.dataset.id);
  await page.click('.flow-fleet [data-action="queue-fleet"]');
  await page.waitForSelector('#passport-host .passport-detail');
  assert.ok((await text('#dialog-title')).includes(firstFleet));
  assert.equal(await page.evaluate(() => location.hash),'#office');
  await page.click('dialog [data-action="close"]');
  await page.waitForSelector('.flow-row');
  await open('fila');
  await page.waitForSelector('.flow-row');
  const legend = await page.$$eval('.plant-key button span', nodes => nodes.map(node => node.textContent));
  assert.deepEqual(legend, ['Entrada em atraso', 'Frota liberada em espera', 'Sem fila', 'Indisponível'].slice(0, legend.length));
  assert.equal(await page.$eval('.plant-key', node => node.getAttribute('aria-label')), 'Fila real por box');
  const enters = await page.$$eval('[data-action="box-enter"]', nodes => nodes.map(node => node.closest('.flow-row').querySelector('.flow-free') ? node.closest('li').querySelector('.flow-rank').textContent : 'sem vaga'));
  assert.ok(enters.every(rank => rank === '1'), '"Entrar" só na primeira frota de um box com vaga livre');
  ok('Fluxo do box: detalhe da frota em Frotas, legenda da planta e botão "Entrar" só para a primeira da fila com vaga livre');

  // 4. A cor do box na planta segue a fila (planta 2D, mesma regra da 3D).
  await page.click('[data-action="office-view"][data-id="2d"]');
  await page.waitForSelector('#plant2d-host .pz');
  // "Fila real por box": só frotas liberadas (ready) contam; quem espera predecessora não pinta o box.
  const lateBoxes = new Set([...queued.values()].filter(entry => entry.late && entry.ready === true).map(entry => entry.box));
  // Um box pode ocupar mais de uma área; as áreas indisponíveis (fx-blocked) sempre aparecem em vermelho.
  const zonesOfLate = data.config.resources.boxes.filter(box => lateBoxes.has(box.id)).reduce((sum, box) => sum + box.positions.length, 0);
  assert.equal(await count('#plant2d-host .pz.tone-critical:not(.fx-blocked)'), zonesOfLate);
  assert.equal(Number(await text('.plant-key button[data-id="critical"] b')), lateBoxes.size);
  ok('Boxes com entrada em atraso ficam vermelhos na planta e a legenda conta os mesmos boxes');

  // 5. A cor escolhida para a planta fica lembrada ao recarregar.
  await page.reload({waitUntil: 'networkidle0'});
  await page.waitForSelector('.flow-row');
  assert.equal(await page.$eval('[data-action="office-section"][data-id="fila"]', node => node.getAttribute('aria-pressed')), 'true');
  ok('A cor escolhida para a planta volta na próxima visita');

  // 6. Colorir por Avanço: a frota escolhida mostra planejado, realizado e desvio nos detalhes do box e o mapa colore pelo plano.
  await open('avanco');
  await page.waitForSelector('.plant-key[aria-label="Avanço frente ao plano"]');
  const fleets = await page.$$eval('[name="officeFleet"] option', options => options.map(option => option.value).filter(Boolean));
  assert.ok(fleets.length > 3);
  await page.select('[name="officeFleet"]', fleets[2]);
  await page.waitForSelector('.flow-row.is-selected #office-detail .office-progress-detail');
  await page.waitForFunction(() => /Planejado/.test(document.querySelector('#office-detail .office-progress-detail')?.textContent || ''), {timeout: 15000});
  assert.match(await text('#office-detail .office-progress-detail'), new RegExp('Avanço da frota até'));
  const deviation = await text('#office-detail .office-progress-values div:nth-child(3) dd');
  assert.match(deviation, /^[+-−]?\d+(,\d)? pp$/);
  assert.equal(await count('#office-detail .office-progress-bars span'), 2);
  // A cor do box vem do desvio: a frota abaixo do plano deixa o box vermelho no mapa 2D.
  await page.click('[data-action="office-view"][data-id="2d"]');
  await page.waitForSelector('#plant2d-host .pz');
  assert.ok(await count('#plant2d-host .pz.tone-critical') + await count('#plant2d-host .pz.tone-done') > 0);
  ok('Colorir por Avanço: o box mostra planejado, realizado e desvio da frota escolhida, e o mapa colore pelo plano');

  // 7. Modo TV (V6.9.10): a Oficina passa a mesma tela normal (indicadores e planta, quadro do fluxo do box) e o detalhamento.
  // Desde a V11 o Modo TV começa pelo início da rotação (Resumo geral); avança até chegar à Oficina.
  await page.click('[data-action="tv-start"]');
  await page.waitForSelector('.tv-deck .tv-slide');
  for (let press = 0; press < 80 && await page.evaluate(() => location.hash) !== '#office'; press++) {
    await page.click('[data-action="tv-next"]');
    await wait(150);
  }
  assert.equal(await page.evaluate(() => location.hash), '#office', 'a rotação da TV chega à Oficina');
  await page.waitForSelector('.tv-deck .tv-slide');
  const slides = await page.$$eval('.tv-slide', nodes => nodes.map(node => node.dataset.title));
  for (const title of ['Planta da oficina', 'Fluxo do box', 'Detalhamento por box e ativo'])
    assert.ok(slides.includes(title), title + ' na TV: ' + slides.join(', '));
  assert.equal(await count('.tv-slide .queue-row'), 0, 'a lista antiga de entradas saiu da TV');
  // Desde a V11 a planta ocupa o quadro inteiro na TV (os indicadores ficam na tela normal) e o fluxo usa cartões
  // compactos, com a lista de quem está no box.
  assert.equal(slides[0], 'Planta da oficina');
  assert.ok(await count('.tv-slide .office-plant-panel #office-scene') + await count('.tv-slide .office-plant-panel #plant2d-host') >= 1, 'a planta ocupa a largura toda, no primeiro quadro');
  assert.equal(await count('.tv-slide .office-kpis .kpi'), 0, 'os indicadores ficam fora da TV');
  assert.ok(await count('.tv-slide .flow-board-grid .flow-row') >= 1, 'o quadro do fluxo do box aparece na TV');
  const inBox = await page.$$eval('.tv-slide .movement-tv-list > div', nodes => nodes.map(node => node.innerText.replace(/\s+/g, ' ').trim()));
  assert.ok(inBox.some(line => /No box|Posição sugerida/.test(line)), 'quem está no box aparece no cartão do fluxo');
  assert.equal(await count('.tv-slide .flow-fleet[draggable]'), 0, 'a TV não arrasta frotas');
  assert.equal(await count('.tv-slide [data-action="box-enter"], .tv-slide [data-action="box-exit"], .tv-slide [data-action="box-move"]'), 0, 'a TV não tem botões de entrada e saída');
  for (const hidden of ['.flow-tools', '.flow-rules', '.office-pickers']) {
    assert.ok(await page.$$eval('.tv-slide ' + hidden, nodes => nodes.every(node => getComputedStyle(node).display === 'none')), hidden + ' fica fora da TV');
  }
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth) <= 1, true);
  await clickTvOption(page, '[data-action="tv-exit"]');
  await page.waitForSelector('.flow-row');
  ok('Modo TV: Planta em quadro inteiro, Fluxo do box e Detalhamento, sem controles de edição');

  // 8. Celular e tema escuro: sem rolagem horizontal em nenhuma visão.
  await page.setViewport({width: 390, height: 844});
  // No celular o tema fica no menu lateral (V12.1.1); a ação fecha o menu.
  const toggleTheme = async () => {
    await page.click('[data-action="menu"]');
    await page.waitForSelector('.sidebar.open .side-foot [data-action="menu-theme"]');
    await page.click('.side-foot [data-action="menu-theme"]');
    await page.waitForFunction(() => !document.querySelector('.sidebar.open'));
  };
  await toggleTheme();
  for (const section of ['ocupacao', 'avanco', 'fila']) {
    await page.click(`[data-action="office-section"][data-id="${section}"]`);
    await page.waitForFunction(id => document.querySelector(`[data-action="office-section"][data-id="${id}"]`)?.getAttribute('aria-pressed') === 'true', {}, section);
    await wait(600);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    assert.ok(overflow <= 1, `${section}: rolagem horizontal de ${overflow}px em 390 px`);
  }
  await toggleTheme();
  await page.click('[data-action="office-section"][data-id="ocupacao"]');
  ok('Sem rolagem horizontal em 390 px com a planta colorida por Ocupação, Avanço e Fila, no tema escuro');

  assert.deepEqual(problems, [], 'sem erros no console: ' + problems.join(' | '));
  ok('Console sem erros');
} finally {
  await browser.close();
  server.kill();
}
