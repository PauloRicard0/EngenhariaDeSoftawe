import {reviewOrder} from './order-review.js';
import {stageReady,dependencyFields,collectDependencies,markDependencyEdit,removeDependencyStage} from './routine-dependencies.js';
// Serviços em centro de custo: trabalho sem equipamento (predial, fabricação, apoio à indústria).
// Ocupam só executantes — sem box, sem admissão de frota — e entram na mesma validação de agenda do servidor.
import {esc,fmt,date,teamName} from './util.js';
import {skipDaysField,toggleSkip,skipOffDays} from './skip-days.js';
import {askExecution,askText,askConfirm} from './maintenance-dialog.js';
import {addClockMinutes} from './resource-calendar.js';

export const TYPE='Centro de custo';
const state={draft:null,inspect:null,catalog:false,message:''};
const uuid=()=>{const b=crypto.getRandomValues(new Uint8Array(16));b[6]=(b[6]&15)|64;b[8]=(b[8]&63)|128;const x=Array.from(b,n=>n.toString(16).padStart(2,'0')).join('');return x.replace(/^(........)(....)(....)(....)(............)$/,'$1-$2-$3-$4-$5');};
const blank=day=>({name:'',sector:'',people:[],start:day+'T07:30',end:day+'T11:30',multi_shift:false,skip_days:[],backlog_hours:'',crew_plan:1});

export const open=()=>!!(state.draft||state.inspect||state.catalog);
export function close(){state.draft=null;state.inspect=null;state.catalog=false;state.message='';}
export const title=()=>state.catalog?'Centros de custo':state.draft?(state.draft.version?'Editar serviço em centro de custo':'Serviço em centro de custo'):'Serviço em centro de custo';

// Linhas da programação (mesmo formato de scheduleRows): uma por dia útil de cada etapa ativa.
export function entries(data){
 const rows=[];
 for(const o of data.cc_services||[])for(const [i,s] of o.stages.entries())rows.push({...s,order:o.id,version:o.version,stageIndex:i,fleet:'CC '+o.cost_center,cc_label:o.label,type:TYPE,os:o.os,box:'',cc:true});
 return rows;
}

export const canCreate=data=>data.grants.includes('plan')&&!data.scope;
export function create({day,time,person},data){
 close();
 const stage=blank(day);
 if(time){
  stage.start=day+'T'+time;
  stage.end=addClockMinutes(stage.start,30);
 }
 if(person){
  stage.people=[person];
  const team=data.config.resources.people.find(p=>p.id===person)?.team;
  const skills=data.config.resources.teams.find(t=>t.id===team)?.skills||[];
  if(skills.length===1)stage.sector=skills[0];
 }
 state.draft={id:uuid(),version:0,cost_center:'',os:'',description:'',stages:[stage]};
}

const sectors=data=>[...new Set(data.config.resources.teams.flatMap(t=>t.skills||[]))].sort();
const person=(data,id)=>data.config.resources.people.find(p=>p.id===id);

