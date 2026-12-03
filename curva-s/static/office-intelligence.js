// Consultas visuais: não modificam o plano nem registram movimentações.
export const PREPARATION_KEYS=['scope','work_order','materials','tools'];
export function preparationState(record){
 const checks=PREPARATION_KEYS.map(k=>record?.checks?.[k]||'unknown');
 if(checks.includes('pending'))return 'critical';
 if(checks.every(v=>v==='ready'||v==='not_applicable'))return 'done';
 return checks.every(v=>v==='unknown')?'start':'progress';
}
export function preparationTone(rows,records={}){
 if(!rows.length)return 'free';
 const states=rows.map(row=>preparationState(records?.[row.fleet]));
 return ['critical','start','progress','done'].find(t=>states.includes(t));
}
export function capacityView(box){
 const confirmed=(box.actual||[]).filter(p=>!p.inferred).length;
 const suggested=(box.actual||[]).length-confirmed;
 const capacity=Math.max(0,Number(box.capacity)||0);
 return {confirmed,suggested,free:Math.max(0,capacity-confirmed-suggested),over:Math.max(0,confirmed+suggested-capacity),capacity};
}
export function visitSequence(boxes){
 return (boxes||[]).flatMap(b=>(b.visits||[]).filter(v=>v.entry).map(v=>({...v,box:b.box}))).sort((a,b)=>a.entry.localeCompare(b.entry)||String(a.box).localeCompare(String(b.box)));
}
// A hora do servidor é local da oficina. Intervalos são [entrada, saída).
// Ausência de visita não comprova posição externa ou fila.
export function positionAt(visits,instant){
 const matches=visits.filter(v=>v.entry<=instant&&(!v.exit||instant<v.exit));
 return matches.length===1?{state:'recorded',box:matches[0].box}: {state:matches.length?'ambiguous':'unknown',box:null};
}
export function plannedWindows(rows){
 return (rows||[]).filter(r=>r.box&&r.start&&r.end).slice().sort((a,b)=>a.start.localeCompare(b.start)||String(a.id).localeCompare(String(b.id)));
}
