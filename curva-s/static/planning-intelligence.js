/* Indicadores analíticos sem alterar a baseline ou os apontamentos. */
import {add,dateKey,days} from './util.js';
const num=v=>Number.isFinite(v)?v:0;
export function forecast(report,today,calendar){
 const den=num(report.denominator), real=Object.entries(report.real||{}), planned=Object.keys(report.planned||{}).sort();
 const total=real.filter(([d])=>d<=today).reduce((n,[,h])=>n+num(h),0);
 if(!(den>0))return {reason:'Sem peso físico aprovado.'};
 if(total>=den-.0001)return {reason:'Avanço físico concluído.',complete:true};
 const weekdays=calendar?.weekdays||[], holidays=new Set(calendar?.holidays||[]);
 const work=d=>weekdays.includes((new Date(d+'T12:00:00Z').getUTCDay()+6)%7)&&!holidays.has(d);
 const first=real.filter(([d,h])=>d<today&&h>0).map(([d])=>d).sort()[0];
 if(!first||!weekdays.length)return {reason:'Histórico insuficiente para estimar produtividade.'};
 const sample=[];for(let i=1;i<=90&&sample.length<14;i++){const day=add(today,-i);if(day<first)break;if(work(day))sample.push(day);}
 const positive=sample.filter(d=>num(report.real[d])>0).length;
 if(sample.length<5||positive<3)return {reason:'Amostra insuficiente: mínimo de 5 dias úteis decorridos e 3 com avanço.'};
 const rate=sample.reduce((n,d)=>n+num(report.real[d]),0)/sample.length;
 if(!(rate>0))return {reason:'Sem produtividade positiva na janela recente.'};
 const remaining=Math.ceil((den-total)/rate);let left=remaining,end=today;
 // Limita horizonte a dois anos; não apresenta datas absurdas.
 for(let i=0;i<730&&left>0;i++){end=add(end,1);if(work(end))left--;}
 if(left)return {reason:'Horizonte estimado acima de dois anos.'};
 const plannedEnd=planned.at(-1)||'';
 return {date:end,remaining,rate,sample:sample.length,positive,plannedEnd,delta:plannedEnd?days(plannedEnd,end):null};
}
export function comparePlans(previous,current){
 const a=new Map((previous?.rows||[]).map(r=>[r.id,r])),b=new Map((current?.rows||[]).map(r=>[r.id,r]));
 const added=[],removed=[],moved=[];
 for(const [id,row] of b){const old=a.get(id);if(!old){added.push(row);continue;}
  if(old.start!==row.start||old.end!==row.end||old.box!==row.box||JSON.stringify(old.people||[])!==JSON.stringify(row.people||[]))moved.push({id,fleet:row.fleet,stage:row.stage,oldStart:old.start,newStart:row.start,oldEnd:old.end,newEnd:row.end});}
 for(const [id,row] of a)if(!b.has(id))removed.push(row);
 const stats=rows=>({activities:rows.length,fleets:new Set(rows.map(r=>r.fleet)).size,backlog:rows.reduce((n,r)=>n+num(r.backlog),0),end:rows.map(r=>dateKey(r.end)).filter(Boolean).sort().at(-1)||''});
 return {previous:stats([...a.values()]),current:stats([...b.values()]),added,removed,moved};
}
