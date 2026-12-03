import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {esc,fmt,dateKey,monday} from '../static/util.js';
import {mountPhysicalChart,formatMoney,shortMoney} from '../static/physical-chart.js';
import {budgetComparison,financialCurve,financialSnapshot} from '../static/financial-model.js';
import {summarize,costStatus} from '../static/costs.js';
import {searchLimitsText} from '../static/suggestion-context.js';

const source=name=>readFileSync(new URL('../static/'+name,import.meta.url),'utf8');
const app=source('app.js');
// Isolate the pure HTML renderer while retaining its real imported formatters.
const views=new Function('formatMoney','shortMoney','esc','budgetComparison',source('cost-views.js').replace(/^import .*;$/gm,'').replace(/export /g,'')+'\nreturn {compareBars,percentText,costOverview,tvCostGroups,tvCostEquipment};')(formatMoney,shortMoney,esc,budgetComparison);
assert.equal(views.percentText(null),'—');assert.equal(views.percentText(0),'0%');
const zeroBars=views.compareBars([{fleet:'Zero',planned:0,real:25,share:null,status:'over'}]);
assert.match(zeroBars,/Sem base percentual/);assert.ok(zeroBars.includes(formatMoney(25)));assert.match(zeroBars,/Acima do planejado/);assert.doesNotMatch(zeroBars,/>0%<|· 0%/);
assert.equal(costStatus(25,0),'over');assert.equal(costStatus(0,0),'ok');assert.equal(costStatus(25,null),'none');
assert.equal(summarize({plan:{},lines:[['1','OS','Sistema','I','Item',1,25,0,'2026-12-02']]},new Map([['1',{}]])).totals.status,'none');

const tvSnapshot=financialSnapshot({today:'2026-12-02',plan:{1:100,3:50,4:0},planned_days:{1:{'2026-12-02':100},3:{'2026-12-02':15,'2026-12-10':35}},
 real_days:{1:{'2026-12-02':[120,0]},2:{'2026-12-02':[50,0]},3:{'2026-12-02':[10,0]},6:{'2026-12-02':[-15,0]},
  7:{'2026-12-02':[30,0]},8:{'2026-12-02':[-30,0]}}},new Map([
 ['1',{group:'Misto <grupo>'}],['2',{group:'Misto <grupo>'}],['3',{group:'Abaixo'}],['4',{group:'Aprovado a zero'}],
 ['5',{group:'Vazio'}],['6',{group:'Só estorno'}],['7',{group:'Compensado'}],['8',{group:'Compensado'}]]));
const tvGroups=views.tvCostGroups(tvSnapshot);
assert.match(tvGroups,/<tbody data-tv-report-rows>/);
const tvGroupRow=label=>tvGroups.split('<tr>').find(row=>row.includes('>'+label+'</th>'));
assert.ok(tvGroupRow('Misto &lt;grupo&gt;').includes(formatMoney(120)));
assert.ok(tvGroupRow('Misto &lt;grupo&gt;').includes('+'+formatMoney(20)));
assert.ok(tvGroupRow('Abaixo').includes('−'+formatMoney(40)));
assert.ok(tvGroupRow('Aprovado a zero').includes(formatMoney(0)));
assert.ok(tvGroupRow('Só estorno').includes('>—</td>'));
assert.ok(tvGroupRow('Compensado').includes(formatMoney(0)));
assert.deepEqual(budgetComparison(tvSnapshot,true),{planned:150,realized:130,deviation:-20,deviationPercent:-13.33});
assert.deepEqual(budgetComparison({budget:0,comparableReal:22,real:100},true),{planned:0,realized:22,deviation:22,deviationPercent:null});
assert.deepEqual(budgetComparison({budget:100,comparableReal:22,real:100},false),{planned:null,realized:100,deviation:null,deviationPercent:null});
assert.doesNotMatch(tvGroups,/Vazio|<details|<article|<footer/);
const tvEquipment=views.tvCostEquipment({fleets:Array.from({length:12},(_,i)=>({fleet:'EQ'+i,equipment:'Equipamento <'+i+'>',real:i+1}))});
assert.equal((tvEquipment.match(/<th scope="row">/g)||[]).length,10);
assert.ok(tvEquipment.includes('EQ11 · Equipamento &lt;11&gt;'));
assert.ok(tvEquipment.indexOf('EQ11')<tvEquipment.indexOf('EQ10'));
assert.doesNotMatch(tvEquipment,/EQ0|EQ1 ·|<article|<footer/);
for(const html of [views.tvCostGroups({groups:[],fleets:[]}),views.tvCostEquipment({fleets:[]})]){
 assert.equal((html.match(/<p class="empty">/g)||[]).length,1);
 assert.doesNotMatch(html,/<table/);
}
const overview=views.costOverview(tvSnapshot);
assert.match(overview,/Grupos e desvios/);
assert.ok(overview.includes(formatMoney(170))&&overview.includes('+'+formatMoney(20))&&overview.includes('−'+formatMoney(5)));
assert.match(overview,/aria-expanded="false">Ver todos</);
assert.match(overview,/data-cost-more hidden/);
assert.doesNotMatch(views.costOverview(tvSnapshot,{groups:true}),/data-cost-more hidden/);

