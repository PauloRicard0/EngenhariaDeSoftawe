// Decisão do dia (12.6): três listas a partir do estado carregado, sem consulta nova.
import assert from 'node:assert/strict';
import {dayBrief} from '../static/day-brief.js';

const data = {
  tasks: [{id: 'A|1', fleet: 'A', stage: '1'}, {id: 'B|1', fleet: 'B', stage: '1'}],
  actual: {'A|1': {status: 'Em andamento', people: ['P1'], block: 'Aguardando peça', block_scope: 'partial'}},
  box_positions: {A: {box: 'BOX1'}},
  box_pending_exits: [{fleet: 'C', box: 'BOX2', overdue: true}, {fleet: 'D', box: 'BOX2', overdue: false}],
  box_queue: {BOX3: [{fleet: 'B', ready: false}, {fleet: 'E', ready: true, late: true}], BOX4: []},
  config: {resources: {people: [{id: 'P1'}, {id: 'P2'}, {id: 'P3'}], absences: [{person: 'P3', start: '2026-11-26', end: '2026-11-27'}]}},
  routine_orders: [],
};
const brief = dayBrief(data, {today: '2026-11-26', late: ['A'], boxName: id => 'Box ' + id});
assert.deepEqual(brief.impediments.map(i => i.fleet), ['A']);
assert.deepEqual(brief.exits.map(e => e.fleet), ['C'], 'só a retirada que passou do prazo');
assert.deepEqual(brief.free.map(p => p.id), ['P2'], 'P1 em execução, P3 ausente');
assert.deepEqual(brief.entries.map(([box, item]) => [box, item.fleet]), [['BOX3', 'E']]);
assert.match(brief.html, /Decisão do dia/);
assert.match(brief.html, /#frota=C/);
assert.match(brief.html, /1 frota\(s\) com etapa vencida/);
const noDemand = dayBrief({...data,box_pressure:{}},{today:'2026-11-26'});
assert.deepEqual(noDemand.entries, []);
const paused = dayBrief({...data,actual:{'A|1':{...data.actual['A|1'],paused:true}}},{today:'2026-11-26'});
assert.deepEqual(paused.free.map(p=>p.id), ['P1','P2']);
console.log('Decisão do dia: impedimentos, retiradas, executantes livres e próximas entradas conferidos.');
