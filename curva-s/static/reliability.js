import {stories,story} from './reliability-stories.js';
let currentStory='balance';
import {csvCell} from './csv.js';
/* Confiabilidade: MTBF, MTTR, disponibilidade e backlog a partir das O.S. importadas.
   O cálculo é do servidor (reliability.py); esta tela só filtra, desenha e importa. Gráficos de uma série só,
   um eixo cada (MTBF e MTTR em gráficos separados), meta como linha tracejada com rótulo, valor no hover (title). */
import {esc,fmt} from './util.js';
import {icon} from './icons.js';
import {columns,fleetPanel,fleetPresentation} from './reliability-bars.js';
import {RELIABILITY_DEFAULT_PRESET,RELIABILITY_PRESETS,reliabilityPeriodLabel,reliabilityFilterLabels} from './reliability-context.js';
let ascending=false, fleetPage=0;
import {mountDataSource} from './data-source-ui.js';
import {reliabilityAuditPanel,reliabilityMetricsCSV,reliabilityHistoryCSV,reliabilityPopulation} from './reliability-audit.js';
import {criteriaImpact,criteriaRow,criteriaValues,eventSettings,fleetPeriodSettings,targetSettings} from './reliability-criteria.js';

const PRESETS=RELIABILITY_PRESETS;
const initialFilters=()=>({workshop:'',group:'',class:'',category:'',equipment:'',exclude_groups:[]});
const initialView=()=>({rank:'availability',preset:RELIABILITY_DEFAULT_PRESET,start:'',end:'',filters:initialFilters(),review:null,file:null});
let view=initialView(),currentMemory=null;
// Open panels survive local repaint, pagination and the parent page's data refresh.
const disclosureState=new Map();
const disclosure=(key,open=false)=>`data-rel-disclosure="${key}"${(disclosureState.get(key)??open)?' open':''}`;
function rememberDisclosures(host){
 for(const panel of host.querySelectorAll?.('[data-rel-disclosure]')||[])disclosureState.set(panel.dataset.relDisclosure,panel.open);
}

const num=(v,d=1)=>v==null?'—':fmt(v,d);
const hours=v=>v==null?'—':fmt(v,1)+' h';

function kpi(title,value,sub,tone='',glyph='trend'){
 return `<article class="kpi"><div class="kpi-title">${esc(title)}${icon(glyph)}</div><strong class="${tone}">${value}</strong>${sub?`<small>${sub}</small>`:''}</article>`;
}

const RANKS=[['availability','Menor disponibilidade'],['mtbf','Menor MTBF'],['mttr','Maior MTTR']];
const MIX_COLORS={falha:'var(--st-critical)',corretiva_planejada:'var(--agenda-corretiva)',preventiva:'var(--agenda-preventiva)',reforma:'var(--agenda-reforma)',outro:'var(--st-free)'};
const pct=v=>v==null?'—':fmt(v,1)+'%';
const days=hours;
const repair=v=>v==null?'—':fmt(v,1)+' h';
const errorMessage=(error,fallback)=>error instanceof TypeError||error?.name==='AbortError'||error?.status>=500?fallback:error?.message||fallback;
function rankRows(r,key){return r.rankings?.[key]||[];}
// Dedicated ranking cards: never transformed into generic responsive table cards.
export function rankingCards(rows,key,target,offset=0){
 const metrics=[['availability','Disponibilidade',e=>pct(e.availability)],['mtbf','MTBF',e=>hours(e.mtbf)],['mttr','MTTR',e=>hours(e.mttr)]];
 const main=metrics.find(m=>m[0]===key)||metrics[0];
 return `<div class="rel-rank-cards">${rows.map((e,i)=>`<article class="rel-rank-card"><div class="rel-rank-card-head"><span class="rel-rank-index">${String(offset+i+1).padStart(2,'0')}</span><div class="rel-rank-identity"><button type="button" class="rel-fleet-link" data-rel-fleet="${esc(e.equipment)}" title="Consultar histórico de O.S.">${esc(e.equipment)}</button><small>${esc(e.group||e.cls||'Sem grupo')}</small></div><div class="rel-rank-main${key==='availability'&&e.availability!=null&&e.availability<(e.target??target)?' is-low':''}"><small>${main[1]}</small><strong>${main[2](e)}</strong></div></div><dl class="rel-rank-card-metrics">${metrics.filter(m=>m[0]!==main[0]).map(m=>`<div><dt>${m[1]}</dt><dd>${m[2](e)}</dd></div>`).join('')}<div><dt>Exposição</dt><dd>${hours(e.exposure_hours)}</dd></div><div><dt>Falhas / encerradas</dt><dd>${num(e.failures,0)} / ${num(e.closed_failures,0)}</dd></div></dl>${e.no_recorded_stop?'<small class="rel-rank-status">Sem parada registrada</small>':''}</article>`).join('')||'<p class="empty">Sem registros no período.</p>'}</div>`;
}
function topTen(r,interactive=false){
 const rows=rankRows(r,'availability').slice(0,10);
 return `<section class="panel rel-model-ranking"><div class="panel-head"><h2>10 menores disponibilidades</h2>${interactive?'<button class="btn secondary no-print" data-rel="export">Exportar CSV</button>':''}</div>${interactive?'<p class="panel-copy">Selecione uma frota para filtrar o painel e abrir o histórico de O.S.</p>':''}${columns(rows.map(e=>({label:e.equipment,value:e.availability,target:e.target,fleet:interactive?e.equipment:''})),{target:r.target})}</section>`;
}
function monthAvailability(value,target){
 if(!Number.isFinite(value))return {status:'Sem exposição',delta:'—',tone:''};
 if(!Number.isFinite(target))return {status:'Sem meta',delta:'—',tone:''};
 const gap=Math.round((value-target)*100)/100;
 return {status:gap>=0?'Meta atingida':'Abaixo da meta',delta:(gap>0?'+':'')+fmt(gap,2)+' p.p.',tone:gap>=0?'met':'miss'};
}
function groupsPanel(r,interactive){
 const months=r.months||[];
 const groups=r.groups||[];
 const blocks=[];
 for(let i=0;i<months.length;i+=6){
  const slice=months.slice(i,i+6);
  blocks.push(table(['Grupo',...slice.map(m=>esc(m.month.slice(5)+'/'+m.month.slice(2,4)))],groups.map(g=>`<tr><th scope="row">${interactive?`<button type="button" data-rel-group="${esc(g.name)}">${esc(g.name)}</button>`:esc(g.name)}</th>${slice.map((_,j)=>{
   const v=g.by_month?.[i+j],target=g.targets_by_month?.[i+j]??g.target??r.target;
   const {status,delta,tone}=monthAvailability(v,target);
   return `<td class="rel-heat ${tone}"><strong>${pct(v)}</strong><small class="rel-month-status">${status}</small>${tone?`<small class="rel-month-status">Meta ${pct(target)} · ${delta}</small>`:''}</td>`;
  }).join('')}</tr>`), '', !interactive));
 }
 const panel=body=>`<section class="panel rel-model-groups"><h2>Disponibilidade mensal por grupo</h2><small>Metas por grupo e vigência · — sem exposição no mês</small>${body}</section>`;
 if(!blocks.length)return panel('<p class="empty">Sem meses no período.</p>');
 return interactive?panel(blocks.join('')):blocks.map(panel).join('');
}
function mixPanel(r){
 const rows=r.distribution||[], total=r.distribution_hours||0;
 const ordered=[...rows].sort((a,b)=>(b.hours||0)-(a.hours||0));
 return `<section class="panel rel-model-mix"><div class="panel-head"><h2>Composição das horas de O.S.</h2><b>${hours(total)}</b></div>${total>0?`<div class="story-mix-track" role="img" aria-label="${esc(ordered.map(e=>e.label+': '+pct(e.hour_share)).join('; '))}">${ordered.filter(e=>e.hour_share>0).map(e=>`<i style="background:${MIX_COLORS[e.key]||MIX_COLORS.outro};flex-basis:${Math.max(0,Math.min(100,Number(e.hour_share)||0))}%" title="${esc(e.label)} · ${pct(e.hour_share)}"></i>`).join('')}</div>`:''}<div class="story-mix-legend" data-rel-tv-rows>${ordered.map(e=>`<div><i style="background:${MIX_COLORS[e.key]||MIX_COLORS.outro}"></i><span>${esc(e.label)}</span><b>${hours(e.hours)}</b><strong>${pct(e.hour_share)}</strong></div>`).join('')||'<p class="empty">Sem registros no recorte.</p>'}</div><small class="story-note">Soma por O.S.; intervalos podem se sobrepor.</small></section>`;
}
function times(r,interactive=true){return `<div class="rel-time-pair">${monthlyMetric(r,'mtbf','MTBF mês a mês',interactive)}${monthlyMetric(r,'mttr','MTTR mês a mês',interactive)}</div>`;}
function model(r){return `<div class="rel-charts-layout">${topTen(r,true)}${fleetPanel(r,ascending,fleetPage)}${groupsPanel(r,true)}${mixPanel(r)}</div>`;}

