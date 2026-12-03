// Confere se standardName (static/app.js) dá o mesmo resultado que standards.display_name.
// Lê de stdin uma lista [[texto, esperado], ...] e imprime os casos que divergem.
import {readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {dirname, join} from 'node:path';

const source = readFileSync(join(dirname(fileURLToPath(import.meta.url)), '..', 'static', 'app.js'), 'utf8');
const start = source.indexOf('// standardName:start'), end = source.indexOf('// standardName:end');
if (start < 0 || end < start) throw new Error('Trecho standardName não encontrado em app.js.');
const standardName = new Function(source.slice(start, end) + '\nreturn standardName;')();
const cases = JSON.parse(readFileSync(0, 'utf8'));
const wrong = cases.filter(([value, expected]) => standardName(value) !== expected)
  .map(([value, expected]) => [value, expected, standardName(value)]);
console.log(JSON.stringify({total: cases.length, wrong: wrong.slice(0, 20)}));
process.exit(wrong.length ? 1 : 0);
