import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import * as physical from '../static/physical-actions.js';
import {DELEGATED_RIGHTS,reformAdmissionState,reformExecutionBox,reformCompatibleBoxes} from '../static/operational-actions.js';
import {actualDatePayload} from '../static/execution-fields.js';
import {historicalAction} from '../static/history-review.js';
import {esc} from '../static/util.js';

const source=readFileSync(new URL('../static/app.js',import.meta.url),'utf8');
const portion=(start,end)=>{
 const from=source.indexOf(start),to=source.indexOf(end,from);
 assert.ok(from>=0&&to>from,`Production section exists: ${start}`);
 return source.slice(from,to);
};
const plain=value=>JSON.parse(JSON.stringify(value));
const states=['Não iniciada','Em andamento','Encerrada'];
const row={id:'1989|7',fleet:'1989',stage:'7',box:'REBOQUES',resource:'Principal',class:'Reboque',
 status:states[0],actual_start:'',actual_end:'',people:['P'],version:4,os:'OS 1989',notes:'Nota original'};
const base=()=>({grants:['edit'],pages:['actions','office'],config:{operational_policy:{combined_entry:true},
 resources:{boxes:[{id:'REBOQUES',name:'Reboques',kind:'Principal'}],people:[]}},positions:{1989:{id:5,fleet:'1989',box:''}},
 box_positions:{},tasks:[row],actual:{},routine_orders:[]});
// These fields have browser FormData semantics: unchecked/disabled controls are omitted.
// The production handlers are evaluated unmodified; there is no copied admission logic.
class FormValues {
 constructor(form){this.values=Object.values(form.fields).filter(field=>!field.disabled&&(field.type!=='checkbox'||field.checked)).map(field=>[field.name,field.value]);}
 [Symbol.iterator](){return this.values[Symbol.iterator]();}
}
function editor(actual=row,mode='editor'){
 const fields={};
 for(const [name,value] of Object.entries({status:actual.status,actual_start:actual.actual_start?.slice(0,10)||'',actual_start_time:actual.actual_start?.slice(11,16)||'',
  actual_end:actual.actual_end?.slice(0,10)||'',actual_end_time:actual.actual_end?.slice(11,16)||'',people:'P',os:'OS digitada',notes:'Rascunho preservado',
  block_kind:'',block_note:'',confirmed_physical_entry:'yes',entry_previous_id:'5',confirm_start_roster:'yes'}))fields[name]={name,value,disabled:false};
 Object.assign(fields.confirmed_physical_entry,{type:'checkbox',checked:false,disabled:true,required:false});
 Object.assign(fields.confirm_start_roster,{type:'checkbox',checked:true});
 fields.entry_previous_id.disabled=true;
 const label={hidden:true},message={textContent:''},notice={textContent:'Confirme a entrada física da frota 1989 no box REBOQUES antes de iniciar ou retomar.'};
 const group={dataset:{entryMode:mode},querySelector:selector=>selector==='[data-entry-combined]'?label:selector==='[role="status"]'?message:null};
 const form={fields,_actualRow:actual,elements:{namedItem:name=>fields[name]||null},
  querySelector:selector=>selector==='[data-physical-entry]'?group:selector==='.notice'?notice:selector==='[data-actual-id]'?{dataset:{actualId:actual.id}}:null};
 const button={hidden:false,disabled:false,dataset:{entryBox:'REBOQUES',entryPreviousId:'5'},parentElement:group,closest:selector=>selector==='form'?form:null};
 return {form,button,label,message,notice,fields};
}
let current=editor(),calls=[],accepted=true,showApproval,exceptionReason='',apiHandler;
const ctx=vm.createContext({...physical,DELEGATED_RIGHTS,reformAdmissionState,reformExecutionBox,reformCompatibleBoxes,activityExecutors:record=>({names:(record.people||[]).join(', ')}),actualDatePayload,historicalAction,esc,states,FormData:FormValues,
 data:base(),tvMode:false,done:r=>r.status==='Encerrada',can:grant=>ctx.data.grants.includes(grant),
 dialog:{querySelector:selector=>selector==='[data-entry-box]'?current.button:null},
 dialogConfirm:async()=>accepted,
 api:async(path,payload)=>{calls.push([path,plain(payload)]);return apiHandler?apiHandler(path,payload):{ok:true,position:{fleet:'1989',box:'REBOQUES',id:10,stamp:'2026-12-02T11:00'},entry_activity:row.id,staff_people:payload.entry_people||[]};},
 entryBlockDialog:async(fleet,box,why,mayApprove)=>{showApproval={fleet,box,why,mayApprove};return exceptionReason;},
 submit:async(path,payload)=>{calls.push([path,plain(payload)]);return {ok:true};},reformImpedimentPayload:()=>({}),
 sceneStop:null,window:{scrollY:0,scrollTo(){}},load:async()=>{},page:()=>'',note:()=>{},technicianList:()=>''});
