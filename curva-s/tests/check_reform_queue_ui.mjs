import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {queueRecord,queueTasks,reformQueueOptions,reformQueueButtons,queueFormModel,queueFormHtml,
 queueSubmitter,openReformQueueDialog,queueDetailsHtml,queueStateText,queueSourceText} from '../static/reform-queue-ui.js';
import {waitingFleet,queueSince,queueWaitText,officeTime,summarize} from '../static/box-queue.js';
import {boxAgenda} from '../static/office-agenda.js';
import * as operations from '../static/operational-actions.js';
import * as physical from '../static/physical-actions.js';

const base=()=>({role:'gestor',grants:['edit'],pages:['actions'],database_id:'base-A',reform_queue:{},
 config:{resources:{boxes:[{id:'M',kind:'Principal',classes:['Reboque'],name:'Mecânica',capacity:1},{id:'N',kind:'Principal',classes:['Reboque'],name:'Reboques',capacity:1},{id:'X',kind:'Pintura',classes:[],name:'Pintura',capacity:1}]},equipment:[{fleet:'1989',class:'Reboque',equipment:'Reboque da oficina'}]},
 tasks:[{id:'1989|0',fleet:'1989',stage:'0',activity:'Preparação',resource:'',class:'Reboque'},
  {id:'1989|1',fleet:'1989',stage:'1',activity:'Mecânica <segura>',resource:'Principal',class:'Reboque',deps:['1989|0']},
  {id:'1989|2',fleet:'1989',stage:'2',activity:'Revisão',resource:'Principal',class:'Reboque'}],
 actual:{'1989|1':{status:'Não iniciada',block:'Aguardando peça'},'1989|2':{status:'Em andamento',paused:true}},
 positions:{},box_positions:{},box_pressure:{},box_queue:{},routine_orders:[],
 baseline:{plan:{rows:[{id:'1989|1',box:'M',start:'2027-03-12T07:30'}]}},
 operational_agenda:{enabled:true,entries:{},withdrawn:{}}});
let data=base();
assert.deepEqual(queueTasks(data,'1989').map(task=>task.id),['1989|2','1989|1']);
assert.deepEqual(reformQueueOptions(data,'1989'),[['queue_enqueue','Colocar na fila']]);
assert.match(reformQueueButtons(data,'1989'),/data-action="reform-queue".*Colocar na fila/);
assert.equal(reformQueueOptions({...data,role:'tv'},'1989').length,0);
assert.equal(reformQueueOptions({...data,device_readonly:true},'1989').length,0);
assert.equal(reformQueueOptions({...data,grants:[]},'1989').length,0);
assert.equal(reformQueueOptions({...data,pages:['costs']},'1989').length,0);
assert.equal(reformQueueOptions(data,'OUTSIDE').length,0);
assert.equal(reformQueueOptions({...data,positions:{1989:{box:'M'}}},'1989').length,0);
assert.equal(reformQueueOptions({...data,box_positions:{1989:{box:'M',inferred:true}}},'1989').length,0);
const model=queueFormModel(data,{fleet:'1989',activity:'1989|1',box:'N'});
assert.equal(model.activity,'1989|1','A blocked stage may be explicitly queued');
assert.equal(model.box,'N','The forecast box does not own the queue destination');
const markup=queueFormHtml(data,model);
assert.match(markup,/Mecânica &lt;segura&gt;/);
assert.match(markup,/Observação.*opcional/);
assert.doesNotMatch(markup,/name="(os|people|start|date|confirmed_entry)"/);
assert.match(markup,/não ocupa vaga.*não aloca executantes.*não cria reserva/);

let calls=[],ids=0,fail=true;
const submit=queueSubmitter(data,{fleet:'1989',activity:'1989|1',box:'N'},
 {requestId:()=>`queue-${++ids}`,api:async(path,payload)=>{calls.push({path,payload:{...payload}});if(fail){fail=false;throw new Error('Resposta de rede incerta');}return {ok:true,queue:{status:'waiting'}};}});
