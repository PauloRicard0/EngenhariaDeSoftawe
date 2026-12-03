/* Administração → Planta 3D: editor visual das áreas, dos blocos e do texto da planta.
   Move, redimensiona, reparte, duplica e exclui áreas sobre uma grade de 0,25. O desenho usa plant2d.js e a prévia usa office.js.
   O rascunho vive neste módulo: a atualização automática da tela não o apaga. Quem grava é o app.js (ctx.save). */
import {plantSvg,gridPoint,plantBounds,U,V} from '/plant2d.js';
import {FONT_NAMES,WEIGHTS,SCENE_COLORS,PALETTE_NAMES,isHex,defaultStyle} from '/fonts.js';

const STEP=.25,MIN=.5,MAX_COLUMNS=40,MAX_ROWS=8,MAX_WIDTH=12,MAX_ZONES=80,MAX_BLOCKS=6;
const snap=value=>Math.round(value/STEP)*STEP;
const clamp=(value,low,high)=>Math.min(high,Math.max(low,value));
const round=value=>Math.round(value*100)/100;
const clone=value=>JSON.parse(JSON.stringify(value));
const HANDLES=[['nw',0,0],['n',.5,0],['ne',1,0],['e',1,.5],['se',1,1],['s',.5,1],['sw',0,1],['w',0,.5]];
const CURSORS={nw:'nwse-resize',se:'nwse-resize',ne:'nesw-resize',sw:'nesw-resize',n:'ns-resize',s:'ns-resize',e:'ew-resize',w:'ew-resize'};

let st=null;        // rascunho em edição; sobrevive às atualizações da tela
let preview=null;   // cena 3D da prévia
let notice='';

export function plantEditorReset(){st=null;notice='';}
export function plantEditorDirty(){return Boolean(st&&JSON.stringify(snapshot())!==st.saved);}
const snapshot=()=>({plant:st.draft,links:st.links});

function linksOf(boxes){
 const links={};
 for(const box of boxes)for(const id of box.positions||[])links[id]=box.id;
 return links;
}
function start(ctx,root=st?.root){
 const draft=clone(ctx.plant);
 draft.style={...defaultStyle,...draft.style};
 delete draft.columns;
 st={draft,links:linksOf(ctx.boxes),selected:'',history:[],future:[],saved:'',editing:false,drag:null,ctx,root,
  revision:ctx.revision,base:ctx.base,saving:false,conflict:false};
 st.saved=JSON.stringify(snapshot());
}
function slug(text,taken){
 const base=(String(text).normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-+|-+$/g,'')||'area').slice(0,34);
 let id=base,n=2;
 while(taken.has(id))id=base+'-'+n++;
 return id;
}
const ids=()=>new Set(st.draft.zones.map(zone=>zone.id));
const zoneOf=id=>st.draft.zones.find(zone=>zone.id===id);
const linkable=zone=>!st.ctx.options.unlinked.includes(zone.fixture);

function remember(){
 st.history.push(JSON.stringify(snapshot()));
 if(st.history.length>80)st.history.shift();
 st.future=[];
 if(!st.conflict)notice='';
}
function restore(text){
 const value=JSON.parse(text);
 st.draft=value.plant;st.links=value.links;
 if(!zoneOf(st.selected))st.selected='';
}
function undo(){
 if(!st.history.length)return;
 st.future.push(JSON.stringify(snapshot()));
 restore(st.history.pop());paint();
}
function redo(){
 if(!st.future.length)return;
 st.history.push(JSON.stringify(snapshot()));
 restore(st.future.pop());paint();
}

/* Áreas que se sobrepõem ou saem dos limites da planta: o servidor recusa a gravação. */
function problems(){
 const bad=new Set(),pairs=[];
 const zones=st.draft.zones;
 let message=zones.length?'':'Mantenha pelo menos uma área na planta.';
 for(const [index,a] of zones.entries()){
  if(!a.name.trim()||a.x+a.w>MAX_COLUMNS||a.y+a.h>MAX_ROWS||a.x<0||a.y<0||a.w<MIN||a.w>MAX_WIDTH||a.h<MIN){
   bad.add(a.id);
   if(!message)message=a.name.trim()?`Ajuste as dimensões de “${a.name}” aos limites da planta.`:'Preencha o nome da área selecionada ou destacada.';
  }
  for(const b of zones.slice(index+1)){
   if(a.x<b.x+b.w-1e-6&&b.x<a.x+a.w-1e-6&&a.y<b.y+b.h-1e-6&&b.y<a.y+a.h-1e-6){bad.add(a.id);bad.add(b.id);pairs.push([a.name,b.name]);}
  }
 }
 if(pairs.length)message='Há áreas sobrepostas ('+pairs.slice(0,2).map(pair=>pair.join(' e ')).join(', ')+(pairs.length>2?'…':'')+'). Mova ou redimensione uma delas.';
 if(!message&&st.draft.blocks.some(block=>!block.label.trim()||block.x1<=block.x0))message='Preencha o nome de cada bloco e informe um fim depois do início.';
 return {bad:[...bad],message};
}

