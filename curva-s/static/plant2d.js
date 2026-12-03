/* Mapa 2D vetorial da oficina: cada área é um retângulo clicável colorido pelo avanço.
   É o mesmo desenho usado na página Oficina 3D (aba "Planta 2D") e no editor da planta. */
import {FONT_STACKS,defaultStyle} from '/fonts.js';
import {esc} from './util.js';
export {toneFor} from '/office-board.js';

export const U=100;   // largura de uma coluna da grade, em unidades do SVG
export const V=112;   // profundidade de uma fileira
export const TONES=[
 ['done','Concluído','acima de 90%'],
 ['progress','Em andamento','de 30% a 89%'],
 ['start','Fase inicial','abaixo de 30%'],
 ['critical','Indisponível ou crítico','bloqueio ou box fora de vigência'],
 ['free','Sem frota','nenhuma frota no box']
];
export const TONE_NAMES=Object.fromEntries(TONES.map(([key,label])=>[key,label]));

const number=value=>Math.round(value*100)/100;

export function plantBounds(plant){
 const zones=plant?.zones||[];
 return {columns:Math.max(1,Math.ceil(Math.max(1,...zones.map(zone=>zone.x+zone.w)))),
  rows:Math.max(1,Math.ceil(Math.max(1,...zones.map(zone=>zone.y+zone.h))))};
}

function wrap(text,limit){
 const lines=[];
 let line='';
 for(const word of text.split(/\s+/).filter(Boolean)){
  if(line&&(line+' '+word).length>limit){lines.push(line);line=word;}
  else line=line?line+' '+word:word;
 }
 if(line)lines.push(line);
 return lines;
}

/* Escolhe o maior tamanho de letra em que o nome cabe na área, em até três linhas. */
function fit(text,width,height,cap){
 for(let size=Math.min(cap,height/1.6);size>=9;size-=1){
  const limit=Math.max(3,Math.floor(width/(size*.6)));
  const lines=wrap(text,limit);
  if(lines.length<=3&&lines.every(line=>line.length<=limit)&&lines.length*size*1.12<=height)return {size,lines};
 }
 return {size:9,lines:wrap(text,Math.max(3,Math.floor(width/5.4))).slice(0,3)};
}

/* plant: {zones,blocks,style}. cells: id da área → {tone,name,pct,count,icon,note}.
   selected: id da área escolhida. problems: ids das áreas com erro (sobreposição, por exemplo). */