const values={queue_activity:'1989|1',queue_box:'N',queue_reason:''};
await assert.rejects(()=>submit(values),/rede/);await submit(values);
assert.equal(calls[0].path,'reform-queue');assert.deepEqual(calls[0].payload,calls[1].payload,'Retry retains its receipt ID and captured version');
assert.deepEqual(calls[1].payload,{action:'enqueue',fleet:'1989',activity:'1989|1',box:'N',reason:'',version:0,database_id:'base-A',confirmed:true,request_id:'queue-1'});
await submit({...values,queue_box:'M'});assert.equal(calls.at(-1).payload.request_id,'queue-2','Editing the form creates a different command');
await assert.rejects(()=>submit({...values,queue_box:'X'}),/compatível/);
await assert.rejects(()=>submit({...values,queue_activity:'OUTSIDE|1'}),/etapa/);
await assert.rejects(()=>submit({...values,queue_reason:'x'.repeat(501)}),/500/);
assert.ok(calls.every(call=>!('revision' in call.payload)&&!('confirmed_entry' in call.payload)&&!('start' in call.payload)));

data=base();data.reform_queue['1989']={version:4,status:'waiting',active:true,activity:'1989|1',box:'N',queued_at:'2026-12-02T08:00:00-03:00',reason:'Peça',source:'operator'};
assert.equal(queueRecord(data,'1989').box,'N');
assert.match(queueFormHtml(data,queueFormModel(data,{fleet:'1989',action:'queue_change'})),/rows="2">Peça<\/textarea>/,'Editing preserves the existing observation by default');
assert.deepEqual(reformQueueOptions(data,'1989').map(option=>option[0]),['queue_change','queue_remove']);
assert.equal(queueFormModel(data,{fleet:'1989',activity:'1989|2',action:'queue_change'}).activity,'1989|1','Editing an existing wait opens its own stage, not another stage in the caller');
const captured=[];
const staleSubmit=queueSubmitter(data,{fleet:'1989',action:'queue_remove'},
 {requestId:()=> 'remove-request',api:async(path,payload)=>{captured.push(payload);throw Object.assign(new Error('Fila alterada'),{status:409});}});
data.reform_queue['1989'].version=9;
await assert.rejects(()=>staleSubmit({queue_reason:''}),/Fila alterada/);
assert.equal(captured[0].version,4,'An update while the dialog is open never silently adopts a new version');
assert.equal(captured[0].action,'remove');assert.equal(captured[0].box,'N');
assert.equal(data.reform_queue['1989'].status,'waiting','A failed command does not optimistically remove the queue record');
data.reform_queue['1989'].status='suspended';
assert.match(queueFormHtml(data,queueFormModel(data,{fleet:'1989',action:'queue_change'})),/atendimento continua suspenso/);
assert.ok(reformQueueOptions(data,'1989').some(([kind])=>kind==='queue_remove'));

data=base();
data.box_queue={M:[{fleet:'1989',planned_id:'1989|1',planned_start:'2099-01-01T08:00',late:false,early:false,ready:true}]};
assert.equal(queueRecord(data,'1989'),null,'A future reservation is not an active queue record');
assert.equal(reformQueueOptions(data,'1989')[0][0],'queue_enqueue');
const legacy={fleet:'1989',planned_id:'1989|1',planned_start:'2026-12-02T07:30',queue_source:'reservation',can_enter:false};
data.box_pressure={M:{capacity:1,occupants:[],waiting:[legacy]}};
assert.equal(queueRecord(data,'1989').projected,true);
let removed;
await queueSubmitter(data,{fleet:'1989',action:'queue_remove'},{api:async(path,payload)=>{removed=payload;}})({});
assert.equal(removed.version,0);assert.equal(removed.box,'M','Removing a legacy suggestion creates a version-zero suppression command');
data.reform_queue['1989']={version:1,status:'removed'};
assert.equal(queueRecord(data,'1989'),null,'A tombstone wins over stale fallback projection');
assert.equal(reformQueueOptions(data,'1989')[0][0],'queue_enqueue');

