import assert from 'node:assert/strict';
import {agendaGroups,peakOccupancy,timeline} from '../static/agenda-timeline.js';
import {weeklyAdherence} from '../static/routine-ui.js';
const day='2026-11-30',stage={fleet:'A',type:'Reforma',name:'Reparo',day,box:'M',people:['P'],start:day+'T07:30',end:day+'T11:30',windows:[{start:day+'T07:30',end:day+'T11:30'}]};
const data={grants:['plan'],config:{calendar:{shifts:[['07:30','11:30'],['12:30','16:30']]},equipment:[{fleet:'A',equipment:'Trator'}],resources:{boxes:[{id:'M',capacity:2}],people:[{id:'P',name:'Técnico',team:'T'}]}},routine_orders:[],actual:{'a':{status:'Encerrada',actual_end:day+'T11:30'}}};
for(const mode of ['fleet','box','people']){assert.equal(agendaGroups([stage],data,mode).length,1);assert.match(timeline([stage],data,[day],mode),/agenda-bar reforma/);}
assert.equal(peakOccupancy([stage,{...stage},{...stage,fleet:'B',start:day+'T11:30',end:day+'T13:30'}],day),1);
assert.equal(peakOccupancy([stage,{...stage,fleet:'B',start:day+'T10:30',end:day+'T13:30'}],day),2);
assert.deepEqual(weeklyAdherence({items:[{id:'a',type:'Reforma',end:day+'T11:30'},{id:'unknown:0',type:'Corretiva',end:day+'T11:30'}]},data,day),{due:2,done:1,unknown:1});
console.log('Agenda: agrupamento, pico sem duplicação e conferência semanal aprovados');
const {agendaCSV}=await import('../static/routine-ui.js');
const csv=agendaCSV([{...stage,name:'=HYPERLINK("x")',status:'Programada'}],data);
assert.match(csv,/"'\=HYPERLINK\(""x""\)"/);assert.match(csv,/"4,00";"4,00"/);assert.match(csv,/Data.*Frota.*Executantes/);
console.log('CSV: proteção de fórmulas e cálculo de horas aprovados');
