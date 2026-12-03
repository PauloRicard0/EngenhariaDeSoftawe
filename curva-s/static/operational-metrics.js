// The physical backlog, scheduled person-hours and actual person-hours are different units.
export function operationalMetrics(rows, approved, today, isStarted, isDone) {
  const plans = new Map(approved.map(row => [row.id,row]));
  const unique = [...new Map(rows.map(row => [row.id,row])).values()];
  let scheduled=0, total=0, recorded=0, hhCount=0, started=0, covered=0, pairedHH=0, earned=0, paired=0, lossCount=0;
  const losses=new Map(); let partialLoss=0,legacyLoss=0;
  for(const row of unique){
    const plan=plans.get(row.id), active=isStarted(row)||isDone(row);
    const crew=Number(plan?.crew ?? plan?.people?.length);
    const slots=plan?.slots||[];
    const valid=crew>0&&slots.length>0&&slots.every(s=>Number.isFinite(Number(s.minutes))&&Number(s.minutes)>=0);
    const effort=valid?slots.reduce((a,s)=>a+Number(s.minutes)*crew/60,0):null;
    if(valid){total+=effort;scheduled+=slots.filter(s=>s.start.slice(0,10)<=today).reduce((a,s)=>a+Number(s.minutes)*crew/60,0);}
    if(active)started++;
    const hh=row.reported_hh??(row.tracking_complete?row.tracked_hh:null);
    if(active&&typeof hh==='number'&&Number.isFinite(hh)&&hh>=0){
      recorded+=hh;hhCount++;covered++;
      if(effort!==null){pairedHH+=hh;earned+=effort*(isDone(row)?1:Math.max(0,Math.min(100,Number(row.pct)||0))/100);paired++;}
    }
    const loss=row.reported_loss_h;
    if(typeof loss==='number'&&Number.isFinite(loss)&&loss>=0)legacyLoss+=loss;
    if(row.impediment_history?.length){
      lossCount++;
      for(const [reason,h] of Object.entries(row.loss_by_reason||{}))if(h>0)losses.set(reason,(losses.get(reason)||0)+h);
      for(const h of Object.values(row.partial_loss_by_reason||{}))if(h>0)partialLoss+=h;
    } else if(active&&!row.impediment_history&&typeof loss==='number'&&Number.isFinite(loss)&&loss>=0){
      // Compatibility with older state payloads (not new server responses).
      lossCount++; if(loss>0&&row.reported_loss_reason)losses.set(row.reported_loss_reason,(losses.get(row.reported_loss_reason)||0)+loss);
    }
  }
  return {partialLoss,legacyLoss,scheduled,total,recorded,hhCount,started,covered,paired,earned,pairedHH,efficiency:pairedHH>0?100*earned/pairedHH:null,lossCount,losses:[...losses].sort((a,b)=>b[1]-a[1])};
}
// Box tone for confirmed visits only; no registered entry = unknown.
export function permanenceTone(box,records){
  if(box.zone||!box.actual?.length)return 'free';
  const entries=box.actual.map(p=>p.inferred?null:records?.[p.fleet]);
  const valid=entries.filter(r=>r?.box===box.id&&typeof r.planned_days==='number'&&typeof r.actual_days==='number');
  if(valid.some(r=>r.actual_days>r.planned_days+0.000001))return 'critical';
  if(valid.length!==entries.length)return 'start';
  return valid.some(r=>r.planned_days>0&&r.actual_days/r.planned_days>=0.8)?'progress':'done';
}
export function activityTone(box,rows,isDone){
  if(box.zone||!box.actual?.length)return 'free';
  const fleets=new Set(box.actual.map(p=>p.fleet));
  const scope=rows.filter(r=>fleets.has(r.fleet));
  if(!scope.length)return 'start';
  const count=scope.filter(isDone).length;
  return count===scope.length?'done':count?'progress':'start';
}
