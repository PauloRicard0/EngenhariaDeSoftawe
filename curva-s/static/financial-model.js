/* One definition for the financial S curve, its cards and its group deviations. */
import {financialLedger} from './financial-ledger.js';
import {curve as costCurve} from './costs.js';
import {add} from './util.js';
const round=value=>Math.round((value+Number.EPSILON)*100)/100;
const sumDays=(days,cut,real=false)=>Object.entries(days||{}).reduce((sum,[day,value])=>sum+(day<=cut?(real?Number(value[0]||0)+Number(value[1]||0):Number(value||0)):0),0);

function financialHorizon(payload,fleets,planRows){
 let from=payload.today,to=payload.today;
 const include=day=>{if(day){if(!from||day<from)from=day;if(!to||day>to)to=day;}};
 for(const row of planRows){
  if(!fleets.has(row.fleet)||row.outside)continue;
  include(row.start?.slice(0,10));
  const end=row.end?.slice(0,10);
  if(end)include(/T00:00(?::00)?$/.test(row.end)?add(end,-1):end);
 }
 for(const fleet of fleets.keys()){
  for(const day of Object.keys(payload.planned_days?.[fleet]||{}))include(day);
  for(const day of Object.keys(payload.real_days?.[fleet]||{}))if(day<=payload.today)include(day);
 }
 return {from,to};
}

export function financialCurve(payload,fleets,{scope='comparable',planRows=[]}={}){
 const comparable=scope!=='total';
 const selected=fleet=>fleets.has(fleet)&&(!comparable||Object.hasOwn(payload.plan||{},fleet));
 const result=costCurve(payload,selected);
 const excludedReal=comparable?[...fleets.keys()].filter(fleet=>!Object.hasOwn(payload.plan||{},fleet))
  .reduce((sum,fleet)=>sum+sumDays(payload.real_days?.[fleet],payload.today,true),0):0;
 const real=Object.fromEntries(Object.entries(result.real).filter(([day])=>day<=payload.today));
 return {...result,planned:comparable?result.planned:{},real,horizon:financialHorizon(payload,fleets,planRows),comparable:comparable&&result.comparable,
  scope:comparable?'comparable':'total',left:round(excludedReal),excludedReal:round(excludedReal)};
}

// A apresentação compara o orçamento integral e o realizado apropriado no mesmo escopo.
export function budgetComparison(snapshot,hasBudget){
 const planned=hasBudget?snapshot.budget:null;
 const realized=hasBudget?snapshot.comparableReal:snapshot.real;
 const deviation=hasBudget?round(realized-planned):null;
 return {planned,realized,deviation,deviationPercent:planned>0?round(deviation/planned*100):null};
}

export function financialSnapshot(payload,fleets,cut=payload.today){
 const groups=new Map(),fleetRows=[];let planned=0,real=0,budget=0,unplannedReal=0,comparableReal=0;
 const hasReference=Object.keys(payload.plan||{}).some(fleet=>fleets.has(fleet));
 for(const [fleet,info] of fleets){
  const hasPlan=Object.hasOwn(payload.plan||{},fleet);
  const current=cut===payload.today?payload.cut_totals?.[fleet]:null;
  const pv=hasPlan?current?.planned??sumDays(payload.planned_days?.[fleet],cut):0;
  const ac=current?.real??sumDays(payload.real_days?.[fleet],cut,true),approved=Number(payload.plan?.[fleet]||0);
  fleetRows.push({fleet,group:info.group||'Sem grupo',equipment:info.equipment||'',class:info.class||'',hasPlan,
   planned:round(pv),real:round(ac),budget:hasPlan?round(approved):null,deviation:hasPlan?round(ac-pv):null,
   deviationPercent:hasPlan&&pv>0?round((ac-pv)/pv*100):null});
  planned+=pv;real+=ac;budget+=approved;if(hasPlan)comparableReal+=ac;else unplannedReal+=ac;
  const label=info.group||'Sem grupo',group=groups.get(label)||{label,planned:0,real:0,budget:0,unplannedReal:0,comparableReal:0,hasPlan:false};
  group.planned+=pv;group.real+=ac;group.budget+=approved;if(hasPlan)group.comparableReal+=ac;else group.unplannedReal+=ac;group.hasPlan ||= hasPlan;groups.set(label,group);
 }
 const manual=(payload.source_summary?.records||[]).filter(r=>fleets.has(r.fleet)&&(!r.day||r.day<=cut));
 const pending=manual.filter(r=>r.disposition==='pending');
 const undated=(payload.lines||[]).filter(l=>fleets.has(l[0])&&!l[8]).reduce((n,l)=>n+l[6],0);
 const comparableUndated=(payload.lines||[]).filter(l=>fleets.has(l[0])&&Object.hasOwn(payload.plan||{},l[0])&&!l[8]).reduce((n,l)=>n+l[6],0);
 const manualTotal=manual.filter(r=>r.disposition==='additional'&&r.day).reduce((n,r)=>n+r.cents/100,0);
 const dispositions=Object.fromEntries(['additional','pending','duplicate','excluded'].map(key=>[key,round(manual.filter(r=>r.disposition===key).reduce((n,r)=>n+r.cents/100,0))]));
 const datedLines=financialLedger(payload,fleets,cut).filter(l=>l.included).reduce((n,l)=>n+l.amount,0);
 const imported=real-manualTotal;
 const deviation=hasReference?round(comparableReal-planned):null;
 return {cut,hasReference,planned:round(planned),real:round(real),comparableReal:round(comparableReal),budget:round(budget),deviation,
  deviationScope:'approved_budget_fleets',deviationPercent:hasReference&&planned>0?round((comparableReal-planned)/planned*100):null,
  imported:round(imported),manual:round(manualTotal),undated:round(undated),unplannedReal:round(unplannedReal),
  pending:round(pending.reduce((n,r)=>n+r.cents/100,0)),pendingCount:pending.length,
  comparableUndated:round(comparableUndated),remaining:hasReference?round(budget-comparableReal-comparableUndated):null,fleets:fleetRows,
  reference:payload.financial_baseline||null,dispositions,
  reconciliation:{datedLines:round(datedLines),curveReal:round(real),difference:round(datedLines-real),matches:Math.abs(round(datedLines-real))<.01,
   scope:cut===payload.today?'current_cut':'historical_cut',balanceMode:!!payload.balance_mode},
  groups:[...groups.values()].map(g=>({...g,planned:round(g.planned),real:round(g.real),comparableReal:round(g.comparableReal),budget:round(g.budget),unplannedReal:round(g.unplannedReal),
   deviation:g.hasPlan?round(g.comparableReal-g.planned):null,share:g.hasPlan&&g.planned>0?g.comparableReal/g.planned*100:null,
   status:!g.hasPlan?'none':g.comparableReal>g.planned?'over':'ok'})).sort((a,b)=>(b.deviation??0)-(a.deviation??0)||a.label.localeCompare(b.label,'pt-BR'))};
}
