import assert from 'node:assert/strict';
import {exceptions,exceptionPanel} from '../static/exception-center.js';
const data={tasks:[{id:'A|1',fleet:'A'}],actual:{'A|1':{status:'Em andamento',block:'Peça'}},routine_orders:[{fleet:'B',stages:[{status:'Em andamento',impediment:'Material'},{status:'Encerrada',exit_pending:true}]}],box_positions:{A:{box:'M'},C:{box:'E',inferred:true}},scope:true};
const rows=exceptions(data);assert.equal(rows.filter(r=>r.type==='Impedimento').length,2);assert.equal(rows.filter(r=>r.type==='Box sem execução identificada').length,1);assert.ok(!rows.some(r=>r.fleet==='C'));
assert.ok(!exceptionPanel(data,false).includes('data-action='));assert.ok(exceptionPanel(data,true).includes('data-action="fleet-drawer"'));
assert.ok(!exceptions({...data,routine_orders:undefined}).some(r=>r.type==='Box sem execução identificada'));
console.log('Central de exceções: escopo, deduplicação e ações verificados.');