function cells(){
 const names=new Map(st.ctx.boxes.map(box=>[box.id,box]));
 const result={};
 for(const zone of st.draft.zones){
  const box=names.get(st.links[zone.id]);
  result[zone.id]={tone:box?'start':'free',name:zone.name,count:0,icon:box&&box.icon||null};
 }
 return result;
}

/* A grade mostra uma coluna e uma fileira de sobra para soltar áreas além da borda. Durante o arrasto a medida fica
   congelada: se mudasse a cada movimento, o desenho encolheria e a área fugiria do ponteiro. */
function viewBounds(){
 if(st.drag?.bounds)return {...st.drag.bounds,fixed:true};
 const natural=plantBounds(st.draft);
 return {columns:Math.min(MAX_COLUMNS,natural.columns+1),rows:Math.min(MAX_ROWS,natural.rows+1)};
}
function handles(){
 const zone=zoneOf(st.selected);
 if(!zone)return '';
 const x=zone.x*U,y=zone.y*V,w=zone.w*U,h=zone.h*V;
 return `<g class="pe-handles"><rect class="pe-frame" x="${x}" y="${y}" width="${w}" height="${h}" rx="10"/>`+
  HANDLES.map(([dir,fx,fy])=>`<rect class="pe-handle" data-handle="${dir}" x="${x+fx*w-8}" y="${y+fy*h-8}" width="16" height="16" rx="4" style="cursor:${CURSORS[dir]}"/>`).join('')+'</g>';
}

function paintCanvas(){
 const host=st.root.querySelector('#pe-canvas');
 const found=problems();
 host.innerHTML=plantSvg(st.draft,{cells:cells(),selected:st.selected,problems:found.bad,editing:true,extra:handles(),bounds:viewBounds(),
  style:{},label:'Planta em edição'});
 const status=st.root.querySelector('#pe-status');
 const count=st.draft.zones.length;
 status.className=found.message?'notice pe-warning':'hint';
 status.textContent=found.message||count+(count===1?' área':' áreas')+' na planta. Use as setas para mover a área escolhida.';
 const dirty=plantEditorDirty();
 const saveStatus=st.root.querySelector('#pe-save-status');
 if(saveStatus)saveStatus.textContent=st.saving?'Salvando a planta…':notice||(dirty?'Alterações ainda não salvas.':'');
 for(const button of st.root.querySelectorAll('[data-pe="save"],[data-pe="discard"]'))button.disabled=!dirty||st.saving||(button.dataset.pe==='save'&&Boolean(found.message||st.conflict));
 const current=st.root.querySelector('[data-pe="load-current"]');if(current)current.hidden=!st.conflict;
 st.root.querySelector('[data-pe="undo"]').disabled=!st.history.length;
 st.root.querySelector('[data-pe="redo"]').disabled=!st.future.length;
 for(const key of ['duplicate','delete','snap-grid'])st.root.querySelector(`[data-pe="${key}"]`).disabled=!st.selected||!st.ctx.canEdit;
 const locate=st.root.querySelector('#pe-locate');if(locate){locate.innerHTML='<option value="">Escolher área…</option>'+st.draft.zones.map(z=>`<option value="${st.ctx.esc(z.id)}"${z.id===st.selected?' selected':''}>${st.ctx.esc(z.name)}</option>`).join('');}
 const flag=st.root.querySelector('#pe-dirty');
 if(flag)flag.hidden=!dirty;
 if(preview?.live)schedulePreview();
}