vm.runInContext(portion('function physicalEntryField(','function actualEditorFields(')+
 portion('const saveActualRecord=','// Guardado sem rede:')+
 portion('async function registerOfficeLocation(','let movementAuditState='),ctx);

let html=ctx.physicalEntryField(row);
assert.match(html,/confirmed_physical_entry/);assert.match(html,/Registrar somente a entrada/);
assert.match(html,/data-entry-previous-id="5"/);assert.match(html,/confirmação dos executantes é independente/i);
ctx.data.config.operational_policy.combined_entry=false;
assert.doesNotMatch(ctx.physicalEntryField(row),/name="confirmed_physical_entry"/);
assert.match(ctx.physicalEntryField(row),/Confirmar entrada da frota 1989/);
ctx.data.config.operational_policy.combined_entry=true;
ctx.data.positions[1989].box='REBOQUES';assert.equal(ctx.physicalEntryField(row),'');
ctx.data=base();ctx.data.grants=[];assert.equal(ctx.physicalEntryField(row),'');ctx.data=base();
const noForecast={...row,box:'',required_box:''};ctx.data.tasks=[noForecast];
ctx.data.config.resources.boxes=[{id:'B',name:'Box B',kind:'Principal',classes:['Reboque']},{id:'C',name:'Box C',kind:'Principal',classes:['Reboque']}];
assert.match(ctx.physicalEntryField(noForecast),/name="entry_box"[\s\S]*value="B"[\s\S]*value="C"/,'Entry can choose a compatible box before any baseline exists');
assert.match(ctx.physicalEntryField({...noForecast,box:'B'}),/name="entry_box"[\s\S]*value="B" selected[\s\S]*value="C"/,'Forecast does not lock the operator into one bay');
ctx.data.config.resources.boxes=[{id:'B',name:'Box B',kind:'Principal',classes:['Reboque']}];
const staleTarget={...row,box:'REMOVIDO'};
const replacementMarkup=ctx.physicalEntryField(staleTarget,{mode:'start'});
assert.match(replacementMarkup,/name="entry_box"[\s\S]*value="B"/);
assert.doesNotMatch(replacementMarkup,/REMOVIDO|value="B" selected/);
ctx.data.tasks=[{...noForecast,required_box:'REMOVIDO'}];
assert.match(ctx.physicalEntryField(staleTarget),/Não há box compatível e vigente/);
assert.doesNotMatch(ctx.physicalEntryField(staleTarget),/confirmed_physical_entry|name="entry_box"/);
ctx.data.tasks=[{...noForecast,resource:''}];
assert.equal(ctx.physicalEntryField(staleTarget,{mode:'start'}),'','Removing the live box requirement invalidates the old forecast');
ctx.data=base();

assert.deepEqual(plain(ctx.combinedEntryPayload({confirmed_physical_entry:'yes',entry_previous_id:'null'})),{confirmed_physical_entry:true,entry_previous_id:null});
assert.deepEqual(plain(ctx.combinedEntryPayload({confirmed_physical_entry:'yes',entry_previous_id:'5'})),{confirmed_physical_entry:true,entry_previous_id:5});
assert.throws(()=>ctx.combinedEntryPayload({confirmed_physical_entry:'yes'}),/posição física/);
assert.deepEqual(plain(ctx.combinedEntryPayload({})),{confirmed_physical_entry:false});
assert.deepEqual(plain(ctx.combinedEntryPayload({confirmed_physical_entry:'yes',entry_previous_id:'5',entry_box:'C'})),{confirmed_physical_entry:true,entry_previous_id:5,entry_box:'C'});

