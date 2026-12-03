import {esc} from './util.js';
const DAY=86400000;
const timestamp=day=>Date.parse(day+'T00:00:00Z');
const addDays=(day,count)=>new Date(timestamp(day)+count*DAY).toISOString().slice(0,10);
const weekStart=day=>addDays(day,-((new Date(timestamp(day)).getUTCDay()+6)%7));
const dateLabel=day=>day.slice(0,10).split('-').reverse().join('/');
const number=new Intl.NumberFormat('pt-BR',{maximumFractionDigits:1});
const series=[['planned','Planejado'],['real','Realizado']];
const currency=new Intl.NumberFormat('pt-BR',{style:'currency',currency:'BRL'});
const compact=new Intl.NumberFormat('pt-BR',{maximumFractionDigits:1});
export const formatMoney=value=>currency.format(value);
// Eixo em reais: R$ 950, R$ 12 mil, R$ 1,2 mi.
export function shortMoney(value){
 const size=Math.abs(value);
 if(size>=1e6)return 'R$ '+compact.format(value/1e6)+' mi';
 if(size>=1e3)return 'R$ '+compact.format(value/1e3)+' mil';
 return 'R$ '+compact.format(value);
}
// Maior valor do eixo em quatro intervalos iguais, com passos 1, 2, 2,5, 5 ou 10 vezes uma potência de dez.
export function niceMax(peak){
 if(!(peak>0))return 4;
 const base=10**Math.floor(Math.log10(peak/4));
 return 4*base*([1,2,2.5,5,10].find(step=>step*base*4>=peak)??10);
}

function makePeriods(report,today,mode){
 const weekly=mode.startsWith('weekly'), flow=mode==='weekly-flow';
 const bounds=[report.horizon?.from,report.horizon?.to,today].filter(Boolean);
 const recorded=[...new Set(series.flatMap(([key])=>Object.keys(report[key]||{})).concat(bounds))].sort();
 const first=recorded[0],last=recorded.at(-1), groups=new Map();
 const count=Math.round((timestamp(last)-timestamp(first))/DAY)+1;
 const days=count<=1100?Array.from({length:count},(_,index)=>addDays(first,index)):
  [...new Set(recorded.flatMap(day=>day===first?[day]:[addDays(day,-1),day]))].sort();
 for(const day of days){
  const key=weekly?weekStart(day):day;
  if(!groups.has(key))groups.set(key,{start:key<first?first:key,
   end:weekly&&addDays(key,6)<last?addDays(key,6):weekly?last:day,planned:0,real:0});
  const period=groups.get(key);
  for(const [name] of series)period[name]+=report[name]?.[day]||0;
 }
 const totals={planned:0,real:0};
 const realToday=Object.entries(report.real).filter(([day])=>day<=today).reduce((sum,[,value])=>sum+value,0);
 const points=[...groups.values()].map(period=>{
  for(const [name] of series)totals[name]+=period[name];
  return {...period,values:{planned:flow?period.planned:totals.planned,real:flow?period.real:totals.real}};
 });
 return {points,first,last,flow,realToday};
}

export function physicalTableRows(report,today,mode){
 const {points}=makePeriods(report,today,mode);
 const pct=value=>report.denominator?Math.round(value/report.denominator*10000)/100:null;
 return points.map(point=>[point.start,point.end,pct(point.values.planned),point.start>today?null:pct(point.values.real)]);
}

function tickDays(first,last,count){
 const span=Math.round((timestamp(last)-timestamp(first))/DAY);
 const change=Number(last.slice(0,4))>Number(first.slice(0,4))?last.slice(0,4)+'-01-01':'';
 const ticks=new Set([first,last]);
 if(change&&change>first&&change<last)ticks.add(change);
 for(let index=1;index<count-1;index++){
  const day=addDays(first,Math.round(index*span/(count-1)));
  if([...ticks].every(mark=>Math.abs(timestamp(mark)-timestamp(day))>=span*DAY/(count+3)))ticks.add(day);
 }
 return [...ticks].sort().map(day=>({day,year:day===first||day===change}));
}

