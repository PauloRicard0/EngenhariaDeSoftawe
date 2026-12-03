// Regressão da renderização compartilhada entre Curva S e Modo TV, sem navegador.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {cardSettings} from '../static/tv-preferences.js';
import {tag as routineTag} from '../static/routine-ui.js';
const source=readFileSync(new URL('../static/app.js',import.meta.url),'utf8');
const fragment=source.slice(source.indexOf('function queueEditButton('),source.indexOf('function queueWaitStats('));
import {admissionSummary} from '../static/operation-context.js';
import {queueHint} from '../static/operational-insights.js';
import {queueSince} from '../static/box-queue.js';
import {queueDetailsHtml,queueStateText} from '../static/reform-queue-ui.js';
const context={admissionSummary,queueHint,routineTag,cardSettings,data:{tasks:[{id:'1972|2'}]},can:()=>true,activeImpediments:()=>[],rowOf:r=>r,done:()=>false,impedimentBadge:()=>'',tvMode:false,waitBand:()=>({tone:'recent',time:'2 d 3 h'}),flowEdit:()=>!context.tvMode,btn:(label,action)=>`<button data-action="${action}">${label}</button>`,esc:String,fmt:String,boxName:String,fleetArt:()=>'/office-icons/10_reboque_canavieiro.webp',queueWaitStats:()=>({average:120}),officeTime:()=>0,waitText:()=> '2 h'};
Object.assign(context,{queueSince,queueDetailsHtml,queueStateText});
vm.createContext(context);vm.runInContext(fragment,context);
const row={fleet:'1972',planned_id:'1972|2',canEnter:true}, blocked={fleet:'2049'};
const flows=[{box:{id:'Elétrica',capacity:2},waiting:[row],blocked:[blocked],occupants:[],level:'open'},{box:{id:'Caldeiraria',capacity:2},waiting:[],blocked:[blocked],occupants:[],level:'none'},{box:{id:'Pintura',capacity:1},waiting:[],blocked:[],occupants:[],level:'none'}];
const assets=new Map([['1972',{equipment:'Reboque Truck Galego GR'}]]);
const render=()=>flows.map(flow=>context.queueStation(flow,assets,5)).join('');
let html=render();assert.match(html,/<small class="queue-model" data-tv-field="model">Reboque Truck Galego GR<\/small>/);assert.match(html,/1972/);assert.match(html,/ticket-fleet-art/);assert.match(html,/width="34" height="24"/);assert.match(html,/data-action="maintenance-manage">Apontar/);assert.match(html,/data-action="fleet-passport">1972/);assert.doesNotMatch(html,/Editar|Gerenciar/);assert.match(html,/Entrar/);assert.doesNotMatch(html,/2049|bloqueada/i);assert.match(html,/Caldeiraria/);assert.match(html,/Pintura/);
context.tvMode=true;html=render();assert.match(html,/1972/);assert.match(html,/Pode entrar/);assert.doesNotMatch(html,/<button|2049|ticket-fleet-art|station-mini-metrics|station-occupancy/);assert.match(html,/Caldeiraria/);assert.match(html,/Pintura/);
assert.ok(source.includes('const boxes=boxFlowData(model,true).sort('));assert.ok(source.includes('.sort((a,b)=>b.press.oldest-a.press.oldest'));assert.ok(source.includes('queued.map(flow=>queueStation'));assert.match(context.queueStation(flows[2],assets,5),/Sem frota em fila/);
const order=vm.runInContext("queueDisplayOrder([{fleet:'A',minutes:10,canEnter:true},{fleet:'B',minutes:100,canEnter:false}],'wait')",context);
assert.equal(order[0].entry.fleet,'B');assert.equal(order[0].rank,2);assert.equal(order[0].entry.canEnter,false);assert.equal(order[1].rank,1);
console.log('OK: fila real, exclusão de bloqueadas e inclusão de boxes vazios, ícones, edição/entrada desktop, TV sem ações.');

// A listagem de admissões também contém frotas que podem iniciar a primeira etapa.
const {summarize,waitingFleet}=await import('../static/box-queue.js');
const real={fleet:'1972',planned_id:'1972|2',planned_start:'2026-11-23T12:00',released_at:'2026-11-23T11:00',can_enter:false};
const direct={fleet:'822',planned_id:'822|1',direct_first_entry:true,can_enter:true};
const state={box_admission:{M:{free:1,used:0,automatic:[],operational:[direct,real]}},
 box_pressure:{M:{capacity:1,occupants:[],waiting:[real]}}};
const flowContext={data:state,queueBoxes:()=>summarize(state.box_pressure),waitingFleet,
 compareFleets:(a,b)=>a.localeCompare(b),tvMode:false};
vm.createContext(flowContext);
vm.runInContext(source.slice(source.indexOf('function boxFlowData('),source.indexOf('function flowRelease(')),flowContext);
for(const tv of [false,true]){
 flowContext.tvMode=tv;
 const [box]=flowContext.boxFlowData({equipment:new Map(),boxes:[{id:'M',capacity:1,actual:[]}]},true);
 assert.deepEqual(Array.from(box.waiting,e=>e.fleet),['1972']);
 assert.equal(box.waiting[0].canEnter,false);
}
assert.equal(state.box_admission.M.operational[0].can_enter,true);

// A real request without baseline still renders in the queue, including a
// blocked return. Null forecast dates must not create a false upcoming entry.
context.tvMode=false;
context.data.tasks.push({id:'1989|1',fleet:'1989',stage:'1',activity:'Mecânica'});
const requested={fleet:'1989',planned_id:'1989|1',planned_start:null,queued_at:'2026-12-02T08:00:00-03:00',queue_explicit:true,queue_source:'physical_return',queue_state:'blocked',entry_reason:'Aguardando peça',minutes:120,canEnter:false};
context.data.box_queue={M:[{...requested,ready:false}]};
const requestedHtml=context.queueStation({box:{id:'M',capacity:1},waiting:[requested],blocked:[],occupants:[],level:'open'},new Map([['1989',{equipment:'Reboque'}]]),5);
assert.match(requestedHtml,/1989/);assert.match(requestedHtml,/Aguardando liberação/);assert.match(requestedHtml,/Retorno após saída/);
assert.doesNotMatch(requestedHtml,/Próximas entradas/);