function field(label,name,value,extra='',hint=''){
 return `<label>${label}<input name="${name}" value="${st.ctx.esc(value)}" ${extra}>${hint?`<small class="hint">${hint}</small>`:''}</label>`;
}
function paintZone(){
 const {esc,options,icons,boxes}=st.ctx;
 const zone=zoneOf(st.selected);
 const host=st.root.querySelector('#pe-zone');
 if(!zone){host.innerHTML='<p class="empty">Clique em uma área da planta para editar nome, posição, tamanho e box vinculado.</p>';return;}
 const dis=st.ctx.canEdit?'':' disabled';
 const fixtures=Object.entries(options.fixtures).map(([key,label])=>`<option value="${key}"${key===zone.fixture?' selected':''}>${esc(label)}</option>`).join('');
 const iconOptions=['<option value="">Automático (pelo box)</option>',...icons.map(([id,label])=>`<option value="${esc(id)}"${id===zone.icon?' selected':''}>${esc(label)}</option>`)].join('');
 const taken=new Map();
 for(const [zoneId,boxId] of Object.entries(st.links))if(zoneId!==zone.id)taken.set(boxId,true);
 const boxOptions=['<option value="">Sem box vinculado</option>',...boxes.map(box=>`<option value="${esc(box.id)}"${st.links[zone.id]===box.id?' selected':''}>${esc(box.name)}${taken.has(box.id)?' (já usado em outra área)':''}</option>`)].join('');
 const canLink=linkable(zone);
 const limits={x:[0,MAX_COLUMNS-MIN],y:[0,MAX_ROWS-MIN],w:[MIN,MAX_WIDTH],h:[MIN,MAX_ROWS]};
 const num=(label,name)=>`<label>${label}<input type="number" name="${name}" value="${round(zone[name])}" step="${STEP}" min="${limits[name][0]}" max="${limits[name][1]}"${dis}></label>`;
 host.innerHTML=`<form id="pe-zone-form" autocomplete="off" class="pe-form">
  ${field('Nome na planta','name',zone.name,'maxlength="40" required'+dis)}
  <label>Tipo de área<select name="fixture"${dis}>${fixtures}</select></label>
  <div class="pe-grid4">${num('Coluna','x')}${num('Fileira','y')}${num('Largura','w')}${num('Profundidade','h')}</div>
  <label>Box vinculado<select name="link"${canLink&&dis===''?'':' disabled'}>${boxOptions}</select>
   <small class="hint">${canLink?'O avanço e as frotas deste box colorem a área.':'Este tipo de área não recebe box.'}</small></label>
  ${canLink?field('Tipo de serviço','kind',zone.kind||'','maxlength="60"'+dis,'Ajuda a sugerir o box (ex.: Lubrificação).'):''}
  ${canLink?`<label>Ícone no piso<select name="icon"${dis}>${iconOptions}</select></label>`:''}
  <div class="pe-grid2">
   <label class="pe-color"><span>Cor da área</span><input type="color" name="color" value="${zone.color||'#3b82c4'}"${dis}></label>
   <label class="layout-check"><input type="checkbox" name="colorAuto"${zone.color?'':' checked'}${dis}><span>Cor automática (pelo avanço)</span></label></div>
  <div class="pe-grid2">
   <label class="layout-check"><input type="checkbox" name="labelShow"${zone.label?.show===false?'':' checked'}${dis}><span>Mostrar nome na área</span></label>
   <label class="layout-range"><span>Tamanho do nome <output data-for="labelScale">${Math.round((zone.label?.scale||1)*100)}%</output></span>
    <input type="range" name="labelScale" min=".5" max="2" step=".05" value="${zone.label?.scale||1}"${dis}></label></div>
  </form>
  <fieldset class="pe-split"${dis}><legend>Repartir esta área</legend>
   <div class="pe-grid3"><label>Em<select name="parts"><option>2</option><option>3</option><option>4</option></select></label>
   <label>Sentido<select name="axis"><option value="x">Lado a lado</option><option value="y">Frente e fundo</option></select></label>
   <button type="button" class="secondary" data-pe="split-now">${st.ctx.icon('layout')}<span>Repartir</span></button></div></fieldset>`;
}

function paintBlocks(){
 const {esc}=st.ctx;
 const dis=st.ctx.canEdit?'':' disabled';
 const host=st.root.querySelector('#pe-blocks');
 const rows=st.draft.blocks.map((block,index)=>`<div class="pe-block" data-index="${index}">
  <input name="label" value="${esc(block.label)}" aria-label="Nome do bloco" maxlength="30"${dis}>
  <input type="number" name="x0" value="${block.x0}" step="${STEP}" min="0" max="${MAX_COLUMNS}" aria-label="Início (coluna)"${dis}>
  <input type="number" name="x1" value="${block.x1}" step="${STEP}" min="0" max="${MAX_COLUMNS}" aria-label="Fim (coluna)"${dis}>
  <button type="button" class="icon-btn" data-pe="block-delete" data-index="${index}" aria-label="Excluir bloco ${esc(block.label)}" title="Excluir bloco"${dis}>${st.ctx.icon('clear')}</button></div>`).join('');
 host.innerHTML=`<p class="panel-copy">Faixas de identificação sob a planta. Início e fim são colunas da grade.</p>
  <div class="pe-block pe-block-head" aria-hidden="true"><span>Nome</span><span>Início</span><span>Fim</span><span></span></div>${rows}
  <button type="button" class="secondary" data-pe="block-add"${st.draft.blocks.length>=MAX_BLOCKS?' disabled':dis}>${st.ctx.icon('plus')}<span>Adicionar bloco</span></button>`;
}

function paintStyle(){
 const {esc}=st.ctx;
 const style=st.draft.style;
 const dis=st.ctx.canEdit?'':' disabled';
 const fonts=st.ctx.options.fonts.map(key=>`<option value="${key}"${key===style.font?' selected':''}>${esc(FONT_NAMES[key]||key)}</option>`).join('');
 const weights=WEIGHTS.map(([value,label])=>`<option value="${value}"${value===style.weight?' selected':''}>${label}</option>`).join('');
 const check=(name,label)=>`<label class="layout-check"><input type="checkbox" name="${name}"${style[name]?' checked':''}${dis}><span>${label}</span></label>`;
 const tint=(name,label)=>`<div class="pe-grid2"><label class="pe-color"><span>${label}</span><input type="color" name="${name}" value="${/^#/.test(style[name])?style[name]:'#103e30'}"${dis}></label>
  <label class="layout-check"><input type="checkbox" name="${name}Auto"${/^#/.test(style[name])?'':' checked'}${dis}><span>Automático</span></label></div>`;
 st.root.querySelector('#pe-style').innerHTML=`<form id="pe-style-form" class="pe-form" autocomplete="off">
  <div class="pe-grid2"><label>Fonte<select name="font"${dis}>${fonts}</select></label><label>Peso<select name="weight"${dis}>${weights}</select></label></div>
  <label class="layout-range"><span>Tamanho dos textos <output data-for="scale">${Math.round(style.scale*100)}%</output></span>
   <input type="range" name="scale" min=".6" max="1.8" step=".05" value="${style.scale}"${dis}></label>
  ${tint('color','Cor do texto')}${tint('outline','Cor do contorno')}
  <div class="pe-checks">${check('uppercase','Texto em maiúsculas')}${check('plates','Placas das frotas')}${check('percent','Percentual de avanço')}
   ${check('technicians','Técnicos nas frotas')}${check('machines','Máquinas detalhadas (desligue para ícones simples)')}${check('shadows','Sombras suaves')}</div></form>`;
}

