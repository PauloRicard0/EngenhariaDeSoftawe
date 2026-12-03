// Cálculos das etapas de uma frota (static/fleet-stages.js), sem navegador:  node tests/check_fleet_stages_logic.mjs
import assert from 'node:assert/strict';
import {STAGE_VIEWS, defaultView, fleetHours, fleetStartInfo, stageCounts, stageList, viewName} from '../static/fleet-stages.js';

const rows = [
  {id: 'F|1', stage: '1', backlog: 20, pct: 100, status: 'Encerrada', start: '2026-11-02T07:30', end: '2026-11-02T14:30'},
  {id: 'F|2', stage: '2', backlog: 30, pct: 40, status: 'Em andamento', start: '2026-11-02T14:30', end: '2026-11-03T11:30'},
  {id: 'F|10', stage: '10', backlog: 10, pct: 0, status: 'Não iniciada', start: '2026-11-05T07:30', end: '2026-11-05T14:30'},
  {id: 'F|3', stage: '3', backlog: 20, pct: 0, status: 'Não iniciada', start: '2026-11-03T12:30', end: '2026-11-04T09:30'},
];
const rules = {
  isDone: row => row.status === 'Encerrada',
  isRunning: row => row.status === 'Em andamento',
  isLate: row => row.end < '2026-11-04T12:00',
};

// Visões: pendentes abre primeiro; sem pendentes, as realizadas.
assert.deepEqual(STAGE_VIEWS.map(([id]) => id), ['open', 'done', 'late', 'all']);
const counts = stageCounts(rows, rules);
assert.deepEqual(counts, {all: 4, done: 1, open: 3, late: 2});
assert.equal(defaultView(counts), 'open');
assert.equal(defaultView({all: 2, done: 2, open: 0, late: 0}), 'done');
assert.equal(defaultView({all: 0, done: 0, open: 0, late: 0}), 'all');
assert.equal(viewName('late'), 'late');
assert.equal(viewName('qualquer'), 'all');

// Ordem: números das etapas em ordem natural (10 depois de 3), em execução primeiro nas pendentes.
const ids = view => stageList(rows, view, rules).map(row => row.id);
assert.deepEqual(ids('all'), ['F|1', 'F|2', 'F|3', 'F|10']);
assert.deepEqual(ids('done'), ['F|1']);
assert.deepEqual(ids('open'), ['F|2', 'F|3', 'F|10'], 'a etapa em execução vem primeiro');
assert.deepEqual(ids('late'), ['F|2', 'F|3'], 'vencida é pendente com prazo vencido, o prazo mais antigo primeiro');
assert.equal(rows[0].id, 'F|1', 'a lista de entrada não é reordenada');

// Horas: etapa concluída conta inteira, as outras pelo percentual apontado.
const hours = fleetHours(rows, rules);
assert.equal(hours.total, 80);
assert.equal(hours.done, 20 + 12);
assert.equal(hours.left, 48);
assert.equal(Math.round(hours.pct), 40);
assert.deepEqual(fleetHours([], rules), {total: 0, done: 0, left: 0, pct: 0});
assert.equal(fleetHours([{backlog: 10, pct: 150, status: 'Em andamento'}], rules).done, 10, 'percentual acima de 100 não passa do backlog');
assert.equal(fleetHours([{backlog: 10, pct: -5, status: 'Em andamento'}], rules).done, 0);

// O início da frota só entra em atraso enquanto a execução ainda não começou.
assert.deepEqual(fleetStartInfo('', '2027-01-18', false), {tone:'muted',note:''});
assert.equal(fleetStartInfo('2027-01-19T07:30', '2027-01-18', false).note, 'Falta 1 dia');
assert.equal(fleetStartInfo('2027-01-21T07:30', '2027-01-18', false).note, 'Faltam 3 dias');
assert.equal(fleetStartInfo('2027-01-18T07:30', '2027-01-18', false).tone, 'today');
assert.equal(fleetStartInfo('2027-01-18T07:30', '2027-01-18', false, true).note, 'Horário de início vencido');
assert.equal(fleetStartInfo('2027-01-17', '2027-01-18', false).note, 'Atraso de 1 dia');
assert.equal(fleetStartInfo('2027-01-15', '2027-01-18', false).note, 'Atraso de 3 dias');
assert.equal(fleetStartInfo('2027-01-15', '2027-01-18', true).note, 'Início registrado');

console.log('check_fleet_stages_logic: todos os testes passaram');
