// Real queue renderer, with controlled box fixtures; no operational data or API writes.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {missingEquipmentName} from '../static/fleet-identity.js';
import {tag as routineTag,routineRunning,routineWaiting} from '../static/routine-ui.js';
import {cardSettings} from '../static/tv-preferences.js';
const source=readFileSync(new URL('../static/app.js',import.meta.url),'utf8');
import {queueHint} from '../static/operational-insights.js';
import {queueSince} from '../static/box-queue.js';
import {queueDetailsHtml,queueStateText} from '../static/reform-queue-ui.js';
const context={missingEquipmentName,queueHint,routineTag,routineRunning,routineWaiting,data:{tasks:[],layout:{tv:{cards:{autoQueue:false,limits:{tvQueue:3}}}}},cardSettings,tvMode:true,esc:String,fmt:String,boxName:String,officeTime:()=>0,waitText:n=>`${n} min`,sum:a=>a.reduce((s,n)=>s+n,0),pluralize:(n,a,b)=>`${n} ${n===1?a:b}`,waitBand:entry=>({tone:'recent',time:entry.unknown?'—':'2 h'}),queueEditButton:()=>'',flowEdit:()=>false,btn:()=>"",fleetArt:()=>'/icon.png',impedimentBadge:()=>'',activeImpediments:()=>[],rowOf:r=>r,done:()=>false,panel:(t,b)=>`<section class="panel"><div class="panel-head"><h2>${t}</h2></div>${b}</section>`};
Object.assign(context,{queueSince,queueDetailsHtml,queueStateText});
vm.createContext(context);vm.runInContext(source.slice(source.indexOf('function queueTicket('),source.indexOf('function boxQueuePanel(')),context);
function fixtures(counts){return counts.map((n,i)=>({box:{id:`Box ${i+1}`,capacity:i===counts.length-1&&!n?0:2},waiting:Array.from({length:n},(_,j)=>({fleet:`${i+1}-${j+1}`,planned_id:`${i+1}-${j+1}|1`,minutes:200-j,planned_start:'2026-11-26',canEnter:false})),occupants:i===1?[{fleet:'occupied',inferred:false}]:[],level:n?'queue':'none'}));}
const adaptive=process.argv.includes('--adaptive');
if(adaptive)context.data.layout.tv.cards.autoQueue=true;
const scenarios=adaptive?[[6,1,1]]:[[4],[3],[6,0,1,0,0],[0,0,0,0,0,0,0,0,0,0,0,0],[15,0,0,7,0,12],[1],[0]];
const cases=[];
const routineHTML=context.queueTicket({fleet:'99',routine:{type:'Preventiva',name:'Filtros',pct:0},entry_reason:'Aguardando vaga'},1,null,5);
assert.match(routineHTML,/Filtros/);assert.match(routineHTML,/Aguardando vaga/);assert.doesNotMatch(routineHTML,/PREVENTIVA|<img|ticket-physical|<button/);
assert.equal((routineHTML.match(/data-tv-field="reason"/g)||[]).length,1);
const rightAway=context.queueTicket({fleet:'99',awaiting_entry:true,canEnter:false,entry_reason:'Outro motivo',unknown:true},null,null,5);
assert.match(rightAway,/Confirmar entrada/);assert.match(rightAway,/Sem horário/);assert.doesNotMatch(rightAway,/Outro motivo|ticket-rank/);
const replacement=context.queueTicket({fleet:'99',canEnter:true,recommended_now:true,estimated:true},2,null,5);
assert.match(replacement,/Próxima recomendada/);assert.match(replacement,/≈ 2 h/);assert.match(replacement,/2º/);
const unavailable=context.queueTicket({fleet:'99',canEnter:false,entry_reason:'Aguardando vaga'},null,null,5,'',null,true);
assert.match(unavailable,/Revisar destino/);assert.doesNotMatch(unavailable,/Aguardando vaga/);
for(const counts of scenarios){
 const flows=fixtures(counts);
 context.data.tasks=flows.flatMap(flow=>flow.waiting.map(entry=>({id:entry.planned_id,stage:'1',activity:'Revisão do conjunto'})));
 if(adaptive){flows.forEach((flow,i)=>{flow.box.id=['Reboques','Transbordo','Motobomba'][i];flow.waiting.forEach(entry=>{entry.entry_reason='Aguardando executantes habilitados e disponíveis';});});}
 const html=context.tvQueueSummary(flows,5);
 const order=flows.filter(f=>f.waiting.length);
 assert.deepEqual([...html.matchAll(/data-box="([^"]+)"/g)].map(m=>m[1]),order.map(f=>f.box.id));
 assert.equal([...html.matchAll(/Sem frota em fila/g)].length,0);
 assert.equal([...html.matchAll(/data-fleet="([^"]+)"/g)].length,counts.reduce((a,b)=>a+b,0));
 assert.equal(html.includes('Nenhuma solicitação aguardando entrada.'),order.length===0);
 assert.doesNotMatch(html,/tv-queue-coverage|tv-queue-kpis|wait-legend|station-occupancy|station-mini-metrics|ticket-fleet-art|<button|occupied/);
 assert.equal([...html.matchAll(/class="ticket-rank"/g)].length,counts.filter(n=>n>1).reduce((a,b)=>a+b,0));
 context.tvMode=false;
 const web=flows.map(f=>context.queueStation(f,new Map(),5)).join('');
 assert.deepEqual([...web.matchAll(/data-box="([^"]+)"/g)].map(m=>m[1]),flows.map(f=>f.box.id));
 assert.equal([...web.matchAll(/Sem frota em fila/g)].length,counts.filter(n=>!n).length);
 if(counts.length>1&&!counts[1])assert.match(web,/1\/2 confirmadas/);
 for(const flow of flows){
  const initial=context.queueStation(flow,new Map(),5), total=flow.waiting.length;
  assert.equal([...initial.matchAll(/data-fleet="/g)].length,Math.min(total,3));
  if(total>3){
   assert.ok(initial.includes('Mostrar mais ('+(total-3)+(total===4?' frota)':' frotas)')));
   const box=JSON.stringify(flow.box.id);
   vm.runInContext('queueExpandedBoxes.add('+box+')',context);
   const expanded=context.queueStation(flow,new Map(),5);
   assert.equal([...expanded.matchAll(/data-fleet="/g)].length,total);
   assert.ok(expanded.includes('Mostrar menos'));
   vm.runInContext('queueExpandedBoxes.delete('+box+')',context);
  }else assert.ok(!initial.includes('Mostrar mais'));
 }
 context.tvMode=true;
 cases.push({html,boxes:order.map(f=>f.box.id),quiet:[],fleets:order.flatMap(f=>f.waiting.map(e=>e.fleet))});
}
if(process.argv.includes('--json')||adaptive)console.log(JSON.stringify(cases));else console.log(`${cases.length} cenários do renderizador real: TV somente boxes com fila; renderizador individual preservado.`);
