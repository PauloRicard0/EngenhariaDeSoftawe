import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import * as shifts from '../static/shift-catalog-ui.js';
import {date,esc,fmt} from '../static/util.js';

const office=[['07:30','11:30'],['12:30','16:30']],early=[['06:00','12:00'],['13:00','18:00']];
const config={organization:'Maity',season:'26/27',accent:'#155a43',attention:3,
 calendar:{weekdays:[0,1,2,3,4],shifts:office,holidays:[],step:30},
 shift_catalog:[{id:'adm',name:'Administrativo',periods:office,active:true},{id:'old',name:'Turno anterior',periods:early,active:false}],
 resources:{people:[{id:'P1',name:'ANA',team:'T',scale:'5x1',cycle_start:'2026-12-01',shifts:early},
  {id:'P2',name:'BRUNO',team:'T',shifts:early},{id:'P3',name:'CARLA',team:'T',shift_id:'adm',shifts:office},
  {id:'P4',name:'DORA',team:'T'}],teams:[{id:'T',skills:[],origin:'Mecânica'}],boxes:[],absences:[]},class_rules:{}};
const snapshot=structuredClone(config);
assert.deepEqual(shifts.validatePeriods(early),early);assert.equal(shifts.shiftMinutes(early),660);assert.equal(shifts.shiftDuration(early),'11 h por dia');
const night=[['22:00','06:00']];
assert.deepEqual(shifts.validatePeriods(night),night);
assert.equal(shifts.shiftMinutes(night),480);
assert.equal(shifts.shiftDuration(night),'8 h por plantão');
assert.equal(shifts.periodsText(night),'22:00–06:00 (+1 dia)');
assert.throws(()=>shifts.validatePeriods([['22:00','22:00']]),/diferentes/);
assert.throws(()=>shifts.validatePeriods([['04:00','07:00'],['22:00','06:00']]),/virada/);
assert.throws(()=>shifts.validatePeriods([['09:00','12:00'],['04:00','06:00']]),/Ordene/);
assert.deepEqual(shifts.validatePeriods([['00:00','24:00']]),[['00:00','24:00']]);
assert.throws(()=>shifts.validatePeriods([['24:00','06:00']]),/entrada e saída/);
assert.match(shifts.shiftPeriodEditor([['00:00','24:00']]),/data-shift-end value="24:00"/);
assert.throws(()=>shifts.validatePeriods([['06:00','12:00'],['11:30','18:00']]),/sobreposição/);
assert.throws(()=>shifts.validatePeriods([['6:00','12:00']]),/entrada e saída/);
assert.throws(()=>shifts.validateShiftName(' ADMINISTRÁTIVO ',config),/Já existe/);
assert.equal(shifts.validateShiftName('Administrativo',config,'adm'),'Administrativo');

const p=config.resources.people[0];
assert.equal(shifts.personShiftSelection(p),'legacy');
assert.match(shifts.personShiftFields(p,config),/Manter jornada individual atual/);
assert.doesNotMatch(shifts.personShiftFields(p,config),/<textarea|shift:old/);
assert.match(shifts.personShiftFields({...p,shift_id:'old'},config),/Turno anterior · inativo/);
assert.match(shifts.personShiftFields({...p,shift_id:'missing'},config),/Turno não localizado/);
assert.deepEqual(shifts.applyPersonShift(p,'legacy',config),p,'Editing a legacy person keeps their custom schedule');
const assigned=shifts.applyPersonShift(p,'shift:adm',config);assert.equal(assigned.shift_id,'adm');assert.deepEqual(assigned.shifts,office);assert.equal(assigned.scale,'5x1');assert.equal(assigned.cycle_start,p.cycle_start);
assigned.shifts[0][0]='08:00';assert.equal(config.shift_catalog[0].periods[0][0],'07:30','No mutation of catalogue or saved snapshots');
const inherited=shifts.applyPersonShift(p,'office',config);assert.equal(inherited.shift_id,'');assert.equal(inherited.shifts,undefined);
assert.throws(()=>shifts.applyPersonShift(p,'shift:old',config),/turno ativo/);
assert.equal(shifts.applyPersonShift({...p,shift_id:'old'},'shift:old',config).shift_id,'old','Existing inactive link can be kept');