function televisionCostTicks(first,last,plotWidth,fontSize){
 const gap=fontSize*5;
 const ticks=tickDays(first,last,Math.max(2,Math.min(9,1+Math.floor(plotWidth/gap))));
 const span=Math.max(DAY,timestamp(last)-timestamp(first));
 const spacing=(a,b)=>(timestamp(b)-timestamp(a))*plotWidth/span;
 const visible=[ticks[0]];
 for(const tick of ticks.slice(1,-1))if(spacing(visible.at(-1).day,tick.day)>=gap&&spacing(tick.day,last)>=gap)visible.push(tick);
 if(last!==first)visible.push({day:last,year:last.slice(0,4)!==visible.at(-1).day.slice(0,4)});
 return visible;
}

// Uma marca por segunda-feira, com rótulos espaçados segundo a largura disponível.
// O ano fica em uma faixa independente, centralizado em seu intervalo visível.
export function weeklyAxis(first,last,plotWidth,minGap=66){
 const weeks=[];
 for(let day=weekStart(first);day<=last;day=addDays(day,7))if(day>=first)weeks.push(day);
 const span=Math.max(DAY,timestamp(last)-timestamp(first));
 const position=day=>(timestamp(day)-timestamp(first))/span*plotWidth;
 const labels=[first];
 for(const day of weeks){
  if(day!==first&&day!==last&&position(day)-position(labels.at(-1))>=minGap&&position(last)-position(day)>=minGap)labels.push(day);
 }
 if(last!==first)labels.push(last);
 const years=[];
 for(let year=Number(first.slice(0,4));year<=Number(last.slice(0,4));year++){
  const jan=`${year}-01-01`,dec=`${year}-12-31`;
  const start=jan<first?first:jan,end=dec>last?last:dec;
  years.push({year,start,end});
 }
 return {weeks,labels,years};
}

// The curve meets every daily or weekly value. Horizontal spans and reversals stay within the measured levels.
function seriesPath(points){
 if(!points.length)return '';
 const slopes=points.slice(1).map(([x,y],i)=>x===points[i][0]?0:(y-points[i][1])/(x-points[i][0]));
 const tangents=points.map((_,i)=>{
  const a=slopes[i-1]??slopes[i],b=slopes[i]??a;
  return a*b>0?2*a*b/(a+b):0;
 });
 const xy=(x,y)=>`${x.toFixed(2)} ${y.toFixed(2)}`;
 return 'M '+xy(...points[0])+points.slice(1).map(([x,y],i)=>{
  const [lastX,lastY]=points[i], dx=(x-lastX)/3;
  if(!dx||y===lastY)return ' L '+xy(x,y);
  return ' C '+xy(lastX+dx,lastY+dx*tangents[i])+' '+xy(x-dx,y-dx*tangents[i+1])+' '+xy(x,y);
 }).join('');
}

/* Curva S de qualquer série acumulada por dia. Em horas físicas o eixo é percentual do backlog (`report.denominator`);
   com `money: true` os valores são reais e o eixo mostra reais, com desvio positivo (acima do planejado) em vermelho. */
