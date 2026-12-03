// Read-only history: never treats scheduled timestamps or pending offline edits as recorded events.
const timestamp=(v)=>typeof v==='string'&&/^\d{4}-\d{2}-\d{2}(?:[T ].*)?$/.test(v)?v.replace(' ','T'):'';
export function fleetHistory(rows, visits=[], {future=()=>false, title=r=>String(r.stage)}={}){
 const events=[], undated=[];
 const push=(at,kind,label,detail='',until='',activity='')=>{const t=timestamp(at);const e={at:t,kind,label,detail,until:timestamp(until),activity};if(!t)undated.push(e);else if(!future(t))events.push(e);};
 for(const row of rows){
  const name=title(row);
  if(row.actual_start)push(row.actual_start,'start',name,'Início registrado','',row.id);
  if(row.actual_end)push(row.actual_end,'finish',name,'Fim registrado','',row.id);
  for(const e of row.impediment_history||[]){
   const detail=[e.scope==='partial'?'Parcial':'Total',e.reason,e.note,e.legacy_start_unknown?'Início histórico desconhecido':''].filter(Boolean).join(' · ');
   push(e.legacy_start_unknown?'':e.start,'impediment',name,detail,e.end,row.id);
  }
 }
 for(const v of visits){
  if(v.invalid)continue;
  if(v.entry)push(v.entry,'box','Entrada · '+v.box,'Movimentação registrada',v.exit);
  if(v.exit)push(v.exit,'box','Saída · '+v.box,'Movimentação registrada');
 }
 const instant=v=>Date.parse(v.length===10?v+'T00:00:00-03:00':/[zZ]$|[+-]\d{2}:?\d{2}$/.test(v)?v:v+'-03:00');
 events.sort((a,b)=>(instant(a.at)-instant(b.at)||a.at.localeCompare(b.at))||a.label.localeCompare(b.label,'pt-BR'));
 return {events,undated};
}