function form(data){
 const d=state.draft, centers=(data.cost_centers||[]).filter(c=>!c.archived||c.code===d.cost_center);
 const prefix=(data.cc_services?.find(order=>order.id===d.id)?.stages||[]).filter(stage=>stage.status==='Encerrada');
 const opts=(v,list)=>list.map(([k,n])=>`<option value="${esc(k)}"${k===v?' selected':''}>${esc(n)}</option>`).join('');
 return `<form class="routine-form" id="cc-form"><h3>${d.version?'Editar serviço':'Novo serviço em centro de custo'}</h3>
  <p class="panel-copy">Para trabalhos que não são em equipamento. Ocupa só os executantes: o servidor confere escala, folgas, outras reservas (reforma, rotina e outros centros de custo) e a capacidade das equipes.</p>
  ${centers.length?'':'<p class="notice">Nenhum centro de custo cadastrado. Cadastre abaixo antes de programar.</p>'}
  <div class="routine-form-grid"><label>Centro de custo<select name="cost_center" required ${d.version?'disabled':''}>${opts(d.cost_center,[['','Selecionar'],...centers.map(c=>[c.code,c.code+' · '+c.name])])}</select></label>
   <label>O.S.<input name="os" value="${esc(d.os||'')}" maxlength="100" placeholder="A DEFINIR"></label>
   <label class="routine-wide">Descrição<input name="description" value="${esc(d.description||'')}" maxlength="500" required placeholder="Ex.: Reforma do portão da balança"></label>
   <div class="routine-wide"><button type="button" class="btn secondary" data-cc="catalog">Gerenciar centros de custo</button></div></div>
  ${d.stages.map((s,i)=>`<fieldset class="routine-stage" data-cc-stage="${i}"><legend>Etapa ${i+1}</legend><div class="routine-form-grid">
   <label class="routine-wide">Atividade<input name="name" value="${esc(s.name)}" maxlength="200" required></label>
   <label>Especialidade<select name="sector">${opts(s.sector,[['','Selecionar'],...sectors(data).map(x=>[x,x])])}</select></label>
   <label>Backlog (HH)<input name="backlog_hours" type="number" min="0.25" max="2000" step="0.25" value="${esc(s.backlog_hours??'')}" placeholder="Ex.: 16"></label>
   <label>Executantes previstos<input name="crew_plan" type="number" min="1" max="30" value="${esc(s.crew_plan||Math.max(1,s.people.length||1))}"></label>
   <div class="routine-backlog"><button type="button" class="btn secondary" data-cc="backlog" data-index="${i}">Calcular término pelo backlog</button></div>
   <label>Início<input name="start" type="datetime-local" value="${esc(s.start)}" required></label>
   <label>Fim<input name="end" type="datetime-local" value="${esc(s.end)}" required></label>
   <label class="routine-wide routine-check"><input type="checkbox" name="multi_shift"${s.multi_shift?' checked':''}> Etapa em vários turnos ou dias úteis</label>
   ${dependencyFields([...prefix,...d.stages],prefix.length+i,{sequential:false})}
   ${skipDaysField(data.config,s,i,{equipment:false})}
   <div class="routine-wide"><b>Executantes</b><div class="agenda-crew" data-cc-crew="${i}">${crew(data,s)}</div></div></div>
   <div class="actions"><button type="button" class="btn secondary" data-cc="remove-stage" data-index="${i}"${d.stages.length===1?' disabled':''}>Remover etapa</button></div></fieldset>`).join('')}
  <div class="actions"><button type="button" class="btn secondary" data-cc="add-stage">+ Etapa</button><button type="submit" class="btn primary">Validar e salvar</button><button type="button" class="btn secondary" data-cc="close">Cancelar</button></div>
  <p class="routine-error" role="alert">${esc(state.message)}</p></form>`;
}

function crew(data,s){
 if(!s.sector)return '<p class="panel-copy">Selecione a especialidade.</p>';
 const ids=new Set(s.eligible||[]);
 if(!s.eligible)return '<p class="panel-copy">Consultando executantes habilitados…</p>';
 if(!ids.size)return `<p class="panel-copy">${esc(s.eligible_reason||'Nenhum executante habilitado.')}</p>`;
 return data.config.resources.people.filter(p=>ids.has(p.id)).map(p=>`<label><input type="checkbox" name="people" value="${esc(p.id)}"${s.people.includes(p.id)?' checked':''}><span>${esc(p.name||p.id)} <small>${esc(teamName(data.config.resources,p.team))} · ${esc(p.scale||'Calendário geral')}</small></span></label>`).join('');
}