function paintColors(){
 const host=st.root.querySelector('#pe-colors');
 if(!host)return;
 const {esc}=st.ctx;
 const style=st.draft.style,dis=st.ctx.canEdit?'':' disabled';
 const palettes=Object.entries(PALETTE_NAMES).map(([key,label])=>`<option value="${key}"${key===style.palette?' selected':''}>${esc(label)}</option>`).join('');
 const rows=SCENE_COLORS.map(([key,label,help])=>{
  const own=isHex(style[key]);
  return `<div class="pe-color-row"><span><strong>${esc(label)}</strong><small>${esc(help)}</small></span>
   <input type="color" name="${key}" value="${own?style[key]:'#8a9a98'}" aria-label="${esc(label)}"${own?'':' disabled'}${dis}>
   <label class="layout-check"><input type="checkbox" name="${key}Auto"${own?'':' checked'}${dis}><span>Automática</span></label></div>`;
 }).join('');
 host.innerHTML=`<form id="pe-colors-form" class="pe-form pe-colors" autocomplete="off">
  <label>Paleta de base<select name="palette"${dis}>${palettes}</select></label>
  ${rows}
  <p class="pe-hint">Automática segue a paleta. A prévia 3D mostra todas as cores. O mapa 2D usa fundo, prédio e área indisponível. As cores das situações (concluído, em andamento…) ficam em Layout e aparência.</p>
  <div class="actions no-print"><button type="button" class="secondary" data-pe="colors-reset"${dis}><span>Voltar às cores automáticas</span></button></div></form>`;
}
function paint(){paintCanvas();paintZone();paintBlocks();paintStyle();paintColors();}

/* ---------- operações ---------- */
function freeSpot(w,h){
 for(let y=0;y+h<=MAX_ROWS;y+=STEP)for(let x=0;x+w<=MAX_COLUMNS;x+=STEP){
  const hit=st.draft.zones.some(z=>x<z.x+z.w-1e-6&&z.x<x+w-1e-6&&y<z.y+z.h-1e-6&&z.y<y+h-1e-6);
  if(!hit)return {x,y};
 }
 return null;
}
function addZone(){
 if(st.draft.zones.length>=MAX_ZONES){notice='A planta aceita no máximo '+MAX_ZONES+' áreas.';paintCanvas();return;}
 const spot=freeSpot(1,1);
 if(!spot){notice='Não há espaço livre para incluir uma área. Redimensione ou mova uma área da planta.';paintCanvas();return;}
 remember();
 const id=slug('nova-area',ids());
 st.draft.zones.push({id,name:'Nova área',x:spot.x,y:spot.y,w:1,h:1,fixture:'floor'});
 st.selected=id;paint();
}
function duplicate(){
 const zone=zoneOf(st.selected);
 if(!zone||st.draft.zones.length>=MAX_ZONES)return;
 const spot=freeSpot(zone.w,zone.h);
 if(!spot){notice='Não há espaço livre para duplicar esta área.';paintCanvas();return;}
 remember();
 const copy={...clone(zone),name:zone.name.slice(0,32)+' (cópia)'};
 copy.id=slug(zone.id,ids());
 copy.x=spot.x;copy.y=spot.y;
 st.draft.zones.push(copy);
 st.selected=copy.id;paint();
}
function remove(){
 const zone=zoneOf(st.selected);
 if(!zone)return;
 if(st.draft.zones.length===1){notice='Mantenha pelo menos uma área na planta.';paintCanvas();return;}
 remember();
 st.draft.zones=st.draft.zones.filter(item=>item.id!==zone.id);
 delete st.links[zone.id];
 st.selected='';
 notice='Área "'+zone.name+'" excluída. Use Desfazer para recuperá-la.';
 paint();
}
function split(){
 const zone=zoneOf(st.selected);
 if(!zone)return;
 const form=st.root.querySelector('.pe-split');
 const parts=Number(form.querySelector('[name="parts"]').value),axis=form.querySelector('[name="axis"]').value;
 const length=axis==='x'?zone.w:zone.h;
 if(length/parts<MIN-1e-6){notice='A área é pequena demais para repartir em '+parts+' partes (mínimo de '+MIN+' por parte).';paintCanvas();return;}
 if(st.draft.zones.length+parts-1>MAX_ZONES){notice='A planta aceita no máximo '+MAX_ZONES+' áreas.';paintCanvas();return;}
 remember();
 const taken=ids();
 const units=Math.round(length/STEP),base=Math.floor(units/parts);
 const sizes=Array.from({length:parts},(_,index)=>(base+Number(index<units%parts))*STEP);
 let cursor=axis==='x'?zone.x:zone.y;
 const created=[];
 for(const [i,size] of sizes.entries()){
  const piece=i?{...clone(zone),id:slug(zone.id,taken),name:zone.name.slice(0,38)+' '+(i+1)}:zone;
  if(i){taken.add(piece.id);delete piece.box;}
  if(axis==='x'){piece.x=round(cursor);piece.w=size;}else{piece.y=round(cursor);piece.h=size;}
  cursor+=size;
  if(i)created.push(piece);
 }
 st.draft.zones.push(...created);
 notice='Área repartida em '+parts+' partes. A primeira mantém o box vinculado; vincule as demais.';
 paint();
}

