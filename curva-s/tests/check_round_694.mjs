// Confere no navegador a V6.9.4 (fora o Painel de custos, que tem tests/check_costs.mjs): cadastros reunidos em cartões recolhíveis
// (classes e equipes, como Atrasos por grupo), horas realizadas ao informar o percentual, horas no detalhe do box e telas sem
// rolagem horizontal. Sobe tests/qa_demo_server.py.
//   OFFICE_QA_DEPS=<pasta com puppeteer-core e @sparticuz/chromium> node tests/check_round_694.mjs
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
const port = 28000 + Math.floor(Math.random() * 2000);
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
  await page.setViewport({width: 1366, height: 900});
  page.on('pageerror', error => problems.push(error.message));
  page.on('console', message => {
    if (['error', 'warning'].includes(message.type()) && !/favicon|GPU stall|WebGL|403|409|422|Failed to load resource/.test(message.text())) problems.push(message.text());
  });
  const text = selector => page.$eval(selector, node => node.textContent.replace(/\s+/g, ' ').trim());
  const count = selector => page.$$eval(selector, nodes => nodes.length);
  const state = () => page.evaluate(async () => (await fetch('/api/state')).json());
  const open = async (hash, ready) => {
    await page.evaluate(value => { location.hash = value; }, hash);
    await page.waitForSelector(ready, {timeout: 20000});
  };
  const sideScroll = () => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);

  await page.goto(`http://127.0.0.1:${port}/`, {waitUntil: 'networkidle0'});
  await page.type('#login-user', 'admin');
  await page.type('#login-password', 'admin-pass-2026');
  await page.click('.login-submit');
  await page.waitForSelector('#shell');

  // 1. Classes: um cartão por classe, com frotas e etapas recolhidas e abertas por botões independentes.
  await open('settings/equipamentos', '#cadastro-equipamentos .structure-group');
  const classes = await count('#cadastro-equipamentos .structure-group[data-class]');
  assert.ok(classes >= 3, 'um cartão por classe operacional (' + classes + ')');
  const first = '#cadastro-equipamentos .structure-group[data-class]:first-child';
  assert.equal(await page.$eval(first + ' .structure-fleets', node => node.hidden), true, 'frotas recolhidas');
  await page.click(first + ' [aria-controls^="structure-fleets-"]');
  assert.equal(await page.$eval(first + ' .structure-fleets', node => node.hidden), false, 'o botão Frotas abre a lista');
  const stagesHidden = await page.$eval(first + ' .structure-stages', node => node.hidden);
  assert.equal(stagesHidden, true, 'abrir as frotas não abre as etapas');
  await page.click(first + ' [aria-controls^="structure-stages-"]');
  assert.equal(await page.$eval(first + ' .structure-fleets', node => node.hidden), false, 'abrir as etapas não fecha as frotas');
  assert.ok(await count(first + ' .structure-stages .structure-stage') >= 1);
  ok('Classes em cartões: ' + classes + ' classes; Frotas e Etapas abrem e fecham de forma independente');

  // 2. Filtrar por classe deixa só um cartão e já o abre.
  const name = await page.$eval(first, node => node.dataset.class);
  await page.select('#structure-filters [name="structureClass"]', name);
  await page.waitForFunction(() => document.querySelectorAll('#cadastro-equipamentos .structure-group[data-class]').length === 1);
  assert.equal(await page.$eval('#cadastro-equipamentos .structure-group .structure-stages', node => node.hidden), false, 'a classe filtrada abre as etapas');
  await page.select('#structure-filters [name="structureClass"]', '');
  await page.waitForFunction(count => document.querySelectorAll('#cadastro-equipamentos .structure-group[data-class]').length === count, {}, classes);
  ok('Filtro por classe: um cartão aberto e, ao limpar, todas as classes de volta');

  // 3. Equipes e executantes seguem o mesmo desenho (12.6: área própria na Central de Administração).
  await open('settings/equipes', '#cadastro-equipes .structure-group[data-team]');
  assert.ok(await count('#cadastro-equipes .structure-group[data-team]') >= 1, 'cartões de equipe');
  const team = '#cadastro-equipes .structure-group[data-team]:first-child';
  const toggle = await page.$(team + ' [aria-controls^="team-people-"]');
  if (toggle) {
    await toggle.click();
    assert.equal(await page.$eval(team + ' .structure-stages', node => node.hidden), false, 'executantes abertos');
  }
  ok('Equipes e executantes em cartões recolhíveis');

  // 4. Cadastros sem rolagem horizontal, com tudo aberto, em três larguras.
  await page.evaluate(() => document.querySelectorAll('#cadastro-equipamentos .group-fleets, #cadastro-equipes .group-fleets').forEach(node => { node.hidden = false; }));
  for (const width of [1366, 768, 390]) {
    await page.setViewport({width, height: 900});
    await wait(500);
    const wide = await sideScroll();
    assert.ok(wide <= 1, 'Cadastros a ' + width + ' px com rolagem horizontal de ' + wide + 'px');
  }
  await page.setViewport({width: 1366, height: 900});
  ok('Cadastros com tudo aberto sem rolagem horizontal a 1366, 768 e 390 px');

  // 5. Editor do apontamento: ao informar 50% aparecem as horas já realizadas do total estimado.
  const before = await state();
  const target = before.tasks.find(task => task.backlog > 0 && !['Encerrada'].includes(before.actual[task.id]?.status));
  assert.ok(target, 'o demo tem etapa com backlog em aberto');
  await open('actions', '.actions-page');
  await page.evaluate(id => {
    const button = document.createElement('button');
    button.dataset.action = 'actual-edit';
    button.dataset.id = id;
    button.hidden = true;
    document.body.append(button);
    button.click();
    button.remove();
  }, target.id);
  await page.waitForSelector('dialog[open] .actual-progress-hours', {timeout: 15000});
  await page.$eval('dialog[open] [name="pct"]', node => {
    node.value = '50';
    node.dispatchEvent(new Event('input', {bubbles: true}));
  });
  const half = Math.round(target.backlog * 5) / 10;
  const hoursText = await text('dialog[open] .actual-progress-hours');
  assert.match(hoursText, /h padrão agregadas de .* h previstas/);
  const [done, total] = hoursText.match(/[\d.,]+/g).map(item => Number(item.replace(/\./g, '').replace(',', '.')));
  assert.ok(Math.abs(done - half) < 0.06 && Math.abs(total - target.backlog) < 0.06, 'metade de ' + target.backlog + ' h: ' + hoursText);
  await page.keyboard.press('Escape');
  await page.waitForFunction(() => !document.querySelector('dialog[open]'));
  ok('Editor: 50% mostra "' + hoursText + '"');

  // 6. Detalhe do box: atividades encerradas / total, por equipamento e disciplina.
  await open('office', '#content');
  await wait(1500);
  await page.evaluate(() => { const d=document.querySelector('.office-drill-details'); if(d)d.open=true; });
  await page.waitForSelector('#office-drill .drill-item', {timeout: 60000});
  await page.waitForFunction(() => document.querySelector('#office-drill .drill-activity-progress'), {timeout: 30000});
  const lines = await page.$$eval('#office-drill .drill-activity-progress b', nodes => nodes.map(node => node.textContent.trim()));
  assert.ok(lines.length >= 1 && lines.every(line => /^\d[\d.]*\/\d[\d.]*$/.test(line)), 'contagem por atividade: ' + lines.slice(0, 3));
  assert.equal(await page.$$eval('#office-drill .drill-hours', nodes=>nodes.length),0);
  assert.ok(await page.$('#office-drill .drill-stage'));
  ok('Box: avanço nominal por atividades (' + lines[0] + ') e etapa atual');

  assert.deepEqual(problems, [], 'sem erros no console');
  console.log('check_round_694: todos os testes passaram');
} finally {
  await browser.close();
  server.kill();
}
