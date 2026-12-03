// Queue membership is an explicit workshop request, separate from admission,
// reservations and physical presence. The server owns the queue clock/version.
import {esc,compareFleets} from './util.js';
import {operationAllowed,reformCompatibleBoxes} from './operational-actions.js';
import {fleetPresence} from './physical-actions.js';
import {newRequestId} from './follow-up.js';
import {queueSince} from './box-queue.js';
import {durationText} from './operation-context.js';

export function queueRecord(data,fleet){
 const saved=data.reform_queue?.[fleet];
 if(['waiting','suspended'].includes(saved?.status))return {...saved,fleet,activity:saved.activity,projected:false};
 if(saved)return null;
 for(const [box,state] of Object.entries(data.box_pressure||{})){
  const entry=(state.waiting||[]).find(item=>item.fleet===fleet&&!item.routine_order);
  if(entry)return {...entry,fleet,activity:entry.planned_id,box,version:saved?.version||0,projected:true};
 }
 for(const [box,list] of Object.entries(data.box_queue||{})){
  const entry=list.find(item=>item.fleet===fleet&&!item.routine_order&&(item.late===true||item.early===true||item.awaiting_entry));
  if(entry)return {...entry,fleet,activity:entry.planned_id,box,version:0,projected:true};
 }
 return null;
}

export function queueTasks(data,fleet){
 return (data.tasks||[]).filter(task=>task.fleet===fleet&&!task.archived&&
  data.actual?.[task.id]?.status!=='Encerrada'&&task.resource&&reformCompatibleBoxes(data,task).length)
  .sort((a,b)=>Number(!!data.actual?.[b.id]?.paused)-Number(!!data.actual?.[a.id]?.paused)||
   compareFleets(String(a.stage),String(b.stage)));
}

export function reformQueueOptions(data,fleet){
 if(!operationAllowed(data,'edit')||!(data.tasks||[]).some(task=>task.fleet===fleet))return [];
 const current=queueRecord(data,fleet),presence=fleetPresence(data,fleet);
 const canQueue=!presence.present&&!presence.inferred&&!presence.divergent&&queueTasks(data,fleet).length;
 const label=current?.destination_review?'Revisar destino da espera':'Alterar espera';
 const options=canQueue?[current?.projected?['queue_enqueue','Registrar espera']:current?['queue_change',label]:['queue_enqueue','Colocar na fila']]:[];
 if(current)options.push(['queue_remove','Retirar da fila']);
 return options;
}
export const reformPriorityLabel='Prioridade operacional';

export function reformQueueButtons(data,fleet,{activity='',box=''}={}){
 const controls=reformQueueOptions(data,fleet).map(([action,label])=>`<button type="button" class="btn secondary btn-default" data-action="reform-queue" data-kind="${action}" data-id="${esc(fleet)}"${activity?` data-activity="${esc(activity)}"`:''}${box?` data-box="${esc(box)}"`:''}>${label}</button>`).join('');
 const hasReform=(data.tasks||[]).some(task=>task.fleet===fleet&&!task.archived)&&!data.config?.equipment?.find(asset=>asset.fleet===fleet)?.archived;
 const priority=hasReform&&operationAllowed(data,'priority')?`<button type="button" class="btn secondary btn-default" data-action="reform-priority" data-id="${esc(fleet)}">${reformPriorityLabel} (${Number(data.operational_agenda?.priorities?.[fleet])||0})</button>`:'';
 return controls+priority;
}

export function queueSourceText(entry){
 const source=entry.queue_source||entry.source;
 if(source==='operator')return 'Fila registrada';
 if(source==='physical_return')return 'Retorno após saída';
 if(source==='stage_completion')return 'Próxima etapa';
 if(source==='legacy_return')return queueSince(entry)?'Retorno anterior · espera estimada':'Retorno anterior · início da espera não registrado';
 if(entry.routine_order&&entry.resume_pending)return 'Retorno de manutenção';
 if(entry.queued_at||entry.queue_since)return 'Espera registrada';
 return 'Previsão · espera estimada';
}

