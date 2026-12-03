// Arrastar a frota da fila até o box com o MOUSE de verdade (eventos do navegador, não simulados) e a atualização automática
// durante o arrastar (V6.9.8). Sobe tests/qa_queue_server.py (LAVAGEM livre com R3001 esperando; BOX 1 e BOX 2 ocupados).
//   OFFICE_QA_DEPS=<pasta com puppeteer-core e @sparticuz/chromium> node tests/check_box_drag.mjs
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
const port = 34000 + Math.floor(Math.random() * 2000);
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
  await page.setViewport({width: 1440, height: 1000});
  page.on('pageerror', error => problems.push(error.message));
  page.on('console', message => {
    if (['error', 'warning'].includes(message.type()) && !/favicon|GPU stall|WebGL|403|409|422|Failed to load resource/.test(message.text())) problems.push(message.text());
  });
  let stateReads = 0;
  const writes = [];
  page.on('request', request => {
    const route = request.url().split('/api/')[1];
    if (!route) return;
    if (request.method() === 'GET' && route.startsWith('state')) { stateReads += 1; if (process.env.DEBUG_READS) console.log('state read', request.url(), Date.now() % 100000); }
    if (request.method() !== 'GET' && !['login', 'physical', 'simulation', 'fleet-progress'].includes(route)) writes.push(route);
  });
  const text = selector => page.$eval(selector, node => node.innerText.replace(/\s+/g, ' ').trim());
  const count = selector => page.$$eval(selector, nodes => nodes.length);
  const center = async selector => {
    const box = await (await page.$(selector)).boundingBox();
    return {x: Math.round(box.x + box.width / 2), y: Math.round(box.y + box.height / 2)};
  };
  const position = async fleet => (await page.evaluate(async () => (await fetch('/api/state')).json())).positions[fleet];
  // Mouse real: pressiona, anda em passos e solta, como o dedo de quem arrasta.
  const mouseDrag = async (from, to) => {
    await page.mouse.move(from.x, from.y);
    await page.mouse.down();
    await page.mouse.move(from.x + 6, from.y + 6, {steps: 3});
    await page.mouse.move(to.x, to.y, {steps: 12});
    await wait(150);
    await page.mouse.up();
  };

  await page.goto(`http://127.0.0.1:${port}/`, {waitUntil: 'networkidle0'});
  await page.type('#login-user', 'admin');
  await page.type('#login-password', 'admin-pass-2026');
  await page.click('.login-submit');
  await page.waitForSelector('#shell');
  await page.evaluate(() => { location.hash = 'office'; });
  await page.waitForSelector('[data-action="office-section"][data-id="fila"]', {timeout: 30000});
  if (await page.$eval('[data-action="office-section"][data-id="fila"]', node => node.getAttribute('aria-pressed')) !== 'true') {
    await page.click('[data-action="office-section"][data-id="fila"]');
  }
  // O quadro é compacto (V10.3+): a fila aparece ao abrir o box.
  await page.waitForSelector('.flow-row[data-box="LAVAGEM"] .flow-box-name', {timeout: 30000});
  if (!await page.$('.flow-row[data-box="LAVAGEM"].is-selected')) await page.click('.flow-row[data-box="LAVAGEM"] .flow-box-name');
  await page.waitForSelector('.flow-row[data-box="LAVAGEM"].is-selected .flow-fleet[data-fleet="R3001"][draggable="true"]', {timeout: 30000});
  await page.evaluate(() => document.querySelector('.flow-row[data-box="LAVAGEM"]').scrollIntoView({block: 'center'}));
  await wait(300);

  // 1. Soltar sobre outro box não faz nada: nem confirmação, nem gravação.
  await page.evaluate(() => document.querySelector('.flow-row[data-box="BOX 2"]').scrollIntoView({block: 'center'}));
  await wait(200);
  const r3001 = async () => center('.flow-fleet[data-fleet="R3001"] .flow-rank');
  await page.evaluate(() => document.querySelector('.flow-fleet[data-fleet="R3001"]').scrollIntoView({block: 'center'}));
  await wait(200);
  const wrong = await center('.flow-row[data-box="BOX 2"] .flow-card-head').catch(() => null);
  if (wrong && await page.evaluate(() => {
    const row = document.querySelector('.flow-row[data-box="BOX 2"]').getBoundingClientRect();
    return row.top > 0 && row.bottom < innerHeight;
  })) {
    await mouseDrag(await r3001(), wrong);
    assert.equal(await count('dialog[open]'), 0, 'o Box 2 não é o box da fila da R3001');
  }
  assert.deepEqual(writes, []);
  ok('Mouse real: soltar a frota sobre outro box não abre confirmação nem grava');

  // 2. Soltar sobre o box certo (Lavagem, com vaga): pede confirmação; recusar não grava.
  await page.evaluate(() => document.querySelector('.flow-row[data-box="LAVAGEM"]').scrollIntoView({block: 'center'}));
  await wait(300);
  const target = await center('.flow-row[data-box="LAVAGEM"] .flow-in-box');
  await mouseDrag(await r3001(), target);
  await page.waitForSelector('dialog[open][aria-labelledby="pcm-command-heading"] form', {timeout: 5000});
  assert.match(await text('dialog[open] h2'), /Confirmar entrada no box/);
  assert.match(await text('dialog[open] form'), /Frota R3001.*Destino: Lavagem/);
  await page.click('dialog[open] button[value="cancel"]');
  await page.waitForFunction(() => !document.querySelector('dialog[open]'));
  assert.deepEqual(writes, [], 'recusar não grava');
  assert.equal(await position('R3001'), undefined);
  assert.equal(await count('.flow-row.is-drop-ok, .flow-row.is-drop-no, .flow-fleet.is-dragging'), 0, 'a tela volta ao normal depois do arrastar');
  assert.equal(await text('#flow-hint'), '');
  ok('Mouse real: soltar sobre o box certo pede confirmação, recusar não grava e a tela volta ao normal');

  // 3. A atualização automática (a cada 30 s) espera enquanto a frota é arrastada e volta logo depois.
  //    O arrastar começa 10 s depois de uma consulta, então a próxima consulta cai 20 s adiante, no meio do arrastar.
  const seen = stateReads;
  while (stateReads === seen) await wait(500);
  await wait(10000);
  await page.evaluate(() => {
    const transfer = new DataTransfer();
    document.querySelector('.flow-fleet[data-fleet="R3001"]').dispatchEvent(new DragEvent('dragstart', {bubbles: true, cancelable: true, dataTransfer: transfer}));
    document.querySelector('.flow-fleet[data-fleet="R3001"]').dataset.keep = '1';
  });
  const readsBefore = stateReads;
  await wait(25000);
  assert.equal(stateReads, readsBefore, 'sem consultar o servidor durante o arrastar (a tela não é redesenhada)');
  assert.equal(await page.$eval('.flow-fleet[data-fleet="R3001"]', node => node.dataset.keep), '1', 'a frota arrastada continua no mesmo lugar da tela');
  assert.equal(await count('.flow-row.is-drop-ok'), 1);
  await page.evaluate(() => document.querySelector('.flow-fleet[data-fleet="R3001"]').dispatchEvent(new DragEvent('dragend', {bubbles: true})));
  for (let waited = 0; stateReads === readsBefore && waited < 8000; waited += 500) await wait(500);
  assert.ok(stateReads > readsBefore, 'terminado o arrastar, a atualização que estava devida acontece');
  ok('Atualização automática: espera durante o arrastar (25 s sem consultar, com a consulta devida no meio) e volta ao terminar');

  // 4. Confirmar com o mouse real registra a entrada.
  await page.evaluate(() => document.querySelector('.flow-row[data-box="LAVAGEM"]').scrollIntoView({block: 'center'}));
  await wait(300);
  await mouseDrag(await r3001(), await center('.flow-row[data-box="LAVAGEM"] .flow-in-box'));
  await page.waitForSelector('dialog[open] button.primary', {timeout: 5000});
  await page.click('dialog[open] button.primary');
  await page.waitForFunction(() => !document.querySelector('dialog[open]'), {timeout: 15000});
  await page.waitForFunction(() => /R3001/.test(document.querySelector('.flow-row[data-box="LAVAGEM"] .flow-in')?.textContent || ''), {timeout: 15000});
  assert.deepEqual(writes, ['location']);
  assert.equal((await position('R3001')).box, 'LAVAGEM');
  ok('Mouse real: confirmar registra a entrada e a frota passa de "Fila" para "No box"');

  assert.deepEqual(problems, [], 'sem erros no console: ' + problems.join(' | '));
  ok('Console sem erros');
  console.log('check_box_drag: todos os testes passaram');
} finally {
  await browser.close();
  server.kill();
}
