// Confere no navegador as telas Frotas e Boxes (atualizado para V12.1).
// Boxes: cartões compactos; o box escolhido abre No box, o que libera a vaga e a fila; planta e quadro com a mesma seleção;
// arrastar a frota da fila para o box, com confirmação, só no box da fila dela, com vaga livre e executante disponível.
// Frotas: cartões e lentes, ficha com abas de etapas, "Onde está o atraso" como filtros, cobrança copiável e telas estreitas.
// Sobe tests/qa_queue_server.py (BOX 1 e BOX 2 ocupados, LAVAGEM livre com R3001 esperando).
//   OFFICE_QA_DEPS=<pasta com puppeteer-core e @sparticuz/chromium> node tests/check_frotas_boxes.mjs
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
const port = 32000 + Math.floor(Math.random() * 2000);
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
  const writes = [];
  page.on('request', request => { if (request.method() === 'GET' || !request.url().includes('/api/')) return;
    const route = request.url().split('/api/')[1];
    // Estas rotas usam POST só para consultar (login, cálculos de avanço, simulação e tempo nos boxes): não são gravações.
    if (!['login', 'physical', 'simulation', 'fleet-progress', 'box-time'].includes(route)) writes.push(route);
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
  const go = async hash => {
    await page.evaluate(value => { location.hash = value; }, hash);
    await wait(500);
  };
  const flow = async () => {
    await go('office');
    await page.waitForSelector('[data-action="office-section"][data-id="fila"]', {timeout: 30000});
    if (await page.$eval('[data-action="office-section"][data-id="fila"]', node => node.getAttribute('aria-pressed')) !== 'true') {
      await page.click('[data-action="office-section"][data-id="fila"]');
    }
    await page.waitForSelector('.flow-row', {timeout: 30000});
  };
  // O quadro é compacto (V10.3+): só o box escolhido abre No box, liberação e fila (com as frotas arrastáveis).
  const openBox = async box => {
    if (!await page.$(`.flow-row[data-box="${box}"].is-selected`)) await page.click(`.flow-row[data-box="${box}"] .flow-box-name`);
    await page.waitForSelector(`.flow-row[data-box="${box}"].is-selected .flow-in-box`, {timeout: 15000});
  };
  // Arrastar com eventos reais do navegador (DataTransfer); devolve se o alvo aceitou a soltura.
  const drag = (fleet, box, drop = true) => page.evaluate((fleetId, boxId, doDrop) => {
    const transfer = new DataTransfer();
    const item = document.querySelector(`.flow-fleet[data-fleet="${fleetId}"]`);
    item.dispatchEvent(new DragEvent('dragstart', {bubbles: true, cancelable: true, dataTransfer: transfer}));
    const row = document.querySelector(`.flow-row[data-box="${boxId}"]`);
    const zone = row.querySelector('.flow-in') || row.querySelector('.flow-card-head');
    const over = new DragEvent('dragover', {bubbles: true, cancelable: true, dataTransfer: transfer});
    zone.dispatchEvent(over);
    const accepted = over.defaultPrevented;
    if (doDrop && accepted) zone.dispatchEvent(new DragEvent('drop', {bubbles: true, cancelable: true, dataTransfer: transfer}));
    else item.dispatchEvent(new DragEvent('dragend', {bubbles: true, dataTransfer: transfer}));
    return accepted;
  }, fleet, box, drop);

  await page.goto(`http://127.0.0.1:${port}/`, {waitUntil: 'networkidle0'});
  await page.type('#login-user', 'admin');
  await page.type('#login-password', 'admin-pass-2026');
  await page.click('.login-submit');
  await page.waitForSelector('#shell');

  // 1. Boxes: um cartão compacto por box, vaga livre primeiro, com ocupação, fila e a próxima frota.
  await flow();
  assert.deepEqual(await page.$$eval('.flow-row', rows => rows.map(row => row.dataset.box)), ['LAVAGEM', 'BOX 1', 'BOX 2']);
  assert.deepEqual(await texts('.flow-row .flow-card-head .chip'), ['Vaga livre', 'Fila alta', 'Fila alta']);
  assert.equal(await count('.flow-row.flow-compact'), 3, 'sem box escolhido, todos os cartões ficam compactos');
  assert.match(await text('.flow-summary'), /^6 em fila 1 podem entrar 0 aguardam liberação Espera média \d+ d/);
  assert.match(await text('.flow-row[data-box="LAVAGEM"]'), /Ocupação 0\/1 Fila 1 Podem entrar 1/);
  assert.match(await text('.flow-row[data-box="LAVAGEM"] .station-ready'), /^1 frota pode entrar · registrar entrada$/);
  assert.match(await text('.flow-row[data-box="LAVAGEM"] .flow-compact-foot'), /Próxima: R3001 · \d+ d/);
  assert.match(await text('.flow-row[data-box="BOX 1"]'), /Ocupação 1\/1 Fila 3 .*Posições: R100.*Próxima: R1953/);
  assert.equal(await count('.flow-fleet[draggable="true"]'), 0, 'compacto, o cartão não tem fila para arrastar');
  ok('Boxes: cartões compactos (vaga livre primeiro), resumo da fila e próxima frota de cada box');

  // 2. Abrir o box mostra quem está nele, o que libera a vaga e a fila em ordem; a seleção vale no quadro e na planta.
  await openBox('BOX 1');
  assert.deepEqual(await texts('.flow-row[data-box="BOX 1"] .flow-column h4'), ['NO BOX', 'O QUE LIBERA A VAGA', 'PODE ENTRAR AGORA']);
  assert.match(await text('.flow-row[data-box="BOX 1"] .flow-in'), /R100 · Reboque R100 Em execução: Etapa 2 · Caldeiraria · 30%/);
  assert.match(await text('.flow-row[data-box="BOX 1"] .flow-release-column'), /Última etapa do box Etapa 3 · Caldeiraria Saída a confirmar/);
  assert.equal(await count('.flow-row[data-box="BOX 1"] [data-action="box-exit"][data-id="R100"]'), 1);
  assert.deepEqual(await page.$$eval('.flow-row[data-box="BOX 1"] .flow-fleet', nodes => nodes.map(node => node.dataset.fleet)), ['R1953', 'R1955', 'R2004']);
  assert.match(await text('.flow-row[data-box="BOX 1"] .flow-fleet[data-fleet="R2004"]'), /liberada há \d+ d \d+ h · antecipada/);
  assert.equal(await count('.flow-row[data-box="BOX 1"] .office-queue-detail'), 0, 'a fila não se repete no painel do box');
  assert.equal(await count('.flow-row[data-box="BOX 1"] [data-action="queue-fleet"][data-id="R1953"]'), 1, 'cada frota da fila aparece uma vez');
  assert.match(await text('.flow-row[data-box="BOX 1"] #office-detail'), /1 de 1 vaga ocupada/, 'o painel do box continua com a ocupação');
  assert.equal(await page.$eval('[name="officeBox"]', node => node.value), 'BOX 1', 'escolher no quadro seleciona na planta');
  assert.equal(await page.$eval('.flow-row[data-box="BOX 1"] .flow-box-name', node => node.getAttribute('aria-pressed')), 'true');
  assert.equal(await count('.flow-row.is-selected'), 1);
  await page.select('[name="officeBox"]', 'LAVAGEM');
  await page.waitForSelector('.flow-row[data-box="LAVAGEM"].is-selected');
  assert.equal(await count('.flow-row.is-selected'), 1, 'escolher na planta seleciona no quadro');
  await page.click('.flow-row[data-box="LAVAGEM"] .flow-box-name');
  await page.waitForFunction(() => !document.querySelector('.flow-row.is-selected'));
  assert.equal(await page.$eval('[name="officeBox"]', node => node.value), '', 'clicar de novo no box limpa a seleção');
  ok('Boxes: abrir o box mostra No box, o que libera a vaga e a fila (uma vez só); a seleção vale no quadro e na planta e clicar de novo limpa');

  // 3. Filtro "só boxes com fila ou pendência": ligado por padrão; desligar mostra também os boxes sem pendência.
  assert.equal(await page.$eval('[data-action="flow-filter"]', node => node.getAttribute('aria-pressed')), 'true');
  const before = await count('.flow-row');
  await page.click('[data-action="flow-filter"]');
  assert.equal(await page.$eval('[data-action="flow-filter"]', node => node.getAttribute('aria-pressed')), 'false');
  assert.ok(await count('.flow-row') >= before);
  await page.click('[data-action="flow-filter"]');
  assert.equal(await count('.flow-row'), before);
  ok('Boxes: o filtro de boxes com fila liga e desliga sem recarregar');

  // 4. Arrastar: só o box da fila da frota aceita, só com vaga livre; a entrada pede confirmação.
  await openBox('LAVAGEM');
  await page.waitForSelector('.flow-fleet[data-fleet="R3001"][draggable="true"]');
  assert.equal(await drag('R3001', 'BOX 2'), false, 'outro box não aceita a frota da fila da Lavagem');
  assert.deepEqual(writes, [], 'nada é gravado sem confirmar');
  await page.evaluate(() => {
    const transfer = new DataTransfer();
    document.querySelector('.flow-fleet[data-fleet="R3001"]').dispatchEvent(new DragEvent('dragstart', {bubbles: true, cancelable: true, dataTransfer: transfer}));
  });
  assert.deepEqual(await page.$$eval('.flow-row.is-drop-ok', nodes => nodes.map(node => node.dataset.box)), ['LAVAGEM']);
  assert.equal(await count('.flow-row.is-drop-no'), 2);
  assert.match(await text('#flow-hint'), /Solte a frota R3001 no Lavagem/);
  await page.evaluate(() => document.querySelector('.flow-fleet[data-fleet="R3001"]').dispatchEvent(new DragEvent('dragend', {bubbles: true})));
  assert.equal(await text('#flow-hint'), '');
  assert.equal(await count('.flow-row.is-drop-ok, .flow-row.is-drop-no'), 0);
  assert.equal(await drag('R3001', 'LAVAGEM'), true, 'a Lavagem tem vaga e é o box da fila da R3001');
  await page.waitForSelector('dialog[open][aria-labelledby="pcm-command-heading"] form');
  assert.match(await text('dialog[open] h2'), /Confirmar entrada no box/);
  assert.match(await text('dialog[open] form'), /Frota R3001.*Destino: Lavagem/);
  await page.click('dialog[open] button[value="cancel"]');
  await page.waitForFunction(() => !document.querySelector('dialog[open]'));
  assert.deepEqual(writes, [], 'recusar a confirmação não grava');
  assert.equal((await api('state')).body.positions.R3001, undefined);
  ok('Arrastar: só o box certo e com vaga aceita a soltura, a entrada pede confirmação e recusar não grava');

  // 5. Confirmar registra a entrada e o quadro passa a mostrar a frota no box.
  await openBox('LAVAGEM');
  assert.equal(await drag('R3001', 'LAVAGEM'), true);
  await page.waitForSelector('dialog[open][aria-labelledby="pcm-command-heading"] form');
  await page.click('dialog[open] button.primary');
  await page.waitForFunction(() => !document.querySelector('dialog[open]'), {timeout: 15000});
  await page.waitForFunction(() => /R3001/.test(document.querySelector('.flow-row[data-box="LAVAGEM"] .flow-in')?.textContent || ''), {timeout: 15000});
  assert.deepEqual(writes, ['location']);
  assert.equal((await api('state')).body.positions.R3001.box, 'LAVAGEM');
  assert.equal(await count('.flow-row[data-box="LAVAGEM"] .flow-fleet'), 0, 'a frota saiu da fila do box');
  ok('Arrastar: confirmar registra a entrada da frota e ela passa de "Fila" para "No box"');

  // 6. Vaga livre não basta: sem executante habilitado e disponível, ninguém da fila pode entrar nem ser arrastado.
  // Desde a 12.5 uma frota com etapa em execução não sai do box sem suspender/concluir (a saída é recusada);
  // a fila do BOX 1 continua explicando por que ninguém pode entrar.
  const exit = await api('location', {fleet: 'R100', box: '', confirmed_exit: true, previous_id: (await api('state')).body.positions.R100.id});
  assert.equal(exit.status, 422);
  assert.match(exit.body.error, /Pause ou conclua as atividades em execução/);
  await page.reload({waitUntil: 'networkidle0'});
  await page.waitForSelector('.flow-row', {timeout: 30000});
  await openBox('BOX 1');
  assert.equal(await count('.flow-row[data-box="BOX 1"] [data-action="box-enter"], .flow-row[data-box="BOX 1"] .flow-fleet[draggable="true"]'), 0);
  ok('Box ocupado por etapa em execução: a saída exige suspender ou concluir e ninguém da fila entra nem é arrastado');

  // 7. Frotas: cartões com grupo, setor, etapa em execução e local; cada lente conta as frotas que lista.
  await go('actions');
  await page.waitForSelector('.action-fleet', {timeout: 30000});
  assert.equal(await count('.action-fleet'), 8);
  assert.deepEqual(await texts('.action-fleet[data-fleet="R100"] .fleet-context-tags dt'), ['Grupo', 'Setor']);
  assert.match(await text('.action-fleet[data-fleet="R100"] .fleet-tile-task'), /Etapa em execução Etapa 2 · Caldeiraria/);
  const lenses = await page.$$eval('.lens-tabs [data-action="action-lens"], [data-action="action-lens"][aria-pressed]',
    nodes => [...new Set(nodes.map(node => node.dataset.id))]);
  for (const lens of lenses) {
    await page.click(`[data-action="action-lens"][aria-pressed][data-id="${lens}"]`);
    await page.waitForFunction(id => document.querySelector(`[data-action="action-lens"][aria-pressed][data-id="${id}"]`)?.getAttribute('aria-pressed') === 'true', {}, lens);
    const expected = Number(await text(`[data-action="action-lens"][aria-pressed][data-id="${lens}"] b`));
    assert.equal(await count('.action-fleet'), expected, `a lente ${lens} conta as frotas que lista`);
    if (lens === 'running') for (const place of await texts('.action-fleet .fleet-tile-location')) assert.doesNotMatch(place, /Liberada|Aguardando/);
    if (lens === 'queue') for (const place of await texts('.action-fleet .fleet-tile-location')) assert.match(place, /Liberada para|Aguardando entrada/);
  }
  await page.click('[data-action="action-lens"][aria-pressed][data-id="all"]');
  await page.waitForFunction(() => document.querySelectorAll('.action-fleet').length === 8);
  ok('Frotas: cartões com grupo, setor, etapa e local; cada lente (em execução, vencidas, na fila…) conta o que lista');

  // 8. "Etapas" abre a ficha da frota no lugar da lista; as abas de etapas contam e listam o mesmo; Voltar retorna.
  await page.click('.action-fleet[data-fleet="R100"] .action-fleet-toggle');
  await page.waitForSelector('.frota-detail #action-detail-title');
  assert.match(await text('#action-detail-title'), /^R100 · Reboque R100/);
  assert.equal(await count('.action-fleet'), 0, 'a ficha ocupa o lugar da lista');
  assert.deepEqual((await texts('.fleet-detail-metrics > div > small')).slice(0, 2), ['Responsável', 'Box e fila']);
  const tabs = await page.$$eval('.stage-workspace .lens-tabs button', nodes => Object.fromEntries(nodes.map(node => [node.dataset.id, Number(node.querySelector('b').textContent)])));
  assert.deepEqual(tabs, {open: 2, done: 1, late: 2, all: 3});
  assert.equal(await page.$eval('.stage-workspace .lens-tabs [aria-pressed="true"]', node => node.dataset.id), 'open', 'abre nas pendentes');
  for (const [view, expected] of Object.entries(tabs)) {
    await page.click(`.stage-workspace .lens-tabs [data-id="${view}"]`);
    await page.waitForFunction(id => document.querySelector('.stage-workspace .lens-tabs [aria-pressed="true"]')?.dataset.id === id, {}, view);
    assert.equal(await count('.stage-workspace .stage-card'), expected, `a aba ${view} lista o que conta`);
  }
  assert.match(await text('.stage-card[data-activity="R100|3"]'), /Aguarda a conclusão da etapa 2/);
  await page.click('[data-action="action-close"]');
  await page.waitForFunction(() => document.querySelectorAll('.action-fleet').length === 8 && !document.querySelector('.frota-detail'));
  ok('Frotas: "Etapas" abre a ficha (responsável, box e fila, abas pendentes/realizadas/vencidas/todas) e Voltar retorna à lista');

  // 9. Onde está o atraso: equipe, grupo e causa com mais atraso viram filtros da lista; Limpar zera.
  assert.match(await text('#frota-where h2'), /Onde está o atraso/);
  assert.deepEqual(await page.$$eval('#frota-where [data-action="bottleneck-filter"]', nodes => nodes.map(node => node.dataset.key)), ['team', 'group', 'cause']);
  assert.deepEqual(await page.$$eval('#filters [name]', nodes => nodes.map(node => node.name)), ['group', 'class', 'sector', 'team', 'cause', 'search']);
  for (const key of ['team', 'group', 'cause']) {
    const value = await page.$eval(`#frota-where [data-key="${key}"]`, node => node.dataset.id);
    await page.click(`#frota-where [data-key="${key}"]`);
    await page.waitForFunction((name, wanted) => document.querySelector(`#filters [name="${name}"]`)?.value === wanted, {}, key, value);
    assert.equal(await page.$eval('[data-action="action-lens"][aria-pressed="true"]', node => node.dataset.id), 'late', 'o atraso abre a lente das vencidas');
    assert.ok(await count('.action-fleet') <= 8 && await count('.action-fleet') > 0, key + ' filtra a lista');
    assert.ok(await page.$('#frota-where'), 'o painel continua à vista com a lista filtrada');
    await page.click('#filters [data-action="clear"]');
    await page.waitForFunction(() => [...document.querySelectorAll('#filters [name]')].every(node => node.value === ''));
  }
  // Limpar zera os filtros; a lente escolhida continua (volta-se a "Todas" pela própria lente).
  await page.click('[data-action="action-lens"][aria-pressed][data-id="all"]');
  await page.waitForFunction(() => document.querySelectorAll('.action-fleet').length === 8);
  const sectors = await page.$$eval('#filters [name="sector"] option', options => options.map(option => option.value).filter(Boolean));
  assert.ok(sectors.includes('Lavagem') && sectors.includes('Caldeiraria'), 'setores: ' + sectors);
  await page.select('#filters [name="sector"]', 'Lavagem');
  await page.waitForFunction(() => document.querySelectorAll('.action-fleet').length < 8);
  await page.click('#filters [data-action="clear"]');
  await page.waitForFunction(() => document.querySelectorAll('.action-fleet').length === 8);
  await noSideScroll('Frotas com o painel de atraso');
  ok('Frotas: "Onde está o atraso" (equipe, grupo e causa) filtra a lista; Grupo, Classe, Setor, Equipe, Causa e busca são filtros e Limpar os zera');

  // 10. Cobrança: mensagem pronta para copiar; o sistema não envia nada.
  writes.length = 0;
  await page.click('.action-fleet[data-fleet="R100"] .action-fleet-toggle');
  await page.waitForSelector('[data-action="action-nudge"]');
  await page.click('[data-action="action-nudge"]');
  await page.waitForSelector('dialog[open] #nudge-text');
  const message = (await page.$eval("#nudge-text", node => node.value)).replace(/\s+/g, " ");
  assert.match(message, /^frota R100 · Reboque R100 \(REBOQUES\)\. Atrasada há \d+ d/);
  assert.match(message, /Peço o apontamento atualizado ou uma nova data prometida, com o motivo\./);
  assert.match(await text('dialog[open] .panel-copy'), /O sistema não envia a mensagem/);
  assert.equal(await count('dialog[open] [data-action="nudge-copy"]'), 1);
  await page.click('dialog[open] [data-action="close"]');
  await page.waitForFunction(() => !document.querySelector('dialog[open]'));
  assert.deepEqual(writes, [], 'a cobrança não grava nem envia nada');
  ok('Cobrança: mensagem pronta com a frota, o atraso e o pedido de apontamento, só para copiar');

  // 11. Da ficha da frota, "Ver fluxo do box" leva ao quadro com o box dela escolhido.
  await page.click('[data-action="fleet-in-flow"]');
  await page.waitForSelector('.flow-row.is-selected', {timeout: 30000});
  assert.equal(await page.evaluate(() => location.hash), '#office');
  assert.equal(await page.$eval('.flow-row.is-selected', node => node.dataset.box), 'BOX 1');
  assert.equal(await page.$eval('[name="officeBox"]', node => node.value), 'BOX 1');
  ok('Da ficha da frota, "Ver fluxo do box" leva ao quadro com o box dela selecionado');

  // 12. Sem rolagem horizontal em Frotas (lista e ficha) e Boxes a 390, 768 e 1366 px.
  for (const width of [390, 768, 1366]) {
    await page.setViewport({width, height: 900});
    await go('actions');
    await page.waitForSelector('.action-fleet');
    await noSideScroll('Frotas a ' + width + ' px');
    await page.click('.action-fleet .action-fleet-toggle');
    await page.waitForSelector('.frota-detail');
    await noSideScroll('Ficha da frota a ' + width + ' px');
    await flow();
    await openBox('BOX 1');
    await noSideScroll('Boxes a ' + width + ' px');
  }
  ok('Frotas, ficha da frota e Boxes sem rolagem horizontal a 390, 768 e 1366 px');

  assert.deepEqual(problems, [], 'sem erros no console: ' + problems.join(' | '));
  ok('Console sem erros');
  console.log('check_frotas_boxes: todos os testes passaram');
} finally {
  await browser.close();
  server.kill();
}