/* ---------- arrastar e redimensionar ---------- */
function applyDrag(point){
 const {mode,dir,origin,start:from,bounds:limit}=st.drag;
 const zone=zoneOf(st.selected);
 if(!zone)return;
 const dx=point.x-from.x,dy=point.y-from.y;
 if(mode==='move'){
  zone.x=round(clamp(snap(origin.x+dx),0,Math.max(0,limit.columns-origin.w)));
  zone.y=round(clamp(snap(origin.y+dy),0,Math.max(0,limit.rows-origin.h)));
  return;
 }
 let {x,y,w,h}=origin;
 const right=origin.x+origin.w,bottom=origin.y+origin.h;
 if(dir.includes('e'))w=clamp(snap(origin.w+dx),MIN,Math.min(MAX_WIDTH,limit.columns-origin.x));
 if(dir.includes('s'))h=clamp(snap(origin.h+dy),MIN,Math.max(MIN,limit.rows-origin.y));
 if(dir.includes('w')){x=clamp(snap(origin.x+dx),Math.max(0,right-MAX_WIDTH),right-MIN);w=right-x;}
 if(dir.includes('n')){y=clamp(snap(origin.y+dy),0,bottom-MIN);h=bottom-y;}
 Object.assign(zone,{x:round(x),y:round(y),w:round(w),h:round(h)});
}
function onPointerDown(event){
 if(!st.ctx.canEdit&&!event.target.closest('.pz'))return;
 const svg=event.target.closest('svg');
 if(!svg)return;
 const handle=event.target.closest('[data-handle]');
 const area=event.target.closest('.pz');
 if(!handle&&!area){st.selected='';paint();return;}
 event.preventDefault();
 st.root.querySelector('#pe-canvas').focus({preventScroll:true});
 if(area&&!handle&&area.dataset.zone!==st.selected){st.selected=area.dataset.zone;paintCanvas();paintZone();}
 const zone=zoneOf(st.selected);
 if(!zone)return;
 if(!st.ctx.canEdit){paintCanvas();return;}
 st.drag={mode:handle?'resize':'move',dir:handle?.dataset.handle||'',origin:{x:zone.x,y:zone.y,w:zone.w,h:zone.h},
  start:gridPoint(svg,event),before:JSON.stringify(snapshot()),moved:false,bounds:(({columns,rows})=>({columns,rows}))(viewBounds())};
 window.addEventListener('pointermove',onPointerMove);
 window.addEventListener('pointerup',onPointerUp,{once:true});
 window.addEventListener('pointercancel',onPointerUp,{once:true});
}
function onPointerMove(event){
 const svg=st.root.querySelector('#pe-canvas svg');
 if(!st.drag||!svg)return;
 const before=JSON.stringify(zoneOf(st.selected));
 applyDrag(gridPoint(svg,event));
 if(JSON.stringify(zoneOf(st.selected))!==before){st.drag.moved=true;paintCanvas();paintZoneNumbers();}
}
function onPointerUp(){
 window.removeEventListener('pointermove',onPointerMove);
 window.removeEventListener('pointerup',onPointerUp);
 window.removeEventListener('pointercancel',onPointerUp);
 if(!st)return;
 if(st.drag?.moved){
  st.history.push(st.drag.before);st.future=[];
  if(st.history.length>80)st.history.shift();
  paint();
 }
 st.drag=null;
}
function paintZoneNumbers(){
 const zone=zoneOf(st.selected),form=st.root.querySelector('#pe-zone-form');
 if(!zone||!form)return;
 for(const key of ['x','y','w','h'])form.elements[key].value=round(zone[key]);
}

