import assert from 'node:assert/strict';
import {showCommitted} from '../static/operation-feedback.js';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import * as physical from '../static/physical-actions.js';
import {reformExecutionBox} from '../static/operational-actions.js';
import {askExecution,askMaintenance,askReservationSuspension} from '../static/maintenance-dialog.js';
import {routineRunning,routineWaiting} from '../static/routine-ui.js';
import {STATUS_LABELS,STATE_NAMES,progressState} from '../static/layout.js';
import {esc,fmt} from '../static/util.js';

const plain=value=>JSON.parse(JSON.stringify(value));
const original={grants:['edit','plan'],pages:['actions','office','week'],database_id:'base',revision:8,
 config:{resources:{boxes:[{id:'B',name:'Box B'},{id:'C',name:'Box C'}],people:[]}},
 positions:{F:{fleet:'F',box:'B',id:7,stamp:'2020-01-01T08:00'}},box_positions:{F:{fleet:'F',box:'B',inferred:false}},
 tasks:[{id:'F|1',fleet:'F',stage:'1',activity:'Mecânica',resource:'Principal',box:'B'},{id:'F|2',fleet:'F',stage:'2',activity:'Elétrica',resource:'Principal',box:'B'}],
 actual:{'F|1':{status:'Em andamento',actual_start:'2020-01-01T08:00',paused:true,pct:45,pause_reason:'Material'}},routine_orders:[]};
const data=structuredClone(original);
assert.equal(physical.withdrawalState(data,'F').enabled,true,'Paused reform remains eligible for a later physical withdrawal');
assert.match(physical.presenceSummaryHtml(physical.maintenancePresence(data,'F',data.actual['F|1'])),/Pausada.*Material[\s\S]*vaga ocupada/);
data.actual['F|2']={status:'Em andamento',actual_start:'2020-01-01T09:00',block:'Falta peça',block_scope:'total'};
assert.match(physical.withdrawalState(data,'F').reason,/Elétrica/,'A total impediment is not an explicit pause');
assert.match(physical.withdrawalButtonHtml(physical.withdrawalState(data,'F')),/disabled[\s\S]*Elétrica/);
data.actual['F|2'].paused=true;assert.equal(physical.withdrawalState(data,'F').enabled,true);
data.actual['F|2']={status:'Encerrada',actual_start:'2020-01-01T09:00',actual_end:'2099-01-01T09:00'};
assert.equal(physical.withdrawalState(data,'F').enabled,false,'A future finish does not release physical occupancy now');
delete data.actual['F|2'];data.grants=[];assert.match(physical.withdrawalState(data,'F').reason,/permissão/);
data.grants=['edit'];data.pages=['actions'];assert.equal(physical.withdrawalState(data,'F').enabled,true,'A scoped operational page may confirm withdrawal');
data.pages=['costs'];assert.match(physical.withdrawalState(data,'F').reason,/tela operacional/);
data.pages=['office'];data.box_positions.F.reconciliation=true;assert.match(physical.withdrawalState(data,'F').reason,/divergentes/);
data.box_positions.F.reconciliation=false;
const stage={name:'Inspeção',box:'B',status:'Em andamento',paused:true,actual_start:'2020-01-01T09:00',pct:35,impediment:'Peça',people:['A']};
const order={id:'O',fleet:'F',type:'Preventiva',os:'OS 42',version:4,stages:[stage]};data.routine_orders=[order];
assert.equal(physical.withdrawalState(data,'F',{mode:'routine',stage,order:'O',index:0}).enabled,true);
const entered={name:'Programada',box:'B',status:'Programada',entry_confirmed_at:'2020-01-01T09:00',people:['A'],pct:0};
assert.equal(physical.routineHasPresence(entered),true);assert.equal(physical.routineHasPresence({...entered,removed_from_box:true}),false);
const entryData={...data,routine_orders:[{...order,stages:[{...entered,start:'2020-01-01T08:00'}]}]};
assert.equal(routineRunning(entryData).length,1,'Arrival alone is already physical occupancy');
assert.equal(routineWaiting(entryData,Date.now()).length,0,'An entered vehicle is not waiting outside');
assert.match(physical.withdrawalState(entryData,'F').reason,/manutenção de rotina/,'Reform points to the owner of the physical visit');
stage.removed_from_box=true;data.positions={};data.box_positions={};
assert.equal(physical.routineHasPresence(stage),false);
assert.match(physical.maintenancePresence(data,'F',stage,{mode:'routine'}).presence.text,/Fora do box.*retorno/);
stage.removed_from_box=false;
const intent=physical.movementIntent(original,{fleet:'F',box:'C'});
assert.deepEqual(intent.payload,{fleet:'F',box:'C',previous_id:7,confirmed_entry:true,confirmed_exit:true});
assert.match(intent.description,/Frota F[\s\S]*Origem: Box B[\s\S]*Destino: Box C/);
assert.equal(await physical.confirmedMovement(intent,async()=>false),null,'Cancel has no payload to send');
assert.equal((await physical.confirmedMovement(intent,async()=>true)).previous_id,7);
assert.equal(progressState(90),'progress');assert.equal(progressState(91),'done');
assert.equal(STATE_NAMES.done,'Fase final');assert.match(STATUS_LABELS.done,/Fase final/);

