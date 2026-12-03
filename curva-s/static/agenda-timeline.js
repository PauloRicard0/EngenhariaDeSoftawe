import {dragAttrs} from './agenda-drag.js';
import {esc,add,date,fmt} from './util.js';
import {civilMinute,civilSlots,clockOnDay,officeWindows,personWindows} from './resource-calendar.js';
const h=esc;
const tone=t=>t==='Corretiva'?'corretiva':t==='Preventiva'?'preventiva':'reforma';
const windowList=r=>r.windows?.length?r.windows:[r];
const windowText=(w,day)=>clockOnDay(w.start,day)+'–'+clockOnDay(w.end,day);
export function agendaGroups(rows,data,mode,stays=[]){
 const res=data.config.resources, assets=data.config.equipment;
 const groups=new Map();
 function put(id,title,subtitle,r){if(!groups.has(id))groups.set(id,{id,title,subtitle,rows:[]});if(r)groups.get(id).rows.push(r);}
 if(mode==='box')for(const b of res.boxes)put(b.id,b.name||b.id,`${b.capacity??'—'} vagas`);
 if(mode==='people')for(const p of res.people)put(p.id,p.name||p.id,p.team);
 for(const r of rows){if(mode==='box')put(r.box,res.boxes.find(b=>b.id===r.box)?.name||r.box||'Sem box','',r);else if(mode==='people')for(const id of r.people)put(id,res.people.find(p=>p.id===id)?.name||id,res.people.find(p=>p.id===id)?.team||'',r);else put(r.fleet,r.fleet,assets.find(a=>a.fleet===r.fleet)?.equipment||'',r);}
 for(const s of stays){if(mode==='fleet')put(s.fleet,s.fleet,assets.find(a=>a.fleet===s.fleet)?.equipment||'',null);}
 return [...groups.values()].sort((a,b)=>((mode==='people'?String(a.subtitle||'').localeCompare(String(b.subtitle||''),'pt-BR'):0)||a.title.localeCompare(b.title,'pt-BR',{numeric:true})));
}
export function peakOccupancy(intervals,day){const a=day+'T00:00',b=add(day,1)+'T00:00',rs=intervals.filter(x=>x.start<b&&x.end>a);const pts=[a,...rs.map(x=>x.start>a?x.start:a)];return Math.max(0,...pts.map(t=>new Set(rs.filter(x=>x.start<=t&&t<x.end).map(x=>x.fleet)).size));}
export function timeline(rows,data,days,mode,{daily=false,zoom=1,stays=[],peopleFilter=()=>true,boxFilter=()=>true,works=()=>true,allRows=rows}={}){
 const cfg=data.config, res=cfg.resources;
 const offices=new Map(days.map(d=>[d,officeWindows(cfg.calendar,d)]));
 const roster=new Map(res.people.map(p=>[p.id,new Map(days.map(d=>[d,works(p,d,cfg)?personWindows(p,d,cfg):[]]))]));
 const periods=(g,d)=>mode==='people'?(roster.get(g.id)?.get(d)||[]):offices.get(d);
 const windows=[...offices.values()].flat().concat(
  [...roster].filter(([id])=>peopleFilter(id)).flatMap(([,available])=>[...available.values()].flat()),
  rows.flatMap(r=>windowList(r).map(w=>[civilMinute(w.start,r.day),civilMinute(w.end,r.day)])),
 );
 const lo=windows.length?Math.min(...windows.map(w=>w[0])):0;
 const hi=windows.length?Math.max(...windows.map(w=>w[1])):1440;
 const span=Math.max(1,hi-lo);
 const position=(t,d)=>Math.min(100,Math.max(0,(civilMinute(t,d)-lo)/span*100));
 const groups=agendaGroups(rows,data,mode,stays).filter(g=>mode==='people'?peopleFilter(g.id):mode==='box'?boxFilter(g.id):true);
 const detail=r=>r.type==='Reforma'?`data-routine="inspect-reform" data-fleet="${h(r.fleet)}" data-activity="${h(r.id||'')}"`:`data-routine="inspect-order" data-id="${h(r.order)}" data-stage-index="${r.stageIndex}"`;
 const isPlanner=data.grants.includes('plan');
 const teamName=id=>res.teams?.find(t=>t.id===id)?.name||id||'Sem equipe';
 const statusTone=r=>r.status==='Encerrada'?'is-done':r.status==='Em andamento'?'is-active':r.status==='Programada'||r.status==='Não iniciada'?'is-planned':'';
 const bar=(r,w)=>{const x=position(w.start,r.day),y=position(w.end,r.day);return `<button type="button" class="agenda-bar ${tone(r.type)} ${statusTone(r)} ${r.rolling&&!r.historical&&r.status==='Em andamento'||r.unresolved?'is-saldo':''}" style="left:${x}%;width:${Math.max(.6,y-x)}%" ${detail(r)} ${dragAttrs(r,data)} title="${h(r.fleet+' · '+r.status+' · '+r.type+' · '+r.name+' · '+windowText(w,r.day))}">${r.type==='Reforma'&&data.operational_agenda?.entries?.[r.fleet]?.pinned?'Fixa · ':''}${daily?`${h(mode==='fleet'?r.name||r.fleet:r.fleet)}`:`<small class="agenda-window">${h(windowText(w,r.day))}</small><b class="agenda-work-label">${h(mode==='fleet'?r.name||r.fleet:r.fleet+' · '+(r.name||''))}</b><small class="agenda-work-state">${h(r.status||'Programada')}</small>`}</button>`;};
 const stamp=m=>`${String(Math.floor(m/60)).padStart(2,'0')}:${String(m%60).padStart(2,'0')}`;
 const free=(g,d)=>{
  if(!daily||mode!=='people'||data.scope||!isPlanner||!data.operational_agenda?.enabled||d<data.today)return '';
  const booked=allRows.filter(r=>r.day===d&&r.people.includes(g.id)).flatMap(windowList);
  const busy=civilSlots(booked,d,d).map(w=>[civilMinute(w.start,d),civilMinute(w.end,d)]).sort((a,b)=>a[0]-b[0]);
  const freePeriods=[];
  for(const [start,end] of periods(g,d)){
   let next=start;
   for(const [lower,upper] of busy){
    if(upper<=next||lower>=end)continue;
    if(lower>next)freePeriods.push([next,lower]);
    next=Math.max(next,upper);
    if(next>=end)break;
   }
   if(next<end)freePeriods.push([next,end]);
  }
  return freePeriods.filter(([a,b])=>b-a>=30).map(([a,b])=>`<button type="button" class="agenda-free-window" data-routine="new" data-day="${h(d)}" data-person="${h(g.id)}" data-time="${stamp(a)}" style="left:${(a-lo)/span*100}%;width:${(b-a)/span*100}%" title="Janela nominal ${stamp(a)}–${stamp(b)}; valide box e equipe">Consultar janela</button>`).join('');
 };
 const breaks=(g,d)=>{
  const boundaries=[lo,...periods(g,d).flat(),hi];
  const gaps=[];
  for(let i=0;i<boundaries.length;i+=2){
   const a=boundaries[i],b=boundaries[i+1];
   if(b>a)gaps.push(`<span class="agenda-break" style="left:${(a-lo)/span*100}%;width:${(b-a)/span*100}%" title="Fora da jornada · ${stamp(a)}–${stamp(b)}"></span>`);
  }
  return gaps.join('');
 };
 const dayWidth=Math.max(300,Math.ceil(span/60)*34);
 const grid=`--hour-width:${6000/span}%;--agenda-cols:${days.length};--agenda-width:${Math.round((daily?dayWidth:Math.max(180,900/days.length))*zoom)}px`;
 const holds=[...stays,...(data.routine_orders||[]).flatMap(o=>o.stages.filter(s=>s.status!=='Cancelada').map(s=>({...s,fleet:o.fleet,type:o.type})))];
 const compact=groups.map(g=>{
  const items=g.rows.filter(r=>days.includes(r.day)).sort((a,b)=>a.start.localeCompare(b.start));
  if(!items.length)return '';
  return `<section><h4>${h(g.title)}</h4>${items.map(r=>`<button type="button" ${detail(r)}><strong>${h(r.fleet)} · ${h(r.name||r.type)}</strong><span>${date(r.day)} · ${h(windowList(r).map(w=>windowText(w,r.day)).join(' / '))} · ${h(r.status||'Programada')}</span></button>`).join('')}</section>`;
 }).join('');
 return `${daily?'':`<details class="agenda-touch-list"><summary>Consultar reservas em lista</summary>${compact||'<p>Sem reservas no recorte.</p>'}</details>`}<div class="agenda-timeline-scroll" tabindex="0" aria-label="Linha do tempo da programação"><div class="agenda-timeline ${daily?'daily':'weekly-cards'}" style="${grid}"><div class="agenda-line agenda-head"><div class="agenda-label">${mode==='box'?'BOX':mode==='people'?'EXECUTANTE':'FROTA'}</div>${days.map(d=>`<div class="agenda-date ${d===data.today?'agenda-today':''}" data-routine-day="${h(d)}"><b>${h(new Date(d+'T12:00:00').toLocaleDateString('pt-BR',{weekday:'short'}))} ${date(d).slice(0,5)}</b>${daily?`<div class="agenda-hours">${Array.from({length:Math.floor(span/60)+1},(_,i)=>`<span style="left:${i*60/span*100}%">${String(Math.floor((lo+i*60)/60)).padStart(2,'0')}:${String((lo+i*60)%60).padStart(2,'0')}</span>`).join('')}</div>`:''}</div>`).join('')}</div>${groups.map((g,i)=>`${mode==='people'&&(i===0||groups[i-1].subtitle!==g.subtitle)?`<div class="agenda-team-band"><b>${h(teamName(g.subtitle))}</b></div>`:''}<div class="agenda-line"><div class="agenda-label"><b title="${h(g.title)}">${h(g.title)}</b><small>${h(mode==='people'?teamName(g.subtitle):g.subtitle)}</small></div>${days.map(d=>{const rs=g.rows.filter(r=>r.day===d),p=res.people.find(p=>p.id===g.id),off=mode==='people'&&p&&!periods(g,d).length;const hs=holds.filter(s=>(mode==='box'?s.box===g.id:mode==='fleet'?s.fleet===g.id:false)&&s.start<add(d,1)+'T00:00'&&s.end>d+'T00:00');const peak=mode==='box'?peakOccupancy(hs,d):0;const cap=res.boxes.find(b=>b.id===g.id)?.capacity;const tracks=[];for(const {r,w} of rs.flatMap(r=>windowList(r).map(w=>({r,w}))).sort((a,b)=>a.w.start.localeCompare(b.w.start))){let lane=tracks.find(t=>t.at(-1).w.end<=w.start);if(!lane){lane=[];tracks.push(lane);}lane.push({r,w});}return `<div class="agenda-cell ${d===data.today?'agenda-cell-today':''} ${off?'off':''}" data-routine-day="${h(d)}">${mode==='box'?`<div class="agenda-peak ${cap&&peak>=cap?'full':''}">Pico visível ${peak}/${cap??'—'}</div>`:''}${off?'<small>Fora da escala</small>':''}${hs.length&&(mode==='fleet'||mode==='box')?'<small class="agenda-hold">Permanência reservada</small>':''}${(daily&&mode==='people'?[...(tracks.length?tracks:[[]])]:tracks).map((track,i)=>`<div class="agenda-track">${daily?breaks(g,d):''}${i===0?free(g,d):''}${track.map(({r,w})=>bar(r,w)).join('')}</div>`).join('')}${daily&&rs.length?`<div class="agenda-day-items">${rs.map(r=>`<button type="button" ${detail(r)}><strong>${h(r.fleet)} · ${h(r.name||r.type)}</strong><small>${h(windowList(r).map(w=>windowText(w,r.day)).join(' / '))} · ${h(r.status||'Programada')}</small></button>`).join('')}</div>`:''}${!daily&&!rs.length&&!hs.length&&!off?(isPlanner&&data.operational_agenda?.enabled&&d>=data.today?`<button type="button" class="agenda-empty-add" data-routine="new" data-day="${h(d)}" aria-label="Consultar reserva para ${h(d)}" title="Consultar reserva nesta data; disponibilidade sujeita à validação">+ Programar</button>`:'<span class="agenda-empty">—</span>'):''}</div>`;}).join('')}</div>`).join('')||'<p class="empty">Nenhuma reserva no recorte. Use Adicionar equipamento para programar.</p>'}</div></div>`;
}
