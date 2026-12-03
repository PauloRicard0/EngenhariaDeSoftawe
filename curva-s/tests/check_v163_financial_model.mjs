import assert from 'node:assert/strict';
import {financialCurve,financialSnapshot} from '../static/financial-model.js';
import {physicalTableRows} from '../static/physical-chart.js';
const fleets=new Map([['1',{group:'Grupo A'}],['2',{group:'Grupo B'}],['3',{group:'Grupo A'}]]);
const line=(fleet,total,day,kind='item')=>[fleet,'OS','item','Sistema',1,total,total,'',day,kind];
const payload={today:'2026-12-02',plan:{1:1000,2:0},planned_days:{1:{'2026-12-01':100,'2026-12-03':900}},real_days:{1:{'2026-12-01':[120,10],'2026-12-03':[200,0]},2:{'2026-12-02':[0,25]},3:{'2026-12-01':[15,0]}},
 lines:[line('1',120,'2026-12-01'),line('1',200,'2026-12-03'),line('1',40,''),line('1',10,'2026-12-01','manual'),line('2',25,'2026-12-02'),line('3',15,'2026-12-01'),line('99',1000,'2026-12-01')],
 source_summary:{records:[{fleet:'1',day:'2026-12-01',cents:1000,disposition:'additional'},{fleet:'1',day:'2026-12-03',cents:8000,disposition:'additional'},{fleet:'1',day:'',cents:4000,disposition:'additional'},{fleet:'1',day:'2026-12-01',cents:5000,disposition:'pending'},{fleet:'1',day:'2026-12-03',cents:6000,disposition:'pending'},{fleet:'1',day:'2026-12-01',cents:12000,disposition:'duplicate'},{fleet:'99',day:'2026-12-01',cents:3000,disposition:'pending'}]}};
const s=financialSnapshot(payload,fleets);
assert.equal(s.cut,'2026-12-02');assert.equal(s.hasReference,true);assert.equal(s.planned,100);assert.equal(s.real,170);assert.equal(s.budget,1000);
assert.equal(s.deviation,55);assert.equal(s.deviationPercent,55);assert.equal(s.manual,10);assert.equal(s.imported,160,'Importado acompanha o corte, inclusive a evolução de saldos');
assert.equal(s.undated,40);assert.equal(s.remaining,805);assert.equal(s.pending,50);assert.equal(s.pendingCount,1);
assert.equal(s.manual+s.imported,s.real,'Fontes conciliadas somam o realizado datado sem duplicar');
assert.equal(s.unplannedReal,15,'Realizado de frota sem referência continua visível e identificado');
assert.equal(s.groups.find(g=>g.label==='Grupo A').unplannedReal,15,'Grupo misto também informa referência parcial');
assert.deepEqual(s.groups.map(g=>[g.label,g.planned,g.real,g.deviation]),[['Grupo A',100,145,30],['Grupo B',0,25,25]]);
assert.equal(s.groups.find(g=>g.label==='Grupo B').share,null,'Plano zero não divide por zero');
const earlier=financialSnapshot(payload,fleets,'2026-11-30');assert.equal(earlier.real,0);assert.equal(earlier.planned,0);assert.equal(earlier.manual,0);assert.equal(earlier.imported,0);assert.equal(earlier.deviationPercent,null);
const future=financialSnapshot(payload,fleets,'2026-12-03');assert.equal(future.planned,1000);assert.equal(future.real,370);assert.equal(future.deviation,-645);assert.equal(future.deviationPercent,-64.5);assert.equal(future.pending,110);
const served={...payload,cut_totals:{
  1:{budget:1000,planned:100,real:130},2:{budget:0,planned:0,real:25},3:{budget:null,planned:0,real:15}
}};
assert.deepEqual(financialSnapshot(served,fleets),s,'Painel usa o mesmo acumulado por frota dos relatórios no corte atual');
assert.deepEqual(financialSnapshot(served,fleets,'2026-12-03'),future,'Consulta de outro corte preserva as séries diárias');
const zero=financialSnapshot(payload,new Map([['2',{group:'Grupo B'}]]));assert.equal(zero.hasReference,true);assert.equal(zero.planned,0);assert.equal(zero.deviation,25);assert.equal(zero.deviationPercent,null);
const noBase=financialSnapshot({...payload,plan:{}},fleets);assert.equal(noBase.hasReference,false);assert.equal(noBase.deviation,null);assert.equal(noBase.deviationPercent,null);assert.equal(noBase.remaining,null);assert.ok(noBase.groups.every(g=>g.deviation===null&&g.share===null));
const scoped=financialSnapshot(payload,new Map([['1',{group:'Grupo A'}]]));assert.equal(scoped.real,130);assert.equal(scoped.pendingCount,1);
const comparable=financialCurve(payload,fleets);
const total=financialCurve(payload,fleets,{scope:'total'});
assert.equal(comparable.comparable,true);
assert.equal(comparable.real['2026-12-01'],130);
assert.equal(total.comparable,false);
assert.deepEqual(total.planned,{});
assert.equal(total.real['2026-12-01'],145);
assert.equal(total.real['2026-12-03'],undefined,'A série de realizado usa o mesmo corte dos indicadores');
const planRows=[{fleet:'1',start:'2026-11-01T07:30',end:'2027-01-16T00:00'},
 {fleet:'3',start:'2026-11-02T07:30',end:'2026-12-19T16:30'},
 {fleet:'99',start:'2026-01-01',end:'2027-12-31'},
 {fleet:'1',start:'2026-10-01',end:'2027-08-01',outside:true}];
const fromPlan=financialCurve(payload,fleets,{planRows}),totalFromPlan=financialCurve(payload,fleets,{planRows,scope:'total'});
assert.deepEqual(fromPlan.horizon,{from:'2026-11-01',to:'2027-01-15'});
assert.deepEqual(totalFromPlan.horizon,fromPlan.horizon);
const totalPeriods=physicalTableRows(totalFromPlan,payload.today,'daily');
assert.equal(totalPeriods[0][0],'2026-11-01');
assert.deepEqual(totalPeriods.at(-1),['2027-01-15','2027-01-15',0,null]);
assert.deepEqual(fromPlan.planned,comparable.planned,'O horizonte não redistribui o orçamento');
const earlierCost={...payload,real_days:{...payload.real_days,3:{'2026-10-10':[15,0]}}};
assert.equal(financialCurve(earlierCost,fleets,{planRows}).horizon.from,'2026-10-10','Os dois escopos preservam o eixo quando existem custos anteriores ao plano');
console.log('V16.3 curva S financeira: corte comum, desvio R$/%, zero/sem base, conciliação, valores sem data e escopo de grupos: OK');