ctx.syncPhysicalEntry(current.form);
assert.equal(current.label.hidden,true);assert.equal(current.fields.confirmed_physical_entry.disabled,true,'Unstarted notes do not demand an arrival');
Object.assign(current.fields.status,{value:states[1]});current.fields.actual_start.value='2026-12-02';current.fields.actual_start_time.value='08:00';
ctx.syncPhysicalEntry(current.form);
assert.equal(current.label.hidden,false);assert.equal(current.fields.confirmed_physical_entry.required,true);
current.fields.confirmed_physical_entry.checked=true;
const liveValues=Object.fromEntries(new FormValues(current.form));
await vm.runInContext('saveActualRecord',ctx)(row,liveValues,false);
assert.equal(calls[0][1].confirmed_physical_entry,true);assert.equal(calls[0][1].entry_previous_id,5);
assert.deepEqual(calls[0][1].people,['P']);assert.equal(calls[0][1].version,4);assert.equal(calls[0][1].start_roster_confirmed,true);
current.fields.status.value=states[2];current.fields.actual_end.value='2026-12-02';current.fields.actual_end_time.value='09:00';
ctx.syncPhysicalEntry(current.form);
assert.equal(current.label.hidden,true);assert.equal(current.fields.confirmed_physical_entry.checked,false,'Switching to historical completion clears arrival confirmation');
assert.equal(current.fields.confirmed_physical_entry.disabled,true);assert.equal(current.fields.entry_previous_id.disabled,true);
calls=[];
await vm.runInContext('saveActualRecord',ctx)(row,{...liveValues,status:states[2],actual_end:'2026-12-02',actual_end_time:'09:00',history_action:'register',history_reason:'Encerrada anteriormente'},false);
assert.equal(calls[0][1].confirmed_physical_entry,undefined,'Historical completion never sends a stale arrival checkbox');
assert.equal(calls[0][1].entry_previous_id,undefined);
current=editor({...row,status:states[1],actual_start:'2026-12-01T08:00'});
current.fields.actual_start.value='2026-12-02';ctx.syncPhysicalEntry(current.form);
assert.equal(current.fields.confirmed_physical_entry.disabled,true,'Correcting an old start is not a current physical arrival');
current=editor({...row,status:states[1],actual_start:'2026-12-01T08:00',paused:true});ctx.syncPhysicalEntry(current.form);
assert.equal(current.fields.confirmed_physical_entry.disabled,true,'Saving a paused record alone does not resume it');
current=editor(row,'start');ctx.syncPhysicalEntry(current.form);assert.equal(current.label.hidden,false);

// A standalone arrival sends the selected activity and the currently chosen crew,
// preserves pending form edits, and retains the position token captured at opening.
ctx.data=base();current=editor();calls=[];accepted=true;apiHandler=null;
ctx.bindPhysicalEntry(row);
current.fields.people.value='Q';
ctx.data.positions[1989].id=9;
await current.button.onclick();
assert.equal(calls.length,1);
assert.deepEqual(calls[0][1],{fleet:'1989',box:'REBOQUES',previous_id:5,confirmed_entry:true,entry_activity:row.id,entry_people:['Q']});
assert.equal(calls[0][1].suggested_activity,undefined,'An explicit stage is distinct from an inferred-position correction');
assert.equal(ctx.data.positions[1989].id,10);assert.equal(ctx.data.box_positions[1989].inferred,false);
assert.deepEqual(plain(ctx.data.entry_staff[row.id]),['Q']);
assert.equal(current.fields.os.value,'OS digitada');assert.equal(current.fields.notes.value,'Rascunho preservado');
assert.equal(current.fields.people.value,'Q');assert.equal(row.version,4);
assert.equal(current.button.hidden,true);assert.equal(current.notice.textContent,'');
await current.button.onclick();assert.equal(calls.length,1,'A successful arrival cannot be submitted a second time from the form');

// A restored draft can select the only remaining compatible box after the
// forecast box was removed. Both commands must use that explicit selection.
ctx.data=base();ctx.data.config.resources.boxes=[{id:'B',name:'Box B',kind:'Principal'}];
current=editor(staleTarget,'start');calls=[];
const replacement={name:'entry_box',value:'B',selectedOptions:[{textContent:'Box B'}]};
const caption={textContent:''};
const originalQuery=current.form.querySelector,originalGroupQuery=current.button.parentElement.querySelector;
current.fields.entry_box=replacement;
current.form.querySelector=selector=>selector==='[data-entry-box-choice]'?replacement:
 selector==='[data-entry-caption]'?caption:originalQuery(selector);
