// A drag moves one stage to an explicit calendar date, never the whole fleet/order.
import {esc} from './util.js';
const dateOK=d=>typeof d==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&Number.isFinite(Date.parse(d+'T12:00:00Z'))&&new Date(d+'T12:00:00Z').toISOString().slice(0,10)===d;
function source(data,move){
 if(move.fleet){const entry=data.operational_agenda?.entries?.[move.fleet],row=entry?.rows?.find(r=>r.id===move.activity);if(!data.operational_agenda?.enabled||!row||entry.pinned||entry.unresolved||['Em andamento','Encerrada'].includes(data.actual?.[row.id]?.status)||data.actual?.[row.id]?.actual_start||data.actual?.[row.id]?.pct>0)return null;return {row,fleet:move.fleet};}
 const order=(data.routine_orders||[]).find(o=>o.id===move.id),idx=Number(move.stage);
 if(move.stage==null||move.stage===''||!Number.isInteger(idx)||idx<0||!order||order.stages[idx]?.status!=='Programada')return null;
 const row=order.stages[idx];if(row.dependency_hold||row.paused||row.operational_hold)return null;
 return {row,order,idx,fleet:order.fleet};
}
export function dragAttrs(r,data){
 if(!data.grants?.includes('plan')||r.cc||r.historical||r.projected||r.unresolved||!dateOK(r.day)||r.day<data.today)return '';
 if(r.type==='Reforma'&&r.status!=='Não iniciada'||r.type!=='Reforma'&&r.status!=='Programada')return '';
 const move=r.type==='Reforma'?{fleet:r.fleet,activity:r.id}:{id:r.order,stage:r.stageIndex};
 const s=source(data,move);if(!s||s.row.start?.slice(0,10)!==r.day)return '';
 return ` draggable="true" ${move.fleet?`data-drag-fleet="${esc(move.fleet)}" data-drag-activity="${esc(move.activity)}"`:`data-drag-order="${esc(move.id)}" data-drag-stage="${esc(move.stage)}"`} data-drag-day="${esc(r.day)}"`;
}
export function dropProposal(data,move,target,group){
 if(!data.grants?.includes('plan')||!dateOK(target)||target<data.today)throw Error('Escolha uma data de hoje em diante.');
 if(move.waiting){if(group&&(data.config.equipment.find(a=>a.fleet===move.waiting)?.group||'Sem grupo')!==group)throw Error('Solte a frota na linha do seu grupo.');return {waiting:move.waiting,day:target};}
 const s=source(data,move);if(!s||!dateOK(move.day)||s.row.start?.slice(0,10)!==move.day)throw Error('Reserva mudou ou este cartão é uma continuação. Abra a etapa para reprogramar.');
 if(group&&(data.config.equipment.find(a=>a.fleet===s.fleet)?.group||'Sem grupo')!==group)throw Error('Solte a etapa na linha do seu grupo.');
 if(target===move.day)return null;
 const resources={people:Object.fromEntries((data.config.resources?.people||[]).map(person=>[person.id,person.name||person.id])),boxes:Object.fromEntries((data.config.resources?.boxes||[]).map(box=>[box.id,box.name||box.id]))};
 const context={resources,selected:{box:s.row.box,people:s.row.people||[]},calendar:data.config.calendar};
 const common={database_id:data.database_id};
 if(s.order){const start=target+s.row.start.slice(10,16);const payload={...common,id:s.order.id,version:s.order.version,stage:s.idx,start,cascade:true};return {...context,preview:{...payload,action:'preview_rebook',operation:'rebook_stage'},save:{...payload,action:'rebook_stage'},target,origin:move.day,activity:s.row.name};}
 const payload={...common,revision:data.revision,fleet:s.fleet,activity:move.activity,date:target};return {...context,preview:{...payload,action:'agenda_stage_preview'},save:{...payload,action:'agenda_stage_save'},target,origin:move.day,activity:s.row.activity||s.row.stage||move.activity,previous:Object.fromEntries((data.operational_agenda.entries[s.fleet].rows||[]).map(r=>[r.id,{start:r.start,end:r.end}]))};
}
export function dropConfirmation(proposal,result){
 if(!result.preview_token)throw Error('Proposta sem validação.');
 const reform=proposal.save.action==='agenda_stage_save';
 const selected=reform?result.entry?.rows?.find(r=>r.id===proposal.save.activity):result.changes?.find(c=>c.stage===proposal.save.stage);
 if(!selected?.start||selected.start.slice(0,10)!==proposal.target)throw Error('A proposta não corresponde à data solta. Use a edição para buscar outra data.');
 const stamp=v=>v?String(v).slice(0,16).replace('T',' '):'—';
 const affected=reform?(result.entry.rows||[]).filter(r=>r.id===proposal.save.activity||stamp(proposal.previous?.[r.id]?.start)!==stamp(r.start)||stamp(proposal.previous?.[r.id]?.end)!==stamp(r.end)):(result.changes||[]);
 const names=proposal.resources||{},person=id=>names.people?.[id]||id,box=id=>names.boxes?.[id]||id||'Sem box';
 const lines=affected.map(row=>{
  const old=reform?proposal.previous?.[row.id]:{start:row.old_start,end:row.old_end};
  const crew=row.people||(!reform&&row.stage===proposal.save.stage?proposal.selected?.people:[])||[];
  return `${row.activity||row.name||row.stage||row.id}: ${stamp(old?.start)} – ${stamp(old?.end)} → ${stamp(row.start)} – ${stamp(row.end)}`+
   `\nBox: ${box(row.box||(!reform&&row.stage===proposal.save.stage?proposal.selected?.box:''))} · Executantes: ${crew.length?crew.map(person).join(', '):'Conforme reserva validada'}`;
 });
 const shifts=proposal.calendar?.shifts?.map(([start,end])=>start+'–'+end).join(' / ');
 const warnings=[result.entry?.resource_warning,...(result.warnings||[])].filter(Boolean).map(value=>typeof value==='string'?value:value.message||value.reason||'Confira os recursos da proposta.');
 return `Reprogramar ${proposal.activity}\n${proposal.origin.split('-').reverse().join('/')} → ${proposal.target.split('-').reverse().join('/')}\n\n`+
  `Etapa selecionada: ${stamp(selected.start)} → ${stamp(selected.end)}\n`+
  `Impacto: ${affected.length} etapa(s), incluindo sucessoras quando afetadas.\n${lines.join('\n\n')}\n\n`+
  (shifts?'Turnos de referência: '+shifts+'. As escalas individuais e ausências são verificadas no servidor.\n':'')+
  (warnings.length?'Avisos: '+warnings.join(' · ')+'\n':'')+
  'O servidor revalidará a versão, o calendário, a equipe e os conflitos antes de salvar. O plano aprovado e a execução real permanecem preservados.\n\nConfirmar esta reserva?';
}
