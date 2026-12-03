import assert from 'node:assert/strict';
import {mountReliability,mountReliabilityTv,groupAvailabilityPanel} from '../static/reliability.js';
import {fleetPageCount,fleetPanel,fleetPresentation} from '../static/reliability-bars.js';
import {defaultReliabilityTvFilters,RELIABILITY_DEFAULT_PRESET,RELIABILITY_TV_PAGES} from '../static/reliability-context.js';
import {contrastInk,layoutCss} from '../static/layout.js';

const fleets=Array.from({length:23},(_,i)=>({equipment:'F'+String(i+1).padStart(2,'0'),availability:60+i}));
const report={period:{start:'2026-09-04',end:'2026-12-02'},target:90,availability:84,mtbf:500,mttr:4,failures:2,open_failures:1,
 groups:[{name:'Alto',availability:95,equipment:2,registered:2},{name:'Baixo',availability:80,equipment:1,registered:2},{name:'Sem base',availability:null,equipment:0,registered:1}],
 months:[{month:'2026-11',availability:84,mtbf:500,mttr:4}],fleet_availability:[...fleets,{equipment:'Sem cobertura',availability:null}],
 rankings:{availability:fleets.slice(0,10)},distribution:[],quality:{overlapping_equipment:0,overlap_hours:0},registered:24,equipment:23,inactive:0,no_stop:0};
