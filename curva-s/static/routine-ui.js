import {operationAllowed,reformLifecycleOptions} from './operational-actions.js';
import {runReformLifecycle} from './reform-commands.js';
import {showCommitted} from './operation-feedback.js';
import {planningContextHtml,scheduleReference,reformPlanningContext} from './planning-context.js';
import {searchLimitsText} from './suggestion-context.js';
import {equipmentName,missingEquipmentName} from './fleet-identity.js';
import {stageReady,dependencyFields,collectDependencies,markDependencyEdit,removeDependencyStage} from './routine-dependencies.js';
import {WITHDRAW_LABEL,routineHasPresence,maintenancePresence,withdrawalState,presenceSummaryHtml,withdrawalButtonHtml} from './physical-actions.js';
import {csvCell} from './csv.js';
import {dragAttrs,dropProposal,dropConfirmation} from './agenda-drag.js';
import {deliveryPanel} from './operational-insights.js';
import {icon} from './icons.js';
import {boardDays,boardStatus} from './weekly-fleet-board.js';
import {updateAgenda} from './agenda-render.js';
import {compareOptions,admissionDetail,handover} from './operational-decisions.js';
import {askExecution,askReservationSuspension,askText,askConfirm,askPresence,askChoice,askProgress,askRoutineDetails,askRoutinePointing} from './maintenance-dialog.js';
import {adherencePanel,causeOptions} from './agenda-adherence.js';
import {timeline} from './agenda-timeline.js';
import {boxAgenda} from './office-agenda.js';
import {reservationsByPerson,agendaSummary,dayLoad,occupancyDay,waitingReforms,weeklyBoard,resourceRail,agendaKpis,categoryLegend} from './agenda-workspace.js';
import {weekCard,weekTable,personCells} from './week-grid.js';
import {controlPanel,simulateDelay,scenarioText,officeClock} from './agenda-intelligence.js';
import {teamName,esc,add,monday,date,fmt} from './util.js';
import {teamWeek,teamHeatmap,downloadTeamWorkbook} from './team-occupancy.js';
import {agendaPreferences,updatePreferences} from './personal-preferences.js';
import {weekOverview} from './week-overview.js';
import {skipDaysField,toggleSkip,skipOffDays} from './skip-days.js';
import {addClockMinutes,civilSlots,clockOnDay,personWindows,unavailableReason} from './resource-calendar.js';
import * as cc from './cost-center-ui.js';
const h=esc;
const color=t=>t==='Corretiva'?'corretiva':t==='Preventiva'?'preventiva':t==='Centro de custo'?'cc':'reforma';
export const tag=t=>`<small class="routine-tag ${color(t)}">${h(t.toUpperCase())}</small>`;
const uuid=()=>{const b=crypto.getRandomValues(new Uint8Array(16));b[6]=(b[6]&15)|64;b[8]=(b[8]&63)|128;const x=Array.from(b,n=>n.toString(16).padStart(2,'0')).join('');return x.replace(/^(........)(....)(....)(....)(............)$/,'$1-$2-$3-$4-$5');};
let view={key:'',week:'',type:'Todas',fleet:'',box:'',draft:null,mode:'people',team:'',person:'',daily:false,day:'',zoom:1};
const label=(values,id)=>values.find(x=>x.id===id)?.name||id;
export const duration=s=>Math.max(0,(Date.parse(s.end+'-03:00')-Date.parse(s.start+'-03:00'))/3600000);
const choice=(v,opts)=>opts.map(([k,n])=>`<option value="${h(k)}"${v===k?' selected':''}>${h(n)}</option>`).join('');
const field=(name,value,opts)=>`<select name="${name}">${choice(value,opts)}</select>`;
export function routineEntries(data){
 const rows=[];for(const order of data.routine_orders||[])for(const [i,s] of order.stages.entries())rows.push({...s,order:order.id,version:order.version,stageIndex:i,fleet:order.fleet,type:order.type,os:order.os,priority:order.priority,ready:stageReady(order.stages,i)});return rows;
}
export function routineWaiting(data,now){
 // A programada com predecessoras concluídas e janela iniciada é demanda à espera de entrada, não vaga ocupada.
 return routineEntries(data).filter(s=>s.status==='Programada'&&!routineHasPresence(s)&&s.ready&&!s.dependency_hold&&Date.parse((s.original_start||s.start)+'-03:00')<=now);
}
export function routineRunning(data){return routineEntries(data).filter(routineHasPresence);}
function blank(day){return {name:'',sector:'',box:'',start:day+'T07:30',end:day+'T11:30',people:[]};}
const editedDrafts=new WeakSet();
let pendingBox=null,pendingMaintenance=null;
export function focusMaintenance(data,selection){pendingMaintenance={key:data.database_id+'|'+data.user,selection};}
export function focusAgendaBox(data,box,day){pendingBox={key:data.database_id+'|'+data.user,box,day};}
function reset(data){const key=data.database_id+'|'+data.user;if(view.key!==key)view={key,week:monday(data.today),type:'Todas',fleet:'',box:'',draft:null,mode:'board',team:'',person:'',daily:false,day:'',zoom:1,...agendaPreferences(data),...(window.matchMedia('(max-width:700px)').matches?{mode:'shift',day:data.today,daily:true}:{}),month:false,group:'',klass:'',sector:''};if(pendingBox?.key===key){Object.assign(view,{week:monday(pendingBox.day||data.today),day:pendingBox.day||data.today,mode:'people',orderSearch:'',box:pendingBox.box,fleet:'',team:'',person:'',type:'Todas',daily:false,month:false,inspect:null,pick:null,draft:null,batch:null});pendingBox=null;}if(pendingMaintenance?.key===key){Object.assign(view,{pick:null,draft:null,batch:null,inspect:pendingMaintenance.selection});if(pendingMaintenance.selection.editOrder&&data.grants.includes('plan')){
 const order=data.routine_orders.find(o=>o.id===pendingMaintenance.selection.editOrder);
 if(order&&order.stages.every(stage=>stage.status==='Programada')){view.draft=JSON.parse(JSON.stringify(order));view.inspect=null;}
 }pendingMaintenance=null;}}