const groups=shifts.legacyShiftGroups(config);assert.equal(groups.length,1);assert.equal(groups[0].people.length,2);assert.equal(groups[0].matches.length,0,'Inactive schedules are not offered to new users');
const withScale=structuredClone(config);
withScale.shift_catalog.push({id:'shared',name:'Horários com escala',periods:early,scale:'5x1',active:true});
assert.equal(shifts.selectedShiftScale('shift:shared',withScale),'5x1');
assert.match(shifts.personShiftFields({...p,shift_id:'shared'},withScale),/Escala do turno <strong>5x1<\/strong>/);
assert.equal(shifts.legacyShiftGroups(withScale)[0].matches.length,0,'Legacy conversion excludes shared scales');
assert.throws(()=>shifts.convertLegacyShifts(withScale,[{key:groups[0].key,target_id:'shared'}],()=>''),/sem escala/);
const migrated=shifts.convertLegacyShifts(config,[{key:groups[0].key,name:'Turno cedo',target_id:''}],()=>'shift_cedo');
assert.equal(migrated.shift_catalog.length,3);assert.equal(migrated.resources.people[0].shift_id,'shift_cedo');assert.equal(migrated.resources.people[1].shift_id,'shift_cedo');
assert.equal(migrated.resources.people[0].scale,'5x1');assert.equal(migrated.resources.people[0].cycle_start,p.cycle_start);assert.deepEqual(migrated.resources.people[0].shifts,early);assert.deepEqual(config,snapshot,'Preview and conversion leave inputs intact');
const reuseConfig=structuredClone(config);reuseConfig.shift_catalog.push({id:'early',name:'Cedo já cadastrado',periods:early,active:true});
const reused=shifts.convertLegacyShifts(reuseConfig,[{key:groups[0].key,target_id:'early'}],()=>{throw new Error('Should reuse existing ID');});
assert.equal(reused.shift_catalog.length,3);assert.equal(reused.resources.people[1].shift_id,'early');
assert.throws(()=>shifts.convertLegacyShifts(config,[{key:groups[0].key,target_id:'adm'}],()=>''),/mesmos horários/);
assert.throws(()=>shifts.convertLegacyShifts(config,[],()=>''),/ao menos/);
const hostile=structuredClone(config);hostile.shift_catalog[0].name='<img src=x onerror=1>';
const cards=shifts.shiftCatalogueCards(hostile,{editable:false});assert.match(cards,/&lt;img/);assert.doesNotMatch(cards,/data-action="shift-edit"/);
assert.match(shifts.shiftCatalogueCards(config,{editable:true}),/Ver 1 executante/);assert.match(shifts.shiftCatalogueCards(config,{editable:true}),/data-action="shift-status"/);

// Exercise integration callbacks and the revision captured when each editor was opened.
const app=readFileSync(new URL('../static/app.js',import.meta.url),'utf8');
const portion=(start,end)=>app.slice(app.indexOf(start),app.indexOf(end,app.indexOf(start)));
let detail,calls=[],loads=0,closed=0,allow=true;
const data={config:structuredClone(config),revision:4,config_sections:{people:'people-4',shifts:'shifts-4'},specialty_options:[]};
const periodRows=early.map(([a,b])=>({querySelector:selector=>({value:selector==='[data-shift-start]'?a:b})}));
const dialog={querySelector:()=>null,querySelectorAll:selector=>selector==='.shift-period-row'?periodRows:
 selector==='[name="weekday"]:checked'?config.calendar.weekdays.map(value=>({value})):[],close:()=>{closed++;}};
const ctx=vm.createContext({...shifts,data,date,esc,fmt,dialog,can:()=>allow,
 api:async(path,body)=>{calls.push([path,body]);return {ok:true};},confirm:()=>true,
 pageDetail:(title,body,label,callback)=>{detail={title,body,label,callback};},load:async()=>{loads++;},note:()=>{},newRequestId:()=> 'new-id',
 input:(label,name,value='')=>`<label>${label}<input name="${name}" value="${esc(value)}"></label>`,
 select:(label,name,options,value='')=>`<label>${label}<select name="${name}">${options.map(option=>{const [id,text]=Array.isArray(option)?option:[option,option];return `<option value="${esc(id)}"${id===value?' selected':''}>${esc(text)}</option>`;}).join('')}</select></label>`,
 panel:(title,content,actions)=>'<section><h2>'+title+'</h2>'+content+(actions||'')+'</section>',btn:()=>'<button></button>',
 area:(label,name,value)=>`<label>${label}<textarea name="${name}">${esc(value)}</textarea></label>`,
 configurationLabels:{people:['Executantes','executante'],calendar:['Calendário da oficina','calendário']},teamLabel:id=>id,personLabel:id=>id,
 weekdays:['Segunda','Terça','Quarta','Quinta','Sexta','Sábado','Domingo'],pluralize:(n,one,many)=>`${n} ${n===1?one:many}`,
 suggestedValues:()=>'',workScales:['5x1'],teamGroups:()=>[],equipmentCatalog:()=>[],unique:values=>[...new Set(values)],specialtyLabel:value=>value,specialtyKey:value=>value,natural:new Intl.Collator('pt-BR'),
 bindPersonShiftFields:()=>{},bindShiftPeriodEditor:()=>{}});
