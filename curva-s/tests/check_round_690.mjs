// Confere no navegador a V6.9.0: previsão de término, semáforo com tolerância, causas do atraso, cobrança de prazos, nova data prometida,
// metas e e-mails em Cadastros, relatório em PDF e fila de envio sem conexão. Sobe tests/qa_demo_server.py com dados fictícios.
//   OFFICE_QA_DEPS=<pasta com puppeteer-core e @sparticuz/chromium> node tests/check_round_690.mjs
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
const port = 24000 + Math.floor(Math.random() * 2000);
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
    if (['error', 'warning'].includes(message.type()) && !/favicon|GPU stall|WebGL|403|409|422|ERR_INTERNET_DISCONNECTED|Failed to load resource/.test(message.text())) problems.push(message.text());
  });
  const text = selector => page.$eval(selector, node => node.textContent.replace(/\s+/g, ' ').trim());
  const count = selector => page.$$eval(selector, nodes => nodes.length);
  const texts = selector => page.$$eval(selector, nodes => nodes.map(node => node.textContent.replace(/\s+/g, ' ').trim()));
  const state = () => page.evaluate(async () => (await fetch('/api/state')).json());
  const toast = () => text('#toast');
  const waitToast = pattern => page.waitForFunction(source => new RegExp(source).test(document.querySelector('#toast')?.textContent || ''),
    {timeout: 15000}, pattern.source);
  const closeDialog = async () => {
    if (await page.$('dialog[open]')) await page.keyboard.press('Escape');
    await page.waitForFunction(() => !document.querySelector('dialog[open]'));
  };
  const open = async (hash, ready) => {
    await page.evaluate(value => { location.hash = value; }, hash);
    await page.waitForSelector(ready, {timeout: 20000});
  };
  const curve = async () => {
    await open('curve', '#curve-group-ranking .group-row');
    // Desde a V10 a previsão é o painel "Projeção de conclusão" da Curva S.
    await page.waitForFunction(() => !/Calculando/.test(document.querySelector('#pcm-forecast-data')?.textContent || 'Calculando'), {timeout: 20000});
  };
  const addDays = (iso, days) => {
    const day = new Date(iso + 'T12:00:00Z');
    day.setUTCDate(day.getUTCDate() + days);
    return day.toISOString().slice(0, 10);
  };
  const saveTargets = async values => {
    await open('settings/metas', '#targets-form');
    for (const [name, value] of Object.entries(values)) {
      await page.$eval(`#targets-form [name="${name}"]`, (node, content) => { node.value = content; node.dispatchEvent(new Event('input', {bubbles: true})); }, String(value));
    }
    await page.evaluate(() => { document.querySelector('#toast').textContent = ''; });
    await page.click('[data-action="targets-save"]');
    await waitToast(/Metas e tolerâncias salvas/);
  };

  await page.goto(`http://127.0.0.1:${port}/`, {waitUntil: 'networkidle0'});
  assert.equal(await page.$('.login-description'), null, 'a tela de login não traz mais a frase de apresentação');
  assert.ok(!/Planeje a reforma/.test(await page.$eval('main.login', node => node.textContent)));
  await page.type('#login-user', 'admin');
  await page.type('#login-password', 'admin-pass-2026');
  await page.click('.login-submit');
  await page.waitForSelector('#shell');

  // 1. Curva S: previsão de término, semáforo com tolerância e o aviso de que o plano envelheceu sem apontamento.
  await curve();
  const initial = await state();
  assert.deepEqual(initial.config.targets?.tolerance ?? {attention_pp: 2, critical_pp: 5}, {attention_pp: 2, critical_pp: 5});
  const projection = await text('#pcm-forecast');
  assert.match(projection, /Projeção de conclusão/);
  // Os dados de demonstração têm apontamentos de 2 dias atrás: a projeção recusa a amostra em vez de inventar uma data.
  if (/Amostra insuficiente/.test(projection)) {
    assert.match(projection, /Amostra insuficiente: mínimo de 5 dias úteis decorridos e 3 com avanço\./);
    assert.doesNotMatch(projection, /Conclusão estimada/);
  } else {
    assert.match(projection, /Conclusão estimada\s*\d{2}\/\d{2}\/\d{4}/);
    assert.match(projection, /Prazo aprovado\s*\d{2}\/\d{2}\/\d{4}/);
    assert.match(projection, /não altera o plano nem é promessa de entrega/);
  }
  const pageText = await text('#content');
  assert.ok(!/Do grupo que mais pesa no desvio da Curva S/.test(pageText) && !/vai por e-mail na cobrança diária/.test(pageText), 'os textos explicativos do ranking e da cobrança saíram');
  const verdicts = await page.$$eval('#curve-group-ranking .group-row', rows => rows.map(row => row.dataset.verdict));
  assert.ok(verdicts.length >= 3 && verdicts.every(value => ['ok', 'attention', 'critical', 'stale'].includes(value)), verdicts.join(','));
  assert.match(await text('#curve-group-ranking'), /Tolerância: atenção a partir de 2 pp, crítico acima de 5 pp/);
  assert.match(await text('#curve-group-ranking'), /em etapas sem apontamento recente/);
  ok('Previsão de término com o ritmo recente, ranking com situação por tolerância e o peso das etapas sem apontamento recente');

  // 2. Tolerância: o mesmo atraso muda de cor quando a meta muda, sem tocar em nenhum dado.
  const planned = initial.tasks.length;
  assert.ok(verdicts.includes('critical'), 'com a tolerância padrão há grupo crítico: ' + verdicts.join(','));
  await saveTargets({attention_pp: 50, critical_pp: 100});
  await curve();
  const relaxed = await page.$$eval('#curve-group-ranking .group-row', rows => rows.map(row => row.dataset.verdict));
  assert.ok(!relaxed.includes('critical'), 'com crítico acima de 100 pp nenhum grupo fica crítico: ' + relaxed.join(','));
  assert.ok(relaxed.filter(value => value === 'ok').length > verdicts.filter(value => value === 'ok').length, 'a tolerância maior solta grupos que estavam em alerta');
  assert.equal((await state()).tasks.length, planned, 'mudar a tolerância não altera dados do plano');
  await saveTargets({attention_pp: 2, critical_pp: 5});
  await curve();
  assert.deepEqual(await page.$$eval('#curve-group-ranking .group-row', rows => rows.map(row => row.dataset.verdict)), verdicts);
  await open('settings/metas', '#targets-form');
  await page.$eval('#targets-form [name="critical_pp"]', node => { node.value = '1'; });
  await page.click('[data-action="targets-save"]');
  await page.waitForFunction(() => /maior que/.test(document.querySelector('#targets-notice')?.textContent || ''), {timeout: 8000});
  ok('Tolerância maior solta os grupos do alerta, voltar a 2/5 pp restaura as situações e crítico menor que atenção é recusado');

  // 3. (Retirado na V10) A faixa de previsão com o início da safra deu lugar ao painel "Projeção de conclusão"; a meta
  //    harvest_start não existe mais. O caso sem ritmo suficiente é verificado no passo 1 (amostra insuficiente).

  // 4. Causas do atraso e cobrança de prazos.
  await curve();
  await page.waitForSelector('.pareto-row .pareto-head strong', {timeout: 20000});
  const causes = await page.$$eval('.pareto-row .pareto-head strong', nodes => nodes.map(node => node.textContent.replace(/\s+/g, ' ').trim()));
  assert.ok(causes.length >= 1, 'o Pareto lista pelo menos uma causa');
  const shares = await page.$$eval('.pareto-row .pareto-head span', nodes => nodes.map(node => Number(node.textContent.match(/(\d+)%/)?.[1])));
  assert.ok(Math.abs(shares.reduce((sum, value) => sum + value, 0) - 100) <= causes.length, 'as partes somam 100%');
  assert.ok(causes.includes('Sem apontamento recente') || causes.includes('Sem motivo informado'), 'o que ninguém explicou aparece como causa própria');
  // A nova data se registra na etapa vencida: Frotas → "Etapas" da frota → cartão da etapa atrasada → "Nova data prometida".
  let promiseTarget = '';
  const promiseStage = async () => {
    const data = await state();
    const late = data.delay_stages.filter(item => !item.commitment).map(item => item.fleet);
    await open('actions', '.action-fleet');
    await page.click('[data-action="action-lens"][data-id="late"]');
    await page.waitForSelector('.action-fleet');
    const fleet = await page.evaluate(names => [...document.querySelectorAll('.action-fleet')]
      .map(node => node.querySelector('.action-fleet-toggle')?.dataset.id).find(id => names.includes(id)), late);
    assert.ok(fleet, 'há frota atrasada sem nova data na lista de Frotas');
    await page.$eval(`.action-fleet-toggle[data-id="${fleet}"]`, node => node.click());
    await page.waitForSelector('.frota-detail .stage-workspace');
    const stage = data.delay_stages.find(item => item.fleet === fleet && !item.commitment);
    promiseTarget = `.stage-workspace .stage-card[data-activity="${stage.id}"] [data-action="promise-open"]`;
    await page.waitForSelector(promiseTarget);
  };
  const openPromise = async () => {
    if (!promiseTarget || !(await page.$(promiseTarget))) await promiseStage();
    await page.$eval(promiseTarget, node => node.click());
  };
  // Quantas etapas vencidas ainda não têm nova data: a cobrança vale pelo que o servidor registra.
  const uncommitted = async () => (await state()).delay_stages.filter(item => !item.commitment).length;
  await open('actions', '.action-fleet');
  // A cobrança é por equipamento: um cartão por frota, com as etapas em "Etapas"; as lentes contam as frotas de cada pedido.
  const lateFleets = new Set(initial.delay_stages.map(item => item.fleet));
  const staleFleets = new Set(initial.stale_updates.map(item => item.fleet));
  const lensCount = async id => Number(await text(`[data-action="action-lens"][data-id="${id}"] b`));
  assert.equal(await lensCount('late'), lateFleets.size, 'a lente Vencidas conta uma frota com atraso por equipamento');
  assert.equal(await lensCount('stale'), staleFleets.size, 'a lente Sem apontamento conta uma frota por equipamento');
  await page.click('[data-action="action-lens"][data-id="stale"]');
  await page.waitForFunction(count => document.querySelectorAll('.action-fleet').length === count, {}, staleFleets.size);
  // A etapa parada abre pelo botão "Etapas" do cartão; a ficha traz as etapas e volta à lista.
  await page.click('.action-fleet:first-child .action-fleet-toggle');
  await page.waitForSelector('.frota-detail .stage-workspace .stage-card');
  await page.click('[data-action="action-close"]');
  await page.waitForSelector('.action-fleet');
  await page.click('[data-action="action-lens"][data-id="all"]');
  ok('Pareto com as causas do atraso e cobrança por equipamento em Frotas: lentes Vencidas e Sem apontamento contam frotas');

  // 5. Nova data prometida: motivo da lista obrigatório; registrada, conta como "em vigor" e leva o atraso para a causa informada.
  const uncommittedBefore = await uncommitted();
  await openPromise();
  await page.waitForSelector('dialog[open] [name="promised_end"]');
  assert.equal(await page.$eval('dialog[open] [name="reason"]', node => node.tagName), 'SELECT');
  const reasons = await page.$$eval('dialog[open] [name="reason"] option', nodes => nodes.filter(node => node.value).map(node => node.value));
  assert.deepEqual(reasons.slice(0, 2), ['Aguardando peça ou material', 'Box ocupado']);
  assert.equal(await page.$eval('dialog[open] [name="promised_end"]', node => node.min), initial.today, 'não aceita data que já passou');
  await page.$eval('dialog[open] [name="promised_end"]', (node, value) => { node.value = value; }, addDays(initial.today, 12));
  await page.click('dialog[open] button.primary');
  assert.equal(await page.$eval('dialog[open] [name="reason"]', node => node.validity.valueMissing), true, 'sem motivo não envia');
  await page.select('dialog[open] [name="reason"]', 'Box ocupado');
  await page.type('dialog[open] [name="note"]', 'aguardando saída da frota anterior');
  await page.evaluate(() => { document.querySelector('#toast').textContent = ''; });
  await page.click('dialog[open] button.primary');
  await waitToast(/Nova data prometida registrada/);
  await page.waitForFunction(() => !document.querySelector('dialog[open]'));
  const afterPromise = await state();
  assert.equal(afterPromise.commitments.length, 1);
  assert.deepEqual([afterPromise.commitments[0].reason, afterPromise.commitments[0].promised_end, afterPromise.commitments[0].status],
    ['Box ocupado', addDays(initial.today, 12), 'active']);
  assert.equal(await uncommitted(), uncommittedBefore - 1, 'o atraso sai da lista "sem nova data"');
  await curve();
  assert.ok((await texts('.pareto-row .pareto-head strong')).includes('Box ocupado'), 'a causa informada entra no Pareto');
  assert.equal(await count('.group-row .group-row-main'), await count('#curve-group-ranking .group-row'));
  ok('Nova data com motivo da lista: registrada, sai da cobrança e aparece no Pareto como "Box ocupado"');

  // 6. Envio sem conexão: fica guardado neste aparelho, avisa e segue quando a rede volta, uma única vez.
  const queuedBefore = (await state()).commitments.length;
  await promiseStage();
  await page.setOfflineMode(true);
  await openPromise();
  await page.waitForSelector('dialog[open] [name="promised_end"]');
  await page.$eval('dialog[open] [name="promised_end"]', (node, value) => { node.value = value; }, addDays(initial.today, 20));
  await page.select('dialog[open] [name="reason"]', 'Falta de mão de obra');
  await page.click('dialog[open] button.primary');
  await waitToast(/guardada neste aparelho/);
  await page.waitForFunction(() => !document.querySelector('dialog[open]'));
  await page.waitForFunction(() => { const badge = document.querySelector('#outbox-status'); return badge && !badge.hidden && /1 envio pendente/.test(badge.textContent); });
  const queued = await page.evaluate(() => JSON.parse(localStorage.getItem('pcm.outbox')));
  assert.equal(queued.length, 1);
  assert.equal(queued[0].path, 'commitment');
  assert.match(queued[0].body.request_id, /^[0-9a-f-]{16,64}$/);
  await page.click('#outbox-status');
  await page.waitForSelector('dialog[open] .outbox-item');
  assert.match(await text('dialog[open] h2'), /Envios guardados neste aparelho/);
  assert.match(await text('dialog[open] .outbox-item'), /Nova data/);
  await page.setOfflineMode(false);
  await page.click('dialog[open] [data-action="outbox-flush"]');
  await page.waitForFunction(() => document.querySelector('#outbox-status')?.hidden === true, {timeout: 15000});
  const afterQueue = await state();
  assert.equal(afterQueue.commitments.length, queuedBefore + 1, 'a nova data guardada chegou ao servidor');
  assert.equal(await page.evaluate(() => JSON.parse(localStorage.getItem('pcm.outbox') || '[]').length), 0);
  const replay = await page.evaluate(async body => {
    const response = await fetch('/api/commitment', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    return response.status;
  }, queued[0].body);
  assert.ok(replay < 300, 'reenviar o mesmo pedido é aceito sem erro, status ' + replay);
  assert.equal((await state()).commitments.length, queuedBefore + 1, 'o mesmo pedido reenviado não duplica a data prometida');
  await closeDialog().catch(() => {});
  ok('Sem rede a nova data fica guardada, aparece em "Envios guardados", segue quando a conexão volta e o reenvio não duplica');

  // 7. Impedimento por categoria: a lista de Cadastros é a mesma do apontamento e do Pareto.
  await saveTargets({block_reasons: 'Peça em falta\nBox ocupado\nAusência da equipe'});
  const reasonList = (await state()).config.targets.block_reasons;
  assert.deepEqual(reasonList, ['Peça em falta', 'Box ocupado', 'Ausência da equipe']);
  await openPromise();
  await page.waitForSelector('dialog[open] [name="reason"]');
  assert.deepEqual(await page.$$eval('dialog[open] [name="reason"] option', nodes => nodes.filter(node => node.value).map(node => node.value)), reasonList);
  await closeDialog();
  await open('settings/metas', '#targets-form');
  await page.$eval('#targets-form [name="block_reasons"]', node => { node.value = 'Só um motivo'; });
  await page.click('[data-action="targets-save"]');
  await page.waitForFunction(() => /motivos/i.test(document.querySelector('#targets-notice')?.textContent || ''), {timeout: 8000});
  ok('A lista de motivos de Cadastros vale para o apontamento e para a nova data; menos de dois motivos é recusado');

  // 8. Lente "Sem apontamento" na tela de quem aponta: o cartão diz há quantas horas a etapa está parada.
  await open('actions', '.action-fleet');
  await page.click('[data-action="action-lens"][data-id="stale"]');
  const stale = initial.stale_updates;
  assert.ok(stale.length >= 1, 'o cenário tem etapas sem apontamento recente');
  const staleCards = await texts('.action-fleet');
  assert.equal(staleCards.length, staleFleets.size);
  assert.ok(staleCards.some(card => /Sem apontamento há \d+/.test(card)) || staleCards.every(card => /vencida|atrasad|Pausada|Aguardando/i.test(card)),
    'o cartão diz há quanto tempo a etapa está sem apontamento (ou um estado mais grave)');
  ok('Frotas: a lente Sem apontamento lista as frotas paradas e o cartão diz há quanto tempo');

  // 8b. Responsável da frota: vem do grupo, fixo até mudar o cadastro; o apontamento não o pede mais.
  const before = await state();
  const sample = before.stale_updates[0];
  const sampleGroup = before.tasks.find(task => task.id === sample.id).group;
  const ownersStatus = await page.evaluate(async (group, revision) => (await fetch('/api/group-owners', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({owners: {[group]: {owner: 'Wellygton', deputy: 'Marcos'}}, revision})})).status, sampleGroup, before.revision);
  assert.equal(ownersStatus, 200);
  await page.reload({waitUntil: 'networkidle0'});
  await page.waitForSelector('#shell');
  await open('actions', '.action-fleet');
  await page.click('[data-action="action-lens"][data-id="stale"]');
  // Desde a V10 o responsável aparece na ficha da frota ("Responsável") e no painel de edição da etapa.
  await page.waitForSelector(`.action-fleet-toggle[data-id="${sample.fleet}"]`);
  await page.$eval(`.action-fleet-toggle[data-id="${sample.fleet}"]`, node => node.click());
  await page.waitForSelector('.frota-detail .fleet-detail-metrics');
  assert.match(await text('.frota-detail .fleet-detail-metrics'), /Responsável\s*Wellygton/, 'a ficha da frota mostra o responsável do grupo');
  if (!await page.$(`.stage-workspace .stage-card[data-activity="${sample.id}"]`)) await page.click('.stage-workspace .lens-tabs [data-id="all"]');
  const stageEdit = `.stage-workspace .stage-card[data-activity="${sample.id}"] [data-action="actual-edit"]`;
  await page.waitForSelector(stageEdit);
  await page.$eval(stageEdit, node => node.click());
  const form = 'dialog[open] #modal-form';
  await page.waitForSelector(`${form} .actual-owner`);
  assert.match(await text(`${form} .actual-owner`), new RegExp('Wellygton · substituto Marcos.*Definido pelo grupo ' + sampleGroup));
  assert.equal(await page.$(`${form} [name="owner"]`), null);
  await page.$eval(`${form} [name="notes"]`, node => { node.value = ''; });
  await page.type(`${form} [name="notes"]`, 'conferido pelo responsável do grupo');
  await page.click(`${form} button.primary`);
  await page.waitForFunction(() => !document.querySelector('dialog[open]'), {timeout: 15000});
  await page.waitForFunction(id => fetch('/api/state').then(response => response.json())
    .then(data => data.actual[id]?.notes === 'conferido pelo responsável do grupo'), {timeout: 15000}, sample.id);
  await closeDialog().catch(() => {});
  ok('O responsável da frota é o do grupo (ex.: Wellygton), aparece fixo no aviso e no editor e não é mais digitado no apontamento');

  // 9. Relatório semanal em PDF.
  const pdf = await page.evaluate(async () => {
    const response = await fetch('/api/report.pdf');
    const bytes = new Uint8Array(await response.arrayBuffer());
    return {status: response.status, type: response.headers.get('Content-Type'), head: String.fromCharCode(...bytes.slice(0, 5)),
      tail: String.fromCharCode(...bytes.slice(-6)), size: bytes.length};
  });
  assert.equal(pdf.status, 200);
  assert.match(pdf.type, /application\/pdf/);
  assert.equal(pdf.head, '%PDF-');
  assert.match(pdf.tail, /%%EOF/);
  assert.ok(pdf.size > 2000, 'PDF com conteúdo, ' + pdf.size + ' bytes');
  ok('Relatório semanal em PDF abre com o cabeçalho e o final válidos (' + pdf.size + ' bytes)');

  // 10. E-mails e relatórios em Cadastros: destinatário por grupo, senha do SMTP que nunca volta para a tela.
  await open('settings/emails', '#mail-form');
  const groups = await texts('#mail-form template, #mail-form .mail-groups:first-of-type label').catch(() => []);
  await page.click('[data-action="mail-add"]');
  const row = '#mail-recipients tr[data-recipient]:last-child';
  await page.type(`${row} [name="r_name"]`, 'Marta Alves');
  await page.type(`${row} [name="r_email"]`, 'marta.alves@exemplo.com.br');
  await page.click(`${row} [name="r_group"]`);
  await page.click(`${row} [name="r_daily"]`);
  await page.type('#mail-form [name="host"]', 'smtp.exemplo.com.br');
  await page.type('#mail-form [name="user"]', 'pcm@exemplo.com.br');
  await page.type('#mail-form [name="password"]', 'senha-secreta-123');
  await page.type('#mail-form [name="sender"]', 'pcm@exemplo.com.br');
  await page.evaluate(() => { document.querySelector('#toast').textContent = ''; });
  await page.click('[data-action="mail-save"]');
  await waitToast(/salv/i);
  const saved = await page.evaluate(async () => (await fetch('/api/state')).text());
  assert.ok(!saved.includes('senha-secreta-123'), 'a senha do SMTP não volta no estado enviado ao navegador');
  const mail = JSON.parse(saved).mail;
  assert.equal(mail.smtp.has_password, true);
  assert.equal(mail.recipients.length, 1);
  assert.deepEqual([mail.recipients[0].email, mail.recipients[0].reports, mail.recipients[0].groups.length], ['marta.alves@exemplo.com.br', ['weekly'], 1]);
  await open('settings/emails', '#mail-form');
  assert.equal(await page.$eval('#mail-form [name="password"]', node => node.value), '');
  assert.match(await page.$eval('#mail-form [name="password"]', node => node.placeholder), /Gravada/);
  assert.equal(await count('#mail-recipients tr[data-recipient]'), 1);
  assert.equal(await page.$eval('#mail-recipients [name="r_daily"]', node => node.checked), false, 'só o relatório semanal ficou marcado');
  ok('Destinatário com grupo e tipo de envio gravados; a senha do SMTP fica no servidor e o campo volta em branco');

  // 11. Sem servidor de e-mail alcançável o envio manual não trava a tela e o registro mostra a falha com o motivo.
  await page.evaluate(() => { document.querySelector('#toast').textContent = ''; });
  await page.click('[data-action="mail-send"][data-kind="weekly"]');
  await waitToast(/Envio iniciado/);
  let failed = null;
  for (let attempt = 0; attempt < 24 && !failed; attempt++) {
    await wait(2500);
    failed = (await (await page.evaluate(async () => (await fetch('/api/state')).json())).mail.log)
      .find(item => item.kind === 'weekly' && item.status === 'failed');
  }
  assert.ok(failed, 'a falha do envio fica no registro');
  assert.equal(failed.recipient, 'marta.alves@exemplo.com.br');
  assert.ok(failed.detail && failed.detail.length > 3, 'o registro guarda o motivo da falha');
  await page.click('[data-action="mail-refresh"]');
  await page.waitForFunction(() => /Falhou/.test(document.querySelector('#mail-form')?.parentElement?.textContent || document.body.textContent), {timeout: 8000});
  ok('Envio manual com SMTP inalcançável não trava a tela e o registro mostra "Falhou" com o motivo');

  // 12. Quem não tem Cadastros (conta da TV) não recebe e-mails nem dados do SMTP e não consegue gravá-los.
  const viewer = await browser.createBrowserContext();
  const other = await viewer.newPage();
  other.on('pageerror', error => problems.push(error.message));
  await other.goto(`http://127.0.0.1:${port}/`, {waitUntil: 'networkidle0'});
  await other.type('#login-user', 'tv');
  await other.type('#login-password', 'tv-pass-2026-xx');
  await other.click('.login-submit');
  await other.waitForSelector('#shell');
  const viewerState = await other.evaluate(async () => (await fetch('/api/state')).text());
  assert.ok(!viewerState.includes('marta.alves@exemplo.com.br'), 'e-mails de terceiros só aparecem para quem tem Cadastros');
  assert.ok(!viewerState.includes('smtp.exemplo.com.br'));
  assert.equal(JSON.parse(viewerState).mail, undefined);
  const attempts = await other.evaluate(async () => {
    const post = async (path, body) => (await fetch('/api/' + path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)})).status;
    return {mail: await post('mail', {mail: {}, revision: 1}), send: await post('mail-send', {action: 'weekly'}), targets: await post('targets', {targets: {}, revision: 1})};
  });
  assert.deepEqual(attempts, {mail: 403, send: 403, targets: 403});
  await viewer.close();
  ok('Quem não tem Cadastros (conta da TV) não recebe e-mails nem dados do SMTP e não consegue gravá-los nem disparar envios');

  // 13. Celular: nenhuma das telas novas rola para o lado em 390 px.
  await page.setViewport({width: 390, height: 844, isMobile: true, hasTouch: true});
  for (const [hash, ready] of [['curve', '#pcm-forecast'], ['actions', '.action-fleet'], ['settings/emails', '#mail-form']]) {
    await open(hash, ready);
    await wait(600);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    assert.ok(overflow <= 1, `${hash} rola ${overflow}px para o lado em 390 px`);
  }
  await page.setViewport({width: 1440, height: 1000});
  ok('Curva S, Ações e pendências e Cadastros sem rolagem horizontal em 390 px');

  // 14. Nada de mão de obra no apontamento e nada no plano, e a página não gerou erros.
  assert.ok(!(await page.evaluate(async () => (await fetch('/api/state')).text())).includes('labor_hours'), 'o apontamento de mão de obra foi retirado');
  assert.deepEqual(problems, []);
  ok('O apontamento de horas de mão de obra não existe mais e o console ficou sem erros');
} finally {
  await browser?.close();
  server.kill();
}
