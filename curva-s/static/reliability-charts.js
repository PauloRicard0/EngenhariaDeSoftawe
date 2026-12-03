/* Gráficos da Confiabilidade (12.6.2): cada pergunta com a forma que a responde, não quatro colunas iguais.
   - tendência (disponibilidade, MTBF, MTTR) → linha com pontos e meta tracejada;
   - de onde vem o tempo parado → colunas empilhadas por tipo de O.S., com legenda e tabela;
   - quem falha muito e demora a voltar → dispersão MTBF × MTTR com medianas como referência;
   - quando cada equipamento crítico ficou parado → mapa de calor equipamento × mês.
   Um eixo por gráfico, cores seguem o tipo de O.S. (nunca a posição), valor no hover (title) e alternativa em texto. */
import {esc,fmt} from './util.js';

export {showLabel};
export const MIX=[['falha','Falha (corretiva não planejada)','#c4568e'],['corretiva_planejada','Corretiva planejada','#d7a14d'],
 ['preventiva','Preventiva','#6299db'],['reforma','Reforma','#41b88b'],['outro','Outros','#9aa29d']];

const W=640,L=46,R=14,T=16,B=28;let H=220;
// Rótulos do eixo X: com muitos meses, mostra um a cada N (sempre o último), para não encavalar — na TV o texto é maior.
const showLabel=(i,n)=>{const step=Math.ceil(n/7);return i===n-1||(i%step===0&&n-1-i>=step/2);};

function frame(max,format,steps=4){
 const y=v=>T+(H-T-B)*(1-v/max);
 return {y,grid:Array.from({length:steps+1},(_,i)=>max*i/steps).map(t=>`<line class="plot-grid" x1="${L}" x2="${W-R}" y1="${y(t).toFixed(1)}" y2="${y(t).toFixed(1)}"/><text x="${L-6}" y="${(y(t)+4).toFixed(1)}" text-anchor="end">${format(t)}</text>`).join('')};
}

// Linha de uma série com pontos, meta tracejada opcional e o último valor rotulado.
export function line(rows,{value,label,format,target,max:fixed,unit='',better='up',height=220}){
 H=height;
 const pts=rows.map(r=>({k:label(r),v:value(r)}));
 const valid=pts.filter(p=>p.v!=null);
 if(!valid.length)return '<p class="empty">Sem dados no período.</p>';
 const max=fixed??(Math.max(...valid.map(p=>p.v),target||0)*1.15||1);
 const {y,grid}=frame(max,format);
 const step=(W-L-R)/Math.max(1,pts.length), x=i=>L+step*(i+.5);
 let path='',open=false;
 pts.forEach((p,i)=>{if(p.v==null){open=false;return;}path+=(open?'L':'M')+x(i).toFixed(1)+' '+y(p.v).toFixed(1)+' ';open=true;});
 const last=pts.map((p,i)=>[p,i]).filter(([p])=>p.v!=null).at(-1);
 const meta=target!=null?`<line class="rel-target" x1="${L}" x2="${W-R}" y1="${y(target).toFixed(1)}" y2="${y(target).toFixed(1)}"/><text class="rel-target-label" x="${L+4}" y="${(y(target)-5).toFixed(1)}">Meta ${format(target)}${unit}</text>`:'';
 const off=p=>target!=null&&(better==='up'?p.v<target:p.v>target);
 return `<svg class="chart rel-chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(valid.map(p=>p.k+' '+format(p.v)+unit).join('; '))}">${grid}${meta}
  <path class="rel-line" d="${path}"/>
  ${pts.map((p,i)=>`${showLabel(i,pts.length)?`<text class="rel-axis" x="${x(i).toFixed(1)}" y="${H-8}" text-anchor="middle">${esc(p.k)}</text>`:''}${p.v!=null&&showLabel(i,pts.length)&&i!==last[1]?`<text x="${x(i)}" y="${Math.max(12,y(p.v)-8)}" text-anchor="middle">${format(p.v)}${unit}</text>`:''}${p.v==null?'':`<g class="rel-hit"><title>${esc(p.k)}: ${format(p.v)}${unit}${off(p)?' · fora da meta':''}</title><rect x="${(x(i)-step/2).toFixed(1)}" y="${T}" width="${step.toFixed(1)}" height="${H-T-B}" fill="transparent"/><circle class="rel-dot${off(p)?' is-off':''}" cx="${x(i).toFixed(1)}" cy="${y(p.v).toFixed(1)}" r="4.5"/></g>`}`).join('')}
  ${last?`<text class="rel-last" x="${Math.min(W-R,x(last[1])+8).toFixed(1)}" y="${(y(last[0].v)-9).toFixed(1)}" text-anchor="end">${format(last[0].v)}${unit}</text>`:''}</svg>`;
}

