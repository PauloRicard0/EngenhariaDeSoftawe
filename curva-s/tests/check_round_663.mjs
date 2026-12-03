// Confere no navegador as melhorias da V6.6.3: filtro de setor do Gantt, avanço físico no cartão da fila de ações e
// ícones e formatos 3D dos equipamentos (por classe e por frota). Sobe tests/qa_demo_server.py com dados fictícios.
//   OFFICE_QA_DEPS=<pasta com puppeteer-core e @sparticuz/chromium> node tests/check_round_663.mjs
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
const wait = ms => new Promise(done => setTimeout(done, ms));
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

  // 1. Gantt: o filtro de setor vale para as atividades também no agrupamento por equipamento.
  await page.evaluate(() => { location.hash = 'gantt'; });
  await page.waitForSelector('.gantt-bar.p');
  const planned = () => page.$$eval('.gantt-bar.p[data-planned-fleet]', bars => Object.fromEntries(
    bars.map(bar => [bar.dataset.plannedFleet + '|' + bar.dataset.firstDay + '|' + bar.dataset.lastDay, 1])));
  const envelope = () => page.$$eval('.gantt-bar.p[data-planned-fleet]', bars => {
    const result = {};
    for (const bar of bars) {
      const fleet = bar.dataset.plannedFleet, current = result[fleet] || [bar.dataset.firstDay, bar.dataset.lastDay];
      result[fleet] = [current[0] < bar.dataset.firstDay ? current[0] : bar.dataset.firstDay, current[1] > bar.dataset.lastDay ? current[1] : bar.dataset.lastDay];
    }
    return result;
  });
  const all = await envelope();
  const sectors = await page.$$eval('#filters [name="sector"] option', options => options.map(option => option.value).filter(Boolean));
  assert.ok(sectors.includes('Mecânica') && sectors.length >= 3);
  await page.select('#filters [name="sector"]', 'Mecânica');
  await page.waitForFunction(() => document.querySelector('#filters [name="sector"]').value === 'Mecânica');
  await wait(500);
  const byFleet = await envelope();
  await page.select('#filters [name="ganttMode"]', 'task');
  await wait(500);
  const names = await page.$$eval('.gantt-step-name', nodes => nodes.map(node => node.textContent));
  assert.ok(names.length > 0 && names.every(name => /Mecânica/.test(name)), 'só etapas Mecânica: ' + names.join(' | '));
  const byActivity = await envelope();
  assert.deepEqual(byFleet, byActivity, 'a barra da frota cobre só as atividades do setor');
  assert.ok(Object.keys(byFleet).some(fleet => all[fleet] && (byFleet[fleet][0] !== all[fleet][0] || byFleet[fleet][1] !== all[fleet][1])),
    'o período da frota encolhe para o das atividades Mecânica');
  assert.ok(Object.keys(byFleet).every(fleet => all[fleet][0] <= byFleet[fleet][0] && byFleet[fleet][1] <= all[fleet][1]));
  await page.select('#filters [name="ganttMode"]', 'fleet');
  await page.select('#filters [name="sector"]', '');
  await wait(500);
  assert.deepEqual(await envelope(), all);
  ok('Gantt: com o setor Mecânica a barra da frota cobre só a etapa Mecânica, nos dois agrupamentos; sem filtro volta ao período inteiro');

  // 2. Frotas (V10+): o cartão mostra o avanço da frota; a ficha mostra desvio em pp, planejado e realizado.
  await page.evaluate(() => { location.hash = 'actions'; });
  await page.waitForSelector('.action-fleet');
  await page.waitForFunction(() => [...document.querySelectorAll('.action-fleet [data-progress-fleet-gauge] b')].every(node => /%$/.test(node.textContent.trim())), {timeout: 15000});
  const gauges = await page.$$eval('.action-fleet .fleet-tile-footer .stage-gauge b', nodes => nodes.map(node => node.textContent.trim()));
  assert.ok(gauges.length >= 5);
  for (const gauge of gauges) assert.match(gauge, /^\d+(,\d+)?%$/);
  await page.click('.action-fleet .action-fleet-toggle');
  await page.waitForFunction(() => /Avanço até/.test(document.querySelector('.frota-detail [data-progress-sheet]')?.textContent || ''), {timeout: 15000});
  const sheet = await page.$eval('.frota-detail [data-progress-sheet]', node => node.innerText.replace(/\s+/g, ' ').trim());
  assert.match(sheet, /Avanço até \d{2}\/\d{2}\/\d{4}/);
  assert.match(sheet, /[+-]?\d+(,\d)? pp/);
  assert.match(sheet, /Planejado \d+(,\d+)?%/);
  assert.match(sheet, /Realizado \d+(,\d+)?%/);
  ok('O cartão mostra o avanço da frota e a ficha traz o desvio em pp, o planejado e o realizado');

  // 3. Administração → Cadastros → Ícones e formatos 3D: escolha por classe, prévia, gravação e efeito na Oficina.
  await page.evaluate(() => { location.hash = 'settings/aparencia3d'; });
  await page.waitForSelector('#office-looks-form');
  const classes = await page.$$eval('#office-looks-form tbody tr', rows => rows.map(row => row.dataset.lookClass));
  assert.ok(classes.includes('Reboques') && classes.includes('Veículos leves'));
  const models = await page.$$eval('#office-looks-form tbody tr:first-child [name="look_model"] option', options => options.map(option => option.value));
  assert.ok(['tractor', 'truck', 'tanker', 'trailer', 'loader', 'combine', 'pump', 'reel', 'car', 'bike', 'generic'].every(key => models.includes(key)));
  const row = cls => `#office-looks-form tbody tr[data-look-class="${cls}"]`;
  const choose = async (cls, name, value) => {
    await page.select(`${row(cls)} [name="${name}"]`, value);
  };
  const shapeLabel = cls => page.$eval(row(cls) + ' .shape-art', node => node.getAttribute('aria-label'));
  assert.equal(await shapeLabel('Veículos leves'), 'Veículo leve');
  await choose('Veículos leves', 'look_model', 'bike');
  assert.equal(await shapeLabel('Veículos leves'), 'Motocicleta');
  await choose('Reboques', 'look_model', 'tanker');
  await choose('Tratores', 'look_icon', '15_trator_pesado');
  assert.match(await page.$eval(row('Tratores') + ' .office-icon-preview', node => node.src), /15_trator_pesado/);
  await choose('Tratores', 'look_icon', '');
  assert.doesNotMatch(await page.$eval(row('Tratores') + ' .office-icon-preview', node => node.src), /15_trator_pesado/);
  await choose('Caminhões', 'look_icon', '19_caminhao_bau');
  assert.equal(await shapeLabel('Caminhões'), 'Caminhão carroceria', 'o ícone Caminhão baú sugere o formato caminhão');
  await page.click('[data-action="office-looks-save"]');
  await toast(page, 'Ícones e formatos 3D salvos');
  const saved = (await state(page)).config.office_looks.classes;
  assert.deepEqual(saved, {Caminhões: {icon: '19_caminhao_bau'}, Reboques: {model: 'tanker'}, 'Veículos leves': {model: 'bike'}});
  await page.waitForSelector('#office-looks-form');
  assert.equal(await page.$eval(row('Reboques') + ' [name="look_model"]', node => node.value), 'tanker');
  // Descartar e "Voltar tudo ao automático" não gravam sozinhos.
  await page.click('[data-action="office-looks-auto"]');
  assert.equal(await page.$eval(row('Reboques') + ' [name="look_model"]', node => node.value), '');
  assert.deepEqual((await state(page)).config.office_looks.classes, saved);
  await page.click('[data-action="office-looks-discard"]');
  await page.waitForSelector('#office-looks-form');
  assert.equal(await page.$eval(row('Reboques') + ' [name="look_model"]', node => node.value), 'tanker');
  ok('Ícone e formato 3D por classe: prévias ao escolher, gravação no servidor, "Voltar ao automático" e "Descartar" só mudam a tela');

  // 4. Na Oficina: o formato da classe vale para as frotas e a escolha da própria frota vale mais.
  await page.evaluate(() => { location.hash = 'office'; });
  await page.waitForSelector('.office-fleet-plate', {timeout: 20000});
  const models3d = () => page.$$eval('.office-fleet-plate', plates => Object.fromEntries(plates.map(plate => [plate.querySelector('strong').textContent, plate.dataset.model])));
  const data = await state(page);
  const fleetsOf = cls => [...new Set(data.tasks.filter(task => task.class === cls).map(task => task.fleet))];
  const placed = await models3d();
  for (const fleet of fleetsOf('Reboques').filter(fleet => placed[fleet])) assert.equal(placed[fleet], 'tanker', 'reboque como caminhão tanque');
  for (const fleet of fleetsOf('Veículos leves').filter(fleet => placed[fleet])) assert.equal(placed[fleet], 'bike');
  const reboque = fleetsOf('Reboques').find(fleet => placed[fleet]);
  assert.ok(reboque, 'há um reboque na planta');
  await page.evaluate(() => { location.hash = 'settings/equipamentos'; });
  await page.waitForSelector('[data-action="equipment"][data-id]');
  // As frotas ficam recolhidas dentro do cartão da classe: abre a classe do reboque antes de editar.
  await page.$eval(`[data-action="equipment"][data-id="${reboque}"]`, node => node.closest('.structure-group').querySelector('[aria-controls^="structure-fleets-"]').click());
  await page.click(`[data-action="equipment"][data-id="${reboque}"]`);
  await page.waitForSelector('#modal-form [name="office_model"]');
  assert.equal(await page.$eval('#modal-form .office-model-choice .shape-art', node => node.getAttribute('aria-label')), 'Caminhão tanque');
  await page.select('#modal-form [name="office_model"]', 'generic');
  assert.equal(await page.$eval('#modal-form .office-model-choice .shape-art', node => node.getAttribute('aria-label')), 'Equipamento genérico');
  await page.click('#modal-form button.primary');
  await toast(page, 'Equipamento salvo');
  assert.equal((await state(page)).config.equipment.find(row => row.fleet === reboque).office_model, 'generic');
  await page.evaluate(() => { location.hash = 'office'; });
  await page.waitForSelector('.office-fleet-plate', {timeout: 20000});
  const after = await models3d();
  assert.equal(after[reboque], 'generic', 'a frota usa a própria escolha');
  for (const fleet of fleetsOf('Reboques').filter(fleet => fleet !== reboque && after[fleet])) assert.equal(after[fleet], 'tanker');
  ok('Na Oficina 3D a classe define o formato das frotas e a escolha própria da frota vence a da classe');

  // 5. Celular: sem rolagem horizontal da página no painel de ícones e formatos, na fila de ações e no Gantt filtrado.
  await page.setViewport({width: 390, height: 844});
  for (const route of ['settings/aparencia3d', 'actions', 'gantt']) {
    await page.evaluate(hash => { location.hash = hash; }, route);
    await page.waitForSelector(route === 'settings/aparencia3d' ? '#office-looks-form' : route === 'actions' ? '.action-fleet' : '.gantt-bar.p');
    await wait(400);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    assert.ok(overflow <= 1, `${route}: rolagem horizontal de ${overflow}px em 390 px`);
  }
  ok('Sem rolagem horizontal da página em 390 px em Cadastros, Ações e pendências e Gantt');

  assert.deepEqual(problems, [], 'sem erros no console: ' + problems.join(' | '));
  ok('Console sem erros');
} finally {
  await browser.close();
  server.kill();
}
