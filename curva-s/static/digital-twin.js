// Read-only projections over scoped server state. No speculative movements or changes to baseline.
import {releaseEstimates,visibleReservations,activeImpediments,officeClock} from './agenda-intelligence.js';
import {esc,date,fmt} from './util.js';
const stamp=v=>v?date(v)+' '+v.slice(11,16):'—';
export function twinSnapshot(data,now=officeClock()){
 const releases=releaseEstimates(data,now), holds=visibleReservations(data), issues=activeImpediments(data);
 const byBox=new Map(),byFleet=new Map(releases.map(x=>[x.fleet,x]));
 for(const b of data.config?.resources?.boxes||[]){
  const current=releases.filter(x=>x.box===b.id), upcoming=holds.filter(h=>h.box===b.id&&h.start>now).sort((a,b)=>a.start.localeCompare(b.start));
  byBox.set(b.id,{current,upcoming,issues:issues.filter(x=>x.box===b.id),next:upcoming[0]||null});
 }
 return {byBox,byFleet,issues,now};
}
export function releaseTone(box,twin){
 if(box.zone||!box.capacity)return 'free';
 const b=twin?.byBox.get(box.id);if(!b)return 'start';
 if(box.state==='inativo'||b.current.some(x=>!x.end))return 'critical';
 if(b.current.length)return 'progress';
 return box.rows?.length?'start':'free';
}
export function boxTwinPanel(box,twin,scoped=false){
 const b=twin?.byBox.get(box.id);if(!b)return '';
 const next=b.next;
 return `<section class="twin-context"><h4>Reservas e liberação</h4><div class="twin-context-grid"><div><small>Próxima reserva futura visível</small><strong>${next?esc(next.fleet):'—'}</strong><small>${next?esc(stamp(next.start)):'Nenhuma identificada'}</small></div><div><small>Impedimentos ativos</small><strong>${b.issues.length}</strong></div></div><div class="twin-release-list">${b.current.map(x=>`<article><b>${esc(x.fleet)}</b><span class="${x.end?'':'amber'}">${x.end?esc(stamp(x.end)):'Indeterminada'}</span><small>${esc(x.reason)}</small></article>`).join('')||'<p class="panel-copy">Sem ocupação confirmada visível.</p>'}</div><p class="panel-copy">${scoped?'Escopo restrito. ':''}Estimativa baseada na reserva vigente, não autorização de saída ou entrada.</p></section>`;
}
export function passportPanel(data,fleet,twin){
 const agenda=data.operational_agenda,entry=agenda?.enabled?agenda.entries?.[fleet]:null;
 const approved=(data.baseline?.plan?.rows||[]).filter(r=>r.fleet===fleet&&r.start&&r.end);
 const from=approved.map(r=>r.start).sort()[0],to=approved.map(r=>r.end).sort().at(-1);
 const position=data.box_positions?.[fleet];const current=twin?.byFleet.get(fleet);
 const blocks=(twin?.issues||[]).filter(x=>x.fleet===fleet);
 const label=id=>data.config?.resources?.boxes?.find(b=>b.id===id)?.name||id||'Sem box';
 const reservation=entry?`${stamp(entry.start)} → ${stamp(entry.end)}`:!agenda?'Programação não disponível neste perfil':agenda.enabled?'Sem reserva operacional':'Programação independente desativada';
 const history=entry?.updated_at?`<p class="panel-copy">Última atualização da reserva: ${esc(entry.updated_at.replace('T',' ').slice(0,16))}${entry.author?' · '+esc(entry.author):''}</p>`:'';
 return `<section class="twin-context fleet-passport"><h4>Passaporte digital da frota</h4><div class="twin-context-grid"><div><small>Baseline aprovada</small><strong>${from&&to?esc(stamp(from)+' → '+stamp(to)):'Sem período aprovado'}</strong></div><div><small>Programação semanal vigente</small><strong>${esc(reservation)}</strong></div><div><small>Posição física</small><strong>${position?.box?esc(label(position.box))+(position.inferred?' · sugerida':' · registrada'):'Sem posição registrada'}</strong></div><div><small>Saída estimada</small><strong>${current?.end?esc(stamp(current.end)):'Indeterminada'}</strong><small>${esc(current?.reason||'Sem referência confirmada')}</small></div></div>${history}${blocks.length?`<div class="twin-release-list">${blocks.map(x=>`<article><b>${esc(x.activity)}</b><span class="amber">${x.scope==='partial'?'Parcial':'Total'}</span><small>${esc(x.reason)}</small></article>`).join('')}</div>`:''}<p class="panel-copy">Baseline, reserva e execução são referências distintas. ${data.scope?'Escopo restrito. ':''}As previsões não substituem os registros físicos.</p></section>`;
}
