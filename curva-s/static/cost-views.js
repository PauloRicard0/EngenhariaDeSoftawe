/* Peças visuais do painel de custos: devolvem HTML (ou SVG) e não tocam na página. As cores seguem a Curva S:
   planejado em azul, realizado em verde; âmbar e vermelho só para a situação frente ao planejado, sempre com texto. */
import {formatMoney,shortMoney} from '/physical-chart.js';
import {esc} from './util.js';
import {budgetComparison} from './financial-model.js';

const percent=new Intl.NumberFormat('pt-BR',{maximumFractionDigits:1});
export const percentText=value=>value==null||!Number.isFinite(value)?'—':percent.format(value)+'%';
const width=(value,max)=>max>0?Math.max(0,Math.min(100,value/max*100)):0;

export const STATUS_TEXT={ok:'Dentro do planejado',warn:'Perto do limite',over:'Acima do planejado',none:'Sem planejado'};
const STATUS_CHIP={ok:'green',warn:'amber',over:'red',none:'muted'};
export const statusChip=status=>`<span class="chip ${STATUS_CHIP[status]||'muted'}">${STATUS_TEXT[status]||''}</span>`;

const signedMoney=value=>(value>0?'+':value<0?'−':'')+formatMoney(Math.abs(value));
const groupRows=snapshot=>{
 const recorded=new Set(snapshot.fleets.filter(row=>row.real).map(row=>row.group));
 return snapshot.groups.filter(group=>group.hasPlan||group.real||recorded.has(group.label));
};
const equipmentRows=snapshot=>snapshot.fleets.filter(row=>row.real>0)
 .sort((a,b)=>b.real-a.real||a.fleet.localeCompare(b.fleet,'pt-BR',{numeric:true})).slice(0,10);
const equipmentLabel=row=>row.equipment&&row.equipment!==row.fleet?`${row.fleet} · ${row.equipment}`:row.fleet;
const deviationLabel=row=>row.hasPlan&&row.deviation!=null?signedMoney(row.deviation):'—';

function tvCostTable(key,title,columns,rows,empty){
 const headings=columns.map(label=>`<th scope="col">${esc(label)}</th>`).join('');
 const cell=value=>{
  const [amount,detail]=Array.isArray(value)?value:[value,''];
  return `<td>${esc(amount)}${detail?` <small class="cost-tv-percent">(${esc(detail)})</small>`:''}</td>`;
 };
 const body=rows.map(([label,...cells])=>`<tr><th scope="row">${esc(label)}</th>${cells.map(cell).join('')}</tr>`).join('');
 return `<section class="panel cost-tv-report" data-tv-report="${key}"><h2 id="${key}-title">${esc(title)}</h2>${body?
  `<div class="table-wrap" role="region" aria-labelledby="${key}-title" tabindex="0"><table><thead><tr>${headings}</tr></thead><tbody data-tv-report-rows>${body}</tbody></table></div>`:
  `<p class="empty">${esc(empty)}</p>`}</section>`;
}

export function tvCostGroups(snapshot){
 const groups=groupRows(snapshot).map(group=>({label:group.label,...budgetComparison(group,group.hasPlan)}));
 groups.sort((a,b)=>Number(b.planned!==null)-Number(a.planned!==null)||(b.deviation??0)-(a.deviation??0)||a.label.localeCompare(b.label,'pt-BR'));
 const rows=groups.map(group=>[group.label,group.planned===null?'—':formatMoney(group.planned),formatMoney(group.realized),
  group.deviation===null?'—':[signedMoney(group.deviation),group.deviationPercent===null?'':(group.deviationPercent>0?'+':'')+percentText(group.deviationPercent)]]);
 return tvCostTable('costs-groups','Grupos e desvios',['Grupo','Planejado','Realizado','Desvio'],rows,'Sem custos ou orçamento aprovado por grupo no recorte.');
}

export function tvCostEquipment(snapshot){
 const rows=equipmentRows(snapshot).map(row=>[equipmentLabel(row),formatMoney(row.real)]);
 return tvCostTable('costs-equipment','Equipamentos mais caros',['Equipamento','Realizado'],rows,'Sem equipamentos com custo realizado no recorte.');
}

const OVERVIEW_ROWS=4;
const OVERVIEW_LABELS={groups:['Ver todos','Recolher grupos'],equipment:['Ver Top 10','Recolher ranking']};