export function queueStateText(entry){
 if(entry.awaiting_entry)return 'Confirmar presença';
 if(entry.destination_review)return 'Revisar destino da espera';
 if(entry.can_enter===true||entry.canEnter===true)return entry.recommended_now?'Apta · próxima recomendada':'Apta individualmente · confirmar entrada';
 return entry.queue_state==='blocked'||entry.queue_blocked===true?'Aguardando liberação':'Aguardando vaga ou equipe';
}

export function queueDetailsHtml(data,entry){
 const task=(data.tasks||[]).find(row=>row.id===(entry.planned_id||entry.activity));
 const title=task?.activity||task?.title||task?.sector;
 const source=queueSourceText(entry),since=entry.queued_at||entry.queue_since;
 const instant=since?new Date(/(?:Z|[+-]\d\d:\d\d)$/.test(since)?since:since+'-03:00'):null;
 const stamp=instant&&Number.isFinite(instant.getTime())?new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}).format(instant):'';
 const metrics=entry.queue_metrics,details=metrics?`<details class="queue-duration-detail"><summary>Solicitação ${esc(durationText(metrics.total_seconds))} · destino atual ${esc(durationText(metrics.destination_seconds))}</summary><dl>${[['Espera ativa observada',metrics.waiting_seconds],['Suspensão registrada',metrics.suspended_seconds],['Impedimento registrado',metrics.impeded_seconds]].map(([label,seconds])=>`<div><dt>${esc(label)}</dt><dd>${esc(durationText(seconds))}</dd></div>`).join('')}</dl><small>Tempos corridos. Elegibilidade é avaliada agora; não há medição histórica de tempo apta.${metrics.complete?'':' Parte do histórico anterior não foi medida.'}</small></details>`:'';
 return `${task?`<small class="queue-stage">Etapa ${esc(task.stage)}${title?' · '+esc(title):''}</small>`:''}<small class="queue-origin">${esc(source)}${stamp?' · solicitação em '+esc(stamp):''}</small>${entry.queue_reason?`<small class="queue-note">${esc(entry.queue_reason)}</small>`:''}${entry.priority_reason?`<small class="queue-note">${reformPriorityLabel} ${esc(entry.priority??0)} · ${esc(entry.priority_reason)}</small>`:''}${details}`;
}

const taskLabel=task=>'Etapa '+task.stage+' · '+(task.activity||task.title||task.sector||task.stage);
const option=(value,label,chosen)=>`<option value="${esc(value)}"${value===chosen?' selected':''}>${esc(label)}</option>`;
const boxName=(data,id)=>data.config?.resources?.boxes?.find(box=>box.id===id)?.name||id;
const boxChoiceLabel=(data,box)=>{
 const free=data.scope?null:data.box_admission?.[box.id]?.free_slots;
 return (box.name||box.id)+(Number.isFinite(free)?' · '+free+(free===1?' vaga':' vagas')+' no momento':'');
};
const orderedBoxes=(data,task)=>reformCompatibleBoxes(data,task).slice().sort((a,b)=>
 (Number(data.box_admission?.[b.id]?.free_slots)||0)-(Number(data.box_admission?.[a.id]?.free_slots)||0));
const queueConsequence=model=>{
 if(model.action==='remove')return model.current?.projected?
  'Retira esta previsão do quadro de espera. A programação, a posição física e a execução são preservadas.':
  'Encerra a espera. A programação, a posição física e a execução são preservadas.';
 if(model.action==='change')return (model.current?.destination_review?'O destino anterior está indisponível. Escolha um box vigente. ':'')+
  'Alterar etapa ou box mantém o início da espera e passa a contar o tempo no novo destino.'+
  (model.current?.status==='suspended'?' O atendimento continua suspenso.':'');
 return model.current?.projected?
  'Esta frota aparece por previsão. Ao registrar a espera, a contagem do episódio começa agora.':
  'Registra a espera por uma etapa e um box.';
};