// Minimal DOM with real field state, validation, event handlers and dialog lifecycle.
// No browser, parser snapshots or implementation copies are used for the command dialog.
class Node {
 constructor(tag){this.tagName=tag.toUpperCase();this.children=[];this.listeners={};this.attributes={};this.hidden=false;this.disabled=false;this.required=false;this.checked=false;this.style={setProperty(){}};this._value=undefined;}
 get parentNode(){return this.parentElement;}
 get firstChild(){return this.children[0];}
 get childElementCount(){return this.children.filter(n=>n.tagName!=='#TEXT').length;}
 set textContent(text){if(this.tagName==='#TEXT'){this._text=String(text);return;}this.children=[];if(text!==''){const n=new Node('#text');n._text=String(text);n.parentElement=this;this.children.push(n);}}
 get textContent(){return this.tagName==='#TEXT'?this._text:this.children.map(n=>n.textContent).join('');}
 append(...nodes){for(let node of nodes){if(typeof node==='string'){const text=new Node('#text');text._text=node;node=text;}node.parentElement=this;this.children.push(node);}}
 insertBefore(node,before){if(!before)return this.append(node);const index=this.children.indexOf(before);assert.ok(index>=0);node.parentElement=this;this.children.splice(index,0,node);}
 add(node){this.append(node);}
 get options(){return this.children;}
 get value(){return this._value??(this.tagName==='SELECT'?this.children.find(n=>!n.disabled)?.value||'':'');}
 set value(value){this._value=String(value);}
 setAttribute(name,value){this.attributes[name]=String(value);}
 addEventListener(type,fn){(this.listeners[type]??=[]).push(fn);}
 focus(){} select(){}
 remove(){if(this.parentElement)this.parentElement.children=this.parentElement.children.filter(n=>n!==this);}
 showModal(){this.open=true;}
 close(value=''){this.returnValue=value;this.open=false;for(const fn of this.listeners.close||[])fn();}
 reportValidity(){return walk(this).every(n=>n.disabled||!n.required||(n.type==='checkbox'?n.checked:!!n.value));}
}
const walk=node=>[node,...node.children.flatMap(walk)];
globalThis.document={body:new Node('body'),createElement:tag=>new Node(tag)};
globalThis.Option=class extends Node{constructor(label,value){super('option');this.textContent=label;this.value=value;}};
const modal=()=>document.body.children.at(-1);
const field=(dialog,label)=>walk(dialog).find(n=>n.tagName==='LABEL'&&n.firstChild?.textContent.startsWith(label))?.children.find(n=>n.tagName!=='#TEXT');
const form=dialog=>walk(dialog).find(n=>n.tagName==='FORM');
const submit=dialog=>form(dialog).onsubmit({preventDefault(){}});
const cancel=dialog=>walk(dialog).find(n=>n.tagName==='BUTTON'&&n.textContent==='Voltar').onclick();
const model=physical.maintenancePresence({...original,routine_orders:[order]},'F',stage,{mode:'routine',order:'O',index:0});