function costOverviewTable(key,title,headings,rows,empty,expanded){
 const id=key==='groups'?'cost-overview-groups':'cost-top-body';
 const controls=rows.length>OVERVIEW_ROWS?`<button type="button" class="btn secondary no-print" data-action="cost-overview-more"
  data-id="${key}" aria-controls="${id}" aria-expanded="${expanded}">${OVERVIEW_LABELS[key][Number(expanded)]}</button>`:'';
 const mobileLabel=label=>`<span class="cost-overview-mobile-label" aria-hidden="true">${label}</span>`;
 const body=rows.length?`<table class="cost-overview-table" role="table"><thead role="rowgroup"><tr role="row">${headings.map(label=>`<th scope="col" role="columnheader">${label}</th>`).join('')}</tr></thead>
  <tbody id="${id}" role="rowgroup">${rows.map(([label,real,group],index)=>`<tr role="row"${index>=OVERVIEW_ROWS?` data-cost-more${expanded?'':' hidden'}`:''}>
   <th scope="row" role="rowheader">${esc(label)}</th><td role="cell">${group?mobileLabel(headings[1]):''}${formatMoney(real)}</td>
   ${group?`<td role="cell"${group.deviation>0?' class="red"':''}>${mobileLabel(headings[2])}${deviationLabel(group)}</td>`:''}
  </tr>`).join('')}</tbody></table>`:`<p id="${id}" class="empty">${esc(empty)}</p>`;
 return `<section class="panel cost-overview-panel" data-cost-overview="${key}"><div class="cost-overview-head"><h2>${title}</h2>${controls}</div>${body}</section>`;
}

export function costOverview(snapshot,{groups=false,equipment=false}={}){
 return '<div class="cost-overview">'+
  costOverviewTable('groups','Grupos e desvios',['Grupo','Realizado datado','Desvio orçado'],
   groupRows(snapshot).map(group=>[group.label,group.real,group]),'Sem custos ou orçamento aprovado por grupo no recorte.',groups)+
  costOverviewTable('equipment','Equipamentos mais caros',['Equipamento','Realizado datado'],
   equipmentRows(snapshot).map(row=>[equipmentLabel(row),row.real]),'Sem equipamentos com custo realizado no recorte.',equipment)+
  '</div>';
}

export function toggleCostOverviewRows(button){
 const table=button.closest('section')?.querySelector('tbody');
 if(!table)return false;
 const expanded=button.getAttribute('aria-expanded')!=='true';
 button.setAttribute('aria-expanded',String(expanded));
 button.textContent=OVERVIEW_LABELS[button.dataset.id][Number(expanded)];
 for(const row of table.querySelectorAll('[data-cost-more]'))row.hidden=!expanded;
 return expanded;
}

/* Barras ordenadas do maior para o menor, uma linha por item: nome, barra e valor. */
export function rankBars(items,{empty='Sem custos no recorte.'}={}){
 if(!items.length)return `<p class="empty">${esc(empty)}</p>`;
 const max=Math.max(...items.map(item=>item.value));
 return '<ol class="cost-rank">'+items.map((item,index)=>`<li class="cost-rank-row">
  <span class="cost-rank-name"><span class="cost-rank-pos" aria-hidden="true">${index+1}</span><span><strong>${esc(item.label)}</strong>${item.sub?`<small>${esc(item.sub)}</small>`:''}</span></span>
  <span class="cost-bar" role="img" aria-label="${esc(item.label)}: ${formatMoney(item.value)}"><i style="--w:${width(item.value,max).toFixed(2)}%"></i></span>
  <b class="cost-rank-value">${formatMoney(item.value)}${item.note?`<small>${esc(item.note)}</small>`:''}</b></li>`).join('')+'</ol>';
}

/* Planejado × realizado por equipamento. Em `percent` (padrão) cada linha mostra o realizado como % do planejado do próprio
   equipamento, com um traço azul em 100%: equipamentos de portes muito diferentes ficam comparáveis. Em `money` as duas
   barras (planejado e realizado) usam a mesma escala em reais. A barra de realizado muda de cor com a situação. */