// Execute the production confirmation callback; rendering and cancelling do not write.
let dialogSpec,writes=0,saved=0;
openReformQueueDialog(base(),{fleet:'1989',activity:'1989|1',box:'N'},
 {modal:(...args)=>{dialogSpec=args;},api:async()=>{writes++;return {ok:true};},onSaved:async()=>{saved++;}});
assert.equal(writes,0);assert.equal(dialogSpec[0],'Registrar espera');assert.equal(dialogSpec[2],'Registrar espera');
assert.match(dialogSpec[1],/A vaga e a equipe são verificadas na entrada/);
await dialogSpec[3](values);assert.equal(writes,1);assert.equal(saved,1);

// The global register action excludes active waits, requires a destination,
// and keeps each draft isolated when the operator switches fleets.
const pickerData=base();
pickerData.tasks.push({...pickerData.tasks[1],id:'1990|1',fleet:'1990'},
 {...pickerData.tasks[1],id:'2001|1',fleet:'2001'},
 {...pickerData.tasks[1],id:'2001|2',fleet:'2001',resource:'Pintura'});
pickerData.reform_queue={
 '1989':{version:1,status:'suspended',activity:'1989|1',box:'M',reason:'Observação exclusiva da frota A'}};
pickerData.box_pressure={N:{waiting:[{...legacy,fleet:'1990',planned_id:'1990|1'}]}};
const node=value=>({value,innerHTML:'',textContent:'',focus(){}});
const pickerNodes={
 '[name="queue_fleet"]':node(''),'[name="queue_activity"]':node(''),
 '[name="queue_box"]':node(''),'[name="queue_reason"]':node(''),
 '.queue-target':node(''),'.queue-consequence':node(''),'#dialog-title':node('')};
const lookup=selector=>pickerNodes[selector]||null;
pickerNodes['.queue-inputs']={querySelector:lookup,hidden:true,disabled:true};
let pickerSpec,pickerCommand;
openReformQueueDialog(pickerData,{},
 {modal:(...args)=>{pickerSpec=args;},root:()=>({querySelector:lookup}),
 api:async(path,payload)=>{pickerCommand=payload;return {ok:true};}});
assert.match(pickerSpec[1],/value="" selected>Selecione a frota/);
assert.doesNotMatch(pickerSpec[1],/value="1989"/);
await assert.rejects(()=>pickerSpec[3]({queue_fleet:''}),/Selecione a frota/);
const picker=pickerNodes['[name="queue_fleet"]'],destination=pickerNodes['[name="queue_box"]'];
const stageSelect=pickerNodes['[name="queue_activity"]'],observation=pickerNodes['[name="queue_reason"]'];
picker.value='1990';picker.onchange();
assert.match(pickerNodes['.queue-consequence'].textContent,/por previsão/);
assert.equal(destination.value,'','A projected destination needs an explicit choice in the global form');
await assert.rejects(()=>pickerSpec[3]({queue_fleet:'1990',queue_activity:'1990|1',queue_box:''}),/box compatível/);
observation.value='Meu rascunho';destination.value='N';
picker.value='2001';picker.onchange();
assert.equal(observation.value,'','Observations remain isolated by fleet');
destination.value='M';stageSelect.value='2001|2';stageSelect.onchange();
assert.equal(destination.value,'','Incompatible stage changes require selecting another box');
assert.match(destination.innerHTML,/value="X"/);
picker.value='1990';picker.onchange();
assert.equal(observation.value,'Meu rascunho');
assert.equal(destination.value,'N');
pickerData.reform_queue['1990']={version:3,status:'waiting',activity:'1990|1',box:'N'};
await pickerSpec[3]({queue_fleet:'1990',queue_activity:'1990|1',queue_box:'N',queue_reason:observation.value});
assert.equal(pickerCommand.fleet,'1990');assert.equal(pickerCommand.reason,'Meu rascunho');
assert.equal(pickerCommand.version,0,'Changing the fleet never refreshes captured concurrency versions');

