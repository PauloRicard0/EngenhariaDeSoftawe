import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import * as operations from '../static/operational-actions.js';
import * as physical from '../static/physical-actions.js';
import {runReformLifecycle} from '../static/reform-commands.js';
import {stageReady,stageDescendants} from '../static/routine-dependencies.js';

const source=readFileSync(new URL('../static/app.js',import.meta.url),'utf8');
const part=(a,b)=>source.slice(source.indexOf(a),source.indexOf(b,source.indexOf(a)));
const base={role:'gestor',grants:['edit'],pages:['actions'],database_id:'db',revision:8,
 config:{resources:{boxes:[{id:'B',kind:'Principal',classes:['A']},{id:'C',kind:'Principal',classes:['A']},{id:'D',kind:'Apoio',classes:[]}]}},
 tasks:[{id:'F|1',fleet:'F',resource:'Principal',class:'A'}],positions:{F:{id:3,box:'B'}},actual:{},routine_orders:[],
 operational_agenda:{enabled:true,entries:{F:{pinned:true,rows:[{id:'F|1',box:'C',start:'2099-01-01T08:00'}]}}},box_admission:{}};
const row={...base.tasks[0],box:'C'};
assert.equal(operations.operationAllowed(base,'edit'),true);
assert.equal(operations.operationAllowed(base,'reprogram'),false);
for(const grant of Object.keys(operations.DELEGATED_RIGHTS)){
 assert.equal(operations.operationAllowed(base,grant),false);
 assert.equal(operations.operationAllowed({...base,grants:['edit',grant]},grant),true);
 assert.equal(operations.operationAllowed({...base,grants:[grant]},grant),false);
 assert.equal(operations.operationAllowed({...base,grants:['edit',grant],device_readonly:true},grant),false);
}
assert.equal(operations.operationAllowed({...base,pages:['costs']},'edit'),false);
assert.equal(operations.operationAllowed({...base,role:'tv'},'edit'),false);
assert.equal(physical.withdrawalState(base,'F').enabled,true,'Frotas-only operator can confirm an actual exit');
assert.equal(operations.reformExecutionBox(base,row),'B','Compatible confirmed position wins over a future booking in another bay');
assert.equal(operations.reformExecutionBox({...base,tasks:[{...base.tasks[0],required_box:'C'}]},row),'C','Technical required bay remains authoritative');
assert.equal(operations.reformExecutionBox({...base,positions:{},actual:{'F|1':{execution_box:'B'}}},row),'B','A compatible last real bay wins over the forecast');
assert.equal(operations.reformExecutionBox({...base,positions:{F:{box:'D'}}},row),'C','Incompatible physical position is never accepted by the UI helper');
assert.deepEqual(operations.reformCompatibleBoxes(base,row).map(box=>box.id),['B','C']);
const staleForecast={...base,positions:{},config:{resources:{boxes:[base.config.resources.boxes[0]]}}};
assert.equal(operations.reformExecutionBox(staleForecast,row),'','A removed forecast cannot preselect a physical destination');
assert.deepEqual(operations.reformCompatibleBoxes(staleForecast,row).map(box=>box.id),['B']);
const technicallyAssigned={...staleForecast,tasks:[{...base.tasks[0],required_box:'C'}]};
assert.equal(operations.reformExecutionBox(technicallyAssigned,row),'C','A technical assignment cannot fall back to another box');
assert.deepEqual(operations.reformCompatibleBoxes(technicallyAssigned,row),[]);
const validToday={...base,today:'2026-12-02',positions:{},config:{resources:{boxes:[
 {...base.config.resources.boxes[0],start:'2026-12-02',end:'2026-12-02'},
 {...base.config.resources.boxes[1],periods:[{end:'2026-12-01'},{start:'2026-12-03'}]},
]}}};
assert.deepEqual(operations.reformCompatibleBoxes(validToday,row).map(box=>box.id),['B']);
assert.deepEqual(operations.reformCompatibleBoxes({...validToday,today:''},row).map(box=>box.id),['B','C']);
assert.equal(operations.reformExecutionBox(validToday,row),'','An inactive forecast cannot be chosen for a new arrival');
assert.equal(operations.reformExecutionBox({...validToday,positions:{F:{box:'C'}}},row),'C','The confirmed position is preserved during a calendar gap');
assert.equal(operations.reformExecutionBox({...base,tasks:[{...base.tasks[0],resource:''}]},row),'','The current activity may no longer require a box');
const delegated={...base,grants:['edit','attendance_manage']};
assert.deepEqual(operations.reformLifecycleOptions(delegated,'F').map(([key])=>key),['suspend_attendance','withdraw_reservation']);
const suspended={...base,operational_agenda:{entries:{},withdrawn:{F:{kind:'suspended',full:true,reason:'Material'}}}};
assert.equal(operations.reformAdmissionState(suspended,row).suspended,true);
assert.deepEqual(operations.reformLifecycleOptions(suspended,'F'),[['reactivate','Reativar atendimento']]);
assert.equal(operations.reformAdmissionState({...base,positions:{},box_admission:{C:{operational:[{planned_id:'F|1',can_enter:true,schedule_advisory:'Reserva futura'}]}}},row).reason,'');
const crew={...base,positions:{},box_admission:{C:{operational:[{planned_id:'F|1',can_enter:false,entry_reason:'Executante ocupado',entry_code:'CREW_BUSY',team_repairable:true}]}}};
assert.equal(operations.reformAdmissionState(crew,row).reviewCrew,true);

