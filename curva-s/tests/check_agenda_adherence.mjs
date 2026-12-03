import assert from 'node:assert/strict';
import {adherenceRows,summarizeAdherence,adherencePanel,weeklyReference} from '../static/agenda-adherence.js';
const config={resources:{teams:[{id:'T',name:'Mecânica de máquinas'}]},team_owners:{T:{owner:'Responsável'}}};
const base={type:'Reforma',sector:'Mecânica',group:'Máquinas',teams:['T'],created:'2026-11-27T08:00',start:'2026-11-30T07:30',end:'2026-11-30T11:30',fleet:'A',name:'Reparo',changes:1};
const items=[{...base,id:'A|0',actual_end:'2026-12-02T08:00',latest_end:'2026-12-02T08:00'}, {...base,id:'B|0',fleet:'B',actual_end:'2026-11-30T10:30'}, {...base,id:'C|0',fleet:'C',cancelled:true}, {...base,id:'D|0',fleet:'D',created:'2026-12-02T07:00',end:'2026-12-04T11:30'}];
const rows=adherenceRows(items,'2026-11-30','2026-12-02T12:00');
assert.equal(rows.length,4);assert.equal(rows.filter(r=>r.due).length,3);assert.equal(rows.filter(r=>r.met).length,1);assert.equal(rows.filter(r=>r.extra).length,1);
const grouped=summarizeAdherence(rows,'teams',config);assert.equal(grouped[0].met,1);assert.equal(grouped[0].owner,'Responsável');assert.equal(grouped[0].cancelled,1);
assert.match(adherencePanel({config,agenda_commitments:items},'2026-11-30','teams','Todas','2026-12-02T12:00'),/33%/);
console.log('Aderência: referência original, cancelamentos, extras, filtro por vencimento e responsáveis aprovados.');

const cal={weekdays:[0,1,2,3,4],holidays:['2026-11-30'],shifts:[['07:30','11:30'],['12:30','16:30']]};
assert.equal(weeklyReference('2026-11-30',cal),'2026-12-01T07:30');
const weighted=adherenceRows([{...base,created:'2026-12-01T07:00',end:'2026-12-01T11:30',actual_end:'2026-12-01T11:00',hh:8,team_hh:{T:8}},{...base,created:'2026-12-01T07:30',end:'2026-12-01T11:30',hh:4,team_hh:{T:4}},{...base,created:'2026-12-01T07:31',end:'2026-12-01T11:30',hh:10,team_hh:{T:10}}],'2026-11-30','2026-12-02T12:00','Todas',cal);
const g=summarizeAdherence(weighted,'teams',config)[0];assert.equal(g.due,2);assert.equal(g.extra,1);assert.equal(g.hhDue,12);assert.equal(g.hhMet,8);