export function groupAvailabilityPanel(r,interactive=true){
 const rows=[...(r.groups||[])].sort((a,b)=>(a.availability==null)-(b.availability==null)||(a.availability??101)-(b.availability??101)||String(a.name).localeCompare(String(b.name),'pt-BR'));
 const entries=rows.map(group=>{
  const target=Number(group.target??r.target)||0,targetAt=Math.max(0,Math.min(100,target));
  const known=Number.isFinite(group.availability),value=known?Math.max(0,Math.min(100,group.availability)):0;
  const gap=known?group.availability-target:null;
  const tone=known?(gap>=0?'green':'red'):'muted';
  const label=interactive?`<button type="button" class="rel-group-link" data-rel-group="${esc(group.name)}">${esc(group.name)}</button>`:`<strong>${esc(group.name)}</strong>`;
  const difference=gap==null?'Sem exposição':(gap>0?'+':'')+fmt(gap,1)+' p.p.';
  const description=group.name+': '+(known?fmt(group.availability,1)+'%; meta '+fmt(target,1)+'%; desvio '+difference:'sem exposição calculável');
  return `<article class="rel-group-row"><div class="rel-group-name">${label}<small>${fmt(group.equipment||0,0)} de ${fmt(group.registered??group.equipment??0,0)} frotas · meta ${pct(target)}</small></div><div class="rel-group-track" role="img" aria-label="${esc(description)}"><i class="${tone}" style="width:${value}%"></i><span class="rel-group-target" style="left:${targetAt}%"></span></div><div class="rel-group-value"><strong class="${tone}">${pct(group.availability)}</strong><small class="${tone}">${difference}</small></div></article>`;
 }).join('');
 return `<section class="panel rel-group-availability"><div class="panel-head"><div><h2>Disponibilidade por grupo</h2><p class="panel-copy">Desvio em relação à meta · menor disponibilidade primeiro</p></div><span class="rel-meta-badge">Meta ponderada ${pct(r.target)}</span></div><div class="rel-group-scale" aria-hidden="true"><span>0%</span><span>50%</span><span>100%</span></div><div class="rel-group-comparison"${interactive?'':' data-rel-tv-rows'}>${entries||'<p class="empty">Sem grupos com dados neste período.</p>'}</div><p class="rel-chart-caption">Traço pontilhado: meta. Frotas com exposição calculada / cadastradas.</p></section>`;
}

function table(headers,rows,cls='',paginate=false){
 return `<div class="table-wrap"><table class="rel-table ${cls}"><thead><tr>${headers.map(h=>`<th scope="col">${h}</th>`).join('')}</tr></thead><tbody${paginate?' data-rel-tv-rows':''}>${rows.join('')||`<tr><td colspan="${headers.length}" class="empty">Sem registros.</td></tr>`}</tbody></table></div>`;
}

function select(name,label,value,options,all){
 return `<label>${esc(label)}<select data-rel-filter="${name}"><option value="">${esc(all)}</option>${options.map(o=>{const [v,l]=Array.isArray(o)?o:[o,o];return `<option value="${esc(v)}"${v===value?' selected':''}>${esc(l)}</option>`;}).join('')}</select></label>`;
}

function toolbar(payload,canPrint=false){
 const f=payload.filters||{};
 return `<section class="panel rel-toolbar no-print"><div class="rel-presets" role="group" aria-label="Período">${PRESETS.map(([k,l])=>`<button type="button" class="chip-btn${view.preset===k?' is-on':''}" data-rel-preset="${k}" aria-pressed="${view.preset===k}">${l}</button>`).join('')}
  ${view.preset==='custom'?`<label>De <input type="date" data-rel-date="start" value="${esc(view.start)}" aria-describedby="rel-period-error"></label><label>Até <input type="date" data-rel-date="end" value="${esc(view.end)}" aria-describedby="rel-period-error"></label><button type="button" class="btn secondary" data-rel="apply">Aplicar</button>`:''}</div>
  <p id="rel-period-error" class="notice" role="alert" hidden></p>
  <div class="rel-filters">${select('group','Grupo',view.filters.group,f.groups||[],'Todos')}
  ${select('class','Classe',view.filters.class,f.classes||[],'Todas')}${select('equipment','Frota',view.filters.equipment,f.equipment||[],'Todas')}
  <button type="button" class="btn secondary" data-rel="reset">Limpar filtros</button>${canPrint?`<button type="button" class="btn secondary" data-action="print">${icon('printer')} Salvar PDF</button>`:''}</div><details class="rel-exclude" ${disclosure('exclude',!!view.filters.exclude_groups?.length)}><summary>Excluir grupos (${view.filters.exclude_groups?.length||0})</summary><div class="rel-exclude-list">${(f.groups||[]).map(g=>`<label><input type="checkbox" data-rel-exclude value="${esc(g)}"${view.filters.exclude_groups?.includes(g)?' checked':''}> ${esc(g)}</label>`).join('')}</div><button type="button" class="btn secondary" data-rel="apply-exclusions">Aplicar exclusões</button></details></section>`;
}

