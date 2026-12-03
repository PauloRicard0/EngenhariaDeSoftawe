import {esc,fmt} from './util.js';

export const stories={balance:'Balanço de horas',investigate:'Investigação de falhas',profile:'Perfil das manutenções'};
const display=(v,unit='')=>Number.isFinite(v)?fmt(v,1)+unit:'—';
const width=v=>Number.isFinite(v)?Math.min(100,Math.max(0,v)):0;
function metric(label,value){return `<div class="rs-metric"><small>${label}</small><strong>${value}</strong></div>`;}
function balance(r){
 const months=r.months||[];
 return `<div class="rs-lead"><div><small>Disponibilidade no período</small><strong>${display(r.availability,'%')}</strong></div><div>${metric('Exposição de calendário',display(r.calendar_hours,' h'))}${metric('Tempo parado',display(r.stopped_hours,' h'))}</div></div>
 <h3>Onde as horas se perderam</h3><div class="rs-ledger" data-rel-tv-rows><header data-rel-tv-repeat><b>Mês</b><b>Parada / exposição</b><b>Horas paradas</b></header>${months.map(m=>{const loss=m.calendar>0?100*m.stopped/m.calendar:null;return `<div><span>${esc(m.month)}</span><span class="rs-measure"><i style="width:${width(loss)}%"></i><b>${display(loss,'%')}</b></span><span>${display(m.stopped,' h')}</span></div>`}).join('')||'<p>Sem meses no período.</p>'}</div>`;
}
function investigate(r,variant){
 const systems=r.systems||[], assets=(r.criticality||[]).slice(0,6);
 const facts=`<div class="rs-facts">${metric('Eventos de falha',display(r.failures))}${metric('Tempo médio entre falhas',display(r.mtbf,' h'))}${metric('MTTR · tempo total até encerramento',display(r.mttr,' h'))}</div>`;
 const systemsPanel=`<section>${variant?'':'<h3>Sistemas com mais falhas</h3>'}<ol class="rs-systems" data-rel-tv-rows>${systems.slice(0,6).map(s=>`<li><b>${esc(s.name)}</b><span>${display(s.count)}</span><i style="width:${width(100*s.count/systems[0].count)}%"></i></li>`).join('')||'<li>Sem sistemas identificados.</li>'}</ol></section>`;
 const assetsPanel=`<section${variant?' data-rel-tv-rows':''}>${variant?'':'<h3>Frotas para investigação</h3>'}<small data-rel-tv-repeat>Com falha e MTTR apurado · maior tempo parado primeiro</small>${assets.map(a=>`<div class="rs-asset"><b>${esc(a.equipment)}</b><span>${esc(a.group||'Sem grupo')} · ${display(a.failures)} falha(s)</span><strong>${display(a.stopped,' h')}</strong></div>`).join('')||'<p>Sem frotas com reparo apurado.</p>'}</section>`;
 if(variant==='systems')return facts+systemsPanel;
 if(variant==='fleets')return assetsPanel;
 return `${facts}<div class="rs-split">${systemsPanel}${assetsPanel}</div>`;
}
function profile(r){
 const rows=[...(r.distribution||[])].sort((a,b)=>b.hours-a.hours);
 return `<div class="rs-facts">${metric('Ordens de serviço',display(r.total_orders))}${metric('Duração somada das O.S.',display(r.distribution_hours,' h'))}</div><h3>Participação de cada manutenção</h3><small>Compare a parcela das ordens com a parcela da duração. O.S. simultâneas podem somar horas no mesmo intervalo.</small><div class="rs-profile" data-rel-tv-rows>${rows.map(x=>`<article><h4>${esc(x.label)}</h4><p>${display(x.count)} O.S. · ${display(x.hours,' h')}</p>${[['Ordens',x.share],['Horas',x.hour_share]].map(([label,v])=>`<div><small>${label}</small><span><i style="width:${width(v)}%"></i></span><b>${display(v,'%')}</b></div>`).join('')}</article>`).join('')||'<p>Sem categorias no período.</p>'}</div>`;
}
export function story(report,key='balance',variant=''){
 const render={balance,investigate,profile};
 const title=variant==='systems'?'Sistemas com mais falhas':variant==='fleets'?'Frotas para investigação':stories[key];
 return `<section class="rs-story rs-${key}"><header><h2>${title}</h2></header>${render[key](report,variant)}</section>`;
}