/* ---------- formulários ---------- */
function onZoneInput(event){
 const form=event.target.form;
 const zone=zoneOf(st.selected);
 if(!zone||form?.id!=='pe-zone-form')return;
 const target=event.target,name=target.name;
 if(!st.editing){remember();st.editing=true;}
 if(name==='name')zone.name=target.value.slice(0,40);
 else if(name==='fixture'){
  zone.fixture=target.value;
  if(!linkable(zone)){delete st.links[zone.id];delete zone.box;delete zone.kind;delete zone.icon;}
 }else if(['x','y','w','h'].includes(name)){
  const value=Number(target.value);
  if(!Number.isFinite(value))return;
  const low=name==='w'||name==='h'?MIN:0;
  const high={x:MAX_COLUMNS-MIN,y:MAX_ROWS-MIN,w:MAX_WIDTH,h:MAX_ROWS}[name];
  zone[name]=round(clamp(snap(value),low,high));
 }else if(name==='link'){
  if(target.value)st.links[zone.id]=target.value;else delete st.links[zone.id];
  const box=st.ctx.boxes.find(item=>item.id===target.value);
  if(box){zone.box=box.name;if(!zone.kind&&box.kind)zone.kind=box.kind;}
  else delete zone.box;
 }else if(name==='kind'){if(target.value)zone.kind=target.value;else delete zone.kind;}
 else if(name==='icon'){if(target.value)zone.icon=target.value;else delete zone.icon;}
 else if(name==='color'){zone.color=target.value;form.elements.colorAuto.checked=false;}
 else if(name==='colorAuto'){if(target.checked)delete zone.color;else zone.color=form.elements.color.value;}
 else if(name==='labelShow'||name==='labelScale'){
  const show=form.elements.labelShow.checked,scale=Number(form.elements.labelScale.value);
  if(show&&scale===1)delete zone.label;else zone.label={show,scale};
  const output=form.querySelector('output[data-for="labelScale"]');
  if(output)output.textContent=Math.round(scale*100)+'%';
 }
 paintCanvas();
 if(event.type==='change'&&['x','y','w','h','fixture'].includes(name))paintZone();
}
let previewTimer=0,previewVersion=0;
const schedulePreview=()=>{clearTimeout(previewTimer);previewTimer=setTimeout(()=>{if(preview?.live)refreshPreview();},300);};
function onColorsInput(event){
 const form=event.target.form;
 if(form?.id!=='pe-colors-form')return false;
 const style=st.draft.style,target=event.target,name=target.name;
 if(!st.editing){remember();st.editing=true;}
 if(name==='palette')style.palette=target.value;
 else if(name.endsWith('Auto')){
  const key=name.slice(0,-4),picker=form.elements[key];
  style[key]=target.checked?'auto':picker.value;
  picker.disabled=target.checked||!st.ctx.canEdit;
 }else if(SCENE_COLORS.some(([key])=>key===name))style[name]=target.value;
 paintCanvas();
 return true;
}
function onStyleInput(event){
 if(onColorsInput(event))return;
 const form=event.target.form;
 if(form?.id!=='pe-style-form')return;
 const style=st.draft.style,target=event.target,name=target.name;
 if(!st.editing){remember();st.editing=true;}
 if(target.type==='checkbox'&&!name.endsWith('Auto'))style[name]=target.checked;
 else if(name==='font')style.font=target.value;
 else if(name==='weight')style.weight=Number(target.value);
 else if(name==='scale'){
  style.scale=Number(target.value);
  const output=form.querySelector('output[data-for="scale"]');
  if(output)output.textContent=Math.round(style.scale*100)+'%';
 }else if(name==='color'||name==='outline'){style[name]=target.value;form.elements[name+'Auto'].checked=false;}
 else if(name==='colorAuto'||name==='outlineAuto'){
  const key=name.replace('Auto','');
  style[key]=target.checked?'auto':form.elements[key].value;
 }
 paintCanvas();
}
function onBlockInput(event){
 const row=event.target.closest('.pe-block[data-index]');
 if(!row)return;
 const block=st.draft.blocks[Number(row.dataset.index)];
 if(!block)return;
 if(!st.editing){remember();st.editing=true;}
 const {name,value}=event.target;
 if(name==='label')block.label=value.slice(0,30);
 else if(name==='x0'||name==='x1'){const number=Number(value);if(Number.isFinite(number))block[name]=round(clamp(snap(number),0,MAX_COLUMNS));}
 paintCanvas();
}
function addBlock(){
 if(st.draft.blocks.length>=MAX_BLOCKS)return;
 remember();
 const used=new Set(st.draft.blocks.map(block=>block.id));
 let letter=65;
 while(used.has(String.fromCharCode(letter)))letter++;
 const {columns}=plantBounds(st.draft);
 const last=Math.max(0,...st.draft.blocks.map(block=>block.x1));
 st.draft.blocks.push({id:String.fromCharCode(letter),label:'Bloco '+String.fromCharCode(letter),x0:Math.min(last,columns-MIN),x1:columns});
 paint();
}

