import assert from 'node:assert/strict';
import {financialSnapshot} from '../static/financial-model.js';
import {financialLedger,financialLedgerCSV,financialFleetCSV,mountFinancialTraceability} from '../static/financial-traceability.js';
import {reliabilityAuditPanel,reliabilityMetricsCSV,reliabilityHistoryCSV} from '../static/reliability-audit.js';
import {csvCell} from '../static/csv.js';
const cells=row=>row.map(csvCell).join(';');
const fleets=new Map([['1',{group:'A',equipment:'Trator'}],['2',{group:'B',equipment:'Reboque'}]]);
const cut='2026-12-02',line=(fleet,os,amount,day,source='posting',item='Peça')=>[fleet,os,'Motor','P',item,1,amount,day?0:1,day,source];
const payload={today:cut,financial_baseline:{id:7,physical_id:3},plan:{1:100,2:200},planned_days:{1:{'2026-12-01':50,'2026-12-03':50},2:{'2026-12-02':200}},real_days:{1:{'2026-12-01':[65,0]},2:{'2026-12-02':[110,0]}},
 lines:[line('1','OS-1',60,'2026-12-01'),line('1','OS-1',5,'2026-12-01','manual'),line('1','OS-2',20,''),line('1','FUTURO',90,'2026-12-03'),line('2','OS-3',110,cut,'balance'),line('FORA','OS-SECRETA',999,cut)],
 source_summary:{records:[{fleet:'1',cents:500,day:'2026-12-01',disposition:'additional'},{fleet:'1',cents:6000,day:'2026-12-01',disposition:'duplicate'},{fleet:'1',cents:3000,day:cut,disposition:'pending'}]}};
