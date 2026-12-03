// Cálculos da fila por box (static/box-queue.js), sem navegador:  node tests/check_box_queue_logic.mjs
import assert from 'node:assert/strict';
import {DAY_MINUTES, officeTime, plannedBoxHandoffs, queueLevel, releasedFor, summarize, totals, waitText, waitingFleet} from '../static/box-queue.js';

const NOW = officeTime('2026-11-23T08:00');
const day = n => n * DAY_MINUTES;

// Tempos: sem fuso, vale o horário do escritório (UTC-03).
assert.equal(officeTime('2026-11-23T08:00'), Date.parse('2026-11-23T11:00:00Z'));
assert.equal(officeTime('2026-11-23T08:00:00-03:00'), officeTime('2026-11-23T08:00'));
assert.ok(Number.isNaN(officeTime('')));

assert.equal(waitText(0), '0 min');
assert.equal(waitText(40), '40 min');
assert.equal(waitText(110), '1 h 50 min');
assert.equal(waitText(120), '2 h');
assert.equal(waitText(day(19) + 19 * 60), '19 d 19 h');
assert.equal(waitText(day(12)), '12 d');
assert.equal(waitText(-5), '0 min');

// Frota liberada antes do planejado (a lavagem antecipou): espera, mas não está atrasada.
const early = waitingFleet({fleet: '2004', planned_id: '2004|2', planned_start: '2026-12-02T12:30', released_at: '2026-11-11T10:00', early: true, late: false, hours: 34.5}, NOW);
assert.equal(early.late, false);
assert.equal(early.early, true);
assert.equal(early.minutes, day(11) + 22 * 60, 'a espera conta desde a liberação');
assert.equal(early.behind, 0);

// Atrasada e liberada: espera desde a liberação, atraso desde o início planejado.
const late = waitingFleet({fleet: '1953', planned_start: '2026-11-03T11:30', released_at: '2026-11-04T09:00', early: false, late: false, hours: 38.5}, NOW);
assert.equal(late.late, true, 'o relógio da tela decide se já passou do início planejado');
assert.equal(late.early, false);
assert.equal(late.minutes, day(18) + 23 * 60);
assert.equal(late.behind, day(19) + 20 * 60 + 30);

// Sem liberação conhecida (etapa sem predecessoras): a espera é o atraso sobre o início planejado.
const plain = waitingFleet({fleet: 'X', planned_start: '2026-11-22T08:00', late: true}, NOW);
assert.equal(plain.minutes, day(1));
assert.equal(plain.hours, 0);

// Atraso marcado pelo servidor, mas o início planejado já passou no relógio local: vira atrasada e deixa de ser antecipada.
const turned = waitingFleet({fleet: 'Y', planned_start: '2026-11-23T07:00', released_at: '2026-11-20T08:00', early: true}, NOW);
assert.deepEqual([turned.late, turned.early], [true, false]);

// Nível: por quantidade de frotas ou pela espera da mais antiga.
const limits = {queue_fleets: 3, queue_days: 5};
assert.equal(queueLevel(1, 60, limits), 'queue');
assert.equal(queueLevel(2, day(4), limits), 'queue');
assert.equal(queueLevel(3, 60, limits), 'high');
assert.equal(queueLevel(1, day(5), limits), 'high');
assert.equal(queueLevel(1, day(5) - 1, limits), 'queue');
assert.equal(queueLevel(3, 0, {}), 'high', 'sem metas, valem os padrões');

