import {dateKey,natural,esc,fmt,date} from './util.js';
import {VERDICTS,verdict,deviationTone,DEFAULT_TARGETS} from './follow-up.js';

// Dates come exclusively from the approved plan. A fleet starts once and finishes only
// when all scoped steps have a valid completion. Never equate reservations with execution.
export function groupPerformance(rows,approved,{today,isDone,isStarted,positions={},queued=[]}){
 const refs=new Map(approved.map(r=>[r.id,r])), fleets=new Map(), queue=new Set(queued), groups=new Map();
 for(const r of rows){if(!fleets.has(r.fleet))fleets.set(r.fleet,[]);fleets.get(r.fleet).push(r);}
 for(const [fleet,steps] of fleets){
  const group=steps[0].group||'Sem grupo', base=steps.map(r=>refs.get(r.id)), starts=base.map(r=>dateKey(r?.start)).filter(Boolean).sort(), ends=base.map(r=>dateKey(r?.end)).filter(Boolean).sort();
  const covered=starts.length===steps.length&&ends.length===steps.length;
  const completedSteps=steps.filter(r=>isDone(r)).length;
  const start=covered?starts[0]:'', end=covered?ends.at(-1):'', done=completedSteps===steps.length, started=completedSteps>0||steps.some(r=>isStarted(r));
  const actualStarts=steps.filter(r=>isStarted(r)||isDone(r)).map(r=>dateKey(r.actual_start)).filter(Boolean).sort();
  const actualEnd=done?steps.map(r=>dateKey(r.actual_end)).sort().at(-1)||'':'';
  const item={fleet,group,equipment:steps[0].equipment||'',start,end,actualStart:actualStarts[0]||'',actualEnd,started,done,
   startDue:!!start&&start<=today,endDue:!!end&&end<=today,missingStart:!!start&&start<=today&&!started,missingEnd:!!end&&end<=today&&!done};
  const g=groups.get(group)||{name:group,items:[],total:0,started:0,done:0,startDue:0,endDue:0,missingStart:0,missingEnd:0,startedWithoutRef:0,doneWithoutRef:0,startCoverage:0,endCoverage:0,occupied:0,queued:0,steps:0,completedSteps:0};
  g.items.push(item);g.total++;g.steps+=steps.length;g.completedSteps+=completedSteps;
  for(const key of ['started','done','startDue','endDue','missingStart','missingEnd'])g[key]+=Number(item[key]);
  g.startCoverage+=Number(!!start);g.endCoverage+=Number(!!end);g.startedWithoutRef+=Number(started&&!start);g.doneWithoutRef+=Number(done&&!end);
  g.occupied+=Number(!!positions?.[fleet]?.box&&!positions?.[fleet]?.inferred);g.queued+=Number(queue.has(fleet));groups.set(group,g);
 }
 return [...groups.values()].map(g=>({...g,start:g.startCoverage===g.total?g.items.map(i=>i.start).sort()[0]||'':'',end:g.endCoverage===g.total?g.items.map(i=>i.end).sort().at(-1):'',
  startGap:g.startCoverage===g.total?g.started-g.startDue:null,endGap:g.endCoverage===g.total?g.done-g.endDue:null,
  items:g.items.sort((a,b)=>Number(b.missingStart||b.missingEnd)-Number(a.missingStart||a.missingEnd)|| (a.start||'9999').localeCompare(b.start||'9999')||natural.compare(a.fleet,b.fleet))})).sort((a,b)=>b.missingStart+b.missingEnd-a.missingStart-a.missingEnd||natural.compare(a.name,b.name));
}
const signed=n=>n==null?'—':(n>0?'+':'')+fmt(n,0);
const tone=n=>n==null?'muted':n<0?'red':n>0?'green':'';
export function groupPhysical(item,targets=DEFAULT_TARGETS){
 if(!(item?.denominator>0))return '<span class="muted">Sem base física comparável</span>';
 const p=item.planned_hours/item.denominator*100,a=item.realized_hours/item.denominator*100,gap=a-p, state=VERDICTS[verdict(gap,(item.stale_behind_hours||0)/item.denominator*100,targets)];
 return `<div class="group-physical-values"><span><small>Planejado</small><b class="blue">${fmt(p,1)}%</b></span><span><small>Realizado</small><b class="green">${fmt(a,1)}%</b></span><span><small>Desvio físico</small><b class="${deviationTone(gap,targets)}">${gap>0?'+':''}${fmt(gap,1)} p.p.</b></span></div><div class="group-physical-bars" aria-hidden="true"><i class="exec-start" style="width:${Math.max(0,Math.min(100,p))}%"></i><i class="exec-done" style="width:${Math.max(0,Math.min(100,a))}%"></i></div><small class="${state.tone}">${state.label}</small>`;
}
// Visão comparativa: uma escala comum e o zero explícito; não confundir ausência de plano com zero.
export function groupDeviationChart(groups){
 const values=groups.flatMap(g=>[g.startGap,g.endGap]).filter(v=>v!=null), max=Math.max(1,...values.map(Math.abs));
 const bar=(v,label)=>v==null?`<div class="story-diverging-cell"><span class="story-diverging-empty">Sem base</span></div>`:`<div class="story-diverging-cell" title="${label}: ${signed(v)} frota(s)"><div class="story-diverging-track" aria-hidden="true"><i class="${v<0?'negative':'positive'}" style="${v<0?'right':'left'}:50%;width:${Math.abs(v)/max*50}%"></i></div><b class="${tone(v)}">${signed(v)}</b></div>`;
 return `<section class="story-group-compare"><header><h3>Desvio líquido por grupo</h3><small>Frotas · realizado − plano · mesma escala (±${max})</small></header><div class="story-diverging-head"><span>Grupo</span><span>Início</span><span>Término</span></div>${groups.map(g=>`<div class="story-diverging-row"><strong>${esc(g.name)}${g.missingEnd?`<small class="group-pending-count">${g.missingEnd} ${g.missingEnd===1?'entrega pendente':'entregas pendentes'}</small>`:''}</strong>${bar(g.startGap,'Início')}${bar(g.endGap,'Término')}</div>`).join('')}<p class="story-note">As pendências individuais continuam visíveis nos cartões, mesmo com desvio líquido zero.</p></section>`;
}
export function groupPerformanceCards(groups,{owner=()=>'',tv=false,canFleet=false,canCurve=false}={}){
 const cell=(label,value,cls='')=>`<span><small>${label}</small><b class="${cls}">${value}</b></span>`;
 const dates=(p,a)=>`${date(p)} <small>${date(a)}</small>`;
 return `${!tv&&groups.length?groupDeviationChart(groups):''}<div class="group-performance-grid">${groups.map(g=>`<article class="exec-group group-performance-card"><header><div><h3>${tv?esc(g.name):`<button type="button" class="group-name-link" data-action="executive-group" data-id="${esc(g.name)}">${esc(g.name)}</button>`}</h3>${owner(g.name)?`<small>${esc(owner(g.name))}</small>`:''}</div><div class="group-total"><strong>${fmt(g.total,0)}</strong><small>Frotas</small></div></header><div class="group-plan-dates">${cell('Início aprovado',date(g.start))}${cell('Término aprovado',date(g.end))}</div><div class="group-count-grid"><div class="group-count-head"><span>Até hoje</span><span>Plano</span><span>Real</span><span>Desvio</span></div>${[['Iniciadas',g.startDue,g.started,g.startGap],['Concluídas',g.endDue,g.done,g.endGap]].map(([label,p,a,d])=>`<div><span>${label}</span><b class="blue">${p}</b><b>${a}</b><b class="${tone(d)}">${signed(d)}</b></div>`).join('')}</div><div class="group-missing"><span class="${g.missingStart?'red':''}"><b>${g.missingStart}</b> inícios pendentes</span><span class="${g.missingEnd?'red':''}"><b>${g.missingEnd}</b> términos pendentes</span></div>${g.startCoverage!==g.total||g.endCoverage!==g.total?`<small class="amber">Cobertura: ${g.startCoverage}/${g.total} inícios · ${g.endCoverage}/${g.total} términos aprovados</small>`:''}<div class="group-physical" data-group-physical="${esc(g.name)}"><small>Calculando avanço físico…</small></div><footer><span>${g.completedSteps}/${g.steps} atividades encerradas</span><span>${g.occupied} no box · ${g.queued} na fila</span></footer>${tv?'':`<div class="group-card-actions">${canCurve?`<button type="button" class="btn secondary" data-action="executive-group-curve" data-id="${esc(g.name)}">Curva S do grupo</button>`:''}</div><details class="group-fleet-details"><summary>Consultar frotas e datas</summary><div class="group-fleet-list">${g.items.map(i=>`<div><div>${canFleet?`<button type="button" class="secondary" data-action="fleet-drawer" data-id="${esc(i.fleet)}">${esc(i.fleet)}</button>`:`<b>${esc(i.fleet)}</b>`}<small class="${i.missingStart||i.missingEnd?'red':''}">${i.done?'Concluída':i.missingStart?'Início pendente':i.missingEnd?'Término pendente':i.started?'Em reforma':'A programar'}</small></div><div><small>Início plano / real</small><b>${dates(i.start,i.actualStart)}</b></div><div><small>Término plano / real</small><b>${dates(i.end,i.actualEnd)}</b></div></div>`).join('')}</div></details>`}</article>`).join('')||'<p class="empty">Nenhum grupo no escopo.</p>'}</div>`;
}

