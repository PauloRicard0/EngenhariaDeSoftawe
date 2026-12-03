/* Ocupação semanal por equipe: uma visão de calor equipe × dia e a exportação em Excel, uma aba por equipe.
   Usa as mesmas linhas da agenda (scheduleRows) e a mesma conta de ocupação (occupancyDay): os números batem com a tela.
   A equipe aparece pelo nome cadastrado (Administração → Equipes → Nome de exibição), não pelo setor. */
import {esc,add,fmt,teamName} from './util.js';
import {occupancyDay,reservationsByPerson} from './agenda-workspace.js';
import {xlsx,STYLE} from './xlsx-writer.js';
import {clockOnDay,unavailableReason} from './resource-calendar.js';

const WEEKDAY=['DOM','SEG','TER','QUA','QUI','SEX','SÁB'];
const dm=day=>day.slice(8,10)+'/'+day.slice(5,7);
const weekday=day=>WEEKDAY[new Date(day+'T12:00:00Z').getUTCDay()];
const hm=h=>{const m=Math.round(h*60);return Math.floor(m/60)+'h '+String(m%60).padStart(2,'0')+'min';};
const pct=(a,b)=>b>0?Math.round(a/b*100):null;

/* Estrutura comum à tela e ao Excel. `rows` são as linhas da semana SEM filtro (a ocupação é de todas as reservas). */
export function teamWeek(data,rows,week,works,{teams:only=null,people:onlyPeople=null,days:onlyDays=null,filtered=false}={}){
 const res=data.config.resources, days=Array.from({length:7},(_,i)=>add(week,i)).filter(day=>!onlyDays||onlyDays.has(day));
 const assigned=reservationsByPerson(rows);
 const os=new Map((data.tasks||[]).map(t=>[t.id,t.os]));
 const teams=res.teams.filter(t=>!only||only.has(t.id)).map(team=>{
  const people=res.people.filter(p=>p.team===team.id&&(!onlyPeople||onlyPeople.has(p.id))).sort((a,b)=>String(a.name||a.id).localeCompare(String(b.name||b.id),'pt-BR'));
  const ids=new Set(people.map(p=>p.id));
  const shown=days.filter(day=>people.some(p=>works(p,day,data.config))||rows.some(r=>r.day===day&&r.people.some(id=>ids.has(id))));
  const loads=new Map(shown.map(day=>[day,occupancyDay(data,day,rows,works,ids)]));
  const members=people.map(p=>{
   let used=0,capacity=0;
   const cells=shown.map(day=>{
    const load=loads.get(day).perPerson.get(p.id)||{used:0,capacity:0};
    used+=load.used;capacity+=load.capacity;
    const items=(assigned.get(p.id)?.get(day)||[]).sort((a,b)=>String(a.start).localeCompare(String(b.start)))
     .map(r=>({os:r.os||os.get(r.id)||'',fleet:r.fleet,activity:r.name||'',type:r.type,start:clockOnDay(r.start,day),end:clockOnDay(r.end,day),hours:r.h||0,status:r.status||''}));
    return {day,off:load.capacity?'':unavailableReason(p,day,data.config),used:load.used,capacity:load.capacity,load:pct(load.used,load.capacity),items};
   });
   return {id:p.id,name:p.name||p.id,scale:p.scale||'',cells,used,capacity,load:pct(used,capacity)};
  });
  const values=[...loads.values()], used=values.reduce((n,v)=>n+v.used,0),capacity=values.reduce((n,v)=>n+v.capacity,0),excess=values.reduce((n,v)=>n+v.excess,0);
  return {id:team.id,name:teamName(res,team.id),days:shown,members,used,capacity,excess,overlap:values.reduce((n,v)=>n+v.overlap,0),outside:values.reduce((n,v)=>n+v.outside,0),load:pct(used,capacity),
   byDay:shown.map(day=>({day,excess:loads.get(day).excess,used:loads.get(day).used,capacity:loads.get(day).capacity,load:loads.get(day).load}))};
 }).filter(t=>t.members.length);
 return {week,days,teams,filtered};
}

const tone=v=>v==null?'none':v>100?'over':v>=85?'high':v>=50?'mid':v>0?'low':'zero';