function chartHost(){
 const listeners=new Map(),focus={setAttribute(){},querySelectorAll(){return [];}},tip={style:{},offsetWidth:100},announcement={textContent:''};
 const svg={querySelector:selector=>selector==='.plot-focus'?focus:null,addEventListener:(type,fn)=>listeners.set(type,fn),getScreenCTM:()=>null};
 const plot={querySelector:selector=>selector==='svg'?svg:selector==='.physical-tip'?tip:announcement,getBoundingClientRect:()=>({left:0,width:800})};
 return {clientWidth:800,innerHTML:'',querySelector:()=>plot,listeners,tip,announcement};
}
globalThis.window={innerHeight:900};
const report={planned:{},real:{'2026-12-01':25},denominator:1};
const chart=chartHost();mountPhysicalChart(chart,report,{today:'2026-12-02',money:true,completePlan:false});
assert.match(chart.innerHTML,/Sem referência financeira aprovada/);assert.doesNotMatch(chart.innerHTML,/aria-label="[^"]*Planejado/);
assert.doesNotMatch(chart.innerHTML,/plot-series plot-planned|Desvio até o corte/);assert.ok(chart.innerHTML.includes(formatMoney(25)));
chart.listeners.get('focus')();assert.match(chart.tip.innerHTML,/Realizado/);assert.doesNotMatch(chart.tip.innerHTML,/Planejado/);
const zeroChart=chartHost();mountPhysicalChart(zeroChart,{...report,planned:{'2026-12-01':0}},{today:'2026-12-02',money:true,completePlan:true});
assert.match(zeroChart.innerHTML,/plot-series plot-planned/);assert.match(zeroChart.innerHTML,/Desvio até o corte/);assert.ok(zeroChart.innerHTML.includes('+'+formatMoney(25)));
const mixed=financialCurve({today:'2026-12-02',plan:{a:1000},planned_days:{a:{'2026-12-01':1000}},real_days:{a:{'2026-12-01':[800,0]},b:{'2026-12-01':[1200,0]}}},new Map([['a',{}],['b',{}]]),{scope:'total'});
const totalChart=chartHost();mountPhysicalChart(totalChart,mixed,{today:'2026-12-02',money:true,completePlan:mixed.comparable,comparisonUnavailable:'Desvio indisponível no realizado total'});
assert.match(totalChart.innerHTML,/Desvio indisponível no realizado total/);assert.doesNotMatch(totalChart.innerHTML,/plot-series plot-planned|Desvio até o corte/);
const physical=chartHost();mountPhysicalChart(physical,{planned:{'2026-12-01':50},real:{'2026-12-01':25},denominator:100},{today:'2026-12-02'});
assert.match(physical.innerHTML,/plot-series plot-planned/);assert.match(physical.innerHTML,/Desvio até hoje/);assert.match(physical.innerHTML,/-25 pp/);

let detail=null,calls=[],loads=0,closed=0,permission=true;
const data={database_id:'base-1',tasks:[{id:'active',fleet:'1',stage:'1'}],archived_tasks:[{id:'archived',fleet:'1',stage:'0'}],finance:[{id:7,activity:'archived',category:'Realizado',label:'Custo histórico',amount:25,date:'2026-12-01T10:00',os:'OS-1',reconciliation:{disposition:'pending',status:'A conciliar',reason:'',version:2,source_token:'source-1',valid_order:true}}]};
const ctx=vm.createContext({data,esc,fmt,dateKey,monday,formatMoney,shortMoney,financialSnapshot,...views,
 financeMoney:formatMoney,filters:()=>({}),filterRows:rows=>rows,scopeRows:()=>data.tasks,rowOf:row=>row,
 searchKey:value=>String(value||'').toLowerCase(),inRange:()=>true,compareFleetRows:()=>0,unique:values=>[...new Set(values)],date:value=>value,
 input:()=>'',filtersForm:()=>'',table:(head,rows)=>'<table>'+rows.map(row=>'<tr>'+row.map(value=>'<td>'+value+'</td>').join('')+'</tr>').join('')+'</table>',
 panel:(title,body)=>'<section><h2>'+title+'</h2>'+body+'</section>',pcmBlock:(_,html)=>html,chip:(label,tone)=>'<span class="'+tone+'">'+label+'</span>',
 icon:()=>'',hintAttr:()=>'',recordedDateTime:value=>value,userName:value=>value,dateTime:value=>value,
 can:()=>permission,canView:()=>true,canReviewCostOrders:()=>permission,pluralize:(n,single,plural)=>n+' '+(n===1?single:plural),
 pageDetail:(title,body,label,callback)=>{detail={title,body,label,callback};},
 api:async(path,body)=>{calls.push([path,body]);return {id:7,needs_reconciliation:true};},dialog:{close(){closed++;},querySelector(){return null;}},load:async()=>{loads++;},note:()=>{},
 showCommitted:async({close,refresh})=>{close?.();await refresh();return {refreshed:true};},tvMode:false,
 operationClock:{format:()=> '2026-12-02 09:30'},costRead:{payload:'cached'},Date});