vm.runInContext(portion('const saveConfig=','async function jsonResponse('),ctx);
vm.runInContext(portion('function shiftsPanel(){','function operationalPolicyPanel(){'),ctx);
vm.runInContext(portion('function editConfiguration(','function removeConfiguration('),ctx);

vm.runInContext("editConfiguration('people',0)",ctx);
assert.match(detail.body,/name="person_shift"/);assert.doesNotMatch(detail.body,/name="person_shifts"/);
assert.match(detail.body,/name="id"[\s\S]*name="person_shift"[\s\S]*name="scale"[\s\S]*name="cycle_start"/);
assert.match(detail.body,/Cobertura individual/);
const editPerson=detail.callback;data.revision=5;data.config_sections={people:'people-5',shifts:'shifts-5'};
await editPerson({id:'P1',name:'ANA',team:'T',scale:'5x1',cycle_start:'2026-12-01',person_shift:'shift:adm'});
assert.equal(calls[0][1].revision,4);assert.equal(calls[0][1].base_sections.people,'people-4');assert.equal(calls[0][1].base_sections.shifts,'shifts-4');
assert.deepEqual(Array.from(calls[0][1].sections),['people']);assert.equal(calls[0][1].config.resources.people[0].shift_id,'adm');
assert.deepEqual(JSON.parse(JSON.stringify(calls[0][1].config.resources.people[0].shifts)),office);
assert.equal(calls[0][1].config.resources.people[0].scale,'5x1');

calls=[];const plainCatalogue=data.config;data.config=withScale;
vm.runInContext("editConfiguration('people',3)",ctx);
const newPerson=detail.callback;
await assert.rejects(()=>newPerson({id:'P4',name:'DORA',team:'T',person_shift:'shift:shared'}),/primeiro dia/);
await newPerson({id:'P4',name:'DORA',team:'T',cycle_start:'2026-12-01',person_shift:'shift:shared'});
assert.equal(calls[0][1].config.resources.people[3].scale,'5x1','Shared scale is saved without the personal scale input');
data.config=plainCatalogue;

calls=[];vm.runInContext("editConfiguration('calendar')",ctx);
assert.match(detail.body,/Abertura física[\s\S]*name="open_24h"[\s\S]*Jornada padrão/);
await detail.callback({open_24h:'on',shifts:'07:30-11:30\n12:30-16:30',holidays:'',step:'30',box_move_minutes:'0'});
assert.deepEqual(Array.from(calls[0][1].sections),['calendar']);
assert.equal(calls[0][1].config.calendar.open_24h,true);
assert.deepEqual(calls[0][1].config.resources.people,config.resources.people);

calls=[];vm.runInContext('editShift()',ctx);assert.equal(detail.label,'Cadastrar turno');
await detail.callback({shift_name:'Novo turno',shift_scale:'5x1',shift_active:'on'});
assert.deepEqual(Array.from(calls[0][1].sections),['shifts']);assert.equal(calls[0][1].config.shift_catalog.at(-1).id,'shift_new-id');
assert.deepEqual(JSON.parse(JSON.stringify(calls[0][1].config.shift_catalog.at(-1).periods)),early);
assert.equal(calls[0][1].config.shift_catalog.at(-1).scale,'5x1');
assert.equal(data.config.shift_catalog.length,2,'Saving does not mutate cached configuration');

calls=[];data.config=withScale;vm.runInContext("editShift('shared')",ctx);
await detail.callback({shift_name:'Horários com escala',shift_scale:'',shift_active:'on'});
assert.equal(calls[0][1].config.shift_catalog.find(shift=>shift.id==='shared').scale,'','Removing a shared scale is explicit');
data.config=plainCatalogue;

calls=[];vm.runInContext('reuseLegacyShifts()',ctx);assert.match(detail.body,/Jornada 1/);
await detail.callback({reuse_0:'on',reuse_target_0:'',reuse_name_0:'Jornada compartilhada'});
assert.deepEqual(Array.from(calls[0][1].sections),['shifts','people']);assert.equal(calls[0][1].config.resources.people[1].shift_id,'shift_new-id');

calls=[];ctx.oldConfig=config;await vm.runInContext("saveConfig(oldConfig,3,['people'])",ctx);
assert.equal(calls[0][1].sections,undefined,'Stale form without captured sections must not borrow newer fingerprints');
assert.equal(calls[0][1].base_sections,undefined);
allow=false;detail=null;vm.runInContext('editShift()',ctx);assert.equal(detail,null,'Read-only users cannot open mutable shift form');
assert.ok(loads>=3&&closed>=3);assert.match(app,/\['turnos','Turnos','time'\]/);assert.match(app,/\['calendario','Calendário da oficina','calendar'\]/);
console.log('Turnos UI: catálogo, vínculo, legado, conversão explícita, horários, escala preservada, permissões e revisão capturada: OK');