current.button.parentElement.querySelector=selector=>selector==='[data-entry-box-choice]'?replacement:originalGroupQuery(selector);
ctx.bindPhysicalEntry(staleTarget);
assert.equal(current.button.dataset.entryBox,'B','Restoring a selected option initializes the separate-entry destination');
assert.match(caption.textContent,/Box B/);
current.fields.confirmed_physical_entry.checked=true;
await vm.runInContext('saveActualRecord',ctx)(staleTarget,Object.fromEntries(new FormValues(current.form)),false);
assert.equal(calls[0][1].entry_box,'B');
assert.equal(calls[0][1].confirmed_physical_entry,true);
apiHandler=async()=>({ok:true,position:{fleet:'1989',box:'B',id:10},entry_activity:row.id});
await current.button.onclick();
assert.equal(calls[1][0],'location');
assert.equal(calls[1][1].box,'B');assert.equal(calls[1][1].entry_activity,row.id);
assert.equal(calls[1][1].previous_id,5);

ctx.data=base();current=editor();calls=[];accepted=false;ctx.bindPhysicalEntry(row);await current.button.onclick();
assert.equal(calls.length,0);assert.equal(current.button.disabled,false);assert.equal(current.button.hidden,false);
assert.equal(current.fields.notes.value,'Rascunho preservado');

const blocked=()=>Object.assign(new Error('Entrada não liberada: A etapa 1989|7 aguarda o término de 1989|6. Aguarde a liberação ou solicite autorização excepcional.'),{status:422,body:{code:'ENTRY_NOT_READY'}});
accepted=true;exceptionReason='';
for(const grants of [['edit'],['edit','entry_approve'],['edit','approve']]){
 ctx.data=base();ctx.data.grants=grants;current=editor();calls=[];showApproval=null;apiHandler=async()=>{throw blocked();};
 ctx.bindPhysicalEntry(row);await current.button.onclick();
 assert.equal(calls.length,1,'A refused regular arrival never automatically grants an exception');
 assert.equal(showApproval.mayApprove,grants.length>1);
 assert.equal(showApproval.why,'A etapa 1989|7 aguarda o término de 1989|6','The specific server blocker is preserved');
 assert.equal(current.button.disabled,false);assert.equal(current.button.hidden,false);
 assert.equal(current.fields.notes.value,'Rascunho preservado');
}
ctx.data=base();ctx.data.grants=['edit','entry_approve'];current=editor();calls=[];exceptionReason='Equipamento já está na área de atendimento';
apiHandler=async(path,payload)=>{if(!payload.entry_exception_reason)throw blocked();return {ok:true,position:{id:11,fleet:'1989',box:'REBOQUES'},staff_people:[]};};
ctx.bindPhysicalEntry(row);await current.button.onclick();
assert.equal(calls.length,2);assert.equal(calls[1][1].entry_exception_reason,exceptionReason);
assert.equal(calls[1][1].entry_activity,row.id);assert.equal(calls[1][1].previous_id,5);
assert.deepEqual(calls[1][1].entry_people,['P']);
assert.equal(ctx.data.positions[1989].id,11);

// Inferred-position confirmation continues to use its own server contract.
ctx.data=base();calls=[];apiHandler=null;exceptionReason='';
await ctx.registerOfficeLocation('1989','REBOQUES',5,'1989|running');
assert.equal(calls[0][1].suggested_activity,'1989|running');assert.equal(calls[0][1].entry_activity,undefined);

// Quick start uses the same field and the captured token as the complete editor.
let startHandler,startMarkup,startChanges;
ctx.data=base();current=editor(row,'start');
ctx.modal=(title,markup,label,callback)=>{startMarkup=markup;startHandler=callback;};
ctx.executorsGroup=()=>'';ctx.validExecutionOS=()=>true;ctx.activityStageTitle=record=>'Etapa '+record.stage;
ctx.missingEquipmentName='Equipamento';ctx.fmt=String;
ctx.stageWrites={start:{now:'start'},pause:{paused:true},resume:{paused:false},finish:{status:states[2]}};
ctx.saveStageCard=async(record,changes)=>{startChanges=plain(changes);return {queued:false};};
ctx.dialog.close=()=>{};ctx.afterSave=async()=>true;ctx.noteActualSaved=()=>{};
vm.runInContext(portion('function confirmStageStart(','// Pausar exige motivo'),ctx);
ctx.confirmStageStart(row);assert.match(startMarkup,/data-entry-mode="start"/);
current.fields.confirmed_physical_entry.checked=true;
ctx.data.positions[1989].id=44;
await startHandler(Object.fromEntries(new FormValues(current.form)));
assert.equal(startChanges.confirmed_physical_entry,true);assert.equal(startChanges.entry_previous_id,5);
assert.equal(startChanges.start_roster_confirmed,true);assert.deepEqual(startChanges.people,['P']);

