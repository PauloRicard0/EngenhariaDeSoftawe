// Real operational impediments, not planning blockers. Unknown legacy durations stay unknown.
export function activeImpediments(rows,isDone){
 const result=[];
 for(const row of new Map(rows.map(r=>[r.id,r])).values()){
  if(isDone(row))continue;
  const event=[...(row.impediment_history||[])].reverse().find(e=>!e.end);
  if(!event&&!row.block_kind&&!row.block)continue;
  const hours=event&&!event.legacy_start_unknown&&typeof event.hours==='number'&&Number.isFinite(event.hours)&&event.hours>=0?event.hours:null;
  result.push({row,reason:event?.reason||row.block_kind||row.block,scope:event?.scope||row.block_scope||'total',note:event?.note||row.block_note||'',start:event?.legacy_start_unknown?'':event?.start||'',hours});
 }
 return result.sort((a,b)=>(b.hours??-1)-(a.hours??-1)||String(a.row.fleet).localeCompare(String(b.row.fleet),'pt-BR',{numeric:true}));
}
export function impedimentsByFleet(entries){
 const map=new Map();for(const entry of entries){const fleet=entry.row.fleet;if(!map.has(fleet))map.set(fleet,[]);map.get(fleet).push(entry);}return map;
}
export function impedimentLabel(entries){return entries.map(e=>`${e.reason} (${e.scope==='partial'?'parcial':'total'})`).join(' · ');}