export function compareBars(rows,{mode='percent',empty='Nenhum equipamento com custo planejado no recorte.'}={}){
 if(!rows.length)return `<p class="empty">${esc(empty)}</p>`;
 const percentMode=mode!=='money';
 const shares=rows.map(row=>row.share||0);
 const cap=Math.min(300,Math.max(120,Math.ceil(Math.max(...shares)/20)*20));
 const max=Math.max(...rows.flatMap(row=>[row.planned||0,row.real]));
 const legend=`<p class="cost-legend" aria-hidden="true">${percentMode?'<span><i class="swatch mark"></i>100% do planejado</span>':'<span><i class="swatch plan"></i>Planejado</span>'}
  <span><i class="swatch real"></i>Realizado</span><span><i class="swatch warn"></i>Perto do limite (90% ou mais)</span><span><i class="swatch over"></i>Acima do planejado</span></p>`;
 return legend+'<ul class="cost-compare">'+rows.map(row=>{
  const label=`${row.fleet}${row.equipment?' · '+row.equipment:''}`;
  const spoken=`${label}. Planejado ${row.planned==null?'não informado':formatMoney(row.planned)}, realizado ${formatMoney(row.real)}`+
   (row.share==null?'':`, ${percentText(row.share)} do planejado`)+`. ${STATUS_TEXT[row.status]}.`;
  const visual=percentMode&&row.share==null?'<span class="panel-copy">Sem base percentual</span>':percentMode?
   `<span class="cost-meter" role="img" aria-label="${esc(spoken)}"><i class="fill is-${row.status}" style="--w:${width(row.share||0,cap).toFixed(2)}%"></i><b style="--m:${width(100,cap).toFixed(2)}%"></b></span>`:
   `<span class="cost-pair" role="img" aria-label="${esc(spoken)}"><i class="cost-pair-plan" style="--w:${width(row.planned||0,max).toFixed(2)}%"></i>
    <i class="cost-pair-real is-${row.status}" style="--w:${width(row.real,max).toFixed(2)}%"></i></span>`;
  return `<li class="cost-compare-row">
   <span class="cost-rank-name"><span><strong>${esc(row.fleet)}</strong>${row.equipment?`<small>${esc(row.equipment)}</small>`:''}</span></span>
   ${visual}
   <span class="cost-compare-figures"><b>${formatMoney(row.real)}</b><small>${row.planned==null?'sem planejado':'de '+formatMoney(row.planned)+' · '+(row.share==null?'sem base percentual':percentText(row.share))}</small>${statusChip(row.status)}</span></li>`;
 }).join('')+'</ul>';
}

/* Lista compacta de códigos da planilha sem frota no PCM: código, linhas e total numa linha só (cabe no celular). */
export function unmatchedList(items){
 return '<ul class="cost-unmatched">'+items.map(item=>`<li><strong>${esc(item.code)}</strong><span>${new Intl.NumberFormat('pt-BR').format(item.lines)} ${item.lines===1?'linha':'linhas'}</span><b>${formatMoney(item.total)}</b></li>`).join('')+'</ul>';
}

const clip=(text,size)=>text.length>size?text.slice(0,size-1)+'…':text;

/* Pareto dos sistemas: colunas com a participação de cada sistema e linha com o acumulado, no mesmo eixo (% do total).
   Mostra os `limit` maiores e junta o resto em "Demais sistemas". `box` é a largura disponível em pixels. */
export function paretoChart(list,box=720,limit=8){
 if(!list.length)return '<p class="empty">Sem custos por sistema no recorte.</p>';
 const sum=list.reduce((total,item)=>total+item.total,0);
 const head=list.slice(0,limit);
 const rest=list.slice(limit);
 const entries=head.map(item=>({name:item.system,total:item.total,share:item.share,cumulative:item.cumulative}));
 if(rest.length){
  const total=rest.reduce((acc,item)=>acc+item.total,0);
  entries.push({name:'Demais sistemas ('+rest.length+')',total,share:total/sum*100,cumulative:100,folded:true});
 }
 const narrow=box<520, w=Math.max(280,Math.round(box)), h=narrow?300:330;
 const left=narrow?58:64, right=narrow?10:18, top=18, bottom=narrow?96:92;
 const plotW=w-left-right, plotH=h-top-bottom, slot=plotW/entries.length, bar=Math.min(24,slot*.6);
 const y=value=>top+plotH-value/100*plotH;
 const grid=[0,25,50,75,100].map(value=>`<line class="plot-grid" x1="${left}" x2="${w-right}" y1="${y(value)}" y2="${y(value)}"/>
  <text x="${left-8}" y="${y(value)+4}" text-anchor="end">${value}%</text>`).join('');
 const spoken=item=>`${item.name}: ${formatMoney(item.total)}, ${percentText(item.share)} do total, ${percentText(item.cumulative)} acumulado`;
 const columns=entries.map((item,index)=>{
  const x=left+slot*index+slot/2, top0=y(item.share), label=clip(item.name,narrow?12:16);
  return `<g class="pareto-col${item.folded?' is-folded':''}" tabindex="0" role="img" aria-label="${esc(spoken(item))}">
   <title>${esc(spoken(item))}</title>
   <rect class="pareto-hit" x="${x-slot/2}" y="${top}" width="${slot}" height="${plotH}"/>
   <path class="pareto-bar" d="M${x-bar/2} ${y(0)}V${top0+4}a4 4 0 0 1 4-4h${bar-8}a4 4 0 0 1 4 4V${y(0)}z"/>
   <text class="pareto-label" transform="translate(${x+4} ${y(0)+14}) rotate(-40)" text-anchor="end">${esc(label)}</text></g>`;
 }).join('');
 const points=entries.map((item,index)=>[left+slot*index+slot/2,y(item.cumulative)]);
 const line='M'+points.map(([x,yy])=>x.toFixed(1)+' '+yy.toFixed(1)).join(' L');
 const dots=points.map(([x,yy],index)=>`<circle class="pareto-dot" cx="${x.toFixed(1)}" cy="${yy.toFixed(1)}" r="4"><title>${esc(spoken(entries[index]))}</title></circle>`).join('');
 const first=entries[0];
 const table='<details class="cost-table-view"><summary>Ver tabela dos sistemas</summary><div class="table-wrap"><table><thead><tr><th scope="col">Sistema</th><th scope="col">Custo</th><th scope="col">Participação</th><th scope="col">Acumulado</th></tr></thead><tbody>'+
  list.map(item=>`<tr><td>${esc(item.system)}</td><td>${formatMoney(item.total)}</td><td>${percentText(item.share)}</td><td>${percentText(item.cumulative)}</td></tr>`).join('')+'</tbody></table></div></details>';
 return `<p class="cost-legend" aria-hidden="true"><span><i class="swatch real"></i>Participação do sistema</span><span><i class="swatch line"></i>Acumulado</span></p>
  <svg class="chart pareto" viewBox="0 0 ${w} ${h}" role="group" aria-label="Pareto dos sistemas mais caros. ${esc(first.name)} responde por ${percentText(first.share)} do custo total.">
   ${grid}<line class="pareto-80" x1="${left}" x2="${w-right}" y1="${y(80)}" y2="${y(80)}"/>
   ${columns}<path class="pareto-line" d="${line}"/>${dots}</svg>${table}`;
}