// Colunas empilhadas do tempo parado por tipo de O.S. (horas de equipamento), 2px de respiro entre segmentos.
export function stoppedMix(months,monthLabel){
 H=220;
 const kinds=MIX.filter(([k])=>months.some(m=>(m.mix?.[k]||0)>0));
 if(!kinds.length)return '<p class="empty">Sem tempo parado no período.</p>';
 const totals=months.map(m=>kinds.reduce((n,[k])=>n+(m.mix?.[k]||0),0));
 const max=Math.max(...totals)*1.12||1, hh=v=>fmt(v,0)+' h';
 const {y,grid}=frame(max,v=>fmt(v,0));
 const step=(W-L-R)/months.length,bw=Math.max(8,Math.min(38,step*.62));
 const bars=months.map((m,i)=>{let base=0;const x=L+i*step+(step-bw)/2;
  const segs=kinds.map(([k,,c])=>{const v=m.mix?.[k]||0;if(!v)return '';const top=y(base+v),bottom=y(base);base+=v;const h=Math.max(0,bottom-top-2);return h>0?`<rect x="${x.toFixed(1)}" y="${top.toFixed(1)}" width="${bw.toFixed(1)}" height="${h.toFixed(1)}" rx="2" fill="${c}"/>`:'';}).join('');
  const tip=monthLabel(m.month)+' · '+hh(totals[i])+'\n'+kinds.map(([k,n])=>`${n}: ${hh(m.mix?.[k]||0)}`).join('\n');
  return `<g class="rel-hit"><title>${esc(tip)}</title><rect x="${(L+i*step).toFixed(1)}" y="${T}" width="${step.toFixed(1)}" height="${H-T-B}" fill="transparent"/>${segs}${showLabel(i,months.length)?`<text x="${x+bw/2}" y="${Math.max(12,y(totals[i])-5)}" text-anchor="middle">${hh(totals[i])}</text><text class="rel-axis" x="${(x+bw/2).toFixed(1)}" y="${H-8}" text-anchor="middle">${esc(monthLabel(m.month))}</text>`:''}</g>`;}).join('');
 const share=kinds.map(([k,n,c])=>{const v=months.reduce((s,m)=>s+(m.mix?.[k]||0),0),all=totals.reduce((a,b)=>a+b,0);return {k,n,c,v,p:all?v/all*100:0};});
 return `<div class="rel-legend">${share.map(s=>`<span><i style="background:${s.c}"></i>${esc(s.n)} <b>${fmt(s.p,0)}%</b></span>`).join('')}</div>
  <svg class="chart rel-chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Tempo parado por mês e tipo de O.S.">${grid}${bars}</svg>
  <details class="rel-table-view"><summary>Ver em tabela</summary><div class="table-wrap"><table class="rel-table"><thead><tr><th>Mês</th>${kinds.map(([,n])=>`<th>${esc(n)}</th>`).join('')}<th>Total</th></tr></thead><tbody>${months.map((m,i)=>`<tr><td>${esc(monthLabel(m.month))}</td>${kinds.map(([k])=>`<td class="num">${hh(m.mix?.[k]||0)}</td>`).join('')}<td class="num"><b>${hh(totals[i])}</b></td></tr>`).join('')}</tbody></table></div></details>`;
}

const median=a=>{const s=[...a].sort((x,y)=>x-y),m=s.length>>1;return s.length?(s.length%2?s[m]:(s[m-1]+s[m])/2):0;};