export function plantSvg(plant,{cells={},selected='',style={},problems=[],editing=false,label='Planta da oficina',extra='',bounds=null,dim=[],action=''}={}){
 const look={...defaultStyle,...plant.style,...style};
 const natural=plantBounds(plant);
 const columns=bounds?.fixed?bounds.columns:Math.max(natural.columns,bounds?.columns||0),rows=bounds?.fixed?bounds.rows:Math.max(natural.rows,bounds?.rows||0);
 const width=columns*U,height=rows*V;
 const family=FONT_STACKS[look.font]||FONT_STACKS.sans;
 const ink=/^#[0-9a-f]{6}$/i.test(look.color)?look.color:'var(--ink-text)';
 const edge=/^#[0-9a-f]{6}$/i.test(look.outline)?look.outline:'var(--ink-edge)';
 const text=value=>look.uppercase?String(value).toLocaleUpperCase('pt-BR'):String(value);
 const bad=new Set(problems),dimmed=new Set(dim),chosen=new Set([].concat(selected||[]));
 const zones=(plant.zones||[]).map(zone=>{
  const x=zone.x*U+3,y=zone.y*V+3,w=zone.w*U-6,h=zone.h*V-6;
  const cell=cells[zone.id]||{};
  const tone=zone.fixture==='pcm'?'building':zone.fixture==='blocked'?'critical':cell.tone||'free';
  const name=cell.name||zone.name;
  const shown=zone.label?.show!==false;
  const cap=22*look.scale*(zone.label?.scale||1);
  const percent=Number.isFinite(cell.pct)&&look.percent&&h>=70&&zone.fixture!=='pcm';
  const room=h-(percent?30:12)-(cell.icon&&h>=110&&w>=90?30:0);
  const {size,lines}=shown?fit(text(name),w-14,Math.max(20,room),cap):{size:10,lines:[]};
  const block=lines.length*size*1.12;
  const top=y+6+(cell.icon&&h>=110&&w>=90?28:0)+Math.max(0,(room-block)/2);
  const tspans=lines.map((line,index)=>`<tspan x="${number(x+w/2)}" dy="${index?number(size*1.12):0}">${esc(line)}</tspan>`).join('');
  const tint=zone.color&&zone.fixture!=='pcm'?` style="--tone:${esc(zone.color)}"`:'';
  const aria=[name,zone.fixture==='pcm'?'':TONE_NAMES[tone]||'',Number.isFinite(cell.pct)?Math.round(cell.pct)+'% de avanço':'',
   cell.count?cell.count+(cell.count===1?' frota':' frotas'):'',cell.impediments?cell.impediments+' frotas com impedimento ativo':''].filter(Boolean).join(', ');
  const bar=percent?`<rect class="pz-track" x="${number(x+10)}" y="${number(y+h-17)}" width="${number(w-20)}" height="7" rx="3.5"/>
   <rect class="pz-fill" x="${number(x+10)}" y="${number(y+h-17)}" width="${number(Math.max(0,Math.min(100,cell.pct))/100*(w-20))}" height="7" rx="3.5"/>`:'';
  const badge=cell.count&&look.plates&&w>=70?`<g class="pz-count"><circle cx="${number(x+w-15)}" cy="${number(y+15)}" r="11"/>
   <text x="${number(x+w-15)}" y="${number(y+19.5)}" text-anchor="middle">${cell.count}</text></g>`:'';
  const symbol=cell.icon&&h>=110&&w>=90?`<image href="${esc(cell.icon)}" x="${number(x+w/2-13)}" y="${number(y+7)}" width="26" height="26" preserveAspectRatio="xMidYMid meet"/>`:'';
  const hatch=zone.fixture==='blocked'?`<rect class="pz-hatch" x="${number(x)}" y="${number(y)}" width="${number(w)}" height="${number(h)}" rx="10"/>`:'';
  return `<g class="pz tone-${tone}${zone.fixture==='blocked'?' fx-blocked':''}${chosen.has(zone.id)?' is-selected':''}${bad.has(zone.id)?' has-problem':''}${dimmed.has(zone.id)?' is-dim':''}" data-zone="${esc(zone.id)}"${tint}
   ${editing?'':` role="button" tabindex="0" aria-pressed="${chosen.has(zone.id)}" aria-label="${esc(aria)}"${action?` data-action="${esc(action)}" data-id="${esc(zone.id)}"`:''}`}>
   <title>${esc(aria)}</title>
   <rect class="pz-body" x="${number(x)}" y="${number(y)}" width="${number(w)}" height="${number(h)}" rx="10"/>${hatch}${symbol}
   ${lines.length?`<text class="pz-name" x="${number(x+w/2)}" y="${number(top+size*.92)}" text-anchor="middle" font-size="${number(size)}"
    style="font-family:${family};font-weight:${look.weight};fill:${ink};stroke:${edge}">${tspans}</text>`:''}
   ${bar}${percent?`<text class="pz-pct" x="${number(x+w-10)}" y="${number(y+h-22)}" text-anchor="end">${Math.round(cell.pct)}%</text>`:''}${badge}${cell.impediments&&w>=40?`<g class="pz-imp"><circle cx="${number(x+14)}" cy="${number(y+14)}" r="10" fill="#c83232" stroke="white" stroke-width="1.5"/><text x="${number(x+14)}" y="${number(y+18)}" text-anchor="middle" fill="white" font-size="13" font-weight="800">!</text></g>`:''}</g>`;
 }).join('');
 const blocks=(plant.blocks||[]).filter(block=>block.x1>block.x0).map(block=>{
  const x=block.x0*U+3,w=(Math.min(block.x1,columns)-block.x0)*U-6;
  return `<g class="plant-block"><rect x="${number(x)}" y="${height+6}" width="${number(w)}" height="22" rx="6"/>
   <text x="${number(x+w/2)}" y="${height+21}" text-anchor="middle">${esc(block.label)}</text></g>`;
 }).join('');
 // Cores gerais escolhidas no editor da planta; o fundo, o prédio e a área indisponível aparecem também no mapa 2D.
 const paintVars=[['background','--plant-bg'],['building','--plant-building'],['blocked','--plant-blocked']]
  .filter(([key])=>/^#[0-9a-f]{6}$/i.test(look[key])).map(([key,name])=>name+':'+look[key]).join(';');
 return `<svg class="plant2d${editing?' is-editing':''}" viewBox="-6 -6 ${width+12} ${height+40}" role="group" aria-label="${esc(label)}"${paintVars?` style="${paintVars}"`:''}>
  <defs><pattern id="plant-hatch" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
   <rect width="6" height="12" fill="currentColor" opacity=".22"/></pattern></defs>
  <rect class="plant-floor" x="-6" y="-6" width="${width+12}" height="${height+12}" rx="14"/>
  <g class="plant-grid" aria-hidden="true">${Array.from({length:columns+1},(_,i)=>`<line x1="${i*U}" y1="0" x2="${i*U}" y2="${height}"/>`).join('')}
   ${Array.from({length:rows+1},(_,i)=>`<line x1="0" y1="${i*V}" x2="${width}" y2="${i*V}"/>`).join('')}</g>
  ${zones}${blocks}${extra}</svg>`;
}

/* Converte um ponto da tela em coordenadas da grade (colunas e fileiras). */
export function gridPoint(svg,event){
 const matrix=svg.getScreenCTM();
 if(!matrix)return {x:0,y:0};
 const point=new DOMPoint(event.clientX,event.clientY).matrixTransform(matrix.inverse());
 return {x:point.x/U,y:point.y/V};
}