/* ---------- prévia 3D ---------- */
async function refreshPreview(){
 const host=st.root.querySelector('#pe-scene');
 const message=st.root.querySelector('#pe-preview-message');
 if(!host)return;
 const links=st.root.querySelector('#pe-preview-links');
 const version=++previewVersion;
 const show=text=>{if(version===previewVersion&&host.isConnected)message.textContent=text;};
 preview?.stop?.();
 preview={live:true};
 const found=problems();
 if(found.message){links.hidden=true;show(found.message);return;}
 const positions=new Map(),boxNames=new Map(st.ctx.boxes.map(box=>[box.id,box.name]));
 const list=links.querySelector('ul');list.replaceChildren();
 for(const zone of st.draft.zones){
  const box=st.links[zone.id];
  if(!boxNames.has(box)||!linkable(zone))continue;
  if(!positions.has(box))positions.set(box,[]);
  positions.get(box).push(zone.id);
  const item=document.createElement('li');item.textContent=zone.name+' · '+boxNames.get(box);list.append(item);
 }
 links.hidden=positions.size===0;
 show('Carregando a prévia 3D…');
 try{
  const {makeOffice}=await import('/office.js');
  if(version!==previewVersion||!host.isConnected)return;
  const boxes=st.ctx.boxes.filter(box=>positions.has(box.id)).map(box=>({id:box.id,name:box.name,state:'livre',
   label:'Prévia',positionIds:positions.get(box.id),rows:[],actual:[],capacity:1,count:0,art:box.icon||null}));
  show('Prévia das áreas e dos vínculos em edição.');
  const stop=makeOffice(host,boxes,clone(st.draft),()=>{},st.ctx.theme,null,()=>show('A cena 3D está indisponível neste navegador. Confira as áreas no mapa 2D.'),
   {animate:false,palette:st.ctx.palette,style:st.draft.style,status:st.ctx.status});
  preview={stop,live:true};
 }catch(error){console.error('Prévia 3D',error);show('Não foi possível montar a prévia 3D. Confira as áreas no mapa 2D.');}
}
export function plantEditorDispose(){onPointerUp();clearTimeout(previewTimer);previewVersion++;preview?.stop?.();preview=null;}

/* ---------- montagem ---------- */
export function plantEditorHtml(ctx){
 if(!st||(!st.saving&&!plantEditorDirty()&&(st.base!==ctx.base||st.ctx.revision!==ctx.revision)))start(ctx);
 st.ctx=ctx;
 const {btn,panel,icon,canEdit}=ctx;
 const action=(label,key,i,cls='secondary',extra='')=>`<button type="button" class="${cls}" data-pe="${key}" ${extra}>${icon(i)}<span>${label}</span></button>`;
 const tools=`<div class="pe-toolbar no-print" role="toolbar" aria-label="Ferramentas da planta">
  ${action('Nova área','add','plus','secondary',canEdit?'':'disabled')}${action('Duplicar','duplicate','copy','secondary',canEdit?'':'disabled')}
  ${action('Excluir','delete','trash','secondary danger',canEdit?'':'disabled')}${action('Ajustar à grade','snap-grid','check','secondary',canEdit?'':'disabled')}<label class="pe-locate">Localizar área<select id="pe-locate"></select></label>
  <span class="pe-sep" aria-hidden="true"></span>
  ${action('Desfazer','undo','undo')}${action('Refazer','redo','redo')}</div>`;
 const map=panel('Planta da oficina',`${tools}<div id="pe-canvas" class="pe-canvas" tabindex="0" aria-label="Planta em edição. Use as setas para mover a área escolhida."></div>
  <p id="pe-status" class="hint" role="status"></p>`,
  '<span id="pe-dirty" class="chip amber" hidden>Alterações não salvas</span>','Clique para escolher, arraste para mover e use as alças para redimensionar.');
 const side=panel('Área escolhida','<div id="pe-zone"></div>')+panel('Blocos','<div id="pe-blocks"></div>')+panel('Texto e exibição','<div id="pe-style"></div>')+panel('Cores gerais','<div id="pe-colors"></div>');
 const view=panel('Prévia 3D',`<div class="actions no-print">${action('Atualizar prévia 3D','preview','box','secondary')}</div>
  <div class="office-scene-scroll"><div id="pe-scene" class="office pe-scene"></div></div>
  <p id="pe-preview-message" class="hint" role="status">A prévia usa a planta em edição, sem gravar.</p>
  <details id="pe-preview-links" hidden><summary>Vínculos da prévia</summary><ul></ul></details>`);
 const footer=canEdit?`<div class="actions pe-footer no-print">${action('Salvar planta','save','check','primary','disabled')}
  ${action('Descartar alterações','discard','clear','secondary','disabled')}${action('Restaurar planta padrão','default','undo','secondary')}
  ${action('Carregar versão atual','load-current','restore','secondary','hidden')}<p id="pe-save-status" class="layout-status" role="status"></p></div>`:
  '<p class="notice">Seu perfil pode consultar a planta, mas não alterá-la.</p>';
 return `<section id="plant-editor" class="plant-editor stack"><div class="pe-layout"><div class="pe-main stack">${map}${view}</div><div class="pe-side stack">${side}</div></div>${footer}</section>`;
}