// Resumo por box, do mais pressionado ao menos.
const pressure = {
  LUB: {capacity: 2, occupants: ['7'], waiting: [{fleet: '2004', planned_id: '2004|2', planned_start: '2026-12-02T12:30', released_at: '2026-11-21T08:00', early: true, hours: 20}]},
  PRI: {capacity: 1, occupants: ['1950'], waiting: [
    {fleet: '1954', planned_id: '1954|2', planned_start: '2026-11-03T11:30', released_at: '2026-11-04T09:00', hours: 38.5, late: true},
    {fleet: '1953', planned_id: '1953|2', planned_start: '2026-11-03T11:30', released_at: '2026-11-04T08:00', hours: 38.5, late: true},
    {fleet: '2004', planned_id: '2004|2', planned_start: '2026-12-02T12:30', released_at: '2026-11-11T10:00', early: true, hours: 34.5}]},
  CAL: {capacity: 1, occupants: ['5'], waiting: [{fleet: '77', planned_id: '77|2', planned_start: '2026-11-20T08:00', released_at: '2026-11-22T08:00', hours: 10, late: true}]},
  SEM: {capacity: 1, occupants: [], waiting: []},
};
const boxes = summarize(pressure, limits, NOW);
assert.deepEqual(boxes.map(box => box.box), ['PRI', 'CAL', 'LUB'], 'box sem frota esperando fica fora; fila alta, depois com fila, depois vaga livre');
const pri = boxes[0];
assert.equal(pri.level, 'high');
assert.equal(pri.count, 3);
assert.deepEqual(pri.waiting.map(entry => entry.fleet), ['1953', '1954', '2004'], 'a espera mais longa vem primeiro');
assert.equal(pri.late, 2);
assert.equal(pri.early, 1);
assert.equal(pri.hours, 111.5);
assert.equal(pri.free, 0);
assert.equal(pri.oldest, pri.waiting[0].minutes);
assert.equal(boxes[1].level, 'queue');
assert.equal(boxes[2].level, 'open', 'sobra vaga no box: falta registrar a entrada, não é fila');
assert.equal(boxes[2].free, 1);

// Totais não contam a mesma frota duas vezes (2004 espera por dois boxes).
const sum = totals(boxes);
assert.deepEqual([sum.boxes, sum.high, sum.fleets], [3, 1, 4]);
assert.equal(sum.hours, 121.5, 'a frota 2004 entra uma vez, com as horas dela');
assert.equal(sum.oldest, pri.oldest);
assert.deepEqual(totals([]), {boxes: 0, high: 0, fleets: 0, hours: 0, oldest: 0});
assert.deepEqual(summarize(undefined, limits, NOW), []);

// Consulta por frota e por atividade.
assert.equal(releasedFor(pressure, '2004', NOW).box, 'PRI', 'vale a espera mais longa entre os boxes');
assert.equal(releasedFor(pressure, '2004', NOW, '2004|2').planned_id, '2004|2');
assert.equal(releasedFor(pressure, '2004', NOW, '2004|9'), null);
assert.equal(releasedFor(pressure, '9999', NOW), null);
assert.equal(releasedFor(undefined, '2004', NOW), null);

console.log('check_box_queue_logic: todos os testes passaram');

// A frota só recebe explicação de passagem se todas as vagas estavam ocupadas antes da entrada.
const stays = [
  {fleet:'A',box:'P',start:'2027-04-05T07:30',end:'2027-04-06T13:30'},
  {fleet:'B',box:'P',start:'2027-04-05T08:30',end:'2027-04-06T14:30'},
  {fleet:'C',box:'P',start:'2027-04-06T13:30',end:'2027-04-07T09:30'},
];
const last = {fleet:'A',box:'P',resource:'Principal',end:stays[0].end,sector:'Borracharia'};
const handoffPlan = {stays,rows:[last],resources:{boxes:[{id:'P',capacity:2}]}};
const handoffs = plannedBoxHandoffs(handoffPlan);
assert.equal(handoffs.size,1);
assert.equal(handoffs.get('C').entry,stays[2].start);
assert.equal(handoffs.get('C').occupants[0].stage,last);
assert.deepEqual(handoffs.get('C').occupants.map(row=>row.fleet),['A','B']);
handoffPlan.resources.boxes[0].capacity = 3;
assert.equal(plannedBoxHandoffs(handoffPlan).size,0);