const payload={report,total:20,settings:{failure:['falha'],downtime:['falha'],motive_categories:{Manutenção:'falha',Anterior:'preventiva'},target_availability:90},categories:[['falha','Falha'],['preventiva','Preventiva']],motives:[{motive:'Manutenção',category:'falha',count:2,override:true}]};
function host(section){
 const listeners=new Map();let html='',details=[];
 return {dataset:section?{relTv:section}:{},isConnected:true,listeners,
  set innerHTML(value){html=value;details=[...value.matchAll(/<details\b[^>]*data-rel-disclosure="([^"]+)"[^>]*>/g)].map(match=>({dataset:{relDisclosure:match[1]},open:/\bopen\b/.test(match[0])}));},get innerHTML(){return html;},
  setAttribute(){},removeAttribute(){},addEventListener(type,fn){listeners.set(type,fn);},querySelector(){return null;},querySelectorAll(selector){return selector==='[data-rel-disclosure]'?details:[];},
  async click(selector,dataset){return listeners.get('click')({target:{closest:key=>key===selector?{dataset}:null}});},details:()=>details};
}
const requests=[],api=async(path,body)=>{
 requests.push([path,body]);
 return body.criteria_preview?{before:report,after:report}:payload;
};
const web=host();await mountReliability(web,{api,can:()=>false,isAdmin:()=>false});
assert.equal(requests[0][1].preset,RELIABILITY_DEFAULT_PRESET);
assert.equal(defaultReliabilityTvFilters().preset,RELIABILITY_DEFAULT_PRESET);
const top=web.innerHTML.indexOf('rel-model-kpis'),detail=web.innerHTML.indexOf('class="panel rel-detail"');
assert.ok(top>=0&&top<detail,'Essenciais precedem detalhes recolhidos');
for(const text of ['Disponibilidade','Meta 90%','6 p.p. abaixo','MTBF','MTTR','Quantidade de falhas','Calendário · 24 h/dia ativo'])assert.ok(web.innerHTML.includes(text),text);
assert.doesNotMatch(web.innerHTML,/data-rel-settings/,'Sem permissão não mostra formulário de critérios');
const charts=web.details().find(item=>item.dataset.relDisclosure==='charts');charts.open=true;
await web.click('[data-rel-page]',{relPage:'1'});
assert.ok(web.details().find(item=>item.dataset.relDisclosure==='charts').open,'Paginar mantém detalhamento aberto');
assert.match(web.innerHTML,/11–20 de 23 · Página 2\/3/);
await web.click('[data-rel-page]',{relPage:'2'});
assert.match(web.innerHTML,/21–23 de 23 · Página 3\/3/);
assert.ok(web.details().find(item=>item.dataset.relDisclosure==='charts').open);
const remount=host();await mountReliability(remount,{api,can:()=>false,isAdmin:()=>false});
assert.ok(remount.details().find(item=>item.dataset.relDisclosure==='charts').open,'Estado sobrevive atualização do pai');

assert.equal(fleetPageCount(report),3);assert.match(fleetPanel(report,false,99),/Página 3\/3/);
const tv=host('rel_fleets'),top10=host('reliability_critical');
const sections=Object.values(RELIABILITY_TV_PAGES).flat().map(({key})=>host(key));
await mountReliabilityTv([tv,top10,...sections],{api});
assert.equal(requests.at(-1)[1].preset,requests[0][1].preset,'TV e web usam mesma janela padrão');
assert.equal((tv.innerHTML.match(/data-rel-fleet-page=/g)||[]).length,3);
for(const fleet of fleets)assert.equal((tv.innerHTML.match(new RegExp('>'+fleet.equipment+'<','g'))||[]).length,1,'Frota da TV aparece uma única vez');
assert.equal((top10.innerHTML.match(/class="rel-col"/g)||[]).length,10,'Ranking permanece Top 10');
assert.doesNotMatch(fleetPresentation(report),/data-rel-page=/,'TV recebe páginas completas, sem botões');
assert.match(tv.innerHTML,/Últimos 90 dias/);
const displays={reliability:'rel-model-kpis',rel_availability_monthly:'rel-monthly',rel_groups:'rel-group-availability',
 rel_groups_monthly:'rel-model-groups',rel_times:'rel-monthly-mtbf',rel_mttr:'rel-monthly-mttr',
 rel_story_investigate:'rs-systems',rel_story_fleets:'Frotas para investigação'};
for(const section of sections){
 const kind=section.dataset.relTv;
 assert.ok(section.innerHTML.includes(displays[kind]),kind);
 assert.match(section.innerHTML,/Últimos 90 dias/);
 for(const [other,selector] of Object.entries(displays)){
  if(kind!==other && !selector.startsWith('rel-monthly'))assert.ok(!section.innerHTML.includes(selector),`${kind} também renderizou ${other}`);
 }
}
assert.doesNotMatch(sections.find(s=>s.dataset.relTv==='rel_times').innerHTML,/rel-monthly-mttr/);
assert.doesNotMatch(sections.find(s=>s.dataset.relTv==='rel_mttr').innerHTML,/rel-monthly-mtbf/);
const groups=groupAvailabilityPanel(report);
assert.ok(groups.indexOf('>Baixo</button>')<groups.indexOf('>Alto</button>'));
assert.match(groups,/−10 p.p.|-10 p.p./);assert.match(groups,/\+5 p.p./);assert.match(groups,/Sem exposição/);assert.match(groups,/left:90%/);

const admin=host();await mountReliability(admin,{api,can:()=>true,isAdmin:()=>false});
assert.match(admin.innerHTML,/data-rel-motive="0"/);
assert.match(admin.innerHTML,/value="falha" selected/);
const review={innerHTML:'',querySelector(){return null;}};
const form={elements:{alias_falha:{value:''},alias_preventiva:{value:''},target_availability:{value:'90'},coverage_start:{value:''},coverage_end:{value:''},fleet_periods:{value:''}},
 isConnected:true,removeAttribute(){},closest(){return this;},querySelector(selector){return selector==='[data-rel-criteria-review]'?review:null;},querySelectorAll(selector){return selector==='[data-rel-motive]'?[{dataset:{relMotive:'0'},value:''}]:selector.includes('failure')?[{value:'falha'}]:selector.includes('downtime')?[{value:'falha'}]:[];}};
await admin.listeners.get('submit')({target:form,preventDefault(){}});
assert.match(review.innerHTML,/Confirmar e salvar critérios/);
assert.equal(requests.some(([path])=>path==='reliability-settings'),false,'A prévia dos critérios não grava');
await admin.listeners.get('submit')({target:form,preventDefault(){},submitter:{hasAttribute:name=>name==='data-rel-commit-criteria'}});
const saved=requests.find(([path])=>path==='reliability-settings')[1].settings;
assert.deepEqual(saved.motive_categories,{Anterior:'preventiva'},'Automático remove só a regra selecionada, preserva as demais');

const luminance=hex=>{const raw=hex.slice(1),values=[0,2,4].map(i=>parseInt(raw.slice(i,i+2),16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);return .2126*values[0]+.7152*values[1]+.0722*values[2];};
for(let r=0;r<256;r+=17)for(let g=0;g<256;g+=17)for(let b=0;b<256;b+=17){const color='#'+[r,g,b].map(n=>n.toString(16).padStart(2,'0')).join(''),ink=contrastInk(color),a=luminance(color),z=luminance(ink),ratio=(Math.max(a,z)+.05)/(Math.min(a,z)+.05);assert.ok(ratio>=4.5,`${color} / ${ink}: ${ratio}`);}
const css=layoutCss({preset:'maity',colors:{accent:'#ffff00',header:'auto',sidebar:'auto'},font:{family:'segoe',size:14,weight:600},icons:'md',density:'compact',radius:8,shadow:'soft'});
assert.match(css,/--btn-h:36px/);assert.match(css,/--on-accent:#101820/);
console.log('Confiabilidade: KPIs, estado/paginação, painéis separados na TV, frotas/Top 10, classificação e contraste: OK');