const portion=(start,end)=>app.slice(app.indexOf(start),app.indexOf(end,app.indexOf(start)));
vm.runInContext(app.match(/^const signedMoney=.*;$/m)[0],ctx);
vm.runInContext(portion('function select(','function area(')+portion('function btn(','function input('),ctx);
// The short button/helper boundary may include harmless declarations; real select signatures are exercised.
vm.runInContext(portion('function kpi(','function delayedFleets(')+portion('function financeActivity(','/* ===== Painel de custos ===== */')+portion('function costCurveMetrics(','function costTable(')+portion('function editFinance(){','function entryBlockDialog('),ctx);
assert.match(vm.runInContext('financeRecords()',ctx),/Custo histórico/,'Conciliação inclui etapas arquivadas presentes no estado autorizado');
vm.runInContext('financeDetail(7)',ctx);assert.equal(detail.label,'Salvar conciliação');assert.match(detail.body,/value="pending" selected/);
await detail.callback({disposition:'additional',reason:'Gasto fora da importação'});
assert.equal(calls[0][0],'finance');assert.deepEqual(JSON.parse(JSON.stringify(calls[0][1])),{action:'reconcile',finance_id:7,version:2,source_token:'source-1',database_id:'base-1',disposition:'additional',reason:'Gasto fora da importação'});
assert.equal(ctx.costRead,null);assert.equal(loads,1);assert.equal(closed,1);
permission=false;vm.runInContext('financeDetail(7)',ctx);assert.equal(detail.callback,undefined);assert.doesNotMatch(detail.body,/name="disposition"/);permission=true;
vm.runInContext('editFinance()',ctx);assert.equal(detail.label,'Cadastrar lançamento');const create=detail.callback;
await create({id:'active',category:'Realizado',label:'Novo custo',amount:'25',date:'2026-12-02T09:30'});
assert.equal(detail.label,'Salvar conciliação','Cadastro realizado abre conciliação após recarregar o estado');assert.equal(ctx.costRead,null);

ctx.snapshot=financialSnapshot({today:'2026-12-02',plan:{1:100},planned_days:{1:{'2026-12-01':50}},real_days:{1:{'2026-12-01':[40,0]},2:{'2026-12-01':[25,0]}}},new Map([['1',{group:'A'}],['2',{group:'A'}]]));
ctx.snapshot.pendingCount=1;ctx.snapshot.pending=8;
const context=vm.runInContext('costExceptions(snapshot)',ctx);assert.match(context,/sem referência financeira/);assert.ok(context.includes(formatMoney(25)));assert.match(context,/data-action="cost-pending"/);assert.match(context,/data-cost-review-count/);
permission=false;assert.doesNotMatch(vm.runInContext('costExceptions(snapshot)',ctx),/data-cost-review-count|conferir-os/);permission=true;
assert.match(vm.runInContext('financialGroups(snapshot)',ctx),/sem referência/);
const noBase={...ctx.snapshot,hasReference:false,deviation:null,deviationPercent:null,remaining:null};ctx.snapshot=noBase;
const metrics=vm.runInContext('costCurveMetrics(snapshot,"total",true)',ctx);assert.doesNotMatch(metrics,/Planejado|Desvio/);assert.ok(metrics.includes(formatMoney(65)),'Sem orçamento o realizado continua visível');
assert.match(app,/money:true,completePlan:curve\.comparable/g);

const navigation={costs:{group:'Grupo A',class:'Colhedoras',fleet:'A-01',search:'Cana',curveMode:'weekly',costCurveScope:'total'},
 curve:{group:'Antigo',sector:'Pintura',status:'Encerrada',team:'Apoio',physicalDate:'2026-11-20',physicalScope:'approved'}};
const routes=[];
let mayViewCurve=true;
const travel=vm.createContext({page:()=> 'costs',canView:()=>mayViewCurve,filters:route=>navigation[route],go:route=>routes.push(route)});
vm.runInContext(portion('const COST_SELECTION=','function costFilters(){'),travel);
travel.openCostPhysical();
assert.deepEqual(navigation.curve,{group:'Grupo A',class:'Colhedoras',fleet:'A-01',search:'Cana',curveMode:'weekly',physicalScope:'approved'});
assert.equal(navigation.costs.costCurveScope,'total');
mayViewCurve=false;
travel.openCostPhysical();
assert.deepEqual(routes,['curve']);
const limit=searchLimitsText({multi_shift:true,start_horizon_days:30,attempts:400,attempt_limit:400,combination_limit_per_team:30,result_limit:5,truncated:true});
assert.match(limit,/vários turnos/);assert.match(limit,/400 de 400/);assert.match(limit,/outras opções podem existir/);assert.match(limit,/Não representa otimização global/);
assert.doesNotMatch(source('routine-ui.js'),/A busca procura janelas de um único turno/);
console.log('V16.3 financeiro UI: zero/sem base/parcial, chart+teclado, arquivos históricos, conciliação permissões/cache e limites multi-turno: OK');