// Dispersão: x = MTBF (escala log, horas), y = MTTR (horas). Quadrante de cima à esquerda = falha muito e demora a voltar.
export function criticality(points){
 const pts=(points||[]).filter(p=>p.mtbf>0&&p.mttr>0);
 if(pts.length<3)return '<p class="empty">Poucos equipamentos com falhas encerradas no período para comparar.</p>';
 const SW=640,SH=320,SL=50,SR=16,ST=18,SB=36;
 const lx=v=>Math.log10(v), xs=pts.map(p=>lx(p.mtbf)), x0=Math.floor(Math.min(...xs)*2)/2, x1=Math.ceil(Math.max(...xs)*2)/2||x0+1;
 const ys=pts.map(p=>lx(p.mttr)), y0=Math.floor(Math.min(...ys)*2)/2, y1=Math.ceil(Math.max(...ys)*2)/2||y0+1;
 const X=v=>SL+(SW-SL-SR)*(lx(v)-x0)/((x1-x0)||1), Y=v=>ST+(SH-ST-SB)*(1-(lx(v)-y0)/((y1-y0)||1));
 const yt=[];for(let e=Math.ceil(y0);e<=y1;e++)yt.push(10**e);
 const mx=median(pts.map(p=>p.mtbf)), my=median(pts.map(p=>p.mttr));
 const r=p=>Math.max(4,Math.min(13,3+Math.sqrt(p.failures)*1.6));
 const ticks=[];for(let e=Math.ceil(x0);e<=x1;e++)ticks.push(10**e);
 const critical=pts.filter(p=>p.mtbf<mx&&p.mttr>my).sort((a,b)=>b.stopped-a.stopped);
 const labelled=new Set(critical.slice(0,3).map(p=>p.equipment));
 const dots=pts.sort((a,b)=>r(b)-r(a)).map(p=>{const crit=p.mtbf<mx&&p.mttr>my;return `<g class="rel-hit"><title>${esc(p.equipment)}${p.group?' · '+esc(p.group):''}\nMTBF ${fmt(p.mtbf,0)} h · MTTR ${fmt(p.mttr,1)} h\n${fmt(p.failures,0)} falha(s) · ${fmt(p.stopped,0)} h parado${p.availability!=null?' · disp. '+fmt(p.availability,1)+'%':''}</title><circle class="rel-scatter${crit?' is-critical':''}" cx="${X(p.mtbf).toFixed(1)}" cy="${Y(p.mttr).toFixed(1)}" r="${r(p).toFixed(1)}"/>${labelled.has(p.equipment)?`<text class="rel-point-label" x="${(X(p.mtbf)+r(p)+3).toFixed(1)}" y="${(Y(p.mttr)+4).toFixed(1)}">${esc(p.equipment)}</text>`:''}</g>`;}).join('');
 return `<svg class="chart rel-chart rel-scatter-chart" viewBox="0 0 ${SW} ${SH}" role="img" aria-label="${esc(critical.length+' equipamentos com MTBF abaixo da mediana e MTTR acima da mediana: '+critical.slice(0,10).map(p=>p.equipment).join(', '))}">
  <rect class="rel-quadrant" x="${SL}" y="${ST}" width="${(X(mx)-SL).toFixed(1)}" height="${(Y(my)-ST).toFixed(1)}"/>
  <text class="rel-quadrant-label" x="${SL+6}" y="${ST+14}">Falha muito e demora a voltar</text>
  ${yt.map(t=>`<line class="plot-grid" x1="${SL}" x2="${SW-SR}" y1="${Y(t).toFixed(1)}" y2="${Y(t).toFixed(1)}"/><text x="${SL-6}" y="${(Y(t)+4).toFixed(1)}" text-anchor="end">${fmt(t,t<0.1?2:t<1?1:0)}</text>`).join('')}
  ${ticks.map(t=>`<text x="${X(t).toFixed(1)}" y="${SH-SB+16}" text-anchor="middle">${fmt(t,0)}</text>`).join('')}
  <line class="rel-median" x1="${X(mx).toFixed(1)}" x2="${X(mx).toFixed(1)}" y1="${ST}" y2="${SH-SB}"/><line class="rel-median" x1="${SL}" x2="${SW-SR}" y1="${Y(my).toFixed(1)}" y2="${Y(my).toFixed(1)}"/>
  <text class="rel-axis-title" x="${(SL+SW-SR)/2}" y="${SH-4}" text-anchor="middle">MTBF (h, escala logarítmica) → melhor</text>
  <text class="rel-axis-title" transform="translate(12 ${(ST+SH-SB)/2}) rotate(-90)" text-anchor="middle">MTTR (h, log) ↑ pior</text>
  ${dots}</svg>
  <p class="panel-copy">Cada círculo é um equipamento (tamanho = nº de falhas). Linhas tracejadas: medianas (MTBF ${fmt(mx,0)} h · MTTR ${fmt(my,1)} h). <b>${fmt(critical.length,0)}</b> no quadrante crítico${critical.length?': '+critical.slice(0,8).map(p=>esc(p.equipment)).join(', ')+(critical.length>8?' e outros':''):''}.</p>`;
}

// Mapa de calor: linhas = equipamentos críticos, colunas = meses, cor sequencial (uma matiz) pela indisponibilidade.
export function heatmap(rows,months,monthLabel,target){
 const list=(rows||[]).filter(r=>r.by_month);
 if(!list.length||!months.length)return '<p class="empty">Sem equipamentos no período.</p>';
 const shade=v=>{if(v==null)return '';const loss=Math.sqrt(Math.max(0,Math.min(1,(100-v)/100)));return `--heat:${(loss*85).toFixed(0)}%`;};
 return `<div class="rel-heat-wrap"><table class="rel-heat"><thead><tr><th scope="col">Equipamento</th>${months.map(m=>`<th scope="col">${esc(monthLabel(m.month))}</th>`).join('')}<th scope="col">Período</th></tr></thead>
  <tbody>${list.map(r=>`<tr><th scope="row">${esc(r.equipment)}<small>${esc(r.group||r.cls||'')}</small></th>${r.by_month.map((v,i)=>`<td style="${shade(v)}" class="${v!=null&&v<target?'is-low':''}" title="${esc(r.equipment)} · ${esc(monthLabel(months[i].month))}: ${v==null?'—':fmt(v,1)+'%'}">${v==null?'—':fmt(v,0)}</td>`).join('')}<td class="num"><b>${r.availability==null?'—':fmt(r.availability,1)+'%'}</b></td></tr>`).join('')}</tbody></table></div>
  <p class="panel-copy">Disponibilidade (%) de cada mês. Quanto mais escura a célula, mais tempo parado; <b>negrito</b> = abaixo da meta de ${fmt(target,0)}%.</p>`;
}