export function mountPhysicalChart(container,report,{today,mode='daily',television=false,money=false,count=false,title='Curva S',chartHeight,groupDetails,onDate,completePlan=true,initialDate,onSelectDate,comparisonUnavailable='Sem referência financeira aprovada'}){
 const {points,first,last,flow,realToday}=makePeriods(report,today,mode);
 const tvMoney=money&&television;
 const den=money||count?1:report.denominator;
 const availableLines=money&&report.observed?[['planned','Planejado'],['real','Realizado observado']]:series;
 const lines=money&&!completePlan?availableLines.filter(([key])=>key!=='planned'):availableLines;
 const percent=money||count?value=>value:value=>den>0?value/den*100:0;
 const fmt=money?formatMoney:count?value=>number.format(value):value=>number.format(percent(value))+'%';
 const plannedToday=Object.entries(report.planned).filter(([day])=>day<=today).reduce((sum,[,value])=>sum+value,0);
 const delta=percent(realToday-plannedToday);
 const deviation=money?(!completePlan?'—':(delta>0.005?'+':delta<-0.005?'−':'')+formatMoney(Math.abs(delta)<0.005?0:Math.abs(delta))):
  count?(!completePlan?'—':(delta>0?'+':'')+number.format(delta)):(delta>0.05?'+':'')+number.format(Math.abs(delta)<0.05?0:delta)+' pp';
 const behind=money?delta>0.005:delta<0;
 const width=Math.max(270,container.clientWidth||900);
 const narrow=width<560;
  const standardHeight=narrow?360:Math.max(430,Math.min(620,window.innerHeight*.62));
 const height=chartHeight??(money?(narrow?287:354):television?Math.max(248,Math.min(760,window.innerHeight-202)):standardHeight);
 const axisFont=tvMoney?Math.max(12,Math.min(28,window.innerWidth*.0115)):13;
 const top=tvMoney?axisFont+9:38, bottom=height-(tvMoney?2*axisFont+24:money?53:76);
 const peak=money||count?Math.max(0,...points.flatMap(point=>lines.map(([id])=>point.values[id]))):
  Math.round(100*Math.max(flow?4:100,...points.flatMap(point=>lines.map(([id])=>percent(point.values[id])))))/100;
 const countUnit=peak>=40?Math.max(5,5*10**Math.max(0,Math.floor(Math.log10(peak/40)))):1;
 const max=!money&&!count&&!flow&&peak<=100?100:count?Math.max(4,4*countUnit*Math.ceil(peak/(4*countUnit))):money?niceMax(peak):4*([1,2,2.5,5,10,20,25,50,100].find(step=>step*4>=peak)??Math.ceil(peak/4));
 const min=money?Math.min(0,...points.flatMap(point=>lines.map(([id])=>point.values[id]))):0;
 const floor=min<0?-niceMax(-min):0;
 const intervals=tvMoney&&(bottom-top)/4<axisFont+7?2:4;
 const axisValues=Array.from({length:intervals+1},(_,index)=>floor+(max-floor)*index/intervals);
 const labelWidth=tvMoney?Math.max(...axisValues.map(value=>shortMoney(value).length))*axisFont*.69:0;
 const left=tvMoney?Math.max(66,Math.ceil(labelWidth)+16):money?(narrow?68:82):(narrow?53:74);
 const right=width-(narrow?18:35);
 const span=Math.max(DAY,timestamp(last)-timestamp(first));
 const x=day=>left+(timestamp(day)-timestamp(first))/span*(right-left);
 const y=value=>bottom-(percent(value)-floor)/(max-floor)*(bottom-top);
 const todayX=x(today);
 // Custos já lançados podem ser apropriados a uma etapa planejada para depois de hoje.
 const realUntil=money?Object.keys(report.real).reduce((latest,day)=>day>latest?day:latest,today):today;
 const realFirst=money?(Object.keys(report.real).sort()[0]||null):first;
 const reached=points.filter(point=>realFirst&&point.end>=realFirst&&point.start<=realUntil);
 const plotted={
  planned:points.map(point=>[x(point.end),y(point.values.planned)]),
  real:reached.map(point=>[x(point.end<=realUntil?point.end:realUntil),
   y(!money&&!flow&&point.end>today?realToday:point.values.real)]),
 };
 if(!money&&!flow&&mode.startsWith('weekly')){
  const index=points.findIndex(point=>point.start<=today&&point.end>today);
  if(index>=0)plotted.planned.splice(index,0,[todayX,y(plannedToday)]);
 }
 const grid=axisValues.map((value,index)=>{
  const yy=bottom-(bottom-top)*index/intervals;
  return `<line class="plot-grid" x1="${left}" y1="${yy}" x2="${right}" y2="${yy}"/>
   <text x="${left-(money?9:15)}" y="${yy+(tvMoney?axisFont*.32:4)}" text-anchor="end">${money?shortMoney(value):count?number.format(value):number.format(value)+'%'}</text>`;
 }).join('');
 const costAxis=()=>(tvMoney?televisionCostTicks(first,last,right-left,axisFont):tickDays(first,last,narrow?5:9)).map(({day,year},index)=>{
  const at=x(day), label=dateLabel(day), anchor=day===first?'start':day===last?'end':'middle';
  return `<g class="plot-date${tvMoney||year||day===last||index%2===0?'':' plot-extra-tick'}">
   <line class="plot-grid" x1="${at}" y1="${bottom}" x2="${at}" y2="${bottom+5}"/>
   <text x="${at}" y="${bottom+(tvMoney?axisFont+7:21)}" text-anchor="${anchor}">${label.slice(0,5)}${year?`<tspan x="${at}" dy="${tvMoney?axisFont+4:17}">${day.slice(0,4)}</tspan>`:''}<title>${label}</title></text></g>`;
 }).join('');
 const layout=money?null:weeklyAxis(first,last,right-left,television?88:66);
 const weekGrid=layout?layout.weeks.map(day=>`<line class="plot-week-grid" x1="${x(day)}" x2="${x(day)}" y1="${top}" y2="${bottom}"/>`).join(''):'';
 const axis=money?costAxis():`<g class="plot-calendar-axis">
  <line class="plot-axis-line" x1="${left}" x2="${right}" y1="${bottom}" y2="${bottom}"/>
  ${layout.weeks.map(day=>`<line class="plot-axis-tick" x1="${x(day)}" x2="${x(day)}" y1="${bottom}" y2="${bottom+6}"/>`).join('')}
  ${layout.labels.map(day=>`<text class="plot-week-label" x="${x(day)}" y="${bottom+31}" text-anchor="${day===first?'start':day===last?'end':'middle'}">${dateLabel(day).slice(0,5)}<title>${dateLabel(day)}</title></text>`).join('')}
  ${layout.years.map(({year,start,end})=>`<g class="plot-year"><line x1="${x(start)+2}" x2="${Math.max(x(start)+2,x(end)-2)}" y1="${bottom+48}" y2="${bottom+48}"/><text x="${(x(start)+x(end))/2}" y="${bottom+70}" text-anchor="middle">${year}</text></g>`).join('')}
 </g>`;
 const deliveryPath=positions=>positions.length?'M '+positions[0].join(' ')+positions.slice(1).map(([xx,yy])=>` H ${xx} V ${yy}`).join(''):'';
 const plots=lines.map(([key])=>{
  const positions=plotted[key];
  return `<path class="plot-series plot-${key}" d="${count||(money&&report.observed&&key==='real')?deliveryPath(positions):seriesPath(positions)}"/>`;
 }).join('');
 const historical=plotted.real;
 const endPoint=!flow&&(!money||realFirst)?`<circle class="plot-current plot-real" cx="${todayX}" cy="${y(realToday)}" r="4"/>`:'';
 const todayTitle=todayX>right-56?'end':todayX<left+55?'start':'middle';
 const marker=tvMoney?'':`<line class="plot-today" x1="${todayX}" x2="${todayX}" y1="${top}" y2="${bottom}"/>
   <text class="plot-today-label" x="${todayX}" y="${top-10}" text-anchor="${todayTitle}">Hoje</text>`;
 const costAxes=tvMoney?`<path class="plot-cost-axis" fill="none" d="M ${left} ${top} V ${bottom} H ${right}"/>`:'';
 // A curva física mostra apenas as duas séries. O preenchimento de custo é preservado.
 const shade=money&&!report.observed&&!flow&&historical.length>1?`<path class="plot-area" d="${seriesPath(historical)} L ${x(realUntil)} ${bottom} L ${historical[0][0]} ${bottom} Z"/>`:'';
 const legend=lines.map(([key,label])=>`<span class="plot-${key}"><i aria-hidden="true"></i><span>${label}</span><b>${key==='real'&&money&&!realFirst?'—':fmt(key==='planned'?plannedToday:realToday)}</b></span>`).join('');
 const header=tvMoney?'':`<div class="plot-header${money?'':' plot-physical-metrics'}"><div class="plot-legend">${legend}</div>
  ${money?`<strong class="${!completePlan?'muted':behind?'red':'green'}">${completePlan?'Desvio até o corte '+deviation:esc(comparisonUnavailable)}</strong>`:
   `<div class="plot-deviation"><span>Desvio até hoje</span><strong class="${count&&!completePlan?'':behind?'red':'green'}">${deviation}</strong></div>`}</div>`;
 const description=tvMoney?'Evolução financeira acumulada no período geral':money&&!completePlan?
  'Realizado '+fmt(realToday)+'. '+comparisonUnavailable:
  'Planejado '+fmt(plannedToday)+', realizado '+fmt(realToday)+' e desvio de '+deviation+' '+(money?'no corte':'hoje');
 container.innerHTML=`<div class="physical-chart">${header}
  <svg class="chart" viewBox="0 0 ${width} ${height}" tabindex="0" role="img"
   aria-label="${esc(title)} interativa. ${esc(description)}. Use as setas para consultar as datas.">
   ${grid}${weekGrid}${shade}${marker}${costAxes}
   ${plots}${!money&&!flow?`<circle class="plot-current plot-planned" cx="${todayX}" cy="${y(plannedToday)}" r="4"/>`:''}${endPoint}${axis}
   <g class="plot-focus" visibility="hidden">
    <line class="plot-focus-line" x1="0" x2="0" y1="${top}" y2="${bottom}"/>
    ${lines.map(([id])=>`<circle class="plot-focus-marker plot-${id}" data-series="${id}" r="4.2"/>`).join('')}
   </g>
   ${!money&&!flow?'<g class="curve-readings"></g>':''}
  </svg><div class="physical-tip" role="tooltip" hidden></div><p class="sr-only" aria-live="polite"></p></div>`;
 const plot=container.querySelector('.physical-chart'), svg=plot.querySelector('svg'), tip=plot.querySelector('.physical-tip');
 const focus=svg.querySelector('.plot-focus'), announcement=plot.querySelector('.sr-only');
 let current=Math.max(0,points.findLastIndex(point=>point.start<=(initialDate||today)));
 const readings=svg.querySelector('.curve-readings');
 function labelLines(entries){
  if(!readings)return;
  const labels=entries.filter(item=>item.value!==null).map(item=>({...item,cy:y(item.value),mid:Math.max(top+12,Math.min(bottom-12,y(item.value)))})).sort((a,b)=>a.mid-b.mid);
  if(labels.length===2&&labels[1].mid-labels[0].mid<29){
   labels[0].mid=Math.max(top+12,Math.min(bottom-41,(labels[0].mid+labels[1].mid-29)/2));
   labels[1].mid=labels[0].mid+29;
  }
  readings.innerHTML=labels.map(({id,at,value,mid,cy})=>{
   const tag=fmt(value),w=Math.max(55,tag.length*9+16),side=at+w+12<=right?1:-1;
   const edge=at+side*11,xx=Math.max(left,Math.min(right-w,side===1?edge:edge-w));
   return `<g class="line-reading plot-${id}"><title>${id==='planned'?'Planejado':'Realizado'} · ${tag}</title>
    <line x1="${at}" y1="${cy}" x2="${edge}" y2="${mid}"/><circle cx="${at}" cy="${cy}" r="3.6"/>
    <rect x="${xx}" y="${mid-11}" width="${w}" height="22" rx="6"/><text x="${xx+w/2}" y="${mid+4.5}" text-anchor="middle">${tag}</text></g>`;
  }).join('');
 }
 const todayLabels=()=>labelLines([{id:'planned',at:todayX,value:plannedToday},{id:'real',at:todayX,value:realToday}]);
 todayLabels();
 if(!initialDate)onDate?.(today);
 const hide=()=>{tip.hidden=true;focus.setAttribute('visibility','hidden');todayLabels();if(!count)onDate?.(today);};
 const show=(index,announce=false)=>{
  current=Math.max(0,Math.min(points.length-1,index));
  const point=points[current], at=x(point.end);
  const values=lines.map(([key,label])=>[key,label,key==='real'&&(!realFirst||point.end<realFirst||point.start>realUntil)?null:key==='real'&&!money&&!flow&&point.end>today?realToday:point.values[key]]);
  labelLines(values.map(([id,,value])=>({id,value,at:id==='real'&&point.end>realUntil?x(realUntil):at})));
  const labels=point.start===point.end?dateLabel(point.end):dateLabel(point.start)+' a '+dateLabel(point.end);
  tip.innerHTML=`<strong>${labels}</strong>`+values.map(([key,label,value])=>`<span class="plot-${key}"><i aria-hidden="true"></i>${label}<b>${value===null?'—':fmt(value)}</b></span>`).join('');
  if(!money&&values[1][2]!==null){
   const gap=percent(values[1][2]-values[0][2]);
   tip.innerHTML+=`<span class="plot-difference">Diferença<b>${count&&!completePlan?'—':(gap>=0.05?'+':'')+number.format(Math.abs(gap)<0.05?0:gap)+(count?'':' pp')}</b></span>`;
  }
  if(count&&groupDetails){
   const groups=groupDetails(point.end);
   if(groups===null)tip.innerHTML+='<p class="delivery-tip-note">Data futura · sem realizado.</p>';
   else if(!groups.length)tip.innerHTML+='<p class="delivery-tip-note">Nenhuma entrega prevista pendente.</p>';
   else tip.innerHTML+=`<div class="delivery-tip-groups"><b>Grupos com entregas pendentes</b>${groups.slice(0,5).map(g=>`<div><strong>${esc(g.name)}</strong><small>${g.actual}/${g.planned} entregues/previstas · ${g.missing} pendente(s)${g.deficit?` · déficit ${g.deficit}`:''}</small></div>`).join('')}${groups.length>5?`<small>+ ${groups.length-5} grupo(s)${television?'':' · veja a lista abaixo'}</small>`:''}</div>`;
  }
  onDate?.(point.end);
  onSelectDate?.(point.end);
  tip.hidden=false;
  const box=plot.getBoundingClientRect(), matrix=svg.getScreenCTM();
  const pixel=(matrix?new DOMPoint(at,top).matrixTransform(matrix).x-box.left:at/width*box.width);
  tip.style.left=Math.max(8,Math.min(box.width-tip.offsetWidth-8,pixel+12))+'px';
  focus.setAttribute('transform',`translate(${at} 0)`);
  focus.querySelectorAll('circle').forEach((mark,i)=>{
   const [key,,value]=values[i];
   mark.style.display=value===null?'none':'';
   if(value!==null){
    mark.setAttribute('cy',y(value));
    mark.setAttribute('cx',key==='real'&&point.end>realUntil?x(realUntil)-at:0);
   }
  });
  focus.setAttribute('visibility','visible');
  if(announce)announcement.textContent=labels+' · '+values.map(([,label,value])=>label+' '+(value===null?'—':fmt(value))).join(' · ')+(count&&groupDetails?' · '+(groupDetails(point.end)||[]).map(g=>g.name+': '+g.missing+' pendentes da meta').join(' · '):'');
 };
 const select=event=>{
  const matrix=svg.getScreenCTM();
  if(!matrix)return;
  const position=new DOMPoint(event.clientX,event.clientY).matrixTransform(matrix.inverse()).x;
  const index=points.reduce((best,point,i)=>Math.abs(x(point.end)-position)<Math.abs(x(points[best].end)-position)?i:best,0);
  show(index);
 };
 svg.addEventListener('pointermove',event=>{if(event.pointerType!=='touch')select(event);});
 svg.addEventListener('click',select);
 svg.addEventListener('pointerleave',()=>{if(document.activeElement!==svg)hide();});
 svg.addEventListener('focus',()=>show(current,true));
 svg.addEventListener('blur',hide);
 svg.addEventListener('keydown',event=>{
  if(event.key==='Escape'){hide();return;}
  if(!['ArrowLeft','ArrowRight','Home','End'].includes(event.key))return;
  event.preventDefault();
  show(event.key==='Home'?0:event.key==='End'?points.length-1:current+(event.key==='ArrowLeft'?-1:1),true);
 });
 if(initialDate)show(current);
}
