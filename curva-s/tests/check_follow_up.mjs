// Regras de acompanhamento em JavaScript (static/follow-up.js) conferidas contra o Python: semáforo, Pareto, fila offline.
// Uso: node tests/check_follow_up.mjs   (não precisa de navegador nem de servidor)
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {dirname, resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const mod = await import(pathToFileURL(resolve(root, 'static/follow-up.js')));
const ok = message => console.log('ok -', message);

// --- Paridade com Python: a mesma grade de desvios dá o mesmo semáforo ----------------------------------------------------------
const python = `
import json, sys
sys.path.insert(0, '.')
import targets, report
goals = targets.current({})
custom = targets.current({'targets': {'tolerance': {'attention_pp': 1.5, 'critical_pp': 4}}})
rows = []
for goal in (goals, custom):
    for dev in [x / 4 for x in range(-48, 25)]:
        for stale in (0, 0.5, 1, 3, 6, 40):
            rows.append([goal['tolerance'], dev, stale, targets.level(dev, goal), targets.verdict(dev, stale, goal)])
delays = [dict(cause='Box ocupado', hours=40.5), dict(cause='Sem motivo informado', hours=10), dict(cause='Box ocupado', hours=9.5),
          dict(cause='Aguardando peça ou material', hours=60), dict(cause='Falta de mão de obra', hours=0)]
print(json.dumps(dict(rows=rows, pareto=report.pareto(delays))))
`;
const reference = JSON.parse(execFileSync('python3', ['-I', '-c', 'import sys; sys.path.insert(0,"."); exec(open(0).read())'], {cwd: root, input: python}).toString());
for (const [tolerance, deviation, stale, level, verdict] of reference.rows) {
  const targets = {tolerance};
  assert.equal(mod.toleranceLevel(deviation, targets), level, `nível ${deviation}`);
  assert.equal(mod.verdict(deviation, stale, targets), verdict, `situação ${deviation}/${stale}`);
}
ok(`semáforo idêntico ao Python em ${reference.rows.length} combinações`);

const calculated = mod.pareto([{cause: 'Box ocupado', hours: 40.5}, {cause: 'Sem motivo informado', hours: 10}, {cause: 'Box ocupado', hours: 9.5},
  {cause: 'Aguardando peça ou material', hours: 60}, {cause: 'Falta de mão de obra', hours: 0}]);
assert.equal(calculated.length, reference.pareto.length);
calculated.forEach((item, index) => {
  const expected = reference.pareto[index];
  assert.equal(item.cause, expected.cause);
  assert.equal(item.stages, expected.stages);
  assert.ok(Math.abs(item.hours - expected.hours) < 0.051);
  assert.ok(Math.abs(item.share - expected.share) < 1e-9 && Math.abs(item.cumulative - expected.cumulative) < 1e-9, item.cause);
});
assert.equal(calculated.at(-1).cumulative, 100);
ok('Pareto idêntico ao Python (ordem, etapas, horas, parte e acumulado)');

const standard = mod.targetsOf({});
assert.deepEqual(standard.tolerance, {attention_pp: 2, critical_pp: 5});
assert.equal(mod.targetsOf({targets: {tolerance: {critical_pp: 9}}}).tolerance.attention_pp, 2);
assert.equal(mod.deviationTone(-0.1, standard), 'muted');
assert.equal(mod.deviationTone(0.5, standard), 'green');
assert.equal(mod.deviationTone(-3, standard), 'amber');
assert.equal(mod.deviationTone(-6, standard), 'red');
assert.equal(mod.verdict(-6, 5, standard), 'stale');
assert.equal(mod.verdict(-8, 1, standard), 'critical');
ok('-0,1 pp deixa de ser vermelho; o desvio causado só por etapas sem apontamento vira "verificar apontamento"');

assert.deepEqual(mod.collection([{commitment: null}, {commitment: 'active'}, {commitment: 'missed'}, {commitment: null}]).none, 2);
ok('contagem da cobrança');

// --- Fila offline ----------------------------------------------------------------------------------------------------------------
const storage = () => {
  const map = new Map();
  return {getItem: key => map.get(key) ?? null, setItem: (key, value) => map.set(key, value), map};
};
const item = (id, activity, version, extra = {}) => ({id, path: 'actual', user: 'ana', label: 'Apontamento ' + activity, queued: '2026-11-22T10:00:00Z',
  body: {id: activity, version, pct: 50, status: 'Em andamento', request_id: id, ...extra}});

assert.equal(mod.isNetworkFailure(new TypeError('Failed to fetch')), true);
assert.equal(mod.isNetworkFailure(Object.assign(new Error('x'), {name: 'AbortError'})), true);
for (const status of [0, 502, 503, 504]) assert.equal(mod.isNetworkFailure(Object.assign(new Error('x'), {status})), true, String(status));
for (const status of [400, 401, 403, 409, 422, 500]) assert.equal(mod.isNetworkFailure(Object.assign(new Error('x'), {status})), false, String(status));
assert.match(mod.newRequestId(), /^[0-9a-f-]{16,64}$/);
assert.match(mod.newRequestId({}), /^[0-9a-f]{32}$/);
ok('só falha de rede e servidor fora do ar vão para a fila; validação e conflito não');

{
  const box = mod.createOutbox(storage());
  box.add(item('r-1', 'A|1', 3));
  box.add(item('r-2', 'A|1', 3, {pct: 80}));
  box.add(item('r-3', 'B|1', 0));
  box.add({...item('r-4', 'C|1', 0), user: 'beto'});
  assert.equal(box.list('ana').length, 3);
  assert.equal(box.list('beto').length, 1);
  const sent = [];
  const result = await mod.flushOutbox(box, 'ana', async (path, body) => { sent.push([path, body.id, body.version, body.request_id]); return {ok: true}; });
  // Os envios seguem em ordem; o segundo da mesma etapa passa para a versão seguinte (o servidor já tem a 4).
  assert.deepEqual(sent, [['actual', 'A|1', 3, 'r-1'], ['actual', 'A|1', 4, 'r-2'], ['actual', 'B|1', 0, 'r-3']]);
  assert.equal(result.sent.length, 3);
  assert.equal(box.list('ana').length, 0);
  assert.equal(box.list('beto').length, 1, 'envios de outra pessoa não saem com o nome desta');
  ok('envios guardados saem em ordem, com a versão da etapa avançando e sem misturar contas');
}
{
  const box = mod.createOutbox(storage());
  box.add(item('r-1', 'A|1', 0));
  box.add(item('r-2', 'B|1', 0));
  box.add(item('r-3', 'C|1', 0));
  let calls = 0;
  const offline = await mod.flushOutbox(box, 'ana', async () => { calls++; throw new TypeError('Failed to fetch'); });
  assert.deepEqual([offline.offline, calls, box.list('ana').length], [true, 1, 3], 'para na primeira falha de rede e mantém tudo');
  const mixed = await mod.flushOutbox(box, 'ana', async (path, body) => {
    if (body.id === 'A|1') return {ok: true};
    if (body.id === 'B|1') throw Object.assign(new Error('O apontamento mudou. Abra a etapa novamente.'), {status: 409});
    return {ok: true};
  });
  assert.deepEqual([mixed.sent.length, mixed.rejected.length, mixed.offline], [2, 1, false]);
  assert.equal(box.list('ana').length, 0);
  assert.equal(box.rejected('ana')[0].message, 'O apontamento mudou. Abra a etapa novamente.');
  box.dismiss(box.rejected('ana')[0].id);
  assert.equal(box.rejected('ana').length, 0);
  ok('conflito é recusado com o motivo e não trava os envios seguintes; descartar limpa a lista');
}
{
  const box = mod.createOutbox(storage());
  box.add(item('r-1', 'A|1', 0, {pct: 20, block_kind: 'Box ocupado', block_note: 'aguardando saída'}));
  box.add(item('r-2', 'A|1', 0, {pct: 60}));
  box.add({id: 'p-1', path: 'commitment', user: 'ana', body: {activity: 'A|1', promised_end: '2026-12-01'}});
  const patch = mod.pendingPatches(box.list('ana')).get('A|1');
  assert.equal(patch.pct, 60);
  assert.equal(patch.queued, 2, 'a promessa guardada não conta como apontamento');
  assert.equal(patch.block, 'Box ocupado: aguardando saída', 'o motivo anterior vale até outro apontamento mudar');
  const lastWins = mod.pendingPatches([item('r-1', 'A|1', 0, {block_kind: 'Box ocupado'}), item('r-2', 'A|1', 0, {block_kind: ''})]).get('A|1');
  assert.equal(lastWins.block, '');
  ok('a tela mostra o que o aparelho já registrou enquanto o envio espera');
}
{
  const full = {getItem: () => '[]', setItem: () => { throw new Error('quota'); }};
  const box = mod.createOutbox(full);
  assert.equal(box.add(item('r-1', 'A|1', 0)), false, 'sem espaço no aparelho, o envio acusa falha em vez de fingir que guardou');
  const broken = mod.createOutbox({getItem: () => '{não é json', setItem() {}});
  assert.deepEqual(broken.list('ana'), []);
  ok('armazenamento cheio ou corrompido não derruba a tela');
}
// Regression: a rejection or acknowledgement must be one atomic local operation.
{
 const backing=storage();let fail=false;
 const guarded={getItem:k=>backing.getItem(k),setItem:(k,v)=>{if(fail)throw Error('quota');backing.setItem(k,v);}};
 const box=mod.createOutbox(guarded);
 box.add(item('a','A|1',0));fail=true;
 const result=await mod.flushOutbox(box,'ana',async()=>{throw Object.assign(Error('conflito'),{status:409});});
 assert.equal(result.storageError,true);assert.equal(box.list('ana').length,1);assert.equal(box.rejected('ana').length,0);
 fail=false;await mod.flushOutbox(box,'ana',async()=>{throw Object.assign(Error('conflito'),{status:409});});
 for(let i=0;i<25;i++){const x=item('reject-'+i,'A|1',0);assert(box.add(x));assert(box.reject(x,'conflito'));}
 assert.equal(box.rejected('ana').length,26);assert.equal(box.list('ana').length,0);
 box.add(item('b','A|1',0));box.add(item('c','A|1',0));fail=true;
 const sent=await mod.flushOutbox(box,'ana',async()=>({ok:true}));assert(sent.storageError);assert.equal(box.list('ana').length,2);
 fail=false;await mod.flushOutbox(box,'ana',async()=>({ok:true}));assert.equal(box.list('ana').length,0);
 ok('falha de escrita preserva pendentes; mais de 20 recusados permanecem; confirmação e versão são atômicas');
}
{
 const old=storage();old.setItem('pcm.outbox',JSON.stringify([item('a','A|1',0)]));old.setItem('pcm.outbox.rejected',JSON.stringify([{...item('b','B|1',0),message:'antigo'}]));
 const box=mod.createOutbox(old);assert.equal(box.list('ana').length,1);assert.equal(box.rejected('ana').length,1);
 assert(box.dismiss('b'));assert.equal(mod.createOutbox(old).rejected('ana').length,0);
 const r=await mod.flushOutbox(box,'ana',async()=>{throw Object.assign(Error('sessão'),{status:401});});assert(r.authRequired);assert.equal(box.list('ana').length,1);
 old.setItem('pcm.outbox','{inválido');assert.equal(box.healthy(),false);assert.equal(box.add(item('x','A|1',0)),false);assert.equal(old.getItem('pcm.outbox'),'{inválido');
 ok('migração preserva recusados, 401 conserva fila e corrupção não é sobrescrita');
}
// --- V6.9.3: horário no expediente e limite da predecessora, iguais ao Python (workhours.py e motor.dependency_limit) ---------------
{
  const calendar = {weekdays: [0, 1, 2, 3, 4], holidays: ['2026-12-25'], shifts: [['07:30', '11:30'], ['12:30', '16:30']]};
  const stamps = [];
  for (const day of ['2026-11-18', '2026-11-21', '2026-11-22', '2026-12-25', '2026-12-24'])
    for (const clock of ['00:00', '06:59', '07:29', '07:30', '09:15', '11:30', '11:31', '12:00', '12:29', '12:30', '16:30', '16:31', '23:59'])
      stamps.push(`${day}T${clock}`);
  stamps.push('2026-11-18', '2026-11-21', '');
  const script = `
import json, sys
sys.path.insert(0, '.')
import workhours
calendar = json.loads(sys.stdin.read())
print(json.dumps([workhours.reason(stamp, calendar['calendar']) for stamp in calendar['stamps']]))
`;
  const reference = JSON.parse(execFileSync('python3', ['-I', '-c', 'import sys; sys.path.insert(0,"."); exec(open(0).read())'], {cwd: root, input: script.replace('sys.stdin.read()', JSON.stringify(JSON.stringify({calendar, stamps})))}).toString());
  assert.equal(reference.length, stamps.length);
  stamps.forEach((stamp, index) => assert.equal(mod.scheduleReason(stamp, calendar), reference[index], `expediente de ${stamp}`));
  assert.equal(mod.scheduleReason('2026-11-18T22:00', null), '', 'sem turnos cadastrados nada é questionado');
  ok('o aviso de horário fora do expediente dá a mesma resposta do servidor em ' + stamps.length + ' horários');
}
{
  const finished = 'Encerrada';
  const row = {deps: ['X|1', 'X|2', 'X|3'], dependency_rules: {'X|1': {type: 'TI', lag: 30}, 'X|2': {type: 'II', lag: 0}}};
  const byId = new Map([
    ['X|1', {status: finished, pct: 100, actual_start: '2026-11-18T08:00', actual_end: '2026-11-18T10:00'}],
    ['X|2', {status: 'Em andamento', pct: 40, actual_start: '2026-11-18T09:00'}],
    ['X|3', {status: 'Em andamento', pct: 50, actual_start: '2026-11-18T09:30'}]]);
  const info = mod.precedenceInfo(row, byId, finished);
  assert.deepEqual(info.items.map(item => [item.id, item.event, item.point, item.limit]), [
    ['X|1', 'término', '2026-11-18T10:00', '2026-11-18T10:30'],
    ['X|2', 'início', '2026-11-18T09:00', '2026-11-18T09:00'],
    ['X|3', 'término', '', '']]);
  assert.equal(info.earliest, '2026-11-18T10:30', 'vale o mais tarde dos limites registrados');
  assert.deepEqual(info.waiting, ['X|3'], 'a predecessora que ainda não terminou aparece como pendente');
  assert.equal(mod.limitAfter('2026-11-18', 60), '2026-11-19T00:59', 'sem hora, a defasagem conta a partir do fim do dia, como no servidor');
  ok('o limite da predecessora traz o evento, o horário registrado e o primeiro início aceito');
}
{
  const merged = mod.pendingPatches([item('r-1', 'A|1', 0, {people: ['P2']})]).get('A|1');
  assert.deepEqual(merged.people, ['P2'], 'a troca de executante enviada offline já aparece na tela');
  ok('o executante trocado aparece na tela enquanto o envio espera');
}
console.log('check_follow_up: todos os testes passaram');
