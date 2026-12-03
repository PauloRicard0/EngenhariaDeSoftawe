import {esc} from './util.js';

const when=value=>value?String(value).slice(0,16).replace('T',' '):'Não informado';
export function reformPlanningContext(data,id){
 const baseline=data.baseline?.plan?.rows?.find(row=>row.id===id);
 const task=(data.tasks||[]).find(row=>row.id===id)||baseline;
 const entry=data.operational_agenda?.entries?.[task?.fleet];
 const reserved=entry?.rows?.find(row=>row.id===id);
 const actual=data.actual?.[id];
 return {baseline,reserved,actual,withdrawn:data.operational_agenda?.withdrawn?.[task?.fleet],
  baselineVersion:data.baseline?.id,reservationValid:!!reserved&&!entry?.unresolved};
}
export function planningContextHtml(data,id){
 const model=reformPlanningContext(data,id),{baseline,reserved,actual,withdrawn}=model;
 const span=row=>row?.start?when(row.start)+' → '+when(row.end):'Sem janela registrada';
 const real=actual?.actual_start?when(actual.actual_start)+(actual.actual_end?' → '+when(actual.actual_end):actual.paused?' · Pausada':' · Em andamento'):'Execução não iniciada';
 return `<div class="planning-context" aria-label="Plano, reserva e execução"><div><small>Plano aprovado${model.baselineVersion?' · v'+esc(model.baselineVersion):''}</small><strong>${esc(span(baseline))}</strong></div><div><small>Reserva operacional</small><strong>${esc(reserved?span(reserved):withdrawn?.kind==='suspended'?'Atendimento suspenso':withdrawn?'Reserva retirada':'Sem reserva')}</strong></div><div><small>Realizado</small><strong>${esc(real)}</strong></div><p>A programação é uma previsão. A reforma pode operar fora dessa janela quando box, equipe e dependências estiverem válidos.</p></div>`;
}
export function scheduleReference(row,data){
 if(row.type!=='Reforma')return row.actual_start?'Reserva · execução registrada':'Reserva operacional';
 return row.historical?'Reserva anterior':row.projected?'Projeção do saldo':data.operational_agenda?.enabled?'Reserva operacional':'Plano aprovado';
}