function orderForm(data){
 const d=view.draft;if(!d)return '';const cfg=data.config,res=cfg.resources;
 const prefix=(data.routine_orders?.find(order=>order.id===d.id)?.stages||[]).filter(stage=>stage.status==='Encerrada');
 const assets=cfg.equipment.filter(a=>!a.archived).map(a=>[a.fleet,a.fleet+' · '+(equipmentName(data,a.fleet)||missingEquipmentName)]);
 const boxes=res.boxes.map(b=>[b.id,b.name||b.id]);const sectors=[...new Set(res.teams.flatMap(t=>t.skills||[]))].sort().map(s=>[s,s]);
 return `<form class="routine-form" id="routine-form"><h3>${d.version?'Editar ordem programada':'Nova ordem de manutenção'}</h3>
 <p class="panel-copy">Defina as etapas, horários, box, executantes e predecessoras. A sequência padrão liga cada etapa à anterior; retire ou escolha vínculos para trabalho independente. O servidor valida capacidade, calendário e uso do box ao salvar. Marque vários turnos para serviços longos.</p>
 <div class="routine-form-grid"><label>Frota <select name="fleet" required ${d.version?'disabled':''}>${choice(d.fleet,[['','Selecionar frota'],...assets])}</select></label><label>Modalidade ${field('type',d.type,[['Corretiva','Corretiva'],['Preventiva','Preventiva']])}</label><label>O.S.<input name="os" value="${h(d.os)}" maxlength="100" required></label><label>Prioridade ${field('priority',d.priority,['Oportunidade','Normal','Alta','Urgente','Emergencial'].map(x=>[x,x]))}</label><label class="routine-wide">Descrição<input name="description" value="${h(d.description)}" maxlength="500" required></label></div>
 ${d.stages.map((s,i)=>`<fieldset class="routine-stage" data-stage="${i}"><legend>Etapa ${i+1}</legend><input type="hidden" name="stage_id" value="${h(s.stage_id||'')}"><div class="routine-form-grid"><label class="routine-wide">Atividade<input name="name" value="${h(s.name)}" maxlength="200" required></label><label>Especialidade ${field('sector',s.sector,[['','Selecionar'],...sectors])}</label><label>Box ${field('box',s.box,[['','Selecionar'],...boxes])}</label><label>Backlog (HH)<input name="backlog_hours" type="number" min="0.25" max="2000" step="0.25" inputmode="decimal" value="${h(s.backlog_hours??'')}" placeholder="Ex.: 6"></label><label>Executantes previstos<input name="crew_plan" type="number" min="1" max="30" step="1" value="${h(s.crew_plan||Math.max(1,s.people?.length||1))}"></label><div class="routine-wide routine-backlog"><button type="button" class="btn secondary" data-routine="backlog-fill" data-index="${i}">Calcular término pelo backlog</button><small class="panel-copy" data-backlog-note="${i}">Informe o backlog em homem-hora: o término é calculado pelos turnos úteis (backlog ÷ executantes) e "vários turnos" é marcado quando passar de um turno. Em branco, o PCM sugere pela mediana das etapas de mesmo nome.</small></div><label>Início<input name="start" type="datetime-local" value="${h(s.start)}" required></label><label>Fim<input name="end" type="datetime-local" value="${h(s.end)}" required></label><label class="routine-wide routine-check"><input type="checkbox" name="multi_shift" ${s.multi_shift?'checked':''}> Etapa em vários turnos ou dias úteis</label>${dependencyFields([...prefix,...d.stages],prefix.length+i)}${skipDaysField(cfg,s,i)}<div class="routine-wide"><b>Executantes</b><div class="agenda-crew" data-crew-pending="true"><p class="panel-copy">Selecione especialidade e box para consultar os executantes habilitados.</p></div></div></div><div class="actions"><button type="button" class="btn secondary" data-routine="suggest" data-index="${i}">Buscar horários e equipe</button><button type="button" class="btn secondary" data-routine="remove" data-index="${i}" ${d.stages.length===1?'disabled':''}>Remover etapa</button></div><div class="routine-alternatives" data-alternatives="${i}"></div></fieldset>`).join('')}
 <div class="actions"><button type="button" class="btn secondary" data-routine="add">+ Adicionar etapa</button><button type="submit" class="btn primary">Validar e salvar programação</button><button type="button" class="btn secondary" data-routine="discard">Cancelar edição</button></div><p class="routine-error" role="alert"></p></form>`;
}
function collect(host){
 const form=host.querySelector('#routine-form');if(!form||!view.draft)return;
 const fd=new FormData(form);for(const key of ['fleet','type','os','priority','description'])if(fd.has(key))view.draft[key]=fd.get(key);
 view.draft.stages=[...form.querySelectorAll('[data-stage]')].map(f=>{
  const previous=view.draft.stages[+f.dataset.stage]||{};
  return {...Object.fromEntries(['stage_id','name','sector','box','start','end','people','multi_shift','backlog_hours','crew_plan','skip_days'].map(k=>[k,
   k==='skip_days'?JSON.parse(f.querySelector('[name=skip_days]')?.value||'[]'):
   k==='multi_shift'?f.querySelector('[name=multi_shift]').checked:
   k==='people'?(f.querySelector('[data-crew-pending=true]')?previous.people||[]:[...f.querySelectorAll('[name=people]:checked')].map(o=>o.value)):
   f.querySelector('[name='+k+']').value])),...collectDependencies(f,previous)};
 });
}
// Eligibility is calculated by the same Python engine as final reservation validation.
async function refreshEligible(host,data,api){
 const form=host.querySelector('#routine-form'), draft=view.draft;if(!form||!draft)return;
 const submit=form.querySelector('[type=submit]');submit.disabled=true;
 await Promise.all([...form.querySelectorAll('[data-stage]')].map(async f=>{
  const stage=draft.stages[+f.dataset.stage],box=f.querySelector('.agenda-crew'),token=String(Number(box.dataset.request||0)+1);box.dataset.request=token;box.dataset.crewPending='true';
  const current=()=>box.isConnected&&view.draft===draft&&box.dataset.request===token;
  if(!stage.sector||!stage.box||!draft.fleet){box.textContent='Selecione especialidade e box.';box.dataset.crewPending='true';return;}
  box.textContent='Consultando executantes habilitados…';
  try{const r=await api('routine',{action:'eligible_crew',fleet:draft.fleet,stage:{sector:stage.sector,box:stage.box,start:stage.start,end:stage.end}});if(!current())return;
   const ids=new Set(r.people);const selected=new Set(stage.people.filter(p=>ids.has(p)));stage.people=[...selected];
   box.innerHTML=r.people.length?data.config.resources.people.filter(p=>ids.has(p.id)).map(p=>`<label><input type="checkbox" name="people" value="${h(p.id)}" ${selected.has(p.id)?'checked':''}><span>${h(p.name||p.id)} <small>${h(teamName(data.config.resources,p.team))} · ${h(p.scale||'Calendário geral')}</small></span></label>`).join(''):`<p class="panel-copy">${h(r.reason||'Nenhum executante habilitado.')}</p>`;
  }catch(e){if(current()){stage.people=[];box.textContent=e.message;}}finally{if(current())box.dataset.crewPending='false';}
 }));if(form.isConnected&&!form.querySelector('[data-crew-pending=true]'))submit.disabled=false;
}
function weeklyAdherencePanels(data,week,filters){
 const assets=new Map(data.config.equipment.map(a=>[a.fleet,a]));
 const items=(data.agenda_commitments||[]).filter(r=>(!filters.fleet||r.fleet===filters.fleet)&&(!filters.group||r.group===filters.group)&&(!filters.klass||assets.get(r.fleet)?.class===filters.klass)&&(!filters.sector||r.sector===filters.sector)&&(!filters.team||r.teams.includes(filters.team))&&(!filters.person||r.people?.includes(filters.person))&&(!filters.box||r.box===filters.box));
 const dimension=filters.adherenceDimension==='sector'?'sector':'group';
 return `<label>Comparar atividades por <select name="adherenceDimension"><option value="group" ${dimension==='group'?'selected':''}>Grupo de frota</option><option value="sector" ${dimension==='sector'?'selected':''}>Setor</option></select></label>`+adherencePanel({...data,agenda_commitments:items},week,dimension,filters.type,officeClock(),{compact:true});
}
function daySlots(slots,week){
 const by=new Map();
 for(const slot of civilSlots(slots,week,add(week,6)).sort((a,b)=>a.start.localeCompare(b.start))){
  const {day}=slot;
  const x=by.get(day)||{start:slot.start,end:slot.end,h:0,windows:[]};
  x.end=x.end>slot.end?x.end:slot.end;x.h+=slot.minutes/60;
  const last=x.windows.at(-1);if(last&&last.end===slot.start)last.end=slot.end;else x.windows.push({start:slot.start,end:slot.end});by.set(day,x);
 }return by;
}
export function scheduleRows(data,week=view.week,applyFilters=true,filters=view){
 const rows=[];const base=agendaPlan(data).rows||[];
 const tasks=new Map((data.tasks||[]).map(t=>[t.id,t]));
 for(const r of base){if(!r.start||!r.end)continue;for(const [day,t] of daySlots(r.slots?.length?r.slots:[r],week))rows.push({...t,id:r.id,day,type:'Reforma',fleet:r.fleet,name:r.activity||r.stage,sector:r.sector,box:r.box||r.required_box,people:r.people||[],os:r.os||tasks.get(r.id)?.os,status:data.actual?.[r.id]?.status||'Não iniciada',rolling:r.rolling,projected:r.projected,historical:r.historical,unresolved:r.unresolved});}
 for(const s of routineEntries(data)){if(s.status==='Cancelada'||s.dependency_hold)continue;const original=s.planned_slots?.length?s.planned_slots:[s];const slots=s.rolling||s.operational_hold||s.paused?[...(s.operational_history_slots||original.filter(w=>w.end.slice(0,10)<data.today)),...(s.operational_slots||[])]:original;for(const [day,d] of daySlots(slots,week))rows.push({...s,...d,day,unresolved:!!s.operational_warning});}
 for(const s of cc.entries(data)){if(s.status==='Cancelada')continue;for(const [day,d] of daySlots(s.planned_slots||[],week))rows.push({...s,...d,day});}
 rows.sort((a,b)=>a.start.localeCompare(b.start)||a.fleet.localeCompare(b.fleet));
 return applyFilters?filterWeekRows(rows,data,filters):rows;
}
export function filterWeekRows(rows,data,filters){
 const assets=new Map(data.config.equipment.map(asset=>[asset.fleet,asset]));
 const people=new Map(data.config.resources.people.map(person=>[person.id,person]));
 return rows.filter(r=>((!filters.type||filters.type==='Todas'||(filters.type==='Rotina'&&r.type!=='Reforma')||r.type===filters.type)&&(!filters.fleet||r.fleet===filters.fleet)&&(!filters.orderSearch||String(r.os||'').toLocaleLowerCase('pt-BR').includes(filters.orderSearch.toLocaleLowerCase('pt-BR')))&&(!filters.box||r.box===filters.box)&&(!filters.team||r.people.some(id=>people.get(id)?.team===filters.team))&&(!filters.person||r.people.includes(filters.person))&&(!filters.sector||r.sector===filters.sector)&&(!filters.group||assets.get(r.fleet)?.group===filters.group)&&(!filters.klass||assets.get(r.fleet)?.class===filters.klass)));
}
export function weekResourceIds(data,rows,filters={}){
 const restrictToAssignments=!!(filters.group||filters.klass||filters.fleet||filters.box||filters.orderSearch||filters.type&&filters.type!=='Todas');
 return new Set(data.config.resources.people.filter(person=>
  (!filters.team||person.team===filters.team)&&(!filters.person||person.id===filters.person)&&
  (!filters.sector||data.config.resources.teams.find(team=>team.id===person.team)?.skills?.includes(filters.sector)||rows.some(row=>row.people.includes(person.id)))&&
  (!restrictToAssignments||rows.some(row=>row.people.includes(person.id)))
 ).map(person=>person.id));
}
export function selectedScheduleRows(data,filters=view){
 const {start,end}=selectedSchedulePeriod(filters);
 const weeks=[];
 for(let week=monday(start);week<=end;week=add(week,7))weeks.push(week);
 return weeks.flatMap(week=>scheduleRows(data,week,true,filters)).filter(row=>row.day>=start&&row.day<=end);
}
function selectedSchedulePeriod(filters=view){
 if(filters.month){
  const days=monthDays(filters.week);
  return {start:days[0],end:days.at(-1)};
 }
 if(filters.daily||filters.mode==='days'){
  const day=filters.day||filters.week;
  return {start:day,end:day};
 }
 return {start:filters.week,end:add(filters.week,6)};
}
const agendaPlan=data=>data.operational_agenda?.enabled?{rows:Object.values(data.operational_agenda.entries||{}).flatMap(x=>[...(x.history_rows||[]).map(r=>({...r,historical:true})),...x.rows.filter(r=>!x.unresolved||r.end.slice(0,10)<data.today).map(r=>({...r,rolling:x.rolling,projected:x.projected,unresolved:x.unresolved}))]),stays:Object.values(data.operational_agenda.entries||{}).filter(x=>!x.unresolved).flatMap(x=>x.stays)}:{rows:data.baseline?.plan?.rows||[],stays:data.baseline?.plan?.stays||[]};
const hoursText=s=>(s.windows?.length?s.windows:[s]).map(w=>s.day?clockOnDay(w.start,s.day)+'–'+clockOnDay(w.end,s.day):w.start.slice(11,16)+'–'+w.end.slice(11,16)).join(' / ');
// Read the approved reservation exactly once; never manufacture a routine order for a reform.
export function reformReservation(data,fleet){
 const plan=data.baseline?.plan||{}, rows=(plan.rows||[]).filter(r=>r.fleet===fleet&&r.start&&r.end).sort((a,b)=>a.start.localeCompare(b.start));
 const stays=(plan.stays||[]).filter(r=>r.fleet===fleet&&r.start&&r.end);
 const dates=[...rows,...stays];return {rows,stays,start:dates.map(r=>r.start).sort()[0]||'',end:dates.map(r=>r.end).sort().at(-1)||''};
}
function batchForm(data){const d=view.batch;if(!d)return '';return `<div class="routine-form"><h3>Programar lote de reforma</h3><p>Informe até 10 números de frota, na ordem de prioridade desejada, separados por vírgulas ou linhas. As reservas existentes são preservadas até a vez de cada frota. O lote é validado e confirmado integralmente.</p><label>Frotas<textarea name="batchFleets" rows="4" placeholder="1991, 1992, 1993">${h(d.fleets||'')}</textarea></label><label>Data mínima<input type="date" name="batchDay" value="${h(d.day)}"></label><div class="actions"><button class="btn primary" data-routine="batch-preview">Calcular lote</button></div>${d.preview?`<div class="agenda-reservation"><b>${d.preview.length} frotas · proposta</b>${d.preview.map(e=>`<details><summary>${h(e.fleet)} · ${date(e.start.slice(0,10))} – ${date(e.end.slice(0,10))} · ${fmt(e.work_hours,1)} h</summary>${e.rows.map(r=>`<p>${h(r.activity||r.stage)} · ${h(r.start.slice(0,16).replace('T',' '))} – ${h(r.end.slice(0,16).replace('T',' '))} · ${h(label(data.config.resources.boxes,r.box))} · ${h(r.people.map(p=>label(data.config.resources.people,p)).join(' / '))}</p>`).join('')}</details>`).join('')}<button class="btn primary" data-routine="batch-save">Confirmar lote completo</button></div>`:''}<p class="routine-pick-error" role="alert"></p></div>`;}
function chooser(data){
 const d=view.pick;if(!d)return '';const assets=data.config.equipment.filter(a=>!a.archived).map(a=>[a.fleet,a.fleet+' · '+(equipmentName(data,a.fleet)||missingEquipmentName)]);
 const p=d.type==='Reforma'?reformReservation(data,d.fleet):null;
 const existing=data.operational_agenda?.entries?.[d.fleet], preview=d.preview;
 const detail=p&&d.fleet?(p.rows.length?`<div class="agenda-reservation"><b>Referência da reforma · ${date(p.start.slice(0,10))} até ${date(p.end.slice(0,10))}</b><p>A data desejada será avaliada com o saldo, os boxes e os executantes disponíveis. O plano aprovado permanece intacto.</p>${existing?`<p>Reserva operacional atual: ${date(existing.start.slice(0,10))} a ${date(existing.end.slice(0,10))}</p>${existing.resource_warning?`<p class="amber">${h(existing.resource_warning)}</p>`:''}`:''}${preview?`<p><b>Janela proposta:</b> ${date(preview.start.slice(0,10))} ${h(preview.start.slice(11,16))} a ${date(preview.end.slice(0,10))} ${h(preview.end.slice(11,16))}</p><p>${preview.strategy==='residual'?`Saldo técnico informado quando disponível; caso contrário, estimativa pelo avanço físico. Recursos ativos preservados. Não altera apontamentos nem confirma presença física.`:preview.strategy==='compact'?`Etapas recalculadas em até 90 dias · ${preview.changed_crews} etapa(s) com equipe nominal diferente. Não desloca outras reservas. Confira os recursos.`:'Intervalos e equipes herdados do plano aprovado. Confira antes de confirmar.'}</p><p>Conclusão da referência: ${date(p.end.slice(0,10))}${existing?` · Reserva anterior: ${date(existing.end.slice(0,10))}`:''} · Nova proposta: ${date(preview.end.slice(0,10))}</p><details open><summary>${preview.rows.length} etapas · ${fmt(preview.work_hours,1)} h de atividades · ${preview.work_days} dias com serviços · verificar recursos</summary>${preview.rows.map(r=>`<p>${h(r.activity||r.stage)} · ${date(r.start.slice(0,10))} ${h(r.start.slice(11,16))} a ${date(r.end.slice(0,10))} ${h(r.end.slice(11,16))} · ${h(label(data.config.resources.boxes,r.box))} · ${h(r.people.map(x=>label(data.config.resources.people,x)).join(' / '))}</p>`).join('')}</details><button class="btn primary" data-routine="reserve-reform">Confirmar reserva</button>`:''}${d.alternatives?.length?`${compareOptions(d.alternatives,existing?.end||p.end,data.config.resources)}`:''}<div class="pcm-schedule-actions"><button class="btn secondary" data-routine="alternatives-reform" ${data.operational_agenda?.enabled&&d.day&&!existing?.pinned?'':'disabled'}>Comparar alternativas</button>${p.rows.some(r=>['Em andamento','Encerrada'].includes(data.actual?.[r.id]?.status))?`<span></span>`:''}<button class="btn secondary" data-routine="preview-reform" ${data.operational_agenda?.enabled&&d.day?'':'disabled'}>Validar data escolhida</button><button class="btn secondary" data-routine="search-reform" ${data.operational_agenda?.enabled&&d.day?'':'disabled'}>Buscar com referência</button></div><button class="btn primary" data-routine="${p.rows.some(r=>['Em andamento','Encerrada'].includes(data.actual?.[r.id]?.status))?'residual-reform':'optimize-reform'}" ${data.operational_agenda?.enabled&&d.day&&!existing?.pinned?'':'disabled'}>Buscar melhor janela</button>${existing?`<button class="btn secondary" data-routine="pin-reform">${existing.pinned?'Desafixar reserva':'Fixar reserva'}</button>${existing.pinned?'<p class="notice">Reserva fixada. Desafixe para alterar ou retirar.</p>':'<button class="btn secondary" data-routine="remove-reform">Retirar reserva da agenda</button>'}`:''}<p class="routine-pick-error" role="alert"></p></div>`:'<p class="notice">Frota sem reserva de referência aprovada. Gere o planejamento da reforma antes de incluí-la.</p>'):'';
 return `<div class="routine-form agenda-add"><h3>Adicionar equipamento à programação</h3><div class="routine-form-grid"><label>Frota ${field('pickFleet',d.fleet,[['','Selecione a frota'],...assets])}</label><label>Tipo de manutenção ${field('pickType',d.type,['Reforma','Corretiva','Preventiva'].map(t=>[t,t]))}</label><label>Data desejada<input type="date" name="pickDay" value="${h(d.day)}"></label></div>${detail}<div class="actions">${d.type!=='Reforma'?`<button class="btn primary" data-routine="create-picked" ${d.fleet&&d.day?'':'disabled'}>Definir etapas</button>`:''}<button class="btn secondary" data-routine="close-pick">Cancelar</button></div></div>`;
}
function agendaDay(rows,data,day){
 // Group reform activities by fleet; expand to inspect exact individual time slots.
 const grouped=new Map();for(const r of rows){const key=r.type==='Reforma'?'reforma:'+r.fleet:'rotina:'+r.order+':'+r.stageIndex;if(!grouped.has(key))grouped.set(key,[]);grouped.get(key).push(r);}
 // A stay may hold a box on days without staff activity. It is not a second activity or HH.
 const stays=(agendaPlan(data).stays||[]).filter(r=>r.start&&r.end&&r.start<add(day,1)+'T00:00'&&r.end>day+'T00:00'&&['Todas','Reforma'].includes(view.type)&&(!view.fleet||r.fleet===view.fleet)&&(!view.box||r.box===view.box));
 for(const s of stays){const key='reforma:'+s.fleet;if(!grouped.has(key))grouped.set(key,[]);}
 const cards=[...grouped.entries()].map(([key,rs])=>{if(!key.startsWith('reforma:'))return card(rs[0],data);const fleet=key.slice(8),held=stays.filter(s=>s.fleet===fleet);const boxes=[...new Set([...rs.map(r=>r.box),...held.map(r=>r.box)].filter(Boolean))];return `<article class="routine-card reforma agenda-fleet" data-agenda-fleet="${h(fleet)}"><div class="routine-card-head"><b>${h(fleet)}</b>${tag('Reforma')}</div><small>${h(equipmentName(data,fleet)||missingEquipmentName)}</small><small>${h(boxes.map(b=>label(data.config.resources.boxes,b)).join(' · ')||'Box não definido')}</small><small>${rs.length?`${rs.length} etapa(s) · ${fmt(rs.reduce((n,r)=>n+r.h,0),1)} h de atividade`:'Reserva física sem atividade neste dia'}</small>${held.length?'<small>Vaga reservada na agenda</small>':''}${data.operational_agenda?.entries?.[fleet]?.resource_warning?'<small class="amber">Revalidar recursos</small>':''}${rs.length?`<details><summary>Horários e técnicos</summary>${rs.map(r=>`<div class="agenda-stage"><b>${h(r.name)}</b><small>${h(hoursText(r))} · ${fmt(r.h,1)} h</small><small>${h(r.people.map(p=>label(data.config.resources.people,p)).join(' · ')||'Sem executante')}</small><small>${h(r.status)}</small></div>`).join('')}</details>`:''}</article>`;});
 return `<section class="routine-day" data-routine-day="${h(day)}"><header><b>${new Date(day+'T12:00:00').toLocaleDateString('pt-BR',{weekday:'short'})} · ${date(day)}</b><small>${grouped.size} cartão(ões) · ${fmt(rows.reduce((n,r)=>n+r.h*r.people.length,0),1)} HH visíveis</small>${data.grants.includes('plan')?`<button class="btn secondary agenda-day-add" data-routine="new" data-day="${h(day)}">+ Adicionar</button>`:''}</header>${cards.slice(0,10).join('')}${cards.length>10?`<details><summary>Mostrar mais (${cards.length-10})</summary>${cards.slice(10).join('')}</details>`:''}${!cards.length?'<p class="empty">Sem reservas visíveis. Valide a disponibilidade antes de incluir.</p>':''}</section>`;
}
export function currentMaintenance(data){
 const by=new Map(), tasks=new Map((data.tasks||[]).map(t=>[t.id,t]));
 const entry=f=>{if(!by.has(f))by.set(f,{fleet:f,box:'',inferred:false,services:[]});return by.get(f);};
 for(const [f,p] of Object.entries(data.box_positions||{}))if(p.box){const r=entry(f);r.box=p.box;r.inferred=!!p.inferred;}
 for(const [id,a] of Object.entries(data.actual||{})){const t=tasks.get(id);if(t&&a.status==='Em andamento'&&(!a.paused||by.has(t.fleet))){entry(t.fleet).services.push({type:'Reforma',name:t.activity||t.stage,people:a.people||[],pct:a.pct,actual_start:a.actual_start,impediment:a.block|| (a.paused?'Suspensa':''),id,status:a.status,pause_reason:a.pause_reason,released:!!a.block&&a.block_scope!=='partial',paused:a.paused});}}
 for(const s of routineRunning(data)){const r=entry(s.fleet);r.box=s.box;r.inferred=false;r.services.push({...s,released:!!s.impediment,name:s.name+(s.exit_pending?' · Saída pendente':'')});}
 return [...by.values()].sort((a,b)=>a.fleet.localeCompare(b.fleet,undefined,{numeric:true}));
}
export function overdueReformReservations(data){return Object.values(data.operational_agenda?.entries||{}).filter(e=>e.end?.slice(0,10)<data.today&&e.rows.some(r=>data.actual?.[r.id]?.status!=='Encerrada')).map(e=>({fleet:e.fleet,end:e.end,active:e.rows.some(r=>data.actual?.[r.id]?.status==='Em andamento')}));}
function agendaAlerts(data){const rows=overdueReformReservations(data);if(!rows.length)return '';return `<details class="agenda-review-alert"><summary>${rows.length} reserva(s) de reforma vencida(s) com conclusão pendente</summary><p>Data final da reserva anterior a hoje. Não significa ocupação confirmada; verifique a oficina ao vivo. Nenhuma data foi alterada.</p>${rows.map(r=>`<p><b>${h(r.fleet)}</b> · até ${date(r.end.slice(0,10))} · ${r.active?'Atividade em andamento':'Conclusão não registrada'} <button class="btn secondary" data-routine="inspect-reform" data-fleet="${h(r.fleet)}">Consultar</button></p>`).join('')}</details>`;}
function maintenancePanel(data){const all=currentMaintenance(data);return `<section class="agenda-live-content"><div class="panel-head"><div><h3>Oficina ao vivo <small>· ${all.length} frotas</small></h3><p class="panel-copy">Realizado registrado · independente dos filtros e da semana</p></div></div>${handover(data.shift_events||[],data.box_pending_exits||[])}<div class="agenda-current-grid">${all.map(r=>{return `<article class="agenda-live-card" data-current-fleet="${h(r.fleet)}"><div class="agenda-live-head"><b>${h(r.fleet)}</b><small>${h(equipmentName(data,r.fleet)||missingEquipmentName)}</small></div><small>${r.box?(r.inferred?'Posição sugerida: ':'Box: ')+h(label(data.config.resources.boxes,r.box)):'Posição não confirmada'}</small>${r.services.map(s=>`<div class="agenda-live-service">${tag(s.type)}<b>${h(s.name)}</b>${presenceSummaryHtml(maintenancePresence(data,r.fleet,s,s.order?{mode:'routine',order:s.order,index:s.stageIndex}:{}))}<small>${s.status==='Programada'?'Equipe programada: ':s.paused?'Equipe liberada desta etapa: ':''}${h(s.people?.length?s.people.map(p=>label(data.config.resources.people,p)).join(' · '):'Executantes não confirmados')}</small>${typeof s.pct==='number'?`<div class="agenda-live-progress"><i style="width:${Math.max(0,Math.min(100,s.pct))}%"></i></div><small>${fmt(s.pct,1)}% realizado</small>`:''}${s.impediment?`<small class="amber">${h(s.impediment)}</small>`:''}${s.order?`<button class="btn secondary" data-routine="inspect-order" data-id="${h(s.order)}" data-stage-index="${s.stageIndex}">Detalhes / apontar</button>`:`<button class="btn secondary" data-routine="inspect-reform" data-fleet="${h(r.fleet)}" data-activity="${h(s.id||'')}">Gerenciar</button>`}</div>`).join('')||'<small>Sem atividade ativa identificada</small>'}</article>`;}).join('')||'<p class="empty">Nenhuma frota em manutenção registrada.</p>'}</div></section>`;}
function shiftList(rows,data,day,detail,filters=view,readOnly=false){
 const planned=rows.filter(row=>row.day===day);
 const key=r=>r.order?`${r.order}|${r.stageIndex}`:r.id;
 const seen=new Set(planned.map(key));
 const tasks=new Map((data.tasks||[]).map(t=>[t.id,t]));
 const active=day===data.today?currentMaintenance(data).flatMap(f=>f.services.map(s=>({...tasks.get(s.id),...s,fleet:f.fleet,box:f.box,status:s.status||'Em andamento'}))):[];
 const extra=filterWeekRows(active.filter(s=>!seen.has(key(s))),data,filters);
 const edit=data.grants.includes('edit');
 function entry(r,live){
  const status=r.status,stage=r.order?r:{...r,...data.actual?.[r.id]};
  const physical=r.cc?null:maintenancePresence(data,r.fleet,stage,r.order?{mode:'routine',order:r.order,index:r.stageIndex}:{});
  const when=live?(stage.paused||status==='Programada'||status==='Encerrada'?'Presença registrada fora da reserva do dia':'Em execução fora da reserva do dia'):hoursText(r);
  const person=r.people.map(id=>label(data.config.resources.people,id)).join(' · ');
  const ref=r.order?`data-id="${h(r.order)}" data-stage-index="${r.stageIndex}"`:`data-id="${h(r.id)}"`;
  let action='';
  if(edit&&!r.cc&&r.order&&r.paused&&status==='Em andamento')action=`<button class="btn primary" data-routine="resume" ${ref}>Retomar</button>`;
  else if(edit&&!r.cc&&r.order&&((status==='Programada'&&r.ready&&!r.dependency_hold)||(status==='Em andamento'&&!r.paused)))action=`<button class="btn primary" data-routine="pointing" ${ref} data-version="${r.version}">${status==='Programada'?'Registrar início':'Apontar avanço'}</button>`;
  else if(edit&&!r.cc&&!r.order&&status==='Em andamento'&&!r.paused)action=`<button class="btn primary" data-action="stage-progress" data-source="agenda" ${ref}>Apontar avanço</button>`;
  const detailAttrs=r.cc?`data-cc="inspect" data-id="${h(r.order)}"`:r.order?`data-routine="inspect-order" ${ref}`:`data-routine="inspect-reform" data-fleet="${h(r.fleet)}" data-activity="${h(r.id)}"`;
  const withdrawal=physical&&!readOnly?withdrawalButtonHtml(physical.withdrawal,r.order?`data-action="maintenance-manage" data-id="${h(r.order)}" data-stage="${r.stageIndex}" data-command="exit"`:`data-action="physical-withdraw" data-id="${h(r.id)}"`):'';
  return `<article class="agenda-shift-task"><b>${h(r.fleet)} · ${h(r.name)}</b><small>${h(r.type)} · ${h(status)}${r.os?' · O.S. '+h(r.os):''}</small><small>${h(when)} · ${h(person||'Equipe a confirmar')}</small>${physical?presenceSummaryHtml(physical):''}${r.impediment||data.actual?.[r.id]?.block?`<small class="amber">${h(r.impediment||data.actual[r.id].block)}</small>`:''}${withdrawal}${readOnly?'':`<div class="actions">${action}<button class="btn secondary" ${detailAttrs}>Detalhes</button></div>`}</article>`;
 }
 return `<section class="agenda-shift"><h3>${day===data.today?'Hoje na oficina':'Serviços do dia'} · ${date(day)}</h3>${detail}${extra.map(r=>entry(r,true)).join('')}${planned.map(r=>entry(r,false)).join('')}${extra.length||planned.length?'':'<p class="empty">Nenhum serviço para o dia e os filtros selecionados.</p>'}</section>`;
}
function operationalCard(r,data,showPeople=false,allowDrag=true,compact=false){
   const saldo=r.rolling&&!r.historical&&r.status==='Em andamento';
   const late=r.status!=='Encerrada'&&(r.unresolved||saldo||r.missed_window||r.overrun_hours>0||r.day<data.today);
   const {label:status,tone}=boardStatus(r,data.today);
   const shape=tone==='green'?'dot-done':tone==='slate'?'dot-todo':'dot-doing';
   const attrs=r.cc?`data-agenda-category="${late&&r.status!=='Encerrada'?'saldo':'cc'}" data-cc="inspect" data-id="${h(r.order)}" title="${h(r.cc_label||r.fleet)}"`:`data-agenda-category="${late&&!r.historical&&r.status!=='Encerrada'?'saldo':color(r.type)}" `+(r.type==='Reforma'?`data-routine="inspect-reform" data-fleet="${h(r.fleet)}" data-activity="${h(r.id)}"`:`data-routine="inspect-order" data-id="${h(r.order)}" data-stage-index="${r.stageIndex}"`)+(allowDrag?dragAttrs(r,data):'');
   return weekCard({attrs,tone,shape,compact,os:r.os,fleet:r.fleet,label:status,time:hoursText(r),title:r.name,caption:(r.cc?r.cc_label||r.fleet:r.type)+' · '+scheduleReference(r,data)+' · '+fmt(r.h,1)+' h'+(r.skip_days?.length?' · pula '+r.skip_days.length+' dia(s)':''),technicians:showPeople?r.people.map(id=>label(data.config.resources.people,id)).join(' · '):''});

}
export function operationalDays(rows,data,days){
 return `<div class="visual-board day-board" role="region" aria-label="Atividades por dia" tabindex="0">${days.map(d=>{const items=rows.filter(r=>r.day===d);return `<section class="visual-lane${d===data.today?' is-today':''}" data-routine-day="${h(d)}"><header><h3>${h(new Date(d+'T12:00:00').toLocaleDateString('pt-BR',{weekday:'short'}))} <small>${date(d).slice(0,5)}</small></h3><span class="lane-counts">${items.length} atividade(s)</span></header><div class="day-activities">${items.map(r=>operationalCard(r,data,true)).join('')||'<p class="panel-copy">Sem atividades</p>'}</div></section>`;}).join('')}</div>`;
}
function boardLoad(data,week){const by=new Map();for(const t of weeklyCapacity(data,week)){const name=data.config.resources.teams.find(x=>x.id===t.team)?.origin||t.team;const v=by.get(name)||{total:0,capacity:0};v.total+=t.total;v.capacity+=t.capacity;by.set(name,v);}return `<ul class="board-load" aria-label="Ocupação global por setor, sem filtros">${[...by].map(([name,v])=>{const pct=v.capacity?100*v.total/v.capacity:0;return `<li><span>${h(name)}</span><b>${v.capacity?fmt(pct,0)+'%':'—'}</b><i class="person-bar${pct>100?' is-over':''}"><b style="width:${Math.min(100,pct)}%"></b></i></li>`;}).join('')}</ul>`;}
export function operationalBoard(data,start,rowsForWeek=w=>scheduleRows(data,w)){
 return `<div class="week-board" style="--board-weeks:4">${Array.from({length:4},(_,i)=>add(start,7*i)).map(w=>{const rows=rowsForWeek(w),groups=new Map();for(const r of rows){const key=r.type==='Reforma'?'r:'+r.fleet:'o:'+r.order;if(!groups.has(key))groups.set(key,[]);groups.get(key).push(r);}const cards=[...groups.values()].map(rs=>{const r=rs[0],asset=data.config.equipment.find(a=>a.fleet===r.fleet);return `<article class="board-card"><div class="board-card-head"><strong>${h(r.fleet)}</strong>${tag(r.type)}</div><small class="board-equipment">${r.cc?'':h(equipmentName(data,r.fleet)||missingEquipmentName)}</small><small>${date(rs[0].day).slice(0,5)} a ${date(rs.at(-1).day).slice(0,5)} · ${h(asset?.group||'')}</small><details><summary>Ver atividades e horários</summary>${rs.map(x=>operationalCard(x,data,true,false)).join('')}</details></article>`;}).join('');return `<section class="board-column${w===monday(data.today)?' is-current':''}" ><header class="board-head"><div class="board-title"><strong>${date(w).slice(0,5)} a ${date(add(w,6)).slice(0,5)}</strong></div><small>${groups.size} manutenção(ões) · ${fmt(rows.reduce((n,r)=>n+r.h*r.people.length,0),1)} HH reservadas</small>${data.scope?'':boardLoad(data,w)}</header><div class="board-cards">${cards||'<p class="empty">Sem reservas.</p>'}</div></section>`;}).join('')}</div>`;
}
export function operationalWeek(rows,data,days,filters={}){
 const res=data.config.resources, by=new Map();
 const assigned=reservationsByPerson(rows);
 for(const p of res.people){if(filters.personIds&&!filters.personIds.has(p.id)||filters.team&&p.team!==filters.team||filters.person&&p.id!==filters.person||filters.sector&&!res.teams.find(t=>t.id===p.team)?.skills?.includes(filters.sector)&&!assigned.has(p.id)||(filters.group||filters.klass||filters.fleet||filters.box)&&!assigned.has(p.id))continue;by.set(p.id,p);}
 const sectors=new Map(res.teams.map(t=>[t.id,teamName(res,t.id)]));
 const ordered=[...by.values()].sort((a,b)=>String(sectors.get(a.team)||a.team).localeCompare(String(sectors.get(b.team)||b.team),'pt-BR')||String(a.name||a.id).localeCompare(String(b.name||b.id),'pt-BR'));
 const all=scheduleRows(data,monday(days[0]),false);const ids=new Set(ordered.map(p=>p.id));const headers=['Equipe','Executante',...days.map(d=>esc(new Date(d+'T12:00:00').toLocaleDateString('pt-BR',{weekday:'short'}))+' '+date(d).slice(0,5)+(d===data.today?' · hoje':'')+dayLoad(data,d,all,worksOn,ids))];
 const occupied=reservationsByPerson(all);
 const fixed=personCells(ordered,p=>sectors.get(p.team)||p.team,p=>p.name||p.id);
 const cells=ordered.map((p,pi)=>[...fixed[pi],...days.map(d=>{
  const items=assigned.get(p.id)?.get(d)||[];
  const entries=items.map(r=>operationalCard(r,data)).join('');
  const hiddenBusy=occupied.get(p.id)?.has(d);
  const off=availabilityLabel(p,d,data.config);
  const badge=off==='FOLGA'?'<span class="agenda-rest-badge">FOLGA</span>':'';
  return `<div class="week-cell operational-week-cell" data-routine-day="${h(d)}">${badge}${entries||(!off&&data.grants.includes('plan')&&d>=data.today&&data.operational_agenda?.enabled&&!hiddenBusy&&!data.scope?`<button type="button" class="agenda-empty-add" data-routine="new" data-day="${h(d)}" data-person="${h(p.id)}" aria-label="Adicionar manutenção nesta data" title="Consulte capacidade de equipe e box nesta data">Consultar janela</button>`:hiddenBusy?'<small>Ocupação fora do filtro</small>':badge?'':off?'<small>Fora da escala</small>':'—')}</div>`;
 })]);
 return weekTable(headers,cells,'Nenhum técnico cadastrado para os filtros.','operational-week-grid');
}
// The operator and the display use the same renderers. TV never mounts editing handlers.
export function weeklyDisplayPages(mode,data){
 const start=monday(data.today), rows=scheduleRows(data,start,false), display={...data,grants:[]};
 const days=boardDays(data,start,rows,add,agendaPlan(data).stays);
 let pages=[];
 if(mode==='week_day')pages=[shiftList(rows,display,data.today,'',{type:'Todas'},true)];
 else if(mode==='week_team')pages=[teamHeatmap(teamWeek(display,rows,start,worksOn))];
 else if(mode==='week_person'){
  const res=data.config.resources;
  const people=[...res.people].sort((a,b)=>teamName(res,a.team).localeCompare(teamName(res,b.team),'pt-BR')||String(a.name||a.id).localeCompare(String(b.name||b.id),'pt-BR'));
  for(let i=0;i<Math.max(1,people.length);i+=4)pages.push(operationalWeek(rows,display,days,{personIds:new Set(people.slice(i,i+4).map(p=>p.id))}));
 }else{
  const waiting=waitingReforms(display,start);
  pages=[weeklyBoard(display,days,rows,waiting,rows,worksOn,r=>operationalCard(r,display,true,false,true)).replace(/<details(?=[ >])/g,'<details open')];
 }
 return pages.map(body=>`<div class="panel routine-board agenda-workspace tv-week-shared" inert>${body}</div>`);
}

