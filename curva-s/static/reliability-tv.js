import {groupAvailabilityPanel} from './reliability.js';
import {reliabilityPopulation} from './reliability-audit.js';
import {RELIABILITY_DEFAULT_PRESET,reliabilityFilterLabels,reliabilityPeriodLabel} from './reliability-context.js';
import {esc,fmt} from './util.js';

const percent=value=>Number.isFinite(value)?fmt(value,1)+'%':'—';
const hours=value=>Number.isFinite(value)?fmt(value,1)+' h':'—';
const date=value=>String(value).slice(0,10).split('-').reverse().join('/');
const month=value=>date(value).slice(0,7);

function monthlyTrend(months,key,label,formatter){
 const values=months.map(entry=>entry[key]).filter(Number.isFinite);
 if(!values.length)return '';
 const min=Math.min(...values), span=Math.max(...values)-min;
 const points=months.map((entry,index)=>{
  const value=entry[key];
  if(!Number.isFinite(value))return null;
  const x=months.length>1?4+112*index/(months.length-1):60;
  const y=span?4+32*(1-(value-min)/span):20;
  return {x:x.toFixed(1),y:y.toFixed(1),value,label:month(entry.month)};
 });
 const path=points.map((p,index)=>p?(points[index-1]?'L':'M')+p.x+' '+p.y:'').join(' ');
 const described=points.filter(Boolean);
 const summary=described.map(p=>p.label+' '+formatter(p.value)).join(', ');
 const first=month(months[0].month), last=month(months.at(-1).month);
 return `<figure class="rel-tv-trend">
  <svg viewBox="0 0 120 40" preserveAspectRatio="none" role="img" aria-label="${esc(label+' mês a mês. '+summary)}">
   <path d="${path}" vector-effect="non-scaling-stroke"></path>
   ${described.map(p=>`<circle cx="${p.x}" cy="${p.y}" r="1.2"><title>${esc(p.label+' · '+formatter(p.value))}</title></circle>`).join('')}
  </svg><figcaption><span>${esc(first)}</span>${last===first?'':`<span>${esc(last)}</span>`}</figcaption>
 </figure>`;
}

function metricCard(report,key,label,formatter,description,tone=''){
 return `<article class="panel rel-tv-metric" data-rel-tv-metric="${key}">
  <h2>${label}</h2><strong class="${tone}">${formatter(report[key])}</strong>
  <small>${description}</small>
  ${monthlyTrend(report.months||[],key,label,formatter)}
 </article>`;
}

function summary(report,preset,filters){
 const period=report.period;
 const p=reliabilityPopulation(report);
 const interval=period?.start&&period?.end?` · ${date(period.start)} a ${date(period.end)}`:'';
 const gap=Number.isFinite(report.availability)&&Number.isFinite(report.target)?report.availability-report.target:null;
 const comparison=gap==null?'':` · ${gap>0?'+':''}${fmt(gap,1)} p.p.`;
 const availabilityDetail=Number.isFinite(report.target)?'Meta '+percent(report.target)+comparison:'Meta indisponível';
 const coverage=p.calculated?`${fmt(p.calculated,0)} de ${fmt(p.registered,0)} frotas com cálculo${p.label==='Cobertura parcial'?' · '+p.label:''}`:p.label;
 const exclusions=filters.exclude_groups.length?reliabilityFilterLabels(filters).join(' · '):'';
 return `<header class="rel-tv-summary-context">
  <strong>${esc(reliabilityPeriodLabel(preset)+interval)}</strong>
  <span>${esc(coverage)}</span>
  ${exclusions?`<small title="${esc(exclusions)}">${esc(exclusions)}</small>`:''}
 </header>
 <div class="rel-tv-metrics">
  ${metricCard(report,'availability','Disponibilidade',percent,availabilityDetail,gap==null?'':gap>=0?'green':'red')}
  ${metricCard(report,'mtbf','MTBF',hours,'Tempo médio entre falhas')}
  ${metricCard(report,'mttr','MTTR',hours,'Tempo médio até o reparo')}
 </div>
 ${groupAvailabilityPanel(report,false,{compact:true})}`;
}

export async function mountReliabilityTv(host,{api,settings={}}){
 if(!host?.isConnected)return;
 try{
  const preset=settings.preset||RELIABILITY_DEFAULT_PRESET;
  const filters={exclude_groups:settings.exclude_groups||[]};
  const {report}=await api('reliability',{preset,filters});
  if(!host.isConnected)return;
  host.innerHTML=report?summary(report,preset,filters):'<p class="empty">Nenhuma O.S. importada.</p>';
 }catch{
  if(host.isConnected)host.innerHTML='<p class="notice" role="status">Não foi possível atualizar os indicadores de Confiabilidade.</p>';
 }finally{
  if(host.isConnected)host.removeAttribute('aria-busy');
 }
}
