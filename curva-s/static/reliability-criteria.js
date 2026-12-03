import {esc,fmt} from './util.js';

const labels={event:'vínculo de O.S.',target:'meta por grupo',period:'vigência de frota'};
const dateField=(name,label,value='')=>`<label>${label}<input type="date" data-rel-field="${name}" value="${esc(value)}"></label>`;

function optionField(name,label,value,options){
 const entries=[...new Set([...options,...(value?[value]:[])])];
 return `<label>${label}<select data-rel-field="${name}" required><option value="">Selecione</option>${entries.map(item=>
  `<option value="${esc(item)}"${item===value?' selected':''}>${esc(item)}</option>`).join('')}</select></label>`;
}

export function criteriaRow(kind,payload,row={}){
 let fields='';
 if(kind==='event'){
  fields=`<label>O.S.<input data-rel-field="order" data-rel-order type="text" list="rel-source-orders" maxlength="40" required value="${esc(row.order||'')}"></label>
   <label>Identificador do evento<input data-rel-field="event" type="text" maxlength="80" required value="${esc(row.event||'')}"></label>`;
 }else if(kind==='target'){
  fields=optionField('group','Grupo',row.group,payload.criteria_groups||payload.filters?.groups||[])+
   `<label>Meta (%)<input type="number" data-rel-field="target" min="0.01" max="100" step="0.01" required value="${esc(row.target??'')}"></label>`+
   dateField('start','Início da vigência',row.start)+dateField('end','Fim da vigência',row.end);
 }else if(kind==='period'){
  fields=optionField('fleet','Frota',row.fleet,payload.criteria_fleets||payload.coverage_candidates||[])+
   dateField('start','Primeiro dia ativo',row.start)+dateField('end','Último dia ativo',row.end);
 }
 return `<div class="rel-criteria-row" data-rel-criteria-row="${kind}">${fields}<button type="button" class="btn secondary" data-rel="remove-criterion" aria-label="Remover ${labels[kind]}">Remover</button></div>`;
}

function criteriaList(kind,payload,rows){
 return `<div data-rel-criteria-list="${kind}">${rows.map(row=>criteriaRow(kind,payload,row)).join('')}</div>
  <button type="button" class="btn secondary" data-rel="add-criterion" data-kind="${kind}">Adicionar ${labels[kind]}</button>`;
}

export function eventSettings(payload){
 const rows=Object.entries(payload.settings.failure_events||{}).map(([order,event])=>({order,event}));
 return `<fieldset><legend>Vínculos de O.S. por evento de falha</legend>
  <details><summary>Quando vincular O.S.?</summary><p>Se a mesma falha no motor da frota 1989 for registrada na O.S. 100 para diagnóstico e na O.S. 101 para reparo, atribua o mesmo identificador às duas. Cada falha independente usa um identificador próprio. Quando a O.S. fica sem vínculo, ela conta como um evento se estiver classificada como falha.</p></details>
  <p class="panel-copy">Digite o número da O.S. ou o código da frota para encontrar ordens importadas.</p>
  <datalist id="rel-source-orders"></datalist><small data-rel-order-status role="status"></small>
  ${criteriaList('event',payload,rows)}</fieldset>`;
}

export function targetSettings(payload){
 const settings=payload.settings;
 return `<fieldset><legend>Metas e período de entrada no MTTR</legend>
  <label>Quais eventos compõem o MTTR?<select name="mttr_cohort"><option value="closed_period"${settings.mttr_cohort!=='entered_period'?' selected':''}>Encerrados no período</option><option value="entered_period"${settings.mttr_cohort==='entered_period'?' selected':''}>Iniciados no período e encerrados até o corte</option></select></label>
  <p class="panel-copy">O MTTR mede o tempo total entre entrada e encerramento do evento, incluindo esperas e horas fora do turno.</p>
  <label>Meta geral de disponibilidade (%)<input name="target_availability" type="number" min="0.1" max="100" step="0.1" value="${esc(settings.target_availability)}" required></label>
  <p class="panel-copy">Fora das vigências específicas, vale a meta geral. Deixe uma data vazia para vigência aberta. O indicador consolidado pondera as metas pelas horas de calendário ativo de cada grupo.</p>
  ${criteriaList('target',payload,settings.group_targets||[])}</fieldset>`;
}

export function fleetPeriodSettings(payload){
 const rows=(payload.settings.fleet_periods||'').split(/\r?\n/).filter(line=>line.trim()).map(line=>{
  const [fleet,start,end]=line.split(';').map(text=>text.trim());
  return {fleet,start,end};
 });
 return `<fieldset><legend>Vigência individual das frotas (opcional)</legend>
  <p class="panel-copy">Registre o primeiro ou último dia ativo quando precisar ajustar a janela de uma frota.</p>
  ${criteriaList('period',payload,rows)}</fieldset>`;
}

export function criteriaValues(form){
 const values=(row,name)=>row.querySelector('[data-rel-field='+name+']').value.trim();
 const entries=(kind)=>[...form.querySelectorAll('[data-rel-criteria-row='+kind+']')];
 const failureEvents=Object.create(null);
 for(const row of entries('event')){
  const order=values(row,'order'),event=values(row,'event');
  if(!order||!event||Object.hasOwn(failureEvents,order))throw new Error('Escolha uma O.S. e um identificador por vínculo. Cada O.S. deve aparecer uma vez.');
  failureEvents[order]=event;
 }
 const bounds=row=>{
  const start=values(row,'start'),end=values(row,'end');
  if(start&&end&&end<start)throw new Error('Na vigência, a data final deve ser igual ou posterior à inicial.');
  return {start,end};
 };
 const groupTargets=entries('target').map(row=>({group:values(row,'group'),target:values(row,'target'),...bounds(row)}));
 const periods=entries('period').map(row=>{
  const {start,end}=bounds(row);
  if(!start&&!end)throw new Error('Informe pelo menos uma data para cada vigência de frota.');
  return [values(row,'fleet'),start,end].join(';');
 });
 return {failure_events:failureEvents,group_targets:groupTargets,mttr_cohort:form.elements.mttr_cohort?.value||'closed_period',
  fleet_periods:periods.join('\n'),coverage_fleets:[...new Set((form.elements.coverage_fleets?.value||'').split(/[\r\n,;]+/).map(value=>value.trim()).filter(Boolean))],
  confirm_coverage:!!form.elements.confirm_coverage?.checked};
}

export function criteriaImpact({before,after}){
 const display=(row,key,suffix='')=>row[key]==null?'Sem dados':fmt(row[key],suffix?1:0)+suffix;
 const metrics=[['Disponibilidade','availability','%'],['Meta ponderada','target','%'],['Eventos de falha','failures'],['MTTR total','mttr',' h']];
 return `<h4 tabindex="-1">Impacto no período e nos filtros do painel</h4>
 <dl class="details">${metrics.map(([label,key,suffix])=>`<div><dt>${label}</dt><dd>${display(before,key,suffix)} → ${display(after,key,suffix)}</dd></div>`).join('')}
 <div><dt>Frotas cadastradas com cálculo</dt><dd>${before.equipment} de ${before.registered} → ${after.equipment} de ${after.registered}</dd></div></dl>
 <button type="submit" class="btn primary" data-rel-commit-criteria>Confirmar e salvar critérios</button>`;
}