// Resume uses the same explicit crew/entry form and captures the position before saving.
let resumeChanges;
ctx.data=base();current=editor({...row,status:states[1],paused:true,actual_start:'2026-12-01T08:00'},'start');
ctx.activitySaves=new Set();ctx.stageEntryHold=()=>'';ctx.boxName=String;ctx.fmt=String;
ctx.saveStageCard=async(record,changes)=>{resumeChanges=plain(changes);return {queued:false};};
ctx.afterSave=async()=>true;ctx.noteActualSaved=()=>{};ctx.paintOutbox=()=>{};
vm.runInContext(portion('async function runStageQuick(','async function openMaintenance('),ctx);
await ctx.runStageQuick({...row,status:states[1],paused:true,actual_start:'2026-12-01T08:00'},'resume');
assert.match(startMarkup,/retomada preserva o avanço/);
current.fields.confirmed_physical_entry.checked=true;
ctx.data.positions[1989].id=99;
await startHandler(Object.fromEntries(new FormValues(current.form)));
assert.equal(resumeChanges.confirmed_physical_entry,true);assert.equal(resumeChanges.entry_previous_id,5);
assert.equal(resumeChanges.start_roster_confirmed,true);assert.equal(resumeChanges.paused,false);
assert.deepEqual(resumeChanges.people,['P']);
// A pause cause may be an active impediment: clearing it requires explicit confirmation.
ctx.confirmStageStart({...row,status:states[1],paused:true,block:'Material',actual_start:'2026-12-01T08:00'},true);
assert.match(startMarkup,/confirm_impediment_resolved/);
await assert.rejects(()=>startHandler(Object.fromEntries(new FormValues(current.form))),/resolução do impedimento/);
await startHandler({...Object.fromEntries(new FormValues(current.form)),confirm_impediment_resolved:'yes'});
assert.equal(resumeChanges.close_impediment,true);
// With separate-entry policy, resolve the cause while preserving the pause,
// reload the current version, then open entry/crew confirmation. No dead end.
ctx.data=base();ctx.data.config.operational_policy.combined_entry=false;
const separateReturn={...row,resource:'Principal',status:states[1],paused:true,block:'Material',actual_start:'2026-12-01T08:00'};
ctx.scopeRows=()=>[{...separateReturn,block:'',version:5}];
ctx.confirmStageStart(separateReturn,true);
assert.match(startMarkup,/mantendo a etapa pausada/);
await assert.rejects(()=>startHandler({}),/resolução do impedimento/);
await startHandler({confirm_impediment_resolved:'yes'});
assert.equal(resumeChanges.paused,true);assert.equal(resumeChanges.close_impediment,true);
assert.equal(resumeChanges.now,undefined);assert.equal(resumeChanges.confirmed_physical_entry,undefined);
assert.match(startMarkup,/Confira os executantes reais/);
assert.doesNotMatch(startMarkup,/name="confirmed_physical_entry"/,'The separate-entry policy remains respected');
// A booked return sends only the selected stage and captured versions, with no reprogramming consent.
ctx.data=base();ctx.data.revision=12;ctx.data.database_id='db';ctx.data.operational_agenda={entries:{1989:{resume_booked:true,pinned:true}}};
current=editor({...row,status:states[1],paused:true,actual_start:'2026-12-01T08:00'},'start');calls=[];apiHandler=null;
ctx.confirmStageStart({...row,status:states[1],paused:true,actual_start:'2026-12-01T08:00'},true);
current.fields.confirmed_physical_entry.checked=true;ctx.data.revision=13;
await startHandler(Object.fromEntries(new FormValues(current.form)));
assert.equal(calls[0][1].action,'agenda_resume');assert.equal(calls[0][1].activity,row.id);assert.deepEqual(calls[0][1].versions,{[row.id]:4});
assert.equal(calls[0][1].revision,12);assert.equal(calls[0][1].confirm_pinned,undefined);assert.equal(calls[0][1].start_roster_confirmed,true);
assert.equal(calls[0][1].close_impediment,false);assert.equal(calls[0][1].previous_id,5);

