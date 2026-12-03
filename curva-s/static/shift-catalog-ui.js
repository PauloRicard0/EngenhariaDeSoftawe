// Reusable daily schedules. Weekly rotation and days off stay on each employee.
import {esc,fmt} from './util.js';
import {icon} from './icons.js';

const clonePeriods=periods=>(periods||[]).map(pair=>[...pair]);
const periodsKey=periods=>JSON.stringify(periods||[]);
const nameKey=value=>String(value||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').trim().replace(/\s+/g,' ').toLowerCase();
const catalogue=config=>Array.isArray(config?.shift_catalog)?config.shift_catalog:[];
const people=config=>config?.resources?.people||[];
const selectedShift=(selection,config)=>catalogue(config).find(row=>'shift:'+row.id===selection);
export const selectedShiftScale=(selection,config)=>selectedShift(selection,config)?.scale||'';

const DAY=24*60, clock=/^([01]\d|2[0-3]):[0-5]\d$/;
const minute=value=>Number(value.slice(0,2))*60+Number(value.slice(3));
const crossesMidnight=([start,end])=>end<start;
const periodEnd=period=>minute(period[1])+(crossesMidnight(period)?DAY:0);
export const periodsText=periods=>(periods||[]).map(([start,end])=>start+'–'+end+(end<start?' (+1 dia)':'')).join(' · ');
export function shiftMinutes(periods){return (periods||[]).reduce((total,period)=>total+periodEnd(period)-minute(period[0]),0);}
export function shiftDuration(periods){
 const total=shiftMinutes(periods),hours=Math.floor(total/60),minutes=total%60;
 return hours+' h'+(minutes?' '+minutes+' min':'')+(periods?.some(crossesMidnight)?' por plantão':' por dia');
}
export function validatePeriods(periods){
 if(!Array.isArray(periods)||!periods.length||periods.length>24)throw new Error('Informe de 1 a 24 períodos de trabalho.');
 let previous='';
 const intervals=[];
 const checked=periods.map(pair=>{
  if(!Array.isArray(pair)||pair.length!==2||typeof pair[0]!=='string'||typeof pair[1]!=='string'||!clock.test(pair[0])||!(clock.test(pair[1])||pair[1]==='24:00'))
   throw new Error('Informe entrada e saída de cada período.');
  const [start,end]=pair;
  if(start===end)throw new Error('A entrada e a saída precisam ter horários diferentes.');
  if(previous&&start<previous)throw new Error('Ordene os períodos pelo horário de entrada.');
  previous=start;
  intervals.push([minute(start),Math.min(DAY,periodEnd(pair))]);
  if(crossesMidnight(pair)&&end!=='00:00')intervals.push([0,minute(end)]);
  return [start,end];
 });
 intervals.sort((a,b)=>a[0]-b[0]);
 if(intervals.some(([start],index)=>index&&start<intervals[index-1][1]))throw new Error('Os períodos têm sobreposição, inclusive na virada do dia.');
 return checked;
}
export function validateShiftName(name,config,currentId=''){
 const clean=String(name||'').trim().replace(/\s+/g,' ');
 if(!clean||clean.length>80)throw new Error('Informe um nome de turno com até 80 caracteres.');
 if(catalogue(config).some(row=>row.id!==currentId&&nameKey(row.name)===nameKey(clean)))throw new Error('Já existe um turno com esse nome.');
 return clean;
}
export function personShiftSelection(person){return person?.shift_id?'shift:'+person.shift_id:person?.shifts?.length?'legacy':'office';}
export function personShiftSummary(person,config){
 const shift=catalogue(config).find(row=>row.id===person.shift_id);
 return person.shift_id?(shift?.name||'Turno não localizado')+(shift?.active===false?' · inativo':''):person.shifts?.length?'Jornada individual atual':'Horários padrão';
}
export function selectedPeriods(selection,person,config){
 if(selection==='legacy')return clonePeriods(person.shifts);
 if(selection==='office')return clonePeriods(config.calendar?.shifts);
 return clonePeriods(selectedShift(selection,config)?.periods);
}
function personShiftPreview(periods){
 return `<strong>${esc(periodsText(periods)||'Confira o vínculo do turno.')}</strong>${periods.length?`<span>${esc(shiftDuration(periods))}</span>`:''}`;
}
export function personShiftFields(person,config,scheduleFields=''){
 const selected=personShiftSelection(person),known=catalogue(config).find(row=>row.id===person.shift_id);
 const scale=known?.scale||'';
 const choices=[['office','Usar horários padrão da oficina'],
  ...(selected==='legacy'?[['legacy','Manter jornada individual atual']]:[]),
  ...catalogue(config).filter(row=>row.active!==false||row.id===person.shift_id).map(row=>['shift:'+row.id,row.name+(row.active===false?' · inativo (vínculo atual)':'')]),
  ...(person.shift_id&&!known?[['shift:'+person.shift_id,'Turno não localizado · '+person.shift_id]]:[])];
 return `<fieldset class="actual-group person-shift"><legend>Jornada do executante</legend>
  <label>Turno<select name="person_shift">${choices.map(([value,label])=>`<option value="${esc(value)}"${selected===value?' selected':''}>${esc(label)}</option>`).join('')}</select></label>
  <div class="shift-preview" data-person-shift-preview aria-live="polite">${personShiftPreview(selectedPeriods(selected,person,config))}</div>
  <p class="person-shift-shared-scale" data-person-shift-scale aria-live="polite"${scale?'':' hidden'}>Escala do turno <strong>${esc(scale)}</strong></p>
  ${scheduleFields?`<div class="fields person-schedule">${scheduleFields}</div>`:''}
 </fieldset>`;
}
export function bindPersonShiftFields(host,person,config){
 const field=host.querySelector('[name="person_shift"]'),preview=host.querySelector('[data-person-shift-preview]');
 if(!field||!preview)return;
 const scale=host.querySelector('[name="scale"]'),cycle=host.querySelector('[name="cycle_start"]');
 const shared=host.querySelector('[data-person-shift-scale]');
 const refreshCycle=()=>{
  const inherited=selectedShiftScale(field.value,config);
  if(shared){shared.hidden=!inherited;shared.querySelector('strong').textContent=inherited;}
  if(!scale||!cycle)return;
  scale.closest('label').hidden=Boolean(inherited);
  scale.disabled=Boolean(inherited);
  const hasScale=Boolean(inherited||scale.value.trim());
  cycle.closest('label').hidden=!hasScale;
  cycle.disabled=!hasScale;
  cycle.required=hasScale;
 };
 field.addEventListener('change',()=>{
  preview.innerHTML=personShiftPreview(selectedPeriods(field.value,person,config));
  refreshCycle();
 });
 scale?.addEventListener('input',refreshCycle);
 refreshCycle();
}
export function applyPersonShift(person,selection,config){
 const result={...person};
 if(selection==='legacy'){
  if(person.shift_id||!person.shifts?.length)throw new Error('A jornada individual anterior não está disponível. Selecione um turno.');
  delete result.shift_id;result.shifts=clonePeriods(person.shifts);return result;
 }
 if(selection==='office'){result.shift_id='';delete result.shifts;return result;}
 const row=selectedShift(selection,config);
 if(!row||row.active===false&&person.shift_id!==row.id)throw new Error('Selecione um turno ativo.');
 result.shift_id=row.id;result.shifts=clonePeriods(row.periods);return result;
}
export function legacyShiftGroups(config){
 const groups=new Map();
 for(const person of people(config)){
  if(person.shift_id||!person.shifts?.length)continue;
  const key=periodsKey(person.shifts),group=groups.get(key)||{key,periods:clonePeriods(person.shifts),people:[]};
  group.people.push({id:person.id,name:person.name||person.id});groups.set(key,group);
 }
 return [...groups.values()].map((group,index)=>({...group,index,matches:catalogue(config).filter(row=>row.active!==false&&!row.scale&&periodsKey(row.periods)===group.key)}));
}
export function convertLegacyShifts(config,decisions,idFactory){
 const groups=new Map(legacyShiftGroups(config).map(group=>[group.key,group]));
 const converted=new Map(),next={...config,shift_catalog:catalogue(config).map(row=>({...row,periods:clonePeriods(row.periods)}))};
 for(const decision of decisions){
  const group=groups.get(decision.key);
  if(!group||converted.has(group.key))throw new Error('A jornada selecionada mudou. Reabra a conferência.');
  let target=next.shift_catalog.find(row=>row.id===decision.target_id);
  if(decision.target_id){
   if(!target||target.active===false||target.scale||periodsKey(target.periods)!==group.key)throw new Error('Escolha um turno ativo com os mesmos horários e sem escala do turno.');
  }else{
   target={id:idFactory(),name:validateShiftName(decision.name,next),periods:clonePeriods(group.periods),active:true};
   if(next.shift_catalog.some(row=>row.id===target.id))throw new Error('Identificador repetido. Reabra a conferência.');
   next.shift_catalog.push(target);
  }
  converted.set(group.key,target);
 }
 if(!converted.size)throw new Error('Selecione ao menos uma jornada para aproveitar.');
 next.resources={...config.resources,people:people(config).map(person=>{
  const target=!person.shift_id&&converted.get(periodsKey(person.shifts));
  return target?{...person,shift_id:target.id,shifts:clonePeriods(target.periods)}:{...person};
 })};
 return next;
}
export function shiftCatalogueCards(config,{editable=false}={}){
 const records=catalogue(config);
 if(!records.length)return '<p class="empty">Nenhum turno cadastrado. Adicione um turno ou aproveite as jornadas já informadas nos colaboradores.</p>';
 return '<div class="shift-catalog-grid">'+records.map(row=>{
  const linked=people(config).filter(person=>person.shift_id===row.id);
  return `<article class="shift-card"><header><h3>${esc(row.name)}</h3><span class="chip ${row.active===false?'muted':'green'}">${row.active===false?'Inativo':'Ativo'}</span></header>
   <p class="shift-card-periods">${esc(periodsText(row.periods))}</p><p class="shift-card-hours">${esc(shiftDuration(row.periods))}</p>
   ${row.scale?`<p>Escala ${esc(row.scale)}</p>`:''}
   ${linked.length?`<details><summary>Ver ${fmt(linked.length,0)} ${linked.length===1?'executante':'executantes'}</summary><ul>${linked.map(person=>`<li><b>${esc(person.id)}</b> · ${esc(person.name||person.id)}</li>`).join('')}</ul></details>`:'<p class="panel-copy">Sem executantes vinculados</p>'}
   ${editable?`<div class="actions"><button type="button" class="btn secondary" data-action="shift-edit" data-id="${esc(row.id)}">${icon('edit')}<span>Editar turno</span></button><button type="button" class="btn secondary" data-action="shift-status" data-id="${esc(row.id)}">${icon(row.active===false?'check':'pause')}<span>${row.active===false?'Ativar':'Desativar'}</span></button></div>`:''}</article>`;
 }).join('')+'</div>';
}
function periodRow(period=['','']){
 const legacyEnd=period[1]==='24:00';
 const endField=legacyEnd?'type="text" pattern="([01][0-9]|2[0-3]):[0-5][0-9]|24:00" maxlength="5"':'type="time" step="60"';
 return `<div class="shift-period-row"><label>Entrada<input type="time" data-shift-start value="${esc(period[0])}" step="60" required></label><label>Saída<input ${endField} data-shift-end value="${esc(period[1])}" required></label><button type="button" class="btn secondary" data-shift-remove aria-label="Remover período">${icon('trash')}<span>Remover</span></button></div>`;
}
export function shiftPeriodEditor(periods){
 return `<fieldset class="actual-group shift-period-editor"><legend>Períodos de trabalho</legend><p class="panel-copy">Inclua só as horas trabalhadas. Uma saída anterior à entrada indica o dia seguinte, como 22:00–06:00.</p><div data-shift-periods>${(periods?.length?periods:[['','']]).map(periodRow).join('')}</div><div class="actions"><button type="button" class="btn secondary" data-shift-add>${icon('plus')}<span>Adicionar período</span></button><button type="button" class="btn secondary" data-shift-office>${icon('calendar')}<span>Copiar horários padrão</span></button></div><p class="shift-preview" data-shift-total aria-live="polite"></p></fieldset>`;
}
export function readShiftPeriods(host){
 return validatePeriods([...host.querySelectorAll('.shift-period-row')].map(row=>[row.querySelector('[data-shift-start]').value,row.querySelector('[data-shift-end]').value]));
}
export function bindShiftPeriodEditor(host,officePeriods){
 const fieldset=host.querySelector('.shift-period-editor'),list=fieldset?.querySelector('[data-shift-periods]');
 if(!fieldset||!list)return;
 const update=()=>{
  const total=fieldset.querySelector('[data-shift-total]'),rows=list.querySelectorAll('.shift-period-row');
  for(const row of rows)row.querySelector('[data-shift-remove]').disabled=rows.length<=1;
  fieldset.querySelector('[data-shift-add]').disabled=rows.length>=24;
  try{const checked=readShiftPeriods(fieldset);total.textContent=shiftDuration(checked)+(checked.some(crossesMidnight)?' · Saída no dia seguinte':'');}
  catch(error){total.textContent=error.message;}
 };
 fieldset.addEventListener('input',update);
 fieldset.addEventListener('click',event=>{
  if(event.target.closest('[data-shift-add]'))list.insertAdjacentHTML('beforeend',periodRow());
  if(event.target.closest('[data-shift-remove]')&&list.querySelectorAll('.shift-period-row').length>1)event.target.closest('.shift-period-row')?.remove();
  if(event.target.closest('[data-shift-office]'))list.innerHTML=(officePeriods?.length?officePeriods:[['','']]).map(periodRow).join('');
  update();
 });
 update();
}
