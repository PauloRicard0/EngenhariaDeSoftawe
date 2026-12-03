import {esc,add,date} from './util.js';
import {targetsOf} from './follow-up.js';
const h=esc;
// Due-date cohort, fixed first commitment. One item per activity (team multi-membership explicitly noted).
export function weeklyReference(week,calendar){
 if(calendar?.open_24h===true||!calendar?.shifts?.length||!Array.isArray(calendar.weekdays))return week+'T00:00';
 for(let i=0;i<7;i++){const d=add(week,i);if(calendar.weekdays.includes((new Date(d+'T12:00:00Z').getUTCDay()+6)%7)&&!calendar.holidays?.includes(d))return d+'T'+calendar.shifts.map(s=>s[0]).sort()[0];}
 return null;
}
export function adherenceRows(items,week,now,type='Todas',calendar){
 const end=add(week,7),reference=weeklyReference(week,calendar);
 return items.filter(r=>r.end.slice(0,10)>=week&&r.end.slice(0,10)<end&&(type==='Todas'||r.type===type)).map(r=>({...r,extra:!!reference&&!!r.created&&r.created>reference,due:r.end.slice(0,16)<=now.slice(0,16),met:!!r.actual_end&&r.actual_end.slice(0,16)<=r.end.slice(0,16)}));
}
export function summarizeAdherence(rows,dimension,config){
 const out=new Map(),teams=new Map(config.resources.teams.map(t=>[t.id,t.name||t.id]));
 const owners=config[dimension==='group'?'group_owners':dimension==='sector'?'sector_owners':'team_owners']||{};
 for(const r of rows){const keys=dimension==='teams'?(r.teams.length?r.teams:['Sem equipe']):[r[dimension]||'Sem classificação'];for(const key of keys){const name=dimension==='teams'?teams.get(key)||key:key;const g=out.get(key)||{name,owner:owners[key]?.owner||owners[name]?.owner||'',total:0,due:0,met:0,extra:0,cancelled:0,changed:0,hhDue:0,hhMet:0,hhUnknown:0,rows:[]};g.total++;g.rows.push(r);if(r.extra)g.extra++;if(r.due&&!r.extra){g.due++;if(r.met)g.met++;const hh=dimension==='teams'?r.team_hh?.[key]:r.hh;if(hh==null)g.hhUnknown++;else{g.hhDue+=hh;if(r.met)g.hhMet+=hh;}}if(r.cancelled)g.cancelled++;if(r.changes)g.changed++;out.set(key,g);}}
 return [...out.values()].sort((a,b)=>a.name.localeCompare(b.name,'pt-BR'));
}
// Causas do não cumprimento: só compromissos vencidos e não cumpridos (extras ficam fora), pesados por HH.
const OPEN_CAUSES=new Set(['nenhuma','reprogramação']);
export function missedRows(rows){return rows.filter(r=>r.due&&!r.met&&!r.extra);}
export function causeSummary(rows){
 const out=new Map();
 for(const r of missedRows(rows)){const c=r.cause||'Sem causa registrada';const g=out.get(c)||{cause:c,count:0,hh:0,unknownHH:0};g.count++;if(r.hh==null)g.unknownHH++;else g.hh+=r.hh;out.set(c,g);}
 return [...out.values()].sort((a,b)=>b.count-a.count||a.cause.localeCompare(b.cause,'pt-BR'));
}
function causePanel(rows){
 const causes=causeSummary(rows);if(!causes.length)return '';
 const top=Math.max(...causes.map(c=>c.count),1),open=missedRows(rows).filter(r=>OPEN_CAUSES.has(r.source)).length;
 return `<div class="adherence-causes"><h4>Causas do não cumprimento</h4><p class="panel-copy">${missedRows(rows).length} compromisso(s) vencido(s) sem cumprimento no prazo${open?` · <b>${open} sem motivo informado</b>`:''}.</p><ol>${causes.map(c=>`<li><span>${h(c.cause)}</span><span class="adherence-meter"><i style="width:${100*c.count/top}%"></i></span><b>${c.count} ativ.</b></li>`).join('')}</ol></div>`;
}
function causeLine(r,canClassify){
 if(!r.due||r.met||r.extra)return '';
 const detail=r.note?' — '+h(r.note):'';
 const button=canClassify&&OPEN_CAUSES.has(r.source)?` <button type="button" class="btn secondary small" data-routine="classify-cause" data-key="${h(r.id)}">Informar causa</button>`:'';
 return `<small class="adherence-cause ${OPEN_CAUSES.has(r.source)?'is-open':''}">Causa: ${h(r.cause||'Sem causa registrada')}${detail}${r.source&&r.source!=='nenhuma'?' · '+h(r.source):''}${button}</small>`;
}
// Do compromisso para onde se age: editar a atividade (reforma) ou abrir a etapa da ordem, e ir à semana na programação.
function itemActions(r,data){
 const edit=(data.grants||[]).includes('edit');let open='';
 if(r.type==='Reforma'&&(data.tasks||[]).some(t=>t.id===r.id))open=`<button type="button" class="btn secondary small" data-action="${edit?'actual-edit':'actual'}" data-id="${h(r.id)}">${edit?'Editar atividade':'Consultar atividade'}</button>`;
 else{const at=r.id.lastIndexOf(':'),order=(data.routine_orders||[]).find(o=>o.id===r.id.slice(0,at)),key=r.id.slice(at+1),i=order?order.stages.findIndex((s,n)=>String(s.stage_id??n)===key):-1;
  if(i>=0)open=`<button type="button" class="btn secondary small" data-routine="inspect-order" data-id="${h(order.id)}" data-stage-index="${i}">Abrir etapa da ordem</button>`;}
 return `<span class="adherence-item-actions">${open}<button type="button" class="btn secondary small" data-routine="jump" data-day="${h(r.end.slice(0,10))}">Ver na programação</button></span>`;
}
export function causeOptions(data){return targetsOf(data.config).block_reasons.map(r=>[r,r]);}
export function adherencePanel(data,week,dimension,type,now,{tv=false,compact=false,hideSummary=false}={}){
 const canClassify=!tv&&(data.grants||[]).includes('plan');
 const rows=adherenceRows(data.agenda_commitments||[],week,now,type,data.config.calendar), groups=summarizeAdherence(rows,dimension,data.config),due=rows.filter(r=>r.due&&!r.extra),met=due.filter(r=>r.met).length;
 const pct=(m,d)=>d?Math.round(100*m/d)+'%':'—';
 return `<section class="agenda-adherence"><div class="panel-head"><div><h3>Aderência ${compact?(dimension==='group'?'por grupo':'por setor'):'à programação'}</h3><p class="panel-copy">${date(week)} a ${date(add(week,6))} · prazos originais, sem mover a referência</p></div></div>${tv||compact?'':`<div class="actions"><label>Agrupar por <select name="adherenceDimension">${[['sector','Setor'],['teams','Equipe'],['group','Grupo de frota']].map(([v,n])=>`<option value="${v}" ${dimension===v?'selected':''}>${n}</option>`).join('')}</select></label><label>Modalidade <select name="adherenceType">${['Todas','Reforma','Corretiva','Preventiva'].map(v=>`<option ${type===v?'selected':''}>${v}</option>`).join('')}</select></label></div>`}${hideSummary?'':`<div class="adherence-kpis"><div><small>Compromissos</small><b>${rows.filter(r=>!r.extra).length}</b></div><div><small>Vencidos até agora</small><b>${due.length}</b></div><div><small>Cumpridos no prazo</small><b>${met}</b></div><div><small>Aderência</small><b>${pct(met,due.length)}</b></div><div><small>Extras da semana</small><b>${rows.filter(r=>r.extra).length}</b></div></div>${causePanel(rows)}`}<p class="activity-key"><b>Atividades vencidas</b> · <i></i> No prazo <i></i> Fora do prazo</p><div class="adherence-list">${groups.map(g=>`<details ${tv?'open':''}><summary><span><b>${h(g.name)}</b>${g.owner?`<small>Responsável: ${h(g.owner)}</small>`:''}<small>${g.met}/${g.due} no prazo · ${g.changed} alterada(s) · ${g.cancelled} retirada(s)</small></span><span class="adherence-meter activity-chart ${g.due?'has-due':''}" title="${g.met} no prazo · ${g.due-g.met} fora do prazo"><i style="width:${g.due?100*g.met/g.due:0}%"></i></span><b>${pct(g.met,g.due)}</b></summary>${tv?'':`<div class="adherence-detail">${g.rows.map(r=>`<p><b>${h(r.fleet)} · ${h(r.name)}</b><small>${h(r.type)} · Prazo ${h(r.end.slice(0,16).replace('T',' '))} · ${r.met?'Cumprida':r.cancelled?'Retirada':r.due?'Não cumprida':'A vencer'}${r.extra?' · Extra':''}${r.changes?' · '+r.changes+' alteração(ões)':''}${r.actual_end?' · Real '+h(r.actual_end.slice(0,16).replace('T',' ')):''}</small>${causeLine(r,canClassify)}${tv?'':itemActions(r,data)}</p>`).join('')}</div>`}</details>`).join('')||'<p class="empty">Sem compromissos auditados com vencimento no período.</p>'}</div></section>`;
}
