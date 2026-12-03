import {esc,date} from './util.js';
const stamp=v=>v?date(v.slice(0,10))+' '+v.slice(11,16):'—';
const delta=v=>v==null?'—':(v>0?'+':'')+v+' d';
export function deliveryPanel(data,visible=null){
 const p=data.delivery_projection;if(!p?.fleets?.length)return '';
 const rows=p.fleets.filter(r=>!visible||visible.has(r.fleet));if(!rows.length)return '';
 const groups=new Map();for(const r of rows){if(!groups.has(r.group))groups.set(r.group,[]);groups.get(r.group).push(r);}
 const max=(rows,k)=>rows.map(r=>r[k]).filter(Boolean).sort().at(-1);
 const info=rows=>({total:rows.length,unknown:rows.filter(r=>!r.projected).length,late:rows.filter(r=>r.delta_days>0).length,approved:max(rows,'approved'),projected:rows.every(r=>r.projected)?max(rows,'projected'):null});
 const totals=info(rows);
 const coverage=totals.total?100*(totals.total-totals.unknown)/totals.total:0;
 return `<section class="panel operational-delivery"><h2>Previsão operacional de entrega</h2><div class="measure-kpis"><div><small>${rows.every(r=>r.approved)?"Prazo aprovado":"Último prazo aprovado conhecido"}</small><strong>${esc(stamp(totals.approved))}</strong><small>${rows.filter(r=>r.approved).length}/${totals.total} frotas com prazo</small></div><div><small>Entrega projetada</small><strong>${esc(totals.projected?stamp(totals.projected):'Indeterminada')}</strong></div><div><small>Frotas sem previsão</small><strong>${totals.unknown}/${totals.total}</strong></div><div><small>Cobertura da previsão</small><strong>${coverage.toLocaleString('pt-BR',{maximumFractionDigits:1})}%</strong></div><div><small>Entrega após prazo</small><strong>${totals.late}</strong></div></div><p class="panel-copy">Estimativa pelas reservas operacionais vigentes e saldo projetado. Não altera o plano aprovado; não garante saída física. ${p.scope_limited?'Visão restrita. ':''}Sem reserva integral, data indeterminada.</p>${scenarioPanel(rows)}<details><summary>Previsão por grupo e frota</summary>${[...groups].sort(([a],[b])=>a.localeCompare(b,'pt-BR')).map(([g,list])=>{const k=info(list);return `<details><summary><b>${esc(g)}</b> · ${k.total} frotas · ${k.unknown} sem previsão · ${k.late} após prazo${k.projected?' · '+esc(stamp(k.projected)):''}</summary><div class="agenda-control-list">${list.map(r=>`<article><div><b>${esc(r.fleet)}</b> · ${esc(r.status)}<small>${esc(r.reason||'Prazo: '+stamp(r.approved))} · ${r.remaining} pendente(s)</small></div><div><strong class="${r.delta_days>0?'amber':''}">${esc(stamp(r.projected))}</strong><small>${esc(delta(r.delta_days))}</small></div></article>`).join('')}</div></details>`;}).join('')}</details></section>`;
}
export function queueHint(data,box,entry){
 if(entry.canEnter||entry.awaiting_entry)return '';
 const q=data.queue_forecast?.[box];if(!q||q.free)return '';
 return q.first_vacancy?'Possível vaga: '+stamp(q.first_vacancy):'Vaga sem previsão segura';
}
export function diagnosticPanel(data){
 const issues=data.operational_diagnostics;if(!Array.isArray(issues))return '';
 const grouped=new Map();for(const i of issues){if(!grouped.has(i.kind))grouped.set(i.kind,[]);grouped.get(i.kind).push(i);}
 return `<section class="panel"><h2>Diagnóstico operacional</h2><div class="measure-kpis"><div><small>Ocorrências para revisão</small><strong>${issues.length}</strong></div><div><small>Ocorrências críticas</small><strong>${issues.filter(i=>i.severity==='critical').length}</strong></div></div><p class="panel-copy">Consulta automática, sem modificar os registros. Possíveis inconsistências exigem conferência. ${data.scope?'Escopo restrito.':''}</p>${[...grouped].map(([kind,rows])=>`<details><summary><b>${esc(kind)}</b> · ${rows.length}${rows.some(r=>r.severity==='critical')?' · Crítica':''}</summary><div class="agenda-control-list">${rows.map(r=>`<article><div><b>${esc(r.fleet.startsWith('CC ')?r.fleet:'Frota '+r.fleet)}</b><small>${esc(r.detail)}</small>${r.activity?`<small>Etapa · ${esc(r.activity)}</small>`: ''}</div>${data.pages?.includes('actions')&&!r.fleet.startsWith('CC ')?`<button class="btn secondary" data-action="fleet-drawer" data-id="${esc(r.fleet)}">Conferir frota</button>`:''}</article>`).join('')}</div></details>`).join('')||'<p class="empty">Nenhuma ocorrência identificada pelas regras atuais.</p>'}</section>`;
}

// Sensibilidade em dias corridos: não é probabilidade nem reserva de recursos.
export function scenarioDates(rows,days=3){
 const open=rows.filter(r=>r.status!=='Concluída');
 if(!rows.length||rows.some(r=>!r.projected))return null;
 const dates=rows.map(r=>r.projected.slice(0,10)).sort();
 const base=dates.at(-1),shifted=open.map(r=>{const d=new Date(r.projected.slice(0,10)+'T12:00:00Z');d.setUTCDate(d.getUTCDate()+days);return d.toISOString().slice(0,10);});
 return {base,stress:[base,...shifted].sort().at(-1),days};
}
export function scenarioPanel(rows){
 const s=scenarioDates(rows);if(!s)return '<p class="panel-copy">Cenários de sensibilidade indisponíveis sem cobertura integral.</p>';
 return `<details class="decision-scenarios"><summary>Teste de sensibilidade de prazo</summary><div class="measure-kpis"><div><small>Reservas vigentes</small><strong>${esc(date(s.base))}</strong></div><div><small>Estresse: +${s.days} dias corridos nas frotas abertas</small><strong>${esc(date(s.stress))}</strong></div></div><p class="panel-copy">Hipótese ilustrativa, não previsão estatística. Não recalcula calendário, capacidade ou dependências; nenhuma reserva é alterada.</p></details>`;
}