// An old execution with no valid order is regularized inline, with its own audit
// reason, both with and without an operational return reservation.
ctx.validExecutionOS=value=>String(value||'').startsWith('OS');
ctx.input=(label,name,value,type,attrs)=>`<label>${label}<input name="${name}" ${attrs}></label>`;
const missingOrder={...row,os:'',status:states[1],paused:true,actual_start:'2026-12-01T08:00'};
for(const booked of [false,true]){
 ctx.data=base();ctx.data.revision=12;ctx.data.database_id='db';
 if(booked)ctx.data.operational_agenda={entries:{1989:{resume_booked:true}}};
 current=editor(missingOrder,'start');calls=[];ctx.confirmStageStart(missingOrder,true);
 assert.match(startMarkup,/name="os_reason"/);
 const values={...Object.fromEntries(new FormValues(current.form)),os:'OS 1989-2'};
 await assert.rejects(()=>startHandler(values),/Justifique a regularização/);
 await startHandler({...values,os_reason:'O.S. confirmada no documento da oficina'});
 const payload=booked?calls[0][1]:resumeChanges;
 assert.equal(payload.os,'OS 1989-2');assert.equal(payload.os_before,'');
 assert.equal(payload.os_reason,'O.S. confirmada no documento da oficina');
}


// The actual account form keeps the new permission opt-in and scoped. It never
// exposes general planning/dependency approval to the Gestor profile.
ctx.restrictableProfiles=['encarregado','gestor'];
ctx.data.access_profiles=Object.fromEntries(['administrador','gestor','encarregado','planejador','tv'].map(role=>[role,{pages:['actions']}]));
vm.runInContext(portion('function syncScopeForm(','function scopePayload('),ctx);
function account(role,chosen=[],restricted=false){
 const permissionNames=['edit',...Object.keys(DELEGATED_RIGHTS),'approve','config','plan','finance','users'];
 const permissionFields=Object.fromEntries(permissionNames.map(value=>{
  const label={hidden:false};return [value,{value,checked:chosen.includes(value),disabled:false,closest:()=>label,label}];
 }));
 const pickers={hidden:false},scope={hidden:false,querySelector:()=>pickers,querySelectorAll:()=>[]};
 const field={value:'actions',checked:true,disabled:false,closest:()=>({})};
 const screens={querySelectorAll:()=>[field],querySelector:()=>field.disabled?null:field};
 const form={querySelector:selector=>selector==='[name="role"]'?{value:role}:selector==='[name="scope_restricted"]'?{checked:restricted}:scope,
  querySelectorAll:selector=>selector==='[name="permission"]'?Object.values(permissionFields):selector==='.account-page-group'?[screens]:[]};
 ctx.syncScopeForm(form);return permissionFields;
}
let permissions=account('gestor',['edit']);
assert.equal(permissions.entry_approve.disabled,false);assert.equal(permissions.entry_approve.checked,false,'The permission is not checked automatically');
for(const restricted of [false,true]){
 permissions=account('gestor',['edit','entry_approve','approve'],restricted);
 assert.equal(permissions.entry_approve.disabled,false);assert.equal(permissions.entry_approve.checked,true);
 assert.equal(permissions.entry_approve.label.hidden,false);
 assert.equal(permissions.approve.checked,false);assert.equal(permissions.approve.disabled,true);assert.equal(permissions.approve.label.hidden,true);
}
for(const role of ['encarregado','planejador','tv']){
 permissions=account(role,['edit','entry_approve']);
 assert.equal(permissions.entry_approve.checked,false);assert.equal(permissions.entry_approve.disabled,true);assert.equal(permissions.entry_approve.label.hidden,true);
}
for(const grant of Object.keys(DELEGATED_RIGHTS)){
 const delegated=account('gestor',['edit',grant],true);
 assert.equal(delegated[grant].disabled,false);assert.equal(delegated[grant].checked,true);
 assert.equal(account('gestor',['edit'])[grant].checked,false);
}
permissions=account('administrador',['edit','entry_approve']);assert.equal(permissions.entry_approve.checked,true);assert.equal(permissions.entry_approve.disabled,false);

console.log('Actual entry context: selected stage/crew, live versus historical confirmation, preserved edits, captured position, cancellation and explicit approval: OK');