function kpiRow(r,interactive=false){
 const target=r.target, tone=r.availability==null?'':r.availability>=target?'green':'red';
 const gap=r.availability==null?'Sem dados suficientes':`${fmt(Math.abs(r.availability-target),1)} p.p. ${r.availability>=target?'acima':'abaixo'} da meta`;
 const p=reliabilityPopulation(r);
 const population=`<br>${fmt(p.calculated,0)} de ${fmt(p.registered,0)} frotas cadastradas com cálculo · ${p.label}`;
 const audit=interactive&&r.audit?'<br><button type="button" class="rel-fleet-link no-print" data-rel="audit">Conferir base do cálculo</button>':'';
 return `<div class="grid kpis rel-kpis rel-model-kpis" data-rel-tv-rows>
  ${kpi('Disponibilidade',pct(r.availability),`Meta ${fmt(target,1)}% · ${gap}${population}${audit}`,tone)}
  ${kpi('MTBF',days(r.mtbf),'Horas disponíveis por evento de falha · calendário de 24 h por dia ativo','','time')}
  ${kpi('MTTR · tempo total',repair(r.mttr),r.mttr_cohort==='entered_period'?'Eventos iniciados no período e encerrados até o corte · inclui esperas':'Eventos encerrados no período · inclui esperas','','workshop')}
  ${kpi('Quantidade de falhas',fmt(r.failures,0),`${fmt(r.open_failures,0)} abertas no corte`,'','alert')}
 </div>`;
}
const monthLabel=month=>month.slice(5)+'/'+month.slice(0,4);
const chartMonth=month=>month.slice(5)+'/'+month.slice(2,4);
const monthRow=(m,values)=>`<tr><th scope="row">${esc(monthLabel(m.month))}</th>${values.map(value=>`<td>${value}</td>`).join('')}</tr>`;
function monthlyTable(key,r,headers,fields,interactive){
 if(!interactive)return '';
 return `<details class="rel-monthly-data" ${disclosure('month-'+key)}><summary>Consultar dados em tabela</summary>
  ${table(['Mês',...headers],(r.months||[]).map(m=>monthRow(m,fields(m))))}</details>`;
}
export function monthlyAvailability(r,interactive=true){
 const months=r.months||[];
 const data=monthlyTable('availability',r,['Disponibilidade','Meta','Desvio','Situação','Exposição','Horas paradas'],m=>{
  const {status,delta}=monthAvailability(m.availability,m.target);
  return [pct(m.availability),pct(m.target),delta,status,hours(m.calendar),hours(m.stopped)];
 },interactive);
 return `<section class="panel rel-monthly"><h2>Disponibilidade mês a mês</h2>${columns(months.map(m=>({label:chartMonth(m.month),value:m.availability,target:m.target})),{target:r.target})}${r.unconfirmed?'<small>Cobertura parcial de exposição no período consultado.</small>':''}${data}</section>`;
}
export function monthlyMetric(r,key,title,interactive=true){
 const mtbf=key==='mtbf';
 const headers=mtbf?['MTBF','Horas disponíveis','Eventos de falha iniciados']:['MTTR','Duração total dos eventos','Eventos na coorte do MTTR'];
 const data=monthlyTable(key,r,headers,m=>[hours(m[key]),hours(mtbf?m.operating_hours:m.repair_hours),num(mtbf?m.failures:m.closed_failures,0)],interactive);
 return `<section class="panel rel-monthly rel-monthly-${key}"><h2>${esc(title)}</h2>${columns((r.months||[]).map(m=>({label:chartMonth(m.month),value:m[key]})),{unit:' h',limit:null})}${data}</section>`;
}
function report(r,payload,query,returnFromHistory){
 const br=v=>String(v||'').slice(0,10).split('-').reverse().join('/');
 const q=r.quality||{};
 const quality=`<details class="panel rel-method" ${disclosure('method')}><summary>Método, classificação e qualidade dos dados</summary><p>${esc(r.method||'')}</p><p>Exposição de calendário: 24 horas por dia ativo. O MTBF deste painel não usa horímetro. Os motivos da fonte seguem as regras de classificação e os ajustes cadastrados em Critérios.</p>
 <ul><li>${fmt(q.overlapping_equipment,0)} equipamento(s) com O.S. simultâneas: ${hours(q.overlap_hours)} de sobreposição não duplicadas.</li>
 <li>${fmt(q.unknown_equipment||0,0)} códigos não cadastrados · ${fmt(q.excluded_orders||0,0)} O.S. excluídas do cálculo (base importada inteira).</li>
 <li>${fmt(r.no_stop,0)} frotas com cobertura confirmada e 100% de disponibilidade registrada.</li>
 <li>${fmt(r.registered-r.equipment-r.inactive,0)} frotas sem dados suficientes · ${fmt(r.inactive,0)} fora da vigência ativa ou arquivadas sem vigência informada.</li>
 <li>Falhas: ${esc(payload.settings.failure.map(k=>payload.categories.find(c=>c[0]===k)?.[1]).join(', '))}. Parada: ${esc(payload.settings.downtime.map(k=>payload.categories.find(c=>c[0]===k)?.[1]).join(', '))}.</li></ul></details>`;
 const history=query.filters.equipment?`<section class="panel rel-fleet-history" tabindex="-1"><div class="panel-head"><h2>Histórico de O.S. · ${esc(query.filters.equipment)}</h2><div class="actions"><button type="button" class="btn secondary" data-rel="all-fleets">${returnFromHistory?'Voltar ao filtro anterior':'Todas as frotas'}</button><button type="button" class="btn secondary" data-rel="export-history">Exportar esta página de O.S.</button></div></div><p class="panel-copy">${fmt(r.history_total||0,0)} O.S. no recorte · página ${(r.history_page||0)+1}/${r.history_pages||1}. Horas individuais podem se sobrepor; a disponibilidade usa a união por frota.</p>${table(['O.S.','Tipo','Oficina','Entrada','Saída registrada','Situação no corte','Cálculo'],(r.history||[]).map(o=>`<tr><td>${esc(o.os)}</td><td>${esc(o.motive)}</td><td>${esc(o.workshop)}</td><td>${esc(br(o.entered))} ${esc(o.entered?.slice(11,16)||'')}</td><td>${o.closed?esc(br(o.closed)+' '+o.closed.slice(11,16)):'Aberta'}</td><td>${o.open_at_cut?'Aberta no corte':'Encerrada no corte'}</td><td>${o.failure_counted?'Conta um evento de falha':o.linked_event&&!o.event_representative?'O.S. vinculada ao mesmo evento':'Não conta falha neste período'}${o.failure_event?`<small>${esc(o.failure_event.replace(/^(event|os):/,''))}</small>`:''}<small>${o.repair_counted?'MTTR: '+hours(o.repair_hours):o.event_repair_counted?'MTTR contado uma vez no evento vinculado':'Não compõe MTTR'} · parada individual ${hours(o.stopped_hours)}</small></td></tr>`))}${r.history_pages>1?`<div class="actions no-print"><button type="button" class="btn secondary" data-rel="history-previous"${r.history_page?'':' disabled'}>O.S. anteriores</button><span>Página ${r.history_page+1}/${r.history_pages}</span><button type="button" class="btn secondary" data-rel="history-next"${r.history_page+1<r.history_pages?'':' disabled'}>Próximas O.S.</button></div>`:''}</section>`:'';
 const last=payload.source_info?.latest_import||payload.batches?.[0];
 const p=reliabilityPopulation(r);
 const context=`<section class="rel-model-context" aria-label="Contexto dos indicadores"><div><strong>${esc(reliabilityPeriodLabel(query.preset))}</strong><span>${esc(br(r.period.start))} a ${esc(br(r.period.end))}</span></div><p>${reliabilityFilterLabels(query.filters).map(esc).join(' · ')}</p><div class="rel-context-tags"><span>O.S. importadas</span><span>Calendário · 24 h/dia ativo</span><span>${fmt(p.calculated,0)} de ${fmt(p.registered,0)} frotas cadastradas com cálculo</span><span>${p.label}</span></div>${last?`<small>Última importação da fonte: ${esc(new Date(last.stamp).toLocaleString('pt-BR',{timeZone:'America/Sao_Paulo'}))} · ${Math.max(0,Math.floor((Date.now()-new Date(last.stamp).getTime())/86400000))} dia(s) desde a coleta</small>`:'<small>Sem importação identificada para este recorte.</small>'}</section>`;
 const main=`<div class="rel-primary-charts">${groupAvailabilityPanel(r)}${monthlyAvailability(r)}</div>${times(r)}`;
 const complementary=`<details class="panel rel-complementary" ${disclosure('analysis')}><summary>Análises complementares</summary><div class="rs-tabs no-print" role="group" aria-label="Análise de confiabilidade">${Object.entries(stories).map(([key,title])=>`<button type="button" class="btn secondary" data-rel-story="${key}" aria-pressed="${currentStory===key}">${title}</button>`).join('')}</div>${story(r,currentStory)}</details>`;
 return context+kpiRow(r,true)+main+history+`<details class="panel rel-detail" ${disclosure('charts')}><summary>Detalhamento dos indicadores</summary>${model(r,true,view.rank)}</details>`+complementary+quality+sourceReconciliation(payload)+reliabilityAuditPanel(r);
}

