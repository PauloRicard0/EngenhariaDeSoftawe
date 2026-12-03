// Shared vocabulary for independent operation dimensions. No inferred movement
// or programming date is presented as a physical confirmation.
import {esc} from './util.js';
import {fleetPresence} from './physical-actions.js';

export function operationContext(data,fleet,{activity=''}={}){
 const tasks=(data.tasks||[]).filter(row=>row.fleet===fleet);
 const actual=data.actual||{},target=tasks.find(row=>row.id===activity);
 const context=data.operational_context?.[fleet],services=context?.services?.filter(service=>service.mode==='reform');
 const instant=value=>Date.parse(/(?:Z|[+-]\d\d:\d\d)$/.test(value||'')?value:value+'-03:00');
 const running=tasks.filter(row=>{const report=actual[row.id]||{};return report.actual_start&&instant(report.actual_start)<=Date.now()&&(!report.actual_end||instant(report.actual_end)>Date.now())&&report.status!=='Não iniciada';});
 const suspended=context?.reform_attendance?.state==='suspended'||data.operational_agenda?.withdrawn?.[fleet]?.kind==='suspended';
 const queue=data.reform_queue?.[fleet],presence=fleetPresence(data,fleet);
 const reservation=data.operational_agenda?.entries?.[fleet];
 const pending=services?services.some(row=>!['closed','cancelled'].includes(row.execution)):tasks.some(row=>actual[row.id]?.status!=='Encerrada');
 const active=services?services.filter(row=>row.productive).length:running.filter(row=>!actual[row.id]?.paused&&!actual[row.id]?.block).length;
 const paused=services?services.filter(row=>row.paused&&row.execution==='running').length:running.filter(row=>actual[row.id]?.paused).length;
 const impeded=services?services.filter(row=>row.impeded&&row.execution==='running').length:running.filter(row=>actual[row.id]?.block).length;
 const execution=[active?`${active} em execução produtiva`:'',paused?`${paused} pausada(s)`:'',impeded?`${impeded} com impedimento`:''].filter(Boolean).join(' · ')||'Sem execução em curso';
 const needsReactivation=context?.reform_attendance?.reactivation_required||queue?.reactivation_required;
 const attendance=suspended?'Suspenso':needsReactivation?'Reativação pendente na fila':pending?'Ativo':tasks.length?'Etapas encerradas':'Sem reforma cadastrada';
 const waitLabels={waiting:queue?.destination_review?'Espera registrada · revisar destino':'Na fila',suspended:'Fila suspensa',
  entered:'Espera atendida',redirected:'Espera redirecionada na entrada',removed:'Retirada da fila'};
 const wait=waitLabels[queue?.status]||'Sem solicitação de espera';
 return {fleet,target,attendance,execution,wait,presence:presence.text||'Presença não confirmada',
  reservation:context?.reservation?.state==='review'||reservation?.unresolved?'Reserva requer revisão':context?.reservation?.state==='reserved'||reservation?.rows?.length?'Reserva vigente':'Sem reserva semanal',suspended,pending};
}

export function operationContextHtml(data,fleet,options={}){
 const c=operationContext(data,fleet,options);
 return `<section class="operation-context" aria-label="Situação operacional da frota ${esc(fleet)}"><div class="operation-context-head"><strong>Frota ${esc(fleet)} · situação operacional</strong><small>Programação e presença têm confirmações próprias</small></div><dl>${[
  ['Atendimento de reforma',c.attendance],['Presença física',c.presence],['Execução de reforma',c.execution],['Fila de reforma',c.wait],['Programação',c.reservation]
 ].map(([label,value])=>`<div><dt>${esc(label)}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl></section>`;
}

export function admissionSummary(eligible,free){
 const count=Math.max(0,Number(eligible)||0);
 const vacancies=Number.isFinite(free)?` · ${Math.max(0,free)} vaga(s) livre(s)`:'';
 return `${count} frota(s) apta(s) individualmente${vacancies}. Vaga e equipe são reavaliadas a cada confirmação.`;
}

export function durationText(seconds){
 if(!Number.isFinite(seconds))return 'Sem histórico suficiente';
 const minutes=Math.floor(Math.max(0,seconds)/60);
 if(minutes<60)return `${minutes} min`;
 const hours=Math.floor(minutes/60),rest=minutes%60;
 return hours<24?`${hours} h${rest?' '+rest+' min':''}`:`${Math.floor(hours/24)} d ${hours%24} h`;
}