const snapshot=financialSnapshot(payload,fleets);
assert.equal(snapshot.real,175);assert.equal(snapshot.planned,250);assert.equal(snapshot.deviation,-75);
assert.equal(snapshot.reconciliation.matches,true);assert.equal(snapshot.reconciliation.datedLines,175);assert.equal(snapshot.dispositions.duplicate,60);
assert.equal(snapshot.fleets.reduce((n,r)=>n+r.real,0),snapshot.real);
assert.equal(snapshot.groups.reduce((n,r)=>n+r.real,0),snapshot.real);
assert.equal(financialLedger(payload,fleets).length,4);
const csv=financialLedgerCSV(payload,fleets,{group:'A',fleet:'1',os:'OS-1'});
assert.equal(csv.split('\r\n').length,3);assert.ok(csv.includes(cells(['2026-12-02',7,3,'A','1','OS-1'])));
assert.doesNotMatch(csv,/OS-3|OS-SECRETA|FUTURO/);
const fleetCSV=financialFleetCSV(payload,new Map([['1',fleets.get('1')]]));assert.ok(fleetCSV.includes(cells([100,50,65,15,30])));assert.doesNotMatch(fleetCSV,/Reboque|OS-SECRETA/);
const escaped=financialLedgerCSV({...payload,lines:[line('1','=HYPERLINK("x")',1,cut,'posting','<script>x</script>')]},fleets);assert.match(escaped,/'=HYPERLINK/);
const listeners=new Map(),host={innerHTML:'',addEventListener:(k,v)=>listeners.set(k,v),querySelector:()=>({setAttribute(){},addEventListener(){}})};
mountFinancialTraceability(host,payload,fleets);assert.match(host.innerHTML,/Compar|Conferir valores/);assert.match(host.innerHTML,/O\.S\./);assert.doesNotMatch(host.innerHTML,/OS-SECRETA|FUTURO/);
listeners.get('click')({target:{closest:s=>s==='[data-financial-trace-fleet]'?{dataset:{financialTraceFleet:'1'}}:null}});
assert.match(host.innerHTML,/Realizado por O.S./);assert.doesNotMatch(host.innerHTML,/OS-3/);
const detailPayload={...payload,lines:[...payload.lines,line('1','OS-OUTRA',15,cut)],real_days:{...payload.real_days,1:{'2026-12-01':[65,0],[cut]:[15,0]}}};
mountFinancialTraceability(host,detailPayload,fleets);
listeners.get('click')({target:{closest:s=>s==='[data-financial-trace-fleet]'?{dataset:{financialTraceFleet:'1'}}:null}});
listeners.get('click')({target:{closest:s=>s==='[data-financial-trace-os]'?{dataset:{financialTraceOs:'OS-1'}}:null}});
const money=n=>n.toLocaleString('pt-BR',{style:'currency',currency:'BRL'});
assert.ok(host.innerHTML.includes('Subtotal da O.S. selecionada: datado '+money(65)));
assert.ok(host.innerHTML.includes('Total das frotas no recorte: realizado datado '+money(80)));

const balance={today:'2026-12-03',balance_mode:true,lines:[line('2','OS-B',150,'2026-12-03','balance')],
 real_days:{1:{'2026-12-01':[100,0],'2026-12-03':[-100,0]},2:{'2026-12-03':[150,0]}},
 balance_history:[{fleet:'2',os:'OS-B',links:[{batch:1,stamp:'2026-12-01T10:00',fleet:'1',stages:['1|A'],cents:10000},{batch:2,stamp:'2026-12-03T10:00',fleet:'2',stages:['2|A'],cents:15000}]}]};
const earlierLedger=financialLedger(balance,fleets,cut);assert.equal(earlierLedger.length,1);assert.equal(earlierLedger[0].fleet,'1');assert.equal(earlierLedger[0].amount,100);
assert.equal(financialSnapshot(balance,fleets,cut).reconciliation.matches,true);
const currentLedger=financialLedger(balance,fleets);assert.equal(currentLedger.length,1);assert.equal(currentLedger[0].fleet,'2');assert.equal(currentLedger[0].amount,150);
assert.equal(financialSnapshot(balance,fleets).reconciliation.matches,true);
assert.equal(financialLedger(balance,new Map([['1',fleets.get('1')]])).length,0,'Saldo transferido não permanece na frota anterior');
assert.equal(financialLedger(balance,fleets,'2026-11-30').length,0,'Não cria saldo antes da primeira observação');

const report={period:{start:'2026-03-01T00:00',end:'2026-03-03T00:00'},method_id:'calendar_24h',source:'imported_work_orders',target:80,availability:75,mtbf:30,mttr:13,failures:3,
 equipment_metrics:[{equipment:'A',group:'Tratores',exposure_hours:48,stopped:24,failures:3,closed_failures:2,availability:50,mtbf:8,mttr:13}],
 audit:{calculated_at:'2026-03-10T00:00',cutoff:'2026-03-03T00:00',source_orders:1,population:{registered:1,eligible:1,confirmed:1},coverage:{start:'2026-03-01',end:'2026-03-02'},order_disposition:{included:1},denominators:{exposure_hours:120,stopped_hours:30,operating_hours:90,failures:3,closed_failures:2,repair_hours:26}},
 history:[{os:'3',entered:'2026-03-02T20:00',closed:'2026-03-03T08:00',motive:'Falha',workshop:'Mecânica',open_at_cut:true,failure_counted:true,repair_counted:false,repair_hours:null,stopped_hours:4}]};
const audit=reliabilityAuditPanel(report);assert.match(audit,/90 h disponíveis \/ 120 h/);assert.match(audit,/26 h entre entrada e encerramento \/ 2/);assert.match(audit,/sem horímetro/);
const metrics=reliabilityMetricsCSV(report);assert.ok(metrics.includes(cells(['calendar_24h','imported_work_orders','Tratores','A',48,24,3,2,50,80,-30,8,13])));
const history=reliabilityHistoryCSV(report,'A');assert.ok(history.includes(cells(['Sim','Sim','Não',null,4])));
assert.doesNotMatch(reliabilityAuditPanel({...report,audit:{...report.audit,cutoff:'<script>x</script>'}}),/<script>/);
console.log('Rastreabilidade financeira e confiabilidade: mesmo corte, filtros, fontes, denominadores, exportações e escape: OK');
