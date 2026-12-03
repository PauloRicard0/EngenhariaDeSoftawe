// Dossier read from the authorized server endpoint, not from speculative local state.
import {missingEquipmentName} from './fleet-identity.js';
import {esc,date,fmt} from './util.js';
const show=v=>v==null||v===''?'—':esc(v);
const stamp=v=>v?esc(date(v)+(v.length>10?' '+v.slice(11,16):'')):'—';
const numeric=v=>Number.isFinite(v)?fmt(v,2):'—';
const currency=v=>Number.isFinite(v)?new Intl.NumberFormat('pt-BR',{style:'currency',currency:'BRL'}).format(v):'—';
const item=(label,value,help='')=>`<div class="passport-fact"><small>${esc(label)}</small><strong>${value}</strong>${help?`<small>${esc(help)}</small>`:''}</div>`;
const fold=(title,html,open=false)=>`<details class="passport-fold"${open?' open':''}><summary>${esc(title)}</summary>${html}</details>`;
const empty=msg=>`<p class="panel-copy">${esc(msg)}</p>`;
const progress=value=>{const n=Number.isFinite(value)?Math.max(0,Math.min(100,value)):0;return `<span class="passport-track" aria-label="${numeric(value)} por cento"><i style="width:${n}%"></i></span>`;};
const people=ids=>Array.isArray(ids)?esc(ids.join(' · ')||'—'):'—';
const table=(headers,rows)=>rows.length?`<div class="passport-table-scroll"><table class="passport-table"><thead><tr>${headers.map(h=>`<th scope="col">${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.map(r=>`<tr>${r.map(c=>`<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`:empty('Nenhum registro disponível.');
export function physicalPositionLabel(position,boxLabel=id=>id){
 if(position?.reconciliation)return 'Conferir presença física';
 if(position?.box)return boxLabel(position.box)+(position.inferred?' · Entrada a confirmar':' · Presença confirmada');
 return position?.stamp?'Fora do box · saída registrada':'Sem posição registrada';
}
const physicalClock=new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit',hour12:false});
function physicalStamp(value){
 if(!value)return '—';
 if(!/(Z|[+-]\d{2}:\d{2})$/.test(value))return stamp(value);
 const instant=new Date(value);
 return Number.isFinite(instant.getTime())?esc(physicalClock.format(instant)):'—';
}
export function passportDetails(model,{boxLabel=id=>id,personLabel=id=>id,canEdit=false,hasOrder=()=>true,queue=[],canActions=false,physicalActions=''}={}){
 const routines=model.routine||[];
 const stages=[...(model.activities||[]),...routines.flatMap(order=>order.stages||[])]
  .filter(stage=>!stage.archived&&stage.status!=='Cancelada');
 const closed=stage=>stage.execution?stage.execution==='closed':stage.status==='Encerrada';
 const done=stages.filter(closed);
 const running=stages.filter(stage=>stage.productive??(
  stage.status==='Em andamento'&&!stage.paused&&!stage.impediment&&!(stage.block&&stage.block_scope!=='partial')
 ));
 const issues=stages.filter(stage=>!closed(stage)&&(stage.block||stage.impediment));
 const visitList=(model.visits||[]).flatMap(b=>(b.visits||[]).map(v=>({...v,box:b.box}))).sort((a,b)=>a.entry.localeCompare(b.entry));
 const current=model.physical_position;
 const movements=(model.physical_history||[]).map(r=>{
  const source=r.source==='reform'?'Reforma':'Rotina';
  const when=r.effective_stamp||r.stamp;
  const places=Array.isArray(r.evidence)?r.evidence.map(v=>v.box).filter(Boolean):[r.evidence.box].filter(Boolean);
  const state=r.invalidated?'Invalidado por correção':r.kind.startsWith('legacy')?'Registro legado':places.length?'Presença registrada':'Saída registrada';
  return [physicalStamp(when),esc(source),esc(state),places.length?esc([...new Set(places)].map(boxLabel).join(' · ')):'—'];
 });
 const reference=model.baseline,reservation=model.reservation;
 const events=model.history?.events||[];
 const stageStatus=stage=>stage.paused&&stage.status==='Em andamento'?'Pausada':show(stage.status);
 const stageCrew=stage=>people((stage.people||[]).map(personLabel))+
  (stage.paused&&stage.status==='Em andamento'?'<small>Equipe liberada desta etapa</small>':'');
 const activityRows=(model.activities||[]).map(r=>[`${show(r.activity||r.stage)}${r.archived?' <small>Arquivada</small>':''}<small>${show(r.sector)} · OS ${show(r.os)}</small>`,`${stamp(r.planned_start)} → ${stamp(r.planned_end)}`,`${stamp(r.actual_start)} → ${stamp(r.actual_end)}`,`${stageStatus(r)}<small>${numeric(r.pct)}%</small>${progress(r.pct)}`,stageCrew(r),r.block?`<span class="amber">${show(r.block)}</span>`:'—',canEdit&&!r.archived?`<button type="button" class="btn secondary" data-action="maintenance-manage" data-id="${esc(r.id)}">${r.status==='Encerrada'?'Revisar registro':'Apontar'}</button>`:'']);
 const byBox=(model.visits||[]).map(b=>{const work=model.activity_hours?.[b.box],gap=Number.isFinite(b.actual_days)&&Number.isFinite(b.planned_days)?b.actual_days-b.planned_days:null;return [esc(boxLabel(b.box)),numeric(b.planned_days),numeric(b.actual_days),gap==null?'—':`<span class="${gap>0?'amber':''}">${numeric(gap)}</span>`,work?.planned_count===work?.total?numeric(work?.planned):'—',work?.measured===work?.started&&work?.started>0?numeric(work?.actual):'—',show((b.visits||[]).length)];});
 const cost=model.cost,rc=model.routine_cost;
 const costSection=cost||rc?`<div class="passport-facts">${cost?item('Reforma · planejado',currency(cost.planned))+item('Reforma · realizado',currency(cost.actual),`${cost.lines} lançamentos conciliados`)+item('Sem vínculo direto com O.S.',currency(cost.estimated),'Parcela do realizado; não somar novamente'):''}${rc?item('Rotina · planejado',currency(rc.planned))+item('Rotina · realizado',currency(rc.actual)):''}</div><p class="panel-copy">Custos de reforma importados e custos de rotina registrados são referências distintas.</p>`:empty('Sem dados financeiros disponíveis neste perfil ou sem lançamento autorizado.');
 return `<section class="passport-detail" aria-label="Passaporte da frota"><div class="passport-identity"><div><small>ATIVO / ${show(model.fleet)}</small><h3>${show(model.equipment?.equipment||missingEquipmentName)}</h3><p>${show(model.equipment?.group)} · ${show(model.equipment?.class)}</p></div><small>Consulta ${stamp(model.observed)}</small></div><div class="passport-facts">${item('Atividades encerradas',`${done.length} / ${stages.length}`,'Contagem de etapas, não avanço físico')}${item('Em execução',show(running.length),'Etapas produtivas de reforma, corretiva e preventiva')}${item('Impedimentos ativos',show(issues.length))}${item('Posição física',esc(physicalPositionLabel(current,boxLabel)))}${queue.map(q=>item('Fila operacional',esc(boxLabel(q.box)),`${q.rank}ª de ${q.total}${q.reason?' · '+q.reason:''}`)).join('')}${item('Liberação técnica',esc(({released:'Liberada',review:'Revisão necessária',not_released:'Não liberada',unknown:'Não conferida'})[model.readiness?.release_status]||'Não conferida'))}</div><div class="passport-facts">${item('Planejamento aprovado',reference?`${stamp(reference.start)} → ${stamp(reference.end)}`:'Sem referência',reference?'Baseline '+reference.id:'')}${item('Programação vigente',reservation?`${stamp(reservation.start)} → ${stamp(reservation.end)}`:'Sem reserva',reservation?.unresolved?'Reserva não resolvida':reservation?.pinned?'Reserva fixada':'')}${item('Último registro de posição',current?.inferred||current?.reconciliation?'—':physicalStamp(current?.stamp))}</div>
 ${physicalActions}
 ${fold('Reforma · atividades e executantes',table(['Atividade','Baseline','Realizado','Situação','Executantes','Impedimento',''],activityRows),true)}
 ${fold('Permanência por box · dias úteis',table(['Box','Planejado (d)','Realizado (d)','Desvio (d)','Horas de atividade planejadas','Horas estimadas de atividade','Visitas'],byBox)+empty(`Um dia útil equivale a ${numeric(model.hours_per_day)} h do calendário de referência. Horas de atividade não são HH nem permanência física.`))}
 ${fold('Trajetória física · '+visitList.length+' visitas',visitList.length?`<ol class="passport-timeline">${visitList.map(v=>`<li><b>${esc(boxLabel(v.box))}</b><small>${stamp(v.entry)} → ${v.exit?stamp(v.exit):'Em aberto'} · ${numeric(v.days)} dias úteis</small></li>`).join('')}</ol>`:empty('Sem movimentações físicas registradas.'))}
 ${fold('Corretivas e preventivas · '+routines.length+' ordens',routines.map(o=>`<article class="passport-order"><b>${show(o.type)} · OS ${show(o.os)}</b>${table(['Etapa','Box','Reserva','Execução','Situação','Técnicos','Ação'],(o.stages||[]).map((s,i)=>[show(s.name),esc(boxLabel(s.box)),`${stamp(s.start)} → ${stamp(s.end)}`,`${stamp(s.actual_start)} → ${stamp(s.actual_end)}`,`${stageStatus(s)} · ${numeric(s.pct)}%`,stageCrew(s),canEdit&&hasOrder(o.id)?`<button class="btn secondary" data-action="maintenance-manage" data-id="${esc(o.id)}" data-stage="${i}">${s.status==='Encerrada'?'Revisar registro':'Apontar'}</button>`:'']))}</article>`).join('')||empty('Sem ordens de rotina registradas.'))}
 ${fold('Custos e materiais',costSection)}
 ${fold('Histórico de alterações · '+events.length,events.length?`<ol class="passport-timeline">${events.map(e=>`<li><b>${show(e.entity)} · ${show(e.action)}</b><small>${stamp(e.stamp)} · ${show(e.actor)} · ${show(e.record_key)}</small></li>`).join('')}</ol>${model.history?.truncated?empty('Exibindo os 100 eventos mais recentes.'):''}`:empty('Sem eventos de auditoria correspondentes.'))}
 ${canActions?`<div class="actions"><button type="button" class="btn secondary" data-action="fleet-drawer" data-id="${esc(model.fleet)}">Abrir acompanhamento da frota</button></div>`:''}
 ${fold('Histórico físico de reforma e rotina',table(['Data registrada','Origem','Situação','Box'],movements))}</section>`;
}