function heatCell(value,weekly=false){
 const load=value?.load, excess=value?.excess||0;
 return `<td class="team-heat is-${tone(load)} ${weekly?'team-week':''}"><b>${load==null?'—':load+'%'}</b>${excess?`<small class="capacity-warning">+${fmt(excess,1)} HH em conflito</small>`:''}</td>`;
}

/* Visão de calor: equipes nas linhas, dias nas colunas; clique abre a equipe na visão por executante. */
export function teamHeatmap(summary){
 if(!summary.teams.length)return '<p class="empty">Nenhuma equipe com executantes cadastrados.</p>';
 const days=summary.days;
 const head=`<tr><th scope="col">Equipe</th>${days.map(d=>`<th scope="col">${weekday(d)}<small>${dm(d)}</small></th>`).join('')}<th scope="col">Semana</th></tr>`;
 const body=summary.teams.map(t=>{
  const by=new Map(t.byDay.map(x=>[x.day,x]));
  return `<tr><th scope="row"><button type="button" class="link-btn" data-routine="team-open" data-team="${esc(t.id)}">${esc(t.name)}</button><small>${fmt(t.members.length,0)} executante(s)</small></th>${days.map(d=>{const x=by.get(d);
   return heatCell(x);}).join('')}
   ${heatCell(t,true)}</tr>`;
 }).join('');
 return `${teamCapacityComparison(summary)}<div class="team-heat-legend" aria-hidden="true"><span class="is-zero">0%</span><span class="is-low">até 49%</span><span class="is-mid">50–84%</span><span class="is-high">85–100%</span></div>
  <div class="table-wrap"><table class="team-heatmap"><thead>${head}</thead><tbody>${body}</tbody></table></div>
  <p class="panel-copy">${summary.filtered?'Reservas do recorte atual sobre a capacidade dos executantes selecionados. Os filtros de frota, grupo, modalidade e período também valem na exportação.':'Ocupação da capacidade disponível.'} Reservas simultâneas acima do limite da equipe aparecem como conflito. Clique na equipe para ver os executantes.</p>`;
}

/* Excel: aba "Resumo" (equipe × dia), uma aba por equipe (executante × dia, com O.S., frota, atividade, horário e tempo)
   e a aba "Dados" (uma linha por reserva), pronta para tabela dinâmica ou Power BI. */
