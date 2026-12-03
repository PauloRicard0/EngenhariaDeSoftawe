/* Fila operacional, elegibilidade e idade da solicitação são conceitos distintos.
   A solicitação explícita tem relógio persistido. A idade total não é atribuída
   ao box atual nem usada como HH: queue_metrics discrimina destino, suspensão
   e impedimento observado. A entrada sempre exige nova validação no servidor. */

export const DAY_MINUTES = 1440;
export const DEFAULT_LIMITS = { queue_fleets: 3, queue_days: 5 };

// Horário do escritório (UTC-03) sem fuso informado. Com fuso, vale o próprio.
export const officeTime = value => {
  if (!value) return NaN;
  const text = String(value);
  return Date.parse(/(?:Z|[+-]\d\d:\d\d)$/.test(text) ? text : text + '-03:00');
};

// An explicit wait has its own persisted clock. Missing timestamps must not
// silently inherit a baseline date; legacy reservation projections are estimates.
export const queueSince=entry=>entry.queue_explicit===true?entry.queued_at:
 entry.queue_source==='legacy_return'?(entry.queue_since||entry.released_at):
 entry.queued_at||entry.queue_since||entry.released_at||entry.planned_start;

export const queueWaitText=entry=>Number.isFinite(officeTime(queueSince(entry)))?waitText(entry.minutes||0):'—';

/* Uma frota na fila de um box, com os tempos refeitos para `now` (ms).
   `minutes` é a idade total da solicitação; projeções legadas são estimativas, não tempo medido do box. `behind` é o atraso sobre o
   início planejado. Uma frota liberada antes do início planejado é `early`: espera, mas ainda não está atrasada. */
export function waitingFleet(entry, now) {
  const planned = officeTime(entry.planned_start);
  const since = officeTime(queueSince(entry));
  const late = Number.isFinite(planned) ? planned <= now : Boolean(entry.late);
  return {
    ...entry,
    late,
    early: !late && Boolean(entry.early),
    minutes: Number.isFinite(since) ? Math.max(0, Math.floor((now - since) / 60000)) : 0,
    behind: late && Number.isFinite(planned) ? Math.max(0, Math.floor((now - planned) / 60000)) : 0,
    hours: Number(entry.hours) || 0,
    estimated: !entry.queued_at&&!entry.queue_since,
  };
}

export function queueLevel(count, oldestMinutes, limits = DEFAULT_LIMITS) {
  const fleets = Number(limits.queue_fleets) || DEFAULT_LIMITS.queue_fleets;
  const days = Number(limits.queue_days) || DEFAULT_LIMITS.queue_days;
  return count >= fleets || oldestMinutes >= days * DAY_MINUTES ? 'high' : 'queue';
}

const LEVEL_ORDER = { high: 0, queue: 1, open: 2 };

/* Boxes com fila, do mais pressionado ao menos. `pressure` é `state.box_pressure`. Só entra box com frota esperando. */
export function summarize(pressure, limits = DEFAULT_LIMITS, now = Date.now()) {
  const boxes = [];
  for (const [box, item] of Object.entries(pressure || {})) {
    const waiting = (item.waiting || []).map(entry => waitingFleet(entry, now))
      .sort((a, b) => (a.rank ?? Infinity) - (b.rank ?? Infinity) || b.minutes - a.minutes || String(a.fleet).localeCompare(String(b.fleet), 'pt-BR', { numeric: true }));
    if (!waiting.length) continue;
    const oldest = Math.max(...waiting.map(entry => entry.minutes));
    const occupants = item.occupants || [];
    const capacity = Number(item.capacity) || 0;
    boxes.push({
      box, capacity, occupants, waiting,
      free: Math.max(0, capacity - occupants.length),
      count: waiting.length,
      late: waiting.filter(entry => entry.late).length,
      early: waiting.filter(entry => entry.early).length,
      oldest,
      total: waiting.reduce((sum, entry) => sum + entry.minutes, 0),
      hours: Math.round(waiting.reduce((sum, entry) => sum + entry.hours, 0) * 10) / 10,
      // Box com vaga livre não está barrando ninguém: a frota espera o registro da entrada, não a fila.
      level: Math.max(0, capacity - occupants.length) > 0 ? 'open' : queueLevel(waiting.length, oldest, limits),
    });
  }
  return boxes.sort((a, b) => LEVEL_ORDER[a.level] - LEVEL_ORDER[b.level] || b.count - a.count || b.oldest - a.oldest ||
    String(a.box).localeCompare(String(b.box), 'pt-BR', { numeric: true }));
}

