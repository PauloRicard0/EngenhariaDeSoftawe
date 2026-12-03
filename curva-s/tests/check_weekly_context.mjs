import assert from 'node:assert/strict';
import {selectedScheduleRows,scheduleRows,agendaCSV,weekResourceIds,worksOn} from '../static/routine-ui.js';
import {teamWeek} from '../static/team-occupancy.js';
import {planningContextHtml,reformPlanningContext,scheduleReference} from '../static/planning-context.js';
import {dropProposal,dropConfirmation} from '../static/agenda-drag.js';
import {add} from '../static/util.js';
import {crewCapacity,occupancyDay} from '../static/agenda-workspace.js';
import {timeline} from '../static/agenda-timeline.js';
import {boardDays} from '../static/weekly-fleet-board.js';
import {addClockMinutes,civilSlots,officeWindows,personWindows,shiftHours} from '../static/resource-calendar.js';

const stage={id:'A|1',fleet:'A',activity:'Inspeção',box:'B',people:['P'],sector:'Mecânica',start:'2026-12-01T08:00',end:'2026-12-02T09:00',slots:[{start:'2026-12-01T08:00',end:'2026-12-01T09:00',minutes:60},{start:'2026-12-02T08:00',end:'2026-12-02T09:00',minutes:60}]};
const data={today:'2026-11-30',grants:['plan'],database_id:'db',revision:3,
 config:{calendar:{weekdays:[0,1,2,3,4],shifts:[['08:00','12:00']],holidays:[]},resources:{teams:[{id:'T',name:'Equipe',skills:['Mecânica'],capacity:2}],people:[{id:'P',name:'Técnico A',team:'T'},{id:'Q',name:'Técnico B',team:'T'}],boxes:[{id:'B',name:'Box mecânico'}],absences:[]},equipment:[{fleet:'A',group:'Grupo A',class:'Reboque'},{fleet:'Z',group:'Grupo Z',class:'Outro'}]},
 tasks:[{id:'A|1',fleet:'A',os:'123'},{id:'Z|1',fleet:'Z',os:'999'}],baseline:{id:4,plan:{rows:[{...stage,start:'2026-12-03T08:00',end:'2026-12-04T09:00'}]}},
 actual:{},operational_agenda:{enabled:true,entries:{A:{rows:[stage],stays:[]},Z:{rows:[{...stage,id:'Z|1',fleet:'Z',people:['Q']}],stays:[]}}},routine_orders:[]};
const filters={week:'2026-11-30',type:'Reforma',group:'Grupo A',orderSearch:'123',daily:true,day:'2026-12-02'};
const selected=selectedScheduleRows(data,filters);
assert.equal(selected.length,1);assert.equal(selected[0].day,'2026-12-02');assert.equal(selected[0].id,'A|1');assert.equal(selected[0].h,1);
const ids=weekResourceIds(data,selected,filters);assert.deepEqual([...ids],['P']);
const summary=teamWeek(data,selected,filters.week,worksOn,{people:ids,days:new Set([filters.day]),filtered:true});
assert.equal(summary.teams[0].members.length,1);assert.equal(summary.teams[0].used,1);assert.deepEqual(summary.days,['2026-12-02']);
assert.equal(summary.teams[0].members[0].cells[0].items[0].os,'123');
const csv=agendaCSV(selected,data);assert.match(csv,/"O\.S.";"Referência";"Início aprovado"/);assert.match(csv,/"123";"Reserva operacional"/);assert.doesNotMatch(csv,/Técnico B|999|2026-12-01T08:00/);
const whole=selectedScheduleRows(data,{...filters,daily:false});assert.equal(whole.length,2);assert.deepEqual([...new Set(whole.map(row=>row.id))],['A|1'],'Multi-day segments preserve service identity');
const context=reformPlanningContext(data,'A|1');assert.equal(context.baseline.start,'2026-12-03T08:00');assert.equal(context.reserved.start,'2026-12-01T08:00');
assert.match(planningContextHtml(data,'A|1'),/Plano aprovado.*v4[\s\S]*Reserva operacional[\s\S]*Realizado[\s\S]*previsão/);
assert.equal(scheduleReference({type:'Reforma',projected:true},data),'Projeção do saldo');
const proposal=dropProposal(data,{fleet:'A',activity:'A|1',day:'2026-12-01'},'2026-12-03','Grupo A');
const preview={preview_token:'signed',entry:{rows:[{...stage,start:'2026-12-03T08:00',end:'2026-12-04T09:00'}]}};
const text=dropConfirmation(proposal,preview);
assert.match(text,/01\/12\/2026 → 03\/12\/2026/);assert.match(text,/Box mecânico.*Técnico A/);assert.match(text,/08:00–12:00/);assert.match(text,/servidor revalidará a versão/);
assert.equal(proposal.save.revision,3);assert.equal(proposal.save.database_id,'db');
console.log('Weekly context: same filtered rows in screen/CSV/teams, multi-day identity, approved/reserved/actual separation, drag resources and version: OK');