function catalog(data){
 const list=data.cost_centers||[];
 return `<div class="routine-form cc-catalog"><h3>Centros de custo</h3>
  <form class="routine-form-grid" id="cc-center-form"><label>Código<input name="code" maxlength="30" required placeholder="Ex.: 4100"></label><label>Nome<input name="name" maxlength="120" required placeholder="Ex.: Manutenção predial"></label><label>Área<input name="area" maxlength="80" placeholder="Opcional"></label><div class="actions"><button class="btn primary" type="submit">Salvar</button></div></form>
  <details><summary>Colar vários (código;nome;área)</summary><textarea name="cc-import" rows="5" placeholder="4100;Manutenção predial;Indústria&#10;4200;Fábrica de peças;Oficina"></textarea><button type="button" class="btn secondary" data-cc="import">Importar lista</button></details>
  <ul class="cc-list">${list.map(c=>`<li class="${c.archived?'is-archived':''}"><b>${esc(c.code)}</b> ${esc(c.name)}${c.area?` <small>${esc(c.area)}</small>`:''}${c.archived?' <small>· arquivado</small>':''}<span class="actions"><button type="button" class="btn secondary" data-cc="edit-center" data-code="${esc(c.code)}">Editar</button><button type="button" class="btn secondary" data-cc="archive" data-code="${esc(c.code)}" data-archived="${!c.archived}">${c.archived?'Reativar':'Arquivar'}</button></span></li>`).join('')||'<li class="panel-copy">Nenhum centro de custo cadastrado.</li>'}</ul>
  <p class="routine-error" role="alert">${esc(state.message)}</p>
  <div class="actions"><button type="button" class="btn secondary" data-cc="${state.draft?'back':'close'}">${state.draft?'Voltar ao serviço':'Fechar'}</button></div></div>`;
}

function detail(data){
 const o=(data.cc_services||[]).find(x=>x.id===state.inspect.id);if(!o)return '<p>Serviço não encontrado.</p>';
 const plan=data.grants.includes('plan'),edit=data.grants.includes('edit');
 const names=ids=>ids.map(id=>person(data,id)?.name||id).join(', ');
 return `<div class="cc-detail"><h3>${esc(o.label)}</h3><p>${esc(o.description)} · O.S. ${esc(o.os)}</p>${edit&&o.stages.some(s=>s.actual_start)&&(data.grants.includes('approve')||!o.os||/^(A DEFINIR|0+)$/i.test(o.os))?'<button class="btn secondary" data-cc="correct-os">Regularizar / corrigir O.S.</button>':''}
  ${o.stages.map((s,i)=>`<article class="routine-card cc"><div class="routine-card-head"><b>${esc(s.name)}</b><small class="routine-tag cc">CENTRO DE CUSTO</small><small>${esc(s.status)}${s.status==='Em andamento'?' · '+fmt(s.pct||0,0)+'%':''}</small></div>
   <small>${esc(s.sector)} · ${date(s.start.slice(0,10))} ${s.start.slice(11,16)} → ${date(s.end.slice(0,10))} ${s.end.slice(11,16)} · ${fmt((s.planned_slots||[]).reduce((n,w)=>n+w.minutes,0)/60,1)} h × ${s.people.length}</small>
   <small>${esc(names(s.people))}</small>${s.skip_days?.length?`<small>Sem execução: ${s.skip_days.map(d=>date(d).slice(0,5)).join(', ')}</small>`:''}${s.missed_window?'<small class="routine-error">Janela passou sem início · reprogramar</small>':''}
   <div class="actions">${edit&&s.status==='Programada'?`<button class="btn secondary" data-cc="start" data-index="${i}"${stageReady(o.stages,i,{sequential:false})?'':' disabled title="Aguarde a conclusão das predecessoras"'}>Iniciar${stageReady(o.stages,i,{sequential:false})?'':' · aguarda predecessoras'}</button>`:''}${edit&&s.status==='Em andamento'&&s.paused?`<button class="btn primary" data-cc="resume" data-index="${i}">Retomar execução</button>`:edit&&s.status==='Em andamento'?`<button class="btn secondary" data-cc="suspend" data-index="${i}">Pausar</button><button class="btn secondary" data-cc="swap_crew" data-index="${i}">Substituir equipe</button><button class="btn secondary" data-cc="progress" data-index="${i}">Avanço %</button><button class="btn primary" data-cc="finish" data-index="${i}">Concluir</button>`:''}</div></article>`).join('')}
  <div class="actions">${plan&&o.stages.some(s=>s.status==='Programada')?`<button class="btn secondary" data-cc="edit">Editar / reprogramar</button><button class="btn danger" data-cc="cancel">Cancelar etapas programadas</button>`:''}</div>
  <p class="routine-error" role="alert">${esc(state.message)}</p></div>`;
}

