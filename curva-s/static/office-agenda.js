import {releaseEstimates} from './agenda-intelligence.js';
import {esc,add} from './util.js';
import {routineHasPresence} from './physical-actions.js';
import {queueSince,officeTime} from './box-queue.js';
import {queueSourceText} from './reform-queue-ui.js';
// Compare recorded presence with explicit operational reservations only. No mutation, admission or forecast of exit.
export function boxAgenda(data,now){
 const end=add(now.slice(0,10),8)+'T00:00',entries=Object.values(data.operational_agenda?.entries||{}),orders=data.routine_orders||[];
 const presence=new Map();
 for(const [fleet,p] of Object.entries(data.box_positions||{}))if(p.box)presence.set(fleet,{fleet,box:p.box,inferred:!!p.inferred});
 for(const o of orders)for(const s of o.stages||[])if(routineHasPresence(s))presence.set(o.fleet,{fleet:o.fleet,box:s.box,inferred:false});
 const reservations=[];
 if(data.operational_agenda?.enabled)for(const e of entries.filter(e=>!e.unresolved))for(const s of e.stays||[]){
  const rows=(e.rows||[]).filter(r=>r.box===s.box&&r.start<s.end&&r.end>s.start);
  if(rows.length&&rows.every(r=>data.actual?.[r.id]?.status==='Encerrada'))continue;
  reservations.push({...s,fleet:e.fleet,type:'Reforma'});
 }
 for(const o of orders)for(const s of o.stages||[])if((s.status==='Programada'&&!s.dependency_hold)||(s.paused&&s.resume_booked))reservations.push({fleet:o.fleet,box:s.box,start:s.start,end:s.end,type:o.type});
 return (data.config.resources.boxes||[]).filter(b=>Number(b.capacity)>0).map(b=>{
  const visible=[...presence.values()].filter(p=>p.box===b.id),confirmed=visible.filter(p=>!p.inferred),suggested=visible.filter(p=>p.inferred);
  const overdue=(data.box_queue?.[b.id]||[]).filter(q=>q.late===true&&presence.get(q.fleet)?.box!==b.id);
  const released=data.box_pressure?(data.box_pressure[b.id]?.waiting||[]):overdue.filter(q=>q.ready);
  const waiting=new Map(released.map(q=>[q.fleet,q]));
  const queue=[...waiting.keys()];
  const details=new Map(overdue.filter(q=>!q.ready).map(q=>[q.fleet,q]));
  for(const [fleet,item] of waiting)details.set(fleet,item);
  const queueDetails=[...details.values()].map(q=>{
   const since=queueSince(q);
   const hours=since?Math.max(0,(officeTime(now)-officeTime(since))/3600000):null;
   const reason=q.awaiting_entry?'Aguardando confirmação de entrada':q.entry_reason||(!waiting.has(q.fleet)?'Predecessora pendente':q.can_enter?'Entrada liberada':'Revisar admissão');
   return {fleet:q.fleet,hours:Number.isFinite(hours)?hours:null,reason,source:queueSourceText(q),blocked:q.queue_state==='blocked'||!waiting.has(q.fleet)};
  });
  const upcoming=reservations.filter(s=>s.box===b.id&&s.start<end&&presence.get(s.fleet)?.box!==b.id).sort((a,z)=>a.start.localeCompare(z.start));
  const next=upcoming[0]||null, due=upcoming.filter(s=>s.start<=now);
  const risk=!!due.length&&confirmed.length>=b.capacity;
  return {id:b.id,name:b.name||b.id,capacity:b.capacity,confirmed,suggested,queue,queueDetails,next,due,risk};
 });
}
export function officeAgendaPanel(data,context='office'){
 const now=new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Sao_Paulo',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23'}).format(new Date()).replace(' ','T');
 const releases=releaseEstimates(data,now);const boxes=boxAgenda(data,now),risks=boxes.filter(b=>b.risk),stamp=v=>v?esc(v.slice(8,10)+'/'+v.slice(5,7)+' '+v.slice(11,16)):'—';
 const canWeek=data.pages?.includes('week'),canOffice=data.pages?.includes('office');
 return `<section class="panel integration-panel"><div class="panel-head"><div><h2>Agenda × oficina ao vivo</h2><p class="panel-copy">${risks.length} box(es) com entrada devida e capacidade confirmada ocupada · reservas até os próximos 7 dias</p></div>${context==='office'&&canWeek?'<a class="btn secondary" href="#week">Abrir agenda</a>':context==='agenda'&&canOffice?'<a class="btn secondary" href="#office">Abrir oficina</a>':''}</div><p class="integration-note">${data.scope?'Visão restrita: os totais podem omitir frotas. ':''}${!data.operational_agenda?.enabled?'Agenda independente desativada: a reforma aprovada não aparece como reserva operacional. ':''}Posições sugeridas não contam como entradas confirmadas. A próxima reserva não é garantia de vaga nem previsão de saída.</p><div class="integration-scroll"><table class="integration-table"><thead><tr><th>Box</th><th>Ocupação registrada</th><th>Fila e impedimentos</th><th>Próxima reserva</th><th>Liberação estimada</th><th>Ação</th></tr></thead><tbody>${boxes.map(b=>`<tr><td><b>${esc(b.name)}</b></td><td><b>${b.confirmed.length}/${b.capacity}</b>${b.suggested.length?' · '+b.suggested.length+' sug.':''}<small>${esc(b.confirmed.map(p=>p.fleet).join(' · ')||'Sem entrada confirmada')}</small></td><td><b>${b.queue.length}</b> em espera · ${b.queueDetails.filter(q=>q.blocked).length} com liberação pendente${b.queueDetails.map(q=>`<small><b>${esc(q.fleet)}</b> · ${esc(q.reason)} · ${esc(q.source)}${q.hours===null?'':` · <span class="queue-age ${q.hours>=48?'queue-age-critical':q.hours>=24?'queue-age-warning':''}">${q.hours>=24?(q.hours/24).toLocaleString('pt-BR',{maximumFractionDigits:1})+' d':Math.floor(q.hours)+' h'} corridas</span>`}</small>`).join('')}</td><td>${b.next?`<b>${esc(b.next.fleet)}</b> · ${esc(b.next.type)}<small>${stamp(b.next.start)}${b.due.length?' · '+b.due.length+' entrada(s) devida(s)':''}</small>`:'—'}${b.risk?'<small class="integration-risk">Capacidade ocupada · revisar entrada</small>':''}</td><td>${releases.filter(x=>x.box===b.id).map(x=>`<small><b>${esc(x.fleet)}</b> · ${x.end?stamp(x.end):'Indeterminada'}<br>${esc(x.reason)}</small>`).join('')||'—'}</td><td>${context==='office'&&canWeek?`<button class="btn secondary" data-action="agenda-box-focus" data-id="${esc(b.id)}" data-day="${esc(b.next?.start?.slice(0,10)||data.today)}">Ver agenda</button>`:context==='agenda'&&canOffice?`<button class="btn secondary" data-action="agenda-office-focus" data-id="${esc(b.id)}">Ver box</button>`:'—'}</td></tr>`).join('')}</tbody></table></div></section>`;
}
