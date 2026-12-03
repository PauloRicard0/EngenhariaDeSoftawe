import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {RELIABILITY_DEFAULT_PRESET,defaultReliabilityTvFilters} from '../static/reliability-context.js';
const app=readFileSync(new URL('../static/app.js',import.meta.url),'utf8');
const extract=(a,b)=>app.slice(app.indexOf(a),app.indexOf(b,app.indexOf(a)));
let applied=0,rendered=0,closed=0,modalSubmit,modalBody;
let currentPage='curve',clock=true;
const ctx={
 RELIABILITY_DEFAULT_PRESET,defaultReliabilityTvFilters,page:()=>currentPage,tvMode:{preferences:{},playing:true},
 tvLayout:()=>({clock}),document:{},dialog:{open:true,close(){this.open=false;closed++;}},
 scopeRows:()=>[{group:'G',class:'C',sector:'M',fleet:'10'},{group:'H',class:'D',sector:'E',fleet:'20'}],
 data:{config:{equipment:[{group:'G'},{group:'H'}]}},unique:x=>[...new Set(x)],fleetOptions:x=>x,
 select:(_,name)=>`<select name="${name}"></select>`,input:()=>'',tvHold:()=>{},closeTvOptions:()=>{},
 modal:(_,inside,submit,run)=>{modalBody=inside;modalSubmit=run;},
 restartTvTimer:()=>{applied++;},render:()=>{rendered++;},sceneStop:null,
 btn:(label,action)=>`<button data-action="${action}">${label}</button>`,icon:()=>'',esc:s=>String(s)
};
vm.createContext(ctx);
vm.runInContext(extract('function tvControls(){','function nav(){')+extract('const TV_FILTER_KEYS=','function filterRows(rows){')+
 ';this.open=openTvFilters;this.note=tvFilterSummary;this.controls=tvControls;this.clear=clearTvFilters;this.count=tvFilterCount;',ctx);
assert.match(ctx.controls(),/<details class="tv-options">[\s\S]+data-action="tv-filters"/);
assert.match(ctx.controls(),/id="tv-last-update"/);
clock=false;
assert.doesNotMatch(ctx.controls(),/id="tv-last-update"/);
ctx.open();
assert.match(modalBody,/name="sector"/);
await modalSubmit({group:'G',fleet:'10',sector:'M',search:' 10 '});
assert.equal(ctx.count(),4);
assert.match(ctx.controls(),/Filtros \(4\)/);
assert.match(ctx.note('curve'),/Setor: <b>M/);
assert.equal(applied,1);
assert.equal(rendered,1);
assert.equal(closed,1);

currentPage='office';
assert.doesNotMatch(ctx.controls(),/data-action="tv-filters"/);
assert.equal(ctx.note('office'),'');
currentPage='costs';
assert.equal(ctx.count(),3);
ctx.open();
assert.doesNotMatch(modalBody,/name="sector"/);
await modalSubmit({group:'H'});
assert.match(ctx.note('costs'),/Grupo: <b>H/);
assert.match(ctx.note('curve'),/Setor: <b>M/);
ctx.clear();
assert.equal(ctx.count(),0);
currentPage='curve';
assert.equal(ctx.count(),1);
ctx.clear();
assert.equal(ctx.note('curve'),'');

currentPage='reliability';
ctx.open();
await modalSubmit({rel_preset:'7',rel_ex_0:'1'});
assert.equal(ctx.count(),2);
ctx.clear();
assert.equal(ctx.count(),0);
assert.match(app,/'tv-filters':openTvFilters/);
assert.match(app,/'tv-filters-clear':clearTvFilters/);
console.log('Filtros TV: abrir, aplicar, indicar e limpar os campos da tela, preservando o recorte nas demais.');
