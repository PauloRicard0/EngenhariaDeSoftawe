// Read-only triage based on visible, authoritative records; no inferred delays or movements.
import {dateKey,natural} from './util.js';
export function commandItems(rows,{today,through,isDone,isLate,isRunning,readiness={},permanence={},flows=[],scoped=false}){
 const groups=new Map();for(const r of rows){if(!groups.has(r.fleet))groups.set(r.fleet,[]);groups.get(r.fleet).push(r);}
 const result=[];
 const put=(fleet,level,kind,detail,activity='')=>result.push({fleet,level,kind,detail,activity});
 for(const [fleet,items] of groups){
  const open=items.filter(r=>!isDone(r)), late=open.filter(r=>isLate(r)), blocked=open.filter(r=>r.block), near=open.filter(r=>dateKey(r.end)&&dateKey(r.end)>=today&&dateKey(r.end)<=through);
  if(late.length)put(fleet,0,'Prazo vencido',`${late.length} etapa(s) vencida(s)`,late[0].id);
  if(blocked.length)put(fleet,0,'Impedimento',`${blocked.length} etapa(s) com impedimento registrado`,blocked[0].id);
  if(near.length&&!late.length)put(fleet,1,'Prazo próximo',`${near.length} etapa(s) aberta(s) com prazo até ${through}`,near[0].id);
  const p=permanence[fleet];if(Number.isFinite(p?.planned_days)&&Number.isFinite(p?.actual_days)&&p.actual_days>p.planned_days+1e-6)put(fleet,0,'Permanência excedida',`${(p.actual_days-p.planned_days).toFixed(2).replace('.',',')} dias úteis acima da visita prevista`);
  const rec=readiness[fleet];if(rec?.release_status==='review')put(fleet,0,'Revisar liberação','Registro técnico requer nova conferência');
  else if(!scoped&&items.length&&!open.length&&rec?.release_status!=='released')put(fleet,1,'Conferir liberação técnica','Atividades encerradas no escopo integral; verificar inspeção e teste');
  if(open.length&&!open.some(r=>isRunning(r))&&['scope','work_order','materials','tools'].some(k=>rec?.checks?.[k]==='pending'))put(fleet,1,'Preparação pendente','Há item de preparação declarado pendente');
 }
 for(const f of flows){for(const e of f.waiting||[])if(e.canEnter&&groups.has(e.fleet)){const pending=['scope','work_order','materials','tools'].some(k=>readiness[e.fleet]?.checks?.[k]==='pending');put(e.fleet,pending?1:2,pending?'Conferir entrada':'Avaliar entrada',pending?`Admissão disponível no box ${f.label}; preparação pendente exige conferência`:`Admissão disponível no box ${f.label}`);}
  for(const e of f.occupants||[])if(e.inferred&&groups.has(e.fleet))put(e.fleet,1,'Confirmar entrada',`Etapa iniciada no box ${f.label} sem registro de entrada; a frota segue na fila até a confirmação`);
  for(const e of f.occupants||[]){const local=(groups.get(e.fleet)||[]).filter(r=>(r.box||r.required_box)===f.box.id);if(!e.inferred&&local.length&&local.every(r=>isDone(r)))put(e.fleet,1,'Conferir saída',`Etapas visíveis do box ${f.label} encerradas; confirmar movimentação física`);}
 }
 return result.sort((a,b)=>a.level-b.level||natural.compare(a.fleet,b.fleet)||natural.compare(a.kind,b.kind));
}
// Additive hours across activities, not elapsed fleet/box time. Partial stops remain separate.
export function recordedWork(rows,actual){
 const groups=new Map();
 for(const r of rows){const a=actual[r.id]||{}, box=r.box||r.required_box||'Sem box';
  const g=groups.get(box)||{box,activities:0,tracked:0,complete:0,hh:0,full:0,partial:0,unknownStops:0};g.activities++;
  if(Number.isFinite(a.tracked_hh)&&a.tracked_hh>=0){g.tracked++;g.hh+=a.tracked_hh;if(a.tracking_complete)g.complete++;}
  for(const e of a.impediment_history||[]){if(e.legacy_start_unknown)g.unknownStops++;if(Number.isFinite(e.hours)&&e.hours>=0){if(e.scope==='partial')g.partial+=e.hours;else g.full+=e.hours;}}
  groups.set(box,g);
 }
 return [...groups.values()].sort((a,b)=>natural.compare(a.box,b.box));
}
export function mobileTasks(rows,{isDone,isRunning,isLate,person='',actual={},limit=12}){
 const open=rows.filter(r=>!isDone(r)&&(!person||(Array.isArray(actual[r.id]?.people)?actual[r.id].people:r.people||[]).includes(person)));
 const rank=r=>isLate(r)?0:r.block?1:isRunning(r)?2:3;
 open.sort((a,b)=>rank(a)-rank(b)||String(a.end||'9999').localeCompare(String(b.end||'9999'))||natural.compare(a.fleet,b.fleet)||natural.compare(a.id,b.id));
 return {total:open.length,rows:open.slice(0,limit)};
}
