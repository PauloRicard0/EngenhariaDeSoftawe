// Reservation, attendance, and physical movement are separate explicit commands.
import {operationAllowed} from './operational-actions.js';
import {withdrawalState} from './physical-actions.js';

export async function runReformLifecycle(data,fleet,action,{api,confirm,text,suspend,activity}={}){
 const grant={reactivate:'reactivate',suspend_attendance:'suspend',withdraw_reservation:'withdraw'}[action];
 if(!grant||!operationAllowed(data,grant))throw Error('Seu usuário não tem a autorização necessária para esta operação.');
 const entry=data.operational_agenda?.entries?.[fleet];
 const payload={fleet,database_id:data.database_id,revision:data.revision};
 if(action==='reactivate'){
  if(!await confirm('Reativar o atendimento da frota '+fleet+'? A frota voltará à demanda ativa. A entrada física, a equipe e o início serão confirmados em suas próprias ações.','Reativar atendimento'))return null;
  Object.assign(payload,{action:'agenda_reactivate',confirmed:true});
 }else if(action==='suspend_attendance'){
  const exclude=(data.tasks||[]).filter(row=>row.fleet===fleet).map(row=>'reform:'+row.id);
  const presence=withdrawalState(data,fleet,{exclude});
  const values=await suspend({fleet,presence,leaveReason:presence.reason});
  if(!values)return null;
  Object.assign(payload,{action:'agenda_suspend',previous_id:presence.previousId,...values});
 }else{
  const reason=await text('Retirar '+(activity?'a reserva desta etapa e de suas dependentes':'as reservas da frota '+fleet)+' da programação? Informe o motivo. A execução e a presença física serão preservadas. A frota continuará apta à operação conforme box, equipe e dependências.','','Retirar reserva');
  if(!reason?.trim())return null;
  if(entry?.pinned&&!await confirm('A reserva está fixada. Confirmar sua retirada da programação?','Retirar reserva fixada'))return null;
  Object.assign(payload,{action:'agenda_withdraw',reason:reason.trim(),confirm_pinned:!!entry?.pinned,...(activity?{activity}:{})});
 }
 return api('routine',payload);
}