function motiveSettings(payload){
 const motives=payload.motives||[];
 if(!motives.length)return '';
 const overrides=payload.settings.motive_categories||{};
 return `<fieldset class="rel-motive-settings"><legend>Classificação dos motivos da fonte</legend><p class="panel-copy">Confirme o que representa falha, corretiva planejada ou preventiva. A classificação altera os indicadores; o texto da O.S. é preservado.</p><div class="rel-motive-list">${motives.map((entry,index)=>`<label><span><strong>${esc(entry.motive)}</strong><small>${fmt(entry.count,0)} O.S. · ${entry.override?'Classificação ajustada':'Regra automática'}</small></span><select data-rel-motive="${index}" aria-label="Classificação de ${esc(entry.motive)}"><option value="">Usar regra automática</option>${payload.categories.map(([key,name])=>`<option value="${esc(key)}"${overrides[entry.motive]===key?' selected':''}>${esc(name)}</option>`).join('')}</select><small>Atual: ${esc(payload.categories.find(([key])=>key===entry.category)?.[1]||entry.category)}</small></label>`).join('')}</div></fieldset>`;
}

const reconciliationLabels={source_missing:'O.S. não importada',source_open:'O.S. ainda aberta na fonte',source_closed:'O.S. encerrada na fonte'};
function sourceReconciliation(payload){
 const source=payload.source_info,rec=source?.reconciliation;
 if(!rec)return '';
 const page=rec.page||0,pages=rec.pages||1;
 return `<details class="panel rel-source-reconciliation" ${disclosure('source-reconciliation')}><summary>Conferir encerramentos do PCM com a fonte da oficina</summary>
 <p class="panel-copy">Os indicadores continuam usando as O.S. importadas. Encerrar uma etapa no PCM não cria uma falha nem encerra a O.S. da fonte; esta conferência mostra o que precisa ser conciliado. A conferência considera os encerramentos até agora em todo o seu escopo autorizado, independentemente do período selecionado para os indicadores.</p>
 <p>${fmt(rec.source_missing||0,0)} referência(s) sem O.S. importada · ${fmt(rec.source_open||0,0)} ainda aberta(s) na fonte · ${fmt(rec.without_order||0,0)} etapa(s) encerrada(s) sem número de O.S.</p>
 <div class="actions no-print"><label>Situação da fonte<select data-rel-reconciliation>${Object.entries({'':'Todas',...reconciliationLabels}).map(([key,label])=>`<option value="${key}"${(rec.disposition||'')===key?' selected':''}>${label}</option>`).join('')}</select></label>
 <button type="button" class="btn secondary" data-rel="reconciliation-export"${rec.matched===0?' disabled':''}>Exportar recorte CSV</button></div>
 <p data-rel-reconciliation-status role="status"></p>
 ${table(['Frota','O.S.','Etapas encerradas no PCM','Situação da fonte'],(rec.items||[]).map(row=>`<tr><td>${esc(row.fleet)}</td><td>${esc(row.os)}</td><td>${fmt(row.completed_stages,0)}</td><td>${esc(reconciliationLabels[row.disposition]||row.disposition)}</td></tr>`))}
 <div class="actions no-print"><button type="button" class="btn secondary" data-rel="reconciliation-previous"${page?'':' disabled'}>Anterior</button> <span>Página ${page+1} de ${pages} · ${fmt(rec.matched??rec.total,0)} referências</span> <button type="button" class="btn secondary" data-rel="reconciliation-next"${page+1<pages?'':' disabled'}>Próxima</button></div></details>`;
}

