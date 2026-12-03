/* Evidence and exports share the server's calculated population and denominators. */
import {esc,fmt} from './util.js';
import {csvCell} from './csv.js';
const hours=value=>value==null?'—':fmt(value,2)+' h';
const csv=rows=>'\ufeff'+rows.map(row=>row.map(csvCell).join(';')).join('\r\n');
export function reliabilityPopulation(report){
 const population=report.audit?.population;
 const calculated=population?.eligible??report.equipment??0;
 const registered=population?.registered??report.registered??calculated;
 const inactive=population?.inactive??report.inactive??0;
 const partial=Boolean(report.unconfirmed||calculated<registered-inactive||population?.evidence_only);
 return {calculated,registered,label:calculated?(partial?'Cobertura parcial':'Cobertura confirmada'):'Sem exposição calculável'};
}
export function reliabilityAuditPanel(report){
 const audit=report.audit;if(!audit)return '';
 const d=audit.denominators||{},p=audit.population||{},excluded=audit.order_disposition||{};
 const cohort=audit.mttr_cohort==='entered_period'?'iniciados no período e encerrados até o corte':'encerrados no período, inclusive os iniciados antes';
 const names={included:'Com evidência no período',outside_catalog:'Código fora do cadastro autorizado',filtered_out:'Fora dos filtros selecionados',without_entry:'Sem data de entrada',without_exposure:'Frota sem exposição calculável',outside_period:'Fora da janela ativa'};
 return `<section class="panel rel-audit" tabindex="-1" aria-label="Rastreabilidade dos indicadores"><h2>Conferir o cálculo</h2>
 <p class="panel-copy">O.S. importadas · corte ${esc(audit.cutoff)} (fim exclusivo) · calculado em ${esc(audit.calculated_at)}. Exposição de calendário de 24 h/dia ativo, sem horímetro.</p>
 <dl class="details"><div><dt>Disponibilidade</dt><dd>${hours(d.operating_hours)} disponíveis / ${hours(d.exposure_hours)} de exposição</dd></div>
 <div><dt>MTBF</dt><dd>${hours(d.operating_hours)} disponíveis / ${fmt(d.failures||0,0)} falha(s) iniciada(s) no período</dd></div>
 <div><dt>MTTR · tempo total</dt><dd>${hours(d.repair_hours)} entre entrada e encerramento / ${fmt(d.closed_failures||0,0)} evento(s) ${cohort}. Inclui esperas.</dd></div>
 <div><dt>Tempo parado</dt><dd>${hours(d.stopped_hours)} após unir sobreposições por frota</dd></div></dl>
 <p class="panel-copy">${fmt(p.eligible||0,0)} de ${fmt(p.registered||0,0)} frotas cadastradas no recorte: ${fmt(p.confirmed||0,0)} com cobertura confirmada; ${fmt(p.evidence_only||0,0)} calculadas a partir de evidência, sem cobertura integral confirmada; ${fmt(p.insufficient||0,0)} sem dados suficientes; ${fmt(p.inactive||0,0)} inativas. ${audit.coverage?.start?'Cobertura declarada: '+esc(audit.coverage.start)+' a '+esc(audit.coverage.end)+'.':'Não há intervalo de cobertura integral declarado.'}</p>
 <p class="panel-copy">Eventos explicitamente vinculados: ${fmt(audit.failure_events?.explicit||0,0)}. O.S. sem vínculo de evento: ${fmt(audit.failure_events?.unlinked||0,0)}. Sem vínculo, cada O.S. é um evento; a sobreposição não reduz a contagem de falhas.</p>
 ${audit.coverage?.requires_population_confirmation?'<p class="notice">A cobertura antiga não identifica as frotas. Confirme a população em Critérios; frotas sem O.S. não recebem 100% automaticamente.</p>':''}
 <details><summary>Como as ${fmt(audit.source_orders||0,0)} O.S. da fonte autorizada foram consideradas</summary><ul>${Object.entries(names).map(([key,name])=>`<li>${esc(name)}: <strong>${fmt(excluded[key]||0,0)}</strong></li>`).join('')}</ul><p class="panel-copy">Esses grupos são exclusivos e somam a fonte autorizada. “Com evidência” inclui paradas iniciadas antes da janela; quantidade de falhas conta apenas os inícios dentro dela. O.S. abertas não entram no MTTR. A lista de backlog representa a situação atual, separada do corte histórico.</p></details>
 <div class="actions no-print"><button type="button" class="btn secondary btn-default" data-rel="export-metrics">Exportar indicadores e bases do cálculo</button></div></section>`;
}
export function reliabilityMetricsCSV(report){
 const a=report.audit||{},rows=report.equipment_metrics||report.worst||[];
 const p=reliabilityPopulation(report);
 const population=[p.calculated,p.registered,p.label];
 const headers=['Nível','Início','Corte exclusivo','Método','Fonte','Grupo','Frota','Exposição h','Horas paradas','Eventos de falha','Eventos encerrados MTTR','Disponibilidade %','Meta ponderada %','Desvio meta p.p.','MTBF h','MTTR total h','Eventos do MTTR','Frotas calculadas no recorte','Frotas cadastradas no recorte','Cobertura do recorte'];
 return csv([headers,...rows.map(r=>['Frota',report.period?.start,a.cutoff||report.period?.end,report.method_id||'calendar_24h',report.source||'imported_work_orders',r.group,r.equipment,r.exposure_hours,r.stopped,r.failures,r.closed_failures,r.availability,r.target??report.target,r.availability==null?null:Math.round((r.availability-(r.target??report.target))*100)/100,r.mtbf,r.mttr,report.mttr_cohort,...population]),
  ['Total do recorte',report.period?.start,a.cutoff||report.period?.end,report.method_id||'calendar_24h',report.source||'imported_work_orders','','',a.denominators?.exposure_hours??report.calendar_hours,a.denominators?.stopped_hours??report.stopped_hours,report.failures,a.denominators?.closed_failures,report.availability,report.target,report.availability==null?null:Math.round((report.availability-report.target)*100)/100,report.mtbf,report.mttr,report.mttr_cohort,...population]]);
}
export function reliabilityHistoryCSV(report,fleet=''){
 const headers=['Frota','O.S.','Início período','Corte exclusivo','Entrada','Saída registrada','Motivo','Oficina','Aberta no corte','Conta evento','Conta evento MTTR','Duração total do evento h','Horas individuais no período','Evento','Representante do evento'];
 return csv([headers,...(report.history||[]).map(r=>[fleet,r.os,report.period?.start,report.period?.end,r.entered,r.closed,r.motive,r.workshop,r.open_at_cut?'Sim':'Não',r.failure_counted?'Sim':'Não',r.repair_counted?'Sim':'Não',r.repair_hours,r.stopped_hours,r.failure_event,r.event_representative?'Sim':'Não'])]);
}
