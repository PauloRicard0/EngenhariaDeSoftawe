// Cálculos do painel de custos (static/costs.js), sem navegador:  node tests/check_costs_logic.mjs
import assert from 'node:assert/strict';
import {costStatus, curve, parseMoney, pareto, summarize, topItems} from '../static/costs.js';

// Situação frente ao planejado.
assert.equal(costStatus(50, 100), 'ok');
assert.equal(costStatus(90, 100), 'warn', '90% já é perto do limite');
assert.equal(costStatus(100, 100), 'warn', '100% exato ainda não é estouro');
assert.equal(costStatus(100.01, 100), 'over');
assert.equal(costStatus(10, 0), 'over', 'Orçamento aprovado zero com gasto positivo é excedido');
assert.equal(costStatus(0, 0), 'ok');
assert.equal(costStatus(10, null), 'none');

// Valores digitados em reais.
assert.equal(parseMoney('1.234,56'), 1234.56);
assert.equal(parseMoney('R$ 12.500'), 12500);
assert.equal(parseMoney('1234.5'), 1234.5);
assert.equal(parseMoney('0,5'), 0.5);
assert.equal(parseMoney(''), null);
assert.equal(parseMoney('   '), null);
for (const bad of ['abc', '-5', '12,345.6', '1,2,3', '1e5']) assert.ok(Number.isNaN(parseMoney(bad)), bad);

// Dados no formato do servidor: duas frotas com planejado, uma sem, e uma fora do recorte.
const data = {
  lines: [
    ['A', '1', 'MOTOR', '10', 'MOTOR X', 1, 600, 0], ['A', '2', 'FREIO', '11', 'FREIO Y', 2, 200, 1],
    ['A', '2', 'FREIO', '11', 'FREIO Y', 1, -50, 1],
    ['B', '3', 'MOTOR', '10', 'MOTOR X', 1, 1000, 0], ['C', '4', 'AR', '12', 'FILTRO', 1, 80, 1], ['Z', '5', 'MOTOR', '10', 'MOTOR X', 1, 9999, 0]],
  plan: {A: 1000, B: 800},
  planned_days: {A: {'2026-11-02': 400, '2026-11-03': 600}, B: {'2026-11-02': 800}},
  real_days: {A: {'2026-11-02': [600, 0], '2026-11-03': [150, 0]}, B: {'2026-11-03': [1000, 0]}, C: {'2026-11-03': [80, 0]}, Z: {'2026-11-03': [9999, 0]}},
  windows: {A: ['2026-11-02', '2026-11-03', 'real']},
};
const fleets = new Map([['A', {equipment: 'Trator', class: 'X', group: 'G'}], ['B', {}], ['C', {}]]);
const view = summarize(data, fleets);
assert.equal(view.totals.real, 1830, 'soma das frotas do recorte (Z fica de fora; o estorno abate)');
assert.equal(view.totals.planned, 1800);
assert.equal(view.totals.comparedReal, 1750, 'só as frotas com planejado entram na comparação');
assert.equal(view.totals.deviation, -50);
assert.equal(view.totals.withoutPlan, 1, 'C tem custo e não tem planejado');
assert.equal(view.totals.over, 1, 'B gastou 125% do planejado');
assert.equal(view.totals.warn, 0);
assert.equal(view.totals.estimated, 230, 'linhas sem data: 200 − 50 + 80');
assert.ok(Math.abs(view.totals.estimatedShare - 230 / 1830 * 100) < 1e-9);
assert.equal(view.totals.lines, 5);
assert.equal(view.totals.orders, 4);
assert.deepEqual(view.rows.map(row => row.fleet), ['B', 'A', 'C'], 'do maior realizado para o menor');
const rowA = view.rows.find(row => row.fleet === 'A');
assert.deepEqual([rowA.planned, rowA.real, rowA.deviation, rowA.status], [1000, 750, -250, 'ok']);
assert.equal(view.rows.find(row => row.fleet === 'C').status, 'none');

// Top 10: itens somam em todas as frotas e o estorno não entra no ranking.
assert.deepEqual(view.topItems.map(item => [item.label, item.total]), [['MOTOR X', 1600], ['FREIO Y', 150], ['FILTRO', 80]]);
assert.equal(view.topItems[0].fleets, 2);
assert.deepEqual(view.topFleets.map(row => row.fleet), ['B', 'A', 'C']);
assert.equal(topItems(new Map(Array.from({length: 15}, (_, i) => [i, {code: '', label: 'i' + i, total: i + 1, qty: 1, fleets: new Set(), orders: new Set(), system: ''}]))).length, 10);

// Pareto: ordenado, acumulado termina em 100% e ignora sistemas com total não positivo.
assert.deepEqual(view.pareto.map(item => item.system), ['MOTOR', 'FREIO', 'AR']);
assert.ok(Math.abs(view.pareto.at(-1).cumulative - 100) < 1e-9);
assert.equal(pareto(new Map([['X', -5], ['Y', 0]])).length, 0);

// Curva: inclui os custos datados de todas as frotas do recorte.
assert.equal(view.curve.comparable, true);
assert.deepEqual(view.curve.planned, {'2026-11-02': 1200, '2026-11-03': 600});
assert.deepEqual(view.curve.real, {'2026-11-02': 600, '2026-11-03': 1230});
assert.equal(view.curve.left, 0, 'custos datados sem orçamento continuam na curva');
// Sem nenhuma frota com planejado, a curva mostra o realizado de todas.
const bare = summarize({...data, plan: {}, planned_days: {}}, fleets);
assert.equal(bare.curve.comparable, false);
assert.equal(bare.curve.left, 0);
assert.equal(bare.curve.real['2026-11-03'], 150 + 1000 + 80);
assert.equal(bare.totals.deviation, null);
assert.equal(bare.totals.status, 'none');
// Recorte vazio.
const empty = summarize(data, new Map());
assert.deepEqual([empty.totals.real, empty.rows.length, empty.pareto.length, empty.topItems.length], [0, 0, 0, 0]);
// Equipamento com planejado e sem custo aparece com 0% e situação "dentro".
const idle = summarize({lines: [], plan: {Q: 500}, planned_days: {}, real_days: {}, windows: {}}, new Map([['Q', {}]]));
assert.deepEqual([idle.rows[0].real, idle.rows[0].share, idle.rows[0].status], [0, 0, 'ok']);

console.log('check_costs_logic: todos os testes passaram');
