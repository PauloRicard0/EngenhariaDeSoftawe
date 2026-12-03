/* Etapas de uma frota: o que já foi feito, o que falta e o que está vencido.

   Módulo puro (sem DOM e sem estado da tela). As regras que dependem da data de hoje ou do status vêm de fora
   (`isDone`, `isLate`, `isRunning`), então os mesmos cálculos servem à linha da frota, ao detalhe e aos testes. */

import {dateKey, days} from './util.js';

export function fleetStartInfo(start, today, started, passedTime=false) {
  if (!start) return {tone:'muted', note:''};
  if (started) return {tone:'muted', note:'Início registrado'};
  const remaining=days(today,dateKey(start));
  if (remaining > 0) return {tone:'upcoming', note:remaining===1?'Falta 1 dia':`Faltam ${remaining} dias`};
  if (remaining < 0) return {tone:'late', note:remaining===-1?'Atraso de 1 dia':`Atraso de ${-remaining} dias`};
  if (passedTime) return {tone:'late', note:'Horário de início vencido'};
  return {tone:'today', note:'Programado para hoje'};
}

export const STAGE_VIEWS = [['open', 'Pendentes'], ['done', 'Realizadas'], ['late', 'Vencidas'], ['all', 'Todas']];

const collator = new Intl.Collator('pt-BR', { numeric: true });
const byStage = (a, b) => collator.compare(String(a.stage), String(b.stage));
const percent = value => Math.min(100, Math.max(0, Number(value) || 0));

/* Quantas etapas há em cada visão. Vencida é uma pendente cujo prazo passou. */
export function stageCounts(rows, { isDone, isLate }) {
  const counts = { all: rows.length, done: 0, open: 0, late: 0 };
  for (const row of rows) {
    if (isDone(row)) counts.done += 1;
    else {
      counts.open += 1;
      if (isLate(row)) counts.late += 1;
    }
  }
  return counts;
}

/* A visão que abre primeiro: o que falta; sem nada pendente, o que foi feito. */
export function defaultView(counts) {
  return counts.open ? 'open' : counts.done ? 'done' : 'all';
}

export function viewName(view) {
  return STAGE_VIEWS.find(([id]) => id === view)?.[0] || 'all';
}

/* As etapas de uma visão, na ordem em que ajudam a decidir:
   Pendentes: a que está em execução primeiro e depois o início aprovado; Vencidas: o prazo mais antigo;
   Realizadas: a ordem das etapas; Todas: a ordem das etapas. */
export function stageList(rows, view, { isDone, isLate, isRunning, start = row => row.start, deadline = row => row.end }) {
  const open = row => !isDone(row);
  if (view === 'done') return rows.filter(isDone).sort(byStage);
  if (view === 'late') {
    return rows.filter(row => open(row) && isLate(row))
      .sort((a, b) => (deadline(a) || '9999').localeCompare(deadline(b) || '9999') || byStage(a, b));
  }
  if (view === 'open') {
    return rows.filter(open).sort((a, b) => Number(isRunning(b)) - Number(isRunning(a)) ||
      (start(a) || '9999').localeCompare(start(b) || '9999') || byStage(a, b));
  }
  return [...rows].sort(byStage);
}

/* Horas da frota: total do backlog, o que já foi feito (etapa concluída conta inteira; as demais, pelo percentual apontado)
   e o que falta. */
export function fleetHours(rows, { isDone }) {
  let total = 0;
  let made = 0;
  for (const row of rows) {
    const hours = Number(row.backlog) || 0;
    total += hours;
    made += isDone(row) ? hours : hours * percent(row.pct) / 100;
  }
  const left = Math.max(0, total - made);
  return { total, done: made, left, pct: total ? made / total * 100 : 0 };
}