export function queueFormModel(data,{fleet='',activity='',box='',action='queue_enqueue',explicitDestination=false}={}){
 if(!operationAllowed(data,'edit'))throw Error('Seu usuário não tem permissão para gerenciar a fila operacional.');
 if(!fleet){
  const available=[...new Set((data.tasks||[]).map(task=>task.fleet))]
   .filter(id=>reformQueueOptions(data,id).some(([kind])=>kind==='queue_enqueue')).sort(compareFleets);
  if(action!=='queue_enqueue'||!available.length)throw Error('Nenhuma reforma disponível para registrar uma nova espera.');
  return {fleet,available,current:null,tasks:[],activity:'',boxes:[],box:'',action:'enqueue',version:0};
 }
 const current=queueRecord(data,fleet);
 if(!reformQueueOptions(data,fleet).some(([kind])=>kind===action)){
  if(action==='queue_enqueue'&&current&&!current.projected)throw Error('A frota já tem uma espera registrada. Use Alterar espera na fila.');
  if(action!=='queue_enqueue'&&!current)throw Error('Esta espera foi encerrada. Confira a fila atual.');
  throw Error('A frota não pode registrar ou alterar a espera neste momento. Confira as etapas e a posição física.');
 }
 const tasks=queueTasks(data,fleet);
 const preferred=action==='queue_change'?current.activity:activity||current?.activity;
 const selected=tasks.find(task=>task.id===preferred)||(!preferred?tasks[0]:null);
 const boxes=selected?orderedBoxes(data,selected):[];
 const destination=action==='queue_change'?current.box:box||current?.box;
 box=explicitDestination?'':boxes.some(item=>item.id===destination)?destination:destination?'':boxes[0]?.id||'';
 return {fleet,available:[],current,tasks,activity:selected?.id||'',boxes,box,
  action:action==='queue_remove'?'remove':action==='queue_change'?'change':'enqueue',
  version:Number(data.reform_queue?.[fleet]?.version)||0};
}

const activityOptions=(tasks,chosen)=>option('','Selecione a etapa',chosen)+tasks.map(task=>option(task.id,taskLabel(task),chosen)).join('');
const destinationOptions=(data,boxes,chosen)=>option('','Selecione o destino',chosen)+boxes.map(box=>option(box.id,boxChoiceLabel(data,box),chosen)).join('');
const taskName=(data,id)=>{
 const task=(data.tasks||[]).find(row=>row.id===id);
 return task?taskLabel(task):id||'Selecione a etapa';
};
const queueTarget=(data,fleet,activity,box)=>['Frota '+fleet,taskName(data,activity),boxName(data,box)||'Selecione o destino'].join(' · ');
const queueFields=(data,model,values)=>{
 const activity=values.queue_activity??model.activity,box=values.queue_box??model.box;
 const task=model.tasks.find(row=>row.id===activity),boxes=task?orderedBoxes(data,task):[];
 const reason=values.queue_reason??(model.current?.projected?'':model.current?.reason||'');
 return `<div class="fields queue-form-fields">
  <label class="wide">Etapa<select name="queue_activity" required>${activityOptions(model.tasks,activity)}</select></label>
  <label class="wide">Box de destino<select name="queue_box" required>${destinationOptions(data,boxes,box)}</select><small>Destinos compatíveis, em ordem de vagas observadas.</small></label>
  <label class="wide"><span>Observação <span class="muted">(opcional)</span></span><textarea name="queue_reason" maxlength="500" rows="2">${esc(reason)}</textarea></label>
 </div>`;
};
export function queueFormHtml(data,model,{pickFleet=false,values={}}={}){
 const removing=model.action==='remove',activity=removing?model.current?.activity:values.queue_activity??model.activity;
 const box=removing?model.current?.box:values.queue_box??model.box;
 const assets=new Map((data.config?.equipment||[]).map(asset=>[asset.fleet,asset.equipment]));
 const fleetLabel=id=>id+(assets.get(id)?' · '+assets.get(id):'');
 return `${pickFleet?`<label>Frota<select name="queue_fleet" required>${option('','Selecione a frota',model.fleet)}${model.available.map(id=>option(id,fleetLabel(id),model.fleet)).join('')}</select></label>`:
  `<p class="panel-copy">Frota ${esc(fleetLabel(model.fleet))}</p>`}
  <fieldset class="queue-inputs"${model.fleet?'':' hidden disabled'}>
   <p class="queue-consequence">${esc(queueConsequence(model))}</p>
   ${removing?'':queueFields(data,model,values)}
   <p class="queue-target">${model.fleet?esc(queueTarget(data,model.fleet,activity,box)):''}</p>
   ${model.action==='enqueue'?'<p class="panel-copy">A espera não ocupa vaga, não aloca executantes e não cria reserva. A vaga e a equipe são verificadas na entrada.</p>':''}
  </fieldset>
  <section class="queue-conflict" hidden></section>`;
}