/* Quadro de uma importação: o que a planilha traz e o que muda na base (prévia antes de gravar). */
export function importSummary(review){
 const money=formatMoney, whole=value=>new Intl.NumberFormat('pt-BR').format(value);
 const facts=[
  ['Linhas lidas',whole(review.lines)],['Ordens de serviço',whole(review.orders)],['Códigos de equipamento',whole(review.codes)],
  ['Total da planilha',money(review.total)],
  ['Vinculado à reforma por frota e O.S.',money(review.matched_total)],
  [review.mode==='balance'?'Saldo vinculado na coleta':'Vinculado com data de lançamento',money(review.dated_total)],
  ['Vinculado sem data de lançamento',money(review.estimated_total)],
  ['Ordens novas / substituídas',whole(review.new_orders)+' / '+whole(review.replaced_orders)],
  ['Total da base depois da importação',money(review.total_after)]];
 const notes=[review.mode==='balance'?'Saldo acumulado por frota/O.S.; a data é a da coleta, não a do gasto. Valores ausentes serão mantidos.':review.mode==='incremental'?'Atualização incremental por ID estável.':'Retrato completo por frota/O.S.; confirme que todos os lançamentos desses pares estão presentes.'];
 if(review.mode==='balance'){notes.push(`${whole(review.balance_opening)} saldo(s) inicial(is); ${whole(review.balance_changed)} alteração(ões) líquidas: ${money(review.balance_variation)}. ${whole(review.balance_missing)} O.S. ausente(s), saldo preservado: ${money(review.balance_missing_total)}.`);}
 if(review.legacy_alias_orders)notes.push(whole(review.legacy_alias_orders)+' O.S. com grafias em lotes anteriores. O total considera o lote mais recente por código e O.S.');
 if(review.negative_lines)notes.push(`${whole(review.negative_lines)} linha(s) negativa(s) (estorno) somam ${money(review.negative_total)} e abatem o total.`);
 if(review.by_number?.length)notes.push('Associados só pelo número (confira): '+review.by_number.map(item=>esc(item.code)+' → '+esc(item.fleet)).join(', ')+'.');
 if(review.skipped)notes.push(`${whole(review.skipped)} linha(s) ignorada(s) por dados inválidos.`+(review.issues?.length?' '+review.issues.map(esc).join(' '):''));
 const unmatched=review.unmatched?.length?'<h3>Custos sem vínculo confirmado</h3><p class="panel-copy">Ficam guardados para conferir. Não entram no realizado da reforma.</p>'+
  unmatchedList(review.unmatched)+
  (review.unmatched_codes>review.unmatched.length?`<p class="panel-copy">E mais ${whole(review.unmatched_codes-review.unmatched.length)} código(s).</p>`:''):'';
 return `<dl class="details cost-facts">${facts.map(([label,value])=>`<div><dt>${label}</dt><dd>${value}</dd></div>`).join('')}</dl>`+
  notes.map(text=>`<p class="panel-copy">${text}</p>`).join('')+unmatched;
}

export {shortMoney};