let request=askExecution({order,stage,actions:['exit'],physical:model});let dialog=modal();
assert.match(dialog.textContent,/retirada do box[\s\S]*vaga será liberada|retirada do box[\s\S]*vaga ocupada/i);
submit(dialog);assert.equal(dialog.open,true,'Missing physical confirmation prevents a write');
field(dialog,'Confirmo').checked=true;submit(dialog);
assert.deepEqual(await request,{action:'exit',confirmed_exit:true},'Later withdrawal does not resend pause, percentage, reason or start');
request=askExecution({order,stage,actions:['exit'],physical:model});dialog=modal();cancel(dialog);assert.equal(await request,null);
request=askExecution({order,stage,actions:[['exit',physical.WITHDRAW_LABEL,'Elétrica ainda executando']],physical:model,initial:'exit'});dialog=modal();
assert.equal(field(dialog,'Ação').options[0].disabled,true);assert.match(dialog.textContent,/Elétrica ainda executando/);
field(dialog,'Confirmo').checked=true;submit(dialog);assert.equal(dialog.open,true);cancel(dialog);await request;

request=askExecution({order,stage:entered,actions:['enter'],physical:{...model,presence:{...model.presence,present:false}}});dialog=modal();
assert.equal(field(dialog,'O.S.').disabled,true,'Entry alone does not demand an OS or start execution');
assert.match(dialog.textContent,/sem iniciar a execução/);field(dialog,'Confirmo').checked=true;submit(dialog);
assert.deepEqual(await request,{action:'enter',confirmed_entry:true});
request=askExecution({order,stage:entered,actions:['start'],physical:model});dialog=modal();
assert.match(dialog.textContent,/Não será criada uma nova entrada/);field(dialog,'O equipamento').checked=true;submit(dialog);
assert.deepEqual(await request,{action:'start',os:'OS 42',confirmed_entry:true});
request=askExecution({order,stage:{...stage,paused:false},actions:['suspend'],physical:model});dialog=modal();
field(dialog,'Presença do equipamento').value='keep';field(dialog,'Impedimento').value='Peça';field(dialog,'Presença do equipamento').onchange();
assert.match(dialog.textContent,/vaga continua ocupada/);submit(dialog);const paused=await request;
assert.equal(paused.remove_box,false);assert.equal(paused.confirmed_exit,undefined);
request=askExecution({order,stage:{...stage,paused:false},actions:['suspend'],physical:model});dialog=modal();
field(dialog,'Presença do equipamento').value='exit';field(dialog,'Impedimento').value='Peça';submit(dialog);
assert.equal((await request).confirmed_exit,true);
request=askExecution({order,stage,actions:['suspend'],physical:model,leaveReason:'Outro serviço em execução'});dialog=modal();
assert.equal(field(dialog,'Presença do equipamento').options.find(n=>n.value==='exit').disabled,true);
cancel(dialog);await request;
request=askExecution({order:{...order,fleet:''},stage,actions:['suspend'],mode:'cc'});dialog=modal();
assert.equal(field(dialog,'Presença do equipamento').disabled,true);cancel(dialog);await request;
request=askMaintenance({fleet:'F',number:1,title:'Etapa',status:'Pausada',progress:'35%',presence:'No box B · vaga ocupada'},[['physical_exit',physical.WITHDRAW_LABEL,'Sem permissão de apontamento']]);dialog=modal();
assert.match(dialog.textContent,/vaga ocupada/);assert.equal(walk(dialog).find(n=>n.tagName==='BUTTON'&&n.value==='physical_exit').disabled,true);dialog.close('cancel');await request;
request=askReservationSuspension({fleet:'F',presence:model.presence});dialog=modal();
assert.match(dialog.textContent,/Suspender atendimento.*pausa as etapas em execução/);
field(dialog,'Motivo').value='Falta peça';field(dialog,'Situação física').value='exit';field(dialog,'Situação física').onchange();
assert.match(dialog.textContent,/origem: Box B → Fora do box/);submit(dialog);
assert.deepEqual(await request,{reason:'Falta peça',remove_box:true,confirmed_exit:true});
request=askReservationSuspension({fleet:'F',presence:model.presence,leaveReason:'Serviço paralelo em execução'});dialog=modal();
assert.equal(field(dialog,'Situação física').options.find(option=>option.value==='exit').disabled,true);cancel(dialog);assert.equal(await request,null);