const captureQueue=data=>({...data,reform_queue:Object.fromEntries(Object.entries(data.reform_queue||{}).map(([fleet,record])=>[fleet,{...record}]))});

// A retry after an uncertain reply reuses the receipt ID for the same command.
export function queueSubmitter(data,initial,{api,requestId=newRequestId}={}){
 data=captureQueue(data);
 let previousKey='',payload;
 return async values=>{
  const fleet=values.queue_fleet??initial.fleet;
  if(!fleet)throw Error('Selecione a frota antes de confirmar.');
  const model=queueFormModel(data,{...initial,fleet}),removing=model.action==='remove';
  const reason=String(values.queue_reason||'').trim();
  if(reason.length>500)throw Error('A observação deve ter até 500 caracteres.');
  const activity=removing?model.current.activity:String(values.queue_activity??model.activity);
  const box=removing?model.current.box:String(values.queue_box??model.box);
  if(!removing){
   const task=model.tasks.find(item=>item.id===activity);
   if(!task)throw Error('Selecione uma etapa em aberto desta frota.');
   if(!reformCompatibleBoxes(data,task).some(item=>item.id===box))throw Error('Selecione um box compatível com a etapa.');
  }
  const command={action:removing?'remove':'enqueue',fleet,activity,box,reason,
   version:model.version,database_id:data.database_id,confirmed:true};
  const key=JSON.stringify(command);
  if(key!==previousKey){payload={...command,request_id:requestId()};previousKey=key;}
  return api('reform-queue',payload);
 };
}

function preservedValues(data,model,values){
 const task=model.tasks.find(row=>row.id===values.queue_activity);
 return {queue_activity:task?.id||'',queue_box:task&&orderedBoxes(data,task).some(box=>box.id===values.queue_box)?values.queue_box:'',queue_reason:values.queue_reason};
}

const reviewColumn=(label,target,reason)=>`<div><strong>${esc(label)}</strong><p>${esc(target)}</p>${reason?`<p>${esc(reason)}</p>`:''}</div>`;

function showQueueConflict(form,error,before,latest,model,values,reopen){
 const panel=form.querySelector('.queue-conflict');
 const {fleet,current}=model,remove=model.action==='remove';
 const currentRecord=latest?.database_id===before.database_id?queueRecord(latest,fleet):null;
 let retryOptions, retryFields;
 if(currentRecord&&(latest.reform_queue?.[fleet]?.version||0)!==model.version){
  retryOptions={fleet,action:remove?'queue_remove':'queue_change'};
  try{
   const state=queueFormModel(latest,retryOptions);
   if(model.action==='enqueue')retryOptions=null;
   else retryFields=remove?{}:preservedValues(latest,state,values);
  }catch{retryOptions=null;}
 }
 const draftTarget=queueTarget(before,fleet,remove?current.activity:values.queue_activity,remove?current.box:values.queue_box);
 const currentTarget=currentRecord?queueTarget(latest,fleet,currentRecord.activity,currentRecord.box):
  !latest?'Estado indisponível.':latest.database_id!==before.database_id?'A base ativa mudou.':'A espera foi encerrada ou não está disponível.';
 panel.innerHTML=`<h3 tabindex="-1">Revise a fila antes de confirmar</h3><p>${esc(error.message)}</p>
  <div class="queue-conflict-grid">
   ${reviewColumn(remove?'Retirada que você abriu':'Seu rascunho',draftTarget,values.queue_reason)}
   ${reviewColumn('Registro atual',currentTarget,currentRecord?.reason)}
  </div>
  ${retryOptions?'<button type="button" class="btn secondary queue-review">Revisar com o registro atual</button>':
    '<p>Feche este diálogo e confira a fila atual antes de continuar.</p>'}`;
 panel.hidden=false;
 const inputs=form.querySelector('.queue-inputs'),fleetPicker=form.querySelector('[name="queue_fleet"]');
 inputs.disabled=true;
 if(fleetPicker)fleetPicker.disabled=true;
 if(retryOptions)panel.querySelector('.queue-review').onclick=()=>reopen(latest,retryOptions,retryFields);
 panel.querySelector('h3').focus();
}

