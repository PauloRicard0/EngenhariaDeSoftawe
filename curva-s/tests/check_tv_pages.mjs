import {clickTvOption} from './tv_browser_options.mjs';
// Confere os limites de página do modo TV com grades longas, zoom de tela e dados assíncronos.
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
const launchArgs = process.env.CHROME_PATH ? ['--no-sandbox', '--disable-dev-shm-usage', '--enable-unsafe-swiftshader'] : (await load('@sparticuz/chromium')).args;
const port = 32000 + Math.floor(Math.random() * 2000);
const server = spawn('python3', [fileURLToPath(new URL('./qa_queue_server.py', import.meta.url)), String(port), 'tv-extra'],
  {stdio: ['ignore', 'pipe', 'inherit']});
await new Promise((done, fail) => {
  server.once('error', fail);
  server.once('exit', code => fail(new Error('O servidor de teste terminou com código ' + code)));
  server.stdout.on('data', chunk => String(chunk).includes('READY') && done());
});

const browser = await puppeteer.launch({executablePath, args: launchArgs, headless: true});
pinBrowserClock(browser);  // relógio fixo, o mesmo do servidor de demonstração
const base = `http://127.0.0.1:${port}`;
const page = await browser.newPage();
const errors = [];
page.on('pageerror', error => errors.push(error.message));

async function assertCardsWithinPages() {
  const cuts = `() => {
    const deck = document.querySelector('.tv-deck');
    const height = deck.clientHeight;
    return [...deck.querySelectorAll('.tv-slide')].flatMap(slide => {
      const top = slide.getBoundingClientRect().top;
      return [...slide.querySelectorAll('.stage-grid > article, .tv-fleet-cards > article, .cost-kpis > .kpi, .collection-fleet, .curve-sector, .flow-row, .box-queue-row, .group-row')].flatMap(card => {
        if (card.closest('[data-tv-box-column]') || !card.getClientRects().length) return [];
        const rect = card.getBoundingClientRect();
        const start = rect.top - top;
        const end = rect.bottom - top;
        return Math.floor((start + 1) / height) === Math.floor((end - 1) / height)
          ? [] : [{section: slide.dataset.title, start, end, height}];
      });
    });
  }`;
  try {
    await page.waitForFunction(`(${cuts})().length === 0`, {timeout: 5000});
  } catch (error) {
    assert.deepEqual(await page.evaluate(`(${cuts})()`), [], 'Os cartões devem caber por inteiro em suas páginas');
    throw error;
  }
}

async function assertBoxViewport(title, section, cardSelector) {
  await page.waitForFunction(expected => document.querySelector('#tv-position')?.textContent === expected, {}, title);
  for (const [width, height] of [[640, 360], [481, 400]]) {
    await page.setViewport({width, height});
    const viewportStatus = () => page.evaluate((title, section, cardSelector) => {
      const deck = document.querySelector('.tv-deck');
      const column = deck?.querySelector(`[data-tv-box-column="${section}"]`);
      if (!column) return {column: false};
      const slide = column.closest('.tv-slide');
      const viewport = deck.getBoundingClientRect();
      const bounds = column.getBoundingClientRect();
      const heading = column.querySelector('.panel-head').getBoundingClientRect();
      return {
        title: document.querySelector('#tv-position').textContent === title,
        aligned: Math.abs(slide.getBoundingClientRect().top - viewport.top) <= 1,
        oneFrame: slide.offsetHeight === deck.clientHeight,
        noSpacer: !slide.querySelector('.tv-card-spacer'),
        headingVisible: heading.top >= viewport.top,
        noHorizontalScroll: column.scrollWidth <= column.clientWidth + 1,
        fullRowVisible: [...column.querySelectorAll(cardSelector)].some(card => {
          const rect = card.getBoundingClientRect();
          return rect.top >= heading.bottom - 1 && rect.bottom <= bounds.bottom + 1;
        }),
      };
    }, title, section, cardSelector);
    let status = await viewportStatus();
    for (const deadline = Date.now() + 6000; !Object.values(status).every(Boolean) && Date.now() < deadline;) {
      await new Promise(resolve => setTimeout(resolve, 100));
      status = await viewportStatus();
    }
    assert.ok(Object.values(status).every(Boolean), `${title} precisa exibir uma linha completa em ${width} × ${height}: ${JSON.stringify(status)}`);
  }
  await page.setViewport({width: 1280, height: 720});
}

