// Exercise the actual command selector and its dispatch from an opened stage.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as physical from '../static/physical-actions.js';
import * as operations from '../static/operational-actions.js';
import vm from 'node:vm';
const source=readFileSync(new URL('../static/app.js',import.meta.url),'utf8');
const part=(a,b)=>source.slice(source.indexOf(a),source.indexOf(b,source.indexOf(a)));
const row={id:'1991|3',fleet:'1991',equipment:'Reboque Rodolinea',os:'221427',status:'Em andamento',pct:10,version:3};
let summary;
let grants=new Set(['edit']), choice, options, received;
const ctx={...physical,...operations,data:{operation_blockers:{},positions:{},config:{operational_policy:{}},box_admission:{}},
 can:key=>grants.has(key),canView:()=>true,scopeRows:()=>[row],done:r=>r.status==='Encerrada',
 inExecution:r=>r.status==='Em andamento'&&!r.paused,activitySaves:new Set(),states:['Não iniciada','Em andamento','Encerrada'],
 approvedStart:()=>null,realInFuture:()=>false,activityExecutors:()=>({names:'Técnico'}),
 actionDependency:()=>({reason:"Aguarda a conclusão da predecessora"}),activityTitle:()=>row.id,fmt:String,standardName:s=>s,stageWrites:{start:{},finish:{},pause:{},resume:{}},
 esc:String,btn:(label,action,glyph,style,attrs)=>`<button data-action="${action}" class="${style}" ${attrs}>${label}</button>`,
 askMaintenance:async(info,opts)=>{summary=info;options=opts.map(o=>o[0]);return choice;},
 runStageQuick:(r,k)=>{received=[r.id,k];},openStageProgress:(id,operational)=>{received=[id,'progress',operational];}};
vm.createContext(ctx);
vm.runInContext(part('function canEnterStage(','function stageCard(')+part('async function openMaintenance(','function openActual('),ctx);
const quick=()=>ctx.stageQuickControls(row,null);
assert.match(quick(),/data-action="stage-progress" class="primary"[^>]*>Apontar avanço/);
assert.match(quick(),/data-kind="pause"/);assert.match(quick(),/data-kind="finish"/);
ctx.activitySaves.add(row.id);assert.equal(quick(),'');ctx.activitySaves.clear();
row.queued=true;assert.equal(quick(),'');row.queued=false;
for (const command of ['progress','finish','pause']){
 choice=command;
 await ctx.openMaintenance(row.id);
 assert.deepEqual(Array.from(options),['progress','pause','finish','edit','details','agenda']);
 assert.deepEqual(received,command==='progress'?[row.id,command,true]:[row.id,command]);
}
row.paused=true;choice='resume';await ctx.openMaintenance(row.id);
assert.match(quick(),/data-kind="resume"/);assert.doesNotMatch(quick(),/stage-progress|data-kind="pause"/);
assert.deepEqual(Array.from(options),['resume','edit','details','agenda']);
assert.deepEqual(received,[row.id,'resume']);
row.paused=false;row.status='Não iniciada';row.box='REBOQUES';row.resource='Principal';
ctx.data.config.operational_policy.combined_entry=true;
ctx.data.config.resources={boxes:[{id:'REBOQUES',kind:'Principal'}]};
ctx.data.box_admission.REBOQUES={operational:[{planned_id:row.id,can_enter:true}]};
assert.equal(ctx.stageQuickOptions(row,null)[0][1],'Entrar e iniciar');
ctx.data.operation_blockers[row.id]={reason:'predecessora'};choice=null;await ctx.openMaintenance(row.id);
assert.ok(!options.includes('start'));
grants.clear();await ctx.openMaintenance(row.id);
assert.equal(quick(),'');
assert.deepEqual(Array.from(options),['details','agenda']);

grants.add('edit');choice=null;
delete ctx.data.operation_blockers[row.id];
const denied={planned_id:row.id,can_enter:false,entry_reason:'Fora do expediente da oficina'};
ctx.data.box_admission.REBOQUES={operational:[denied]};
await ctx.openMaintenance(row.id);
assert.ok(!options.includes('start'));assert.equal(summary.reason,denied.entry_reason);
ctx.data.box_admission={};ctx.data.box_pressure={REBOQUES:{waiting:[denied]}};
await ctx.openMaintenance(row.id);
assert.ok(!options.includes('start'));assert.equal(summary.reason,denied.entry_reason);
ctx.data.positions[row.fleet]={box:'REBOQUES'};
await ctx.openMaintenance(row.id);
assert.ok(options.includes('start'));assert.equal(summary.reason,'');

// A future reservation is a forecast; it never hides a technically valid start.
ctx.data.positions={};ctx.data.box_admission.REBOQUES={operational:[{planned_id:row.id,can_enter:true,schedule_advisory:'Reserva futura'}]};ctx.data.box_pressure={};
row.start='2099-01-01T08:00';ctx.realInFuture=()=>true;
assert.equal(ctx.stageForConsultation(row),false);assert.equal(ctx.stageQuickOptions(row,null)[0][0],'start');
// Crew conflicts offer an editor instead of forcing general exception approval.
ctx.data.box_admission.REBOQUES.operational[0]={...denied,entry_code:'CREW_BUSY',team_repairable:true};
assert.equal(ctx.stageQuickOptions(row,null)[0][0],'review_start');assert.match(ctx.stageQuickOptions(row,null)[0][1],/Revisar equipe/);
console.log('Stage entry points: operational commands, future forecasts, hard blockers and crew repair: OK');
