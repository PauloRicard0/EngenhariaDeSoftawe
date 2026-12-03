// Decisão do dia (12.6): três perguntas que o encarregado e o planejador fazem às 7 h, numa faixa só.
//  1. O que trava hoje — impedimentos ativos, frotas concluídas esperando retirada do box além do prazo e etapas vencidas.
//  2. Quem está sem etapa em andamento agora — executantes cadastrados que não estão em nenhuma etapa em execução
//     nem ausentes hoje (quando a conta pode ver ausências). Não é ociosidade comprovada: é a lista para conferir.
//  3. O que entra no box — a primeira frota liberada de cada fila.
// Só lê o estado já carregado; não faz consulta nova nem cálculo de plano.
import {activeImpediments} from './agenda-intelligence.js';
import {esc} from './util.js';

const RUNNING = 'Em andamento';

export function dayBrief(data, {today, late = [], boxName = id => id, personName = id => id} = {}) {
  const tasks = new Map((data.tasks || []).map(task => [task.id, task]));
  const impediments = activeImpediments(data);
  const exits = (data.box_pending_exits || []).filter(item => item.overdue);
  const busy = new Set();
  for (const [id, report] of Object.entries(data.actual || {})) {
    if (report.status === RUNNING && !report.paused && !(report.block && report.block_scope!=='partial') && tasks.has(id)) for (const person of report.people || []) busy.add(person);
  }
  for (const order of data.routine_orders || []) for (const stage of order.stages || [])
    if (stage.status === RUNNING && !stage.paused && !stage.impediment) for (const person of stage.people || []) busy.add(person);
  const absent = new Set((data.config?.resources?.absences || []).filter(a => a.start <= today && a.end >= today).map(a => a.person));
  const free = (data.config?.resources?.people || []).filter(p => !busy.has(p.id) && !absent.has(p.id));
  const hasRecommendations = data.box_admission != null;
  const firstWaiting = hasRecommendations
    ? Object.entries(data.box_admission).flatMap(([box,state]) =>
        (state.operational || []).filter(item => item.recommended_now).map(item => [box,item]))
    : data.box_pressure
    ? Object.entries(data.box_pressure).map(([box, state]) => [box, state.waiting[0]])
    : Object.entries(data.box_queue || {}).map(([box, queue]) =>
        [box, (queue || []).find(item => item.ready && (item.late || item.early || item.awaiting_entry))]);
  const entries = firstWaiting
    .filter(([, item]) => item)
    .sort((a, b) => Number(b[1].late) - Number(a[1].late));
  return {impediments, exits, late, free, busy: busy.size, absent: absent.size, entries,
    html: render({impediments, exits, late, free, entries, boxName, personName, hasRecommendations,
      scoped: Boolean(data.scope), people: (data.config?.resources?.people || []).length})};
}

function list(items, empty) {
  return items.length ? `<ul>${items.join('')}</ul>` : `<p class="day-brief-empty">${empty}</p>`;
}

function render({impediments, exits, late, free, entries, boxName, personName, people, hasRecommendations, scoped}) {
  const blocking = [
    ...impediments.slice(0, 3).map(i => `<li><a href="#frota=${encodeURIComponent(i.fleet)}"><strong>${esc(i.fleet)}</strong> · ${esc(i.reason)}${i.scope === 'total' ? ' · parada total' : ''}</a></li>`),
    ...exits.slice(0, 2).map(e => `<li><a href="#frota=${encodeURIComponent(e.fleet)}"><strong>${esc(e.fleet)}</strong> · concluída, ainda em ${esc(boxName(e.box))}</a></li>`),
  ];
  const stuck = impediments.length + exits.length;
  const freeNames = free.slice(0, 6).map(p => `<li>${esc(personName(p.id))}</li>`);
  const next = entries.slice(0, 5).map(([box, item]) => `<li><a href="#frota=${encodeURIComponent(item.fleet)}"><strong>${esc(item.fleet)}</strong> → ${esc(boxName(box))}${item.late ? ' <em>atrasada</em>' : ''}</a></li>`);
  return `<section class="panel day-brief" aria-labelledby="day-brief-title">
   <h2 id="day-brief-title">Decisão do dia · todo o escopo autorizado</h2>
   <div class="day-brief-grid">
    <article class="${stuck ? 'is-alert' : ''}"><h3>O que trava hoje <span>${stuck}</span></h3>
     ${list(blocking, 'Nenhum impedimento ativo nem retirada atrasada.')}
     ${late.length ? `<p class="day-brief-foot">${late.length} frota(s) com etapa vencida · <a href="#actions">ver na Operação</a></p>` : ''}</article>
    <article><h3>Sem etapa em andamento agora ${scoped?'':`<span>${free.length}/${people}</span>`}</h3>
     ${scoped?'<p class="day-brief-empty">Consulte as disponibilidades na agenda do seu escopo.</p>':list(freeNames, 'Nenhum executante sem etapa ativa neste recorte.')}
     ${!scoped && free.length > 6 ? `<p class="day-brief-foot">e mais ${free.length - 6} · <a href="#week">abrir a agenda</a></p>` : ''}
     <p class="day-brief-note">Confira na agenda antes de realocar: pode ser deslocamento, preparação ou etapa não apontada.</p></article>
    <article><h3>${hasRecommendations?'Entradas recomendadas agora':'Frotas aguardando box'} <span>${entries.length}</span></h3>
     ${list(next, hasRecommendations?'Nenhuma recomendação de entrada agora.':'Nenhuma frota liberada esperando box.')}
     ${hasRecommendations&&entries.length?'<p class="day-brief-note">A presença física e a disponibilidade são verificadas em cada confirmação.</p>':''}</article>
   </div></section>`;
}
