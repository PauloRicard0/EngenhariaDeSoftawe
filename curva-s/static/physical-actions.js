// Physical presence and execution are separate. The server revalidates every command.
import {esc} from './util.js';
import {hasOperationalAccess} from './operational-actions.js';

export const WITHDRAW_LABEL='Confirmar retirada do box';
export const routineHasPresence=stage=>!!stage&&!stage.removed_from_box&&!!(stage.entry_confirmed_at||stage.exit_pending||stage.status==='Em andamento');
const boxLabel=(data,id)=>data.config?.resources?.boxes?.find(box=>box.id===id)?.name||id;
const instant=value=>Date.parse(/(?:Z|[+-]\d\d:\d\d)$/.test(value||'')?value:value+'-03:00');
function executionStillOpen(row){
 if(!row||row.paused)return false;
 const now=Date.now(),start=instant(row.actual_start),end=instant(row.actual_end);
 if(Number.isFinite(start)&&start>now||Number.isFinite(end)&&end<=now)return false;
 return row.status==='Em andamento'||row.status==='Encerrada'&&Number.isFinite(end)&&end>now;
}

export function fleetPresence(data,fleet){
 const raw=data.positions?.[fleet],shown=data.box_positions?.[fleet];
 const claims=(data.routine_orders||[]).filter(order=>order.fleet===fleet).flatMap(order=>(order.stages||[]).filter(routineHasPresence).map(stage=>stage.box));
 const registered=[raw?.box,...claims].filter(Boolean),boxes=[...new Set(registered)];
 const divergent=!!shown?.reconciliation||boxes.length>1;
 const box=shown?.box||boxes[0]||'';
 const inferred=!!shown?.inferred&&!registered.length;
 const present=!!box&&!inferred&&!divergent;
 return {fleet,box,boxName:boxLabel(data,box),present,inferred,divergent,previousId:raw?.id??null,
  text:divergent?'Presença divergente · conferir no local':present?'No box '+boxLabel(data,box)+' · vaga ocupada':
   inferred?'Entrada em '+boxLabel(data,box)+' ainda não confirmada':raw?.stamp?'Fora do box · sem vaga ocupada':'Entrada física não confirmada · sem vaga registrada',
  routineClaims:(data.routine_orders||[]).filter(order=>order.fleet===fleet).flatMap(order=>(order.stages||[]).flatMap((stage,index)=>routineHasPresence(stage)?[{order:order.id,index,stage}]:[]))};
}
export function activeFleetServices(data,fleet,exclude=[]){
 const ignored=new Set(exclude),found=[];
 const tasks=new Map((data.tasks||[]).filter(task=>task.fleet===fleet).map(task=>[task.id,{...task}]));
 for(const row of [...(data.baseline?.plan?.rows||[]),...Object.values(data.operational_agenda?.entries||{}).flatMap(entry=>entry.rows||[])]){
  if(tasks.has(row.id))tasks.set(row.id,{...tasks.get(row.id),...row});
 }
 for(const [id,actual] of Object.entries(data.actual||{})){
  const task=tasks.get(id);if(!task||!(task.box||task.required_box||task.resource)||ignored.has('reform:'+id)||!executionStillOpen(actual))continue;
  found.push({key:'reform:'+id,label:task.activity||task.name||'Etapa '+task.stage});
 }
 for(const order of data.routine_orders||[]){
  if(order.fleet!==fleet)continue;
  for(const [index,stage] of (order.stages||[]).entries()){
   const key='routine:'+order.id+':'+index;
   if(!ignored.has(key)&&stage.box&&executionStillOpen(stage))found.push({key,label:stage.name||'Etapa '+(index+1)});
  }
 }
 return found;
}
export function withdrawalState(data,fleet,{mode='reform',stage,order,index,exclude=[]}={}){
 const presence=fleetPresence(data,fleet),grants=data.grants||[];
 const running=activeFleetServices(data,fleet,exclude);
 const owns=mode!=='routine'||routineHasPresence(stage);
 const reason=presence.divergent?'Há registros de presença divergentes. Solicite a conferência na Auditoria de movimentações.':
  !presence.present?'Confirme a entrada física antes de registrar uma retirada.':
  !grants.includes('edit')?'Seu perfil não tem permissão de apontamento para confirmar a retirada.':
  !hasOperationalAccess(data)?'A retirada exige acesso a uma tela operacional.':
  mode==='reform'&&presence.routineClaims.length?'Esta vaga está vinculada a uma manutenção de rotina. Abra Gerenciar manutenção dessa ordem para confirmar a retirada.':
  !owns?'Esta etapa não registra presença no box. Abra o serviço que mantém a vaga.':
  running.length?'Ainda há serviço em execução: '+running.map(row=>row.label).join('; ')+'. Pause ou conclua esses serviços antes da retirada.':'';
 return {...presence,visible:presence.present||presence.divergent||presence.inferred,enabled:!reason,reason,running,
  ...(mode==='routine'?{order,index}:{})};
}
export function maintenancePresence(data,fleet,stage,{mode='reform',order,index}={}){
 const presence=fleetPresence(data,fleet),withdrawal=withdrawalState(data,fleet,{mode,stage,order,index});
 if(!presence.present&&!presence.divergent&&stage.removed_from_box)presence.text='Fora do box · aguardando retorno';
 const execution=stage.paused?'Pausada':stage.status==='Encerrada'?'Concluída':stage.status==='Programada'||stage.status==='Não iniciada'?'Não iniciada':'Em andamento';
 const reason=stage.pause_reason||stage.impediment||stage.block||'';
 const programming=mode==='reform'?(data.operational_agenda?.withdrawn?.[fleet]?.kind==='suspended'?'Atendimento suspenso · reative para operar':data.operational_agenda?.entries?.[fleet]?.resume_booked?'Saldo reservado · retomada não recalcula a programação':data.operational_agenda?.entries?.[fleet]?'Reserva operacional · previsão sem bloqueio da execução':'Sem reserva operacional · execução permitida com recursos válidos'):stage.resume_booked?'Saldo programado · falta confirmar retomada':stage.dependency_hold?'Programação sem janela validada':
  stage.removed_from_box&&stage.paused?'Aguardando retorno · validar box e equipe':stage.status==='Programada'?'Programada · execução ainda não iniciada':'';
 return {presence,withdrawal,execution,reason,programming};
}
export function presenceSummaryHtml(model){
 return `<div class="physical-context"><p><strong>Execução: ${esc(model.execution)}</strong>${model.reason?' · '+esc(model.reason):''}</p><p>${esc(model.presence.text)}</p>${model.programming?'<p class="panel-copy">'+esc(model.programming)+'</p>':''}</div>`;
}
export function withdrawalButtonHtml(state,attributes=''){
 if(!state.visible)return '';
 return `<span class="physical-withdrawal"><button type="button" class="btn secondary btn-default" ${attributes}${state.enabled?'':' disabled'}>${WITHDRAW_LABEL}</button>${state.reason?'<span class="panel-copy physical-reason">'+esc(state.reason)+'</span>':''}</span>`;
}
export function movementIntent(data,{fleet,box='',previousId,suggestedActivity,originBox}){
 const presence=fleetPresence(data,fleet),from=originBox===undefined?presence.box:originBox;
 const fromName=boxLabel(data,from),toName=boxLabel(data,box);
 const transfer=!!from&&!!box&&from!==box;
 const title=box?(transfer?'Confirmar transferência de box':'Confirmar entrada no box'):WITHDRAW_LABEL;
 const effect=box?transfer?'A vaga de origem será liberada e a vaga de destino ficará ocupada.':'A vaga ficará ocupada. A execução não será iniciada por esta movimentação.':
  'A vaga será liberada. O avanço, a pausa e o motivo serão preservados.';
 return {title,fleet,from,to:box,effect,description:'Frota '+fleet+'\nOrigem: '+(fromName||'Fora do box')+'\nDestino: '+(toName||'Fora do box')+'\n\n'+
  (box?'Confirme que o equipamento está fisicamente no destino.':'Confirme que o equipamento saiu fisicamente do box.')+'\n'+effect,
  payload:{fleet,box,previous_id:previousId===undefined?presence.previousId:previousId,
   ...(suggestedActivity?{suggested_activity:suggestedActivity}:{}),
   ...(box?{confirmed_entry:true}:{}),...(!box||from&&from!==box?{confirmed_exit:true}:{})}};
}
export async function confirmedMovement(intent,confirm){return await confirm(intent.description,intent.title)?{...intent.payload}:null;}
