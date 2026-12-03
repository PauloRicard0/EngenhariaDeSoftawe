// Shared weekly board: day -> fleet -> chronological activities. Read-only projection.
import {equipmentName,missingEquipmentName} from './fleet-identity.js';
import {esc,fmt,date} from './util.js';
import {fleetArt} from './office-icons.js';
import {icon} from './icons.js';
import {calendarWeekday,clockOnDay} from './resource-calendar.js';
const h=esc;
const identity=r=>r.type==='Reforma'?`reforma:${r.id}`:`${r.type}:${r.order}:${r.stageIndex}`;
export function groupDayFleets(rows,day){
 const groups=new Map();
 for(const r of rows.filter(r=>r.day===day).sort((a,b)=>a.start.localeCompare(b.start)||String(a.end).localeCompare(String(b.end)))){
  // Cost centers are not fleet assets; keep their own identity.
  const key=r.cc?`cc:${r.order||r.fleet}`:`fleet:${r.fleet}`;
  if(!groups.has(key))groups.set(key,{key,fleet:r.fleet,cc:!!r.cc,rows:[]});
  groups.get(key).rows.push(r);
 }
 return [...groups.values()];
}
export function boardStatus(r,today){
 const saldo=r.rolling&&!r.historical&&r.status==='Em andamento';
 const late=r.status!=='Encerrada'&&(r.unresolved||saldo||r.missed_window||r.overrun_hours>0||r.day<today);
 return {label:r.historical?'Anterior':r.status==='Encerrada'?'Encerrada':r.unresolved?'Conflito':r.projected?'Saldo projetado':saldo?'Saldo':late?'Atrasada':r.rolling?'Reprogramada':r.status,
 tone:r.historical?'slate':r.status==='Encerrada'?'green':late?'red':r.status==='Em andamento'?'blue':'slate',late:!!late};
}
export function boardActivity(r,data){
 const {label,tone}=boardStatus(r,data.today), people=new Map((data.config.resources.people||[]).map(p=>[p.id,p.name||p.id]));
 const time=(r.windows?.length?r.windows:[r]).map(w=>clockOnDay(w.start,r.day)+'–'+clockOnDay(w.end,r.day)).join(' / ');
 return `<div class="weekly-tv-activity ${tone}" data-category="${h(r.type)}" data-id="${h(r.id||r.order)}"><div class="weekly-activity-time"><strong>${h(time)}</strong><small>${h(fmt(r.h,1))} h</small></div><b>${h(r.name)}</b><small>${h(r.type)} · ${h(label)}</small>${r.people?.length?`<small>${icon('user')} ${h(r.people.map(id=>people.get(id)||id).join(' · '))}</small>`:''}${r.os?`<small>O.S. ${h(r.os)}</small>`:''}</div>`;
}
export function fleetDayCards(data,rows,day,renderActivity=boardActivity){
 const assets=new Map((data.config.equipment||[]).map(a=>[String(a.fleet),a]));
 return groupDayFleets(rows,day).map(g=>{
  const a=assets.get(String(g.fleet)), activities=new Map(g.rows.map(r=>[identity(r),r])), done=[...activities.values()].filter(r=>r.status==='Encerrada').length;
  const total=activities.size, progress=total?Math.round(done/total*100):0;
  const types=[...new Set(g.rows.map(r=>r.type))];
  const hours=g.rows.reduce((n,r)=>n+(Number(r.h)||0),0);
  return `<article class="weekly-fleet-card" data-board-fleet="${h(g.fleet)}"><div class="weekly-fleet-head">${a&&!g.cc?`<img src="${h(fleetArt(a))}" alt="" loading="lazy">`:icon(g.cc?'cost':'truck')}<div><strong>${h(g.cc?(g.rows[0].cc_label||g.fleet):'Frota '+g.fleet)}</strong>${!g.cc?`<small>${h(equipmentName(data,g.fleet)||missingEquipmentName)}</small>`:''}</div></div><div class="weekly-fleet-meta">${types.map(t=>`<span data-type="${h(t)}">${h(t)}</span>`).join('')}<small>${h(fmt(hours,1))} h</small></div><details class="weekly-fleet-fold" data-board-fold="${h(day+'|'+g.key)}"><summary title="Abrir ou recolher a sequência de atividades"><span>${total} ${total===1?'atividade':'atividades'}</span>${icon('chevron')}</summary><div class="weekly-fleet-activities">${g.rows.map(r=>renderActivity(r,data)).join('')}</div></details><div class="weekly-fleet-progress"><progress value="${done}" max="${Math.max(1,total)}" aria-label="Atividades concluídas do dia"></progress><small>${done}/${total} atividades concluídas · ${progress}%</small></div></article>`;
 }).join('');
}
export function boardDays(data,start,rows,add,stays=[]){
 const calendar=data.config.calendar;
 return Array.from({length:7},(_,i)=>add(start,i)).filter((d,i)=>i<5||calendar.open_24h===true||calendarWeekday(calendar,d)||rows.some(r=>r.day===d)||stays.some(r=>r.start<add(d,1)+'T00:00'&&r.end>d+'T00:00'));
}
// Group is the equipment registration group, not the team or the box.
export function boardGroupRows(data,rows,days,waiting=[]){
 const assets=new Map((data.config.equipment||[]).map(a=>[String(a.fleet),a]));
 const groups=new Map(waiting.map(r=>[assets.get(String(r.fleet))?.group||"Sem grupo",[]]));
 for(const r of rows){if(!days.includes(r.day))continue;
  const group=r.cc?'Centro de custo':String(assets.get(String(r.fleet))?.group||r.group||'Sem grupo');
  if(!groups.has(group))groups.set(group,[]);groups.get(group).push(r);
 }
 return [...groups].sort(([a],[b])=>a.localeCompare(b,'pt-BR',{numeric:true}));
}
export function groupedWeekGrid(data,days,rows,renderActivity=boardActivity,{headerExtra=()=>'',interactive=false,waiting=[],addAction=()=>''}={}){
 const groups=boardGroupRows(data,rows,days,waiting), dayTitle=d=>h(new Date(d+'T12:00:00').toLocaleDateString('pt-BR',{weekday:'long'}));
 const grid=`--days:${days.length}`;
 return `<div class="weekly-group-grid" style="${grid}"><div class="weekly-group-header weekly-group-row"><div class="weekly-group-label">Grupo</div>${days.map(d=>`<header class="weekly-group-date${d===data.today?' is-today':''}"><strong>${dayTitle(d)}</strong><small>${date(d).slice(0,5)}${d===data.today?' · Hoje':''}</small>${headerExtra(d)}</header>`).join('')}</div>${(groups.length?groups:[['Sem programação',[]]]).map(([name,items])=>`<section class="weekly-group-row weekly-group-body" data-board-group="${h(name)}"><div class="weekly-group-label"><strong>${h(name)}</strong><small>${new Set(items.map(r=>r.cc?r.order:r.fleet)).size} ${name==='Centro de custo'?'ordens':'frotas'}</small></div>${days.map(d=>`<div class="weekly-group-cell" data-board-day="${h(d)}"${interactive?` data-routine-day="${h(d)}"`:''}><div class="weekly-fleet-list">${fleetDayCards(data,items,d,renderActivity)||'<p class="weekly-empty">Sem programação</p>'}</div></div>`).join('')}</section>`).join('')}${interactive?`<div class="weekly-group-row weekly-group-add"><div class="weekly-group-label">Nova reserva</div>${days.map(d=>`<div>${addAction(d)}</div>`).join('')}</div>`:''}</div>`;
}
export function tvWeeklyBoard(data,days,rows){
 const services=new Map(rows.map(r=>[identity(r),r]));
 const fleets=new Set(rows.filter(r=>!r.cc).map(r=>String(r.fleet)));
 const active=[...services.values()].filter(r=>r.status==='Em andamento').length;
 const closed=[...services.values()].filter(r=>r.status==='Encerrada').length;
 return `<div class="tv-week-board"><div class="weekly-tv-kpis">${[['Frotas programadas',fleets.size],['Atividades na semana',services.size],['Em andamento',active],['Encerradas',closed]].map(([k,v])=>`<div><strong>${v}</strong><small>${k}</small></div>`).join('')}</div>${groupedWeekGrid(data,days,rows)}</div>`;
}
