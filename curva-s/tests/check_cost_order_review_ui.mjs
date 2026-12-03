import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {costOrderReviewCard,costOrderReviewPayload} from '../static/cost-order-review.js';

const item={fleet:'A001',name:'Retroescavadeira <img>',os:'S-123',amount:1234.5,line_count:2,kind:'mixed',
 first_day:'2026-11-04',last_day:'2026-11-06',status:'pending',revision:'r1'};
const card=costOrderReviewCard(item,0);
assert.match(card,/Frota A001 · O.S. S-123/);
assert.match(card,/Retroescavadeira &lt;img&gt;/);
assert.match(card,/R\$\s*1\.234,50/);
assert.match(card,/Detalhes e saldo · 2 linhas/);
assert.match(card,/Período 04\/11\/2026 a 06\/11\/2026/);
assert.match(card,/Manter custo/);
assert.match(card,/Excluir do realizado/);
assert.doesNotMatch(card,/Reabrir/);
const excluded={...item,status:'excluded',first_day:null,last_day:'',reviewed_at:'2026-12-02T11:00:00',reviewed_by:'Admin'};
const history=costOrderReviewCard(excluded,1);
assert.match(history,/Excluído do realizado/);
assert.match(history,/02\/12\/2026 · Admin/);
assert.match(history,/Reabrir/);
assert.doesNotMatch(history,/Período|data-cost-review-action="exclude"|Manter custo/);
assert.match(costOrderReviewCard({...excluded,status:'kept'},2),/Custo mantido/);
assert.deepEqual(costOrderReviewPayload(item,'exclude'),{fleet:'A001',os:'S-123',revision:'r1',action:'exclude'});
assert.equal(costOrderReviewPayload(item,'reopen'),null);
assert.equal(costOrderReviewPayload(excluded,'keep'),null);
assert.deepEqual(costOrderReviewPayload(excluded,'reopen'),{fleet:'A001',os:'S-123',revision:'r1',action:'reopen'});

const source=readFileSync(new URL('../static/app.js',import.meta.url),'utf8');
const portion=(start,end)=>source.slice(source.indexOf(start),source.indexOf(end,source.indexOf(start)));
const ctx=vm.createContext({admin:true,financeGrant:true,pages:['finance','costs'],tvMode:false,routes:[],
 COSTS_TV_REPORTS:[['costs-groups','Grupos e desvios'],['costs-equipment','Equipamentos mais caros']],
 isAdmin:()=>ctx.admin,can:grant=>grant==='finance'&&ctx.financeGrant,canView:route=>ctx.pages.includes(route),
 btn:(text,action,icon,style,attrs)=>`<button ${attrs}>${text}</button>`,chip:label=>`<span>${label}</span>`,
 equipmentCatalog:()=>[],filters:()=>({}),select:()=>'',fleetOptions:ids=>ids,
 filtersForm:()=>'',financeRecords:()=>'<p>Lançamentos de materiais</p>',page:()=> 'costs',go:route=>ctx.routes.push(route),
 tvSection:(name,body)=>`<div data-tv="${name}">${body}</div>`});
vm.runInContext(portion('const FINANCE_SECTIONS=','function financeActivity(')+portion('function costExceptions(','async function paintCostReviewCount('),ctx);
assert.match(vm.runInContext('costExceptions({})',ctx),/Conferir O.S./);
vm.runInContext("goFinanceCosts('conferir-os')",ctx);
assert.deepEqual(ctx.routes,['finance']);
assert.match(vm.runInContext('finance()',ctx),/id="finance-cost-order-review"/);
for(const change of [{admin:false},{financeGrant:false},{pages:['costs']},{tvMode:true}]){
 Object.assign(ctx,{admin:true,financeGrant:true,pages:['finance','costs'],tvMode:false},change);
 assert.doesNotMatch(vm.runInContext('costExceptions({})',ctx),/Conferir O.S./);
 assert.doesNotMatch(vm.runInContext('finance()',ctx),/finance-cost-order-review/);
}
Object.assign(ctx,{admin:true,financeGrant:true,pages:['finance'],tvMode:false});
assert.match(vm.runInContext('finance()',ctx),/finance-cost-order-review/);
assert.doesNotMatch(vm.runInContext('costExceptions({})',ctx),/Conferir O.S./);

const requests=[];
const cache=vm.createContext({data:{snapshot:[1]},api:()=>new Promise(resolve=>requests.push(resolve))});
vm.runInContext(portion('const COST_TTL=','const signedMoney='),cache);
const older=cache.costData();
vm.runInContext('costRead=null;costReadGeneration++;',cache);
const current=cache.costData();
requests[1]('ranking atualizado');
await current;
requests[0]('ranking anterior');
await older;
assert.equal(await cache.costData(),'ranking atualizado');
assert.equal(requests.length,2);
console.log('Conferência de O.S.: valores, histórico, decisões versionadas, atalhos, permissões e atualização do ranking verificados.');