// Production location handler: confirmation is shared and captures the original position.
const source=readFileSync(new URL('../static/app.js',import.meta.url),'utf8');
const portion=(start,end)=>source.slice(source.indexOf(start),source.indexOf(end,source.indexOf(start)));
let calls=[],confirmations=[],accept=true,finishConfirmation;
const context=vm.createContext({...physical,reformExecutionBox,data:structuredClone(original),tvMode:false,can:()=>true,sceneStop:null,
 api:async(path,payload)=>{calls.push([path,plain(payload)]);return {ok:true};},
 dialogConfirm:async(description,title)=>{confirmations.push([description,title]);return accept;},
 dialog:{open:false},window:{scrollY:0,scrollTo(){}},load:async()=>{},page:()=>'',note:()=>{},technicianList:()=>'',boxName:String,AbortSignal,
 showCommitted:options=>showCommitted({...options,document:null})});
vm.runInContext(portion('async function registerOfficeLocation(','let movementAuditState='),context);
await context.saveOfficeLocation('F','',7);assert.equal(calls.length,1);assert.equal(confirmations.length,1);
assert.deepEqual(calls[0][1],{fleet:'F',box:'',previous_id:7,confirmed_exit:true});
calls=[];accept=false;await context.saveOfficeLocation('F','',7);assert.equal(calls.length,0);
context.dialogConfirm=()=>new Promise(resolve=>{finishConfirmation=resolve;});
const saving=context.saveOfficeLocation('F','C',7);context.data.positions.F={box:'C',id:99};finishConfirmation(true);await saving;
assert.equal(calls[0][1].previous_id,7,'A refresh during confirmation must not overwrite concurrency evidence');
assert.equal(calls[0][1].confirmed_entry,true);assert.equal(calls[0][1].confirmed_exit,true);
context.data=structuredClone(original);context.data.actual['F|2']={status:'Em andamento',actual_start:'2020-01-01T08:00'};calls=[];
await assert.rejects(context.saveOfficeLocation('F','',7),/Elétrica/);assert.equal(calls.length,0);

// A queue click requires a currently applicable vacancy and never changes into
// exceptional admission after a denial. An acknowledged write survives read failure.
context.data={...structuredClone(original),positions:{},box_positions:{},routine_orders:[],
 box_admission:{C:{free_slots:0,operational:[{fleet:'F',can_enter:true,planned_id:'F|1'}]}}};
context.dialogConfirm=async()=>true;
let exceptionalDialogs=0;
context.entryBlockDialog=async()=>{exceptionalDialogs++;return 'Justificativa';};
await assert.rejects(context.saveOfficeLocation('F','C',null,undefined,{fromQueue:true}),/vaga/);
assert.equal(calls.length,0);
context.data.box_admission.C.free_slots=1;
context.api=async()=>{
 calls.push('POST');throw Object.assign(new Error('Entrada não liberada: Aguardando vaga.'),{status:422,body:{code:'ENTRY_NOT_READY'}});
};
await assert.rejects(context.saveOfficeLocation('F','C',null,undefined,{fromQueue:true}),/Aguardando vaga/);
assert.equal(calls.length,1);assert.equal(exceptionalDialogs,0);
calls=[];
let outcome='';
context.note=message=>{outcome=message;};
context.load=async()=>{throw Error('Leitura indisponível');};
context.api=async(path,payload)=>{
 calls.push([path,plain(payload)]);return {ok:true,position:{fleet:'F',box:'C',id:20}};
};
const committed=await context.saveOfficeLocation('F','C',null,undefined,{fromQueue:true});
assert.equal(committed.position.id,20);
assert.equal(calls[0][1].entry_activity,'F|1');
assert.match(outcome,/registrada.*leitura atualizada/);
await assert.rejects(context.saveOfficeLocation('F','C',null,undefined,{fromQueue:true}),/posição no box/);
assert.equal(calls.length,1);

