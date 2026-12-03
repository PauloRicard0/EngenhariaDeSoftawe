/* Ocupação geral da semana (acima da programação semanal).
   Uma coluna por dia: HH programadas empilhadas por tipo de serviço, o restante da capacidade como "livre" e a linha da
   capacidade do dia. Usa as mesmas regras de capacidade da agenda (occupancyDay): executantes em escala × horas de turno,
   limitado pela capacidade de cada equipe; folgas, ausências, feriados e fins de semana reduzem a capacidade. */
import {esc,fmt,date} from './util.js';
import {occupancyDay} from './agenda-workspace.js';

export const KINDS=[['Reforma','reforma'],['Corretiva','corretiva'],['Preventiva','preventiva'],['Centro de custo','cc']];
const hh=v=>fmt(v,v>=100?0:1)+' HH';
const pct=(a,b)=>b?Math.round(a/b*100):null;

export function weekOverview(data,days,rows,works,ids,{collapsed=false,tv=false}={}){
 if(data.scope)return '';
 const people=data.config.resources.people.filter(p=>!ids||ids.has(p.id));
 const stats=days.map(d=>{
  const o=occupancyDay(data,d,rows,works,ids);
  const by=Object.fromEntries(KINDS.map(([k])=>[k,0]));
  for(const r of rows)if(r.day===d){const n=r.people.filter(p=>!ids||ids.has(p)).length;if(n)by[r.type]=(by[r.type]||0)+r.h*n;}
  const demand=KINDS.reduce((s,[k])=>s+by[k],0);
  const off=people.filter(p=>!works(p,d,data.config)).length;
  return {d,...o,by,demand,free:Math.max(0,o.capacity-o.used),off};
 });
 const cap=stats.reduce((s,x)=>s+x.capacity,0),used=stats.reduce((s,x)=>s+x.used,0),demand=stats.reduce((s,x)=>s+x.demand,0);
 const totals=Object.fromEntries(KINDS.map(([k])=>[k,stats.reduce((s,x)=>s+x.by[k],0)]));
 const max=Math.max(1,...stats.map(x=>Math.max(x.capacity,x.demand)))*1.08;
 const load=cap?used/cap*100:null;
 const label=load==null?'—':fmt(load,1)+'%';
 const head=`<header class="wo-head"><div class="week-ring wo-ring" style="--ring:${Math.min(100,load??0)}" role="img" aria-label="Ocupação semanal: ${label}"><strong>${label}</strong></div>
  <div class="wo-summary"><h3>Ocupação semanal</h3><p>${fmt(used,1)} h programadas de ${fmt(cap,1)} h disponíveis</p><p class="panel-copy">${ids&&ids.size<data.config.resources.people.length?'Executantes do filtro atual':'Carga sobre a capacidade da oficina'} · ${date(days[0]).slice(0,5)} a ${date(days.at(-1)).slice(0,5)}</p></div>
  ${tv?'':`<button type="button" class="btn secondary wo-toggle" data-wo="toggle" aria-expanded="${!collapsed}">${collapsed?'Detalhar ocupação':'Recolher gráfico diário'}</button>`}</header>`;
 if(collapsed)return `<section class="week-overview is-collapsed">${head}</section>`;
 const cols=stats.map(x=>{
  const h=v=>(v/max*100).toFixed(2)+'%';
  const segs=KINDS.filter(([k])=>x.by[k]>0).map(([k,c])=>`<i class="wo-seg" data-kind="${c}" style="height:${h(x.by[k])}"></i>`).join('');
  const free=x.demand<x.capacity?`<i class="wo-seg wo-free" style="height:${h(x.capacity-x.demand)}"></i>`:'';
  const p=pct(x.used,x.capacity), over=x.demand>x.capacity+0.01;
  const tip=[`${new Date(x.d+'T12:00:00').toLocaleDateString('pt-BR',{weekday:'long'})}, ${date(x.d)}`,
   `Ocupado ${hh(x.used)} de ${hh(x.capacity)}${p==null?'':' ('+p+'%)'}`,
   ...KINDS.filter(([k])=>x.by[k]>0).map(([k])=>`${k}: ${hh(x.by[k])}`),
   `Livre: ${hh(x.free)}`,
   x.overlap>0.01?`Sobreposição: ${hh(x.overlap)} (mesmo executante em duas reservas)`:'',
   x.outside>0.01?`Fora da escala/turno: ${hh(x.outside)}`:'',
   x.off?`${x.off} executante(s) de folga ou ausente(s)`:''].filter(Boolean);
  return `<div class="wo-col${x.d===data.today?' is-today':''}${over?' is-over':''}" tabindex="0" aria-label="${esc(tip.join('. '))}">
   <span class="wo-pct">${p==null?'—':p+'%'}</span>
   <div class="wo-bar"><div class="wo-stack">${segs}${free}</div>${x.capacity?`<b class="wo-cap" style="bottom:${h(x.capacity)}" aria-hidden="true"></b>`:''}</div>
   <span class="wo-day">${esc(new Date(x.d+'T12:00:00').toLocaleDateString('pt-BR',{weekday:'short'}).replace('.',''))} <small>${date(x.d).slice(0,5)}</small></span>
   <div class="wo-tip" role="tooltip">${tip.map((t,i)=>i?`<span>${esc(t)}</span>`:`<b>${esc(t)}</b>`).join('')}</div></div>`;
 }).join('');
 const legend=`<ul class="wo-legend">${KINDS.map(([k,c])=>`<li data-kind="${c}"><i></i>${esc(k)} <b>${hh(totals[k])}</b>${demand&&totals[k]?` <small>${pct(totals[k],demand)}%</small>`:''}</li>`).join('')}
  <li class="wo-legend-free"><i></i>Livre <b>${hh(Math.max(0,cap-used))}</b></li><li class="wo-legend-cap"><i></i>Capacidade do dia</li></ul>`;
 const defs=`<details class="wo-defs"><summary>Definições</summary><dl>
  <div><dt>Capacidade</dt><dd>Executantes em escala no dia × horas dos turnos, limitado pela capacidade simultânea de cada equipe. Folgas, ausências, feriados e dias sem expediente reduzem a capacidade.</dd></div>
  <div><dt>Ocupado</dt><dd>HH reservadas dentro dos turnos, contando cada executante uma vez por horário (sem duplicar sobreposições).</dd></div>
  <div><dt>Tipos</dt><dd>Reforma (agenda da entressafra), corretiva e preventiva (ordens de rotina em frotas) e centro de custo (serviços sem equipamento). Etapas com dias sem execução não ocupam executantes nesses dias.</dd></div>
  <div><dt>Coluna acima da linha</dt><dd>Mais HH programadas do que a capacidade: há sobreposição, programação fora da escala ou excesso de demanda. Revise o dia.</dd></div></dl></details>`;
 return `<section class="week-overview${tv?' is-tv':''}" aria-label="Ocupação geral da semana">${head}
  <div class="wo-chart" style="--wo-days:${days.length}"><div class="wo-axis" aria-hidden="true">${[1,.75,.5,.25,0].map(f=>`<span style="bottom:${(f*100).toFixed(0)}%">${fmt(max*f,0)}</span>`).join('')}</div><div class="wo-cols">${cols}</div></div>
  ${legend}${tv?'':defs}</section>`;
}
