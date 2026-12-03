import assert from 'node:assert/strict';
import {compareOptions, admissionDetail, handover} from '../static/operational-decisions.js';

const resources={people:[{id:'P',name:'Mecânico'}],boxes:[{id:'B',name:'Box 1'}]};
const row={id:'E',box:'B',people:['P'],start:'2026-11-25T07:30'};
const entry={rows:[row],start:row.start,end:'2026-11-25T11:30'};
const data={config:{resources},operational_agenda:{entries:{A:entry}}};
const comparison=compareOptions([{entry,criteria:['Menor prazo']}],'2026-11-25T13:30',resources);
for(const text of ['2 h corridas antes','Mecânico','Box 1','choose-alternative'])assert.ok(comparison.includes(text));
const live=[{fleet:'B',services:[{name:'Corretiva',people:['P']}]}];
assert.match(admissionDetail(data,'A','E',live),/Mecânico · B · Corretiva/);
live[0].services[0].paused=true;
assert.doesNotMatch(admissionDetail(data,'A','E',live),/Executante em atividade/);
assert.match(handover([{fleet:'A',label:'<Box>',time:row.start}],[]),/&lt;Box&gt;/);