function card(s,data){const people=s.people.map(p=>label(data.config.resources.people,p)).join(' · ');const edit=data.grants.includes('edit');const plan=data.grants.includes('plan');const order=(data.routine_orders||[]).find(o=>o.id===s.order);const reformActual=s.type==='Reforma'?data.actual?.[s.id]:null;const mayEdit=order&&!order.stages.some(x=>x.status==='Em andamento')&&order.stages.some(x=>x.status==='Programada');const physical=s.order?maintenancePresence(data,s.fleet,s,{mode:'routine',order:s.order,index:s.stageIndex}):maintenancePresence(data,s.fleet,{...s,...reformActual});
 return `<article class="routine-card ${color(s.type)}"${dragAttrs(s,data)}>${dragAttrs(s,data)?'<button type="button" class="btn secondary" data-routine="move-by-date">Reprogramar por data</button>':''}<div class="routine-card-head"><b>${h(s.fleet)}</b>${tag(s.type)}<small>${h(s.status)}</small></div><strong>${h(s.name)}</strong><small>${h(label(data.config.resources.boxes,s.box))} · ${h(hoursText(s))} · ${fmt(s.h,1)} h</small><small>${h(people||'Sem executante')}</small>${presenceSummaryHtml(physical)}${s.order?withdrawalButtonHtml(physical.withdrawal,`data-action="maintenance-manage" data-id="${h(s.order)}" data-stage="${s.stageIndex}" data-command="exit"`):withdrawalButtonHtml(physical.withdrawal,`data-action="physical-withdraw" data-id="${h(s.id)}"`)}${s.order?`<small>O.S. ${h(s.os)} · ${h(s.priority)} · ${fmt(s.pct,1)}%</small>${s.resource_warning?`<small class="red">Revisão necessária: ${h(s.resource_warning)}</small>`:''}${s.missed_window?'<small class="red">Horário previsto ultrapassado · valide a disponibilidade para iniciar</small>':''}${s.overrun_hours>0?`<small class="red">Excesso: ${fmt(s.overrun_hours,1)} h úteis</small>`:''}${s.exit_pending?'<small class="amber">Serviço concluído · saída física pendente</small>':''}${s.impediment?`<small class="amber">Impedimento: ${h(s.impediment)}</small>`:''}${s.impediment_history?.length?`<details><summary>Histórico de impedimentos</summary>${s.impediment_history.map(i=>`<small>${h(i.reason)} · ${fmt(i.hours||0,1)} h úteis · ${i.end?'Encerrado':'Ativo'}</small>`).join('')}</details>`:''}<div class="actions"><button type="button" class="btn primary" data-action="maintenance-manage" data-id="${h(s.order)}" data-stage="${s.stageIndex}">Gerenciar manutenção</button></div><div><div class="actions">${plan&&mayEdit&&s.status==='Programada'?`<button class="btn secondary" data-routine="edit" data-id="${h(s.order)}">Editar programação</button><button class="btn secondary" data-routine="cancel" data-id="${h(s.order)}" data-version="${s.version}">Cancelar ordem</button>`:''}${edit&&s.status==='Programada'&&!routineHasPresence(s)&&s.ready&&!s.dependency_hold?`<button class="btn secondary" data-routine="enter" data-id="${h(s.order)}" data-version="${s.version}" data-stage-index="${s.stageIndex}">Confirmar entrada no box</button>`:''}${edit&&s.status==='Programada'&&s.ready&&!s.dependency_hold?`<button class="btn secondary" data-routine="pointing" data-id="${h(s.order)}" data-version="${s.version}" data-stage-index="${s.stageIndex}">${routineHasPresence(s)?'Iniciar execução':s.missed_window?'Entrar e iniciar (em atraso)':'Entrar e iniciar'}</button>`:''}${plan&&s.status==='Programada'?`<div><div class="actions"><button type="button" class="btn secondary" data-routine="rebook_stage" data-id="${h(s.order)}" data-stage-index="${s.stageIndex}">Reprogramar etapa</button><button type="button" class="btn secondary" data-routine="cancel_stage" data-id="${h(s.order)}" data-stage-index="${s.stageIndex}">Cancelar etapa e sucessoras</button></div></div>`:''}${edit&&s.status==='Em andamento'&&!s.paused?`<button class="btn secondary" data-routine="suspend" data-id="${h(s.order)}" data-stage-index="${s.stageIndex}">Pausar execução</button>`:''}${(plan||edit)&&s.paused?`${plan?`<button class="btn secondary" data-routine="rebook_balance" data-id="${h(s.order)}" data-stage-index="${s.stageIndex}">Reprogramar saldo</button>`:''}${edit?`<button class="btn primary" data-routine="resume" data-id="${h(s.order)}" data-stage-index="${s.stageIndex}">${routineHasPresence(s)?'Retomar execução':'Confirmar retorno e retomar'}</button>`:''}`:''}${edit&&s.order&&['Programada','Em andamento','Encerrada'].includes(s.status)?`<button class="btn secondary" data-routine="edit-details" data-id="${h(s.order)}" data-stage-index="${s.stageIndex}">${s.status==='Encerrada'?'Corrigir atividade / O.S.':'Editar atividade / O.S.'}</button>`:''}${edit&&s.status==='Em andamento'&&!s.paused?`<button class="btn primary" data-routine="pointing" data-id="${h(s.order)}" data-version="${s.version}" data-stage-index="${s.stageIndex}">Editar apontamento</button>`:''}${edit&&s.exit_pending?`<button class="btn secondary" data-routine="exit" data-id="${h(s.order)}" data-version="${s.version}" data-stage-index="${s.stageIndex}">${WITHDRAW_LABEL}</button>`:''}</div></div>`:reformActual&&edit&&reformActual.status==='Em andamento'&&!reformActual.paused?`<div class="actions"><button type="button" class="btn primary" data-action="maintenance-manage" data-id="${h(s.id)}">Gerenciar manutenção</button></div><div><div class="actions"><button class="btn primary" data-action="stage-progress" data-source="agenda" data-id="${h(s.id)}">Registrar avanço</button><button class="btn secondary" data-action="actual-edit" data-source="agenda" data-id="${h(s.id)}">Editar registro</button></div></div>`:''}</article>`;}