export function drawer(data){
 if(state.catalog)return catalog(data);
 if(state.draft)return form(data);
 if(state.inspect)return detail(data);
 return '';
}

function collect(host){
 const f=host.querySelector('#cc-form');if(!f||!state.draft)return;
 const d=state.draft;
 for(const k of ['cost_center','os','description'])if(f.elements[k]&&!f.elements[k].disabled)d[k]=f.elements[k].value;
 f.querySelectorAll('[data-cc-stage]').forEach(fs=>{const s=d.stages[+fs.dataset.ccStage],v=n=>fs.querySelector(`[name=${n}]`);
  for(const k of ['name','sector','start','end','backlog_hours','crew_plan'])s[k]=v(k).value;
  s.multi_shift=v('multi_shift').checked;s.skip_days=JSON.parse(v('skip_days')?.value||'[]');
  Object.assign(s,collectDependencies(fs,s));
  if(s.eligible)s.people=[...fs.querySelectorAll('[name=people]:checked')].map(x=>x.value);});
}

async function eligible(data,api,render){
 const need=state.draft?.stages.filter(s=>s.sector&&s.eligible_for!==s.sector)||[];
 if(!need.length)return;
 await Promise.all(need.map(async s=>{s.eligible_for=s.sector;s.eligible=null;try{const r=await api('routine',{action:'cc_eligible',sector:s.sector});s.eligible=r.people;s.eligible_reason=r.reason;s.people=s.people.filter(p=>r.people.includes(p));}catch(e){s.eligible=[];s.eligible_reason=e.message;}}));
 render();
}

