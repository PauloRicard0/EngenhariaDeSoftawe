/* Read-side indicators: do not mix physical progress, closure and measured HH. */
import {esc,fmt} from './util.js';
const finite=v=>typeof v==='number'&&Number.isFinite(v);
export function operationalKpis(rows,{isDone,isRunning}){
 let weight=0,earned=0,weighted=0,closed=0,active=0,blocked=0;
 const fleets=new Set(), impeded=new Set();
 for(const r of rows){
  fleets.add(r.fleet);const done=isDone(r);if(done)closed++;if(isRunning(r))active++;
  if(!done&&(r.block||r.paused)){blocked++;impeded.add(r.fleet);}
  if(finite(r.backlog)&&r.backlog>0&&finite(r.pct)&&r.pct>=0&&r.pct<=100){weight+=r.backlog;earned+=r.backlog*r.pct/100;weighted++;}
 }
 return {total:rows.length,closed,active,blocked,fleets:fleets.size,impeded:impeded.size,weighted,weight,physical:weight?100*earned/weight:null};
}
export function decisionPanel(rows,opts){
 const k=operationalKpis(rows,opts), item=(label,value,detail)=>`<div><small>${esc(label)}</small><strong>${esc(value)}</strong><span>${esc(detail)}</span></div>`;
 return `<section class="panel decision-kpis" aria-label="Indicadores de decisão"><h2>Prioridades operacionais</h2><div class="measure-kpis">${item('Avanço físico da amostra',k.physical===null?'—':fmt(k.physical,1)+'%',`${k.weighted}/${k.total} etapas com peso e avanço válidos`)}${item('Etapas em execução',String(k.active),'Estado técnico')}${item('Frotas com impedimento ou suspensão',String(k.impeded),`${k.blocked} etapas abertas`)}</div><p class="panel-copy">Avanço ponderado pelo backlog das etapas do filtro. Dados confirmados pelo servidor. ${opts.pending?`${opts.pending} etapa(s) com atualização local aguardando sincronização.`:''}</p></section>`;
}