/* Totais sem contar duas vezes a mesma frota que espera por mais de um box. */
export function totals(boxes) {
  const fleets = new Map();
  for (const box of boxes) for (const entry of box.waiting) {
    const known = fleets.get(entry.fleet);
    if (!known || entry.minutes > known.minutes) fleets.set(entry.fleet, entry);
  }
  const list = [...fleets.values()];
  return {
    boxes: boxes.length,
    high: boxes.filter(box => box.level === 'high').length,
    fleets: list.length,
    hours: Math.round(list.reduce((sum, entry) => sum + entry.hours, 0) * 10) / 10,
    oldest: list.reduce((top, entry) => Math.max(top, entry.minutes), 0),
  };
}

/* Frota liberada para um box, em qualquer lista: a espera mais longa entre os boxes em que ela aguarda. */
export function releasedFor(pressure, fleet, now = Date.now(), activity = '') {
  let found = null;
  for (const [box, item] of Object.entries(pressure || {})) for (const entry of item.waiting || []) {
    if (entry.fleet !== fleet || (activity && entry.planned_id !== activity)) continue;
    const candidate = { ...waitingFleet(entry, now), box };
    if (!found || candidate.minutes > found.minutes) found = candidate;
  }
  return found;
}

/* "12 d", "2 d 3 h", "5 h 30 min" ou "40 min". */
export function waitText(minutes) {
  const total = Math.max(0, Math.floor(minutes));
  const hours = Math.floor(total / 60);
  if (hours >= 24) return Math.floor(hours / 24) + ' d' + (hours % 24 ? ' ' + (hours % 24) + ' h' : '');
  if (hours) return hours + ' h' + (total % 60 ? ' ' + String(total % 60).padStart(2, '0') + ' min' : '');
  return total + ' min';
}

export const LEVEL_TEXT = { high: 'Fila alta', queue: 'Com fila', open: 'Vaga livre' };

// Box cheio imediatamente antes da entrada planejada, com evidência na permanência das frotas.
export function plannedBoxHandoffs(plan) {
  const handoffs = new Map(), staysByBox = new Map(), lastByFleetBox = new Map();
  const boxes = new Map((plan?.resources?.boxes || []).map(box => [box.id, box]));
  for (const row of plan?.rows || []) {
    if (row.resource !== 'Principal' || !row.end) continue;
    if (!lastByFleetBox.has(row.box)) lastByFleetBox.set(row.box, new Map());
    const rows = lastByFleetBox.get(row.box);
    if (!rows.has(row.fleet) || rows.get(row.fleet).end < row.end) rows.set(row.fleet, row);
  }
  for (const stay of plan?.stays || []) {
    if (!stay.end || stay.start >= stay.end || !boxes.has(stay.box)) continue;
    if (!staysByBox.has(stay.box)) staysByBox.set(stay.box, []);
    staysByBox.get(stay.box).push(stay);
  }
  for (const [box, stays] of staysByBox) {
    const config = boxes.get(box);
    const finalRows = lastByFleetBox.get(box);
    const active = [];
    stays.sort((a, b) => a.start.localeCompare(b.start));
    for (const entry of stays) {
      const instant = entry.start;
      const periodApplies = p => (!p.start || p.start <= instant.slice(0, 10)) &&
        (!p.end || instant.slice(0, 10) <= p.end);
      const period = (config.periods || [config]).find(periodApplies);
      const capacity = period ? Number(period.capacity ?? config.capacity) : 0;
      while (active.length && active[0].end < instant) active.shift();
      const previous = active.filter(item => item.start < instant);
      if (capacity > 0 && previous.length >= capacity && previous[0].end === instant && !handoffs.has(entry.fleet)) {
        handoffs.set(entry.fleet, {box, entry: instant, occupants: previous.map(stay => {
          const row = finalRows?.get(stay.fleet);
          return {...stay, stage: row?.end === stay.end ? row : null};
        })});
      }
      active.push(entry);
      active.sort((a, b) => a.end.localeCompare(b.end));
    }
  }
  return handoffs;
}