function importPanel(payload,canImport,canClear){
 if(!canImport)return '';
 const last=payload.batches?.[0];
 const cats=payload.categories, s=payload.settings;
 const checks=(key)=>cats.map(([k,l])=>`<label class="check"><input type="checkbox" name="${key}" value="${k}"${s[key].includes(k)?' checked':''}> ${esc(l)}</label>`).join('');
 const r=view.review;
 const review=r?`<div class="rel-review" role="status"><h3>Conferência da planilha</h3>
  <p><strong>${fmt(r.rows,0)}</strong> O.S. na aba <b>${esc(r.sheet)}</b>, de ${esc(r.first.split('-').reverse().join('/'))} a ${esc(r.last.split('-').reverse().join('/'))}, em ${fmt(r.equipment,0)} equipamentos.
   Novas: <b>${fmt(r.inserted,0)}</b> · atualizadas: <b>${fmt(r.updated,0)}</b> · iguais: ${fmt(r.unchanged,0)} · ignoradas: ${fmt(r.skipped,0)} · abertas: ${fmt(r.open,0)}.</p>
  <p class="panel-copy">${Object.entries(r.categories).map(([k,v])=>esc(k)+': '+fmt(v,0)).join(' · ')}</p>
  ${r.issues.length?`<ul class="rel-issues">${r.issues.map(i=>`<li>${esc(i)}</li>`).join('')}</ul>`:''}
  <div class="actions"><button type="button" class="btn primary" data-rel="import">Importar ${fmt(r.inserted+r.updated,0)} O.S.</button><button type="button" class="btn secondary" data-rel="cancel-review">Cancelar</button></div></div>`:'';
 return `<details class="panel rel-admin no-print" ${disclosure('import',!payload.total||!!r)}><summary><b>Importar O.S. e critérios</b> <small>${payload.total?fmt(payload.total,0)+' O.S. guardadas'+(last?' · última importação '+esc(new Date(last.stamp).toLocaleString('pt-BR'))+' por '+esc(last.author):''):'Nenhuma O.S. importada'}</small></summary>
  <details class="rel-admin-section" ${disclosure('source',!payload.total||!!r)}><summary>Fonte</summary><h3>Planilha de ordens de serviço</h3><p class="panel-copy">Planilha Excel com código da O.S., frota e datas. Uma O.S. repetida atualiza o registro existente.</p>
   <details><summary>Colunas aceitas da planilha</summary><p>Cod O.S., Cod.Eqp/CC/Agd (ou Equipamento), Oficina, Motivo, Cab. - Agente, Data de Entrada, Data de Comunicação, Data de Previsão, Data de Saída e Observação.</p></details>
   <div class="actions"><button type="button" class="btn secondary" data-rel="pick">Escolher planilha (.xlsx)</button><input type="file" accept=".xlsx,.xlsm" data-rel-file hidden><span class="panel-copy" data-rel-status role="status"></span></div>${review}
   ${canClear?'<div data-source-host></div>':''}${canClear&&payload.total?'<div class="actions"><button type="button" class="btn danger" data-rel="clear">Excluir O.S. importadas</button></div>':''}</details>
  <form class="rel-settings" data-rel-settings>
   <details class="rel-admin-section" ${disclosure('classification')}><summary>Classificação e vínculos</summary>
   <fieldset><legend>Nomes das manutenções</legend>${cats.map(([key,name])=>`<label>${esc(name)}<input name="alias_${key}" maxlength="48" placeholder="Usar nome padrão" value="${esc(s.category_labels?.[key]||'')}"></label>`).join('')}</fieldset>
   <fieldset><legend>Conta como falha (MTBF e MTTR)</legend>${checks('failure')}</fieldset>
   <fieldset><legend>Conta como tempo parado (disponibilidade)</legend>${checks('downtime')}</fieldset>
   ${motiveSettings(payload)}${eventSettings(payload)}</details>
   <details class="rel-admin-section" ${disclosure('coverage')}><summary>Cobertura</summary>
   <p class="panel-copy">Confirme o intervalo e as frotas para as quais a fonte contém todas as paradas, inclusive O.S. abertas anteriormente. Cadastros futuros não herdam essa confirmação.</p>
   <label>Cobertura confirmada de<input type="date" name="coverage_start" value="${esc(s.coverage_start||'')}"></label><label>Até (inclusive)<input type="date" name="coverage_end" value="${esc(s.coverage_end||'')}"></label>
   <label>Frotas incluídas na cobertura<textarea name="coverage_fleets" rows="4" placeholder="1989&#10;1991">${esc((s.coverage_fleets||[]).join('\n'))}</textarea></label>
   <button type="button" class="btn secondary" data-rel="coverage-catalog">Preencher com as frotas ativas do cadastro</button>
   <label class="check"><input type="checkbox" name="confirm_coverage"> Reconfirmar esta cobertura com a importação atual</label>
   ${s.coverage_start&&!s.coverage_fleets?.length?'<p class="notice" role="status">A cobertura anterior não registrava a população. Confira e salve as frotas incluídas para habilitar 100% sem O.S. de parada.</p>':''}
   ${fleetPeriodSettings(payload)}</details>
   <details class="rel-admin-section" ${disclosure('targets')}><summary>Metas e MTTR</summary>${targetSettings(payload)}</details>
   <div class="actions"><button type="submit" class="btn secondary">Revisar impacto dos critérios</button></div>
   <p class="notice" data-rel-notice role="alert"></p><div data-rel-criteria-review></div></form></details>`;
}

export function rankingCSV(report, rank){
 const p=reliabilityPopulation(report);
 const header=['Equipamento','Grupo','Classe','Disponibilidade %','Falhas','MTBF h','MTTR h','Horas paradas','O.S. abertas','O.S. no período','Início','Corte exclusivo','Frotas calculadas no recorte','Frotas cadastradas no recorte','Cobertura do recorte'];
 const rows=rankRows(report,rank).map(e=>[e.equipment,e.group,e.cls,e.availability,e.failures,e.mtbf,e.mttr,e.stopped,e.open,e.orders,report.period?.start,report.audit?.cutoff||report.period?.end,p.calculated,p.registered,p.label]);
 return '\ufeff'+[header,...rows].map(row=>row.map(csvCell).join(';')).join('\r\n');
}