const beforeConflict=base(),afterConflict=base();
beforeConflict.reform_queue['1989']={version:4,status:'waiting',activity:'1989|1',box:'N',reason:'Observação anterior'};
afterConflict.reform_queue['1989']={...beforeConflict.reform_queue['1989'],version:5,box:'M',reason:'Observação mais recente'};
const reviewButton=node(''),reviewPanel={hidden:true,querySelector:selector=>selector==='h3'?node(''):reviewButton};
const conflictNodes={...pickerNodes,'[name="queue_fleet"]':null,'.queue-conflict':reviewPanel};
const reviewForm={querySelector:selector=>conflictNodes[selector]||null,closest:()=>({open:true})};
let reviewSpec, reviewIds=0;
const reviewCommands=[];
openReformQueueDialog(beforeConflict,{fleet:'1989',action:'queue_change'},{
 modal:(...args)=>{reviewSpec=args;},root:()=>reviewForm,loadCurrent:async()=>afterConflict,
 requestId:()=>`review-${++reviewIds}`,api:async(path,payload)=>{
  reviewCommands.push(payload);
  if(reviewCommands.length===1)throw Object.assign(new Error('Fila alterada'),{status:409});
  return {ok:true};
 }});
const draft={...values,queue_reason:'Rascunho após revisão'};
await reviewSpec[3](draft);
assert.equal(reviewPanel.hidden,false);
assert.match(reviewPanel.innerHTML,/Rascunho após revisão/);
assert.match(reviewPanel.innerHTML,/Observação mais recente/);
assert.equal(reviewCommands[0].version,4);
reviewButton.onclick();
assert.equal(reviewCommands.length,1,'Review never sends a write automatically');
assert.match(reviewSpec[1],/Rascunho após revisão/);
await reviewSpec[3](draft);
assert.equal(reviewCommands[1].version,5);
assert.notEqual(reviewCommands[1].request_id,reviewCommands[0].request_id);

const now=officeTime('2026-12-02T10:00');
const explicit={...legacy,queued_at:'2026-12-02T08:00:00-03:00',queue_explicit:true,queue_source:'physical_return',queue_state:'blocked',queue_reason:'Aguardando material',entry_reason:'Impedimento ativo',planned_start:'2027-03-12T07:30',released_at:'2026-01-01T08:00'};
const waited=waitingFleet(explicit,now);
assert.equal(waited.minutes,120,'The persisted queue clock wins over reference and predecessor dates');
assert.equal(waited.estimated,false);assert.equal(queueSourceText(explicit),'Retorno após saída');
assert.equal(queueStateText(explicit),'Aguardando liberação');
assert.equal(waitingFleet({...explicit,queued_at:null},now).minutes,0,'Missing explicit timestamp never borrows the baseline');
assert.equal(waitingFleet(legacy,now).estimated,true);
assert.match(queueDetailsHtml(base(),explicit),/Retorno após saída.*solicitação em/);
assert.match(queueDetailsHtml(base(),explicit),/Aguardando material/);
assert.match(queueSourceText(legacy),/estimada/);
assert.match(queueSourceText({queue_source:'legacy_return'}),/início da espera não registrado/);
assert.match(queueSourceText({queue_source:'legacy_return',released_at:'2026-12-02T07:30'}),/estimada/);
assert.equal(queueWaitText({queue_source:'legacy_return',planned_start:'2099-01-01T07:30',minutes:0}),'—','A future baseline is never the beginning of an old physical return');
assert.equal(queueWaitText({...waited,minutes:120}),'2 h');

