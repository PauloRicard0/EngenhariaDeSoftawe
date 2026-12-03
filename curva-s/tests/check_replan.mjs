// Verifica os painéis consolidados, a semana de destino e a exclusão autorizada em um banco fictício.
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {createRequire} from 'node:module';
import {join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {pinBrowserClock} from './browser_clock.mjs';

const use = createRequire(process.env.OFFICE_QA_DEPS
  ? join(resolve(process.env.OFFICE_QA_DEPS), 'package.json') : import.meta.url);
const puppeteer = use('puppeteer-core');
const chromium = process.env.CHROME_PATH ? null : use('@sparticuz/chromium').default;
const port = 18000 + Math.floor(Math.random()*2000);
const origin = 'http://127.0.0.1:' + port + '/';
const server = spawn('python3',[fileURLToPath(new URL('./qa_replan_server.py',import.meta.url)),String(port),'dashboard'],
  {stdio: ['ignore','pipe','inherit']});
let browser;
let step = 0;
const ok = message => console.log('OK  ' + (++step) + '. ' + message);
const api = (page, route, body) => page.evaluate(async (route,body)=>{
  const response=await fetch('/api/'+route,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  return {status:response.status, data:await response.json()};
},route,body);
const state = async page => (await api(page,'state')).data;
const text = (page,selector) => page.$eval(selector, node=>node.innerText.replace(/\s+/g,' ').trim());
const names = (page,selector) => page.$$eval(selector,nodes=>nodes.map(node=>node.name));
async function indicators(page) {
  // A Curva S espera o gráfico por conta própria; Ações e pendências não tem o gráfico de evolução física.
  await page.waitForSelector('.sector-row');
  return page.evaluate(() => {
    const comparison=document.querySelector('.curve-comparisons').cloneNode(true);
    comparison.querySelector('.curve-completed-popover')?.remove();
    return {
      comparison:comparison.textContent,
      // As linhas ficam num painel recolhível; textContent lê os dados mesmo com o painel fechado.
      sectors:[...document.querySelectorAll('.sector-row')].map(row=>row.textContent.replace(/\s+/g,' ').trim()),
      boxes:[...document.querySelectorAll('.overview-box-table [data-fleet-progress]')].map(node=>node.dataset.fleetProgress),
    };
  });
}
const card = fleet => '#planning-sequence [data-sequence-fleet="'+fleet+'"]';
async function moveWeek(page, fleet, week) {
  const target = '#planning-sequence [data-sequence-week="'+week+'"]';
  await page.$eval(card(fleet),node=>node.scrollIntoView({block:'center',inline:'nearest'}));
  const start = await page.$eval(card(fleet)+' .sequence-grip', node=>{
    const rect=node.getBoundingClientRect();
    return {x:rect.x+rect.width/2,y:rect.y+rect.height/2};
  });
  const finish = await page.$eval(target+' header', node=>{
    const rect=node.getBoundingClientRect();
    return {x:rect.x+rect.width/2,y:rect.y+rect.height/2};
  });
  await page.mouse.move(start.x,start.y);
  await page.mouse.down();
  await page.mouse.move(finish.x,finish.y,{steps:20});
  await page.waitForSelector(target+'[data-sequence-target="ready"]',{timeout:5000});
  await page.mouse.up();
  await page.waitForSelector(target+' '+card(fleet).split(' ')[1]);
}

try {
  await new Promise((ready,fail)=>{
    server.once('error',fail);
    server.once('exit',code=>fail(new Error('Servidor de teste terminou com código '+code)));
    server.stdout.on('data',chunk=>String(chunk).includes('READY')&&ready());
  });
  browser=await puppeteer.launch({executablePath:process.env.CHROME_PATH||await chromium.executablePath(),
    args:chromium?.args||['--no-sandbox','--disable-gpu'],headless:true});
  pinBrowserClock(browser);  // relógio fixo, o mesmo do servidor de demonstração
  const errors=[];
  async function open(user,url,isolated=false) {
    const context=isolated?await browser.createBrowserContext():browser.defaultBrowserContext();
    const page=await context.newPage();
    page.on('pageerror',error=>errors.push(error.message));
    page.on('console',msg=>{if(msg.type()==='error'&&!/Failed to load resource/.test(msg.text()))errors.push(msg.text());});
    await page.setViewport({width:1600,height:1050});
    await page.emulateMediaFeatures([{name:'prefers-reduced-motion',value:'reduce'}]);
    await page.goto(origin+url,{waitUntil:'networkidle0'});
    await page.type('#login-user',user);
    await page.type('#login-password',user+'-pass-2026');
    await page.click('.login-submit');
    await page.waitForSelector('#shell');
    return page;
  }
  const page=await open('admin','#overview');
  const original=await state(page);
  assert.equal(await page.evaluate(()=>location.hash),'#curve');
  await page.waitForSelector('#chart .physical-chart');
  assert.deepEqual(await names(page,'#filters [name]'),['group','class','search','curveMode']);
  assert.deepEqual(await page.$$eval('.pagebar a',links=>links.map(node=>node.innerText.trim())),['Resumo Geral','Curva S','Painel de custos','Confiabilidade','Custos e materiais']);
  // Frotas e Atividades; o avanço físico fica no gráfico (o cartão #curve-physical-total saiu da Curva S).
  assert.deepEqual(await page.$$eval('.curve-comparison h3',nodes=>nodes.map(node=>node.textContent.trim())),['Frotas','Atividades']);
  assert.equal((await page.$$('.curve-dashboard .delayed-fleets')).length,0,'a tabela de frotas atrasadas saiu: a lista é a de Ações');
  assert.equal((await page.$$('.kpis-5 .kpi-link')).length,5);
  const trigger='.curve-completed-trigger';
  await page.hover(trigger);
  await page.waitForSelector('#curve-completed-fleets:not([hidden]) [data-id="1974"]');
  await page.mouse.move(2,2);
  await page.waitForSelector('#curve-completed-fleets[hidden]');
  await page.click(trigger);
  await page.mouse.move(2,2);
  assert.equal(await page.$eval(trigger,button=>button.getAttribute('aria-expanded')),'true');
  await page.keyboard.press('Escape');
  await page.waitForSelector('#curve-completed-fleets[hidden]');
  await page.waitForSelector('.sector-row');
  assert.ok(await page.$$eval('.sector-row',rows=>rows.every(row=>row.querySelectorAll('.tally-bar').length===1)));
  const physical=(await api(page,'physical',{cut:original.today,ids:original.tasks.map(row=>row.id),
    by_sector:true,snapshot:original.snapshot})).data;
  const total=items=>Object.values(items).reduce((sum,x)=>sum+x,0);
  for(const key of ['planned','real']){
    const sectors=Object.values(physical.sectors).reduce((sum,sector)=>sum+total(sector[key]),0);
    assert.ok(Math.abs(sectors-total(physical[key]))<1e-6);
  }
  const unfilteredIndicators=await indicators(page);
  await page.select('#filters [name="group"]','REBOQUES');
  await page.waitForSelector('#chart .physical-chart');
  await page.click(trigger);
  assert.match(await text(page,'#curve-completed-fleets'),/Nenhuma frota concluída/);
  await page.keyboard.press('Escape');
  const filteredIndicators=await indicators(page);
  assert.notDeepEqual(filteredIndicators.sectors,unfilteredIndicators.sectors,'o filtro de grupo muda os setores');
  ok('Curva S unificada, comparação de entregas, grade de concluídas e avanço por setor consistente.');

  await page.goto(origin+'#today',{waitUntil:'networkidle0'});
  await page.waitForSelector('.action-fleet');
  assert.equal(await page.evaluate(()=>location.hash),'#actions');
  // Os cartões das frotas são uma lista só; as etapas ficam fechadas até abrir "Etapas".
  assert.equal(await page.$$eval('.action-fleet.is-open',cards=>cards.length),0);
  assert.equal(await page.$$eval('.group-row',rows=>rows.filter(row=>!row.closest('#frota-where')).length),0,'o ranking de grupos só aparece dentro do painel recolhível Onde está o atraso');
  assert.deepEqual(await names(page,'#filters [name]'),['group','class','sector','team','cause','search']);
  assert.deepEqual(await page.$$eval('.pagebar a',links=>links.map(node=>node.innerText.trim())),['Oficina digital','Frotas','Reformas finalizadas']);
  assert.equal((await page.$$('.action-stat')).length,0);
  assert.equal(await page.$eval('.action-fleet .action-fleet-toggle',node=>node.dataset.id),'1953','a mais atrasada abre a lista');
  // O cartão mostra o grupo na lista de etiquetas (Grupo / Setor) desde a V10.
  const groupsShown=await page.$$eval('.action-fleet .fleet-context-tags div',nodes=>[...new Set(nodes.filter(node=>node.querySelector('dt')?.textContent==='Grupo').map(node=>node.querySelector('dd').textContent.trim()))].sort());
  assert.deepEqual(groupsShown,['COLHEITA','REBOQUES']);
  assert.equal(await page.$('#chart'),null,'Frotas não mostra o gráfico de evolução física');
  const titles=await page.$$eval('.actions-page h2',nodes=>nodes.map(node=>node.textContent.trim()));
  assert.equal(titles.some(title=>/Evolução física|Fila de trabalho|Atrasos por (setor|grupo)/.test(title)),false,'sem gráfico, sem a antiga Fila de trabalho e sem setor e grupo repetidos');
  assert.ok(titles.some(title=>/Cartões de frota/.test(title)));
  assert.equal(await page.$('[data-action="action-indicators"]'),null);
  await page.select('#filters [name="group"]','REBOQUES');
  assert.equal((await page.$$('.action-fleet')).length,8);
  assert.ok(await page.$('.action-fleet-toggle[data-id="1956"]'));
  // Desde a V10 a frota abre a ficha com as etapas em cartões; apontar e editar são botões de cada cartão.
  await page.click('.action-fleet-toggle[data-id="1956"]');
  await page.waitForSelector('.frota-detail .stage-workspace .stage-card');
  const stageCard=id=>`.stage-workspace .stage-card[data-activity="${id}"]`;
  // As etapas abrem em Pendentes; a concluída fica em Realizadas, com a contagem na aba.
  assert.equal(await page.$eval('.stage-workspace .lens-tabs [aria-pressed="true"]',node=>node.dataset.id),'open');
  assert.equal(await page.$eval('.stage-workspace .lens-tabs [data-id="done"] b',node=>node.textContent.trim()),'1');
  assert.equal((await page.$$(stageCard('1956|1'))).length,0,'a etapa concluída não aparece em Pendentes');
  await page.click('.stage-workspace .lens-tabs [data-id="done"]');
  await page.waitForSelector(stageCard('1956|1'));
  assert.match(await text(page,stageCard('1956|1')),/Concluída/);
  await page.click('.stage-workspace .lens-tabs [data-id="open"]');
  await page.waitForSelector(stageCard('1956|2'));
  // A etapa que aguarda a predecessora mostra o motivo e só permite consultar: nem apontar, nem editar.
  const awaiting=stageCard('1956|3');
  assert.match(await text(page,awaiting),/Aguarda a conclusão da etapa 2/);
  assert.equal((await page.$$(`${awaiting} [data-action="stage-progress"], ${awaiting} [data-action="actual-edit"]`)).length,0);
  await page.click(`${awaiting} [data-action="maintenance-manage"]`);
  await page.waitForSelector('dialog[open]');
  assert.match(await text(page,'dialog[open]'),/Etapa 3/);
  await page.keyboard.press('Escape');
  ok('Lista de frotas com etapas em cartões, abas Pendentes/Realizadas e bloqueio por predecessora.');

  // "Apontar avanço" no cartão da etapa em andamento: diálogo com o percentual, que aceita decimal; cancelar não grava.
  const running=stageCard('1956|2');
  const progressField='dialog[open] [name="pct"]';
  await page.click(`${running} [data-action="stage-progress"]`);
  await page.waitForSelector(progressField);
  assert.equal(await page.$eval(progressField,node=>node.value),'40');
  await page.keyboard.press('Escape');
  assert.equal((await state(page)).actual['1956|2'].pct,40);
  await page.click(`${running} [data-action="stage-progress"]`);
  await page.waitForSelector(progressField);
  await page.$eval(progressField,node=>{node.value='';});
  await page.type(progressField,'43.25');
  if(await page.$('dialog[open] input[name=os]'))await page.type('dialog[open] input[name=os]','QA-1956-2');
  await page.click('dialog[open] button.primary');
  await page.waitForFunction(()=>!document.querySelector('dialog[open]'));
  await page.waitForFunction(()=>fetch('/api/state').then(res=>res.json()).then(data=>data.actual['1956|2']?.pct===43.25));
  // O registro guarda 43,25; o medidor do cartão mostra o percentual inteiro.
  await page.waitForFunction(selector=>document.querySelector(selector+' .stage-gauge b')?.textContent.trim()==='43%',{timeout:15000},running);
  ok('Apontar avanço pelo cartão da etapa: diálogo com o percentual, cancelamento sem gravar e gravação decimal.');

  await page.goto(origin+'#gantt',{waitUntil:'networkidle0'});
  await page.waitForSelector('.gantt-track[data-fleet]');
  assert.equal((await page.$$('.gantt-track[data-fleet]')).length,10);
  assert.equal((await page.$$('.gantt-step')).length,0);
  const allBars=()=>page.$eval('.gantt-track[data-fleet="1953"] .gantt-bar.p',bar=>[bar.dataset.firstDay,bar.dataset.lastDay]);
  const planned=original.baseline.plan.rows.filter(row=>row.fleet==='1953');
  const range=[planned.map(row=>row.start).sort()[0].slice(0,10),planned.map(row=>row.end).sort().at(-1).slice(0,10)];
  assert.deepEqual(await allBars(),range);
  await page.select('#filters [name="sector"]','Lubrificação');
  // O filtro vale para as atividades: com o setor escolhido a barra da frota cobre só as etapas desse setor.
  const sectorRows=planned.filter(row=>row.sector==='Lubrificação');
  assert.ok(sectorRows.length>0&&sectorRows.length<planned.length,'o setor cobre parte das etapas da frota');
  const sectorRange=[sectorRows.map(row=>row.start).sort()[0].slice(0,10),sectorRows.map(row=>row.end).sort().at(-1).slice(0,10)];
  assert.deepEqual(await allBars(),sectorRange);
  assert.notDeepEqual(sectorRange,range);
  await page.select('#filters [name="ganttMode"]','task');
  assert.equal((await page.$$('.gantt-track[data-activity]')).length,20);
  assert.ok(await page.$('.gantt-fleet-group'));
  ok('Gantt abre por equipamento, usa as datas completas e expande as atividades no nível próprio.');

  await page.goto(origin+'#office',{waitUntil:'networkidle0'});
  await page.waitForSelector('.office-shell');
  await page.waitForSelector('.office-scene-scroll:not([hidden]) canvas',{visible:true});
  assert.ok(await page.$eval('.office-scene-scroll',node=>node.scrollWidth<=node.clientWidth+1));
  assert.equal((await page.$$('#filters')).length,0);
  assert.equal((await page.$$('.twin-live-kpis > div')).length,7);
  await page.select('[name="officeFleet"]','1971');
  assert.match(await text(page,'#office-detail'),/1971.*REBOQUE 1971/);
  assert.equal((await page.$$('.office-forecast-detail')).length,0);
  await page.click('[data-action="office-fleet-appearance"]');
  await page.select('dialog [name="office_icon"]','01_colhedora_cana_john_deere');
  assert.match(await page.$eval('.office-icon-preview',img=>img.src),/01_colhedora_cana_john_deere\.webp$/);
  await page.click('dialog button.primary');
  await page.waitForSelector('#office-detail img[src$="01_colhedora_cana_john_deere.webp"]');
  await page.select('[name="officeBox"]','LUBRIFICAÇÃO');
  await page.click('[data-action="office-box-appearance"]');
  await page.$eval('dialog [name="name"]',input=>input.value='Lavagem de Frotas');
  await page.select('dialog [name="office_icon"]','29_box_caldeiraria');
  await page.click('dialog button.primary');
  await page.waitForSelector('#office-detail img[src$="29_box_caldeiraria.webp"]');
  assert.match(await text(page,'#office-detail'),/Lavagem de Frotas/);
  await page.select('[name="officeBox"]','planta|caldeiraria-frente');
  assert.match(await text(page,'#office-detail'),/Caldeiraria · frente.*Sem box vinculado/);
  await page.click('[data-action="scene-focus"]');
  await page.waitForFunction(()=>document.querySelector('.office-map-status')?.textContent.includes('Caldeiraria · frente em foco'));
  await page.click('[data-action="office-plant-register"]');
  assert.equal(await page.$eval('dialog [name="name"]',input=>input.value),'Caldeiraria · frente');
  assert.equal(await page.$eval('dialog [name="period_capacity"]',input=>input.value),'');
  await page.keyboard.press('Escape');
  await page.reload({waitUntil:'networkidle0'});
  await page.waitForSelector('.office-pickers');
  await page.select('[name="officeFleet"]','1971');
  await page.waitForSelector('#office-detail img[src$="01_colhedora_cana_john_deere.webp"]');
  assert.match(await text(page,'#office-detail'),/Lavagem de Frotas/);
  ok('Oficina com cadastro a partir da planta, prévia de ícones e aparência persistida.');

  await page.goto(origin+'#planning',{waitUntil:'networkidle0'});
  await page.waitForSelector('.sequence-card');
  await page.select('[name="sequenceGroup"]','REBOQUES');
  assert.equal((await page.$$('[data-action="sequence-view"]')).length,0);
  assert.equal(await page.$eval(card('1956'),item=>item.dataset.weekMovable),'false');
  const approval=original.baseline.id;
  const week=new Date(original.today+'T00:00:00Z');
  week.setUTCDate(week.getUTCDate()-(week.getUTCDay()+6)%7+42);
  const destination=week.toISOString().slice(0,10);
  await page.click('[data-action="planning-week"]');
  await page.waitForSelector('dialog [name="week"]');
  await page.$eval('dialog [name="week"]',(field,value)=>{field.value=value;},destination);
  await page.click('dialog button.primary');
  await page.waitForSelector('[data-sequence-week="'+destination+'"]');
  const peer=await page.$eval(card('1954'),item=>item.closest('[data-sequence-week]').dataset.sequenceWeek);
  await page.keyboard.down('Control');
  await page.click(card('1955')+' .sequence-card-top strong');
  await page.click(card('1953')+' .sequence-card-top strong');
  await page.keyboard.up('Control');
  assert.match(await text(page,'.sequence-selection-count'),/2 frotas selecionadas/);
  assert.equal(await page.$eval(card('1956')+' [data-week-select]',box=>box.disabled),true);
  const selectedInOrder=await page.$$eval('.sequence-card.is-selected',cards=>cards.sort(
    (a,b)=>Number(a.dataset.sequenceIndex)-Number(b.dataset.sequenceIndex)).map(item=>item.dataset.sequenceFleet));
  await moveWeek(page,'1953',destination);
  assert.deepEqual(await page.$$eval('[data-sequence-week="'+destination+'"] .sequence-card',
    cards=>cards.map(item=>item.dataset.sequenceFleet)),selectedInOrder);
  assert.equal(await page.$eval(card('1954'),item=>item.closest('[data-sequence-week]').dataset.sequenceWeek),peer);
  await page.click('[data-action="planning-resequence"]:not(:disabled)');
  await page.waitForFunction(async()=>{
    const response=await fetch('/api/simulation',{method:'POST',headers:{'Content-Type':'application/json'},body:'{"action":"status"}'});
    const job=await response.json();
    return ['ready','blocked'].includes(job.state);
  },{polling:300,timeout:15000});
  const job=(await api(page,'simulation',{action:'status'})).data;
  assert.equal(job.state,'ready',JSON.stringify(job.result?.errors?.slice(0,2)||job.error));
  assert.deepEqual(job.fleet_weeks,{'1953':destination,'1955':destination});
  const start=job.result.rows.filter(row=>row.fleet==='1953').map(row=>row.start).sort()[0];
  assert.ok(start.slice(0,10)>=destination);
  assert.ok(Date.parse(start.slice(0,10))-Date.parse(destination)<=6*86400000);
  assert.equal((await state(page)).baseline.id,approval);
  const publish=await api(page,'approve',{id:job.id,baseline:approval,confirmed:true});
  assert.equal(publish.status,200,JSON.stringify(publish.data));
  await page.reload({waitUntil:'networkidle0'});
  await page.waitForSelector('[data-action="planning-clear"]');
  ok('Seleção múltipla com Ctrl, mudança de semana em ordem, recálculo e aprovação.');

  const planner=await open('plano','#planning',true);
  assert.equal((await planner.$$('[data-action="planning-clear"]')).length,0);
  assert.equal((await api(planner,'planning-clear',{confirmation:'EXCLUIR PLANEJAMENTO'})).status,403);
  await planner.close();
  const before=await state(page);
  await page.click('.danger-zone>summary');  // a exclusão fica recolhida na zona de perigo
  await page.click('[data-action="planning-clear"]');
  await page.waitForSelector('dialog [name="confirmation"]');
  await page.type('dialog [name="confirmation"]','EXCLUIR PLANEJAMENTO');
  await page.click('dialog button.primary');
  await page.waitForFunction(()=>document.querySelector('#toast')?.textContent.includes('Programação vigente retirada.'));
  const after=await state(page);
  assert.equal(after.baseline,null);
  assert.equal(after.draft_id,null);
  assert.ok(after.history.some(version=>version.id===before.baseline.id));
  assert.deepEqual(after.actual,before.actual);
  assert.deepEqual(after.positions,before.positions);
  assert.deepEqual(after.tasks,before.tasks);
  const log=(await api(page,'history')).data.events;
  assert.ok(log.some(row=>row.action==='Excluiu programação vigente'&&row.actor==='admin'));
  await page.goto(origin+'#curve',{waitUntil:'networkidle0'});
  // A evolução física carrega depois da página: espera o texto final em vez de ler o "Carregando…".
  await page.waitForFunction(()=>/Sem dados suficientes/.test(document.querySelector('#chart')?.textContent||''),{timeout:15000});
  assert.match(await text(page,'#chart'),/Sem dados suficientes/);
  await page.goto(origin+'#settings/usuarios',{waitUntil:'networkidle0'});
  await page.click('#cadastro-usuarios button[data-action="user"]:not([data-id])');
  await page.waitForSelector('.account-modal');
  await page.type('.account-modal [name="name"]','visor');
  await page.type('.account-modal [name="password"]','visor-pass-2026');
  await page.type('.account-modal [name="repeat_password"]','visor-pass-2026');
  await page.click('.account-modal [name="temporary"]');   // 12.6: senha inicial temporária por padrão; aqui o teste entra direto
  await page.$$eval('.account-modal :is([name="screen"],[name="utility"]):checked',fields=>{
    for(const field of fields)if(field.value!=='gantt')field.click();
  });
  await page.click('.account-modal button.primary');
  await page.waitForFunction(()=>document.querySelector('#toast')?.textContent.includes('Usuário salvo.'));
  const restricted=await open('visor','#settings',true);
  assert.equal(await restricted.evaluate(()=>location.hash),'#gantt');
  assert.deepEqual(await restricted.$$eval('.pagebar a',links=>links.map(link=>link.getAttribute('href'))),['#gantt']);
  assert.equal(await restricted.$('[data-action="tv-start"]'),null);
  assert.equal(await restricted.$('[data-action="print"]'),null);
  assert.equal((await api(restricted,'physical',{ids:[]})).status,403);
  await restricted.close();
  assert.deepEqual(errors,[]);
  ok('Exclusão preserva histórico e apontamentos. A conta configurada só abre a tela e utilidades autorizadas.');
} finally {
  await browser?.close();
  server.kill();
}
