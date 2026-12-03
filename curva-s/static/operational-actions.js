// One client policy for all workshop entry points. Every write is revalidated by the server.
export const WORK_PAGES=['actions','office','week','curve','gantt'];
export const DELEGATED_RIGHTS={
 entry_approve:'Autorizar entrada excepcional',
 technical_approve:'Autorizar exceções técnicas',
 order_correct:'Corrigir O.S. executada',
 history_review:'Revisar conflitos de histórico',
 attendance_manage:'Suspender atendimento e retirar reservas'
};
export function hasOperationalAccess(data){
 return data?.role!=='tv'&&!data?.device_readonly&&WORK_PAGES.some(page=>data?.pages?.includes(page));
}
export function operationAllowed(data,operation){
 if(!hasOperationalAccess(data))return false;
 const grants=new Set(data?.grants||[]),edit=grants.has('edit');
 if(operation==='edit'||operation==='reactivate'||operation==='resume')return edit;
 if(operation==='priority')return grants.has('plan');
 if(operation==='reprogram')return grants.has('plan')&&data.pages.includes('week');
 if(operation==='withdraw')return grants.has('plan')||edit&&grants.has('attendance_manage');
 if(operation==='suspend')return edit&&(grants.has('plan')||grants.has('attendance_manage'));
 if(Object.hasOwn(DELEGATED_RIGHTS,operation))return edit&&(grants.has('approve')||grants.has(operation));
 return false;
}
const boxMatchesTask=(box,task)=>task.resource&&box.kind===task.resource&&
 (!task.required_box||task.required_box===box.id)&&(!box.classes?.length||box.classes.includes(task.class));
const boxEffective=(box,day)=>!day||(box.periods||[box]).some(period=>
 (!period.start||period.start<=day)&&(!period.end||day<=period.end));

export function reformExecutionBox(data,row){
 const task=(data.tasks||[]).find(item=>item.id===row.id)||row;
 if(!task.resource)return '';
 const present=data.positions?.[row.fleet]?.box;
 if(present&&data.config?.resources?.boxes?.some(box=>box.id===present&&boxMatchesTask(box,task)))return present;
 if(task.required_box)return task.required_box;
 const previous=data.actual?.[row.id]?.execution_box||row.execution_box;
 const compatible=reformCompatibleBoxes(data,row);
 return [previous,row.box].find(box=>compatible.some(option=>option.id===box))||'';
}
export function reformCompatibleBoxes(data,row){
 const task=(data.tasks||[]).find(item=>item.id===row.id)||row;
 return (data.config?.resources?.boxes||[]).filter(box=>boxMatchesTask(box,task)&&boxEffective(box,data.today));
}
export function reformAdmissionState(data,row){
 const box=reformExecutionBox(data,row);
 const entry=data.box_admission?.[box]?.operational?.find(item=>item.planned_id===row.id)||
  data.box_pressure?.[box]?.waiting?.find(item=>item.planned_id===row.id);
 const withdrawal=data.operational_agenda?.withdrawn?.[row.fleet];
 const suspended=withdrawal?.kind==='suspended'&&(withdrawal.full||!withdrawal.ids||withdrawal.ids.includes(row.id))||entry?.attendance_suspended===true||data.reform_queue?.[row.fleet]?.reactivation_required===true;
 const reason=suspended?'Atendimento suspenso. Reative o atendimento para voltar a operar.':
  box&&data.positions?.[row.fleet]?.box!==box&&entry?.can_enter===false?(entry.entry_reason||'Confira os recursos para a entrada no box.') : '';
 const task=(data.tasks||[]).find(item=>item.id===row.id)||row;
 const chooseBox=!task.required_box&&!data.positions?.[row.fleet]?.box&&reformCompatibleBoxes(data,row).length>1;
 return {entry,box,suspended,reason,code:entry?.entry_code||'',chooseBox,
  reviewCrew:!suspended&&!!reason&&(entry?.team_repairable===true||['CREW_QUALIFICATION','CREW_BUSY','WORKING_WINDOW'].includes(entry?.entry_code)),
  advisory:entry?.schedule_advisory||''};
}
export function reformLifecycleOptions(data,fleet){
 const entry=data.operational_agenda?.entries?.[fleet],suspended=data.operational_agenda?.withdrawn?.[fleet]?.kind==='suspended'||data.reform_queue?.[fleet]?.reactivation_required===true;
 const rows=(data.tasks||[]).filter(row=>row.fleet===fleet),unfinished=rows.some(row=>data.actual?.[row.id]?.status!=='Encerrada');
 const result=[];
 if(suspended&&operationAllowed(data,'reactivate'))result.push(['reactivate','Reativar atendimento']);
 if(!suspended&&unfinished&&operationAllowed(data,'suspend'))result.push(['suspend_attendance','Suspender atendimento']);
 if(entry&&operationAllowed(data,'withdraw'))result.push(['withdraw_reservation','Retirar reserva da programação']);
 if(unfinished&&operationAllowed(data,'reprogram'))result.push(['reprogram','Reprogramar saldo']);
 return result;
}