export async function mountReliability(host,{api,can,isAdmin,canPrint=false,maintenance=false,memory}){
 if(!host)return;
 if(memory&&memory!==currentMemory){
  currentMemory=memory;view=initialView();ascending=false;fleetPage=0;currentStory='balance';disclosureState.clear();
 }
 const last=memory?.[maintenance?'maintenance':'report'];
 let payload=last?.payload||null, confirmedQuery=last?.query||null, retryQuery=null, feedback='', failure='', loading=false, periodError='';
 let generation=0, criteriaVersion=0, criteriaPending=false, reviewedCriteria='', orderTimer=null;
 const readQuery=()=>({preset:view.preset,start:view.start,end:view.end,filters:{...view.filters}});
 const focus=(selector,scroll=false)=>{
  const target=host.querySelector(selector);
  if(scroll)target?.scrollIntoView?.({block:'start'});
  target?.focus?.({preventScroll:true});
 };
 const statusHtml=()=>`${feedback?`<p class="notice" role="status">${esc(feedback)}</p>`:''}
  ${loading?'<p role="status">Atualizando indicadores…</p>':''}
  ${failure?`<div class="panel page-error" role="alert"><h2>Não foi possível atualizar</h2><p>${esc(failure)}</p>${payload?.report?'<p>Resultados da última consulta concluída.</p>':''}<button type="button" class="btn secondary" data-rel="retry">Tentar novamente</button></div>`:''}`.trim();
 const paintStatus=()=>{
  const hint=host.querySelector('[data-rel-query-status]');
  if(hint)hint.innerHTML=statusHtml();
  const period=host.querySelector('#rel-period-error');
  if(period){period.hidden=!periodError;period.textContent=periodError;}
  if(!periodError)for(const field of host.querySelectorAll?.('[data-rel-date][aria-invalid]')||[])field.removeAttribute('aria-invalid');
 };
 const paint=()=>{
  rememberDisclosures(host);
  const priorForm=host.querySelector('[data-rel-settings]')||last?.form;
  const canImport=payload&&can('config')&&payload.administration?.can_import!==false,canClear=payload&&isAdmin()&&payload.administration?.can_clear!==false;
  const body=payload?.report?report(payload.report,payload,confirmedQuery,view.historyReturn):payload?`<section class="panel"><h2>Nenhuma O.S. importada</h2><p class="panel-copy">${canImport?'Importe a planilha de ordens de serviço abaixo para calcular MTBF, MTTR e disponibilidade.':'Peça ao administrador ou ao planejador para importar a planilha de ordens de serviço.'}</p></section>`:'';
  const administration=canImport?importPanel(payload,canImport,canClear):payload&&can('config')?`<section class="panel"><h3>Administração da fonte</h3><p class="panel-copy">${esc(payload.administration?.reason||'A alteração da fonte exige acesso corporativo.')}</p><p class="panel-copy">A consulta dos indicadores permanece disponível para as frotas do seu escopo.</p></section>`:'';
  host.innerHTML=(maintenance?'':toolbar(payload||{},canPrint&&!!payload?.report))+`<div data-rel-query-status class="no-print">${statusHtml()}</div>`+(maintenance?'':body)+administration;
  if(priorForm?.matches?.('[data-dirty]'))host.querySelector('[data-rel-settings]')?.replaceWith(priorForm);
  paintStatus();
  if(maintenance)host.querySelector('.rel-admin')?.setAttribute('open','');
  if(canClear)void mountDataSource(host.querySelector('[data-source-host]'),{api,dataset:'os',onImported:()=>load()});
 };
 const load=async(query=readQuery())=>{
  const current=++generation;
  const longPeriod=(Date.parse(query.end)-Date.parse(query.start))/86_400_000>=1100;
  if(!maintenance&&query.preset==='custom'&&(!query.start||!query.end||query.end<query.start||longPeriod)){
   loading=false;failure='';retryQuery=null;
   periodError=!query.start||!query.end?'Informe as duas datas.':longPeriod?'Escolha um intervalo de até 1.100 dias.':'A data final deve ser igual ou posterior à inicial.';
   host.removeAttribute('aria-busy');paintStatus();
   const field=host.querySelector(query.start?'[data-rel-date=end]':'[data-rel-date=start]');
   field?.setAttribute('aria-invalid','true');field?.focus();
   return false;
  }
  periodError='';loading=true;failure='';retryQuery=null;
  host.setAttribute('aria-busy','true');paintStatus();
  try{
   const rec=payload?.source_info?.reconciliation;
   const next=await api('reliability',maintenance?{maintenance:true}:{...query,
    reconciliation_view:{page:rec?.page||0,disposition:rec?.disposition||''}});
   if(current!==generation||!host.isConnected)return false;
   if(confirmedQuery&&['preset','start','end'].some(key=>confirmedQuery[key]!==query[key]))fleetPage=0;
   payload=next;confirmedQuery=query;loading=false;
   if(last){last.payload=payload;last.query=query;}
   paint();return true;
  }catch(error){
   if(current!==generation||!host.isConnected)return false;
   loading=false;retryQuery=query;
   failure=errorMessage(error,'A consulta ficou indisponível. Verifique a conexão e tente novamente.');
   if([401,403].includes(error.status)){
    payload=null;confirmedQuery=null;
    if(last){delete last.payload;delete last.query;delete last.form;}
    paint();
   }else paintStatus();
   return false;
  }finally{if(current===generation)host.removeAttribute('aria-busy');}
 };
 const changeCriteria=form=>{
  if(last)last.form=form;
  ++criteriaVersion;form.setAttribute('data-dirty','');reviewedCriteria='';
  form.querySelector('[data-rel-criteria-review]')?.replaceChildren();
  const notice=form.querySelector('[data-rel-notice]');
  if(notice)notice.textContent='';
 };
 const download=(content,filename)=>{
  const url=URL.createObjectURL(new Blob([content],{type:'text/csv;charset=utf-8'}));
  const link=document.createElement('a');link.href=url;link.download=filename;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
 };
 let reconBusy=false;
 const reconcile=async(action)=>{
  const rec=payload?.source_info?.reconciliation,container=host.querySelector('.rel-source-reconciliation');
  if(reconBusy||!rec||!container)return;
  const select=container.querySelector('[data-rel-reconciliation]'),status=container.querySelector('[data-rel-reconciliation-status]');
  const disposition=select.value,currentPayload=payload;
  const query=async page=>(await api('reliability',{reconciliation:{page,disposition}})).source_info;
  const controls=[...container.querySelectorAll('button:not(:disabled),select')];
  reconBusy=true;controls.forEach(control=>control.disabled=true);
  status.textContent=action==='export'?'Preparando CSV…':'Consultando referências…';
  try{
   if(action==='export'){
    const first=(await query(0)).reconciliation,rows=[...first.items];
    for(let page=1;page<first.pages;page++){
     const next=(await query(page)).reconciliation;
     if(next.snapshot!==first.snapshot)throw Error('A fonte mudou durante a exportação. Consulte novamente.');
     rows.push(...next.items);
    }
    if(!host.isConnected||payload!==currentPayload)return;
    const records=[['Frota','O.S.','Etapas encerradas no PCM','Situação da fonte'],...rows.map(row=>[row.fleet,row.os,row.completed_stages,reconciliationLabels[row.disposition]])];
    download(records.map(row=>row.map(csvCell).join(';')).join('\r\n'),'PCM-conciliacao-os.csv');
    status.textContent='Arquivo gerado.';
   }else{
    const offset=action==='next'?1:action==='previous'?-1:0;
    const source=await query(offset?Math.max(0,(rec.page||0)+offset):0);
    if(!host.isConnected||payload!==currentPayload)return;
    payload={...payload,source_info:source};if(last)last.payload=payload;
    paint();focus('[data-rel-reconciliation]');
   }
  }catch(error){
   select.value=rec.disposition||'';status.textContent=errorMessage(error,'Não foi possível consultar a conciliação.');
  }finally{reconBusy=false;controls.forEach(control=>control.disabled=false);}
 };
 host.addEventListener('change',event=>{if(event.target.matches('[data-rel-reconciliation]'))void reconcile('filter');});
 host.addEventListener('toggle',event=>{const key=event.target.dataset?.relDisclosure;if(key)disclosureState.set(key,event.target.open);},true);
 host.addEventListener('click',async event=>{
  const tab=event.target.closest('[data-rel-story]');if(tab&&Object.hasOwn(stories,tab.dataset.relStory)){currentStory=tab.dataset.relStory;paint();return;}
  const pager=event.target.closest('[data-rel-page]');if(pager){fleetPage=Number(pager.dataset.relPage);paint();focus('.rel-pagination button:not(:disabled)');return;}
  const preset=event.target.closest('[data-rel-preset]');
  if(preset){
   view.preset=preset.dataset.relPreset;view.historyReturn=null;failure='';retryQuery=null;periodError='';++generation;loading=false;
   host.removeAttribute('aria-busy');paint();
   if(view.preset!=='custom')return load();
   focus('[data-rel-date=start]');return;
  }
  const rank=event.target.closest('[data-rel-rank]');if(rank){view.rank=rank.dataset.relRank;return paint();}
  const group=event.target.closest('[data-rel-group]');
  if(group){view.historyReturn=null;view.filters.group=group.dataset.relGroup;view.filters.class='';view.filters.equipment='';delete view.filters.history_page;fleetPage=0;paint();return load();}
  const fleet=event.target.closest('[data-rel-fleet]');
  if(fleet){
   const id=fleet.dataset.relFleet;
   if(view.filters.equipment===id&&confirmedQuery?.filters.equipment===id){focus('.rel-fleet-history',true);return;}
   if(view.filters.equipment!==id)view.historyReturn={...view.filters};
   view.filters.equipment=id;delete view.filters.history_page;paint();
   if(await load())focus('.rel-fleet-history',true);return;
  }
  const button=event.target.closest('[data-rel]');if(!button)return;
  const action=button.dataset.rel,status=host.querySelector('[data-rel-status]');
  if(action.startsWith('reconciliation-'))return reconcile(action.slice('reconciliation-'.length));
  if(action==='retry'&&retryQuery){if(await load(retryQuery))focus('.rel-toolbar [data-rel="reset"]');return;}
  if(action==='audit'){focus('.rel-audit',true);return;}
  if(action==='all-fleets'){
   view.filters=view.historyReturn||{...view.filters,equipment:'',history_page:''};view.historyReturn=null;paint();
   if(await load())focus('[data-rel-filter=equipment]',true);return;
  }
  if(['history-previous','history-next'].includes(action)){view.filters.history_page=String(Math.max(0,(payload?.report?.history_page||0)+(action==='history-next'?1:-1)));return load();}
  if(action==='pick'){host.querySelector('[data-rel-file]')?.click();return;}
  if(action==='coverage-catalog'){
   const field=host.querySelector('[name="coverage_fleets"]');
   if(field){field.value=(payload.coverage_candidates||[]).join('\n');changeCriteria(field.form);field.focus();}
   return;
  }
  if(action==='add-criterion'){
   const kind=button.dataset.kind,list=host.querySelector('[data-rel-criteria-list='+kind+']');
   list.insertAdjacentHTML('beforeend',criteriaRow(kind,payload));changeCriteria(button.form);list.lastElementChild.querySelector('input, select')?.focus();return;
  }
  if(action==='remove-criterion'){
   const row=button.closest('[data-rel-criteria-row]'),form=button.form;
   const next=row.nextElementSibling||row.previousElementSibling,add=row.parentElement.nextElementSibling;
   row.remove();changeCriteria(form);(next?.querySelector('input,select')||add)?.focus();return;
  }
  if(action==='apply'){view.start=host.querySelector('[data-rel-date=start]').value;view.end=host.querySelector('[data-rel-date=end]').value;return load();}
  if(action==='reset'){view.historyReturn=null;view.filters=initialFilters();fleetPage=0;paint();return load();}
  if(action==='apply-exclusions'){view.filters.exclude_groups=[...host.querySelectorAll('[data-rel-exclude]:checked')].map(x=>x.value);return load();}
  if(action==='export'&&payload?.report){download(rankingCSV(payload.report,view.rank),'PCM-confiabilidade.csv');return;}
  if(['export-metrics','export-history'].includes(action)&&payload?.report){
   const r=payload.report,history=action==='export-history';
   download(history?reliabilityHistoryCSV(r,confirmedQuery.filters.equipment):reliabilityMetricsCSV(r),
    history?'PCM-confiabilidade-os-pagina-'+((r.history_page||0)+1)+'.csv':'PCM-confiabilidade-indicadores.csv');return;
  }
  if(action==='cancel-review'){view.review=null;view.file=null;return paint();}
  if(action==='import'&&view.file&&view.review){
   button.disabled=true;
   try{
    const response=await fetch('/api/reliability-import',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Reliability-Review':view.review.token},body:view.file});
    const result=await response.json();if(!response.ok)throw new Error(result.error||'Falha na importação.');
    view.review=null;view.file=null;feedback='Importação concluída.';paint();await load();
   }catch(error){button.disabled=false;if(status)status.textContent=errorMessage(error,'A confirmação da importação ficou indisponível. Confira a fonte antes de reenviar.');}
   return;
  }
  if(action==='clear'){
   if(!confirm('Excluir todas as O.S. importadas? Os indicadores de confiabilidade ficam vazios até a próxima importação.'))return;
   try{await api('reliability-clear',{confirmed:true});view.review=null;feedback='O.S. excluídas.';paint();await load();}catch(error){alert(error.message);}
  }
 });
 host.addEventListener('input',event=>{
  const field=event.target,key=field.dataset.relDate;
  if(key){view[key]=field.value;periodError='';paintStatus();}
  if(field.form?.matches('[data-rel-settings]'))changeCriteria(field.form);
  if(!field.matches('[data-rel-order]'))return;
  clearTimeout(orderTimer);
  const term=field.value.trim(),choices=host.querySelector('#rel-source-orders'),status=host.querySelector('[data-rel-order-status]');
  choices.replaceChildren();status.textContent='';
  if(!term)return;
  orderTimer=setTimeout(async()=>{
   try{
    const result=await api('reliability',{criteria_orders:term});
    if(!field.isConnected||field.value.trim()!==term)return;
    choices.innerHTML=result.orders.map(row=>`<option value="${esc(row.os)}" label="${esc(row.equipment)}"></option>`).join('');
    status.textContent=result.orders.length?'':'Nenhuma O.S. importada encontrada.';
   }catch{
    if(field.isConnected&&field.value.trim()===term)status.textContent='Consulta de O.S. indisponível. Digite novamente para tentar.';
   }
  },250);
 });
 host.addEventListener('invalid',event=>{
  for(let node=event.target.parentElement;node&&node!==host;node=node.parentElement)if(node.tagName==='DETAILS')node.open=true;
 },true);
 host.addEventListener('change',async event=>{
  if(event.target.matches('[data-rel-sort]')){ascending=event.target.value==='asc';fleetPage=0;paint();focus('[data-rel-sort]');return;}
  const filter=event.target.closest('[data-rel-filter]');
  if(filter){view.historyReturn=null;view.filters[filter.dataset.relFilter]=filter.value.trim();delete view.filters.history_page;fleetPage=0;return load();}
  const file=event.target.closest('[data-rel-file]');
  if(file?.files?.[0]){
   const chosen=file.files[0],status=host.querySelector('[data-rel-status]');
   if(!/\.(xlsx|xlsm)$/i.test(chosen.name)||chosen.size>12*1024*1024){if(status)status.textContent='Escolha um arquivo Excel de até 12 MB.';return;}
   if(status)status.textContent='Conferindo '+chosen.name+'…';
   try{
    const response=await fetch('/api/reliability-preview',{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:chosen});
    const result=await response.json();if(!response.ok)throw new Error(result.error||'Falha na leitura.');
    if(!host.isConnected)return;
    view.review=result.review;view.file=chosen;paint();
   }catch(error){if(status)status.textContent=errorMessage(error,'A prévia ficou indisponível. Verifique a conexão e selecione a planilha novamente.');}
  }
 });
 host.addEventListener('submit',async event=>{
  const form=event.target.closest('[data-rel-settings]');if(!form)return;event.preventDefault();
  if(criteriaPending)return;
  criteriaPending=true;
  const version=criteriaVersion,notice=form.querySelector('[data-rel-notice]'),review=form.querySelector('[data-rel-criteria-review]');
  const pick=name=>[...form.querySelectorAll(`[name=${name}]:checked`)].map(field=>field.value);
  const button=event.submitter;if(button)button.disabled=true;
  try{
   const motiveCategories={...(payload.settings.motive_categories||{})};
   for(const field of form.querySelectorAll('[data-rel-motive]')){
    const motive=payload.motives?.[Number(field.dataset.relMotive)]?.motive;
    if(!motive)continue;
    if(field.value)motiveCategories[motive]=field.value;else delete motiveCategories[motive];
   }
   const settings={category_labels:Object.fromEntries(payload.categories.map(([key])=>[key,form.elements['alias_'+key].value.trim()])),
    motive_categories:motiveCategories,failure:pick('failure'),downtime:pick('downtime'),target_availability:form.elements.target_availability.value,
    coverage_start:form.elements.coverage_start.value,coverage_end:form.elements.coverage_end.value,universe:'registered',...criteriaValues(form)};
   const signature=JSON.stringify(settings);
   if(notice)notice.textContent='';
   if(!button?.hasAttribute('data-rel-commit-criteria')||signature!==reviewedCriteria){
    const query=maintenance?{preset:RELIABILITY_DEFAULT_PRESET}:confirmedQuery||readQuery();
    const impact=await api('reliability',{...query,criteria_preview:settings});
    if(!form.isConnected||version!==criteriaVersion)return;
    reviewedCriteria=signature;review.innerHTML=criteriaImpact(impact);review.querySelector('h4')?.focus();return;
   }
   const saved=await api('reliability-settings',{settings});
   reviewedCriteria='';
   if(version===criteriaVersion){form.removeAttribute('data-dirty');if(last)delete last.form;}
   if(saved.settings)payload={...payload,settings:saved.settings};
   feedback='Critérios salvos.';paint();await load();
  }catch(error){if(notice)notice.textContent=errorMessage(error,'A confirmação do servidor não chegou. Confira os critérios da fonte antes de enviar novamente.');}
  finally{criteriaPending=false;if(button)button.disabled=false;}
 });
 paint();
 await load();
}

// Modo TV: filtros próprios da sessão, aplicados pelo servidor a todo o painel.
export async function mountReliabilityTv(hosts,{api,settings={}}){
 const list=hosts.filter(Boolean);if(!list.length)return;
 try{
  const preset=settings.preset||RELIABILITY_DEFAULT_PRESET;
  const filters={exclude_groups:settings.exclude_groups||[]};
  const {report:r}=await api('reliability',{preset,filters});
  const date=v=>String(v).slice(0,10).split('-').reverse().join('/');
  const period=r?`${reliabilityPeriodLabel(preset)} · ${date(r.period.start)} a ${date(r.period.end)} · ${reliabilityFilterLabels(filters).join(' · ')}`:'';
  const render={
   reliability:()=>kpiRow(r),
   rel_availability_monthly:()=>monthlyAvailability(r,false),
   rel_groups:()=>groupAvailabilityPanel(r,false),
   rel_groups_monthly:()=>groupsPanel(r,false),
   rel_times:()=>monthlyMetric(r,'mtbf','MTBF mês a mês',false),
   rel_mttr:()=>monthlyMetric(r,'mttr','MTTR mês a mês',false),
   rel_fleets:()=>fleetPresentation(r,settings.rank==='ascending'),
   reliability_critical:()=>topTen(r),
   rel_mix:()=>mixPanel(r),
   rel_story_balance:()=>story(r,'balance'),
   rel_story_investigate:()=>story(r,'investigate','systems'),
   rel_story_fleets:()=>story(r,'investigate','fleets'),
   rel_story_profile:()=>story(r,'profile')
  };
  for(const host of list){
   if(!host.isConnected)continue;
   host.removeAttribute('aria-busy');
   if(!r){host.innerHTML='<section class="panel"><h2>Confiabilidade</h2><p class="empty">Nenhuma O.S. importada.</p></section>';continue;}
   host.innerHTML=`<div class="rel-tv"><p class="rel-tv-context">${esc(period)} · Calendário 24 h/dia${r.unconfirmed?' · Cobertura parcial':''}</p>${(render[host.dataset.relTv]||render.reliability)()}</div>`;
  }
 }catch(error){
  for(const host of list)if(host.isConnected){
   host.removeAttribute('aria-busy');
   host.innerHTML=`<p class="notice" role="status">${esc(errorMessage(error,'Não foi possível atualizar os indicadores de Confiabilidade.'))}</p>`;
  }
 }
}