let calls=[],confirmed=false;
const deps={api:async(path,payload)=>{calls.push({path,payload});return {ok:true};},confirm:async()=>confirmed,text:async()=> 'Material disponível na próxima semana',suspend:async()=>({reason:'Material',remove_box:false})};
await runReformLifecycle(suspended,'F','reactivate',deps);assert.equal(calls.length,0,'Cancellation has no writes');
confirmed=true;await runReformLifecycle(suspended,'F','reactivate',deps);
assert.deepEqual(calls.at(-1),{path:'routine',payload:{fleet:'F',database_id:'db',revision:8,action:'agenda_reactivate',confirmed:true}});
await runReformLifecycle(delegated,'F','suspend_attendance',deps);
assert.equal(calls.at(-1).payload.action,'agenda_suspend');assert.equal(calls.at(-1).payload.previous_id,3);
assert.equal(calls.at(-1).payload.remove_box,false);assert.equal(calls.at(-1).payload.confirmed_exit,undefined);
await runReformLifecycle(delegated,'F','withdraw_reservation',{...deps,activity:'F|1'});
assert.equal(calls.at(-1).payload.action,'agenda_withdraw');assert.equal(calls.at(-1).payload.activity,'F|1');
assert.equal(calls.at(-1).payload.confirm_pinned,true);assert.equal(calls.at(-1).payload.confirmed_exit,undefined);
await assert.rejects(()=>runReformLifecycle(base,'F','withdraw_reservation',deps),/autorização/);
assert.ok(calls.every(call=>!('date' in call.payload)&&!('start' in call.payload)),'None of these operational commands silently reprograms dates');

// Execute the production routine dialog dispatch with a Frotas-only operational user.
let actionOptions,reopened;
const routine={id:'R',fleet:'F',type:'Preventiva',version:5,os:'OS 12',stages:[{name:'Inspeção',status:'Encerrada',pct:100,people:[],actual_end:'2026-12-01T09:00'}]};
const ctx=vm.createContext({...physical,...operations,stageReady,stageDescendants,
 data:{...base,routine_orders:[routine],config:{resources:{...base.config.resources,people:[]}}},
 can:grant=>grant==='edit',canView:page=>page==='actions',fmt:String,standardName:String,equipmentName:()=> 'Equipamento',missingEquipmentName:'Equipamento',
 askExecution:async info=>{actionOptions=info.actions;return {action:'reopen'};},dialogText:async()=> 'Encerramento registrado por engano',
 api:async(path,payload)=>{reopened={path,payload};},load:async()=>{},note:()=>{}});
vm.runInContext(part('async function openMaintenance(','function openActual('),ctx);
await ctx.openMaintenance('R',0);
assert.ok(actionOptions.some(option=>Array.isArray(option)&&option[0]==='reopen'));
assert.equal(reopened.payload.action,'reopen');assert.equal(reopened.payload.version,5);
assert.equal(reopened.payload.reason,'Encerramento registrado por engano');
console.log('Operational rights and commands: scoped exit, explicit suspension/reactivation/withdrawal, real bay priority, crew repair, routine reopen without planning: OK');