export function openReformQueueDialog(data,initial,{modal,root,api,requestId,onSaved,loadCurrent}={},values={}){
 data=captureQueue(data);
 const model=queueFormModel(data,initial),pickFleet=!initial.fleet;
 const options={...initial,explicitDestination:pickFleet};
 const dependencies={modal,root,api,requestId,onSaved,loadCurrent};
 const submit=queueSubmitter(data,options,dependencies);
 const title=model.action==='remove'?'Retirar da fila':model.action==='change'?'Alterar espera':'Registrar espera';
 const confirmText=model.action==='remove'?'Confirmar retirada':model.action==='change'?'Salvar alteração':'Registrar espera';
 let form, conflict=false;
 modal(title,queueFormHtml(data,model,{pickFleet,values}),confirmText,async fields=>{
  if(conflict)return;
  let result;
  try{result=await submit(fields);}
  catch(error){
   if(error.status!==409||!loadCurrent||!form)throw error;
   const captured=queueFormModel(data,{...options,fleet:fields.queue_fleet??model.fleet});
   const latest=await loadCurrent().catch(()=>null);
   if(form!==root()||!form.closest('dialog')?.open)return;
   conflict=true;
   showQueueConflict(form,error,data,latest,captured,fields,
    (state,next,draft)=>openReformQueueDialog(state,next,dependencies,draft));
   return;
  }
  await onSaved?.(result,model.action);
 },'reform-queue-modal');
 form=root?.();
 if(!form)return;
 const inputs=form.querySelector('.queue-inputs'),target=inputs.querySelector('.queue-target');
 const activity=inputs.querySelector('[name="queue_activity"]'),box=inputs.querySelector('[name="queue_box"]');
 const reason=inputs.querySelector('[name="queue_reason"]'),fleet=form.querySelector('[name="queue_fleet"]');
 const footer=form.querySelector('.actions');
 if(footer&&target){
  target.hidden=!model.fleet;
  footer.prepend(target);
 }
 const drafts=new Map();
 let selected=model;
 const updateTarget=()=>{target.textContent=queueTarget(data,selected.fleet,activity.value,box.value);};
 const updateBoxes=destination=>{
  const task=selected.tasks.find(item=>item.id===activity.value);
  const boxes=task?orderedBoxes(data,task):[];
  const chosen=boxes.some(item=>item.id===destination)?destination:'';
  box.innerHTML=destinationOptions(data,boxes,chosen);
  box.value=chosen;
  updateTarget();
 };
 if(activity){
  activity.onchange=()=>updateBoxes(box.value);
  box.onchange=updateTarget;
 }
 if(fleet)fleet.onchange=()=>{
  if(selected.fleet)drafts.set(selected.fleet,{activity:activity.value,box:box.value,reason:reason.value});
  inputs.hidden=inputs.disabled=!fleet.value;
  target.hidden=!fleet.value;
  selected=fleet.value?queueFormModel(data,{fleet:fleet.value,explicitDestination:true}):model;
  if(!selected.fleet)return;
  const draft=drafts.get(selected.fleet);
  activity.innerHTML=activityOptions(selected.tasks,draft?.activity??selected.activity);
  activity.value=draft?.activity??selected.activity;
  reason.value=draft?.reason??'';
  inputs.querySelector('.queue-consequence').textContent=queueConsequence(selected);
  updateBoxes(draft?.box??selected.box);
 };
 (fleet||activity||form.querySelector('#dialog-title'))?.focus();
}
