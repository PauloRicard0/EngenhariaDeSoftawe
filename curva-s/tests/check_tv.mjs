import {clickTvOption} from './tv_browser_options.mjs';
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {createRequire} from 'node:module';
import {join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {pinBrowserClock} from './browser_clock.mjs';

const requireTest = createRequire(process.env.OFFICE_QA_DEPS
  ? join(resolve(process.env.OFFICE_QA_DEPS), 'package.json') : import.meta.url);
const puppeteer = requireTest('puppeteer-core');
const chromium = process.env.CHROME_PATH ? null : (await import(requireTest.resolve('@sparticuz/chromium'))).default;
const port = 20500 + Math.floor(Math.random() * 1000);
const server = spawn('python3', [fileURLToPath(new URL('./qa_replan_server.py', import.meta.url)), String(port), 'tv'],
  {stdio: ['ignore', 'pipe', 'inherit']});
let browser;

try {
  await new Promise((ready, fail) => {
    server.once('error', fail);
    server.once('exit', code => fail(new Error('Servidor de teste terminou com código ' + code)));
    server.stdout.on('data', chunk => { if (String(chunk).includes('READY')) ready(); });
  });
  browser = await puppeteer.launch({
    executablePath: process.env.CHROME_PATH || await chromium.executablePath(),
    args: chromium?.args || ['--no-sandbox', '--disable-gpu'], headless: true,
  });
  pinBrowserClock(browser);  // relógio fixo, o mesmo do servidor de demonstração
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.setViewport({width: 1920, height: 1080});
  await page.emulateMediaFeatures([{name: 'prefers-reduced-motion', value: 'reduce'}]);
  await page.goto('http://127.0.0.1:' + port + '/#gantt', {waitUntil: 'networkidle0'});
  await page.type('#login-user', 'admin');
  await page.type('#login-password', 'admin-pass-2026');
  await page.click('.login-submit');
  await page.waitForSelector('.gantt-row-open');

  const grouping = () => page.$eval('[name="ganttMode"]', select => select.value);
  const rows = () => page.$$eval('.gantt-track[data-activity]', tracks => tracks.map(track => [
    track.closest('.gantt-fleet-group').querySelector('.gantt-fleet button').dataset.id,
    track.dataset.activity,
    getComputedStyle(track).backgroundColor,
    track.querySelectorAll('.gantt-bar.p').length,
  ]));
  const text = selector => page.$eval(selector, node => node.textContent.trim());
  const fleets = () => page.$$eval('.gantt-track[data-fleet]', tracks => tracks.map(row => row.dataset.fleet));
  const pageNumber = (number, total) => page.waitForFunction((current, count) =>
    document.querySelector('#tv-list-status')?.textContent === 'Página ' + current + ' de ' + count, {}, number, total);
  const allRowsVisible = async (container, selector) => {
    await page.waitForFunction((parent, rowSelector) => {
      const host = document.querySelector(parent);
      if (!host) return false;
      const bounds = host.getBoundingClientRect();
      const rows = [...host.querySelectorAll(rowSelector)];
      return rows.length && rows.every(row => {
        const rect = row.getBoundingClientRect();
        return rect.height>0 && rect.top>=Math.max(0,bounds.top)-1 && rect.bottom<=Math.min(innerHeight,bounds.bottom)+1;
      });
    }, {timeout: 5000}, container, selector);
  };

  assert.equal(await grouping(), 'fleet');
  const expectedFleets = await fleets();
  assert.equal(expectedFleets.length,10);
  assert.equal(expectedFleets[0],'1956');
  assert.equal((await rows()).length,0);
  await page.select('[name="ganttMode"]', 'task');
  await page.waitForSelector('.gantt-grouped');
  const allGanttRows = await rows();
  assert.equal(new Set(allGanttRows.map(([fleet]) => fleet)).size, 10);
  assert.equal(allGanttRows.length, 60);
  assert.ok(allGanttRows.every(([, , , bars]) => bars === 1), 'Cada faixa deve mostrar uma atividade planejada.');
  assert.equal(allGanttRows[0][0], '1956', 'A frota com etapa concluída e saldo deve vir primeiro.');
  assert.match(await text('.gantt-fleet-group:first-of-type .gantt-fleet, .gantt-fleet'), /Em execução/);
  if (await page.$eval('html', node => node.dataset.theme === 'dark')) { await page.click('.account-menu summary'); await page.click('.account-menu [data-action="theme"]'); }
  await page.waitForFunction(() => document.documentElement.dataset.theme === 'light');
  await page.waitForSelector('.gantt-grouped');
  // As cores são lidas depois de trocar para o tema claro (antes eram lidas no tema escuro e comparadas com as do claro).
  const colors = (await rows()).filter(([fleet])=>fleet==='1956').map(([, , color])=>color);
  assert.deepEqual(colors, ['rgb(255, 255, 255)', 'rgb(237, 240, 242)', 'rgb(255, 255, 255)',
    'rgb(237, 240, 242)', 'rgb(255, 255, 255)', 'rgb(237, 240, 242)']);
  assert.equal(await page.$$eval('.gantt-track', tracks=>tracks.every(track=>{
    const label=track.previousElementSibling.getBoundingClientRect();
    const lane=track.getBoundingClientRect();
    return Math.abs(label.top-lane.top)<1&&Math.abs(label.bottom-lane.bottom)<1;
  })), true, 'Cada faixa deve ficar alinhada ao nome da atividade.');
  const [plan, legend, actual] = await page.evaluate(() =>
    ['.gantt-bar.p', '.gantt-swatch.p', '.gantt-bar.a'].map(selector => {
      const style = getComputedStyle(document.querySelector(selector));
      return [style.backgroundColor, style.backgroundImage];
    }));
  assert.equal(plan[1], 'none');
  assert.deepEqual(plan, legend);
  assert.notEqual(plan[0], actual[0]);
  await page.click('#filters [data-action="clear"]');
  await page.waitForSelector('.gantt-track[data-fleet]');
  assert.equal(await grouping(), 'fleet');
  assert.deepEqual(await fleets(),expectedFleets);
  console.log('OK  Atividades em branco e cinza, barras sólidas e frota em execução priorizada.');

  // ---- Modo TV: telas roláveis (scroll-snap) no lugar das páginas numeradas ----
  const position = () => text('#tv-position');
  const slideTitles = () => page.$$eval('.tv-slide', slides => slides.map(slide => slide.dataset.title));
  // Desde a V11 a posição mostra o título da tela (e "· 1/2" quando ela se divide), não mais "Tela X de N".
  const waitTitle = title => page.waitForFunction(expected =>
    (document.querySelector('#tv-position')?.textContent || '').startsWith(expected), {timeout: 6000}, title);
  // Conteúdo mais alto que a TV é percorrido em partes; por isso vale repetir o comando até chegar na tela pedida.
  // `pause` é tempo real entre os comandos: com o relógio acelerado, a atualização de dados vence a cada salto e o
  // avanço daquele segundo é pulado de propósito; sem folga real a rotação nunca encontra um segundo livre.
  const stepTo = async (title, action, attempts = 16, pause = 350) => {
    for (let attempt = 0; attempt < attempts; attempt++) {
      if ((await position()).startsWith(title)) return;
      await action();
      await new Promise(done => setTimeout(done, pause));
    }
    await waitTitle(title).catch(async () => {
      throw new Error('A TV não chegou a "' + title + '"; está em "' + await position() + '" (' + await page.evaluate(() => location.hash) + ')');
    });
  };
  const jumpDeck = top => page.evaluate(offset => {
    const deck = document.querySelector('.tv-deck');
    deck.style.scrollBehavior = 'auto';
    deck.scrollTop = offset;
  }, top);

  await page.click('[data-action="tv-start"]');
  await page.waitForSelector('.tv-deck .tv-slide');
  assert.equal(await page.$('[data-action="tv-list-next"]'), null, 'Não existe mais paginação por botões.');
  // O Gantt é tela de trabalho e não entra na apresentação; a TV começa pelo início da rotação (Resumo geral).
  assert.equal(await page.evaluate(() => location.hash), '#executive', 'A TV ligada no Gantt começa pelo Resumo geral.');
  assert.equal(await page.$('#gantt-view'), null);

  // Tela menor que o conteúdo (na Curva S): a rolagem anda dentro da tela, sem cortar nada.
  await page.evaluate(() => { location.hash = 'curve'; });
  await page.waitForSelector('.tv-slide[data-title="Atrasos por equipe"] .curve-sector-metric');
  await page.setViewport({width: 1280, height: 540});
  await page.waitForFunction(() => {
    const deck = document.querySelector('.tv-deck');
    // O atributo data-snap saiu: a rolagem dentro da TV é sempre livre quando o conteúdo excede a altura.
    return deck.scrollHeight > deck.clientHeight + 20;
  }, {timeout: 6000});
  // O redimensionamento recompõe o deck logo depois; repete a rolagem até ela valer.
  await page.waitForFunction(() => {
    const deck = document.querySelector('.tv-deck');
    deck.style.scrollBehavior = 'auto';
    deck.scrollTop = 120;
    return deck.scrollTop > 0;
  }, {timeout: 6000, polling: 200});  // conteúdo mais alto que a TV rola dentro dela
  await page.setViewport({width: 1920, height: 1080});
  console.log('OK  Gantt fora da TV: ligar a TV no Gantt abre o início da rotação, e a rolagem livre vale quando o conteúdo excede o monitor.');

  await page.evaluate(() => { location.hash = 'curve'; });
  await page.waitForSelector('.tv-slide[data-title="Atrasos por equipe"] .curve-sector-metric');
  const titles = await slideTitles();
  assert.deepEqual(titles, ['Evolução física', 'Pódio por equipe', 'Pódio por grupo', 'Atrasos por grupo', 'Causas do atraso',
    'Cobrança de prazos', 'Frotas atrasadas', 'Atrasos por equipe', 'Fila por box', 'Equipamentos nos boxes',
    'Esforço de mão de obra', 'Perdas operacionais', 'Impedimentos operacionais']);
  assert.equal(await page.$$eval('[data-tv-jumps] button', dots => dots.length), titles.length);
  const lateFleets = () => page.$$eval('.tv-slide[data-title="Frotas atrasadas"] [data-action="action-overdue"]',
    buttons => buttons.map(button => button.dataset.id));
  const sectorCards = () => page.$$eval('.curve-sector', cards => cards.map(card => ({
    sector: card.dataset.sector,
    metrics: [...card.querySelectorAll('.curve-sector-metric')].map(metric => metric.textContent.replace(/\s+/g, ' ').trim()),
    overdue: card.querySelector('.curve-sector-open')?.textContent.trim() || '',
  })));
  const late = await lateFleets();
  assert.equal(late.length, 10, 'Os dez atrasos ficam na mesma tela.');
  assert.equal(late[0], '1956');
  assert.deepEqual(late.slice().sort(), expectedFleets.slice().sort());
  const allSectors = await sectorCards();
  assert.ok(allSectors.length >= 1, 'As equipes aparecem juntas na mesma tela.');
  assert.ok(await page.$$eval('.curve-sector :is(strong,.curve-sector-head,p,button)', nodes =>
    nodes.every(node => parseFloat(getComputedStyle(node).fontSize) >= 14)));
  for (const card of allSectors.filter(item => !item.overdue))
    assert.match(await text(`.curve-sector[data-sector="${card.sector}"]`), /Sem atividades vencidas/);
  // A TV é somente leitura (só os comandos da própria TV respondem): o cartão da equipe não abre diálogo.
  await page.click('.curve-sector-open');
  await new Promise(done => setTimeout(done, 500));
  assert.equal(await page.$('dialog[open]'), null, 'na TV o cartão não abre diálogo');
  console.log('OK  Curva S na TV: ' + titles.length + ' telas, dez frotas atrasadas e ' + allSectors.length + ' equipes completas, sem cortes.');

  // Navegação manual: setas, pontos e retorno.
  await jumpDeck(0);
  await waitTitle(titles[0]);
  await stepTo(titles[1], () => page.click('[data-action="tv-next"]'));
  assert.equal(await page.evaluate(() => location.hash), '#curve');
  await stepTo(titles[2], () => page.click('[data-action="tv-next"]'));
  await stepTo(titles[1], () => page.click('[data-action="tv-prev"]'));
  await clickTvOption(page, '[data-tv-jumps] button:nth-child(8)');
  await waitTitle(titles[7]);
  await clickTvOption(page, '[data-tv-jumps] button:nth-child(1)');
  await waitTitle(titles[0]);
  console.log('OK  Botões de avançar e voltar e os atalhos levam à tela certa.');

  // Rolagem automática avança uma tela por vez; quem mexe na TV segura o automático.
  await page.evaluate(() => {
    const realNow = Date.now;
    window.tvTestClockOffset = 0;
    Date.now = () => realNow() + window.tvTestClockOffset;
  });
  const skip = seconds => page.evaluate(amount => { window.tvTestClockOffset += amount * 1000; }, seconds);
  // Liga a rolagem automática, qualquer que seja o estado inicial (rodando ou pausada).
  if (/^Pausada/.test(await text('#tv-timer'))) await page.click('[data-action="tv-pause"]');
  await page.waitForFunction(() => /^(Avança|Manual)/.test(document.querySelector('#tv-timer').textContent));
  await skip(31); // os cliques de navegação acima seguraram o automático por 30 s
  await stepTo(titles[1], () => skip(16), 30, 1300);
  await page.mouse.move(800, 500);
  await page.mouse.wheel({deltaY: 40});
  await new Promise(done => setTimeout(done, 1100));
  assert.match(await text('#tv-timer'), /^Avança/, 'Mouse e roda não suspendem a rotação');
  // Telas divididas em várias partes (Cobrança de prazos tem 4) levam um tempo por parte: mais passos de 16 s.
  for (const title of titles.slice(2)) await stepTo(title, () => skip(16), 30, 1300);
  for (let attempt = 0; attempt < 30 && await page.evaluate(() => location.hash) === '#curve'; attempt++) {
    await skip(16);
    await new Promise(done => setTimeout(done, 1300));
  }
  const nextPanel = await page.evaluate(() => location.hash);
  assert.ok(nextPanel !== '#curve' && nextPanel !== '#gantt', 'Depois da última tela a TV passa para o próximo painel (o Gantt não entra): ' + nextPanel);
  await page.click('[data-action="tv-pause"]');
  assert.equal(await text('#tv-timer'), 'Pausada');
  await clickTvOption(page, '[data-action="tv-exit"]');
  await page.evaluate(() => { location.hash = 'curve'; });
  // Fora da TV os setores são linhas; a TV mantém os cartões. Mesmos setores, mesma ordem, mesmas contagens de atividades.
  const rowsOf = () => page.$$eval('.sector-row', rows => rows.map(row => ({sector: row.dataset.sector,
    overdue: row.querySelector('.sector-row-late button')?.textContent.replace(/\s+/g, ' ').trim() || ''})));
  const tvSummary = cards => cards.map(card => ({sector: card.sector, overdue: card.overdue ? card.overdue.replace(/^(\d+) atividades? vencidas?.*$/, '$1') : ''}));
  const rowSummary = rows => rows.map(row => ({sector: row.sector, overdue: row.overdue ? row.overdue.replace(/^(\d+) ativ\. vencidas?.*$/, '$1') : ''}));
  await page.waitForSelector('.sector-row');
  const allRows = await rowsOf();
  assert.deepEqual(rowSummary(allRows), tvSummary(allSectors));

  await page.select('#filters [name="group"]', 'COLHEITA');
  await new Promise(done => setTimeout(done, 1500));
  await page.waitForSelector('.sector-row');
  const filteredRows = rowSummary(await rowsOf());
  assert.ok(filteredRows.length >= 1);
  assert.notDeepEqual(filteredRows, rowSummary(allRows), 'o filtro de grupo muda as equipes na Curva S');
  // Desde a V11 a TV tem filtro próprio: ligar a TV não herda o recorte da tela (tvFilter começa vazio).
  await page.click('[data-action="tv-start"]');
  await page.waitForSelector('.tv-deck .tv-slide');
  await page.evaluate(() => { location.hash = 'curve'; });
  await page.waitForSelector('.tv-slide[data-title="Atrasos por equipe"] .curve-sector-metric');
  const tvAfterFilter = await sectorCards();
  assert.deepEqual(tvSummary(tvAfterFilter), tvSummary(allSectors), 'a TV mostra todas as equipes, sem o filtro da Curva S');
  assert.deepEqual(errors, []);
  console.log('OK  Rotação automática passa pelas telas e depois pelos painéis. Equipes e vencidas por equipe iguais às da Curva S; a TV não herda o filtro da tela.');
} finally {
  await browser?.close();
  server.kill();
}
