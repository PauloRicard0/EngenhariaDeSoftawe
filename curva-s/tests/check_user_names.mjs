// Confere no navegador o nome de exibição dos usuários: criar com nome, editar o próprio nome pelo avatar e ver o nome no topo.
//   OFFICE_QA_DEPS=<pasta com puppeteer-core e @sparticuz/chromium> node tests/check_user_names.mjs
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
let step = 0;
const ok = message => console.log('OK  ' + (++step) + '. ' + message);
const problems = [];
const origin = `http://127.0.0.1:${port}/`;

async function signIn(context, user, password) {
  const page = await context.newPage();
  await page.setViewport({width: 1400, height: 900});
  page.on('pageerror', error => problems.push(error.message));
  page.on('console', message => {
    if (['error', 'warning'].includes(message.type()) && !/favicon|GPU stall|WebGL|403|409|422/.test(message.text())) problems.push(message.text());
  });
  await page.goto(origin, {waitUntil: 'networkidle0'});
  await page.type('#login-user', user);
  await page.type('#login-password', password);
  await page.click('.login-submit');
  await page.waitForSelector('#shell');
  return page;
}
const toast = (page, fragment) => page.waitForFunction(text => document.querySelector('#toast')?.textContent.includes(text), {}, fragment);

try {
  const admin = await signIn(browser.defaultBrowserContext(), 'admin', 'admin-pass-2026');
  const text = selector => admin.$eval(selector, node => node.innerText.replace(/\s+/g, ' ').trim());

  // Sem nome de exibição, o topo mostra o login.
  assert.equal(await text('.top-user'), 'admin');
  assert.equal(await admin.$eval('.top .avatar', node => node.textContent.trim()), 'AD');

  // Cadastrar um usuário com login e nome de exibição.
  await admin.goto(origin + '#settings/usuarios', {waitUntil: 'networkidle0'});
  await admin.click('#cadastro-usuarios button[data-action="user"]:not([data-id])');
  await admin.waitForSelector('.account-modal');
  assert.equal(await admin.$eval('.account-modal [name="display"]', node => node.maxLength), 80);
  await admin.type('.account-modal [name="name"]', 'maria.souza');
  await admin.type('.account-modal [name="display"]', '  Maria   Souza ');
  await admin.type('.account-modal [name="password"]', 'maria-pass-2026');
  await admin.type('.account-modal [name="repeat_password"]', 'maria-pass-2026');
  await admin.click('.account-modal [name="temporary"]');   // 12.6: a pessoa entra a seguir neste teste
  await admin.click('.account-modal button.primary');
  await toast(admin, 'Usuário salvo.');
  const row = await admin.$$eval('#cadastro-usuarios tbody tr', rows => rows.map(item => item.innerText.replace(/\s+/g, ' ').trim()).find(line => line.includes('maria.souza')));
  assert.match(row, /Maria Souza/);
  assert.match(row, /Login maria\.souza/);
  ok('Usuário cadastrado com nome de exibição; a tabela mostra o nome e o login');

  // O login não pode ser trocado ao editar, mas o nome de exibição pode.
  await admin.click('#cadastro-usuarios tbody tr:has([data-id="maria.souza"]) button[data-action="user"]');
  await admin.waitForSelector('.account-modal');
  assert.equal(await admin.$eval('.account-modal [name="name"]', node => node.readOnly), true);
  assert.equal(await admin.$eval('.account-modal [name="display"]', node => node.value), 'Maria Souza');
  await admin.$eval('.account-modal [name="display"]', node => { node.value = ''; });
  await admin.type('.account-modal [name="display"]', 'Maria S. Souza');
  await admin.click('.account-modal button.primary');
  await admin.waitForFunction(() => document.querySelector('#cadastro-usuarios')?.innerText.includes('Maria S. Souza'));
  assert.match(await text('#cadastro-usuarios'), /Login maria\.souza/);
  ok('Editar o usuário troca o nome de exibição e mantém o login');

  // A própria pessoa edita o nome pelo avatar do topo.
  await admin.click('.account-menu summary');
  await admin.click('.account-menu [data-action="profile"]');
  await admin.waitForSelector('#modal-form [name="display"]');
  assert.equal(await admin.$eval('#modal-form [name="display"]', node => node.value), '');
  await admin.type('#modal-form [name="display"]', 'Administrador Geral');
  await admin.click('#modal-form button.primary');
  await toast(admin, 'Nome salvo.');
  await admin.waitForFunction(() => document.querySelector('.top-user')?.textContent.trim() === 'Administrador Geral');
  assert.equal(await admin.$eval('.top .avatar', node => node.textContent.trim()), 'AG');
  assert.match(await admin.$eval('.profile-btn', node => node.title), /login admin/);
  ok('O menu da conta abre "Meu nome de exibição"; o topo passa a mostrar o nome e as iniciais');

  // Na tabela, a própria conta oferece "Editar meu nome" e continua sem poder se desativar.
  await admin.goto(origin + '#settings/usuarios', {waitUntil: 'networkidle0'});
  const own = await admin.$$eval('#cadastro-usuarios tbody tr', rows => rows.map(item => item.innerText.replace(/\s+/g, ' ').trim()).find(line => line.includes('Sessão atual')));
  assert.match(own, /Administrador Geral/);
  assert.match(own, /Login admin/);
  assert.equal(await admin.$$eval('#cadastro-usuarios tbody tr', rows => rows.filter(row => row.innerText.includes('Sessão atual') && row.querySelector('[data-action="profile"]')).length), 1);   // no menu ⋯ da linha (12.6)
  ok('A própria conta mostra "Editar meu nome" na tabela de usuários');

  // Outra pessoa entra e vê o próprio nome no topo.
  const context = await (browser.createBrowserContext ? browser.createBrowserContext() : browser.createIncognitoBrowserContext());
  const maria = await signIn(context, 'maria.souza', 'maria-pass-2026');
  assert.equal(await maria.$eval('.top-user', node => node.textContent.trim()), 'Maria S. Souza');
  assert.equal(await maria.$eval('.top .avatar', node => node.textContent.trim()), 'MS');
  await maria.click('.account-menu summary');           // 12.6: nome de exibição fica no menu da conta
  await maria.click('.account-menu [data-action="profile"]');
  await maria.waitForSelector('#modal-form [name="display"]');
  assert.equal(await maria.$eval('#modal-form [name="display"]', node => node.value), 'Maria S. Souza');
  await maria.$eval('#modal-form [name="display"]', node => { node.value = ''; });
  await maria.click('#modal-form button.primary');
  await toast(maria, 'Nome salvo.');
  await maria.waitForFunction(() => document.querySelector('.top-user')?.textContent.trim() === 'maria.souza');
  ok('Quem não é administrador também edita o próprio nome; vazio volta ao login');
  await context.close();

  assert.deepEqual(problems, [], 'sem erros no console: ' + problems.join(' | '));
  ok('Console sem erros');
} finally {
  await browser.close();
  server.kill();
}
