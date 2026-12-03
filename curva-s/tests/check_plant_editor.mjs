// Confere no navegador o editor da Planta 3D: escolher, mover, redimensionar, repartir, excluir, desfazer, gravar
// e ver o resultado no mapa 2D e na Oficina 3D. Sobe tests/qa_demo_server.py com dados fictícios.
//   OFFICE_QA_DEPS=<pasta com puppeteer-core e @sparticuz/chromium> node tests/check_plant_editor.mjs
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
const wait = ms => new Promise(done => setTimeout(done, ms));
let step = 0;
const ok = message => console.log('OK  ' + (++step) + '. ' + message);
const problems = [];

try {
  const page = await browser.newPage();
  await page.setViewport({width: 1500, height: 1000});
  page.on('pageerror', error => problems.push(error.message));
  page.on('console', message => {
    if (['error', 'warning'].includes(message.type()) && !/favicon|GPU stall|WebGL|403|409|422/.test(message.text())) problems.push(message.text());
  });
  await page.goto(`http://127.0.0.1:${port}/`, {waitUntil: 'networkidle0'});
  await page.type('#login-user', 'admin');
  await page.type('#login-password', 'admin-pass-2026');
  await page.click('.login-submit');
  await page.waitForSelector('#shell');
  await page.evaluate(() => { location.hash = 'plant'; });
  await page.waitForSelector('#pe-canvas .pz');

  const zones = () => page.evaluate(() => document.querySelectorAll('#pe-canvas .pz').length);
  const field = name => page.$eval(`#pe-zone-form [name="${name}"]`, input => input.value);
  const unit = () => page.evaluate(() => {
    const svg = document.querySelector('#pe-canvas svg');
    return svg.getScreenCTM().a;     // pixels por unidade do SVG
  });
  const center = selector => page.$eval(selector, node => {
    const box = node.getBoundingClientRect();
    return {x: box.x + box.width / 2, y: box.y + box.height / 2};
  });
  const drag = async (from, dx, dy) => {
    await page.mouse.move(from.x, from.y);
    await page.mouse.down();
    await page.mouse.move(from.x + dx / 2, from.y + dy / 2, {steps: 4});
    await page.mouse.move(from.x + dx, from.y + dy, {steps: 4});
    await page.mouse.up();
  };

  const initial = await zones();
  assert.equal(initial, 23);
  assert.equal(await page.$eval('[data-pe="save"]', button => button.disabled), true, 'sem alterações, Salvar fica desligado');
  ok('Editor abre com as 23 áreas da planta padrão e sem alterações pendentes');

  // Nova área vai para uma vaga livre fora da grade atual (todas as 12 colunas estão ocupadas).
  await page.click('[data-pe="add"]');
  assert.equal(await zones(), initial + 1);
  assert.equal(await field('name'), 'Nova área');
  const baseX = Number(await field('x'));
  ok('Nova área criada e escolhida (coluna ' + baseX + ')');

  // Mover: arrastar uma coluna para a direita (100 unidades do SVG).
  const scale = await unit();
  await drag(await center('#pe-canvas .pz.is-selected .pz-body'), 100 * scale, 0);
  assert.equal(Number(await field('x')), baseX + 1, 'a área anda uma coluna');
  ok('Arrastar move a área e o campo Coluna acompanha, com encaixe de 0,25');

  // Redimensionar pela alça do lado direito: +1 coluna.
  const handle = await center('.pe-handle[data-handle="e"]');
  await drag(handle, 100 * scale, 0);
  assert.equal(Number(await field('w')), 2, 'a largura passa a 2');
  ok('Alça lateral aumenta a largura');

  // Repartir em duas, lado a lado.
  await page.select('.pe-split [name="parts"]', '2');
  // O rodapé fixo do editor cobre o fim da janela: traz o botão para a área livre antes de clicar.
  await page.$eval('[data-pe="split-now"]', node => node.scrollIntoView({block: 'center'}));
  await page.click('[data-pe="split-now"]');
  assert.equal(await zones(), initial + 2);
  const sizes = await page.evaluate(() => [...document.querySelectorAll('#pe-canvas .pz-body')].slice(-2).map(node => node.getAttribute('width')));
  assert.equal(new Set(sizes).size, 1, 'as duas partes têm a mesma largura');
  ok('Repartir cria uma segunda área do mesmo tamanho ao lado');

  // Sobreposição bloqueia o salvamento.
  await page.$eval('#pe-zone-form [name="x"]', input => { input.value = '0'; input.dispatchEvent(new Event('change', {bubbles: true})); });
  assert.equal(await page.$eval('[data-pe="save"]', button => button.disabled), true, 'sobreposição bloqueia Salvar');
  assert.match(await page.$eval('#pe-status', node => node.textContent), /sobrepost/);
  await page.click('[data-pe="undo"]');
  assert.equal(await page.$eval('[data-pe="save"]', button => button.disabled), false, 'desfazer libera Salvar');
  ok('Áreas sobrepostas bloqueiam Salvar e Desfazer corrige');

  // Excluir e desfazer.
  await page.click('[data-pe="delete"]');
  assert.equal(await zones(), initial + 1);
  await page.click('[data-pe="undo"]');
  assert.equal(await zones(), initial + 2);
  ok('Excluir remove a área e Desfazer a recupera');

  // Texto: fonte e tamanho globais.
  await page.select('#pe-style-form [name="font"]', 'condensed');
  await page.$eval('#pe-style-form [name="scale"]', input => { input.value = '1.2'; input.dispatchEvent(new Event('input', {bubbles: true})); });
  assert.match(await page.$eval('#pe-canvas .pz-name', node => node.getAttribute('style')), /Bahnschrift/);
  ok('Fonte e tamanho do texto mudam o desenho na hora');

  // Gravar.
  await page.click('[data-pe="save"]');
  await page.waitForFunction(() => document.querySelector('#toast')?.textContent.includes('Planta salva'), {timeout: 8000});
  const saved = await page.evaluate(async () => {
    const state = await (await fetch('/api/state')).json();
    return {zones: state.plant.zones.length, font: state.plant.style.font, scale: state.plant.style.scale};
  });
  assert.deepEqual(saved, {zones: initial + 2, font: 'condensed', scale: 1.2});
  ok('Planta gravada no servidor com as áreas e o estilo de texto novos');

  // Oficina 3D usa a planta gravada.
  await page.evaluate(() => { location.hash = 'office'; });
  await page.waitForSelector('#office-scene canvas, #office-scene-message:not(:empty)', {timeout: 15000});
  await wait(1500);
  assert.deepEqual(problems, [], 'sem erros no console: ' + problems.join(' | '));
  ok('Oficina 3D abre com a planta nova e sem erros no console');
} finally {
  await browser.close();
  server.kill();
}
