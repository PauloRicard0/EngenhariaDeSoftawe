import {add, compareFleets, dateKey, days, natural} from './util.js';

export function completionRange({period='30',from='',to=''},today) {
 if(period==='all')return {from:'',to:''};
 if(period==='custom')return {from,to};
 return {from:add(today,-29),to:today};
}

const endsAfter=(actual,planned)=>dateKey(actual)>dateKey(planned)||
 (dateKey(actual)===dateKey(planned)&&actual.length>10&&planned.length>10&&actual.slice(11,16)>planned.slice(11,16));

export function completionDelay(actual,planned) {
 const calendarDays=days(dateKey(planned),dateKey(actual));
 const hasTimes=[actual,planned].every(value=>/^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}/.test(value));
 const minuteOfDay=value=>Number(value.slice(11,13))*60+Number(value.slice(14,16));
 const minutes=hasTimes?calendarDays*1440+minuteOfDay(actual)-minuteOfDay(planned):calendarDays*1440;
 const elapsedDays=Math.floor(minutes/1440), hours=Math.floor(minutes/60);
 const duration=elapsedDays>0?(elapsedDays===1?'1 dia':elapsedDays+' dias'):
  hours>0?hours+' h':minutes>0?minutes+' min':'';
 return duration?duration+' após o prazo':'Fora do prazo';
}

// Catálogo legado de reforma não possui modalidade. Ordens de rotina jamais entram neste indicador.
export function isReformActivity(row) {
 if(row.routine || row.routine_order || row.order) return false;
 const type=String(row.type || row.maintenance_type || row.modality || "").trim().toLocaleLowerCase("pt-BR");
 return !type || type === "reforma";
}

export function completedFleets(rows, isDone) {
 const byFleet=new Map();
 for(const row of rows){
  if(!isReformActivity(row))continue;
  if(!byFleet.has(row.fleet))byFleet.set(row.fleet,[]);
  byFleet.get(row.fleet).push(row);
 }
 const completed=[];
 for(const [fleet,steps] of byFleet){
  if(!steps.every(isDone))continue;
  const last=steps.reduce((a,b)=>a.actual_end>b.actual_end?a:b);
  const planned=steps.every(row=>row.end)?steps.reduce((end,row)=>row.end>end?row.end:end,''):'';
  completed.push({fleet,asset:last,end:last.actual_end,planned,
   timing:!planned?'unknown':endsAfter(last.actual_end,planned)?'late':'on-time',
   stages:steps.length,backlog:steps.reduce((total,row)=>total+(Number(row.backlog)||0),0),
   sectors:[...new Set(steps.map(row=>row.sector).filter(Boolean))],
   orders:[...new Set(steps.map(row=>row.os).filter(os=>os&&!/^a definir$/i.test(os.trim())))]});
 }
 return completed.sort((a,b)=>b.end.localeCompare(a.end)||compareFleets(a.fleet,b.fleet));
}

export function groupCompletedFleets(rows) {
 const groups=new Map();
 for(const entry of rows){
  const group=entry.asset.group||'Sem grupo';
  if(!groups.has(group))groups.set(group,[]);
  groups.get(group).push(entry);
 }
 return [...groups].sort(([a],[b])=>natural.compare(a,b));
}
