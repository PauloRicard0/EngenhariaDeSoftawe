// Confere no navegador o editor de atividade (painel "Editar registro" de Frotas): atraso visível, quatro grupos num só formulário,
// chave de impedimento (obrigatoriedade, rascunho, gravação) e o reflexo do impedimento em Pontos de atenção da Oficina.
//   OFFICE_QA_DEPS=<pasta com puppeteer-core e @sparticuz/chromium> node tests/check_action_editor.mjs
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
  const text = selector => page.$eval(selector, node => node.innerText.replace(/\s+/g, ' ').trim());
  const count = selector => page.$$eval(selector, nodes => nodes.length);
  const attention = async () => {
    await page.evaluate(() => { location.hash = 'office'; });
    await page.waitForSelector('.twin-live-kpis > div');
    await wait(300);
    // 12.5.5+: indicador "Impedimentos ativos" do painel Situação agora.
    return page.$eval('.twin-live-kpis > div:nth-child(7) strong', node => node.textContent.trim());
  };
  // Desde a V10 o editor abre num painel lateral, pelo botão "Editar registro" do cartão da etapa.
  const form = 'dialog[open] #modal-form';
  const openEditor = async () => {
    await page.evaluate(() => { location.hash = 'actions'; });
    await page.waitForSelector('.action-fleet-toggle', {visible: true});
    // QA-101 ainda não tem etapa concluída: a primeira etapa está vencida e a segunda aguarda a primeira.
    await page.click('.action-fleet-toggle[data-id="QA-101"]');
    await page.waitForSelector('.stage-workspace .stage-card[data-activity="QA-101|1"]');
    await page.click('.stage-workspace .stage-card[data-activity="QA-101|1"] [data-action="actual-edit"]');
    await page.waitForSelector(form);
  };
  const save = async () => {
    await page.click(`${form} button.primary`);
    await page.waitForFunction(() => document.querySelector('#toast').textContent.includes('Atualização salva'));
  };
  const before = await attention();

  await openEditor();
  // Atraso visível dentro do editor, com o prazo planejado.
  assert.match(await text(`${form} .activity-delay.is-late strong`), /^Atrasada há \d+ d/);
  assert.match(await text(`${form} .activity-delay`), /Prazo planejado: \d{2}\/\d{2}\/\d{4}/);
  ok('O editor mostra "Atrasada há …" com o prazo planejado');

  // Um formulário, quatro grupos (execução, impedimento, executantes, responsável) e um botão de salvar.
  const legends = await page.$$eval(`${form} fieldset.actual-group > legend`, nodes => nodes.map(node => node.textContent.trim()));
  assert.deepEqual(legends, ['Execução', 'Impedimento', 'Executantes']);
  // Só as seções opcionais (horas-homem para conferência e históricos) ficam recolhidas, e fechadas por padrão.
  assert.deepEqual(await page.$$eval(`${form} details`, nodes => nodes.map(node => [node.className, node.open])),
    [['measurement-fields', false], ['measurement-fields', false]]);
  assert.equal(await count(`${form} button.primary`), 1);
  const fields = await page.$eval(form, element => [...element.elements].map(node => node.name).filter(Boolean));
  for (const name of ['os', 'status', 'actual_start', 'actual_start_time', 'actual_end', 'actual_end_time', 'pct', 'block_kind', 'block_note']) {
    assert.ok(fields.includes(name), 'campo ' + name);
  }
  assert.ok(!fields.includes('owner'), 'o responsável não é mais digitado a cada apontamento');
  for (const name of ['notes','remaining_hours','reported_hh','correction_reason']) assert.ok(!fields.includes(name), 'campo retirado: '+name);
  assert.equal(await count(`${form} .actual-owner`),0);
  ok('Três grupos essenciais; apontamento sem os campos opcionais retirados');

  // Chave de impedimento: campo escondido e opcional; ao ligar, aparece, fica obrigatório e recebe o foco.
  assert.equal(await page.$eval(`${form} [data-block-toggle]`, node => node.checked), false);
  assert.equal(await page.$eval(`${form} .actual-block-field`, node => node.hidden), true);
  assert.equal(await page.$eval(`${form} [name="block_kind"]`, node => node.required), false);
  assert.ok(!fields.includes('labor_hours'), 'o apontamento de mão de obra foi retirado');
  await page.click(`${form} [data-block-toggle]`);
  assert.equal(await page.$eval(`${form} .actual-block-field`, node => node.hidden), false);
  assert.equal(await page.$eval(`${form} [name="block_kind"]`, node => node.required), true);
  assert.equal(await page.evaluate(() => document.activeElement?.name), 'block_kind');
  const reasons = await page.$$eval(`${form} [name="block_kind"] option`, nodes => nodes.filter(node => node.value).map(node => node.textContent));
  assert.deepEqual(reasons.slice(0, 2), ['Aguardando peça ou material', 'Box ocupado'], 'o motivo vem de uma lista, não de texto livre');
  assert.equal(await page.$eval(`${form} [name="block_kind"]`, node => node.tagName), 'SELECT');
  assert.equal(await page.$eval(form, element => element.checkValidity()), false, 'sem motivo o formulário não envia');
  assert.equal(await page.$eval(`${form} .actual-group.is-blocked legend`, node => node.textContent.trim()), 'Impedimento');
  ok('A chave mostra o motivo, torna-o obrigatório e destaca o grupo');

  // O painel é modal: fechar sem salvar não grava nada. (O rascunho entre etapas era do editor embutido, retirado na V10.)
  await page.select(`${form} [name="block_kind"]`, 'Aguardando peça ou material');
  await page.keyboard.press('Escape');
  await page.waitForFunction(() => !document.querySelector('dialog[open]'));
  assert.equal(await attention(), before, 'fechar sem salvar não cria ponto de atenção');
  await openEditor();
  assert.equal(await page.$eval(`${form} [data-block-toggle]`, node => node.checked), false);
  await page.click(`${form} [data-block-toggle]`);
  await page.select(`${form} [name="block_kind"]`, 'Aguardando peça ou material');
  await page.type(`${form} [name="block_note"]`, 'válvula hidráulica');
  ok('Fechar o painel sem salvar descarta o impedimento digitado');

  // Gravar o impedimento acende um ponto de atenção na Oficina.
  await save();
  const withBlock = await attention();
  assert.equal(Number(withBlock), Number(before) + 1, 'Pontos de atenção sobe de ' + before + ' para ' + withBlock);
  ok('Impedimento gravado vira ponto de atenção na Oficina (' + before + ' → ' + withBlock + ')');

  // Reabrindo, a chave já vem ligada; desligar limpa o motivo e o ponto de atenção some.
  await openEditor();
  assert.equal(await page.$eval(`${form} [data-block-toggle]`, node => node.checked), true);
  assert.equal(await page.$eval(`${form} [name="block_kind"]`, node => node.value), 'Aguardando peça ou material');
  assert.equal(await page.$eval(`${form} [name="block_note"]`, node => node.value), 'válvula hidráulica');
  assert.equal(await count(`${form} .actual-group.is-blocked`), 1);
  await page.click(`${form} [data-block-toggle]`);
  assert.equal(await page.$eval(`${form} [name="block_kind"]`, node => node.value), '');
  assert.equal(await page.$eval(`${form} [name="block_note"]`, node => node.value), '');
  assert.equal(await page.$eval(`${form} .actual-block-field`, node => node.hidden), true);
  assert.equal(await page.$eval(form, element => element.checkValidity()), true);
  await save();
  assert.equal(await attention(), before);
  ok('Desligar a chave limpa o motivo e o ponto de atenção desaparece');

  // Celular: o editor cabe na largura da tela.
  await page.setViewport({width: 390, height: 844});
  await openEditor();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  assert.ok(overflow <= 1, 'rolagem horizontal de ' + overflow + ' px');
  assert.ok(await page.$eval('dialog[open]', node => node.getBoundingClientRect().width <= window.innerWidth));
  ok('Editor sem rolagem horizontal em 390 px');

  await wait(500);
  assert.deepEqual(problems, [], 'sem erros no console: ' + problems.join(' | '));
  ok('Console sem erros');
} finally {
  await browser.close();
  server.kill();
}
