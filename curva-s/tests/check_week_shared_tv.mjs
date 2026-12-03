import assert from 'node:assert/strict';
import {weeklyDisplayPages,suspendedPanel} from '../static/routine-ui.js';
const today='2026-12-01',start=today+'T07:30',end=today+'T09:30';
const data={today,grants:['plan','edit'],tasks:[],config:{equipment:[],calendar:{weekdays:[0,1,2,3,4],holidays:[],shifts:[['07:30','11:30']]},resources:{teams:[{id:'T',name:'Mecânica',capacity:5,skills:['Mecânica']}],people:Array.from({length:5},(_,i)=>({id:'P'+i,team:'T',name:'Mecânico '+i})),boxes:[],absences:[]}},routine_orders:[{id:'O',fleet:'210',type:'Corretiva',stages:[{name:'Bomba',status:'Programada',start,end,people:['P0'],box:'B'}]}]};
for(const [mode,expected] of [['week_day','agenda-shift-task'],['week_person','operational-week-grid'],['week_team','team-heatmap'],['schedule','weekly-group-grid']]){
 const frames=weeklyDisplayPages(mode,data);
 assert.ok(frames.join('').includes(expected),mode);
 assert.ok(frames.every(f=>f.includes(' inert>')));
 if(mode==='week_person')assert.equal(frames.length,2);
}
assert.match(suspendedPanel(data,true),/Nenhuma etapa/);
Object.assign(data.routine_orders[0].stages[0],{status:'Em andamento',paused:true,removed_from_box:true,impediment:'Falta de peça',pct:30});
assert.match(suspendedPanel(data,true),/Fora do box.*Falta de peça/s);
