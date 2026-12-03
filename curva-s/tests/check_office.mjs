import assert from 'node:assert/strict';
import {mkdir, readFile} from 'node:fs/promises';
import {createServer} from 'node:http';
import {createRequire} from 'node:module';
import {join, resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';

const moduleRequire = createRequire(process.env.OFFICE_QA_DEPS
  ? join(resolve(process.env.OFFICE_QA_DEPS), 'package.json') : import.meta.url);
const load = async name => (await import(pathToFileURL(moduleRequire.resolve(name)))).default;
const puppeteer = await load('puppeteer-core');
// Com CHROME_PATH apontando para um Chrome instalado, o pacote @sparticuz/chromium não é necessário (como nos demais).
const chromium = process.env.CHROME_PATH ? null : await load('@sparticuz/chromium');
const option = name => {
  const index = process.argv.indexOf(name);
  if (index === -1) return '';
  assert(process.argv[index + 1] && !process.argv[index + 1].startsWith('--'), `Informe o caminho para ${name}.`);
  return resolve(process.argv[index + 1]);
};
const reference = option('--reference');
const captures = option('--captures');
const cpuRate = Number(process.env.OFFICE_QA_CPU_RATE || 1);
assert(Number.isFinite(cpuRate) && cpuRate >= 1, 'OFFICE_QA_CPU_RATE precisa ser ao menos 1.');
const staticDir = reference || fileURLToPath(new URL('../static/', import.meta.url));
const layout = JSON.parse(await readFile(new URL('../oficina-planta.json', import.meta.url), 'utf8'));
if (captures) await mkdir(captures, {recursive: true});

const crew = [
  ['900001 - CARLOS SOUZA', '900002 - ANA LIMA'],
  ['900003 - RENATA DIAS', '900004 - JOÃO COSTA'],
  ['900005 - BIANCA REIS']
];
const boxes = [
  ['LUBRIFICAÇÃO', 'lubrificacao-fundo', 'QA-101', 'Motobomba', crew[2]],
  ['REBOQUE', 'reboque-fundo', 'QA-109', 'Reboque canavieiro', crew[1]],
  ['ELÉTRICA', 'eletrica', 'QA-117', 'Trator', []],
  ['VEÍCULOS LEVES', 'veiculos-leves', 'QA-201', 'Trator', crew[2]],
  ['CAMINHÕES', 'caminhoes', 'QA-207', 'Caminhão basculante', crew[0]],
  ['MÁQUINAS AGRÍCOLAS 1', 'maquinas-agricolas-1', 'QA-213', 'Pá carregadeira', crew[1]],
  ['MÁQUINAS AGRÍCOLAS 2', 'maquinas-agricolas-2', 'QA-222', 'Trator', []],
  ['CARRETEL IRRIGADOR', 'carretel-irrigador', 'QA-231', 'Carretel', crew[1]],
  ['MOTOBOMBA', 'motobomba', 'QA-242', 'Motobomba', [], false],
  ['COLHEDORA', 'colhedora-fundo', 'QA-308', 'Colhedora de cana', crew[1]],
  ['TRANSBORDO', 'transbordo', 'QA-315', 'Transbordo', crew[2]],
  ['CALDEIRARIA', 'caldeiraria-frente', 'QA-320', 'Caminhão', crew[2]]
].map(([box, position, fleet, equipment, technicians, running = true]) => ({
  id: box, name: box, positionIds: [position], state: 'ocupado',
  rows: [{box, fleet, equipment, class: equipment, technicians,
    status: running ? 'Em andamento' : 'Não iniciada',
    actual_start: running ? '2020-11-19T08:00' : ''}]
}));

const html = `<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Oficina 3D | Verificação</title><link rel="icon" href="data:,"><link rel="stylesheet" href="/style.css">
  <style>main{max-width:1820px}.office-shell .office-layout{grid-template-columns:minmax(0,1fr)}
  .office-shell .office{height:min(66vh,740px)}
  .tv-mode .office-shell .office{height:min(70vh,760px)}
  .fixture-caption{color:var(--muted);font-size:1rem}.fixture-top{font-size:1rem}</style></head>
  <body><header class="top"><strong class="fixture-top">PCM - Planejamento e Controle da Manutenção</strong>
  <span class="fixture-caption">Reforma Safra 26/27 · Dados fictícios</span></header>
  <main><div class="page-head"><div class="head-copy"><h1>Oficina 3D</h1>
  <p>Ocupação atual dos boxes</p></div></div>
  <section class="office-shell"><div class="office-layout"><div class="panel"><div class="office-map-heading">
  <strong>Mapa 3D da oficina</strong><span>Planta esquemática · sem escala</span></div>
  <div class="office-scene-scroll" tabindex="0" aria-label="Mapa interativo da oficina">
  <div id="office-scene" class="office"></div></div></div></div></section></main>
  <script type="module" src="/fixture.js"></script></body></html>`;
const fixture = `import {makeOffice} from '/office.js';
  import {Raycaster,Vector3} from '/three.js';
  const params = new URLSearchParams(location.search);
  const dark = params.has('dark');
  if (dark) document.documentElement.dataset.theme = 'dark';
  if (params.has('tv')) document.body.classList.add('tv-mode');
  const boxes = ${JSON.stringify(boxes)}, layout = ${JSON.stringify(layout)};
  const host = document.querySelector('#office-scene');
  const view = params.has('area') ? ${reference
    ? JSON.stringify({box: 'CAMINHÕES', zoom: 2.4}) : JSON.stringify({block: 'B'})} : undefined;
  const selected = [], rays = [];
  const intersect = Raycaster.prototype.intersectObjects, setRay = Raycaster.prototype.setFromCamera;
  let currentCamera, hitTargets;
  Raycaster.prototype.setFromCamera = function(point, camera) {
    currentCamera=camera;
    return setRay.call(this, point, camera);
  };
  Raycaster.prototype.intersectObjects = function(objects, ...args) {
    hitTargets=objects;
    const results = intersect.call(this, objects, ...args);
    const hit = results[0]?.object;
    rays.push({boxPick: objects.some(part => !part.userData.pick[1]), time: document.timeline.currentTime,
      fleet: hit?.userData.pick[1], technician: hit?.parent.children.some(part => part.geometry?.type === 'SphereGeometry')});
    return results;
  };
  const map = makeOffice(host, boxes, layout, (box, fleet, open = false) => {
    selected.push([box, fleet, open]);
    map.setSelection(box, fleet);
  }, dark ? 'dark' : 'light', view);
  for (const [index, plate] of [...host.querySelectorAll('[data-fleet-progress]')].entries()) {
    plate.textContent = (index * 13 % 100) + '%';
  }
  map.setProgress?.(new Map([['QA-213', {deviation_pp: -17.6}]]));
  function targetPoints(fleet, technician) {
    const {left,top,width,height}=host.querySelector('canvas').getBoundingClientRect();
    return hitTargets.filter(part=>part.userData.pick[1]===fleet&&(technician
      ? part.geometry.type==='SphereGeometry'
      : !part.parent.children.some(piece=>piece.geometry?.type==='SphereGeometry'))).map(part=>{
      const point=part.getWorldPosition(new Vector3()).project(currentCamera);
      return {x:left+(point.x+1)*width/2,y:top+(1-point.y)*height/2};
    });
  }
  window.officeTest = {map, selected, rays, targetPoints};`;
// office-shapes.js nasceu na V6.6.3; uma pasta --reference mais antiga não o tem.
const files = ['office.js', 'office-shapes.js', 'fonts.js', 'style.css', 'three.js'];
const assets = new Map((await Promise.all(files.map(async name => {
  const body = await readFile(join(staticDir, name)).catch(error => {
    if (name === 'office-shapes.js' && error.code === 'ENOENT') return null;
    throw error;
  });
  return body && [`/${name}`, [name.endsWith('.css') ? 'text/css' : 'text/javascript', body]];
}))).filter(Boolean));
assets.set('/', ['text/html', html]);
assets.set('/fixture.js', ['text/javascript', fixture]);
const server = createServer((request, response) => {
  const resource = assets.get(new URL(request.url, 'http://127.0.0.1').pathname);
  if (!resource) return response.writeHead(404).end();
  response.writeHead(200, {'Content-Type': `${resource[0]}; charset=utf-8`}).end(resource[1]);
});
await new Promise((ok, fail) => server.once('error', fail).listen(0, '127.0.0.1', ok));
const url = `http://127.0.0.1:${server.address().port}/`;

function instrument({disableWebGL}) {
  const original = HTMLCanvasElement.prototype.getContext;
  const probe = window.officeDrawProbe = {calls: 0, frames: 0, frameTimes: [], labelTextures: 0, anisotropy: 0,
    webgl: false, holdGrace: false, graceTimer: 0};
  const drawn = () => {
    probe.frames++;
    probe.frameTimes.push(performance.now());
    probe.view=window.officeTest?.map.getView();
  };
  const nativeSetTimeout = window.setTimeout.bind(window), nativeClearTimeout = window.clearTimeout.bind(window);
  window.setTimeout = (callback, ms, ...args) => {
    if (!probe.holdGrace || ms !== 150) return nativeSetTimeout(callback, ms, ...args);
    probe.graceTimer = nativeSetTimeout(callback, 30000, ...args);
    return probe.graceTimer;
  };
  window.clearTimeout = token => {
    if (token === probe.graceTimer) probe.graceTimer = 0;
    nativeClearTimeout(token);
  };
  const probed = new WeakSet();
  HTMLCanvasElement.prototype.getContext = function(type, ...args) {
    if (disableWebGL && type.startsWith('webgl')) return null;
    const result = original.call(this, type, ...args);
    if (type === '2d' && result && disableWebGL && !probed.has(result)) {
      probed.add(result);
      const fill = result.fillRect.bind(result);
      result.fillRect = (...bounds) => {drawn(); return fill(...bounds);};
    }
    if (type !== 'webgl2' || !result || probed.has(result)) return result;
    probed.add(result);
    probe.webgl = true;
    for (const name of ['clear', 'drawElements', 'drawArrays', 'drawElementsInstanced', 'drawArraysInstanced', 'texImage2D', 'texStorage2D', 'texParameterf']) {
      const originalCall = result[name].bind(result);
      result[name] = (...params) => {
        if (name === 'clear') {probe.calls = 0; drawn();}
        if (name.startsWith('draw')) probe.calls++;
        if (name === 'texParameterf' && params[1] === 0x84fe) probe.anisotropy = Math.max(probe.anisotropy, params[2]);
        if (name.startsWith('tex') && params.includes(1024) && params.includes(416)) probe.labelTextures++;
        return originalCall(...params);
      };
    }
    return result;
  };
}

const fleet = 'QA-207';
const plate = id => `.office-fleet-plate:has([data-fleet-progress="${id}"])`;
const errors = [];
let browser;
try {
  browser = await puppeteer.launch({
    executablePath: chromium ? await chromium.executablePath() : process.env.CHROME_PATH,
    args: chromium ? chromium.args : ['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
    headless: 'shell', defaultViewport: {width: 1920, height: 1080, deviceScaleFactor: 2}
  });
  async function open(query = '', disableWebGL = false) {
    if (browserPage) await browserPage.close();
    const page = browserPage = await browser.newPage();
    if (cpuRate > 1) await page.emulateCPUThrottling(cpuRate);
    page.on('pageerror', error => errors.push(error.message));
    page.on('console', message => {if (message.type() === 'error') errors.push(message.text());});
    await page.evaluateOnNewDocument(instrument, {disableWebGL});
    await page.goto(url + query, {waitUntil: 'networkidle0'});
    await page.waitForFunction(() => !!window.officeTest && window.officeDrawProbe.frames > 0 &&
      [...document.querySelectorAll('.office-fleet-plate')].some(node => node.style.left && !node.hidden));
    return page;
  }
  let browserPage;
  async function afterDraw(page, change) {
    const baseline = await page.evaluate(() => window.officeDrawProbe.frames);
    await change();
    const expected = await page.evaluate(() => window.officeTest.map.getView());
    await page.waitForFunction(({baseline,expected}) => window.officeDrawProbe.frames > baseline &&
      JSON.stringify(window.officeDrawProbe.view) === JSON.stringify(expected), {}, {baseline,expected});
  }
  async function settleNames(page, count, minimum = false) {
    await page.waitForFunction(({count,minimum}) => {
      const visible = [...document.querySelectorAll('.office-tech-name')].filter(node => getComputedStyle(node).visibility === 'visible').length;
      return minimum ? visible >= count : visible === count;
    }, {}, {count,minimum});
  }
  const settlePlate = (page, id, opacity) => page.waitForFunction(({selector,opacity}) =>
    Number(getComputedStyle(document.querySelector(selector)).opacity) === opacity, {}, {selector:plate(id),opacity});
  async function moveForRay(page, point) {
    const before = await page.evaluate(() => window.officeTest.rays.length);
    await page.mouse.move(point.x, point.y);
    await page.waitForFunction(index => window.officeTest.rays.length > index, {}, before);
    return page.evaluate(() => window.officeTest.rays.at(-1));
  }
  const shot = (page, name) => captures && page.screenshot({path: join(captures, `${name}.png`)});
  const bounds = (page, selector) => page.$eval(selector, el => {
    const b = el.getBoundingClientRect();
    return {x: b.left + b.width / 2, y: b.top + b.height / 2, bottom: b.bottom};
  });
  function readScene() {
    const visible = node => {
      const css = getComputedStyle(node);
      return !node.hidden && css.visibility === 'visible' && css.display !== 'none' && Number(css.opacity) > .95;
    };
    const plates = [...document.querySelectorAll('.office-fleet-plate')];
    const names = [...document.querySelectorAll('.office-tech-name')].filter(visible);
    return {
      visible: plates.filter(visible).map(node => node.querySelector('[data-fleet-progress]').dataset.fleetProgress),
      names: names.map(node => ({short: node.textContent, full: node.title})),
      stats: window.officeTest.map.stats?.() || window.officeDrawProbe
    };
  }
  const state = page => page.evaluate(readScene);
  const plateCrew = page => page.$eval(`${plate(fleet)} .office-plate-technicians`,
    node => ({short: node.textContent, full: node.title, hidden: node.hidden}));
  async function hoverCheck(page) {
    const home = await bounds(page, plate(fleet));
    let machine;
    const origin = await page.$eval('#office-scene canvas', element => {
      const box=element.getBoundingClientRect();
      return {x:box.left+8,y:box.top+8};
    });
    await moveForRay(page,origin);
    const model = await page.evaluate(id=>window.officeTest.targetPoints(id,false),fleet);
    for (const point of model) {
      if (!await page.evaluate(({x,y}) => document.elementFromPoint(x,y)?.tagName === 'CANVAS', point)) continue;
      const hit = await moveForRay(page,point);
      if (hit.fleet === fleet && !hit.technician) {machine=point;break;}
    }
    assert(machine, 'A frota em foco deve ser detectada no modelo, com o ponteiro no canvas.');
    await settlePlate(page,fleet,1);
    // Desde a V11 os nomes dos técnicos ficam só na placa da frota ("nomes somente na placa"): nada solto na cena.
    await settleNames(page,0);
    const hovered = await state(page);
    const crewOnPlate = await plateCrew(page);
    assert.deepEqual(crewOnPlate.short.split(' · ').sort(), ['Ana L.', 'Carlos S.']);
    assert(crewOnPlate.full.split(' · ').includes(crew[0][0]));
    assert(hovered.visible.includes(fleet));
    assert.equal(await page.$eval(`${plate(fleet)} .office-plate-technicians`, node=>node.hidden),false);
    assert.match(await page.$eval(`${plate(fleet)} .office-plate-technicians`,node=>node.textContent), /Carlos S\./);
    assert(await page.$eval('canvas', el => getComputedStyle(el).cursor === 'pointer'));
    assert(await page.evaluate(({x,y}) => !!document.elementFromPoint(x,y)?.closest('.office-fleet-plate'), home));

    // A sample outside the model starts the grace period. Entering the plate cancels it.
    // Hold the 150 ms timer during this sample so DevTools latency cannot expire it between moves.
    await page.evaluate(() => {window.officeDrawProbe.holdGrace = true;});
    await page.mouse.move(1, 1);
    await page.waitForFunction(() => window.officeDrawProbe.graceTimer !== 0);
    assert((await state(page)).visible.includes(fleet), 'O intervalo entre máquina e placa não apaga a placa.');
    await page.mouse.move(home.x, home.y);
    await page.waitForFunction(() => window.officeDrawProbe.graceTimer === 0);
    assert.deepEqual((await state(page)).names, hovered.names);
    await page.evaluate(() => {window.officeDrawProbe.holdGrace = false;});
    await moveForRay(page,machine);
    return machine;
  }

  const overview = await open();
  const overviewState = await state(overview);
  console.log('Visão geral:', overviewState.stats);
  assert(await overview.evaluate(() => window.officeDrawProbe.webgl), 'O ensaio principal deve usar WebGL 2.');
  if (reference) {
    await shot(overview, '01-antes-visao-geral');
    const detail = await open('?area');
    console.log('Vista ampliada de referência:', (await state(detail)).stats);
    await shot(detail, '02-antes-bloco-em-foco');
    const tv = await open('?area&tv');
    assert(await tv.$eval('canvas', node => node.width >= 1920), 'A planta de referência da TV deve estar visível.');
    await shot(tv, '03-antes-modo-tv');
    await shot(await open('?dark'), '04-antes-tema-escuro');
  } else {
    assert.equal(overviewState.names.length, 0);
    assert.equal(overviewState.visible.length, boxes.length);
    // V12.1.1: peças de cada veículo e técnico mescladas por material (535 → 255). O limite trava o ganho.
    assert(overviewState.stats.drawCalls < 320, 'O cenário de referência deve ficar abaixo de 320 chamadas de desenho.');
    assert(await overview.evaluate(() => {
      const probe = window.officeDrawProbe;
      const canvas = document.querySelector('#office-scene canvas');
      return probe.labelTextures > 0 && probe.anisotropy >= 1 && canvas.width >= 2 * (canvas.clientWidth - 1);
    }), 'A textura 1024×416, a anisotropia e a densidade 2× devem chegar ao renderer.');
    assert.equal(await overview.$eval(`${plate(fleet)} .office-tech-count`, node => node.textContent), '2');
    assert.equal(await overview.$eval(`${plate('QA-222')} .office-tech-count`, node => node.textContent), 'sem técnico');
    const idlePlate = plate('QA-242'), overduePlate = plate('QA-213');
    assert.equal(await overview.$eval(idlePlate+' .office-tech-count', node => node.textContent), '0');
    assert.equal(await overview.$eval(overduePlate, node => node.getAttribute('aria-description')),
      'Avanço abaixo do planejamento aprovado');
    await shot(overview, '01-depois-visao-geral');
    await afterDraw(overview,()=>overview.evaluate(() => window.officeTest.map.setProgress(new Map(), new Set(['QA-242']))));
    assert.equal(await overview.$eval(idlePlate+' .office-tech-count', node => node.textContent), 'sem técnico');
    assert.equal(await overview.$eval(overduePlate, node => node.getAttribute('aria-description')), null);
    await afterDraw(overview,()=>overview.evaluate(() => window.officeTest.map.setProgress(new Map([['QA-213', {deviation_pp: -17.6}]]),
      new Set(['QA-101', 'QA-109', 'QA-117', 'QA-201', 'QA-207', 'QA-213', 'QA-222', 'QA-231']))));

    await overview.focus('.office-scene-scroll');
    await overview.keyboard.press('2');
    await overview.waitForFunction(() => document.querySelector('.office-map-status').textContent === 'Bloco B em foco, 6 equipamentos');
    assert.equal((await state(overview)).names.length, 0);
    assert.equal(await overview.$eval('[data-office-block="B"]', node => node.getAttribute('aria-pressed')), 'true');
    for (const [key, block] of [['1', 'A'], ['3', 'C'], ['0', '']]) {
      await overview.keyboard.press(key);
      assert.equal(await overview.evaluate(() => window.officeTest.map.getView().block), block);
    }
    // 12.6.x: botões de bloco/câmera ficam ocultos (tela mais limpa); o atalho de teclado continua.
    await afterDraw(overview,()=>overview.keyboard.press('2'));
    const blockState = await state(overview);
    console.log('Bloco B:', blockState.stats);
    assert(blockState.visible.includes(fleet));
    const machine = await hoverCheck(overview);
    assert.deepEqual((await state(overview)).visible, blockState.visible);
    await shot(overview, '02-depois-bloco-em-foco');
    const technicianCentres = await overview.evaluate(id => window.officeTest.targetPoints(id,true), fleet);
    await overview.mouse.move(1, 1);
    await settleNames(overview,0);
    await settlePlate(overview,fleet,1);
    let technicianHit = false;
    for (const point of technicianCentres) {
      if (!await overview.evaluate(({x,y}) => document.elementFromPoint(x,y)?.tagName === 'CANVAS', point)) continue;
      const hit=await moveForRay(overview,point);
      technicianHit=hit.fleet===fleet&&hit.technician&&!hit.boxPick;
      if (technicianHit) break;
    }
    assert(technicianHit, 'Os bonecos da frota também devem receber hover no canvas.');
    await settlePlate(overview,fleet,1);
    assert.equal((await plateCrew(overview)).hidden, false, 'O hover no boneco mostra a placa com os técnicos.');
    await overview.mouse.move(1, 1);
    await settleNames(overview,0);
    await settlePlate(overview,fleet,1);
    assert.deepEqual((await state(overview)).visible, blockState.visible);
    assert.equal((await state(overview)).names.length, 0);

    await moveForRay(overview,machine);
    await overview.mouse.down();
    const rayCount = await overview.evaluate(() => window.officeTest.rays.length);
    await afterDraw(overview,()=>overview.mouse.move(machine.x + 70, machine.y + 20, {steps: 4}));
    assert.equal(await overview.evaluate(() => window.officeTest.rays.length), rayCount, 'Arrastar ignora o raycast de hover.');
    assert.equal((await state(overview)).names.length, 0);
    assert(await overview.evaluate(() => window.officeTest.map.isInteracting()));
    await overview.mouse.up();
    await overview.mouse.move(1, 1);
    await afterDraw(overview,()=>overview.evaluate(() => {
      window.officeTest.map.move('reset');
      window.officeTest.map.move('block', 'B');
    }));
    const hoverRays = await overview.evaluate(() => window.officeTest.rays);
    assert(!hoverRays.some(hit => hit.boxPick), 'O raycast de hover deve consultar somente malhas de frotas.');
    assert.equal(new Set(hoverRays.map(hit => hit.time)).size, hoverRays.length, 'Até um raycast por quadro.');
    await overview.mouse.click(machine.x, machine.y);
    await overview.waitForFunction(() => window.officeTest.selected.at(-1)?.[1] === 'QA-207');
    assert.deepEqual(await overview.evaluate(() => window.officeTest.selected.at(-1)), ['CAMINHÕES', fleet, false]);
    await overview.mouse.click(machine.x, machine.y, {count: 2});
    await overview.waitForFunction(() => window.officeTest.selected.at(-1)?.[2] === true);
    const blank = await overview.$eval('#office-scene canvas', el => {
      const {left, top} = el.getBoundingClientRect();
      return {x:left+8,y:top+8};
    });
    await overview.mouse.click(blank.x, blank.y);
    await overview.waitForFunction(() => window.officeTest.selected.at(-1)?.[0] === '');
    await overview.mouse.move(1, 1);
    await settleNames(overview,0);
    await settlePlate(overview,fleet,1);

    await overview.focus('.office-scene-scroll');
    for (let count = 0; count < boxes.length; count++) {
      await overview.keyboard.press('Tab');
      if (await overview.evaluate(id => document.activeElement.querySelector('[data-fleet-progress]')?.dataset.fleetProgress === id, fleet)) break;
    }
    await settleNames(overview,0);
    assert.equal((await plateCrew(overview)).hidden, false);
    assert((await state(overview)).visible.includes(fleet), 'O foco do teclado mantém a placa visível.');
    await overview.keyboard.press('Enter');
    assert.deepEqual(await overview.evaluate(() => window.officeTest.selected.at(-1)), ['CAMINHÕES', fleet, false]);
    assert(await overview.$eval(plate(fleet), node => node.classList.contains('chosen')));
    await overview.focus('.office-scene-scroll');
    await settleNames(overview,0);
    assert.equal((await plateCrew(overview)).hidden, false, 'A seleção mantém os técnicos na placa.');
    await overview.evaluate(() => window.officeTest.map.setSelection('', ''));
    // "Nomes fixos" foi aposentado: os nomes ficam sempre na placa da frota.
    assert(await overview.$eval('.office-names-toggle', node => node.disabled));
    assert.equal((await state(overview)).names.length, 0);
    await overview.emulateMediaFeatures([{name: 'prefers-reduced-motion', value: 'reduce'}]);
    assert.equal(await overview.$eval(plate(fleet), node => getComputedStyle(node).transitionDuration), '0s');

    const tv = await open('?tv&area');
    await afterDraw(tv,()=>tv.evaluate(() => window.officeTest.map.setSelection('CAMINHÕES', 'QA-207')));
    assert.deepEqual(await tv.evaluate(() => {
      const title = document.querySelector('.office-tv-view');
      const font = selector => parseFloat(getComputedStyle(document.querySelector(selector)).fontSize);
      return {title: title.textContent, displayed: !!title.offsetWidth,
        sizes: font('.office-fleet-plate') >= 17.6 && font('.office-tech-name') >= 17.6 &&
          font('.office-tech-count') >= 14 && font('.office-tv-view') >= 14};
    }), {title: 'Bloco B', displayed: true, sizes: true});
    assert.equal((await state(tv)).names.length, 0);
    assert((await state(tv)).visible.includes(fleet));
    await afterDraw(tv,()=>tv.evaluate(() => window.officeTest.map.setSelection('', '')));
    await shot(tv, '03-depois-modo-tv');
    const tvRate = [];
    await tv.evaluate(() => {
      function request() {
        window.officeTest.map.redraw();
        window.officeTest.drawRequest = requestAnimationFrame(request);
      }
      request();
    });
    const initial = await tv.evaluate(() => window.officeDrawProbe.frames);
    await tv.waitForFunction(start => window.officeDrawProbe.frames >= start + 6, {}, initial);
    tvRate.push(...await tv.evaluate(start => {
      cancelAnimationFrame(window.officeTest.drawRequest);
      return window.officeDrawProbe.frameTimes.slice(start,start+6);
    }, initial));
    assert(tvRate.slice(1).every((time,i)=>time-tvRate[i]>=48),
      'A cena da TV redesenha sob demanda em até 20 quadros por segundo.');

    const dark = await open('?dark');
    assert.equal((await state(dark)).names.length, 0);
    await shot(dark, '04-depois-tema-escuro');

    const fallback = await open('?area', true);
    assert.equal((await state(fallback)).stats.backend, 'canvas2d');
    assert.equal((await state(fallback)).names.length, 0);
    await hoverCheck(fallback);
    assert.equal(await fallback.$eval(plate(fleet), node => getComputedStyle(node).transitionDuration), '0s');
    const touch = await bounds(fallback, plate(fleet));
    await fallback.touchscreen.tap(touch.x, touch.y);
    await fallback.waitForFunction(() => window.officeTest.selected.at(-1)?.[1] === 'QA-207');
    await settlePlate(fallback,fleet,1);
    assert.deepEqual(await fallback.evaluate(() => window.officeTest.selected.at(-1)), ['CAMINHÕES', fleet, false]);
    assert((await state(fallback)).visible.includes(fleet));
    console.log('Hover, clique, arraste, Tab, toque, selos, piso 2×, TV, atalhos, giroflex e Canvas 2D passaram.');
  }
  assert.deepEqual(errors, [], 'O Chromium não deve registrar erros de JavaScript ou console.');
} finally {
  await browser?.close();
  await new Promise(done => server.close(done));
}
