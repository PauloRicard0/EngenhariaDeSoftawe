import assert from 'node:assert/strict';
import {completedFleets,completionRange,groupCompletedFleets} from '../static/completed.js';

const row=(fleet,end,plan='2026-11-20T14:00:00',extra={})=>({fleet,actual_end:end,backlog:4,
 status:'Encerrada',os:'OS-502',end:plan,...extra});
const rows=[
 row('10','2026-11-19T08:30'),row('10','2026-11-20T14:00',undefined,{group:'Máquinas',sector:'Mecânica'}),
 row('11','2026-11-20T15:30',undefined,{group:'Máquinas'}),
 row('12','2026-11-20',''),
 row('13','2026-11-20'),row('13','',undefined,{status:'Em andamento'}),
 row('14','2027-01-01'),
 row('15','2026-11-20'),
];
const results=completedFleets(rows,r=>r.status==='Encerrada'&&r.actual_end&&r.actual_end<='2026-11-24');
assert.deepEqual(results.map(r=>r.fleet),['11','10','12','15']);
assert.deepEqual(results.map(r=>r.timing),['late','on-time','unknown','on-time']);
assert.equal(results[1].end,'2026-11-20T14:00');
assert.equal(results[1].stages,2);
assert.equal(results[1].backlog,8);
assert.deepEqual(results[1].orders,['OS-502']);
assert.deepEqual(results[1].sectors,['Mecânica']);
assert.deepEqual(groupCompletedFleets(results).map(([group,entries])=>[group,entries.map(entry=>entry.fleet)]),
 [['Máquinas',['11','10']],['Sem grupo',['12','15']]]);
console.log('Encerramento, prazo, agrupamento, horas, OS e exclusão de etapas pendentes conferidos.');

// Uma rotina encerrada não torna a frota finalizada e uma rotina aberta não impede a conclusão da reforma.
const mixed=[row('R','2026-11-20'),row('R','',undefined,{status:'Em andamento',routine:{type:'Corretiva'}}),row('C','2026-11-20',undefined,{type:'Corretiva'}),row('P','2026-11-20',undefined,{type:'Preventiva'}),row('X','2026-11-20',undefined,{type:'Reforma'}),row('X','',undefined,{status:'Em andamento',type:'Reforma'})];
assert.deepEqual(completedFleets(mixed,r=>r.status==='Encerrada'&&!!r.actual_end).map(r=>r.fleet),['R']);
console.log('Modalidades de rotina excluídas do indicador de conclusão de reforma.');

assert.deepEqual(completionRange({},'2026-01-02'),{from:'2025-12-04',to:'2026-01-02'});
assert.deepEqual(completionRange({period:'all',from:'2026-01-01',to:'2026-01-02'},'2026-01-02'),{from:'',to:''});
assert.deepEqual(completionRange({period:'custom',to:'2026-01-02'},'2026-01-02'),{from:'',to:'2026-01-02'});
console.log('Recorte inicial de 30 dias, todo o período e intervalo personalizado conferidos.');
