// O relógio das páginas nos testes em navegador (browser_clock.mjs) é o mesmo instante de tests/support.py.
// Se um mudar sem o outro, servidor de demonstração e página discordam sobre "agora" (expediente, atrasos, filas).
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {FROZEN_UTC, shiftDate} from './browser_clock.mjs';

const support = readFileSync(new URL('./support.py', import.meta.url), 'utf8');
const python = support.match(/^FROZEN_UTC = '([^']+)'/m)?.[1];
assert.ok(python, 'FROZEN_UTC em tests/support.py');
assert.equal(Date.parse(python.replace(' ', 'T') + 'Z'), Date.parse(FROZEN_UTC), 'mesmo instante nos dois relógios');

// Quinta-feira às 14:00 em São Paulo: dentro do expediente padrão da oficina.
const local = new Date(Date.parse(FROZEN_UTC) - 3 * 3600_000);
assert.deepEqual([local.getUTCDay(), local.getUTCHours()], [4, 14]);

// O deslocamento mantém o relógio correndo e não altera datas explícitas.
const RealDate = Date;
shiftDate(Date.parse(FROZEN_UTC) - RealDate.now());
assert.ok(Math.abs(Date.now() - Date.parse(FROZEN_UTC)) < 1000);
assert.equal(new Date(0).toISOString(), '1970-01-01T00:00:00.000Z');
assert.ok(new Date() instanceof RealDate);
globalThis.Date = RealDate;
console.log('check_browser_clock: ok');