const globalPlaylist = '#layout-tv [data-tv-builder="global"]';
const playlistOrder = () => page.$$eval(`${globalPlaylist} .tv-b-item`, items => items.map(item => item.dataset.tvId));

async function clickPlaylistButton(selector) {
  await page.$eval(selector, button => button.scrollIntoView({block: 'center', behavior: 'instant'}));
  await page.click(selector);
}

async function savePlaylist(order) {
  await page.waitForSelector(globalPlaylist);
  const previous = await playlistOrder();
  for (const id of order.filter(id => !previous.includes(id))) {
    await clickPlaylistButton(`${globalPlaylist} [data-tv-b="add"][data-tv-id="${id}"]`);
  }
  for (const id of previous.filter(id => !order.includes(id))) {
    await clickPlaylistButton(`${globalPlaylist} .tv-b-item[data-tv-id="${id}"] [data-tv-b="remove"]`);
  }
  for (const [index, id] of order.entries()) {
    for (let at = (await playlistOrder()).indexOf(id); at > index; at--) {
      await clickPlaylistButton(`${globalPlaylist} .tv-b-item[data-tv-id="${id}"] [data-tv-b="up"]`);
    }
  }
  assert.deepEqual(await playlistOrder(), order);
  const saved = page.waitForResponse(response => response.url().endsWith('/api/layout') && response.request().method() === 'POST');
  await page.click('[data-action="layout-save"]');
  assert.equal((await saved).status(), 200);
  await page.waitForFunction(async expected => {
    const state = await fetch('/api/state').then(response => response.json());
    return state.layout.tv.playlist.join(',') === expected;
  }, {}, order.join(','));
}

async function seedDatedCost() {
  const result = await page.evaluate(async () => {
    const {xlsx} = await import('/xlsx-writer.js');
    const {today, tasks} = await fetch('/api/state').then(response => response.json());
    const order = tasks.find(task => task.id === 'R100|2').os;
    const body = xlsx([{name: 'Lançamentos', rows: [
      ['Código do equipamento', 'O.S.', 'Total Geral (R$)', 'Data do lançamento', 'ID do lançamento'],
      ['R100', order, 1500, today, 'qa-tv-1'],
    ]}]);
    const headers = {'Content-Type': 'application/octet-stream'};
    const preview = await fetch('/api/cost-preview', {method: 'POST', headers, body});
    const review = await preview.json();
    if (!preview.ok || !review.costs?.review) return review;
    const saved = await fetch('/api/cost-import', {method: 'POST', headers: {...headers, 'X-Cost-Review': review.costs.review}, body});
    if (!saved.ok) return await saved.json();
    return await fetch('/api/costs').then(response => response.json());
  });
  assert.equal(result.cut_totals?.R100?.real, 1500, JSON.stringify(result));
}

async function assertTvCosts(screen) {
  const frame = '.tv-deck > .tv-summary-single[data-tv-page="costs"]';
  await screen.waitForSelector(`${frame} #cost-curve svg`);
  const groups = `${frame} [data-tv-report="costs-groups"]`;
  const equipment = `${frame} [data-tv-report="costs-equipment"]`;
  await screen.waitForSelector(`${groups} [data-tv-report-rows] tr`);
  await screen.waitForSelector(`${equipment} [data-tv-report-rows] tr`);
  assert.match(await screen.$eval(groups, node => node.textContent), /PlanejadoRealizadoDesvio/);
  const ranking = await screen.$eval(equipment, node => node.textContent);
  assert.match(ranking, /R100/);
  assert.match(ranking, /1\.500,00/);
  assert.equal(await screen.$$eval('#costs-root form, [data-tv-report] :is(form,button)', nodes => nodes.length), 0);
}

