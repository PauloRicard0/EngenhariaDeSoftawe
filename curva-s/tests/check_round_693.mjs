// Confere no navegador a V6.9.3: horário da predecessora e do último apontamento no editor, aviso de horário fora do expediente com
// confirmação, troca de executantes e telas sem rolagem horizontal (tabelas viram cartões quando não cabem). Sobe tests/qa_demo_server.py.
//   OFFICE_QA_DEPS=<pasta com puppeteer-core e @sparticuz/chromium> node tests/check_round_693.mjs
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
  const setField = (selector, value) => page.$eval(selector, (node, next) => {
    node.value = next;
    node.dispatchEvent(new Event('input', {bubbles: true}));
    node.dispatchEvent(new Event('change', {bubbles: true}));
  }, value);
  const open = async (hash, ready) => {
    await page.evaluate(value => { location.hash = value; }, hash);
    await page.waitForSelector(ready, {timeout: 20000});
  };
  const closeDialog = async () => {
    if (await page.$('dialog[open]')) await page.keyboard.press('Escape');
    await page.waitForFunction(() => !document.querySelector('dialog[open]'));
  };
  // Abre o editor do apontamento como o botão "Apontar" faz, a partir de qualquer tela.
  const openEditor = async id => {
    await page.evaluate(value => {
      const button = document.createElement('button');
      button.dataset.action = 'actual-edit';
      button.dataset.id = value;
      button.hidden = true;
      document.body.append(button);
      button.click();
      button.remove();
    }, id);
    await page.waitForSelector('dialog[open] .actual-editor-fields', {timeout: 15000});
  };

  await page.goto(`http://127.0.0.1:${port}/`, {waitUntil: 'networkidle0'});
  await page.type('#login-user', 'admin');
  await page.type('#login-password', 'admin-pass-2026');
  await page.click('.login-submit');
  await page.waitForSelector('#shell');
  await open('actions', '.actions-page');

  // Uma etapa em andamento cuja predecessora já foi encerrada: tem horário de término real para mostrar e respeitar.
  const before = await state();
  const previousOf = id => id.replace(/\|\d+$/, '|' + (Number(id.split('|')[1]) - 1));
  // Desde a V10 um executante não pode estar em duas etapas em andamento (executor_exclusivity): a etapa escolhida não
  // pode ter executante ocupado em outra, senão mudar o horário é recusado (corretamente) por essa regra.
  const planned = new Map((before.baseline?.plan?.rows || []).map(row => [row.id, row]));
  const peopleOf = id => before.actual[id]?.people || planned.get(id)?.people || [];
  const running = Object.keys(before.actual).filter(id => before.actual[id].status === 'Em andamento');
  const busyElsewhere = id => peopleOf(id).some(person => running.some(other => other !== id && peopleOf(other).includes(person)));
  const candidates = Object.keys(before.actual).filter(id => before.actual[id].status === 'Em andamento' && Number(id.split('|')[1]) > 1
    && before.actual[previousOf(id)]?.status === 'Encerrada');
  const targetId = candidates.find(id => !busyElsewhere(id)) || candidates[0];
  assert.ok(targetId, 'o demo tem etapa em andamento com predecessora encerrada');
  const target = {id: targetId};
  const predecessorId = previousOf(targetId);
  const predecessor = before.actual[predecessorId];
  const [endDay, endClock] = predecessor.actual_end.split('T');
  const dayBr = endDay.split('-').reverse().join('/');

  // 1. O editor mostra o horário real da predecessora, quando foi apontado e a partir de quando esta etapa pode começar.
  await openEditor(target.id);
  const guidance = await text('dialog[open] .actual-precedence');
  assert.match(guidance, /Predecessoras/);
  const stampText = dayBr + ',? ' + endClock;
  assert.match(guidance, new RegExp('Término real ' + stampText), 'horário do término real da predecessora: ' + guidance);
  assert.match(guidance, /apontado em/, 'quando e por quem a predecessora foi apontada');
  assert.match(guidance, new RegExp('Início aceito a partir de ' + stampText), 'primeiro início aceito: ' + guidance);
  ok('Editor: horário real da predecessora, quando foi apontada e o primeiro início aceito (' + dayBr + ' ' + endClock + ')');

  // 2. Avisos ao vivo sob as datas: antes do aceito pela predecessora e fora do expediente.
  await setField('dialog[open] [name="actual_start"]', endDay);
  await setField('dialog[open] [name="actual_start_time"]', '09:00');
  assert.equal(await count('dialog[open] .actual-hint.is-late'), 1, 'início antes do término da predecessora');
  assert.match(await text('dialog[open] .actual-hint.is-late'), /antes do horário aceito pela predecessora/);
  await setField('dialog[open] [name="actual_start_time"]', '22:00');
  assert.equal(await count('dialog[open] .actual-hint.is-late'), 0);
  assert.equal(await count('dialog[open] .actual-hint.is-warn'), 1, 'início fora do turno');
  assert.match(await text('dialog[open] .actual-hint.is-warn'), /Ao salvar, o sistema pede confirmação/);
  ok('Editor: aviso ao vivo de início antes da predecessora e de horário fora do expediente');

  // 3. Salvar fora do expediente pede confirmação; "Não, revisar" volta ao formulário e confirmar grava.
  await page.click('dialog[open] button.primary');
  await page.waitForFunction(() => /Confirme o horário informado/.test(document.querySelector('dialog[open]')?.textContent || ''), {timeout: 15000});
  assert.match(await text('dialog[open]'), /Fora do expediente cadastrado/);
  assert.match(await text('dialog[open] .confirm-list'), /Início real .*22:00/);
  assert.equal((await state()).actual[target.id].actual_start.slice(11), '13:00', 'nada foi gravado antes de confirmar');
  await page.click('dialog[open] [data-action="review-actual"]');
  await page.waitForSelector('dialog[open] .actual-editor-fields');
  assert.equal(await page.$eval('dialog[open] [name="actual_start_time"]', node => node.value), '22:00', 'o formulário volta como estava');
  assert.equal(await count('dialog[open] .actual-hint.is-warn'), 1, 'o aviso volta junto');
  await page.click('dialog[open] button.primary');
  await page.waitForFunction(() => /Confirme o horário informado/.test(document.querySelector('dialog[open]')?.textContent || ''), {timeout: 15000});
  await page.click('dialog[open] button.primary');
  await page.waitForFunction(() => !document.querySelector('dialog[open]'), {timeout: 15000});
  assert.equal((await state()).actual[target.id].actual_start, endDay + 'T22:00');
  ok('Horário fora do expediente: pede confirmação, permite revisar e só grava depois do "Sim, confirmar"');

  // 4. Já gravado, o mesmo horário não volta a pedir confirmação.
  await openEditor(target.id);
  assert.equal(await count('dialog[open] .actual-hint.is-warn'), 0, 'o horário que já estava gravado não é avisado de novo');
  await page.type('dialog[open] [name="notes"]', 'sem mexer nos horários');
  await page.click('dialog[open] button.primary');
  await page.waitForFunction(() => !document.querySelector('dialog[open]'), {timeout: 15000});
  assert.equal((await state()).actual[target.id].notes, 'sem mexer nos horários');
  ok('Salvar de novo sem mexer nos horários não repete a confirmação');

  // 5. Trocar o executante: incluir alguém e retirar o programado. Na demonstração todos os outros técnicos estão em etapas
  //    em andamento, então a gravação é recusada pela exclusividade de executante (V10+), com o motivo; voltar ao programado grava.
  const peopleBefore = (await state()).actual[target.id].people;
  await openEditor(target.id);
  const programmed = await page.$eval('dialog[open] [name="people"]', node => node.value ? node.value.split(',') : []);
  const options = await page.$$eval('dialog[open] [data-people-add] option', nodes => nodes.map(node => node.value).filter(Boolean));
  assert.ok(options.length >= 1, 'a lista traz quem ainda pode ser incluído');
  const busyNow = new Set(running.filter(id => id !== target.id).flatMap(peopleOf));
  const added = options.find(option => busyNow.has(option)) || options[0];
  await page.select('dialog[open] [data-people-add]', added);
  assert.equal(await count('dialog[open] .actual-person'), programmed.length + 1);
  assert.equal(await page.$eval('dialog[open] .actual-people-reset', node => node.hidden), false, 'com troca, o botão de voltar ao programado aparece');
  if (programmed.length) await page.click(`dialog[open] [data-action="people-remove"][data-id="${programmed[0]}"]`);
  const expected = [...programmed.slice(1), added];
  assert.deepEqual(await page.$eval('dialog[open] [name="people"]', node => node.value.split(',')), expected);
  await page.click('dialog[open] button.primary');
  await page.waitForFunction(() => /Executante já ocupado em outra atividade/.test(document.querySelector('dialog[open] .notice')?.textContent || ''), {timeout: 15000});
  assert.deepEqual((await state()).actual[target.id].people, peopleBefore, 'a troca recusada não é gravada');
  await page.click('dialog[open] [data-action="people-reset"]');
  assert.deepEqual(await page.$eval('dialog[open] [name="people"]', node => node.value ? node.value.split(',') : []), programmed);
  assert.equal(await page.$eval('dialog[open] .actual-people-reset', node => node.hidden), true);
  await page.click('dialog[open] button.primary');
  await page.waitForFunction(() => !document.querySelector('dialog[open]'), {timeout: 15000});
  assert.deepEqual((await state()).actual[target.id].people ?? programmed, programmed, 'voltar ao programado mantém os executantes do plano');
  ok('Executantes: trocar e retirar na tela; executante ocupado em outra etapa é recusado com o motivo; voltar ao programado grava');

  // 6. Nenhuma tela exige arrastar a barra horizontal: nem a página, nem as tabelas, em computador, tablet e celular.
  const routes = ['planning', 'summary', 'plano-aprovado', 'week', 'actions', 'curve', 'resources', 'settings', 'history', 'gantt'];
  const overflow = () => page.evaluate(() => {
    const out = [];
    for (const node of document.querySelectorAll('#root .table-wrap, #root .pagebar, #root .catalog-index')) {
      // 12.5.6: a grade por executante rola por dentro de propósito (colunas fixas); as demais tabelas não.
      if (node.closest('.operational-week-grid')) continue;
      if (node.clientWidth > 0 && node.scrollWidth > node.clientWidth + 2) out.push(node.className + ' ' + node.scrollWidth + '>' + node.clientWidth);
    }
    const pageOver = document.documentElement.scrollWidth - innerWidth;
    if (pageOver > 1) out.push('página rola ' + pageOver + 'px');
    return out;
  });
  for (const width of [1366, 768, 390]) {
    await page.setViewport({width, height: 900});
    for (const route of routes) {
      await page.evaluate(value => { location.hash = value; }, route);
      await page.waitForSelector('#root .page-head, #root .panel', {timeout: 20000});
      await wait(450);
      assert.deepEqual(await overflow(), [], `sem rolagem horizontal em ${route} a ${width}px`);
    }
  }
  ok('Sem rolagem horizontal em ' + routes.length + ' telas a 1366, 768 e 390 px');

  // 7. No celular a linha da tabela vira cartão com o nome da coluna ao lado do valor.
  await open('summary', '#root .table-wrap');
  await wait(450);
  assert.ok(await count('#root .table-wrap.is-stacked') >= 1, 'a tabela virou lista de cartões no celular');
  const labelled = await page.$$eval('#root .table-wrap.is-stacked td[data-label]', nodes => nodes.length);
  assert.ok(labelled >= 4, 'cada valor traz o nome da coluna');
  await page.setViewport({width: 1366, height: 900});
  await wait(450);
  assert.equal(await count('#root .table-wrap.is-stacked'), 0, 'na tela larga as tabelas que cabem continuam em colunas');
  ok('Celular: tabelas em cartões com o nome da coluna; tela larga: tabelas normais');

  assert.deepEqual(problems, [], 'sem erros no console');
  console.log('check_round_693: todos os testes passaram');
} finally {
  await browser.close();
  server.kill();
}