// Weekly physical deviation, not a historical snapshot. Same hours and denominator as Curva S.
export function groupWeeklyMatrix(groups,targets=DEFAULT_TARGETS){
 const entries=Object.entries(groups||{}).filter(([,g])=>g.weekly?.length);if(!entries.length)return '<p class="empty">Sem série física comparável.</p>';
 const dates=entries[0][1].weekly.map(x=>x.cut);
 entries.sort((a,b)=>(a[1].weekly.at(-1)?.deviation_pp??Infinity)-(b[1].weekly.at(-1)?.deviation_pp??Infinity)||natural.compare(a[0],b[0]));
 return `<div class="story-matrix-scroll"><table class="story-matrix"><thead><tr><th scope="col">Grupo</th>${dates.map(d=>`<th scope="col">${date(d).slice(0,5)}</th>`).join('')}</tr></thead><tbody>${entries.map(([name,g])=>`<tr><th scope="row">${esc(name)}</th>${dates.map(d=>{const v=g.weekly.find(x=>x.cut===d)?.deviation_pp;return `<td><span class="story-cell ${v==null?'muted':deviationTone(v,targets)}">${v==null?'—':(v>0?'+':'')+fmt(v,1)}</span></td>`;}).join('')}</tr>`).join('')}</tbody></table></div><p class="story-note">Desvio acumulado em p.p. · últimas seis semanas, com semana atual parcial. Reconstrução pela apropriação física atual, não fotografia histórica.</p>`;
}
export function groupTimeline(groups,today){
 const valid=groups.filter(g=>g.start&&g.end).map(g=>{const starts=g.items.filter(i=>i.started&&i.actualStart).map(i=>i.actualStart).sort();const ends=g.items.filter(i=>i.done&&i.actualEnd).map(i=>i.actualEnd).sort();return {...g,actualStart:starts[0]||'',actualEnd:starts.length?(g.done===g.total?ends.at(-1)||'':today):''};});
 const dates=valid.flatMap(g=>[g.start,g.end,g.actualStart,g.actualEnd]).filter(Boolean);if(!dates.length)return '<p class="empty">Sem grupos com baseline integral.</p>';
 const day=x=>Date.parse(x+'T00:00:00Z')/86400000;const lo=Math.min(...dates.map(day),day(today)),hi=Math.max(...dates.map(day),day(today))+1;const pos=x=>100*(day(x)-lo)/(hi-lo);
 const band=(start,end,cls)=>start&&end&&end>=start?`<i class="${cls}" style="left:${pos(start)}%;width:${pos(end)-pos(start)+100/(hi-lo)}%" title="${date(start)} a ${date(end)}"></i>`:'';
 return `<div class="story-gantt"><div class="story-gantt-legend"><span>${date(new Date(lo*86400000).toISOString().slice(0,10))}</span><span>Corte ${date(today)}</span><span>${date(new Date((hi-1)*86400000).toISOString().slice(0,10))}</span></div>${valid.sort((a,b)=>a.start.localeCompare(b.start)||natural.compare(a.name,b.name)).map(g=>`<div class="story-gantt-row"><div><b>${esc(g.name)}</b><small>${g.done}/${g.total} concluídas · ${g.missingStart} inícios pendentes</small></div><div class="story-gantt-track" aria-label="Plano ${date(g.start)} a ${date(g.end)}; execução ${date(g.actualStart)} a ${date(g.actualEnd)}">${band(g.start,g.end,'story-gantt-plan')}${band(g.actualStart,g.actualEnd,'story-gantt-real')}<i class="story-gantt-cut" style="left:${pos(today)}%"></i></div></div>`).join('')}</div><div class="story-gantt-key"><span><i class="story-key-plan"></i> Plano aprovado</span><span><i class="story-key-real"></i> Período de execução</span></div>${groups.length>valid.length?`<p class="story-note">${groups.length-valid.length} grupo(s) sem cobertura integral — datas não inferidas.</p>`:''}<p class="story-note">Faixas representam janelas do recorte selecionado, não ocupação contínua. Execução aberta vai até o corte; detalhes da agenda e das etapas abaixo.</p>`;
}
