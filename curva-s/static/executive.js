import {dateKey,monday,add,natural} from './util.js';
import {completedFleets} from './completed.js';

// All lifecycle metrics count whole fleets, never filtered fragments of their steps.
export function executiveSummary(rows,{isDone,isStarted,isDue,isLate,planIds,today,impediments=[],queued=[],positions={}}){
 const fleets=new Map();
 for(const row of rows){if(!fleets.has(row.fleet))fleets.set(row.fleet,[]);fleets.get(row.fleet).push(row);}
 const complete=completedFleets(rows.map(r=>({...r,end:planIds.has(r.id)?r.end:''})),isDone);
 const completed=new Map(complete.map(r=>[r.fleet,r]));
 const groups=new Map(), entries=[];
 for(const [fleet,steps] of fleets){
  const group=steps[0].group||'Sem grupo', completion=completed.get(fleet),
   planned=steps.every(r=>planIds.has(r.id)&&r.end)?steps.map(r=>r.end).sort().at(-1):'',
   state=completion?'finished':steps.some(r=>isDone(r)||isStarted(r))?'running':'pending';
  const entry={fleet,group,equipment:steps[0].equipment,state,planned,actual:completion?.end||'',due:!!planned&&steps.every(isDue),late:steps.some(r=>planIds.has(r.id)&&isLate(r))};
  entries.push(entry);
  const g=groups.get(group)||{name:group,total:0,finished:0,running:0,pending:0};g.total++;g[state]++;groups.set(group,g);
 }
 const total=entries.length,finished=complete.length,running=entries.filter(r=>r.state==='running').length;
 const onTime=complete.filter(r=>r.timing==='on-time').length, late=complete.filter(r=>r.timing==='late').length;
 const starts=entries.flatMap(r=>[dateKey(r.planned),dateKey(r.actual)]).filter(Boolean).sort();
 const first=starts.length?monday([today,...starts].sort()[0]):monday(today), last=monday([today,...starts].sort().at(-1));
 const weekly=[]; // Actual series ends at today's week, not at the planned finish.
 for(let w=first;w<=last;w=add(w,7)){
  const end=add(w,6);
  weekly.push({week:w,planned:entries.filter(r=>r.planned&&dateKey(r.planned)<=end).length,
   actual:w<=today?entries.filter(r=>r.actual&&dateKey(r.actual)<=end).length:null});
 }
 const selected=new Set(entries.map(r=>r.fleet));
 return {entries,total,finished,running,pending:total-finished-running,due:entries.filter(r=>r.due).length,
  plannedCoverage:entries.filter(r=>r.planned).length,steps:rows.length,stepsDone:rows.filter(isDone).length,
  onTime,late,unknown:finished-onTime-late,groups:[...groups.values()].sort((a,b)=>natural.compare(a.name,b.name)),weekly,
  delayed:entries.filter(r=>r.late).length,impeded:new Set(impediments.filter(f=>selected.has(f))).size,
  queued:new Set(queued.filter(f=>selected.has(f))).size,
  occupied:Object.entries(positions).filter(([f,p])=>selected.has(f)&&p?.box&&!p.inferred).length};
}

// Contagens diárias de entregas completas, independentes do peso físico das etapas.
// O corte do gráfico é a data (fim do dia planejado); o realizado já vem limitado ao apontamento válido.
export function deliverySeries(entries,today){
 const planned=Object.create(null),real=Object.create(null);
 for(const r of entries){
  const p=dateKey(r.planned),a=dateKey(r.actual);
  if(p)planned[p]=(planned[p]||0)+1;
  if(a&&a<=today)real[a]=(real[a]||0)+1;
 }
 // Ponto inicial zero, inclusive quando a primeira entrega ocorre na primeira data.
 const first=[today,...Object.keys(planned),...Object.keys(real)].sort()[0];
 planned[add(first,-1)]=0;
 return {planned,real,denominator:entries.length,coverage:entries.filter(r=>r.planned).length};
}

export function deliveryGroupsAt(entries,day,today){
 if(day>today)return null;
 const groups=new Map();
 for(const r of entries){
  const g=groups.get(r.group)||{name:r.group,planned:0,actual:0,missing:0,withoutPlan:0};
  const p=dateKey(r.planned),a=dateKey(r.actual),delivered=!!a&&a<=day;
  if(p&&p<=day){g.planned++;if(!delivered)g.missing++;}
  if(delivered)g.actual++;
  if(!p)g.withoutPlan++;
  groups.set(r.group,g);
 }
 return [...groups.values()].map(g=>({...g,deficit:Math.max(0,g.planned-g.actual)}))
  .filter(g=>g.deficit||g.missing).sort((a,b)=>b.deficit-a.deficit||b.missing-a.missing||natural.compare(a.name,b.name));
}

// Weekly commitments are planned cohorts, not net delivery counts.
export function deliveryPeriod(entries,start,end,today){
 const inPeriod=d=>!!d&&dateKey(d)>=start&&dateKey(d)<=end;
 const validActual=r=>!!r.actual&&dateKey(r.actual)<=today;
 const commitments=entries.filter(r=>inPeriod(r.planned)).map(r=>({...r,actual:validActual(r)?r.actual:''})).sort((a,b)=>a.planned.localeCompare(b.planned)||natural.compare(a.fleet,b.fleet));
 const completed=entries.filter(r=>validActual(r)&&inPeriod(r.actual)).sort((a,b)=>a.actual.localeCompare(b.actual)||natural.compare(a.fleet,b.fleet));
 return {commitments,completed,planned:commitments.length,delivered:completed.length,pending:commitments.filter(r=>!r.actual).length,overdue:commitments.filter(r=>!r.actual&&dateKey(r.planned)<today).length};
}