try {
  await page.setViewport({width: 1280, height: 720});
  await page.emulateMediaFeatures([{name:'prefers-reduced-motion', value:'reduce'}]);
  await page.evaluateOnNewDocument(() => {
    localStorage.setItem('curva-oficina-vista', '3d');
    localStorage.setItem('curva-tema', 'light');
  });
  await page.goto(base);
  await page.waitForSelector('#login-user');
  await page.type('#login-user', 'admin');
  await page.type('#login-password', 'admin-pass-2026');
  await page.click('.login-submit');
  // O administrador abre em Cadastros e a TV começa pelo Resumo geral (V11+): vai à Curva S nos dois casos.
  await page.waitForSelector('#shell');
  await page.evaluate(() => { location.hash = 'curve'; });
  await page.waitForSelector('#chart .chart');
  await page.click('[data-action="tv-start"]');
  await page.waitForSelector('.tv-deck .tv-slide');
  await page.evaluate(() => { location.hash = 'curve'; });
  await page.waitForSelector('.tv-mode #chart .chart');
  await page.waitForSelector('.curve-sectors');
  await page.waitForSelector('.tv-overview .curve-comparison');
  async function assertOverview() {
    await page.waitForFunction(() => {
      const deck = document.querySelector('.tv-deck');
      const overview = document.querySelector('.tv-overview');
      const plot = overview.querySelector('.chart');
      const bounds = deck.getBoundingClientRect();
      const sections = [...overview.querySelectorAll('.kpi, .curve-comparison'), plot];
      const ticks = [...plot.querySelectorAll(".plot-calendar-axis .plot-week-label")];  // rótulos de data do eixo (V10+)
      return ticks.length > 1 && sections.length >= 3 && plot.getBoundingClientRect().height > 190 &&
        ticks.every(tick => tick.getBoundingClientRect().bottom <= bounds.bottom - 3) &&
        sections.every(node => {
          const rect = node.getBoundingClientRect();
          return rect.top >= bounds.top - 1 && rect.bottom <= bounds.bottom - 3 && rect.right <= bounds.right;
        });
    }, {timeout: 6000});
  }
  await assertOverview();
  await page.$eval('.tv-slide[data-title="Frotas atrasadas"] .stage-grid', grid => {
    const sample = grid.querySelector('article');
    for (let i = 0; i < 24; i++) {
      const card = sample.cloneNode(true);
      card.querySelector('h4').textContent = 'Frota adicional ' + (i+1);
      if (i % 3 === 0) card.querySelector('h4').textContent += ' · Equipamento com descrição longa para verificar a quebra de linha e a altura variável dos cartões';
      grid.append(card);
    }
  });
  const fleetSection = 'Frotas atrasadas';
  const jump = title => `[data-action="tv-slide"][data-id="${title}"]`;
  await page.waitForSelector('.tv-slide[data-title="Frotas atrasadas"] .tv-card-spacer');
  for (const [width, height] of [[1280,720],[1345,631],[1366,768],[1920,1080]]) {
    await page.setViewport({width,height});
    await page.waitForFunction(() => {
      const deck = document.querySelector('.tv-deck');
      return deck.style.getPropertyValue('--tv-frame-height') === deck.clientHeight + 'px';
    });
    await clickTvOption(page, jump('Evolução física'));
    await assertOverview();
    await assertCardsWithinPages();
    await clickTvOption(page, jump(fleetSection));
    await page.waitForFunction(() => /Frotas atrasadas · 1\//.test(document.querySelector('#tv-position').textContent));
    const firstTop = await page.$eval('.tv-deck', deck => deck.scrollTop);
    await page.click('[data-action="tv-next"]');
    await page.waitForFunction(() => /Frotas atrasadas · 2\//.test(document.querySelector('#tv-position').textContent));
    const distance = await page.$eval('.tv-deck', (deck, top) => Math.abs(deck.scrollTop - top - deck.clientHeight), firstTop);
    assert.ok(distance <= 2);
    await page.click('[data-action="tv-prev"]');
    await page.waitForFunction(() => /Frotas atrasadas · 1\//.test(document.querySelector('#tv-position').textContent));
  }
  await clickTvOption(page, '[data-action="tv-fullscreen"]');
  await page.waitForSelector('[data-action="tv-fullscreen"][aria-pressed="true"]');
  await assertCardsWithinPages();
  await clickTvOption(page, '[data-action="tv-fullscreen"]');
  await page.waitForSelector('[data-action="tv-fullscreen"][aria-pressed="false"]');
  await page.evaluate(() => {
    const now = Date.now;
    Date.now = () => now() + (window.tvClockOffset || 0);
  });
  await clickTvOption(page, jump(fleetSection));
  await page.waitForFunction(() => /Frotas atrasadas · 1\//.test(document.querySelector('#tv-position').textContent));
  // A TV começa rodando (V11+); liga a rotação só se estiver pausada.
  if (await page.$eval('[data-action="tv-pause"]', node => node.getAttribute('aria-pressed') === 'true')) await page.click('[data-action="tv-pause"]');
  // O clique no ponto conta como interação manual: a rotação espera 30 s e depois mais uma tela (15 s).
  await page.evaluate(() => { window.tvClockOffset = 46000; });
  // O salto de relógio também vence a atualização de dados, que redesenha a tela sem os cartões injetados acima: a
  // rotação pode ir para a parte 2 ou já para a tela seguinte. O que importa é que ela saiu da posição inicial.
  await page.waitForFunction(() => !/^Frotas atrasadas( · 1\/\d+)?$/.test(document.querySelector('#tv-position').textContent.trim()));
  await page.evaluate(() => { window.tvClockOffset = 0; });
  await page.evaluate(() => { location.hash = 'curve'; });
  await page.waitForSelector(jump('Equipamentos nos boxes'));
  await clickTvOption(page, jump('Equipamentos nos boxes'));
  await assertBoxViewport('Equipamentos nos boxes', 'in_boxes', '.stage-card');
  await clickTvOption(page, '[data-action="tv-exit"]');
  // Oficina na TV (V11+): a rotação começa pelo Resumo geral; vai à Oficina e confere o fluxo do box em cartões compactos.
  await page.evaluate(() => { location.hash = 'office'; });
  const movements = '[data-action="office-view"][data-id="movements"]';
  await page.waitForSelector(movements);
  await page.click(movements);
  await page.waitForSelector('.flow-board-grid');
  await page.click('[data-action="tv-start"]');
  await page.waitForSelector('.tv-deck .tv-slide');
  await page.evaluate(() => { location.hash = 'office'; });
  await page.waitForSelector('.tv-slide[data-title="Fluxo do box"] .flow-row .movement-tv-list');
  await assertCardsWithinPages();
  await clickTvOption(page, jump('Fluxo do box'));
  await assertBoxViewport('Fluxo do box', 'flow', '.movement-tv-list > div');
  await clickTvOption(page, '[data-action="tv-exit"]');
  // A sequência da apresentação usa os controles de inclusão, remoção e reordenação do Layout.
  const titleOf = {overview: 'Evolução física', sectors: 'Atrasos por equipe', plant: 'Planta da oficina'};
  const order = Object.keys(titleOf);
  await page.evaluate(() => { location.hash = 'layout'; });
  await savePlaylist(order);
  await page.reload();
  await page.waitForSelector(globalPlaylist);
  assert.deepEqual(await playlistOrder(), order);
  // A TV percorre só as telas escolhidas, na ordem salva; a planta ocupa exatamente um quadro.
  await page.click('[data-action="tv-start"]');
  await page.waitForSelector('.tv-deck .tv-slide');
  const seen = new Set();
  for (let step = 0; step < 6 && seen.size < order.length; step++) {
    for (const title of await page.$$eval('.tv-slide', slides => slides.map(slide => slide.dataset.title))) {
      assert.ok(Object.values(titleOf).includes(title), 'só telas escolhidas: ' + title);
      seen.add(title);
    }
    if (await page.$('.tv-slide[data-title="Planta da oficina"]')) {
      await page.waitForSelector('.tv-plant-slide #office-scene canvas', {visible: true});
      // O quadro se acomoda depois do desenho da planta: espera a altura assentar.
      await page.waitForFunction(() => {
        const deck=document.querySelector('.tv-deck');
        return deck.querySelector('.tv-plant-slide')?.offsetHeight===deck.clientHeight;
      }, {timeout: 6000}).catch(() => { throw new Error('A planta ocupa exatamente um quadro da TV.'); });
    }
    await page.evaluate(() => { const deck=document.querySelector('.tv-deck'); deck.scrollTop=deck.scrollHeight; });
    const before = await page.evaluate(() => location.hash + '|' + [...document.querySelectorAll('.tv-slide')].map(slide => slide.dataset.title).join(','));
    await page.click('[data-action="tv-next"]');
    await page.waitForFunction(previous => location.hash + '|' + [...document.querySelectorAll('.tv-slide')].map(slide => slide.dataset.title).join(',') !== previous, {timeout: 8000}, before).catch(() => {});
  }
  assert.deepEqual([...seen].sort(), Object.values(titleOf).sort(), 'a TV passa pelas três telas escolhidas');
  await clickTvOption(page, '[data-action="tv-exit"]');
  await page.evaluate(() => { location.hash='office'; });
  await page.waitForSelector('[data-action="office-view"][data-id="3d"]');
  await page.click('[data-action="office-view"][data-id="3d"]');
  await page.waitForSelector('#office-scene canvas');
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  const before=await (await page.$('#office-scene')).screenshot();
  await page.click('[data-action="scene-architecture"]');
  await page.waitForSelector('[data-action="scene-architecture"][aria-pressed="false"]');
  await page.waitForSelector('#office-scene canvas');
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  const after=await (await page.$('#office-scene')).screenshot();
  assert.notDeepEqual(before,after);
  await page.click('[data-action="scene-architecture"]');
  await page.waitForSelector('[data-action="scene-architecture"][aria-pressed="true"]');
  await page.waitForSelector('#office-scene canvas');
  await page.evaluate(() => { location.hash = 'layout'; });
  await page.waitForSelector(globalPlaylist);
  for (const id of ['fleets', 'schedule', 'costs']) {
    await page.waitForSelector(`${globalPlaylist} [data-tv-b="add"][data-tv-id="${id}"]`);
  }
  // A linha legada da fixture é de uma O.S. sem vínculo. Importe um lançamento datado na O.S. da etapa.
  await seedDatedCost();
  await savePlaylist(['fleets', 'schedule', 'costs']);
  await page.setViewport({width: 1280, height: 720});
  await page.click('[data-action="tv-start"]');
  await page.waitForSelector('.tv-fleet-cards [data-fleet="R4000"]');
  assert.equal(await page.$$eval('.tv-fleet-cards article button', buttons => buttons.length), 0);
  await assertCardsWithinPages();
  async function nextScreen(screen) {
    await screen.$eval('.tv-deck', async deck => {
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
      deck.scrollTo({top: deck.scrollHeight, behavior: 'instant'});
    });
    await screen.click('[data-action="tv-next"]');
  }
  const weeklyActivity = '.tv-slide[data-title="Quadro semanal de manutenção"] .tv-week-shared[inert] [data-activity="R4000|1"]';
  await nextScreen(page);
  await page.waitForSelector(weeklyActivity);
  await assertCardsWithinPages();
  await nextScreen(page);
  await assertTvCosts(page);
  await assertCardsWithinPages();
  for (const [user, permitted] of [['tv', false], ['tv-custos', true]]) {
    const context = await browser.createBrowserContext();
    try {
      const screen = await context.newPage();
      await screen.setViewport({width: 1280, height: 720});
      await screen.emulateMediaFeatures([{name:'prefers-reduced-motion', value:'reduce'}]);
      screen.on('pageerror', error => errors.push(error.message));
      await screen.goto(base);
      await screen.waitForSelector('#login-user');
      await screen.type('#login-user', user);
      await screen.type('#login-password', user + '-pass-2026');
      await screen.click('.login-submit');
      await screen.waitForSelector('[data-action="tv-start"]');
      assert.equal(await screen.evaluate(async () => (await fetch('/api/costs')).status), permitted ? 200 : 403);
      assert.equal(await screen.evaluate(async () => (await fetch('/api/cost-plan', {
        method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({values: {R100: 2}})
      })).status), 403);
      await screen.click('[data-action="tv-start"]');
      await screen.waitForSelector('.tv-fleet-cards');
      await nextScreen(screen);
      await screen.waitForSelector(weeklyActivity);
      await nextScreen(screen);
      if (permitted) await assertTvCosts(screen);
      else {
        await screen.waitForSelector('.tv-fleet-cards');
        assert.equal(await screen.$('#costs-root'), null);
      }
    } finally {
      await context.close();
    }
  }
  assert.deepEqual(errors, []);
  console.log('OK — gráfico e oito cartões juntos em quatro resoluções, páginas inteiras, ordem persistida, modelo 3D alternável e novas telas com permissões conferidas.');
} finally {
  await browser.close();
  server.kill();
}