// Execute the real box flow projection and lane renderer with a blocked explicit
// wait also present in box_queue. It must appear once in desktop and TV inputs.
const source=readFileSync(new URL('../static/app.js',import.meta.url),'utf8');
const part=(a,b)=>source.slice(source.indexOf(a),source.indexOf(b,source.indexOf(a)));
data=base();data.reform_queue['1989']={status:'waiting',version:1,activity:'1989|1',box:'N',queued_at:explicit.queued_at};
explicit.planned_start=null;
const second={...explicit,fleet:'1988',planned_id:'1988|1',queued_at:'2026-12-02T09:00:00-03:00'};
data.box_pressure={N:{capacity:1,occupants:[],waiting:[explicit,second]}};
data.box_queue={N:[{...explicit,ready:false},{...second,ready:false}]};
data.box_admission={N:{free:1,used:0,manual_free:1,automatic:[],operational:[explicit,second]}};
const ctx=vm.createContext({data,queueSince,queueBoxes:()=>summarize(data.box_pressure,undefined,now),waitingFleet,
 compareFleets:(a,b)=>a.localeCompare(b),tvMode:true,flowWaiting:entry=>`<li>${entry.fleet} · ${entry.entry_reason}</li>`,fmt:String,btn:()=>'',esc:String,queueWaiting:entry=>entry.entry_reason,queueEditButton:()=>''});
vm.runInContext(part('function boxFlowData(','function flowRelease(')+part('function flowQueueCell(','// Um cartão por box'),ctx);
const [flow]=ctx.boxFlowData({equipment:new Map(),boxes:[{id:'N',capacity:1,actual:[]}]},true);
assert.equal(flow.waiting.length,2);assert.equal(flow.blocked.length,0);
assert.equal(flow.waiting[0].queue_state,'blocked');
const lanes=ctx.flowQueueCell(flow);
assert.equal(lanes.ready,'');assert.match(lanes.waiting,/Aguardando liberação/);assert.doesNotMatch(lanes.waiting,/Aguardando vaga ou equipe/);
assert.equal((lanes.waiting.match(/1989/g)||[]).length,1);
const agenda=boxAgenda(data,'2026-12-02T10:00').find(box=>box.id==='N');
assert.deepEqual(agenda.queue,['1989','1988']);assert.equal(agenda.queueDetails[0].hours,2);
assert.equal(agenda.queueDetails[0].blocked,true);
const [orphan]=ctx.boxFlowData({equipment:new Map(),boxes:[]},true);
assert.equal(orphan.box.id,'N');assert.equal(orphan.box.missing,true);assert.equal(orphan.box.capacity,null);
assert.equal(orphan.waiting.length,2,'Demand for an unavailable destination remains visible instead of disappearing from KPIs');
const [inactive]=ctx.boxFlowData({equipment:new Map(),boxes:[{id:'N',capacity:0,actual:[]}]});
assert.equal(inactive.waiting.length,2,'Inactive boxes with waits remain in the operational flow');
assert.ok(source.includes("'reform_queue'"),'State normalization includes the persisted queue map');
assert.ok(source.includes("'reform-queue':()=>manageReformQueue"),'The shared action is wired to production dispatch');

// The actual maintenance entry point exposes the same command with no plan grant
// and dispatches the selected stage to the queue form without starting it.
data=base();const stage={...data.tasks[1],status:'Não iniciada',pct:0,version:0};
let maintenanceOptions,queuedArgs;
const maintenance=vm.createContext({...operations,...physical,data,reformQueueOptions,tvMode:false,
 scopeRows:()=>[stage],note:()=>{},stageForConsultation:()=>false,stageQuickOptions:()=>[],
 can:grant=>grant==='edit',canView:page=>page==='actions',activityExecutors:()=>({}),stageEntryHold:()=> 'Predecessora pendente',inExecution:()=>false,done:()=>false,fmt:String,standardName:String,
 activityTitle:row=>row.activity,missingEquipmentName:'Equipamento',
 askMaintenance:async(info,options)=>{maintenanceOptions=options;return 'queue_enqueue';},
 manageReformQueue:(...args)=>{queuedArgs=args;}});
vm.runInContext(part('async function openMaintenance(','function openActual('),maintenance);
await maintenance.openMaintenance(stage.id);
assert.ok(maintenanceOptions.some(([kind])=>kind==='queue_enqueue'));
assert.deepEqual(queuedArgs,['1989','1989|1','','queue_enqueue']);
console.log('Reform queue UI: scoped commands, explicit confirmation, stable retries, stale-version protection, compatible targets, real wait clock, blocked demand and deduplication: OK');
