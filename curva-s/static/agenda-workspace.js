import {equipmentName,missingEquipmentName} from './fleet-identity.js';
import {groupedWeekGrid} from './weekly-fleet-board.js';
// Read-only projections of the operational agenda. No physical admission or baseline mutation.
import {esc,add,date,fmt} from './util.js';
import {adherenceRows} from './agenda-adherence.js';
import {activeImpediments} from './agenda-intelligence.js';
import {civilMinute,civilSlots,personWindows} from './resource-calendar.js';
const h=esc;
const hours=n=>`${fmt(n,1)} h`;
const pct=(n,d)=>d?Math.round(n/d*100):null;
const identity=r=>r.type==='Reforma'?`r:${r.id}`:`o:${r.order}:${r.stageIndex}`;
export function waitingReforms(data,week,filters={}){
 if(!data.operational_agenda?.enabled||filters.type&&filters.type!=='Todas'&&filters.type!=='Reforma')return [];
 const nextWeek=add(week,7);
 const teams=filters.team?new Map(data.config.resources.people.map(person=>[person.id,person.team])):null;
 const assets=new Map(data.config.equipment.map(a=>[a.fleet,a])), entries=data.operational_agenda.entries||{}, withdrawn=data.operational_agenda.withdrawn||{}, by=new Map();
 for(const r of data.baseline?.plan?.rows||[]){const a=assets.get(r.fleet);if(!a||a.archived||entries[r.fleet]||withdrawn[r.fleet]?.full||data.actual?.[r.id]?.status==='Encerrada'||!r.start||r.start.slice(0,10)>=nextWeek)continue;
 if(filters.fleet&&r.fleet!==filters.fleet||filters.group&&a.group!==filters.group||filters.klass&&a.class!==filters.klass||filters.sector&&r.sector!==filters.sector||filters.box&&r.box!==filters.box||filters.person&&!r.people?.includes(filters.person)||filters.team&&!r.people?.some(id=>teams.get(id)===filters.team))continue;
 if(!by.has(r.fleet))by.set(r.fleet,{fleet:r.fleet,id:r.id,name:equipmentName(data,r.fleet,r.equipment)||missingEquipmentName,activity:r.activity||r.stage,active:data.actual?.[r.id]?.status==='Em andamento',start:r.start});
 }
 return [...by.values()].sort((a,b)=>a.start.localeCompare(b.start)||a.fleet.localeCompare(b.fleet,'pt-BR',{numeric:true}));
}
export function agendaSummary(data,week,rows,cap,boxes,now,waiting){
 const capacity=cap.reduce((n,t)=>n+t.capacity,0),used=cap.reduce((n,t)=>n+t.total,0),overlap=cap.reduce((n,t)=>n+(t.overlap||0),0),outside=cap.reduce((n,t)=>n+(t.outside||0),0);
 const due=adherenceRows(data.agenda_commitments||[],week,now,'Todas',data.config.calendar).filter(r=>r.due&&!r.extra),met=due.filter(r=>r.met).length;
 const conflicts=new Map(),targets=new Map();
 function record(fleet,reason,target=null){
  if(!fleet)return;
  if(!conflicts.has(fleet))conflicts.set(fleet,new Set());
  conflicts.get(fleet).add(reason);
  if(!targets.has(fleet))targets.set(fleet,new Map());
  const action=target||{fleet};targets.get(fleet).set(action.order?"o:"+action.order+":"+action.stage:"f:"+fleet,action);
 }
 for(const i of data.operational_agenda?.live_issues||[])record(i.fleet,i.reason||'Revisar reserva');
 for(const e of Object.values(data.operational_agenda?.entries||{}))if(e.unresolved||e.resource_warning)record(e.fleet,e.resource_warning||'Saldo sem janela validada');
 for(const b of boxes)if(b.risk)for(const r of b.due)record(r.fleet,'Entrada prevista em box ocupado: '+(b.name||b.id));
 for(const o of data.routine_orders||[])for(const [index,stage] of o.stages.entries())if(stage.operational_warning||stage.resource_warning)record(o.fleet,stage.name+' · '+(stage.operational_warning||stage.resource_warning),{fleet:o.fleet,order:o.id,stage:index,name:stage.name});
 return {capacity,used,overlap,outside,free:Math.max(0,capacity-used),over:cap.reduce((n,t)=>n+(t.excess||0),0)||Math.max(0,used-capacity),load:pct(used,capacity),due:due.length,met,adherence:pct(met,due.length),conflictRows:[...conflicts].map(([fleet,reasons])=>({fleet,reasons:[...reasons],targets:[...targets.get(fleet).values()]})),conflicts:conflicts.size,services:new Set(rows.map(identity)).size,waiting,occupied:boxes.reduce((n,b)=>n+b.confirmed.length,0),slots:boxes.reduce((n,b)=>n+Number(b.capacity),0),queue:new Set(boxes.flatMap(b=>b.queue)).size,impediments:activeImpediments(data).length};
}
// Capacity is based on the calendar and selected personnel, not the number of cards.
// Count distinct reserved minutes per person within working shifts; report overlap separately.
export function crewCapacity(rosters,limit){
 const events=[];
 for(const shifts of rosters)for(const [a,b] of shifts)events.push([a,1],[b,-1]);
 let active=0,previous=0,minutes=0;
 for(const [clock,change] of events.sort((a,b)=>a[0]-b[0])){
  minutes+=(clock-previous)*Math.min(limit,active);
  active+=change;previous=clock;
 }
 return minutes/60;
}
export function reservationsByPerson(rows){
 const index=new Map();
 for(const row of rows){
  for(const id of new Set(row.people)){
   if(!index.has(id))index.set(id,new Map());
   const days=index.get(id);
   if(!days.has(row.day))days.set(row.day,[]);
   days.get(row.day).push(row);
  }
 }
 return index;
}
export function occupancyDay(data,day,rows,works,personIds=null){
 const {teams,people}=data.config.resources;
 const eligible=people.filter(p=>!personIds||personIds.has(p.id));
 const teamEvents=new Map();
 const teamRosters=new Map(teams.map(t=>[t.id,[]]));
 const perPerson=new Map(); let capacity=0,used=0,overlap=0,outside=0;
 const assigned=reservationsByPerson(rows.filter(r=>r.day===day));
 for(const p of eligible){
  const shifts=works(p,day,data.config)?personWindows(p,day,data.config):[];
  teamRosters.get(p.team)?.push(shifts);
  const dayHours=shifts.reduce((n,[a,b])=>n+(b-a)/60,0);
  const windows=(assigned.get(p.id)?.get(day)||[]).flatMap(r=>r.windows?.length?r.windows:[r]);
  const raw=civilSlots(windows,day,day).map(w=>[civilMinute(w.start,day),civilMinute(w.end,day)]);
  let unique=0,total=0;
  for(const [lo,hi] of shifts){let end=lo;for(const [a,b] of raw.map(([a,b])=>[Math.max(lo,a),Math.min(hi,b)]).filter(([a,b])=>b>a).sort((a,b)=>a[0]-b[0])){total+=b-a;const start=Math.max(a,end);
   if(b>start){
    unique+=b-start;
    if(!teamEvents.has(p.team))teamEvents.set(p.team,[]);
    teamEvents.get(p.team).push([start,1],[b,-1]);
   }end=Math.max(end,b);}}
  const v={capacity:dayHours,used:unique/60,overlap:(total-unique)/60,outside:Math.max(0,raw.reduce((n,[a,b])=>n+b-a,0)-total)/60};
  perPerson.set(p.id,v);used+=v.used;overlap+=v.overlap;outside+=v.outside;
 }
 let excess=0;
 for(const t of teams){
  const limit=Math.max(0,Number(t.capacity)||0);
  let active=0,previous=0;
  for(const [time,change] of (teamEvents.get(t.id)||[]).sort((a,b)=>a[0]-b[0])){
   excess+=(time-previous)*Math.max(0,active-limit)/60;
   active+=change;previous=time;
  }
  capacity+=crewCapacity(teamRosters.get(t.id),limit);}
 return {capacity,used:used-excess,excess,overlap,outside,load:pct(used-excess,capacity),perPerson};
}
export function dayLoad(data,day,rows,works,personIds=null){
 if(data.scope)return '';
 const {used,capacity,load,overlap,outside,excess}=occupancyDay(data,day,rows,works,personIds);
 return `<small class="agenda-day-load" title="${personIds?'Equipe visível':'Toda a equipe'} · ${hours(used)} / ${hours(capacity)} HH úteis · todas as reservas dos técnicos · sobreposição ${hours(overlap)} · fora da escala ${hours(outside)}">${load===null?'Sem capacidade':load+'% ocupado'}${excess?' · excedente '+hours(excess):''}${overlap||outside?' · revisar':''}<i><b class="${load>=95?'high':''}" style="width:${Math.min(100,load||0)}%"></b></i></small>`;
}
export function agendaKpis(s,mode,restricted){
 const count=n=>restricted?'—':n,hh=n=>restricted?'—':hours(n),percentage=n=>restricted||n===null?'—':n+'%';
 const adherence=['Aderência global da semana',percentage(s.adherence),restricted?'Escopo restrito':`${s.met} de ${s.due} devidos`];
 const cards=mode==='board'?[['Serviços da semana',count(s.services),'Atividades distintas'],['HH reservadas',hh(s.used),'Capacidade '+hh(s.capacity)],['Previsões a organizar',count(s.waiting),'Sem reserva · operação permitida'],adherence]:mode==='days'?[['Boxes em uso',restricted?'—':`${s.occupied} / ${s.slots}`,'Vagas físicas confirmadas'],['Equipes ocupadas',percentage(s.load),'HH reservadas na semana'],['Em fila',count(s.queue),'Demandas aptas visíveis'],['Impedimentos',count(s.impediments),'Registros ativos'],adherence]:[['HH disponíveis',hh(s.capacity),'Capacidade útil semanal'],['HH ocupadas no recorte',hh(s.used),s.load===null?'Sem capacidade':percentage(s.load)+' da capacidade'],['HH livres',hh(s.free),s.over?'Sobrecarga '+hh(s.over):'Saldo de HH · não garante janela'],adherence,['Conflitos globais',count(s.conflicts),'Frotas a revisar']];
 const prioritized=[...cards].sort((a,b)=>Number(b[0]==='Aderência global da semana')-Number(a[0]==='Aderência global da semana'));
 return `<div class="agenda-kpis-new">${prioritized.map(([k,v,n])=>k==='Conflitos globais'&&!restricted&&s.conflicts?`<article class="story-kpi-alert"><details><summary><small>Conflitos globais</small><strong class="red">${h(v)}</strong>Ver frotas e motivos</summary>${(s.conflictRows||[]).map(r=>`<div class="agenda-conflict-item">${(r.targets||[{fleet:r.fleet}]).map(target=>`<button type="button" class="btn secondary btn-compact" ${target.order?`data-routine="inspect-order" data-id="${h(target.order)}" data-stage-index="${h(target.stage)}"`:`data-routine="inspect-reform" data-fleet="${h(r.fleet)}"`}>Frota ${h(r.fleet)}${target.name?' · '+h(target.name):''} · consultar</button>`).join('')}<p>${r.reasons.map(h).join('<br>')}</p></div>`).join('')}</details></article>`:`<article class="${k===adherence[0]?'story-kpi-primary':''}"><small>${h(k)}</small><strong>${h(v)}</strong><span>${h(n)}</span>${k==='HH ocupadas no recorte'&&!restricted&&s.load!=null?`<progress aria-label="Capacidade ocupada" value="${Math.min(s.load,100)}" max="100"></progress>`:''}</article>`).join('')}</div><small class="agenda-kpi-note">${!restricted&&(s.overlap||s.outside)?`Atenção: ${hours(s.overlap)} sobrepostas · ${hours(s.outside)} fora da jornada/escala. `:''}${restricted?'Totais globais ocultos por escopo.':'HH dos técnicos no recorte, contando todas as suas reservas; aderência e conflitos globais. Capacidade pelo calendário, escala, ausências e limite da equipe.'}</small>`;
}
export function categoryLegend(){return '<div class="agenda-category-legend"><span data-category="reforma">Reforma</span><span data-category="corretiva">Corretiva</span><span data-category="preventiva">Preventiva</span><span data-category="cc">Centro de custo</span><span data-category="saldo">Saldo / atraso / conflito</span></div>';}
export function weeklyBoard(data,days,rows,waiting,all,works,card,personIds=null){
 const plan=data.grants.includes('plan');
 return `${waiting.length?`<details class="weekly-waiting"><summary>Previsões a organizar · ${waiting.length} frotas</summary><p class="panel-copy">Estas reformas podem operar com recursos válidos mesmo sem reserva. Reservar uma janela organiza somente a previsão.</p><div class="weekly-waiting-list">${waiting.map(r=>`<button class="agenda-wait-card" data-routine="${plan?'waiting-reform':'inspect-reform'}" data-fleet="${h(r.fleet)}" data-activity="${h(r.id)}" ${plan?`draggable="true" data-drag-waiting="${h(r.fleet)}"`:''}><b>${h(r.fleet)}</b><small>${h(r.name)} · ${h(r.activity)}</small>${r.active?'<small>Saldo em andamento</small>':''}</button>`).join('')}</div></details>`:''}<div class="agenda-kanban-scroll">${groupedWeekGrid(data,days,rows,card,{interactive:plan,waiting,headerExtra:d=>dayLoad(data,d,all,works,personIds),addAction:d=>d>=data.today?`<button class="agenda-empty-add" data-routine="new" data-day="${h(d)}">+ Reservar horário</button>`:''})}</div>`;
}
export function resourceRail(boxes,data){
 return `<aside class="agenda-resource-rail"><h3>Recursos e filas</h3><small>Ocupação física confirmada</small>${boxes.map(b=>`<div class="agenda-box-meter"><b>${h(b.name)}</b><span>${b.confirmed.length}/${b.capacity}</span><i><b style="width:${Math.min(100,b.confirmed.length/Math.max(1,b.capacity)*100)}%"></b></i></div>`).join('')||'<p class="panel-copy">Sem boxes cadastrados.</p>'}<h4>Próximas entradas e filas</h4>${boxes.flatMap(b=>b.queueDetails.map(q=>({...q,box:b.name}))).map(q=>`<button class="agenda-rail-item" data-routine="inspect-reform" data-fleet="${h(q.fleet)}"><b>${h(q.fleet)} · ${h(q.box)}</b><small>${q.hours==null?'Tempo não registrado':hours(q.hours)+' corridas'} · ${h(q.reason)}</small></button>`).join('')}${boxes.filter(b=>b.next).map(b=>`<div class="agenda-rail-item"><b>${h(b.next.fleet)} · ${h(b.name)}</b><small>${date(b.next.start)} ${h(b.next.start.slice(11,16))} · ${h(b.next.type)}</small></div>`).join('')}${data.scope?'<small>Visão restrita.</small>':''}</aside>`;
}
