// Confere no navegador a página Oficina 3D em uma tela só (V6.9.9): indicadores, quadro de fluxo com o que está em execução e o % realizado,
// detalhes do box abertos na linha, cor da planta (Fila, Ocupação, Avanço), mapa 3D/2D, legenda por situação e detalhamento por box e ativo.
// Sobe tests/qa_demo_server.py (15 frotas em boxes, uma com impedimento registrado).
//   OFFICE_QA_DEPS=<pasta com puppeteer-core e @sparticuz/chromium> node tests/check_office_page.mjs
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
  await page.setViewport({width: 1600, height: 1000});
  page.on('pageerror', error => problems.push(error.message));
  page.on('console', message => {
    if (['error', 'warning'].includes(message.type()) && !/favicon|GPU stall|WebGL|403|409|422/.test(message.text())) problems.push(message.text());
  });
  await page.goto(`http://127.0.0.1:${port}/`, {waitUntil: 'networkidle0'});
  await page.type('#login-user', 'admin');
  await page.type('#login-password', 'admin-pass-2026');
  await page.click('.login-submit');
  await page.waitForSelector('#shell');
  await page.evaluate(() => { location.hash = 'office'; });
  await page.waitForSelector('.twin-live-kpis > div');
  const text = selector => page.$eval(selector, node => node.textContent.replace(/\s+/g, ' ').trim());
  const count = selector => page.$$eval(selector, nodes => nodes.length);

  await page.evaluate(() => localStorage.removeItem('curva-oficina-secao'));
  const openDrill = async () => {
    if (!await page.$eval('.office-drill-details', node => node.open)) await page.click('.office-drill-details > summary');
  };

  // Uma tela só: título único, sem os três cartões de visão, cinco indicadores, quadro de fluxo e planta.
  assert.equal(await text('.page-head h1'), 'Oficina 3D');  // 12.6: título igual ao menu
  assert.equal(await count('.office-sections'), 0, 'não há mais as três visões no topo');
  // 12.5.5: os indicadores da oficina passaram para o painel "Situação agora" (gêmeo digital).
  assert.deepEqual(await page.$$eval('.twin-live-kpis > div > small:first-child', nodes => nodes.map(node => node.textContent.trim())),
    ['Vagas físicas', 'Ocupação confirmada', 'A confirmar', 'Vagas livres', 'Frotas na fila', 'Saídas indeterminadas', 'Impedimentos ativos']);
  assert.match(await text('.twin-live-kpis > div:nth-child(1) strong'), /^\d+$/);
  assert.equal(await text('.twin-live-kpis > div:nth-child(7) strong'), '1', 'A frota com impedimento aparece em Impedimentos ativos.');
  assert.ok(await count('.flow-board-grid .flow-row') >= 3, 'quadro de fluxo com um cartão por box');
  await page.waitForSelector('#office-scene canvas');
  // V12.1.1: quatro camadas à vista e as demais em "Mais camadas".
  assert.deepEqual(await page.$$eval('.office-color > .segmented button', nodes => nodes.map(node => node.textContent.trim() + ':' + node.getAttribute('aria-pressed'))),
    ['Fila:true', 'Ocupação:false', 'Avanço:false', 'Impedimentos:false'], 'a planta abre colorida pela fila');
  assert.deepEqual(await page.$$eval('.office-more-layers button', nodes => nodes.map(node => node.textContent.trim())),
    ['Permanência', 'Atividades', 'Equipes', 'Prontidão', 'Demanda 7 dias', 'Liberação'], 'as demais camadas ficam em "Mais camadas"');
  assert.equal(await page.$eval('.plant-key', node => node.getAttribute('aria-label')), 'Fila real por box');
  assert.equal(await count('.plant-key button'), 3);
  ok('Uma tela só: cinco indicadores, quadro de fluxo, planta e a cor escolhida em "Colorir por" (Fila abre primeiro)');

  // Em cada box: o que está em execução e o percentual realizado. Desde a V10.3 o quadro de fluxo é compacto
  // ("Posições: …") e o detalhe de cada frota aparece ao escolher o box.
  const occupiedBox = await page.evaluate(() => [...document.querySelectorAll('.flow-row')]
    .find(row => /Posições:/.test(row.querySelector('.flow-compact-foot')?.textContent || ''))?.dataset.box);
  assert.ok(occupiedBox, 'há frota em box');
  await page.click(`.flow-row[data-box="${occupiedBox}"] .flow-box-name`);
  await page.waitForSelector('.flow-row.is-selected .flow-occupant');
  const occupants = await page.$$eval('.flow-row.is-selected .flow-occupant', nodes => nodes.map(node => node.textContent.replace(/\s+/g, ' ').trim()));
  assert.ok(occupants.length >= 1, 'o box escolhido mostra as frotas');
  for (const occupant of occupants) {
    assert.match(occupant, /Em execução:|Nada em execução|Todas as etapas concluídas/, occupant);
    assert.match(occupant, /Realizado \d+% · \d+ realizadas?/, occupant);
  }
  ok('Cada frota no box mostra a etapa em execução, o realizado e as contagens de etapas');

  // As contagens são links: abrem em Frotas a lista de etapas pendentes da frota.
  const linked = await page.$eval('.flow-row .flow-occupant .tally-link[data-view="open"]', node => node.dataset.id);
  await page.click('.flow-row .flow-occupant .tally-link[data-view="open"]');
  await page.waitForSelector('.frota-detail .stage-workspace .lens-tabs');
  assert.equal(await page.evaluate(() => location.hash), '#actions');
  assert.match(await text('#action-detail-title'), new RegExp('^' + linked));
  assert.equal(await page.$eval('.stage-workspace .lens-tabs [aria-pressed="true"]', node => node.dataset.id), 'open');
  await page.evaluate(() => { location.hash = 'office'; });
  await page.waitForSelector('.flow-row');
  ok('Pendentes no quadro de fluxo abrem a lista de etapas pendentes da frota em Frotas');

  // Detalhes do box: abrem na própria linha, com o cartão da frota e o atalho para Frotas.
  await page.select('[name="officeBox"]', await page.$eval('[name="officeBox"] option[value*="REBOQUE"], [name="officeBox"] option:nth-child(3)', node => node.value));
  await page.waitForSelector('#office-detail .office-fleet-card');
  assert.equal(await count('#office-detail'), 1);
  assert.equal(await count('.flow-row.is-selected #office-detail'), 1, 'os detalhes abrem dentro do cartão do box');
  const fleetId = await page.$eval('.office-fleet-card .office-fleet-card-name small', node => node.textContent.replace('Frota ', '').trim());
  assert.match(await text('.office-fleet-card'), /Em execução|Situação/);
  const boxName = await page.$eval('.flow-row.is-selected .flow-box-name', node => node.textContent.trim());
  await page.click('.flow-row.is-selected .flow-box-name');
  await page.waitForFunction(() => !document.querySelector('.flow-row.is-selected'));
  assert.equal(await count('#office-detail'), 0, 'clicar de novo no box fecha os detalhes');
  await page.click(`.flow-row .flow-box-name`);
  await page.waitForSelector('.flow-row.is-selected #office-detail');
  await page.select('[name="officeBox"]', await page.$eval('[name="officeBox"] option[value*="REBOQUE"], [name="officeBox"] option:nth-child(3)', node => node.value));
  await page.waitForSelector('#office-detail .office-fleet-card [data-action="office-see-progress"]');
  // Escolhida a frota, o box mostra o avanço dela: planejado, realizado e desvio até hoje.
  await page.select('[name="officeFleet"]', fleetId);
  await page.waitForFunction(() => /Planejado/.test(document.querySelector('#office-detail .office-progress-detail')?.textContent || ''), {timeout: 15000});
  const progress = await text('#office-detail .office-progress-detail');
  assert.match(progress, /Avanço da frota até \d\d\/\d\d\/\d{4}/);
  assert.match(progress, /Planejado.*\d+(,\d+)?%.*Realizado.*\d+(,\d+)?%/);
  await page.click('#office-detail [data-action="office-see-progress"]');
  await page.waitForSelector('#action-detail-title');
  assert.match(await text('#action-detail-title'), new RegExp('^' + fleetId));
  assert.equal(await page.evaluate(() => location.hash), '#actions');
  ok('Clicar no box abre os detalhes na linha (e de novo fecha); Ver avanço da frota leva ao detalhe da frota em Frotas (' + boxName + ')');
  await page.evaluate(() => { location.hash = 'office'; });
  await page.waitForSelector('.twin-live-kpis > div');

  // Colorir por Avanço: a legenda passa a ser o desvio frente ao plano, a planta 3D continua aberta e o quadro não muda.
  const boardBefore = await count('.flow-board-grid .flow-row');
  await page.click('[data-action="office-section"][data-id="avanco"]');
  await page.waitForSelector('.plant-key[aria-label="Avanço frente ao plano"]');
  await page.waitForSelector('#office-scene canvas');
  assert.equal(await page.evaluate(() => localStorage.getItem('curva-oficina-secao')), 'avanco');
  assert.equal(await count('.flow-board-grid .flow-row'), boardBefore, 'o quadro de fluxo é o mesmo em qualquer cor');
  assert.equal(await text('.page-head h1'), 'Oficina 3D');  // 12.6: título igual ao menu
  const legend = await page.$$eval('.plant-key button', nodes => nodes.map(node => node.querySelector('span').textContent));
  assert.deepEqual(legend.slice(0, 2), ['Abaixo do plano', 'No plano ou adiantado']);
  assert.equal(legend.at(-1), 'Box livre');
  ok('Colorir por Avanço: legenda frente ao plano, escolha lembrada e o mesmo quadro de fluxo');

  // Detalhamento: recolhido por padrão, uma linha por frota em box, do mais crítico ao mais adiantado.
  assert.equal(await page.$eval('.office-drill-details', node => node.open), false);
  await openDrill();
  assert.equal(await count('#office-drill .drill-item'), 15);
  assert.equal(await page.$eval('#office-drill .drill-item', node => node.dataset.fleet), 'QA-222', 'O item crítico vem primeiro.');
  const headers = await page.$$eval('.drill-head [role="columnheader"]', nodes => nodes.map(node => node.textContent));
  // Desde a V10.3 a tabela traz também a etapa atual e a contagem de atividades.
  assert.deepEqual(headers, ['Setor / Box', 'Ativo / OS', 'Responsável', 'Etapa atual', 'Atividades', 'Avanço geral', 'Status']);
  ok('Detalhamento por box e ativo recolhido, com Setor/Box, Ativo/OS, Responsável, Etapa atual, Atividades, Avanço geral e Status e o crítico no topo');

  // Planta 2D vetorial e clicável.
  await page.click('[data-action="office-view"][data-id="2d"]');
  await page.waitForSelector('#plant2d-host .pz');
  assert.equal(await page.$eval('#office-scene-box', node => node.hidden), true);
  assert.equal(await page.evaluate(() => localStorage.getItem('curva-oficina-vista')), '2d');
  assert.ok(await count('#plant2d-host .pz') >= 20);
  const tones = await page.$$eval('#plant2d-host .pz', nodes => [...new Set(nodes.map(node => [...node.classList].find(name => name.startsWith('tone-'))))].sort());
  assert.ok(tones.includes('tone-done') && tones.includes('tone-critical') && tones.includes('tone-free'), 'Cores: ' + tones);
  ok('Planta 2D vetorial com as áreas coloridas pelo desvio do plano e vista lembrada na próxima visita');

  // Filtro pela legenda esmaece o mapa e filtra a tabela.
  await page.click('.plant-key button[data-id="done"]');
  assert.equal(await page.$eval('.plant-key button[data-id="done"]', node => node.getAttribute('aria-pressed')), 'true');
  assert.equal(await count('#office-drill .drill-item'), 1);
  assert.ok(await count('#plant2d-host .pz.is-dim') > 10);
  await page.click('.plant-key button[data-id="done"]');
  assert.equal(await count('#office-drill .drill-item'), 15);
  ok('Legenda filtra a tabela e destaca no mapa as áreas da situação escolhida');

  // Clicar na linha abre os processos por disciplina, destaca o box no mapa e abre os detalhes dele no quadro.
  await page.click('#office-drill .drill-item[data-fleet="QA-222"] summary');
  await page.waitForSelector('#office-drill .drill-item[data-fleet="QA-222"][open] .drill-disciplines li');
  assert.equal(await count('#office-drill .drill-item[open] .drill-disciplines li'), 4);
  assert.match(await text('#office-drill .drill-item[open] .drill-disciplines'), /Elétrica.*Bloqueada/);
  assert.match(await text('#office-drill .drill-item[open] .drill-disciplines'), /Aguardando peça: válvula hidráulica/);
  assert.equal(await count('#plant2d-host .pz.is-selected'), 1);
  await page.waitForSelector('.flow-row.is-selected #office-detail');
  assert.match(await text('.flow-row.is-selected #office-detail'), /QA-222/, 'Os detalhes do box acompanham a linha escolhida.');
  ok('Linha da frota abre as quatro disciplinas, mostra o impedimento e abre os detalhes do box no quadro');

  // Clique e teclado numa área do mapa 2D selecionam o box e a tabela acompanha.
  await page.$eval('#plant2d-host .pz.tone-done', node => node.dispatchEvent(new MouseEvent('click', {bubbles: true})));
  assert.equal(await count('#office-drill .drill-item.is-box, #office-drill .drill-item.is-selected'), 1);
  await page.$eval('#plant2d-host .pz.tone-critical', node => node.focus());
  await page.keyboard.press('Enter');
  assert.equal(await page.$eval('#plant2d-host .pz.tone-critical', node => node.getAttribute('aria-pressed')), 'true');
  ok('Clicar ou pressionar Enter numa área do mapa seleciona o box');

  // Trocar a cor muda a legenda; voltar ao 3D recria a cena.
  await page.click('[data-action="office-section"][data-id="ocupacao"]');
  await page.waitForSelector('.plant-key[aria-label="Ocupação dos boxes"]');
  assert.equal(await count('.plant-key button'), 4);
  await page.click('[data-action="office-section"][data-id="fila"]');
  await page.waitForSelector('.plant-key[aria-label="Fila real por box"]');
  await page.click('[data-action="office-view"][data-id="3d"]');
  await page.waitForSelector('#office-scene canvas');
  assert.equal(await page.$eval('#plant2d-host', node => node.hidden), true);
  await wait(800);
  assert.deepEqual(problems, [], 'sem erros no console: ' + problems.join(' | '));
  ok('Troca de cor, volta ao 3D e console sem erros');
} finally {
  await browser.close();
  server.kill();
}