export function plantEditorBind(root){
 const host=root.querySelector('#plant-editor');
 if(!host||!st)return;
 st.root=host;
 st.drag=null;
 paint();
 host.addEventListener('pointerdown',event=>{if(event.target.closest('#pe-canvas'))onPointerDown(event);});
 host.addEventListener('input',event=>{onZoneInput(event);onStyleInput(event);onBlockInput(event);});
 host.addEventListener('change',event=>{if(event.target.id==='pe-locate'){st.selected=zoneOf(event.target.value)?.id||'';paint();return;}onZoneInput(event);onStyleInput(event);onBlockInput(event);});
 host.addEventListener('focusout',()=>{st.editing=false;});
 host.addEventListener('keydown',event=>{
  if(event.target.closest('input,select,textarea'))return;
  const zone=zoneOf(st.selected);
  const key=event.key.toLowerCase();
  if((event.ctrlKey||event.metaKey)&&key==='z'){event.preventDefault();event.shiftKey?redo():undo();return;}
  if((event.ctrlKey||event.metaKey)&&key==='y'){event.preventDefault();redo();return;}
  if(!zone||!st.ctx.canEdit)return;
  if((event.ctrlKey||event.metaKey)&&key==='d'){event.preventDefault();duplicate();return;}
  if(key==='delete'||key==='backspace'){event.preventDefault();remove();return;}
  const move={arrowleft:[-1,0],arrowright:[1,0],arrowup:[0,-1],arrowdown:[0,1]}[key];
  if(!move)return;
  event.preventDefault();
  remember();
  const step=event.shiftKey?1:STEP;
  if(event.altKey){
   zone.w=round(clamp(zone.w+move[0]*step,MIN,Math.min(MAX_WIDTH,MAX_COLUMNS-zone.x)));
   zone.h=round(clamp(zone.h+move[1]*step,MIN,MAX_ROWS-zone.y));
  }else{
   zone.x=round(clamp(zone.x+move[0]*step,0,MAX_COLUMNS-zone.w));
   zone.y=round(clamp(zone.y+move[1]*step,0,MAX_ROWS-zone.h));
  }
  paint();
  st.root.querySelector('#pe-canvas').focus({preventScroll:true});
 });
 host.addEventListener('click',async event=>{
  const button=event.target.closest('[data-pe]');
  if(!button||button.disabled)return;
  const action=button.dataset.pe;
  if(action==='add')addZone();
  else if(action==='duplicate')duplicate();
  else if(action==='delete')remove();
  else if(action==='snap-grid'&&st.ctx.canEdit){const z=zoneOf(st.selected);if(!z)return;remember();z.w=clamp(snap(z.w),MIN,MAX_COLUMNS);z.h=clamp(snap(z.h),MIN,MAX_ROWS);z.x=clamp(snap(z.x),0,MAX_COLUMNS-z.w);z.y=clamp(snap(z.y),0,MAX_ROWS-z.h);paint();}
  else if(action==='undo')undo();
  else if(action==='redo')redo();
  else if(action==='split-now')split();
  else if(action==='block-add')addBlock();
  else if(action==='block-delete'){remember();st.draft.blocks.splice(Number(button.dataset.index),1);paint();}
  else if(action==='preview')await refreshPreview();
  else if(action==='colors-reset'){
   remember();
   st.draft.style.palette='auto';
   for(const [key] of SCENE_COLORS)st.draft.style[key]='auto';
   paintColors();paintCanvas();
   if(preview?.live)await refreshPreview();
  }
  else if(action==='discard'||action==='load-current'){
   if(!confirm('Descartar as alterações ainda não salvas?'))return;
   const editing=st;
   if(st.conflict){
    try{await st.ctx.reload();}
    catch(error){if(st===editing){notice=error.message;paintCanvas();}return;}
   }
   if(st!==editing)return;
   start(st.ctx);notice='Alterações descartadas.';paint();
  }
  else if(action==='default'){
   if(!confirm('Carregar a planta padrão como rascunho? Revise os vínculos antes de salvar.'))return;
   remember();
   st.draft=clone(st.ctx.defaultPlant);delete st.draft.columns;st.draft.style={...defaultStyle,...st.draft.style};
   st.links=Object.fromEntries(st.draft.zones.filter(zone=>linkable(zone)&&st.links[zone.id]).map(zone=>[zone.id,st.links[zone.id]]));
   st.selected='';notice='Planta padrão carregada. Revise os vínculos antes de salvar.';paint();
  }else if(action==='save'){
   const editing=st,submitted=JSON.stringify(snapshot());
   editing.saving=true;paintCanvas();
   try{
    const links={};
    for(const zone of st.draft.zones)if(linkable(zone))links[zone.id]=st.links[zone.id]||'';
    const result=await editing.ctx.save({plant:editing.draft,links,revision:editing.revision,base:editing.base});
    if(st!==editing)return;
    editing.saving=false;editing.saved=submitted;editing.base=result.base;
    notice='Planta salva.';
    try{await editing.ctx.reload();}
    catch{notice='Planta salva. Atualize os dados para consultar a versão mais recente.';}
   }catch(error){
    if(st!==editing)return;
    editing.saving=false;editing.conflict=error.status===409;
    notice=error.message||'Não foi possível salvar a planta.';
   }
   if(st?.root?.isConnected)paintCanvas();
  }
 });
}