// The actual pause form captures the old location ID and only releases a bay on explicit exit.
let pauseSubmit,pauseHtml,pauseChanges;
const pausing=vm.createContext({...physical,reformExecutionBox,data:structuredClone(original),esc,fmt,
 boxName:String,activityStageTitle:row=>row.activity,missingEquipmentName:'Equipamento',
 select:(...args)=>args.join(' '),input:()=>'',blockReasons:()=>['Peça'],
 modal:(title,html,submit,callback)=>{pauseSubmit=callback;pauseHtml=html;},
 stageWrites:{pause:{paused:true}},reformImpedimentPayload:()=>({}),
 saveStageCard:async(row,changes)=>{pauseChanges=plain(changes);return {queued:false};},
 dialog:{close(){}},afterSave:async()=>{},note:()=>{},noteActualSaved:()=>{}});
vm.runInContext(portion('function confirmStagePause(','function applyStageQuick('),pausing);
pausing.confirmStagePause({...original.tasks[0],pct:45});
assert.match(pauseHtml,/vaga continuará ocupada/);
pausing.data.positions.F.id=99;
await pauseSubmit({pause_reason:'Peça',pause_presence:'exit'});
assert.equal(pauseChanges.pause_exit_id,7,'Later data changes cannot replace the captured pause-exit token');
assert.equal(pauseChanges.confirmed_exit,true);
pausing.data=structuredClone(original);pausing.confirmStagePause({...original.tasks[0],pct:45});
await pauseSubmit({pause_reason:'Peça',pause_presence:'keep'});
assert.equal(pauseChanges.pause_exit_id,undefined);assert.equal(pauseChanges.confirmed_exit,undefined);

// The real maintenance dispatcher offers the later withdrawal and separate entry.
let shown,chosen='exit';calls=[];
const routineData={...structuredClone(original),routine_orders:[structuredClone(order)]};
const dispatcher=vm.createContext({...physical,reformExecutionBox,data:routineData,can:g=>routineData.grants.includes(g),canView:p=>routineData.pages.includes(p),
 stageReady:()=>true,askExecution:async args=>{shown=args;return chosen?{action:chosen,...(chosen==='enter'?{confirmed_entry:true}:{confirmed_exit:true})}:null;},
 equipmentName:()=>'',missingEquipmentName:'Equipamento',fmt,standardName:String,api:async(path,payload)=>{calls.push([path,plain(payload)]);return {};},load:async()=>{},note:()=>{}});
vm.runInContext(portion('async function openMaintenance(','function openActual('),dispatcher);
await dispatcher.openMaintenance('O',0);
assert.ok(shown.actions.some(a=>Array.isArray(a)&&a[0]==='exit'&&!a[2]));assert.equal(calls[0][1].version,4);assert.equal(calls[0][1].action,'exit');
routineData.routine_orders[0].stages=[{...entered,entry_confirmed_at:undefined}];routineData.positions={};routineData.box_positions={};chosen=null;
await dispatcher.openMaintenance('O',0);assert.ok(shown.actions.some(a=>Array.isArray(a)&&a[0]==='enter'));
routineData.grants=[];routineData.routine_orders[0].stages=[{...entered}];
await dispatcher.openMaintenance('O',0);assert.ok(shown.actions.some(a=>Array.isArray(a)&&a[0]==='exit'&&a[2].includes('permissão')));
console.log('V16.3.2 UI: pós-pausa, presença pré-início, permissões, serviço paralelo, confirmação única, cancelamento e concorrência: OK');