export function bind(host,{data,api,render,reload,works,today,week}){
 const ctx=()=>data();
 const fail=e=>{state.message=e.message;render();};
 const send=async(payload)=>{state.message='';try{const r=await api('routine',{database_id:ctx().database_id,...payload});return r;}catch(e){fail(e);return null;}};
 host.addEventListener('input',e=>{markDependencyEdit(e.target);if(e.target.closest('#cc-form'))collect(host);});
 host.addEventListener('change',e=>{if(!e.target.closest('#cc-form'))return;collect(host);if(['multi_shift','start','end','sector'].includes(e.target.name)){render();void eligible(ctx(),api,render);}});
 host.addEventListener('keydown',e=>{if(e.key==='Escape'&&open()){close();render();}});
 host.addEventListener('click',async e=>{
  if(e.target.closest('[data-routine="close-drawer"],[data-routine="batch"]')&&open()){close();render();return;}
  const chip=e.target.closest('#cc-form [data-skip-day],#cc-form [data-skip-off]');
  if(chip){collect(host);const s=state.draft.stages[+(chip.dataset.skipIndex??chip.dataset.skipOff)];if(chip.dataset.skipDay)toggleSkip(s,chip.dataset.skipDay);else if(!skipOffDays(ctx().config,s,works))state.message='Nenhum executante selecionado de folga no intervalo.';render();return;}
  const b=e.target.closest('[data-cc]');if(!b)return;
  collect(host);const a=b.dataset.cc,i=+b.dataset.index,d=ctx();
  if(a==='inspect'){close();state.inspect={id:b.dataset.id};render();return;}
  if(a==='close'){close();render();return;}
  if(a==='catalog'){state.catalog=true;state.message='';render();return;}
  if(a==='back'){state.catalog=false;state.message='';render();return;}
  if(a==='add-stage'){const last=state.draft.stages.at(-1);state.draft.stages.push({...blank(last.end.slice(0,10)),sector:last.sector,people:[...last.people],eligible:last.eligible,eligible_for:last.eligible_for});render();return;}
  if(a==='remove-stage'){try{const offset=(d.cc_services?.find(order=>order.id===state.draft.id)?.stages||[]).filter(stage=>stage.status==='Encerrada').length;removeDependencyStage(state.draft.stages,i,offset);render();}catch(error){fail(error);}return;}
  if(a==='backlog'){const s=state.draft.stages[i];const crewN=Math.max(1,parseInt(s.crew_plan||s.people.length||1,10)||1);
   try{const w=await api('routine',{action:'backlog_window',start:s.start,backlog_hours:String(s.backlog_hours||'').replace(',','.'),crew:crewN,skip_days:s.skip_days||[],people:s.people,skip_off:true});Object.assign(s,{start:w.start,end:w.end,multi_shift:w.multi_shift,skip_days:w.skip_days||[],crew_plan:crewN});state.message='';render();}catch(err){fail(err);}return;}
  if(a==='edit'){const o=d.cc_services.find(x=>x.id===state.inspect.id);state.inspect=null;state.draft={...JSON.parse(JSON.stringify(o)),stages:o.stages.filter(s=>s.status==='Programada').map(s=>({...s,skip_days:s.skip_days||[],eligible:null,eligible_for:null}))};render();void eligible(d,api,render);return;}
  const o=state.inspect&&d.cc_services.find(x=>x.id===state.inspect.id);
  if(a==='correct-os'&&o){if(await reviewOrder(api,d.database_id,{mode:'cc',id:o.id,version:o.version,os_before:o.os,subject:o.label}))await reload();return;}
  if(a==='cancel'&&o){if(!await askConfirm('Cancelar as etapas programadas deste serviço? As já iniciadas ou concluídas permanecem.'))return;if(await send({action:'cc_cancel',id:o.id,version:o.version})){close();await reload();}return;}
  if(['start','progress','finish','suspend','resume','swap_crew'].includes(a)&&o){
   const stage=o.stages[i],request={id:o.id,version:o.version,stage:i,database_id:d.database_id};
   const values=await askExecution({order:o,stage,actions:[a],mode:'cc',catalog:d.impediment_catalog,
    chooseCrew:async cmd=>(await api('routine',{...request,...cmd,action:'crew_alternatives',operation:'cc_'+cmd.action})).options});
   if(values&&await send({...request,...values,action:'cc_'+values.action}))await reload();
   return;
  }
  if(a==='archive'){const r=await send({action:'cc_center_archive',code:b.dataset.code,archived:b.dataset.archived==='true'});if(r){d.cost_centers=r.cost_centers;render();}return;}
  if(a==='edit-center'){const c=(d.cost_centers||[]).find(x=>x.code===b.dataset.code),f=host.querySelector('#cc-center-form');if(c&&f){f.elements.code.value=c.code;f.elements.name.value=c.name;f.elements.area.value=c.area||'';f.elements.name.focus();}return;}
  if(a==='import'){const text=host.querySelector('[name=cc-import]')?.value||'';const r=await send({action:'cc_center_import',text});if(r){d.cost_centers=r.cost_centers;state.message=r.imported+' centro(s) de custo importado(s).';render();}return;}
 });
 host.addEventListener('submit',async e=>{
  if(e.target.id==='cc-center-form'){e.preventDefault();const f=e.target;const r=await send({action:'cc_center_save',code:f.elements.code.value,name:f.elements.name.value,area:f.elements.area.value});if(r){ctx().cost_centers=r.cost_centers;state.message='';render();}return;}
  if(e.target.id!=='cc-form')return;e.preventDefault();collect(host);
  const d=state.draft,btn=e.submitter;if(btn)btn.disabled=true;
  const payload={action:'cc_save',id:d.id,version:d.version||0,cost_center:d.cost_center,os:d.os||'A DEFINIR',description:d.description,
   stages:d.stages.map(s=>({stage_id:s.stage_id,name:s.name,sector:s.sector,people:s.people,start:s.start,end:s.end,multi_shift:!!s.multi_shift,skip_days:s.multi_shift?s.skip_days:[],backlog_hours:s.backlog_hours,...(s.predecessors?{predecessors:s.predecessors,dependency_mode:s.dependency_mode}:{})}))};
  const r=await send(payload);if(btn)btn.disabled=false;
  if(r){close();await reload();}
 });
 return {refresh:()=>{if(state.draft)void eligible(ctx(),api,render);}};
}
