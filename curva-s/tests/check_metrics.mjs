// Indicadores com uma única definição (V12.1.1).
// 1. Funções com data de corte opcional (overdue, done, realInFuture) não podem ir direto como callback de Array:
//    .filter/.every passam o índice como 2º argumento, e rows.filter(overdue) contava zero atrasos no Resumo Geral.
// 2. Cada indicador de atraso e pendência tem a dica "como é calculado" vinda do Dicionário dos indicadores.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const app = readFileSync(new URL('../static/app.js', import.meta.url), 'utf8');
const misuse = [...app.matchAll(/\.(filter|some|every|find|findIndex|map|flatMap|forEach)\((overdue|done|realInFuture)\)/g)].map(m => m[0]);
assert.deepEqual(misuse, [], 'passe a função dentro de uma arrow: row=>overdue(row)');
assert.match(app, /const cutDay=cut=>/, 'a data de corte inválida volta para hoje');
assert.doesNotMatch(app, /'Frotas com atraso'/, 'o indicador se chama "Frotas atrasadas" em todas as telas');

const {INDICATORS, indicatorHint} = await import(new URL('../static/workspace.js', import.meta.url));
const names = INDICATORS.map(([name]) => name);
assert.equal(new Set(names).size, names.length, 'nomes de indicador repetidos no dicionário');
for (const name of ['Frotas atrasadas', 'Pendências críticas', 'Apontamentos defasados', 'Boxes com fila alta', 'Impedimentos ativos'])
  assert.match(indicatorHint(name), /Fonte: /, name);
assert.equal(indicatorHint('Com impedimento'), indicatorHint('Impedimentos ativos'));
assert.equal(indicatorHint('Indicador inexistente'), '');
console.log('check_metrics: ok');
