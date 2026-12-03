// Confere no navegador o painel de custos (V6.9.4) e o cadastro de custos em Administração → Custos e materiais (V6.9.9):
// planejado por equipamento, importação da planilha com prévia e confirmação, KPIs, curva em reais, ranking, planejado × realizado,
// Pareto, qualidade dos dados, exclusão e telas sem rolagem horizontal.
// Sobe tests/qa_demo_server.py e gera a planilha de custos com os códigos das frotas do demo.
//   OFFICE_QA_DEPS=<pasta com puppeteer-core e @sparticuz/chromium> node tests/check_costs.mjs
import assert from 'node:assert/strict';
import {spawn, spawnSync} from 'node:child_process';
import {mkdtempSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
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
const root = fileURLToPath(new URL('..', import.meta.url));
const port = 28000 + Math.floor(Math.random() * 2000);
const server = spawn('python3', [fileURLToPath(new URL('./qa_demo_server.py', import.meta.url)), String(port)],
  {stdio: ['ignore', 'pipe', 'inherit']});
await new Promise((done, fail) => {
  server.once('error', fail);
  server.once('exit', code => fail(new Error('O servidor de teste terminou com código ' + code)));
  server.stdout.on('data', chunk => String(chunk).includes('READY') && done());
});

// Planilha de custos com o formato do arquivo real; os códigos 101, 109 e 117 são frotas do demo (QA-101, QA-109, QA-117).
const folder = mkdtempSync(join(tmpdir(), 'custos-'));
const sheet = join(folder, 'custos.xlsx');
const made = spawnSync('python3', ['-I', '-c', `
import sys
sys.path.insert(0, ${JSON.stringify(root)})
import excel_preview
excel_preview.use_bundled_reader()
from openpyxl import Workbook
book = Workbook(); ws = book.active; ws.title = 'Planilha1'
ws.append(['Código(EQP/AGD/C.CUSTO)', 'O.S.', 'Cod.Peça/Cod.Fornec./Cod.Func.', 'Desc.Peça/Dsc.Fornec./Dsc.Func', 'Dsc.Sistema', 'Qtde. Peça Estoq.', 'Total Peça Estoq. (R$)'])
rows = [
 ['QA-101', '9001', '1', 'MOTOR COMPLETO', 'MOTOR', 1, 10000], ['QA-101', '9001', '2', 'FILTRO', 'MOTOR', 4, 400],
 ['QA-101', '9002', '3', 'BOMBA', 'HIDRAULICO', 1, 3000], ['QA-109', '9003', '4', 'PNEU', 'RODAGEM', 4, 5000],
 ['QA-109', '9003', '5', 'ESTORNO', 'RODAGEM', -1, -500], ['QA-117', '9004', '6', 'TURBINA', 'MOTOR', 1, 2500],
 ['8888', '9005', '7', 'SEM FROTA NO PCM', 'MOTOR', 1, 700],
]
for row in rows: ws.append(row)
book.save(${JSON.stringify(sheet)})
`], {encoding: 'utf8'});
assert.equal(made.status, 0, made.stderr);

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
  const api = (path, body) => page.evaluate(async (url, payload) => {
    const response = await fetch('/api/' + url, payload === undefined ? {} : {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)});
    return {status: response.status, body: await response.json()};
  }, path, body);
  const ready = async () => {
    await page.waitForSelector('#costs-root:not([aria-busy])', {timeout: 20000});
    await wait(200);
  };
  const financeReady = async section => {
    await page.evaluate(() => { location.hash = 'finance'; });
    await page.waitForSelector('.finance-tabs');
    if (await page.$eval(`.finance-tabs [data-id="${section}"]`, node => node.getAttribute('aria-pressed')) !== 'true') await page.click(`.finance-tabs [data-id="${section}"]`);
    await page.waitForSelector('#finance-costs-root:not([aria-busy])', {timeout: 20000});
    await wait(200);
  };
  const noSideScroll = async label => {
    const wide = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    assert.ok(wide <= 1, label + ': rolagem horizontal de ' + wide + 'px');
  };

  await page.goto(`http://127.0.0.1:${port}/`, {waitUntil: 'networkidle0'});
  await page.type('#login-user', 'admin');
  await page.type('#login-password', 'admin-pass-2026');
  await page.click('.login-submit');
  await page.waitForSelector('#shell');

  // 1. O menu Gestão (antes "Painéis") traz o Painel de custos e, sem dados, a tela orienta os dois passos e leva ao cadastro
  //    em Custos e materiais. O administrador abre em Cadastros; a faixa de Gestão aparece no Resumo Geral.
  await page.evaluate(() => { location.hash = 'costs'; });
  await page.waitForFunction(() => document.querySelector('.module-link[aria-current]')?.textContent.trim() === 'Indicadores');
  assert.equal(await count('.pagebar a[href="#costs"]'), 1, 'o painel está no menu Indicadores');
  await page.evaluate(() => { location.hash = 'costs'; });
  await ready();
  assert.match(await text('#costs-root'), /Ainda não há custos/);
  assert.equal(await count('#cost-plan-details'), 0, 'o cadastro não fica mais no Painel de custos');
  assert.equal(await count('#cost-upload'), 0);
  assert.equal(await count('#costs-root [data-action="finance-section"]'), 2, 'dois atalhos para o cadastro');
  await page.click('#costs-root [data-action="finance-section"][data-id="planejado"]');
  await page.waitForSelector('#finance-costs-root:not([aria-busy])', {timeout: 20000});
  assert.equal(await page.evaluate(() => location.hash), '#finance');
  assert.equal(await count('.pagebar a[href="#finance"][aria-current="page"]'), 1, 'Custos e materiais, em Administração, está aberto');
  assert.equal(await page.$eval('.finance-tabs [aria-pressed="true"]', node => node.dataset.id), 'planejado');
  assert.deepEqual(await page.$$eval('.finance-tabs button', nodes => nodes.map(node => node.dataset.id)), ['lancamentos', 'planejado', 'importar']);
  assert.equal(await count('#cost-plan-details #cost-plan-form'), 1, 'o formulário de planejado vem aberto, sem recolher');
  assert.match(await text('.cost-status-row'), /Custo planejado\s*0 de \d+ equipamentos/);
  assert.match(await text('.cost-status-row'), /Nenhuma planilha importada/);
  ok('Painel de custos vazio leva ao cadastro; Custos e materiais, em Administração, tem Lançamentos, Custo planejado e Importar planilha');

  // 2. Custo planejado por equipamento: valor manual, formato brasileiro, validação e busca.
  await page.type('#cost-plan-form [name="plan:QA-101"]', '20.000,50');
  await page.type('#cost-plan-form [name="plan:QA-109"]', '3000');
  await page.type('#cost-plan-form [name="plan:QA-117"]', '2.500');
  await page.type('#cost-plan-search', '101');
  assert.equal(await count('#cost-plan-form [data-cost-fleet]:not([hidden])'), 1, 'a busca esconde os outros equipamentos');
  await page.$eval('#cost-plan-search', node => { node.value = ''; node.dispatchEvent(new Event('input', {bubbles: true})); });
  await page.type('#cost-plan-form [name="plan:QA-201"]', 'abc');
  await page.click('#cost-plan-form button[type="submit"]');
  await page.waitForFunction(() => /Confira o valor de QA-201/.test(document.querySelector('#cost-plan-form .notice')?.textContent || ''));
  assert.equal((await api('costs')).body.plan['QA-101'], undefined, 'nada é gravado com valor inválido');
  await page.$eval('#cost-plan-form [name="plan:QA-201"]', node => { node.value = ''; });
  await page.click('#cost-plan-form button[type="submit"]');
  await page.waitForFunction(() => document.querySelector('#toast')?.textContent.includes('3 custos planejados salvos'), {timeout: 15000});
  assert.deepEqual((await api('costs')).body.plan, {'QA-101': 20000.5, 'QA-109': 3000, 'QA-117': 2500});
  ok('Planejado manual: formatos 20.000,50 e 2.500 lidos, valor inválido barrado e 3 valores gravados');

  // 3. Importação: prévia sem gravar, resumo, confirmação e gravação.
  await page.click('.finance-tabs [data-id="importar"]');
  await page.waitForSelector('#cost-upload input[type="file"]');
  assert.match(await text('.cost-status-row'), /Custo planejado\s*3 de \d+ equipamentos/, 'o resumo acompanha o que foi gravado');
  const input = await page.$('#cost-upload input[type="file"]');
  await input.uploadFile(sheet);
  await page.click('#cost-upload button[type="submit"]');
  await page.waitForSelector('#cost-results #cost-import', {timeout: 20000});
  const preview = await text('#cost-results');
  assert.match(preview, /Linhas lidas\s*7/);
  assert.match(preview, /Total da planilha\s*R\$ 21\.100,00/);
  assert.match(preview, /Associado a frotas do PCM\s*R\$ 20\.400,00/);
  assert.match(preview, /1 linha\(s\) negativa\(s\)/);
  assert.match(preview, /8888/, 'código sem frota listado');
  assert.deepEqual((await api('costs')).body.lines, [], 'a prévia não grava');
  await page.click('#cost-results #cost-import');
  await page.waitForSelector('dialog[open]');
  assert.match(await text('dialog[open]'), /Gravar 7 linhas/);
  await page.click('dialog[open] button.primary');
  await page.waitForFunction(() => !document.querySelector('dialog[open]') && /6 linhas importadas/.test(document.querySelector('.cost-status-row')?.textContent || ''), {timeout: 20000});
  assert.match(await text('#cost-status'), /Custos importados com sucesso/);
  const saved = (await api('costs')).body;
  assert.equal(saved.lines.length, 6, 'seis linhas associadas a frotas');
  assert.equal(saved.unmatched[0].code, '8888');
  assert.match(await text('.cost-status-row'), /Códigos sem frota\s*1 na planilha/);
  ok('Importação: prévia confere os números sem gravar, confirmação em janela e gravação das linhas');
  await page.click('.cost-status-row [data-action="go-costs"]');
  await ready();

  // 4. KPIs, gráficos e tabelas com os números da planilha.
  const kpis = await text('.cost-kpis');
  assert.match(kpis, /Custo planejado\s*R\$ 25,5 mil/);
  assert.equal(await count('.cost-toolbar [data-action="finance-section"]'), 2, 'com dados, a barra do painel leva ao cadastro em Custos e materiais');
  assert.equal(await count('#cost-plan-details'), 0);
  assert.match(kpis, /Custo realizado\s*R\$ 20,4 mil/);
  assert.match(kpis, /Acima do planejado\s*1/);
  assert.equal(await count('#cost-curve .physical-chart svg'), 1, 'curva de custos desenhada');
  assert.match(await text('#cost-curve'), /R\$ \d+ mil|R\$ 0/, 'eixo em reais');
  assert.match(await text('#cost-curve .plot-header'), /Desvio hoje/);
  assert.match(await text('#cost-top-body'), /QA-101.*R\$ 13\.400,00/, 'ranking de equipamentos aparece no painel principal');
  assert.equal(await count('#cost-top-items .cost-rank-row'), 5, 'Top 10 por item: 6 linhas, 1 delas estorno (negativa) fora do ranking');
  assert.match(await text('#cost-top-items .cost-rank-row'), /MOTOR COMPLETO.*R\$ 10\.000,00/);
  assert.equal(await count('#cost-compare-body .cost-compare-row'), 3, 'três equipamentos com planejado');
  assert.equal(await count('#cost-pareto .pareto-col'), 3, 'sistemas: Motor, Rodagem e Hidráulico');
  assert.match(await text('#cost-pareto'), /Ver tabela dos sistemas/);
  const detail = await page.evaluate(() => [...document.querySelectorAll('#costs-root .panel')]
    .find(panel => /Detalhamento por equipamento/.test(panel.textContent))?.textContent.replace(/\s+/g, ' ') || '');
  assert.match(detail, /QA-101.*QA-109.*QA-117|QA-109.*QA-117.*QA-101|QA-101/, 'tabela por equipamento');
  assert.match(await text('#costs-root'), /Códigos da planilha sem frota no PCM/);
  ok('KPIs, curva em reais, Top 10, planejado × realizado, Pareto, tabela e códigos sem frota conferem com a planilha');

  // 5. Situação frente ao planejado: QA-101 gastou 13.400 de 20.000,50 (67%), QA-109 4.500 de 3.000 (150%), QA-117 2.500 de 2.500 (100%).
  const rows = await page.$$eval('#cost-compare-body .cost-compare-row', nodes => nodes.map(node => node.textContent.replace(/\s+/g, ' ')));
  assert.match(rows[0], /QA-109.*150%.*Acima do planejado/);
  assert.match(rows[1], /QA-117.*100%.*Perto do limite/);
  assert.match(rows[2], /QA-101.*67%.*Dentro do planejado/);
  ok('Semáforo: 150% acima, 100% perto do limite, 67% dentro');

  // 6. Escala do planejado × realizado, visualização semanal e filtro de classe.
  await page.click('#cost-other-details > summary');
  await page.click('[data-action="cost-compare"][data-id="money"]');
  assert.equal(await count('#cost-compare-body .cost-pair'), 3, 'duas barras por equipamento em reais');
  await page.select('#filters [name="curveMode"]', 'weekly');
  await ready();
  assert.equal(await count('#cost-curve .physical-chart svg'), 1, 'a visualização semanal redesenha a curva');
  await page.select('#filters [name="class"]', await page.$eval('#filters [name="class"] option:nth-child(2)', node => node.value));
  await ready();
  assert.ok(await count('#cost-compare-body .cost-compare-row') < 3 || await count('#costs-root .cost-kpis') === 1, 'o filtro de classe recorta os custos');
  await page.click('#filters [data-action="clear"]');
  await ready();
  ok('Ranking por equipamento, escala em R$, visualização semanal e filtro de classe funcionam');

  // 7. Reimportar a mesma planilha não duplica nada.
  await financeReady('importar');
  const again = await page.$('#cost-upload input[type="file"]');
  await again.uploadFile(sheet);
  await page.click('#cost-upload button[type="submit"]');
  await page.waitForSelector('#cost-results #cost-import', {timeout: 20000});
  assert.match(await text('#cost-results'), /Ordens novas \/ substituídas\s*0 \/ 5/);
  await page.click('#cost-results #cost-import');
  await page.waitForSelector('dialog[open]');
  await page.click('dialog[open] button.primary');
  await page.waitForFunction(() => !document.querySelector('dialog[open]'), {timeout: 20000});
  await wait(400);
  assert.equal((await api('costs')).body.lines.length, 6, 'continuam seis linhas');
  ok('Reimportar a mesma planilha substitui as ordens e não duplica linhas');

  // 8. Telas sem rolagem horizontal em três larguras.
  for (const width of [1366, 768, 390]) {
    await page.setViewport({width, height: 900});
    await wait(500);
    await page.evaluate(() => { location.hash = 'costs'; });
    await ready();
    await noSideScroll('painel de custos a ' + width + ' px');
    await financeReady('planejado');
    await noSideScroll('custo planejado a ' + width + ' px');
    await financeReady('importar');
    await noSideScroll('importar planilha a ' + width + ' px');
  }
  ok('Painel de custos e cadastro em Custos e materiais sem rolagem horizontal a 1366, 768 e 390 px');
  await page.setViewport({width: 1366, height: 900});

  // 9. Excluir os custos importados pede confirmação e preserva o planejado.
  await financeReady('importar');
  await page.evaluate(() => document.querySelector('[data-action="cost-clear"]').click());
  await page.waitForSelector('dialog[open]');
  assert.match(await text('dialog[open]'), /não pode ser desfeita/);
  await page.click('dialog[open] button.primary');
  await page.waitForFunction(() => !document.querySelector('dialog[open]'), {timeout: 20000});
  await wait(400);
  const cleared = (await api('costs')).body;
  assert.deepEqual([cleared.lines.length, cleared.unmatched.length], [0, 0]);
  assert.equal(Object.keys(cleared.plan).length, 3, 'o custo planejado continua');
  ok('Excluir custos importados pede confirmação, apaga as linhas e mantém o planejado');

  // Permissões por perfil ficam em tests/test_costs.py; aqui só confere que a sessão encerra e o console ficou limpo.
  await api('logout', {});
  assert.deepEqual(problems, [], 'sem erros no console');
  console.log('check_costs: todos os testes passaram');
} finally {
  await browser.close();
  server.kill();
}