export function downloadTeamWorkbook(summary,{organization='',season=''}={}){
 const period=`${dm(summary.week)} a ${dm(add(summary.week,6))}/${summary.week.slice(0,4)}`;
 const sheets=[];
 const days=summary.days;
 sheets.push({name:'Resumo',cols:[34,...days.map(()=>13),13],freeze:[1,3],
  rows:[[{v:'Ocupação semanal por equipe',s:STYLE.title}],[{v:[organization,season&&'Safra '+season,'Semana '+period].filter(Boolean).join(' · '),s:STYLE.subtitle}],
   [{v:'Equipe',s:STYLE.header},...days.map(d=>({v:weekday(d)+' '+dm(d),s:STYLE.header})),{v:'Semana',s:STYLE.header}],
   ...summary.teams.map(t=>{const by=new Map(t.byDay.map(x=>[x.day,x]));return [{v:t.name,s:STYLE.strong},
    ...days.map(d=>{const x=by.get(d);return x&&x.capacity?{v:x.used/x.capacity,s:STYLE.percent}:{v:'—',s:STYLE.idle};}),
    t.capacity?{v:t.used/t.capacity,s:STYLE.percent}:{v:'—',s:STYLE.idle}];})]});
 for(const t of summary.teams){
  const heights={4:30};
  const rows=[[{v:t.name.toLocaleUpperCase('pt-BR'),s:STYLE.title}],[{v:'Programação semanal · '+period,s:STYLE.subtitle}],[],
   [{v:'Executante',s:STYLE.header},...t.days.map(d=>({v:weekday(d)+'  '+dm(d),s:STYLE.header})),{v:'Ocupação semanal',s:STYLE.header}]];
  for(const m of t.members){
   const cells=m.cells.map(c=>{
    if(c.off)return {v:c.off+'\nSTATUS: INDISPONÍVEL',s:STYLE.off};
    if(!c.items.length)return {v:'OCUPAÇÃO: 0%\nSEM PROGRAMAÇÃO',s:STYLE.idle};
    return {v:[`OCUPAÇÃO: ${c.load??0}%`,...c.items.map(i=>[`OS: ${i.os||'—'} | FROTA: ${i.fleet}`,`ATIV.: ${i.activity}${i.type&&i.type!=='Reforma'?' ('+i.type+')':''}`,`HORÁRIO: ${i.start} - ${i.end}`,`TPR: ${hm(i.hours)}`].join('\n'))].join('\n\n'),s:STYLE.busy};
   });
   const lines=Math.max(3,...m.cells.map(c=>c.off?2:1+c.items.length*5));
   heights[rows.length+1]=Math.min(409,lines*13+6);
   rows.push([{v:`${m.id} - ${m.name}\nEQUIPE: ${t.name}${m.scale?'\nESCALA: '+m.scale:''}`,s:STYLE.strong},...cells,m.capacity?{v:m.used/m.capacity,s:STYLE.percent}:{v:'—',s:STYLE.idle}]);
  }
  rows.push([{v:'Total da equipe',s:STYLE.strong},...t.byDay.map(x=>x.capacity?{v:x.used/x.capacity,s:STYLE.percent}:{v:'—',s:STYLE.idle}),t.capacity?{v:t.used/t.capacity,s:STYLE.percent}:{v:'—',s:STYLE.idle}]);
  sheets.push({name:t.name,cols:[30,...t.days.map(()=>34),14],freeze:[1,4],heights,rows});
 }
 const data=[['Equipe','Matrícula','Executante','Data','Dia','Situação','O.S.','Frota','Atividade','Modalidade','Início','Fim','Horas','Ocupação do dia (%)']];
 for(const t of summary.teams)for(const m of t.members)for(const c of m.cells){
  if(!c.items.length)data.push([t.name,m.id,m.name,c.day.split('-').reverse().join('/'),weekday(c.day),c.off||'Sem programação','','','','','','',0,c.load]);
  for(const i of c.items)data.push([t.name,m.id,m.name,c.day.split('-').reverse().join('/'),weekday(c.day),'Programado',i.os,i.fleet,i.activity,i.type,i.start,i.end,Math.round(i.hours*100)/100,c.load]);
 }
 sheets.push({name:'Dados',cols:[26,12,24,11,6,18,12,10,40,12,8,8,8,12],freeze:[0,1],rows:data.map((r,i)=>i?r:r.map(v=>({v,s:STYLE.header})))});
 const url=URL.createObjectURL(xlsx(sheets)),a=document.createElement('a');
 a.href=url;a.download=`PCM-ocupacao-por-equipe-${summary.week}.xlsx`;document.body.append(a);a.click();a.remove();
 setTimeout(()=>URL.revokeObjectURL(url),2000);
}

// Calendar capacity and valid reservations share units. Excess and conflicts are not available capacity.
export function teamCapacityComparison(summary){
 const max=Math.max(1,...summary.teams.map(t=>Math.max(t.capacity,t.used+t.excess)));
 return `<section class="story-capacity"><h4>Capacidade útil × reserva vigente</h4><div class="story-note">HH da semana · escala, ausências e limite simultâneo de equipe · não equivale a HH executadas</div>${summary.teams.slice().sort((a,b)=>(b.used+b.excess)/(b.capacity||1)-(a.used+a.excess)/(a.capacity||1)).map(t=>`<div class="story-cap-row"><div><b>${esc(t.name)}</b><small>${fmt(t.used,1)} / ${fmt(t.capacity,1)} HH · ${fmt(Math.max(0,t.capacity-t.used),1)} HH livres</small></div><div class="story-cap-track" title="Capacidade ${fmt(t.capacity)} HH; reserva válida ${fmt(t.used)} HH"><i class="story-cap-limit" style="width:${100*t.capacity/max}%"></i><i class="story-cap-reserved" style="width:${100*t.used/max}%"></i></div>${t.excess||t.overlap||t.outside?`<small class="red">Revisar: ${fmt(t.excess||0)} HH excedentes · ${fmt(t.overlap||0)} HH sobrepostas · ${fmt(t.outside||0)} HH fora de escala</small>`:''}</div>`).join('')}</section>`;
}
