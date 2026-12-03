import {exceptionPanel} from '../static/exception-center.js';
import {decisionPanel} from '../static/decision-kpis.js';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {executiveSummary,deliveryPeriod,deliverySeries} from '../static/executive.js';
import {groupPerformance,groupPerformanceCards,groupPhysical} from '../static/group-performance.js';
import {fmt,date,dateKey,unique,monday,add} from '../static/util.js';
import {EXECUTIVE_TV} from '../static/tv-preferences.js';
const js=fs.readFileSync(new URL('../static/app.js',import.meta.url),'utf8');
const source=js.slice(js.indexOf('function executiveRows(){'),js.indexOf('function completedPage(){'));
const tvSection=js.slice(js.indexOf('function tvSection('),js.indexOf('const editedForms'));
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const rows=Array.from({length:120},(_,i)=>({id:String(i),fleet:String(i),group:'Grupo '+(i%17+1),equipment:'Equipamento agrícola '+i,end:'2026-12-15',actual_end:i<42?'2026-11-20':'',actual_start:i<70?'2026-11-17':'',status:i<42?'Encerrada':i<70?'Em andamento':'Não iniciada'}));
const done=r=>r.status==='Encerrada'&&r.actual_end<='2026-11-25';
const ctx=vm.createContext({exceptionPanel,layoutBlock:(_page,_block,html)=>html,layoutBlockVisible:()=>true,table:(headers,items)=>'<table><thead>'+headers.join()+'</thead><tbody>'+items.map(row=>row.join()).join()+'</tbody></table>',groupByFleet:items=>items.reduce((m,r)=>m.set(r.fleet,[...(m.get(r.fleet)||[]),r]),new Map()),pendingFor:()=>null,decisionPanel,inExecution:r=>r.status==='Em andamento',hintAttr:()=>"",pluralize:(n,one,many)=>n+" "+(n===1?one:many),followScope:()=>({delays:[],stale:[]}),pareto:()=>[],queueTotals:()=>({high:0}),queueBoxes:()=>[],approvedDeadline:r=>r.end||'',sectorDelays:()=>[],delayTeam:()=>'',kpi:(title,value)=>`<div>${title} ${value}</div>`,executiveSummary,deliveryPeriod,deliverySeries,groupPerformance,groupPerformanceCards,groupOwner:()=>null,groupPhysical,fmt,date,dateKey,unique,monday,add,chip:(v)=>esc(v),esc,scopeRows:()=>rows,tvMode:false,tvFilter:{},filters:()=>({}),searchKey:v=>v||'',matchesSearch:()=>true,plan:()=>rows,done,realInFuture:v=>v>'2026-11-25',plannedByNow:()=>false,overdue:()=>false,activeImpediments:()=>[],data:{today:'2026-11-25',box_admission:{},box_positions:{}},btn:(s)=>`<button>${s}</button>`,canView:()=>true,canUse:()=>true,select:()=>'<select><option>Todos</option></select>',signedPp:v=>fmt(v)+' pp',innerHeight:768});
Object.assign(ctx,{EXECUTIVE_TV,TV_SECTIONS:EXECUTIVE_TV,tvRun:id=>[id]});
vm.runInContext(tvSection+source,ctx);
// Supplement the isolated fixture with the unrelated v10 Web panels; the TV renderer remains real.
vm.runInContext(`prioritiesPanel=()=>'<section>Prioridades</section>';qualityPanel=()=>'';occupancyPanel=()=>'';recordedWorkPanel=()=>'';indicatorDictionary=()=>'';`,ctx);
const desktop=vm.runInContext('executivePage()',ctx);assert.match(desktop,/42\/120/);assert.match(desktop,/28/);assert.match(desktop,/50/);assert.equal((desktop.match(/class="exec-group group-performance-card"/g)||[]).length,17);assert.match(desktop,/Evolução acumulada dos términos físicos/);assert.match(desktop,/Inteligência operacional/);
const physical=vm.runInContext('executivePhysical(50,40,100)',ctx);assert.match(physical,/50%/);assert.match(physical,/40%/);assert.match(physical,/-10 pp/);
function tvPages(html){
 return [...html.matchAll(/<section class="tv-slide(?: [^"]*)?"([^>]*)>/g)].map(match=>
  Object.fromEntries([...match[1].matchAll(/data-(title|tv-section|tv-page)="([^"]+)"/g)].map(attr=>attr.slice(1))));
}
ctx.tvMode=true;
const tv=vm.runInContext('executivePage()',ctx);
assert.deepEqual(tvPages(tv).map(p=>[p['tv-section'],p['tv-page'],p.title]),[
 ['executive','executive','Resumo geral da reforma'],
 ['executive','executive-completion','Términos físicos até hoje'],
 ['executive','executive-operations','Situação operacional'],
 ['executive_performance','executive-physical','Avanço físico acumulado'],
 ['executive_performance','executive-punctuality','Cumprimento dos prazos'],
 ['executive_deliveries','executive_deliveries','Evolução das entregas'],
 ['executive_groups','executive_groups','Planejamento e desvios por grupo'],
 ['executive_today','executive_today','Entregas do dia'],
 ['executive_week','executive_week','Compromissos da semana'],
]);
ctx.tvMode={section:'executive_performance'};
assert.deepEqual(tvPages(vm.runInContext('executivePage()',ctx)).map(p=>p['tv-page']),['executive-physical','executive-punctuality']);
assert.equal((tv.match(/class="exec-group group-performance-card"/g)||[]).length,17);
assert.doesNotMatch(tv,/data-action="executive-list"/);
assert.equal((tv.match(/class="tv-slide tv-delivery-slide"/g)||[]).length,1);
if(process.env.QA_HTML_DIR){const hydrate=s=>s.replace('<p class="panel-copy">Calculando avanço físico…</p>',physical).replaceAll('<small>Calculando avanço físico…</small>',groupPhysical({denominator:100,planned_hours:60,realized_hours:45}));fs.writeFileSync(process.env.QA_HTML_DIR+'/desktop.html',hydrate(desktop));fs.writeFileSync(process.env.QA_HTML_DIR+'/tv.html',hydrate(tv));}
console.log('Renderização do resumo e TV: 120 frotas, 17 grupos e quadros por análise com as mesmas seções da programação: OK');

// V7.21.3: explicações não ocupam espaço; alertas continuam quando aplicáveis.
for(const html of [desktop,tv]){
 assert.doesNotMatch(html,/frotas com prazo aprovado|meta até o fim da data de corte|Percentual central sobre entregas|Sem referência/);
 assert.match(html,/Atividades encerradas<\/span><b>42\/120/);
 assert.doesNotMatch(html,/exec-warning/);
}
assert.doesNotMatch(physical,/<p class="panel-copy">Avanço ponderado/);
assert.match(physical,/title="Avanço ponderado pelas horas planejadas de cada etapa"/);
assert.match(vm.runInContext('executivePhysical(0,0,0)',ctx),/Sem base física aprovada/);
ctx.tvMode=false;rows[0].end='';
const incomplete=vm.runInContext('executivePage()',ctx);
assert.match(incomplete,/1 frota sem prazo aprovado/);
assert.match(incomplete,/fora da avaliação/);
assert.match(incomplete,/de 41 avaliadas/);
assert.match(incomplete,/Atividades encerradas<\/span><b>42\/120/);
assert.match(incomplete,/Desvio indisponível/);
console.log('Resumo simplificado: estados completo, incompleto, sem base física, desktop e TV: OK');

ctx.tvMode=false;
const partial=vm.runInContext('executivePunctuality({onTime:2,late:1,unknown:1})',ctx);
assert.match(partial,/<strong>67%<\/strong>/);
assert.match(partial,/<progress max="3" value="2"/);
assert.match(partial,/1 frota sem prazo aprovado · fora da avaliação/);
assert.ok(desktop.indexOf('O que pede decisão')<desktop.indexOf('Avanço físico acumulado'));
assert.match(desktop,/aria-controls="exec-delivery-table"/);
assert.match(desktop,/aria-controls="exec-group-week"/);