function availabilityLabel(p,day,config){
 if(worksOn(p,day,config))return '';
 return unavailableReason(p,day,config)==='FOLGA'?'FOLGA':'Fora da escala';
}
export function worksOn(p,day,config){return personWindows(p,day,config).length>0;}
export function weeklyCapacity(data,week){
 const cfg=data.config,res=cfg.resources,rows=scheduleRows(data,week,false);
 return res.teams.map(t=>{const crew=res.people.filter(p=>p.team===t.id),ids=new Set(crew.map(p=>p.id));
 const hours=Object.fromEntries(['Reforma','Corretiva','Preventiva'].map(type=>[type,rows.filter(r=>r.type===type).reduce((a,r)=>a+r.h*r.people.filter(p=>ids.has(p)).length,0)]));
 const loads=Array.from({length:7},(_,i)=>occupancyDay(data,add(week,i),rows,worksOn,ids));
 const capacity=loads.reduce((n,x)=>n+x.capacity,0);
 const excess=loads.reduce((n,x)=>n+x.excess,0);
 const total=loads.reduce((n,x)=>n+x.used,0),overlap=loads.reduce((n,x)=>n+x.overlap,0),outside=loads.reduce((n,x)=>n+x.outside,0);
 return {team:t.id,capacity,hours,total,excess,overlap,outside};});
}
function resourcePanel(data){
 const rows=data.resource_review||[],changed=data.planning_calendar_changed||data.planning_resources_changed;
 const review=changed?`<details open class="routine-review"><summary>Cadastro alterado · ${rows.length} atividades futuras com incompatibilidades identificadas</summary><p>O plano aprovado não foi alterado. Revise os conflitos e gere nova programação operacional. A verificação não substitui a validação completa do motor.</p>${rows.slice(0,15).map(r=>`<p><b>${h(r.fleet)} · ${h(r.activity)}</b> · ${h(r.start.slice(0,10))}<br>${h(r.reasons.join(' · '))}</p>`).join('')}${rows.length>15?`<details><summary>Mostrar mais (${rows.length-15})</summary>${rows.slice(15).map(r=>`<p>${h(r.fleet)} · ${h(r.activity)} · ${h(r.reasons.join(' · '))}</p>`).join('')}</details>`:''}</details>`:'';
 if(data.scope)return review;
 const cap=weeklyCapacity(data,view.week);
 return review+`<details class="routine-review"><summary>Capacidade semanal por equipe e modalidade (HH)</summary><p>Capacidade nominal pelo calendário e escala atuais, descontadas ausências. Total ocupado deduplicado por executante e turno. Valores por modalidade são demanda bruta; sobreposição e fora da escala podem gerar diferenças.</p><div class="routine-cap-grid">${cap.map(t=>`<div><b>${h(t.team)}</b><small>${fmt(t.total,1)} / ${fmt(t.capacity,1)} HH</small><div class="routine-cap-track">${Object.entries(t.hours).map(([type,hours])=>`<i class="${color(type)}" style="width:${100*hours/Math.max(t.capacity,t.total,1)}%" title="${h(type)}: ${fmt(hours,1)} HH"></i>`).join('')}</div><small>R ${fmt(t.hours.Reforma,1)} · C ${fmt(t.hours.Corretiva,1)} · P ${fmt(t.hours.Preventiva,1)} · ${t.total>t.capacity?'Sobrecarga':'Saldo'} ${fmt(Math.abs(t.capacity-t.total),1)} HH</small></div>`).join('')}</div></details>`;
}
function personBoard(rows,data,days){
 const groups=data.config.resources.teams.map(t=>({t,people:data.config.resources.people.filter(p=>p.team===t.id&&rows.some(r=>r.people.includes(p.id)))})).filter(g=>g.people.length);
 const assigned=reservationsByPerson(rows);
 return groups.map(g=>`<details class="routine-review" open><summary>${h(g.t.id)} · ${g.people.length} executantes programados</summary><div class="routine-people-grid">${g.people.map(p=>`<section><b>${h(p.name||p.id)}</b><small>${h(p.scale||'Calendário geral')}</small>${days.map(d=>{const mine=assigned.get(p.id)?.get(d)||[];return `<div><small>${date(d)} · ${worksOn(p,d,data.config)?'Disponível pela escala':'Fora da escala/calendário'}</small>${mine.map(r=>`<p>${tag(r.type)} <b>${h(r.fleet)}</b> · ${h(r.name)} · ${h(r.start.slice(11,16))}–${h(r.end.slice(11,16))}</p>`).join('')}</div>`;}).join('')}</section>`).join('')}</div></details>`).join('')||'<p>Sem executantes programados no recorte.</p>';
}
const canCost=data=>data.role==='administrador'&&data.grants.includes('finance')&&data.pages.some(p=>p==='costs'||p==='finance');
const costKeys=['planned_labor','planned_material','planned_service','actual_labor','actual_material','actual_service'];
const costNames=['Mão de obra prevista','Material previsto','Serviços previstos','Mão de obra realizada','Material realizado','Serviços realizados'];
const money=n=>new Intl.NumberFormat('pt-BR',{style:'currency',currency:'BRL'}).format(n/100);
function costPanel(data){
 if(!canCost(data))return '';
 const orders=data.routine_orders||[];
 return `<details class="routine-review"><summary>Custos de corretivas e preventivas (separados da reforma)</summary><p>Valores manuais por ordem, não apropriação automática de horas ou estoque.</p>${['Corretiva','Preventiva'].map(t=>{const all=orders.filter(o=>o.type===t&&o.costs_cents),sum=keys=>all.reduce((a,o)=>a+keys.reduce((x,k)=>x+(o.costs_cents[k]||0),0),0);return `<p>${tag(t)} <b>${all.length} ordens com valores</b> · Previsto ${money(sum(costKeys.slice(0,3)))} · Realizado ${money(sum(costKeys.slice(3)))}</p>`;}).join('')}${orders.map(o=>`<p>${h(o.fleet)} · ${h(o.type)} · ${h(o.os)} <button type="button" class="btn secondary" data-routine="cost" data-id="${h(o.id)}">${o.costs_cents?'Editar custos':'Registrar custos'}</button></p>`).join('')}</details>`;
}
function routinePerformance(data){
 const orders=(data.routine_orders||[]),end=add(view.week,7),rows=orders.flatMap(o=>o.stages.map(s=>({...s,type:o.type}))).filter(s=>s.start.slice(0,10)>=view.week&&s.start.slice(0,10)<end&&s.status!=='Cancelada');
 return `<details class="routine-review"><summary>Desempenho das ordens de rotina · semana selecionada</summary><div class="routine-kpis">${['Corretiva','Preventiva'].map(t=>{const all=rows.filter(s=>s.type===t),done=all.filter(s=>s.status==='Encerrada'),onTime=done.filter(s=>s.actual_end&&s.actual_end<=s.end),blocked=all.reduce((n,s)=>n+(s.impediment_history||[]).reduce((a,e)=>a+(e.hours||0),0),0);return `<div>${tag(t)}<b>${done.length}/${all.length} etapas concluídas</b><small>${onTime.length} concluídas no prazo · ${fmt(blocked,1)} h de impedimentos registrados (soma por etapa)</small></div>`;}).join('')}</div></details>`;
}
export function weeklyAdherence(frozen,data,week){
 const end=add(week,7),due=frozen.items.filter(i=>i.end.slice(0,10)>=week&&i.end.slice(0,10)<end);let done=0,unknown=0;
 for(const i of due){let a;if(i.type==='Reforma')a=data.actual?.[i.id];else {const pos=i.id.lastIndexOf(':'),o=(data.routine_orders||[]).find(o=>o.id===i.id.slice(0,pos)),s=o?.stages[Number(i.id.slice(pos+1))];if(!s||s.name!==i.name||s.start!==i.start||s.end!==i.end||s.box!==i.box||o.type!==i.type){unknown++;continue;}a=s;}
  if(a?.status==='Encerrada'&&a.actual_end&&a.actual_end.slice(0,10)>=week&&a.actual_end.slice(0,10)<end)done++;
 }
 return {due:due.length,done,unknown};
}
function monthDays(week){const m=week.slice(0,7),first=m+'-01',last=new Date(+m.slice(0,4),+m.slice(5,7),0).getDate();return Array.from({length:last},(_,i)=>add(first,i));}
function monthlyView(data,days){const rows=[...new Set(days.map(monday))].flatMap(w=>filterWeekRows(scheduleRows(data,w,false),data,view));const first=days[0],offset=(new Date(first+'T12:00').getDay()+6)%7;return `<div class="agenda-month">${['Seg','Ter','Qua','Qui','Sex','Sáb','Dom'].map(d=>`<b>${d}</b>`).join('')}${Array.from({length:offset},()=>'<span></span>').join('')}${days.map(d=>{const rs=rows.filter(r=>r.day===d),n=new Set(rs.map(r=>r.fleet)).size;return `<button class="agenda-month-day" data-routine="month-day" data-day="${h(d)}"><b>${d.slice(8,10)}</b><small>${n} frota(s)</small><small>${fmt(rs.reduce((a,r)=>a+r.h*r.people.length,0),1)} HH</small></button>`;}).join('')}</div><p class="agenda-note">Resumo de serviços reservados, não de disponibilidade. Clique no dia para ver os horários.</p>`;}
export function agendaCSV(rows,data){
 const header=['Data','Frota','Modalidade','Atividade','Box','Início','Fim','Executantes','Horas de serviço','HH','Status','O.S.','Referência','Início aprovado','Fim aprovado','Início real','Fim real'];
 const lines=rows.flatMap(r=>(r.windows?.length?r.windows:[r]).map(w=>{const hours=(Date.parse(w.end)-Date.parse(w.start))/3600000;return [r.day,r.fleet,r.type,r.name,label(data.config.resources.boxes,r.box),w.start,w.end,r.people.map(p=>label(data.config.resources.people,p)).join(' / '),hours.toFixed(2).replace('.',','),(hours*r.people.length).toFixed(2).replace('.',','),r.status,r.os||'',scheduleReference(r,data),r.type==='Reforma'?reformPlanningContext(data,r.id).baseline?.start||'':'',r.type==='Reforma'?reformPlanningContext(data,r.id).baseline?.end||'':'',r.type==='Reforma'?data.actual?.[r.id]?.actual_start||'':r.actual_start||'',r.type==='Reforma'?data.actual?.[r.id]?.actual_end||'':r.actual_end||''];}));
 return '\ufeff'+[header,...lines].map(r=>r.map(csvCell).join(';')).join('\r\n');
}
function downloadAgendaFile(content,name,type){
 const url=URL.createObjectURL(new Blob([content],{type}));
 const link=Object.assign(document.createElement('a'),{href:url,download:name});
 document.body.append(link);link.click();link.remove();
 setTimeout(()=>URL.revokeObjectURL(url),30000);
}
async function exportAgendaData(data,filters,rowsForWeek,format){
 const {start,end}=selectedSchedulePeriod(filters);
 const {exportProjection,exportRange}=await import('./weekly-powerpoint.js');
 const projection=exportProjection(data,exportRange('custom',filters.week,start,end),filters,rowsForWeek,worksOn,officeClock());
 const period=date(start)+(start===end?'':' a '+date(end));
 const formatText=format==='pdf'?'PDF de dados pesquisável':'CSV de horários';
 const confirmed=await askConfirm(`${formatText}\nPeríodo: ${period}\nFiltros: ${projection.filterText}\n${projection.rows.length} registros de programação no recorte.`,'Conferir recorte da exportação');
 if(!confirmed)return;
 const name='PCM-programacao-'+start+(start===end?'':'-a-'+end);
 if(format==='pdf'){
  const {buildWeeklyPdf}=await import('./weekly-pdf.js');
  downloadAgendaFile(buildWeeklyPdf(projection),name+'.pdf','application/pdf');
 }else{
  downloadAgendaFile(agendaCSV(projection.rows,data),name+'.csv','text/csv;charset=utf-8');
 }
}
function withdrawalPreview(data,fleet,activity){
 const entry=data.operational_agenda?.entries?.[fleet];
 const planned=(data.baseline?.plan?.rows||[]).filter(r=>r.fleet===fleet);
 const byId=new Map([...planned,...(entry?.rows||[])].map(r=>[r.id,r]));
 const affected=new Set([activity]);
 for(let size=-1;size!==affected.size;){
  size=affected.size;
  for(const row of byId.values())if(row.deps?.some(id=>affected.has(id)))affected.add(row.id);
 }
 const names=(entry?.rows||[]).filter(r=>affected.has(r.id)).map(r=>r.activity||r.stage||r.id);
 return 'Frota '+fleet+' · retirar da programação: '+names.join(', ')+'?';
}
function lifecycleActions(data,fleet,activity){
 const entry=data.operational_agenda?.entries?.[fleet],withdrawn=data.operational_agenda?.withdrawn?.[fleet];
 const selected=entry?.rows?.find(row=>row.id===activity);
 const lifecycle=reformLifecycleOptions(data,fleet).filter(([key])=>key!=='reprogram').map(([key,label])=>`<button type="button" class="btn secondary btn-default" data-routine="reform-lifecycle" data-kind="${h(key)}" data-fleet="${h(fleet)}">${h(label)}</button>`).join('');
 const planning=operationAllowed(data,'reprogram');
 return `<div class="agenda-stage-actions">${lifecycle}${planning?`<button type="button" class="btn secondary" data-action="reform-priority" data-id="${h(fleet)}">Prioridade operacional (${data.operational_agenda?.priorities?.[fleet]||0})</button>`:''}${selected&&data.actual?.[activity]?.status!=='Encerrada'?`<details><summary>Reserva desta etapa · ${h(selected.activity||selected.stage||activity)}</summary>${operationAllowed(data,'withdraw')?`<button class="btn secondary" data-routine="reform-lifecycle" data-kind="withdraw_reservation" data-fleet="${h(fleet)}" data-activity="${h(activity)}">Retirar reserva da etapa e dependentes</button>`:''}${planning?`<button class="btn secondary" data-routine="move-stage" data-fleet="${h(fleet)}" data-activity="${h(activity)}">Reprogramar etapa e sucessoras</button>`:''}</details>`:''}</div>${withdrawn?`<p class="panel-copy">${withdrawn.kind==='suspended'?'Atendimento suspenso · reative antes de operar':'Reserva retirada · a reforma pode operar com recursos válidos'} · ${h(withdrawn.reason)}</p>`:''}`;
}
export function suspendedPanel(data,expanded=false){
 const list=Object.entries(data.operational_agenda?.withdrawn||{}), routines=routineEntries(data).filter(s=>s.paused||s.dependency_hold);
 const pausedReforms=Object.entries(data.actual||{}).filter(([,r])=>r.paused&&r.status==='Em andamento');
 if(!list.length&&!routines.length&&!pausedReforms.length)return expanded?'<p class="empty">Nenhuma etapa pausada ou retirada.</p>':'';
 return `<details class="agenda-suspended"${expanded?' open':''}><summary>Suspensos / retirados (${list.length+routines.length+pausedReforms.length})</summary>${pausedReforms.map(([id,r])=>{const t=(data.tasks||[]).find(t=>t.id===id);return `<article><b>${h(t?.fleet||id)} · ${h(t?.activity||t?.stage||id)}</b><small>Reforma · ${fmt(r.pct||0,1)}% · ${h(r.pause_reason||r.block||'Pausada')}</small><button class="btn secondary" data-action="maintenance-manage" data-id="${h(id)}">Gerenciar</button></article>`;}).join('')}${list.map(([fleet,r])=>`<article><b>${h(fleet)}</b><small>${h(r.reason)} · ${r.full?'Frota':'Etapas selecionadas'}</small><button class="btn secondary" data-routine="inspect-reform" data-fleet="${h(fleet)}">Gerenciar</button></article>`).join('')}${routines.map(s=>`<article><b>${h(s.fleet)} · ${h(s.name)}</b><small>${h(s.type)} · ${fmt(s.pct,1)}% · ${s.ready_at?'Pronta para retornar':s.dependency_hold?'Sem janela validada':s.resume_booked?'Saldo reprogramado · '+(s.removed_from_box?'fora do box':'no box'):s.removed_from_box?'Fora do box':'No box'} · ${h(s.impediment||s.operational_warning||'')}${s.queue_since?' · Na fila desde '+h(s.queue_since.replace('T',' ')):''}</small><button class="btn secondary" data-action="maintenance-manage" data-id="${h(s.order)}" data-stage="${s.stageIndex}">Gerenciar manutenção</button>${withdrawalButtonHtml(withdrawalState(data,s.fleet,{mode:'routine',stage:s,order:s.order,index:s.stageIndex}),`data-action="maintenance-manage" data-id="${h(s.order)}" data-stage="${s.stageIndex}" data-command="exit"`)}</article>`).join('')}</details>`;
}
const filtersAllowed=new Set(['group','klass','sector','fleet','box','team','person','type','orderSearch']);
const agendaScrollSelectors=['.operational-week-grid','.operational-week-grid .table-wrap','.agenda-drawer-body','.agenda-timeline-scroll','.agenda-live-fold .table-wrap','.agenda-selection','.agenda-kanban-scroll','.agenda-resource-rail'];
export function captureAgendaScroll(host){
 if(!host)return null;
 return {x:window.scrollX,y:window.scrollY,drawer:!!host.querySelector('.agenda-drawer'),folds:[...host.querySelectorAll('.weekly-fleet-fold[open]')].map(el=>el.dataset.boardFold),positions:agendaScrollSelectors.map(selector=>[...host.querySelectorAll(selector)].map(el=>[el.scrollLeft,el.scrollTop]))};
}
export function restoreAgendaScroll(host,saved){
 if(!host||!saved)return;
 const expanded=new Set(saved.folds||[]);for(const el of host.querySelectorAll('.weekly-fleet-fold'))el.open=expanded.has(el.dataset.boardFold);
 agendaScrollSelectors.forEach((selector,i)=>[...host.querySelectorAll(selector)].forEach((el,j)=>{const pos=saved.positions[i]?.[j];if(pos){el.scrollLeft=pos[0];el.scrollTop=pos[1];}}));
 window.scrollTo(saved.x,saved.y);
}
export function mountRoutine(host,data,api,reload,occupancy,notify){if(!host)return;reset(data);
 const weeks=new Map();
 const weekRows=week=>{
  if(!weeks.has(week))weeks.set(week,scheduleRows(data,week,false));
  if(weeks.size>8)weeks.delete(weeks.keys().next().value);
  return weeks.get(week);
 };
 const render=()=>{const scroll=captureAgendaScroll(host);const md=view.month?monthDays(view.week):null;const rows=md?[...new Set(md.map(monday))].flatMap(w=>scheduleRows(data,w)).filter(r=>md.includes(r.day)):filterWeekRows(weekRows(view.week),data,view).filter(r=>!view.daily||r.day===view.day);const allDays=Array.from({length:7},(_,i)=>add(view.week,i));const days=view.daily?[view.day||view.week]:boardDays(data,view.week,rows,add,agendaPlan(data).stays);
 const stays=agendaPlan(data).stays.filter(s=>(view.type==='Todas'||view.type==='Reforma')&&(!view.fleet||s.fleet===view.fleet)&&(!view.box||s.box===view.box)&&!view.team&&!view.person&&s.start<(md?add(md.at(-1),1):view.daily?add(view.day,1):add(view.week,7))+'T00:00'&&s.end>(md?md[0]:view.daily?view.day:view.week)+'T00:00');
 
 
 const inspected=view.inspect;const selected=inspected&&(inspected.fleet?agendaPlan(data).rows.filter(r=>r.fleet===inspected.fleet).map(r=>({...r,day:r.start.slice(0,10),type:'Reforma',name:r.activity||r.stage,h:(r.slots||[r]).reduce((n,w)=>n+(w.minutes??duration(w)*60)/60,0),windows:r.slots||[r],status:data.actual?.[r.id]?.status||'Não iniciada'})):routineEntries(data).filter(r=>r.order===inspected.order&&r.stageIndex===inspected.stage).map(r=>({...r,day:r.start.slice(0,10),h:(r.planned_slots||[r]).reduce((n,w)=>n+(w.minutes??duration(w)*60)/60,0),windows:r.planned_slots||[r]})));
 const activeUnreserved=inspected?.fleet&&inspected.activity&&data.actual?.[inspected.activity]?.status==='Em andamento'&&!selected?.some(r=>r.id===inspected.activity);
 const earlyAction=inspected?.fleet&&inspected.activity&&(data.grants.includes('approve')||data.grants.includes('technical_approve'))&&data.operation_blockers?.[inspected.activity]&&!data.actual?.[inspected.activity]?.actual_start?`<button type="button" class="btn secondary" data-action="actual-edit" data-source="agenda" data-id="${h(inspected.activity)}">Autorizar antecipação</button>`:'';
 const authorizedStart=inspected?.fleet&&inspected.activity&&data.grants.includes('edit')&&data.actual?.[inspected.activity]?.precedence_exception?.state==='authorized'&&!data.actual[inspected.activity].actual_start&&!data.operation_blockers?.[inspected.activity]?`<button type="button" class="btn primary" data-action="stage-quick" data-kind="start" data-source="agenda" data-id="${h(inspected.activity)}">Iniciar atividade liberada</button>`:'';
 const unreservedAction=activeUnreserved&&data.grants.includes('edit')&&!data.actual[inspected.activity].paused?`<button type="button" class="btn primary" data-action="stage-progress" data-source="agenda" data-id="${h(inspected.activity)}">Apontar avanço</button>`:'';
 const drawer=view.pick||view.draft||view.batch||cc.open();
 const weeklyRows=weekRows(view.week), now=officeClock(), boxes=boxAgenda(data,now), waiting=view.orderSearch?[]:waitingReforms(data,view.week,view);
 const detail=inspected?`<div class="agenda-selection" tabindex="-1"><header><b>Manutenção selecionada</b><button class="btn secondary" data-routine="close-drawer" aria-label="Fechar detalhes">×</button></header>${inspected.fleet?`<h3>${h(inspected.fleet)} / ${h(data.config.equipment.find(a=>a.fleet===inspected.fleet)?.equipment||'Equipamento')}</h3>${admissionDetail(data,inspected.fleet,inspected.activity,currentMaintenance(data))}${inspected.activity&&data.actual?.[inspected.activity]?`<div class="agenda-detail-progress"><b>Avanço físico · ${fmt(data.actual[inspected.activity].pct||0,1)}%</b><div class="agenda-live-progress"><i style="width:${Math.max(0,Math.min(100,Number(data.actual[inspected.activity].pct)||0))}%"></i></div><small>Saldo técnico: ${data.actual[inspected.activity].remaining_hours!=null?fmt(data.actual[inspected.activity].remaining_hours,1)+' h':'Não informado'}</small></div>`:''}`:''}<div class="actions">${inspected.fleet?`<button type="button" class="btn secondary" data-action="fleet-drawer" data-id="${h(inspected.fleet)}">Abrir frota ${h(inspected.fleet)} no painel</button>`:''}${inspected.fleet&&data.operational_agenda?.enabled&&data.grants.includes('plan')?`<button class="btn primary" data-routine="move-reform" data-fleet="${h(inspected.fleet)}">Reprogramar / saldo</button>`:''}</div>${inspected.fleet?lifecycleActions(data,inspected.fleet,inspected.activity):''}${inspected.activity?planningContextHtml(data,inspected.activity):''}${inspected.activity?`<div class="actions"><button class="btn primary" data-action="maintenance-manage" data-id="${h(inspected.activity)}">Gerenciar execução</button></div>`:''}${earlyAction}${authorizedStart}${unreservedAction}${selected?.length?[...new Map(selected.filter(r=>!inspected.activity||r.id===inspected.activity).map(r=>[(r.id||r.order+':'+r.stageIndex)+':'+r.day,r])).values()].map(r=>card(r,data)).join(''):'<p>Sem etapas reservadas nesta agenda. Use Gerenciar execução para operar a reforma.</p>'}<p class="routine-action-error routine-error" role="alert"></p></div>`:'<div class="agenda-selection"><h3>Manutenção selecionada</h3><p class="panel-copy">Selecione um cartão para ver horários, técnicos, box e ações.</p></div>';
 const visibleIds=weekResourceIds(data,rows,view);
 const peopleFilter=id=>visibleIds.has(id);
 const cap=Array.from({length:7},(_,i)=>occupancyDay(data,add(view.week,i),weeklyRows,worksOn,visibleIds)).map(x=>({capacity:x.capacity,total:x.used,excess:x.excess,overlap:x.overlap,outside:x.outside}));
 const summary=agendaSummary(data,view.week,rows,cap,boxes,now,waiting.length);
 const filtersActive=Object.entries({group:'Grupo',klass:'Classe',sector:'Setor',fleet:'Frota',box:'Box',team:'Equipe',person:'Executante',type:'Modalidade',orderSearch:'O.S.'}).filter(([key])=>view[key]&&view[key]!=='Todas');
 const filterCount=[view.orderSearch,view.group,view.klass,view.sector,view.fleet,view.box,view.team,view.person,view.type!=='Todas'].filter(Boolean).length;const filtersOpen=host.querySelector('.agenda-filter')?.open??false;
 updateAgenda(host,`<section class="panel routine-board agenda-workspace"><div class="panel-head"><div><h2>${view.mode==='board'?'Quadro semanal inteligente':view.mode==='days'?'Central de controle da oficina':view.mode==='teams'?'Ocupação por equipe':'Agenda operacional'}</h2><p class="panel-copy">${view.mode==='board'?'Cartões por dia · organize e valide':view.mode==='days'?'Programação diária · recursos, filas e execução':view.mode==='teams'?'Mapa de calor da semana · equipes × dias':''}</p></div><div class="actions" style="display:flex;flex-wrap:wrap;min-width:0">${data.grants.includes('plan')?'<button class="btn primary" data-routine="choose-target">+ Adicionar manutenção</button>':''}${data.grants.includes('edit')?'<button class="btn secondary" data-routine="closed-orders">Consultar etapas encerradas</button>':''}${data.grants.includes('plan')?'<button class="btn secondary" data-routine="batch">Programar lote</button>':''}<details class="agenda-export-menu"><summary class="btn secondary">Exportar recorte</summary><div class="actions"><button type="button" class="btn secondary" data-routine="export-pdf" title="PDF fiel à tela, com conteúdo em imagem" aria-label="Exportar PDF fiel à tela, conteúdo em imagem">${icon('pdf')}<span>PDF da página (imagem)</span></button><button type="button" class="btn secondary" data-routine="export-pptx" title="PowerPoint fiel à tela, com imagens sem edição de texto" aria-label="Exportar PowerPoint fiel à tela, com imagens sem edição de texto">${icon('presentation')}<span>PowerPoint da página (imagem)</span></button><button type="button" class="btn secondary" data-routine="export-data-pdf">PDF de dados pesquisável</button><button type="button" class="btn secondary" data-routine="export">CSV de horários</button><button class="btn secondary" data-routine="export-teams">Equipes em Excel</button></div></details><button class="btn secondary" data-routine="fullscreen">Tela cheia</button></div></div>

 <div class="week-controls"><strong class="week-range"><small>${view.daily?'Dia da programação':'Semana da programação'}</small>${view.daily?date(view.day):date(view.week).slice(0,5)+' a '+date(add(view.week,6))}</strong><div class="actions" role="group" aria-label="Navegar por semanas"><button class="btn secondary" data-routine="prev" aria-label="${view.daily?'Dia anterior':'Semana anterior'}">‹ ${view.daily?'Dia anterior':'Semana anterior'}</button><button class="btn secondary" data-routine="today">${view.daily?'Hoje':'Semana atual'}</button><button class="btn secondary" data-routine="next" aria-label="${view.daily?'Próximo dia':'Próxima semana'}">${view.daily?'Próximo dia':'Próxima semana'} ›</button></div><div class="week-views" role="group" aria-label="Modo de exibição">${[['shift','Dia'],['people','Por executante'],['teams','Por equipe'],['board','Quadro semanal'],['paused','Pausadas e reprogramação']].map(([key,name])=>`<button type="button" data-routine="mode" data-mode="${key}" aria-pressed="${key===view.mode}">${name}</button>`).join('')}</div><form class="agenda-fleet-search" id="agenda-fleet-search"><input name="fleetSearch" type="search" placeholder="Frota ou O.S." aria-label="Pesquisar frota ou ordem de serviço" value="${h(view.orderSearch||view.fleet)}" list="agenda-fleet-options"><datalist id="agenda-fleet-options">${data.config.equipment.map(a=>`<option value="${h(a.fleet)}"></option>`).join('')}</datalist><button class="btn secondary" type="submit">Buscar</button></form></div>
 ${view.mode==='shift'?shiftList(rows,data,view.day||data.today,inspected?detail:''):''}
 ${view.mode==='paused'?suspendedPanel(data,true)+(inspected?detail:''):`<details class="agenda-filter"${filtersOpen?' open':''}><summary>Filtros${filterCount?` (${filterCount})`:``}</summary><div class="routine-controls"><label>Grupo ${field('filterGroup',view.group||'',[['','Todos'],...[...new Set(data.config.equipment.map(a=>a.group).filter(Boolean))].sort().map(x=>[x,x])])}</label><label>Classe ${field('filterClass',view.klass||'',[['','Todas'],...[...new Set(data.config.equipment.map(a=>a.class).filter(Boolean))].sort().map(x=>[x,x])])}</label><label>Setor ${field('filterSector',view.sector||'',[['','Todos'],...[...new Set(data.config.resources.teams.flatMap(t=>t.skills||[]))].sort().map(x=>[x,x])])}</label><label>Modalidade ${field('filterType',view.type,['Todas','Reforma','Corretiva','Preventiva','Centro de custo'].map(x=>[x,x]))}</label><label>Frota ${field('filterFleet',view.fleet,[['','Todas'],...data.config.equipment.map(a=>[a.fleet,a.fleet+' · '+(equipmentName(data,a.fleet)||missingEquipmentName)])])}</label><label>Box ${field('filterBox',view.box,[['','Todos'],...data.config.resources.boxes.map(b=>[b.id,b.name||b.id])])}</label><label>Equipe ${field('filterTeam',view.team,[['','Todas'],...data.config.resources.teams.map(t=>[t.id,t.name||t.id])])}</label><label>Executante ${field('filterPerson',view.person,[['','Todos'],...data.config.resources.people.map(p=>[p.id,p.name||p.id])])}</label><button class="btn secondary" data-routine="reset-filters">Limpar filtros</button></div></details>
 ${filtersActive.length?`<div class="agenda-active-filters">${filtersActive.map(([key,label])=>`<button type="button" class="btn secondary" data-routine="clear-filter" data-key="${key}" aria-label="Remover filtro ${h(label)}">${h(label)} · ${h(view[key])} ×</button>`).join('')}</div>`:''}
 ${!data.operational_agenda?.enabled&&data.grants.includes('plan')&&!data.scope?`<div class="setup-callout"><p><strong>Plano aprovado como referência.</strong> Ative a agenda independente para reservar outras datas. A programação não impede a execução da reforma.</p><button class="btn primary" data-routine="enable-agenda">Ativar programação semanal</button></div>`:''}
 ${data.scope?'<p class="notice">Visão restrita; disponibilidade sujeita à validação no servidor.</p>':''}
 ${(data.operational_agenda?.live_issues||[]).length?`<details class="agenda-review-alert"><summary>${data.operational_agenda.live_issues.length} situação(ões) exigem revisão</summary>${data.operational_agenda.live_issues.map(i=>`<p><b>${h(i.fleet)}</b> · ${h(i.reason)}</p>`).join('')}</details>`:''}
 <details class="agenda-live-fold agenda-current"${view.liveOpen?' open':''}><summary>Consultar oficina ao vivo</summary>${maintenancePanel(data)}</details>

 ${agendaKpis(summary,view.mode,!!data.scope)}${categoryLegend()}<div class="agenda-reference-note"><strong>Plano aprovado</strong> é a referência; <strong>reserva operacional</strong> organiza a previsão; <strong>realizado</strong> registra a execução. A programação não trava frotas de reforma.</div>
 ${view.mode==='days'?`<div class="agenda-day-picker"><label>Dia da programação <input type="date" name="agendaDay" value="${h(view.day||view.week)}"></label>${allDays.map(d=>`<button class="btn secondary" data-routine="select-day" data-day="${h(d)}" aria-pressed="${d===(view.day||view.week)}">${date(d).slice(0,5)}</button>`).join('')}</div>`:''}
 ${view.month?'':weekOverview(data,boardDays(data,view.week,weeklyRows,add),weeklyRows,worksOn,visibleIds,{collapsed:view.overviewHidden??true})}
 <p class="routine-message" role="status"></p>${view.mode==='shift'?'':view.mode==='board'?`${weeklyBoard(data,days,rows,waiting,weeklyRows,worksOn,r=>operationalCard(r,data,true,true,true),visibleIds)}${inspected?detail:''}`:`<div class="agenda-main ${!inspected?'agenda-no-selection':''} ${view.mode==='days'?'agenda-main-daily':''}">${view.mode==='days'?resourceRail(boxes,data):''}<section class="agenda-grid-panel"><h3>${view.mode==='days'?'Linha do tempo':view.mode==='teams'?'Ocupação da semana por equipe':'Programação da equipe'}</h3>${view.mode==='days'?timeline(rows.filter(r=>r.day===(view.day||view.week)),data,[view.day||view.week],'people',{daily:true,zoom:view.zoom,peopleFilter,works:worksOn,allRows:weeklyRows}):view.mode==='teams'?teamHeatmap(teamWeek(data,rows,view.week,worksOn,{teams:view.team?new Set([view.team]):null,people:visibleIds,days:new Set(days),filtered:!!filterCount||view.daily})):operationalWeek(rows,data,days,view)}</section>${inspected?detail:''}</div>`}<details class="flow-method" data-pcm-block="week-capacity"><summary>Capacidade detalhada e controles do compromisso</summary>${occupancy?occupancy(weeklyRows,view.week,{...view, fleet:'',box:'',team:'',person:'',group:'',klass:'',sector:'',type:'Todas'}):resourcePanel(data)}${data.grants.includes('plan')&&!data.scope?'<button class="btn secondary" data-routine="freeze">Congelar compromisso semanal</button><button class="btn secondary" data-routine="save-filters">Salvar filtros neste navegador</button>':''}</details><details class="flow-method" data-pcm-block="week-simulate"><summary>Simular atraso e verificar liberações / impedimentos</summary>${controlPanel(data,now)}${deliveryPanel(data)}</details>
 <details class="flow-method" data-pcm-block="week-howto"><summary>Como editar a agenda</summary><p class="agenda-note">Clique para consultar; arraste a primeira ocorrência de uma etapa ainda não iniciada para a data desejada. As sucessoras serão validadas; continuações devem ser reprogramadas pelo painel de detalhes. Datas livres são condicionais à capacidade física.</p></details>
 <details class="agenda-analysis"${host.querySelector('.agenda-analysis')?.open?' open':''}><summary>Aderência da programação</summary>${weeklyAdherencePanels(data,view.week,view)}</details>${agendaAlerts(data)}${suspendedPanel(data)}`}
 ${drawer?`<div class="agenda-shade"><aside class="agenda-drawer" role="dialog" tabindex="-1" aria-label="Detalhes da programação"><header><b>${cc.open()?cc.title():view.batch?'Programar lote':view.draft?'Editar ordem':view.pick?'Programar equipamento':'Detalhes da reserva'}</b><button class="btn secondary" data-routine="close-drawer" aria-label="Fechar">×</button></header><div class="agenda-drawer-body">${cc.open()?cc.drawer(data):batchForm(data)+chooser(data)+orderForm(data)}<p class="routine-drawer-error routine-error" role="alert"></p>${inspected?`<div class="actions">${inspected.fleet?`<button type="button" class="btn secondary" data-action="fleet-drawer" data-id="${h(inspected.fleet)}">Abrir frota ${h(inspected.fleet)} no painel</button>`:''}${inspected.fleet&&data.operational_agenda?.enabled&&data.grants.includes('plan')?`<button class="btn secondary" data-routine="move-reform" data-fleet="${h(inspected.fleet)}">Reprogramar / retirar</button>`:''}</div>${inspected.fleet?lifecycleActions(data,inspected.fleet,inspected.activity):''}${earlyAction}${authorizedStart}${unreservedAction}${selected?.length?[...new Map(selected.map(r=>[(r.id||r.order+':'+r.stageIndex)+':'+r.day,r])).values()].map(r=>card(r,data)).join(''):'<p>Sem etapas nesta semana.</p>'}`:''}</div></aside></div>`:''}</section>`);
 restoreAgendaScroll(host,scroll);if(drawer&&!scroll?.drawer)host.querySelector('.agenda-drawer')?.focus({preventScroll:true});if(view.draft)void refreshEligible(host,data,api);};
 const send=async(payload,button)=>{
  if(['start','progress','finish','resume'].includes(payload.action)){
   const order=(data.routine_orders||[]).find(x=>x.id===payload.id);
   const key=String(payload.os||order?.os||'').replace(/[^a-z0-9]/gi,'').toUpperCase();
   if(!key||/^0+$/.test(key)||['ADEFINIR','SEMOS','NAOINFORMADA','PENDENTE','NA'].includes(key)){
    const os=await askText('Informe a O.S. da manutenção','');
    if(!os?.trim())return;
    payload={...payload,os};
   }
  }
  if(host.dataset.routinePending==='true')return;
  host.dataset.routinePending='true';
  if(button)button.disabled=true;
  try{
   await api('routine',{...payload,database_id:data.database_id});
   view.draft=null;
   view.pick=null;
   if(!['enter','start','progress','finish','exit','suspend','resume','hold','edit_details'].includes(payload.action))view.inspect=null;
   view.batch=null;
   const message={
    save:'Programação salva.',
    agenda_save:'Reserva confirmada.',
    agenda_save_residual:'Reserva do saldo confirmada.',
    agenda_save_optimized:'Reserva confirmada.',
    rebook_stage:'Etapa reprogramada.',
    rebook_balance:'Saldo reprogramado.',
    enter:'Entrada física registrada.',
    exit:'Saída física registrada.'
   }[payload.action]||'Alteração registrada na programação.';
   return await showCommitted({close:render,refresh:reload,notify,message});
  }catch(error){
   const message=host.querySelector('.agenda-drawer .routine-error')||host.querySelector('.agenda-selection .routine-action-error')||host.querySelector('.routine-message');
   if(message)message.textContent=error.message;
  }finally{
   delete host.dataset.routinePending;
   if(button)button.disabled=false;
  }
 };
 const discardDraft=async()=>{
  const draft=view.draft, batch=view.batch;
  if(!editedDrafts.has(draft)&&!editedDrafts.has(batch))return true;
  return await askConfirm('Descartar as alterações desta edição?','Alterações pendentes')&&view.draft===draft&&view.batch===batch;
 };
 const restoreAgendaFocus=()=>{
  const from=view.returnFocus;
  view.returnFocus=null;
  const target=from&&[...host.querySelectorAll('[data-routine]')].find(button=>Object.entries(from).every(([key,value])=>button.dataset[key]===value));
  (target||host.querySelector('[data-routine="choose-target"],[data-routine="today"]'))?.focus({preventScroll:true});
 };
 const closeAgendaSelection=()=>{
  view.pick=null;
  view.draft=null;
  view.inspect=null;
  view.batch=null;
  render();
  restoreAgendaFocus();
 };
 const ccBinding=cc.bind(host,{data:()=>data,api,render:()=>render(),reload,works:worksOn,today:()=>data.today,week:()=>view.week});
 host.addEventListener('toggle',e=>{if(e.target.matches?.('.agenda-live-fold')&&host.contains(e.target))view.liveOpen=e.target.open;},true);
 host.addEventListener('click',e=>{if(e.target.closest('[data-wo=toggle]')){view.overviewHidden=!(view.overviewHidden??true);render();}});
 host.addEventListener('click',e=>{const chip=e.target.closest('#routine-form [data-skip-day],#routine-form [data-skip-off]');if(!chip||!view.draft)return;collect(host);const st=view.draft.stages[+(chip.dataset.skipIndex??chip.dataset.skipOff)];if(!st)return;if(chip.dataset.skipDay)toggleSkip(st,chip.dataset.skipDay);else{const n=skipOffDays(data.config,st,worksOn);const m=host.querySelector('.routine-error');render();const fresh=host.querySelector('.routine-error');if(fresh)fresh.textContent=n?'':'Nenhum executante selecionado de folga no intervalo.';return;}render();});
 host.addEventListener('keydown',async e=>{
  if(e.key!=='Escape'||!(view.pick||view.draft||view.inspect||view.batch))return;
  e.preventDefault();
  e.stopPropagation();
  if(await discardDraft())closeAgendaSelection();
 });
 host.addEventListener('input',e=>{
  if(view.draft&&e.target.closest('#routine-form'))editedDrafts.add(view.draft);
  if(view.batch&&['batchFleets','batchDay'].includes(e.target.name))editedDrafts.add(view.batch);
  markDependencyEdit(e.target);if(e.target.name==='adherenceDimension'||e.target.name==='adherenceType'){view[e.target.name]=e.target.value;render();return;}collect(host);if(view.batch&&['batchFleets','batchDay'].includes(e.target.name)){view.batch[e.target.name==='batchFleets'?'fleets':'day']=e.target.value;delete view.batch.preview;delete view.batch.token;host.querySelector('[data-routine=batch-save]')?.closest('.agenda-reservation')?.remove();}});host.addEventListener('change',e=>{const pick={pickType:'type',pickFleet:'fleet',pickDay:'day'}[e.target.name];if(pick&&view.pick){view.pick[pick]=e.target.value;delete view.pick.preview;delete view.pick.alternatives;delete view.pick.previewToken;render();return;}const k={filterType:'type',filterFleet:'fleet',filterBox:'box',filterTeam:'team',filterPerson:'person',filterGroup:'group',filterClass:'klass',filterSector:'sector'}[e.target.name];if(e.target.name==='agendaDay'){if(!e.target.value)return;view.day=e.target.value;view.week=monday(view.day);render();return;}if(k){collect(host);if(k==='fleet')view.orderSearch='';view[k]=e.target.value;render();host.querySelector('.agenda-filter').open=true;}else {collect(host);if(['multi_shift','start','end'].includes(e.target.name)&&e.target.closest('#routine-form')){render();return;}if(['sector','box','fleet','start','end'].includes(e.target.name)&&view.draft)void refreshEligible(host,data,api);}});
 host.addEventListener('submit',async e=>{if(e.target.id==='agenda-fleet-search'){e.preventDefault();const value=e.target.elements.fleetSearch.value.trim();const fleet=data.config.equipment.some(a=>a.fleet===value);view.fleet=fleet?value:'';view.orderSearch=fleet?'':value;render();return;}if(e.target.id!=='routine-form')return;e.preventDefault();if(host.querySelector('[data-crew-pending=true]'))return;collect(host);const draft=view.draft,payload=JSON.parse(JSON.stringify(draft)),button=e.submitter;if(button)button.disabled=true;try{const result=await api('routine',{...payload,action:'preview_routine',database_id:data.database_id});if(view.draft!==draft)return;const lines=result.stages.map(s=>s.name+' · '+s.start.replace('T',' ')+' a '+s.end.replace('T',' ')+' · '+s.box+' · '+s.people.join(', '));if(await askConfirm('Programação validada. Confirme os horários e recursos:\n'+lines.join('\n')+'\nO servidor verificará novamente antes de salvar.')){if(view.draft===draft)await send({...payload,action:'save'},button);}}catch(err){const n=host.querySelector('.routine-error');if(n)n.textContent=err.message;}finally{if(button)button.disabled=false;}});
 let dragMove=null,dragBusy=false,dropTarget=null;
 const highlight=target=>{dropTarget?.classList.remove('pcm-drop-target');dropTarget=target;dropTarget?.classList.add('pcm-drop-target');};
 const dragState=active=>{if(active)host.dataset.routineDragging='true';else delete host.dataset.routineDragging;};
 const dropError=message=>{const n=host.querySelector('.routine-message')||host.querySelector('.routine-error');if(n)n.textContent=message;};
 host.addEventListener('dragstart',e=>{const card=e.target.closest('[data-drag-order],[data-drag-fleet],[data-drag-waiting]');if(!card||dragBusy)return;dragMove={id:card.dataset.dragOrder,fleet:card.dataset.dragFleet,activity:card.dataset.dragActivity,stage:card.dataset.dragStage,day:card.dataset.dragDay,waiting:card.dataset.dragWaiting};dragState(true);e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',JSON.stringify(dragMove));});
 host.addEventListener('dragend',()=>{dragMove=null;highlight(null);if(!dragBusy)dragState(false);});
 host.addEventListener('dragover',e=>{if(dragMove&&!dragBusy&&e.target.closest('[data-routine-day]')&&data.grants.includes('plan')){e.preventDefault();highlight(e.target.closest('[data-routine-day]'));e.dataTransfer.dropEffect='move';}});
 host.addEventListener('drop',async e=>{const target=e.target.closest('[data-routine-day]');if(!target||!dragMove||dragBusy||!data.grants.includes('plan'))return;e.preventDefault();const move=dragMove;dragMove=null;highlight(null);dragBusy=true;try{const p=dropProposal(data,move,target.dataset.routineDay,target.closest('[data-board-group]')?.dataset.boardGroup);if(!p)return;if(p.waiting){view.inspect=null;view.draft=null;view.pick={fleet:p.waiting,type:'Reforma',day:p.day};render();return;}const result=await api('routine',p.preview);if(await askConfirm(dropConfirmation(p,result)))await send({...p.save,preview_token:result.preview_token});}catch(error){dropError(error.message);}finally{dragBusy=false;dragState(false);}});
 host.addEventListener('click',async e=>{const b=e.target.closest('[data-routine="suggest"]');if(!b)return;collect(host);const i=+b.dataset.index,s=view.draft?.stages[i];if(!s)return;const node=host.querySelector(`[data-alternatives="${i}"]`);b.disabled=true;try{let crew=s.people.length;if(!crew){const v=await askText('Quantidade de executantes necessários','1');if(v===null)return;crew=Number(v);}const strategy=s.people.length?await askChoice('Como buscar alternativas?',[['keep','Manter executantes selecionados'],['replace','Buscar também outros executantes habilitados']]):'replace';if(strategy===null)return;const response=await api('routine',{action:'suggest',id:view.draft.id,database_id:data.database_id,fleet:view.draft.fleet,stage:strategy==='replace'?{...s,people:[]}:s,crew});if(!node?.isConnected)return;node.replaceChildren();const msg=document.createElement('p');msg.textContent=[response.note,searchLimitsText(response.search),response.impact?response.impact.coincidences+' atividade(s) da reforma coincidem com o horário solicitado. Não é previsão de atraso.':''].filter(Boolean).join(' ');node.append(msg);for(const candidate of response.alternatives){const button=document.createElement('button');button.type='button';button.className='btn secondary';button.textContent=date(candidate.start.slice(0,10))+' '+candidate.start.slice(11,16)+'–'+candidate.end.slice(11,16)+' · '+candidate.people.map(p=>label(data.config.resources.people,p)).join(', ');button.addEventListener('click',()=>{collect(host);Object.assign(view.draft.stages[i],candidate);render();});node.append(button);}}catch(err){if(node)node.textContent=err.message;}finally{b.disabled=false;}});
 host.addEventListener('click',async e=>{const b=e.target.closest('[data-routine]');if(!b)return;collect(host);const a=b.dataset.routine;
 if(['close-drawer','discard','new','choose-target','batch','inspect-reform','inspect-order','edit','toggle-adherence'].includes(a)&&!await discardDraft())return;
 if(['new','choose-target','batch','inspect-reform','inspect-order'].includes(a))view.returnFocus={...b.dataset};
 if(view.draft&&['add','remove','backlog-fill','suggest'].includes(a))editedDrafts.add(view.draft);
 if(a==='reform-lifecycle'){
  if(host.dataset.routinePending==='true')return;
  host.dataset.routinePending='true';b.disabled=true;
  try{const result=await runReformLifecycle(data,b.dataset.fleet,b.dataset.kind,{api,confirm:askConfirm,text:askText,suspend:askReservationSuspension,activity:b.dataset.activity});if(result)await showCommitted({refresh:reload,notify,message:'Situação operacional registrada.'});}
  catch(error){dropError(error.message);}finally{b.disabled=false;delete host.dataset.routinePending;}
  return;
 }
 if(a==='clear-filter'&&filtersAllowed.has(b.dataset.key)){view[b.dataset.key]=b.dataset.key==='type'?'Todas':'';render();return;}
 if(a==='move-by-date'){
  const row=b.closest('.routine-card').dataset;
  const target=await askText('Nova data (AAAA-MM-DD)',row.dragDay,'Reprogramar por data');
  if(!target)return;
  try{
   const proposal=dropProposal(data,{id:row.dragOrder,stage:row.dragStage,fleet:row.dragFleet,activity:row.dragActivity,day:row.dragDay},target);
   if(!proposal)return;
   const result=await api('routine',proposal.preview);
   if(await askConfirm(dropConfirmation(proposal,result)))await send({...proposal.save,preview_token:result.preview_token},b);
  }catch(error){const message=b.closest('.agenda-selection,.agenda-drawer')?.querySelector('.routine-error');if(message)message.textContent=error.message;else dropError(error.message);}
  return;
 }
 if(['export-pdf','export-pptx','export-data-pdf','export'].includes(a))b.closest('details')?.removeAttribute('open');const o=(data.routine_orders||[]).find(x=>x.id===b.dataset.id);if(o&&['pointing','enter','start','progress','finish','hold','exit','suspend','resume','ready_return'].includes(a)){
 const i=Number(b.dataset.stageIndex||0),stage=o.stages[i];if(!stage)return;
 const action=a==='hold'?'finish':a,request={id:o.id,version:o.version,stage:i,database_id:data.database_id};
 const actions=a==='pointing'?(stage.status==='Programada'?['start']:['progress','finish','swap_crew']):[action];
 const physical=maintenancePresence(data,o.fleet,stage,{mode:'routine',order:o.id,index:i});const leave=withdrawalState(data,o.fleet,{mode:'routine',stage,order:o.id,index:i,exclude:['routine:'+o.id+':'+i]});const safeActions=actions.map(key=>key==='exit'?[key,WITHDRAW_LABEL,physical.withdrawal.reason]:key);const values=await askExecution({order:{...o,equipment:equipmentName(data,o.fleet)||missingEquipmentName},stage,actions:safeActions,catalog:data.impediment_catalog,physical,leaveReason:leave.reason,chooseCrew:async cmd=>(await api('routine',{...request,...cmd,action:'crew_alternatives',operation:cmd.action})).options});
 if(values)await send({...request,...values},b);return;
}if(a==='closed-orders'){
 const stages=routineEntries(data).filter(s=>s.status==='Encerrada').sort((x,y)=>String(y.actual_end).localeCompare(String(x.actual_end)));
 if(!stages.length){await askChoice('Nenhuma etapa encerrada no seu escopo.',[['','Voltar']]);return;}
 const pick=await askChoice('Etapas encerradas · selecione a baixa',stages.map((s,i)=>[String(i),[s.actual_end?.replace('T',' '),s.fleet,s.type,s.name,'O.S. '+s.os].join(' · ')]));
 if(pick!=null){const s=stages[Number(pick)];view.inspect={order:s.order,stage:s.stageIndex};view.mode='board';render();host.querySelector('.agenda-selection')?.scrollIntoView({block:'center'});}return;
 }else if(a==='classify-cause'){const cause=await askChoice('Por que este compromisso não foi cumprido no prazo?',causeOptions(data));if(!cause)return;let note='';if(cause==='Outro'){note=await askText('Descreva o motivo (até 200 caracteres)','');if(!note?.trim())return;}return send({action:'agenda_cause',id:b.dataset.key,cause,note},b);}else if(a==='toggle-adherence'){view.adherence=!view.adherence;view.inspect=null;view.pick=null;view.draft=null;render();}else if(a==='move-stage'){const fleet=b.dataset.fleet,activity=b.dataset.activity;let day=await askText('Nova data da etapa (AAAA-MM-DD)',data.today);if(!day)return;b.disabled=true;try{const common={database_id:data.database_id,revision:data.revision,fleet,activity};let r;try{r=await api('routine',{...common,action:'agenda_stage_preview',date:day});}catch(error){if(!await askConfirm(error.message+'\nBuscar datas alternativas?'))return;const found=await api('routine',{...common,action:'agenda_stage_alternatives',date:day});if(!found.alternatives.length)throw Error(found.note);const chosen=await askChoice('Selecione a data validada',found.alternatives.map((x,i)=>[String(i),date(x.date)+' · entrega '+date(x.entry.end.slice(0,10))]));if(chosen===null)return;r=found.alternatives[+chosen];day=r.date;}if(await askConfirm('Proposta: '+r.entry.start.slice(0,16)+' a '+r.entry.end.slice(0,16)+'. Confirmar alteração das etapas afetadas?'))await send({action:'agenda_stage_save',revision:data.revision,fleet,activity,date:day,preview_token:r.preview_token},b);}catch(e){const n=host.querySelector('.routine-error')||host.querySelector('.routine-message');if(n)n.textContent=e.message;}finally{b.disabled=false;}}else if(['suspend-reform','withdraw-stage','priority-reform','resume-reform'].includes(a)){
 const fleet=b.dataset.fleet;
 if(a==='priority-reform'){
  const value=await askText('Prioridade operacional (0–100; maior primeiro)',String(data.operational_agenda?.priorities?.[fleet]||0));
  if(value!==null){const reason=await askText('Justificativa da prioridade (3 a 500 caracteres)',data.operational_agenda?.priority_details?.[fleet]?.reason||'');if(reason?.trim())await send({action:'agenda_priority',fleet,revision:data.revision,priority:Number(value),reason:reason.trim()},b);}
 }else if(a==='resume-reform'){
  const task=(data.tasks||[]).find(row=>row.fleet===fleet&&data.actual?.[row.id]?.paused);
  if(task){view.inspect={fleet,activity:task.id};render();const action=host.querySelector('[data-action="maintenance-manage"]');action?.click();}
 }else{
  try{const result=await runReformLifecycle(data,fleet,a==='suspend-reform'?'suspend_attendance':'withdraw_reservation',{api,confirm:askConfirm,text:askText,suspend:askReservationSuspension,activity:b.dataset.activity});if(result)await showCommitted({refresh:reload,notify,message:'Situação operacional registrada.'});}catch(error){dropError(error.message);}
 }
}else if(a==='simulate-delay'){const panel=b.closest('.agenda-scenario'),fleet=panel.querySelector('[data-scenario-fleet]').value,days=Number(panel.querySelector('[data-scenario-days]').value);panel.querySelector('[data-scenario-result]').textContent=scenarioText(simulateDelay(data,fleet,days,officeClock()));}else if(a==='batch'){view.pick=null;view.draft=null;view.inspect=null;view.batch={fleets:'',day:data.today>=view.week&&data.today<add(view.week,7)?data.today:view.week};render();}else if(a==='batch-preview'&&view.batch){const d=view.batch,fleets=d.fleets.split(/[\s,;]+/).filter(Boolean),day=d.day,raw=d.fleets;delete d.preview;delete d.token;host.querySelector('[data-routine=batch-save]')?.closest('.agenda-reservation')?.remove();b.disabled=true;void api('routine',{action:'agenda_batch_preview',database_id:data.database_id,revision:data.revision,fleets,date:day}).then(r=>{if(view.batch===d&&d.day===day&&d.fleets===raw){d.preview=r.entries;d.token=r.preview_token;render();}}).catch(err=>{const n=host.querySelector('.routine-pick-error');if(n)n.textContent=err.message;}).finally(()=>{b.disabled=false;});}else if(a==='batch-save'&&view.batch?.preview){const d=view.batch;view.week=monday(d.preview[0].start.slice(0,10));view.month=false;view.daily=false;void send({action:'agenda_batch_save',revision:data.revision,fleets:d.fleets.split(/[\s,;]+/).filter(Boolean),date:d.day,preview_token:d.token},b);}else if(a==='close-drawer'){closeAgendaSelection();}else if(a==='inspect-reform'||a==='inspect-order'){view.pick=null;view.draft=null;view.inspect=a==='inspect-reform'?{fleet:b.dataset.fleet,activity:b.dataset.activity}:{order:b.dataset.id,stage:+b.dataset.stageIndex};render();host.querySelector('.agenda-selection')?.focus();}else if(a==='move-reform'){view.inspect=null;view.pick={fleet:b.dataset.fleet,type:'Reforma',day:view.week<data.today?data.today:view.week};render();}else if(a==='range'){view.month=b.dataset.mode==='month';view.daily=b.dataset.mode==='day';view.day=view.week;if(!view.month)view.week=monday(view.week);render();}else if(a==='zoom-in'||a==='zoom-out'){view.zoom=Math.min(2.5,Math.max(.75,view.zoom+(a==='zoom-in'?.25:-.25)));render();}else if(a==='month-day'){view.month=false;view.daily=true;view.day=b.dataset.day;view.week=monday(view.day);render();}else if(a==='export-pdf'||a==='export-pptx'){if(host.dataset.agendaExportBusy)return;host.dataset.agendaExportBusy='true';b.disabled=true;const n=host.querySelector('.routine-message');try{const m=await import('./agenda-page-export.js');await m.exportAgendaPage(host,a==='export-pdf'?'pdf':'pptx',view.week);}catch(err){if(n)n.textContent='Não foi possível exportar a página: '+err.message;}finally{b.disabled=false;delete host.dataset.agendaExportBusy;} }else if(a==='export-data-pdf'||a==='export'){
 if(host.dataset.agendaExportBusy)return;
 host.dataset.agendaExportBusy='true';b.disabled=true;
 const filters={...view},status=host.querySelector('.routine-message');
 try{
  await exportAgendaData(data,filters,(week,filtered)=>filtered?filterWeekRows(weekRows(week),data,filters):weekRows(week),a==='export-data-pdf'?'pdf':'csv');
 }catch(error){if(status)status.textContent='Não foi possível exportar os dados: '+error.message;}
 finally{b.disabled=false;delete host.dataset.agendaExportBusy;}}else if(a==='export-teams'){const selected=selectedScheduleRows(data,view),ids=weekResourceIds(data,selected,view);downloadTeamWorkbook(teamWeek(data,selected,view.week,worksOn,{teams:view.team?new Set([view.team]):null,people:ids,days:view.daily||view.mode==='days'?new Set([view.day||view.week]):null,filtered:true}),{organization:data.config.organization,season:data.config.season});}else if(a==='team-open'){view.team=b.dataset.team;view.mode='people';render();}else if(a==='backlog-fill'&&view.draft){const i=+b.dataset.index,stage=view.draft.stages[i],note=host.querySelector(`[data-backlog-note="${i}"]`);b.disabled=true;
 try{let hours=String(stage.backlog_hours||'').replace(',','.');
  if(!hours){const hint=await api('routine',{action:'backlog_hint',fleet:view.draft.fleet||'',name:stage.name||''});if(!hint.hours){if(note)note.textContent='Sem histórico para "'+(stage.name||'esta atividade')+'". Informe o backlog.';return;}hours=String(hint.hours);stage.backlog_hours=hint.hours;if(note)note.textContent='Sugestão: '+fmt(hint.hours,2)+' HH (mediana de '+hint.count+' etapa(s) '+hint.source+'). Confira antes de salvar.';}
  const crew=Math.max(1,parseInt(stage.crew_plan||stage.people?.length||1,10)||1);
  const w=await api('routine',{action:'backlog_window',start:stage.start,backlog_hours:hours,crew,skip_days:stage.skip_days||[],people:stage.people||[],skip_off:true});
  Object.assign(stage,{start:w.start,end:w.end,multi_shift:w.multi_shift,crew_plan:crew,skip_days:w.skip_days||[]});render();
  const fresh=host.querySelector(`[data-backlog-note="${i}"]`);if(fresh)fresh.textContent=`Término calculado: ${w.end.slice(8,10)}/${w.end.slice(5,7)} às ${w.end.slice(11,16)} · ${fmt(w.duration_hours,2)} h de serviço com ${crew} executante(s) em ${w.windows} janela(s) de turno${w.multi_shift?' (vários turnos marcado)':''}${w.skip_days?.length?' · '+w.skip_days.length+' dia(s) sem execução (folga ou pausa)':''}.`;
 }catch(error){if(note)note.textContent=error.message;}finally{b.disabled=false;}}else if(a==='fullscreen'){const el=host.querySelector('.agenda-workspace');if(document.fullscreenElement)document.exitFullscreen?.();else el?.requestFullscreen?.().catch(()=>{});}else if(a==='save-filters'){const ok=updatePreferences(data,{agenda:Object.fromEntries(['mode','zoom','type','fleet','box','team','person'].map(k=>[k,view[k]]))});const n=host.querySelector('.routine-message');if(n)n.textContent=ok?'Visão salva neste navegador.':'Não foi possível salvar as preferências.';}else if(a==='reset-filters'){Object.assign(view,{orderSearch:'',type:'Todas',fleet:'',box:'',team:'',person:'',group:'',klass:'',sector:''});render();}else if(a==='freeze'){if(await askConfirm('Congelar a referência desta semana? Alterações posteriores não mudarão esta referência.'))void send({action:'agenda_freeze',revision:data.revision,week:view.week},b);}else if(a==='cost'&&o&&canCost(data)){const costs={};for(const [i,k] of costKeys.entries()){const v=await askText(costNames[i]+' (R$)',String((o.costs_cents?.[k]||0)/100).replace('.',','));if(v===null)return;costs[k]=v.trim().replace(',','.');}void send({action:'cost',id:o.id,version:o.version,costs},b);}else if(a==='mode'){view.mode=b.dataset.mode;view.daily=view.mode==='shift';view.month=false;if(!view.day||monday(view.day)!==view.week)view.day=data.today>=view.week&&data.today<add(view.week,7)?data.today:view.week;render();}else if(a==='select-day'){view.day=b.dataset.day;view.week=monday(view.day);render();}else if(a==='waiting-reform'){view.inspect=null;view.draft=null;view.pick={fleet:b.dataset.fleet,type:'Reforma',day:b.dataset.day|| (view.week<data.today?data.today:view.week)};render();}else if(a==='clone'&&o){const origin=o.stages[0].start.slice(0,10),shift=Math.round((Date.parse(view.week)-Date.parse(origin))/86400000);view.draft={id:uuid(),version:0,fleet:o.fleet,type:'Preventiva',description:o.description,os:'A DEFINIR',priority:o.priority,stages:o.stages.filter(s=>s.status!=='Cancelada').map(s=>({name:s.name,sector:s.sector,box:s.box,people:[...s.people],multi_shift:!!s.multi_shift,start:add(s.start.slice(0,10),shift)+s.start.slice(10),end:add(s.end.slice(0,10),shift)+s.end.slice(10)}))};if(!view.draft.stages.length)view.draft.stages=[blank(view.week)];render();}else if(a==='prev'||a==='next'||a==='today'||a==='jump'){if(view.month){const m=view.week.slice(0,7);const dt=new Date(+m.slice(0,4),+m.slice(5,7)-1+(a==='prev'?-1:1),1,12);view.week=a==='today'?data.today:a==='jump'?b.dataset.day:dt.getFullYear()+'-'+String(dt.getMonth()+1).padStart(2,'0')+'-01';view.day=view.week;}else if(view.daily){view.day=a==='today'?data.today:a==='jump'?b.dataset.day:add(view.day||view.week,a==='prev'?-1:1);view.week=monday(view.day);}else{view.week=a==='today'?monday(data.today):a==='jump'?monday(b.dataset.day):add(view.week,a==='prev'?-7:7);view.day=view.week;}render();}else if(a==='new'||a==='choose-target'){
 const day=b.dataset.day||(view.daily?view.day:(data.today>=view.week&&data.today<add(view.week,7)?data.today:view.week));
 const context={day,time:b.dataset.time||'',person:b.dataset.person||''};
 if(cc.canCreate(data)){
  const target=await askChoice('Adicionar manutenção',[['equipment','Equipamento'],['center','Centro de custo']]);
  if(!target)return;
  if(target==='center'){view.batch=null;view.inspect=null;view.draft=null;view.pick=null;cc.create(context,data);render();ccBinding.refresh();return;}
 }
 view.batch=null;view.inspect=null;view.draft=null;cc.close();view.pick={fleet:'',type:'Reforma',...context};render();}else if(a==='close-pick'){view.pick=null;render();restoreAgendaFocus();}else if(a==='enable-agenda'){if(await askConfirm('Ativar agenda independente? As datas da baseline deixam de reservar recursos para a rotina. Use as reservas semanais para organizar a previsão. A reforma pode executar sem reserva, com box, equipe e dependências válidos. O plano aprovado e os apontamentos serão preservados.'))void send({action:'agenda_enable',revision:data.revision,confirmed:true},b);}else if(a==='choose-alternative'&&view.pick){const d=view.pick,o=d.alternatives?.[+b.dataset.index];if(o){d.preview=o.entry;d.previewToken=o.preview_token;d.day=o.entry.requested_date;render();}}else if((a==='preview-reform'||a==='search-reform'||a==='optimize-reform'||a==='alternatives-reform'||a==='residual-reform')&&view.pick){const d=view.pick,requested={fleet:d.fleet,date:d.day};delete d.preview;delete d.previewToken;delete d.alternatives;host.querySelector('[data-routine=reserve-reform]')?.remove();b.disabled=true;void api('routine',{action:a==='alternatives-reform'?'agenda_alternatives':a==='residual-reform'?'agenda_residual':a==='optimize-reform'?'agenda_optimize':a==='search-reform'?'agenda_search':'agenda_preview',database_id:data.database_id,revision:data.revision,...requested}).then(r=>{if(view.pick===d&&d.fleet===requested.fleet&&d.day===requested.date&&d.type==='Reforma'){if(r.alternatives){d.alternatives=r.alternatives;}else{d.preview=r.entry;d.previewToken=r.preview_token;if(r.entry.requested_date)d.day=r.entry.requested_date;}render();}}).catch(err=>{const el=host.querySelector('.routine-pick-error');if(el)el.textContent=err.message;}).finally(()=>{b.disabled=false;});}else if(a==='reserve-reform'&&view.pick?.preview){const d=view.pick;view.week=monday(d.preview.start.slice(0,10));view.month=false;view.daily=false;view.type='Todas';view.fleet='';void send({action:d.preview.strategy==='residual'?'agenda_save_residual':d.preview.strategy==='compact'?'agenda_save_optimized':'agenda_save',revision:data.revision,fleet:d.fleet,date:d.day,preview_token:d.previewToken},b);}else if(a==='pin-reform'&&view.pick){const fleet=view.pick.fleet;void send({action:'agenda_pin',revision:data.revision,fleet,pinned:!data.operational_agenda?.entries?.[fleet]?.pinned},b);}else if(a==='remove-reform'&&(b.dataset.fleet||view.pick?.fleet)){const fleet=b.dataset.fleet||view.pick.fleet;const reason=await askText('Retirar toda a reserva da frota '+fleet+'? Informe o motivo. O plano aprovado e os apontamentos serão preservados.');if(reason?.trim()){const pinned=!!data.operational_agenda?.entries?.[fleet]?.pinned;if(pinned&&!await askConfirm('A reserva está fixada. Confirmar retirada?'))return;void send({action:'agenda_remove',revision:data.revision,fleet,reason,confirm_pinned:pinned},b);}}else if(a==='create-picked'&&view.pick?.fleet&&view.pick?.day){const d=view.pick;view.draft={id:uuid(),version:0,fleet:d.fleet,type:d.type,description:'',os:'A DEFINIR',priority:'Normal',stages:[{...blank(d.day),...(d.time?{start:d.day+'T'+d.time,end:addClockMinutes(d.day+'T'+d.time,30)}:{}),people:d.person?[d.person]:[],sector:data.config.resources.teams.find(t=>t.id===data.config.resources.people.find(p=>p.id===d.person)?.team)?.skills?.length===1?data.config.resources.teams.find(t=>t.id===data.config.resources.people.find(p=>p.id===d.person)?.team).skills[0]:'',box:view.box||''}]};view.pick=null;render();}else if(a==='edit-details'&&o){const stage=+b.dataset.stageIndex;const values=await askRoutineDetails(o.stages[stage],o.os);if(values){if(o.stages.some(s=>s.actual_start)&&values.os!==o.os){if(values.name!==o.stages[stage].name||values.actual_end){const el=host.querySelector('.routine-drawer-error');if(el)el.textContent='Corrija a O.S. separadamente dos demais dados.';return;}const {reviewOrder}=await import('./order-review.js');if(await reviewOrder(api,data.database_id,{mode:'routine',id:o.id,subject:o.fleet,name:o.description,version:o.version,os_before:o.os,proposed:values.os}))await reload();}else void send({action:'edit_details',id:o.id,version:o.version,stage,...values},b);}}else if(a==='edit'&&o){view.inspect=null;view.draft=JSON.parse(JSON.stringify(o));view.draft.stages=view.draft.stages.filter(x=>x.status==='Programada');render();}else if(a==='discard'){closeAgendaSelection();}else if(a==='add'){view.draft.stages.push(blank(view.week));render();}else if(a==='remove'){try{const offset=(data.routine_orders?.find(order=>order.id===view.draft.id)?.stages||[]).filter(stage=>stage.status==='Encerrada').length;removeDependencyStage(view.draft.stages,+b.dataset.index,offset);render();}catch(error){const message=host.querySelector('.routine-error');if(message)message.textContent=error.message;}}else if(['rebook_balance','rebook_stage','cancel_stage'].includes(a)&&o){const stage=+b.dataset.stageIndex,s=o.stages[stage],p={action:a,id:o.id,version:o.version,stage};if(a==='cancel_stage'){const reason=await askText('Motivo');if(!reason?.trim())return;p.reason=reason;if(!await askConfirm('Cancelar etapa e sucessoras ainda não iniciadas?'))return;}else{const original=s.original_minutes??(s.planned_slots||[s]).reduce((n,w)=>n+(w.minutes??duration(w)*60),0),minutes=a==='rebook_balance'?Math.ceil(s.remaining_hours!=null?s.remaining_hours*60:original*(1-s.pct/100)):original;const start=await askText('Início desejado (AAAA-MM-DDTHH:MM) · '+minutes+' min úteis',s.start.slice(0,16));if(!start)return;p.start=start;p.cascade=true;try{let proposal;try{proposal=await api('routine',{...p,action:'preview_rebook',operation:a,database_id:data.database_id});}catch(conflict){if(!await askConfirm(conflict.message+'\nBuscar próximas janelas disponíveis?'))return;const alternatives=await api('routine',{...p,action:'rebook_alternatives',operation:a,database_id:data.database_id});if(!alternatives.alternatives.length)throw Error(alternatives.note);const chosen=await askChoice('Escolha uma janela validada',alternatives.alternatives.map((x,i)=>[String(i),x.start.replace('T',' ')+' · '+x.changes.length+' etapa(s) afetada(s)']));if(chosen===null)return;proposal=alternatives.alternatives[+chosen];p.start=proposal.start;}const lines=proposal.changes.map(c=>c.name+'\n'+c.old_start.replace('T',' ')+' – '+c.old_end.replace('T',' ')+'\n→ '+c.start.replace('T',' ')+' – '+c.end.replace('T',' '));if(!await askConfirm('Confirmar reprogramação validada?\n'+(lines.join('\n\n')||'Sem mudança de horário.')))return;p.preview_token=proposal.preview_token;}catch(error){const n=host.querySelector('.agenda-selection .routine-action-error')||host.querySelector('.routine-message');if(n)n.textContent=error.message;return;}}void send(p,b);}else if(a==='cancel'&&o&&await askConfirm('Cancelar toda a ordem ainda não iniciada?')){
 void send({action:'cancel',id:o.id,version:o.version,stage:Number(b.dataset.stageIndex||0)},b);
}});render();
}
