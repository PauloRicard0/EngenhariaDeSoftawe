/* Accounting detail at a common cutoff. Balance observations are snapshots, never summed as repeated costs. */
const pair=(fleet,os)=>JSON.stringify([String(fleet),String(os||'')]);
export function financialLedger(payload,fleets,cut=payload.today){
 const history=payload.balance_history||[],historyPairs=new Set(history.filter(h=>h.links?.length).map(h=>pair(h.fleet,h.os)));
 const records=(payload.lines||[]).filter(l=>fleets.has(l[0])&&(!l[8]||l[8]<=cut)&&!(l[9]==='balance'&&historyPairs.has(pair(l[0],l[1]))))
  .map(l=>({fleet:l[0],group:fleets.get(l[0])?.group||'Sem grupo',os:l[1]||'',system:l[2]||'',code:l[3]||'',item:l[4]||'',
   qty:Number(l[5]||0),amount:Number(l[6]||0),day:l[8]||'',source:l[9]||'posting',included:!!l[8]}));
 for(const record of history){
  if(!record.links?.length)continue;
  const points=record.links.filter(p=>p.stamp&&p.stamp.slice(0,10)<=cut).sort((a,b)=>String(a.stamp).localeCompare(String(b.stamp))||(a.batch||0)-(b.batch||0));
  const last=points.at(-1);
  // Historical attribution belongs to that observation, not today's fleet or stage association.
  if(!last||!last.fleet||!last.stages?.length||!fleets.has(last.fleet))continue;
  records.push({fleet:last.fleet,group:fleets.get(last.fleet)?.group||'Sem grupo',os:record.os||'',system:'Saldo observado',
   code:'',item:'Saldo observado',qty:1,amount:Number(last.cents||0)/100,day:last.stamp.slice(0,10),source:'balance',included:true});
 }
 return records.sort((a,b)=>a.fleet.localeCompare(b.fleet,'pt-BR',{numeric:true})||a.os.localeCompare(b.os,'pt-BR',{numeric:true})||a.day.localeCompare(b.day));
}