const fri='2026-12-04',sat='2026-12-05',sun='2026-12-06',mon='2026-12-07';
const night=structuredClone(data);
night.config.calendar.open_24h=true;
night.config.calendar.holidays=[fri];
night.config.resources.teams[0].capacity=1;
const [nightPerson,inherited]=night.config.resources.people;
Object.assign(nightPerson,{scale:'5x2',cycle_start:'2026-11-30',shifts:[['22:00','06:00']]});
assert.deepEqual(officeWindows(night.config.calendar,sun),[[0,1440]]);
assert.deepEqual(personWindows(inherited,sat,night.config),[]);
assert.deepEqual(personWindows(inherited,fri,night.config),[]);
assert.deepEqual(personWindows(nightPerson,sat,night.config),[[0,360]],'Saturday continues the Friday night shift even when Friday is a calendar holiday');
assert.deepEqual(personWindows(nightPerson,sun,night.config),[]);
assert.deepEqual(personWindows(nightPerson,mon,night.config),[[1320,1440]],'Monday 02:00 has no Sunday shift to continue');
assert.deepEqual(personWindows({...nightPerson,cycle_start:'2026-12-02'},sat,night.config),[[0,360],[1320,1440]],'An explicit scale can start a shift on a weekend');
for(const absentDay of [fri,sat]){
 night.config.resources.absences=[{person:nightPerson.id,start:absentDay,end:absentDay,kind:'Folga'}];
 assert.deepEqual(personWindows(nightPerson,sat,night.config),[],'Absence on either the start date or the civil date blocks the carryover');
}
night.config.resources.absences=[];
for(const [shifts,hours] of [[[['22:00','06:00']],8],[[['22:00','24:00']],2],[[['00:00','24:00']],24]])assert.equal(shiftHours({shifts}),hours);
assert.deepEqual(personWindows({...nightPerson,shifts:[['22:00','24:00']]},sat,night.config),[]);
assert.deepEqual(officeWindows({...night.config.calendar,open_24h:false},sat),[]);
assert.deepEqual(personWindows(nightPerson,fri,{...night.config,calendar:{...night.config.calendar,open_24h:false}}),[]);
assert.equal(crewCapacity([[[0,360]],[[240,420]]],1),7);

const overnight={start:fri+'T23:00',end:sat+'T02:00',minutes:180};
assert.equal(addClockMinutes(fri+'T23:30',30),sat+'T00:00');
assert.deepEqual(civilSlots([overnight]).map(s=>[s.day,s.minutes]),[[fri,60],[sat,120]]);
assert.equal(civilSlots([{start:fri+'T22:00',end:sat+'T00:00',minutes:120}],sat,sat).length,0,'Midnight does not create a zero-hour entry on the next date');
const overnightStage={...stage,...overnight,slots:[overnight]};
night.operational_agenda.entries={A:{rows:[overnightStage],stays:[]}};
const overnightRows=scheduleRows(night,'2026-11-30',false);
assert.deepEqual(overnightRows.map(r=>[r.day,r.h]),[[fri,1],[sat,2]]);
assert.equal(overnightRows[0].windows[0].end,sat+'T00:00');
const saturday=occupancyDay(night,sat,overnightRows,worksOn);
assert.deepEqual([saturday.capacity,saturday.used,saturday.outside],[6,2,0]);
const monday=occupancyDay(night,mon,[{...overnightRows[0],day:mon,windows:[{start:mon+'T02:00',end:mon+'T03:00'}]}],worksOn);
assert.deepEqual([monday.perPerson.get('P').capacity,monday.used,monday.outside],[2,0,1]);
const nightTeam=teamWeek(night,overnightRows,'2026-11-30',worksOn);
const nightCells=nightTeam.teams[0].members.find(p=>p.id==='P').cells;
assert.equal(nightCells.find(c=>c.day===fri).items[0].end,'24:00');
assert.equal(nightCells.find(c=>c.day===sat).capacity,6);
assert.equal(boardDays(night,'2026-11-30',[],add).length,7);
const nightTimeline=timeline(overnightRows,night,[fri,sat],'people',{daily:true,works:worksOn});
assert.match(nightTimeline,/23:00–24:00/);
assert.match(nightTimeline,/data-day="2026-12-05" data-person="P" data-time="02:00"/);
assert.doesNotMatch(nightTimeline,/data-day="2026-12-05" data-person="Q" data-time=/);
console.log('Jornada noturna: calendário físico, escala e ausências, capacidade por dia civil, exportação e eixo 24:00: OK');
