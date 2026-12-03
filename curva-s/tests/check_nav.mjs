import {clickTvOption} from './tv_browser_options.mjs';
// Confere no navegador o menu superior por módulo (computador, a partir de 1100 px), o menu lateral que continua no celular e
// no modo TV e as permissões do menu. Sobe tests/qa_replan_server.py com dados fictícios. Mesmas dependências de check_replan.mjs:
//   OFFICE_QA_DEPS=<pasta com puppeteer-core e @sparticuz/chromium> node tests/check_nav.mjs
// Com CHROME_PATH apontando para um Chrome instalado, o pacote @sparticuz/chromium não é necessário.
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
const origin = `http://127.0.0.1:${port}/`;
const server = spawn('python3', [fileURLToPath(new URL('./qa_replan_server.py', import.meta.url)), String(port), 'with'],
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

async function open(user, password, width = 1440) {
  const page = await (await browser.createBrowserContext()).newPage();
  await page.setViewport(width < 700 ? {width, height: 844, isMobile: true, hasTouch: true, deviceScaleFactor: 2} : {width, height: 900});
  const problems = [];
  page.on('pageerror', error => problems.push(error.message));
  page.on('console', message => {
    if (message.type() === 'error' && !/favicon|403|409|422/.test(message.text())) problems.push(message.text());
  });
  await page.goto(origin, {waitUntil: 'networkidle0'});
  await page.type('#login-user', user);
  await page.type('#login-password', password);
  await page.click('.login-submit');
  await page.waitForSelector('#shell');
  await wait(900);
  page.problems = problems;
  return page;
}
const text = (page, selector) => page.evaluate(value => document.querySelector(value)?.innerText.replace(/\s+/g, ' ') || '', selector);
const visible = (page, selector) => page.evaluate(value => [...document.querySelectorAll(value)]
  .filter(item => item.getClientRects().length).map(item => item.innerText.replace(/\s+/g, ' ').trim()), selector);
const modules = page => visible(page, '.top-modules .module-link');
const pages = page => visible(page, '.pagebar a');
const current = (page, selector) => page.evaluate(value => document.querySelector(value)?.innerText.replace(/\s+/g, ' ').trim() || '', selector);
const go = async (page, hash) => { await page.evaluate(value => { location.hash = value; }, hash); await wait(500); };

try {
  // 1. Administrador, 1440 px: módulos no topo e páginas do módulo ativo na faixa seguinte.
  const admin = await open('admin', 'admin-pass-2026');
  await go(admin, 'actions');
  // 12.6: Sistema entrou em Administração (Histórico e Saúde do servidor); quatro módulos.
  assert.deepEqual((await modules(admin)).map(item => item.replace(/ \d+$/, '')), ['Visão geral', 'Operação', 'Programação', 'Indicadores', 'Planejamento', 'Administração']);
  assert.equal(await current(admin, '.module-link[aria-current]'), 'Operação');
  assert.deepEqual(await pages(admin), ['Oficina digital', 'Frotas', 'Reformas finalizadas']);  // V12.5.3: Agenda passou para Operação
  assert.equal(await current(admin, '.pagebar a[aria-current=page]'), 'Frotas');
  assert.equal((await visible(admin, '#navigation')).length, 0);
  assert.equal((await visible(admin, 'header.top .top-modules')).length, 1);
  const [red, green, blue] = await admin.$eval('.top', node => getComputedStyle(node).backgroundColor.match(/\d+/g).map(Number));
  assert.ok(green>red&&green>blue, 'A barra superior usa a paleta verde.');
  assert.equal((await visible(admin, '.sidebar .side-pages a')).length, 0);
  assert.equal(await admin.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth), true);
  assert.deepEqual(admin.problems, []);
  ok('barra superior verde e abas do módulo ativo no computador');

  // 2. Clicar num módulo abre a primeira página dele e troca a faixa; clicar numa página do módulo mantém o módulo.
  await admin.click('.top-modules a[href="#planning"]');
  await wait(500);
  assert.equal(await admin.evaluate(() => location.hash), '#planning');
  assert.equal(await current(admin, '.module-link[aria-current]'), 'Planejamento');
  assert.deepEqual(await pages(admin), ['Planejamento', 'Gantt', 'Resumo do planejamento', 'Planejamento aprovado', 'Cronograma aprovado', 'Recursos e gargalos']);
  await admin.click('.pagebar a[href="#resources"]');
  await wait(500);
  assert.match(await text(admin, 'h1'), /^Recursos e gargalos/);
  assert.equal(await current(admin, '.pagebar a[aria-current=page]'), 'Recursos e gargalos');
  assert.equal(await current(admin, '.module-link[aria-current]'), 'Planejamento');
  assert.equal(await admin.$eval('.module-link[aria-current]', item => item.getAttribute('href')), '#resources');
  assert.deepEqual(admin.problems, []);
  ok('o módulo abre na primeira página, a faixa troca com ele e a página atual fica marcada');

  // 3. Links antigos abrem os painéis atuais (inclui bases que ainda têm solicitações salvas).
  await go(admin, 'overview');
  assert.equal(await admin.evaluate(() => location.hash), '#curve');
  assert.deepEqual(await pages(admin), ['Resumo Geral', 'Curva S', 'Painel de custos', 'Confiabilidade', 'Custos e materiais']);
  await go(admin, 'replan');
  assert.equal(await admin.evaluate(() => location.hash), '#actions');
  assert.equal(await admin.evaluate(() => document.querySelectorAll('.top-modules .nav-count').length), 0);
  ok('links antigos levam à Curva S ou a Frotas');

  // 4. Conta (12.6): o menu da conta reúne senha, tema, preferências e sair.
  await admin.click('.account-menu summary');
  await admin.click('.account-menu [data-action="change-password"]');
  await admin.waitForSelector('dialog[open]');
  await admin.keyboard.press('Escape');
  await wait(300);
  // O tema padrão é o escuro desde a V10; o botão do topo alterna e volta.
  const initialTheme = await admin.evaluate(() => document.documentElement.dataset.theme || 'dark');
  await admin.click('.account-menu summary');
  await admin.click('.account-menu [data-action="theme"]');
  await wait(300);
  assert.equal(await admin.evaluate(() => document.documentElement.dataset.theme), initialTheme === 'dark' ? 'light' : 'dark');
  await admin.click('.account-menu summary');
  await admin.click('.account-menu [data-action="theme"]');
  await wait(300);
  assert.equal(await admin.evaluate(() => document.documentElement.dataset.theme), initialTheme);
  assert.deepEqual(admin.problems, []);
  ok('alterar senha e tema ficam no menu da conta');

  // 5. Teclado: o foco nos módulos e nas páginas tem contorno visível.
  await admin.focus('.top-modules a:nth-child(3)');
  await admin.keyboard.press('Tab');
  const outline = await admin.evaluate(() => { const style = getComputedStyle(document.activeElement); return [document.activeElement.className, style.outlineStyle, style.outlineWidth]; });
  assert.deepEqual(outline.slice(1), ['solid', '3px']);
  ok('foco por teclado visível nos módulos e nas páginas');

  // 6. Planejador: só os módulos de Planejamento e Administração, e em Administração só Cadastros.
  const planner = await open('plano', 'plano-pass-2026');
  assert.deepEqual((await modules(planner)).map(item => item.replace(/ \d+$/, '')).filter(item => /Planejamento|Administração/.test(item)), ['Planejamento', 'Administração']);
  await go(planner, 'settings');
  assert.deepEqual(await pages(planner), ['Central de Administração', 'Planta 3D']);
  assert.ok(!(await visible(planner, '.pagebar a')).includes('Custos e materiais'));
  await go(planner, 'planning');
  // R2 (12.6): o Planejador consulta o Cronograma aprovado completo; o histórico de versões segue com o Administrador.
  assert.deepEqual(await pages(planner), ['Planejamento', 'Gantt', 'Resumo do planejamento', 'Cronograma aprovado', 'Recursos e gargalos']);
  assert.deepEqual(planner.problems, []);
  ok('o menu superior respeita as permissões do perfil Planejador');

  // 7. Páginas iniciais por perfil.
  const editor = await open('editor', 'editor-pass-2026');
  assert.match(await text(editor, 'h1'), /^Operação de frotas/);
  assert.equal(await current(editor, '.module-link[aria-current]'), 'Operação');
  const manager = await open('gestor', 'gestor-pass-2026');
  assert.equal(await current(manager, '.module-link[aria-current]'), 'Visão geral');
  assert.match(await text(manager, 'h1'), /^Resumo Geral/);
  assert.deepEqual(editor.problems.concat(manager.problems), []);
  ok('encarregado abre em Frotas e gestor no Resumo Geral');

  // 8. O tablet mantém os módulos. No celular o botão abre o menu completo.
  const tablet = await open('admin', 'admin-pass-2026', 1000);
  assert.equal((await modules(tablet)).length, 6);
  // O administrador abre na Central de Administração (página inicial por perfil).
  assert.deepEqual(await pages(tablet), ['Central de Administração', 'Layout e Modo TV', 'Planta 3D', 'Histórico de alterações', 'Saúde do servidor']);
  const phone = await open('admin', 'admin-pass-2026', 390);
  assert.equal((await modules(phone)).length, 0);
  assert.equal((await visible(phone, '#navigation')).length, 0);
  await phone.click('[data-action="menu"]');
  assert.ok((await visible(phone, '#navigation a')).includes('Curva S'));
  assert.ok((await visible(phone, '#navigation a')).includes('Central de Administração'));
  assert.deepEqual(tablet.problems.concat(phone.problems), []);
  ok('módulos no topo em 1000 px e menu completo acessível no celular');

  // 9. Modo TV não mostra o menu superior; ao sair ele volta.
  await admin.click('[data-action="tv-start"]');
  await wait(600);
  assert.equal((await modules(admin)).length + (await pages(admin)).length, 0);
  await clickTvOption(admin, '[data-action="tv-exit"]');
  await wait(600);
  assert.equal((await modules(admin)).length, 6);
  assert.deepEqual(admin.problems, []);
  ok('o modo TV esconde o menu superior e ele volta ao sair');

  await go(admin, 'office');
  assert.equal(await current(admin, '.module-link[aria-current]'), 'Operação');
  assert.equal(await current(admin, '.pagebar a[aria-current=page]'), 'Oficina digital');
  await admin.waitForFunction(() => {
    const node=document.querySelector('.office-fleet-percent[data-progress-plate]');
    return node?.title?.includes('Planejado')&&node.title.includes('Desvio');
  });
  const plate=await admin.$eval('.office-fleet-plate', button => ({
    number:button.querySelector('strong').textContent,
    numberFits:button.querySelector('strong').scrollWidth<=button.querySelector('strong').clientWidth+1,
    progress:button.querySelector('[data-progress-plate]').textContent,
    details:button.querySelector('[data-progress-plate]').title,
  }));
  assert.equal(plate.number, '1971');
  assert.equal(plate.numberFits, true);
  assert.match(plate.progress, /^\d+(,\d+)?%$/);
  assert.match(plate.details, /Realizado.*Planejado.*Desvio/);
  ok('Oficina 3D aparece em Operação, com avanço compacto e métricas completas no detalhe');
} finally {
  await browser.close();
  server.kill();
}
