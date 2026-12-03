import * as T from '/three.js';
import {FONT_STACKS,defaultStyle,isHex} from '/fonts.js';
import {autoModel} from '/office-shapes.js';
export {FONT_STACKS,defaultStyle};

const bayColors={livre:0x769c8b,ocupado:0x4c8fb2,limite:0xd6a352,excesso:0xc86a60,inativo:0x8a9497,unregistered:0x879998};
const scenePalettes={
 system:{
  light:{background:0xe1ece5,base:0x9dacac,floor:0xc0cbc8,alternate:0xc0cbc8},
  dark:{background:0x192b24,base:0x344942,floor:0x526762,alternate:0x526762}
 },
 blue:{
  light:{background:0xe5eefb,base:0x8ca8c4,floor:0xc2d5e9,alternate:0xd5e3f1},
  dark:{background:0x15263a,base:0x30465c,floor:0x465f7a,alternate:0x526e88}
 },
 sand:{
  light:{background:0xf6efe1,base:0xb9ab98,floor:0xd6c3a8,alternate:0xe5d5be},
  dark:{background:0x2a221b,base:0x504436,floor:0x6c5846,alternate:0x756653}
 },
 graphite:{
  light:{background:0x27343c,base:0x46545d,floor:0x607480,alternate:0x687b83},
  dark:{background:0x151e25,base:0x34414b,floor:0x475966,alternate:0x52636f}
 }
};
const paints={tractor:0x518264,combine:0xb6873e,truck:0x3c738f,pump:0x477f82,reel:0x397d8b,trailer:0x79775e,loader:0xb18b49,
 tanker:0x5b7f9a,shelter:0x36845c,applicator:0xe3a724,'vinasse-tank':0x2f925c,car:0x8d6a4f,bike:0xa4524b,generic:0x6d7a82};
const beaconMount={
 tractor:[.23,1.81,-.31],loader:[.28,1.81,-.31],combine:[.34,1.80,.62],truck:[.48,1.84,.94],
 pump:[.37,1.02,.29],reel:[.64,1.61,.24],trailer:[.78,1.31,-.61],
 tanker:[.48,1.84,.94],shelter:[-.40,1.93,.64],applicator:[.52,1.97,.81],
 'vinasse-tank':[0,1.86,-1.13],car:[.40,1.50,-.10],bike:[0,1.34,.06],generic:[.42,1.66,.50]
};
const rubber=0x242e32, steel=0x6a7d84, glass=0x203d4b, frame=0x344542;
const hoverGrace=150;
// V7.21: all views use the same registered geometry. Operational view is almost horizontal.
const cameraPreset=(mode,tv=false)=>mode==='top'?{angle:0,pitch:Math.PI/2-.001}:mode==='isometric'?{angle:-.46,pitch:.91}:{angle:tv?-.055:-.095,pitch:1.10};

function officeRenderer(){
 const canvas=document.createElement('canvas');
 const gl=canvas.getContext('webgl2',{antialias:true,powerPreference:'low-power'});
 const ratio=Math.min(2,devicePixelRatio||1);
 if(gl){
  const renderer=new T.WebGLRenderer({canvas,context:gl});
  renderer.setPixelRatio(ratio);
  return renderer;
 }

 // The same orthographic scene is projected on Canvas when WebGL is unavailable.
 const ctx=canvas.getContext('2d',{alpha:false});
 if(!ctx)throw new Error('Canvas indisponível.');
 let w=0,h=0;
 const point=new T.Vector3(),ab=new T.Vector3(),ac=new T.Vector3();
 const normal=new T.Vector3(),light=new T.Vector3(),modelView=new T.Matrix4();
 function palette(hex,lightness){
  const channel=shift=>Math.min(255,Math.round(((hex>>shift)&255)*lightness));
  return 'rgb('+channel(16)+','+channel(8)+','+channel(0)+')';
 }
 function render(scene,camera){
  if(!w||!h)return;
  ctx.fillStyle='#'+scene.background.getHexString();
  ctx.fillRect(0,0,w,h);
  light.set(-.32,.94,.33).transformDirection(camera.matrixWorldInverse);
  const faces=[];
  const px=w/(camera.right-camera.left),py=h/(camera.top-camera.bottom);
  scene.traverseVisible(part=>{
   if(!part.isMesh)return;
   modelView.multiplyMatrices(camera.matrixWorldInverse,part.matrixWorld);
   const {position}=part.geometry.attributes,idx=part.geometry.index;
   const vertices=Array.from({length:position.count},(_,i)=>{
    point.fromBufferAttribute(position,i).applyMatrix4(modelView);
    return [point.x,point.y,point.z,(point.x-camera.left)*px,(camera.top-point.y)*py];
   });
   if(part.material.map){
    faces.push({a:vertices[0],b:vertices[1],c:vertices[2],image:part.material.map.image,
     layer:part.userData.paintLayer,depth:vertices[0][2]});
    return;
   }
   const hex=part.material.color.getHex();
   const size=idx?.count??vertices.length;
   for(let i=0;i<size;i+=3){
    const a=vertices[idx?idx.getX(i):i],b=vertices[idx?idx.getX(i+1):i+1],c=vertices[idx?idx.getX(i+2):i+2];
    ab.set(b[0]-a[0],b[1]-a[1],b[2]-a[2]);
    ac.set(c[0]-a[0],c[1]-a[1],c[2]-a[2]);
    normal.crossVectors(ab,ac);
    if(normal.z<=0)continue;
    if(Math.max(a[3],b[3],c[3])<0||Math.min(a[3],b[3],c[3])>w||
       Math.max(a[4],b[4],c[4])<0||Math.min(a[4],b[4],c[4])>h)continue;
    const shade=.62+.46*Math.max(0,normal.normalize().dot(light));
    faces.push({a,b,c,layer:part.userData.paintLayer,depth:(a[2]+b[2]+c[2])/3,color:palette(hex,shade)});
   }
  });
  faces.sort((a,b)=>a.layer-b.layer||a.depth-b.depth);
  ctx.lineWidth=.45;
  for(const {a,b,c,color,image} of faces){
   if(image){
    ctx.save();
    ctx.transform((b[3]-a[3])/image.width,(b[4]-a[4])/image.width,
     (c[3]-a[3])/image.height,(c[4]-a[4])/image.height,a[3],a[4]);
    ctx.drawImage(image,0,0);
    ctx.restore();
    continue;
   }
   ctx.beginPath();
   ctx.moveTo(a[3],a[4]);ctx.lineTo(b[3],b[4]);ctx.lineTo(c[3],c[4]);ctx.closePath();
   ctx.fillStyle=ctx.strokeStyle=color;
   ctx.fill();ctx.stroke();
  }
 }
 return {
  domElement:canvas, render, getPixelRatio:()=>ratio,
  setSize(width,height){
   w=width;h=height;
   canvas.width=Math.round(w*ratio);canvas.height=Math.round(h*ratio);
   ctx.setTransform(ratio,0,0,ratio,0,0);
   ctx.imageSmoothingQuality='high';
  }
 };
}

function lettering(text,color,outline,style=defaultStyle){
 const image=document.createElement('canvas');
 image.width=1024;image.height=416;
 const ctx=image.getContext('2d');
 const raw=style.uppercase?text.toLocaleUpperCase('pt-BR'):text;
 const label=raw.replaceAll(' · ',' ');
 const words=label.split(/\s+|(?<=-)/);
 const limit=960, nominal=184;
 const family=FONT_STACKS[style.font]||FONT_STACKS.sans;
 const face=size=>`${style.weight} ${size}px ${family}`;
 ctx.font=face(nominal);
 const measure=line=>ctx.measureText(line).width;
 let lines=[label],span=measure(label);
 if(span>limit){
  for(let split=1;split<words.length;split++){
   const pair=[words.slice(0,split).join(' '),words.slice(split).join(' ')];
   const width=Math.max(...pair.map(measure));
   if(width<span){lines=pair;span=width;}
  }
 }
 const size=Math.min(nominal,nominal*limit/Math.max(1,span));
 ctx.font=face(size);
 ctx.textAlign='center';
 ctx.textBaseline='middle';
 ctx.lineJoin='round';
 ctx.fillStyle=color;
 ctx.strokeStyle=outline;
 ctx.lineWidth=9;
 for(const [i,line] of lines.entries()){
  const y=image.height/2+(i-(lines.length-1)/2)*size*1.04;
  ctx.strokeText(line,image.width/2,y);
  ctx.fillText(line,image.width/2,y);
 }
 return {image,inkWidth:(Math.min(span,limit)+14)/image.width,
  inkHeight:Math.min(1,(lines.length*size*1.04+14)/image.height)};
}

function shortName(label){
 const name=label.replace(/^.+?\s+[-–—]\s+/,'').trim();
 const parts=name.split(/\s+/);
 const first=parts[0].toLocaleLowerCase('pt-BR').replace(/(^|-)\p{L}/gu,letter=>letter.toLocaleUpperCase('pt-BR'));
 return parts.length>1?first+' '+parts.at(-1)[0].toLocaleUpperCase('pt-BR')+'.':first;
}

/* Aceita a planta nova (áreas livres) e o formato antigo (linhas × colunas), que os testes ainda usam. */
export function plantOf(layout){
 if(!Array.isArray(layout))return layout;
 const zones=[],columns=layout[0].length;
 layout.forEach((row,y)=>row.forEach((zone,x)=>{
  const {fixture='floor',...rest}=zone;
  if(fixture==='pcm'){
   if(!y)zones.push({id:'predio-pcm',name:zone.name,x,y:0,w:1,h:layout.length,fixture});
   return;
  }
  zones.push({...rest,id:zone.id||'area-'+x+'-'+y,x,y,w:1,h:1,fixture});
 }));
 const pcm=layout[0].findIndex(zone=>zone.fixture==='pcm');
 const a=pcm<0?Math.ceil(columns/3):pcm,bStart=pcm<0?a:a+1;
 const bEnd=pcm<0?Math.ceil(columns*2/3):bStart+Math.ceil((columns-bStart)/2);
 return {zones,style:{},blocks:[['A',0,a],['B',bStart,bEnd],['C',bEnd,columns]].filter(([,x0,x1])=>x0<x1)
  .map(([id,x0,x1])=>({id,label:'Bloco '+id,x0,x1}))};
}

function batchFixedMeshes(scene){
 const byMaterial=new Map();
 scene.traverseVisible(part=>{
  if(!part.isMesh||part.userData.pick||part.material.map)return;
  const material=part.material;
  if(!byMaterial.has(material))byMaterial.set(material,[]);
  byMaterial.get(material).push(part);
 });
 const batches=[],vertex=new T.Vector3(),normalMatrix=new T.Matrix3();
 for(const [material,parts] of byMaterial){
  if(parts.length<2)continue;
  const vertexCount=parts.reduce((sum,part)=>sum+part.geometry.attributes.position.count,0);
  const indexCount=parts.reduce((sum,part)=>sum+(part.geometry.index?.count??part.geometry.attributes.position.count),0);
  const positions=new Float32Array(vertexCount*3),normals=new Float32Array(vertexCount*3);
  const IndexArray=vertexCount>65535?Uint32Array:Uint16Array;
  const indices=new IndexArray(indexCount);
  let vertexOffset=0,indexOffset=0;
  for(const part of parts){
   const {position,normal}=part.geometry.attributes;
   const index=part.geometry.index;
   normalMatrix.getNormalMatrix(part.matrixWorld);
   for(let i=0;i<position.count;i++){
    const start=(vertexOffset+i)*3;
    vertex.fromBufferAttribute(position,i).applyMatrix4(part.matrixWorld).toArray(positions,start);
    vertex.fromBufferAttribute(normal,i).applyNormalMatrix(normalMatrix).toArray(normals,start);
   }
   for(let i=0;i<(index?.count??position.count);i++)indices[indexOffset++]=vertexOffset+(index?index.getX(i):i);
   vertexOffset+=position.count;
   part.removeFromParent();
  }
  const geometry=new T.BufferGeometry();
  geometry.setAttribute('position',new T.BufferAttribute(positions,3));
  geometry.setAttribute('normal',new T.BufferAttribute(normals,3));
  geometry.setIndex(new T.BufferAttribute(indices,1));
  scene.add(new T.Mesh(geometry,material));
  batches.push(geometry);
 }
 return batches;
}

// V12.1.1: peças clicáveis de um mesmo veículo ou técnico, mescladas por material no espaço do próprio grupo.
// A seleção (userData.pick), a posição do grupo e o desenho continuam iguais; cada veículo deixa de custar uma
// chamada de desenho por peça (≈20) e passa a custar uma por material (≈5). `keep` fica separado: o farol troca de
// material com o avanço e a cabeça identifica o técnico.
function mergePickParts(group,keep){
 const byMaterial=new Map();
 group.traverse(part=>{
  if(!part.isMesh||keep.has(part)||part.material.map||!part.userData.pick)return;
  if(!byMaterial.has(part.material))byMaterial.set(part.material,[]);
  byMaterial.get(part.material).push(part);
 });
 const inverse=new T.Matrix4().copy(group.matrixWorld).invert(),local=new T.Matrix4();
 const normalMatrix=new T.Matrix3(),vertex=new T.Vector3(),merged=[];
 for(const [material,parts] of byMaterial){
  if(parts.length<2)continue;
  const vertexCount=parts.reduce((sum,part)=>sum+part.geometry.attributes.position.count,0);
  const indexCount=parts.reduce((sum,part)=>sum+(part.geometry.index?.count??part.geometry.attributes.position.count),0);
  const positions=new Float32Array(vertexCount*3),normals=new Float32Array(vertexCount*3);
  const indices=new (vertexCount>65535?Uint32Array:Uint16Array)(indexCount);
  let vertexOffset=0,indexOffset=0;
  for(const part of parts){
   const {position,normal}=part.geometry.attributes,index=part.geometry.index;
   local.multiplyMatrices(inverse,part.matrixWorld);
   normalMatrix.getNormalMatrix(local);
   for(let i=0;i<position.count;i++){
    const start=(vertexOffset+i)*3;
    vertex.fromBufferAttribute(position,i).applyMatrix4(local).toArray(positions,start);
    vertex.fromBufferAttribute(normal,i).applyNormalMatrix(normalMatrix).toArray(normals,start);
   }
   for(let i=0;i<(index?.count??position.count);i++)indices[indexOffset++]=vertexOffset+(index?index.getX(i):i);
   vertexOffset+=position.count;
  }
  const geometry=new T.BufferGeometry();
  geometry.setAttribute('position',new T.BufferAttribute(positions,3));
  geometry.setAttribute('normal',new T.BufferAttribute(normals,3));
  geometry.setIndex(new T.BufferAttribute(indices,1));
  // A malha fica no centro das suas peças: a posição projetada continua sobre o veículo (alvo de clique e de testes).
  geometry.computeBoundingBox();
  const center=geometry.boundingBox.getCenter(new T.Vector3());
  geometry.translate(-center.x,-center.y,-center.z);
  const mesh=new T.Mesh(geometry,material);
  mesh.position.copy(center);
  mesh.userData={...parts[0].userData};
  for(const part of parts)part.removeFromParent();
  group.add(mesh);
  merged.push({mesh,replaced:parts});
 }
 return merged;
}

export function makeOffice(el,boxes,layout,select,theme,savedView,onUnavailable,
 {tour=false,clock=()=>performance.now(),animate=true,palette='system',style:styleOption={},status={},architecture=true,canTour=()=>true}={}){
 const plant=plantOf(layout);
 const style={...defaultStyle,...plant.style,...styleOption};
 el.classList.add('digital-office');
 const toneHex={done:'#1f9d6b',progress:'#e0912b',start:'#3b82c4',critical:'#d64545',free:'#8aa39a',...status};
 const dark=theme==='dark';
 // Cores gerais da planta: a paleta e cada cor podem ser trocadas no editor; "auto" segue Layout e aparência.
 const paletteKey=style.palette&&style.palette!=='auto'?style.palette:palette;
 const colors={...(scenePalettes[paletteKey]||scenePalettes.system)[dark?'dark':'light']};
 const custom=key=>isHex(style[key])?new T.Color(style[key]).getHex():null;
 colors.background=custom('background')??colors.background;
 colors.base=custom('base')??colors.base;
 if(custom('floor')!==null){
  colors.floor=custom('floor');
  colors.alternate=paletteKey==='system'?colors.floor:new T.Color(colors.floor).offsetHSL(0,0,.035).getHex();
 }
 const darkFloor=dark||paletteKey==='graphite';
 const scene=new T.Scene();
 scene.background=new T.Color(colors.background);
 const camera=new T.OrthographicCamera(-1,1,1,-1,.1,300);
 const renderer=officeRenderer();
 const webgl=renderer.isWebGLRenderer===true;
 const anisotropy=renderer.capabilities?.getMaxAnisotropy()||1;
 const reduced=matchMedia('(prefers-reduced-motion: reduce)');
 const canvas=renderer.domElement;
 canvas.setAttribute('aria-hidden','true');
 const signs=document.createElement('div');
 signs.className='office-3d-signs';
 const svgNamespace='http://www.w3.org/2000/svg';
 const leaders=document.createElementNS(svgNamespace,'svg');
 leaders.classList.add('office-plate-leaders');
 leaders.setAttribute('aria-hidden','true');
 signs.append(leaders);
 el.append(canvas,signs);
 const scroller=el.closest('.office-scene-scroll')||el;
 const shell=el.closest('#shell, .tv-mode')||document.body;
 const blockControls=document.createElement('div');
 blockControls.className='office-block-controls no-print';
 blockControls.setAttribute('role','group');
 blockControls.setAttribute('aria-label','Vistas da planta');
 // Uma única faixa de controles: as vistas entram na barra de câmera da página, quando ela existe.
 const cameraBar=scroller.parentElement?.querySelector(':scope>#office-camera-controls');
 if(cameraBar){blockControls.classList.add('in-camera-bar');cameraBar.append(blockControls);}else scroller.before(blockControls);
 const live=document.createElement('div');
 live.className='sr-only office-map-status';
 live.setAttribute('role','status');
 live.setAttribute('aria-live','polite');
 live.setAttribute('aria-atomic','true');
 const tvTitle=document.createElement('div');
 tvTitle.className='office-tv-view';
 tvTitle.setAttribute('aria-hidden','true');
 signs.append(tvTitle,live);
 scene.add(new T.HemisphereLight(0xf8fffd,0x799488,2.5));
 const lamp=new T.DirectionalLight(0xfff2db,2.4);
 lamp.position.set(-13,22,13);
 scene.add(lamp);

 const materials=new Map(),geometry=new Map(),floorMaterials=new Map(),targets=[],fleetTargets=[],floorLabels=[];
 const floorIcons=new Map();
 let shadowTexture=null,shadowMaterial=null;
 let disposed=false;
 const spots=new Map(),markers=[],staff=[],byNode=new WeakMap(),byPick=new Map(),pickGroups=[];
 const beaconGeometry=new T.CylinderGeometry(.10,.12,.13,12);
 const beaconAmber=new T.MeshStandardMaterial({color:0xe9a43b,emissive:0xac5608,emissiveIntensity:.37});
 const beaconRed=new T.MeshStandardMaterial({color:0xd52e29,emissive:0x9d1414,emissiveIntensity:.57});
 function mesh(key,setup,color){
  if(!geometry.has(key))geometry.set(key,setup());
  if(!materials.has(color))materials.set(color,new T.MeshStandardMaterial({color,roughness:.8}));
  return new T.Mesh(geometry.get(key),materials.get(color));
 }
 function block(parent,w,h,d,c,x=0,y=0,z=0){
  const part=mesh('b|'+[w,h,d],()=>new T.BoxGeometry(w,h,d),c);
  part.userData.paintLayer=3;
  part.position.set(x,y,z);
  parent.add(part);
  return part;
 }
 function cylinder(parent,r,length,c,x,y,z,axis='y'){
  const part=mesh('c|'+[r,length],()=>new T.CylinderGeometry(r,r,length,14),c);
  part.userData.paintLayer=3;
  part.position.set(x,y,z);
  if(axis==='x')part.rotation.z=Math.PI/2;
  if(axis==='z')part.rotation.x=Math.PI/2;
  parent.add(part);
 }
 function wheels(parent,axles){
  for(const [z,r,x] of axles)for(const side of [-1,1]){
   cylinder(parent,r,.28,rubber,x*side,r,z,'x');
   cylinder(parent,r*.49,.045,steel,(x+.15)*side,r,z,'x');
  }
 }
 function cab(parent,width,height,z,paint){
  block(parent,width,height,.79,glass,0,1.19+height*.17,z);
  block(parent,width+.12,.11,.87,paint,0,1.22+height*.67,z);
  block(parent,width,.34,.81,paint,0,.84,z);
  for(const x of [-width*.47,width*.47])block(parent,.062,height,.062,steel,x,1.19+height*.17,z+.38);
 }
 function tag(row,anchor,ground,running,section){
  const {fleet,box}=row;
  const node=document.createElement('button');
  node.type='button';
  node.className='office-fleet-plate digital-fleet-plate outside';
  node.dataset.officeBox=box;
  node.classList.toggle('is-suggested',Boolean(row.positionSuggested));
  const identifier=document.createElement('strong');
  identifier.textContent=fleet;
  identifier.title='Frota '+fleet;
  if(row.impediment){
   node.classList.toggle('has-partial-impediment',Boolean(row.impedimentPartial));
   const alert=document.createElement('span');alert.className='imp-alert'+(row.impedimentPartial?' imp-partial':'');
   alert.textContent='!';alert.title='Impedimento ativo: '+row.impediment;alert.setAttribute('aria-hidden','true');
   identifier.append(' ',alert);node.classList.add('has-impediment');
  }

  const progress=document.createElement('span');
  progress.className='office-fleet-percent';
  progress.hidden=!style.percent;
  progress.id='office-fleet-percent-'+markers.length;
  if(!row.routine){progress.dataset.fleetProgress=fleet;progress.dataset.progressPlate='';}
  progress.textContent=row.routine?Number(row.routine.pct||0).toLocaleString('pt-BR')+'%':'—';
  const techCount=document.createElement('span');
  const count=row.technicians?.length??0;
  techCount.className='office-tech-count';
  techCount.id='office-tech-count-'+markers.length;
  techCount.title=count===1?'1 técnico atribuído':count+' técnicos atribuídos';
  const names=document.createElement('span');
  names.className='office-plate-technicians';
  names.textContent=(row.technicians||[]).map(shortName).join(' · ');
  names.title=(row.technicians||[]).join(' · ');
  names.hidden=!count; // identificação única, abaixo da frota
  const tally=document.createElement('span');
  tally.className='digital-activity-tally';
  if(Number.isInteger(row.activityTotal)&&row.activityTotal>0){
   tally.textContent=`${row.activityDone}/${row.activityTotal}`;
   tally.title='Atividades concluídas / total da frota';
  }else tally.hidden=true;
  const meter=document.createElement('span');meter.className='digital-physical-track';
  const bar=document.createElement('i');meter.append(bar);meter.hidden=!style.percent;
  meter.setAttribute('aria-hidden','true');
  node.append(identifier,progress,techCount,tally,meter,names);
  {const type=row.routine?.type||'Reforma';const modality=document.createElement('small');modality.className='office-plate-modality routine-tag '+type.toLowerCase();modality.textContent=type.toUpperCase();node.insertBefore(modality,techCount);node.dataset.maintenanceType=type;if(row.routine)bar.style.width=Math.max(0,Math.min(100,row.routine.pct||0))+'%';}
  
  node.title='Selecionar frota '+fleet+' no box '+box+' · '+(row.routine?.type||'Reforma')+(row.positionSuggested?' · Posição sugerida (entrada a confirmar)':'')+(row.impediment?' · Impedimento ativo: '+row.impediment:'');
  node.setAttribute('aria-label',node.title+(count?' · Técnicos: '+names.title:''));
  node.setAttribute('aria-describedby',progress.id+' '+techCount.id);
  node.addEventListener('click',event=>select(box,fleet,event.detail===2));
  signs.append(node);
  node.hidden=!style.plates;
  const leader=document.createElementNS(svgNamespace,'line');
  leader.setAttribute('visibility','hidden');
  leaders.append(leader);
  const plate={node,anchor,ground,leader,box,fleet,section,pick:[box,fleet],techCount,count,bar,routine:Boolean(row.routine),stopped:Boolean(row.impediment&&!row.impedimentPartial)};
  markExecution(plate,Boolean(running));
  markers.push(plate);
  byNode.set(node,plate);
  byPick.set(plate.pick,plate);
  return plate;
 }
 function markExecution(plate,running){
  const missing=running&&!plate.stopped&&plate.count===0;
  const text=missing?'sem técnico':String(plate.count);
  plate.techCount.hidden=!missing;
  if(plate.techCount.textContent!==text)plate.techCount.textContent=text;
  plate.node.classList.toggle('without-tech',missing);
 }
 function paintName(parent,text,y,z,{roof=false,height=2.08,width=5.32,scale=1}={}){
  const key=JSON.stringify([text,roof]);
  if(!floorMaterials.has(key)){
   const lightInk=roof||darkFloor;
   const ink=style.color!=='auto'?style.color:lightInk?'#f5fff8':'#15322c';
   const edge=style.outline!=='auto'?style.outline:lightInk?'#263f36':'#dbe7df';
   const {image,inkWidth,inkHeight}=lettering(text,ink,edge,style);
   const texture=new T.CanvasTexture(image);
   texture.colorSpace=T.SRGBColorSpace;
   texture.generateMipmaps=true;
   texture.minFilter=T.LinearMipmapLinearFilter;
   texture.magFilter=T.LinearFilter;
   texture.anisotropy=anisotropy;
   floorMaterials.set(key,{material:new T.MeshBasicMaterial({map:texture,transparent:true,depthWrite:false}),inkWidth,inkHeight});
  }
  const panel='floor-name-'+[width,height];
  if(!geometry.has(panel))geometry.set(panel,new T.PlaneGeometry(width,height));
  const {material,inkWidth,inkHeight}=floorMaterials.get(key);
  const painted=new T.Mesh(geometry.get(panel),material);
  painted.rotation.x=-Math.PI/2;
  painted.position.set(0,y,z);
  painted.userData.paintLayer=roof?3.5:2.5;
  const base=scale*style.scale;
  painted.scale.set(base,base,1);
  floorLabels.push({mesh:painted,width:width*inkWidth,height:height*inkHeight,roof,base});
  parent.add(painted);
  return painted;
 }
 function floorIcon(group,url,ramp,zoneDepth=6.6){
  if(!url)return null;
  if(!floorIcons.has(url)){
   const image=document.createElement('canvas');
   image.width=image.height=256;
   const texture=new T.CanvasTexture(image);
   texture.colorSpace=T.SRGBColorSpace;
   texture.anisotropy=anisotropy;
   const material=new T.MeshBasicMaterial({map:texture,transparent:true,depthWrite:false});
   floorIcons.set(url,{image,texture,material,requested:false});
  }
  if(!geometry.has('floor-icon'))geometry.set('floor-icon',new T.PlaneGeometry(1.55,1.55));
  const entry=floorIcons.get(url);
  const part=new T.Mesh(geometry.get('floor-icon'),entry.material);
  part.position.set(ramp?1.83:0,.103,-.52*zoneDepth/6.6);
  part.rotation.x=-Math.PI/2;
  part.userData.paintLayer=2.55;
  part.visible=false;
  group.add(part);
  return {part,entry,url};
 }
 function showFloorIcon(icon,visible){
  if(!icon||icon.part.visible===visible)return;
  icon.part.visible=visible;
  sceneDirty=true;
  if(!visible||icon.entry.requested)return;
  const {entry,url}=icon;
  entry.requested=true;
  const asset=new Image();
  asset.onload=()=>{
   if(disposed)return;
   const scale=256/Math.max(asset.naturalWidth,asset.naturalHeight);
   const width=asset.naturalWidth*scale,height=asset.naturalHeight*scale;
   entry.image.getContext('2d').drawImage(asset,(256-width)/2,(256-height)/2,width,height);
   entry.texture.needsUpdate=true;
   sceneDirty=true;
   schedule();
  };
  asset.src=url;
 }
 function pickFleet(part,plate){
  if(!part.isMesh)return;
  part.userData.paintLayer=4;
  part.userData.pick=plate.pick;
  targets.push(part);
  fleetTargets.push(part);
 }
 function technician(group,label,x,z,scale,side,plate){
  const person=new T.Group();
  person.position.set(x,.10,z);
  person.scale.setScalar(scale);
  person.rotation.y=side*.44;
  const uniform=0x294e61, vest=0xe19b34, skin=0xc18e68;
  for(const leg of [-1,1]){
   block(person,.16,.10,.26,rubber,leg*.11,.055,leg*.08);
   block(person,.16,.49,.17,uniform,leg*.11,.31,leg*.055).rotation.x=leg*.13;
   block(person,.12,.40,.14,uniform,leg*.28,.82,-leg*.05).rotation.x=leg*.18;
   block(person,.12,.12,.13,skin,leg*.28,.59,-leg*.09);
  }
  block(person,.42,.51,.27,uniform,0,.83);
  block(person,.43,.30,.29,vest,0,.88);
  block(person,.44,.055,.30,0xffe5aa,0,.82);
  const head=mesh('technician-head',()=>new T.SphereGeometry(.145,12,8),skin);
  head.position.set(0,1.18,0);
  person.add(head);
  cylinder(person,.174,.052,0xffd25c,0,1.282,0);
  cylinder(person,.146,.114,0xffcd44,0,1.345,0);
  person.traverse(part=>pickFleet(part,plate));
  pickGroups.push({group:person,keep:new Set([head])});
  group.add(person);
  const node=document.createElement('span');
  node.className='office-tech-name outside';
  node.textContent=shortName(label);
  node.title=label;
  node.dataset.fleet=plate.fleet;
  node.addEventListener('click',event=>select(...plate.pick,event.detail===2));
  signs.append(node);
  const anchor=new T.Vector3(0,1.43,0);
  staff.push({node,anchor:()=>person.localToWorld(anchor),side,plate});
  byNode.set(node,plate);
 }
 function shelter(parent,color){
  const canopy=0xb7c7c7;
  block(parent,1.58,.17,2.58,color,0,.48);
  block(parent,1.34,1.40,.70,color,0,1.22,.91);
  block(parent,.58,1.14,.058,0x20503c,.18,1.14,1.28);
  block(parent,.27,.07,.07,steel,.37,1.10,1.32);
  for(const x of [-.68,.68])for(const z of [-1.13,.50])block(parent,.07,1.37,.07,color,x,1.18,z);
  for(const z of [-1.13,.50])block(parent,.065,.94,.065,color,-1.08,.57,z);
  block(parent,1.59,.090,2.60,canopy,0,1.93);
  block(parent,.58,.075,1.74,canopy,-1.02,1.79,-.33).rotation.z=.24;
  for(const y of [.78,1.01])block(parent,.065,.060,1.58,color,-.68,y,-.31);
  for(const y of [.16,.30,.44])block(parent,.51,.063,.15,steel,-.96,y,.54-y*.52);
  block(parent,.097,.10,.65,color,0,.40,-1.49);
  for(const z of [-.32,.24])for(const side of [-1,1])cylinder(parent,.22,.23,rubber,side*.56,.22,z,'x');
 }
 function applicator(parent,color){
  const rail=0xffc745;
  block(parent,1.64,.14,2.82,color,0,.59);
  block(parent,1.43,.55,1.64,0x54645b,0,.96,-.20);
  block(parent,1.51,.09,1.72,color,0,1.30,-.20);
  for(const x of [-.68,.68]){
   for(const z of [-1.02,-.22,.62])block(parent,.048,.54,.048,rail,x,1.60,z);
   for(const y of [1.58,1.86])block(parent,.052,.052,1.65,rail,x,y,-.20);
   block(parent,.12,.12,2.64,color,x*1.6,.85,.12);
   block(parent,.045,.64,.045,rail,x*1.38,.39,1.15);
  }
  for(const z of [-1.02,.62])block(parent,1.40,.052,.052,rail,0,1.86,z);
  cylinder(parent,.23,.66,steel,0,.93,1.01,'x');
  block(parent,.18,.12,.68,color,0,.46,-1.56);
  for(const [index,x] of [-.63,-.40,.40,.63].entries()){
   const hose=mesh('applicator-hose-'+index,()=>new T.TubeGeometry(new T.CatmullRomCurve3([
    new T.Vector3(x,.80,1.18),new T.Vector3(x,1.27,.93),new T.Vector3(x,1.32,.54),
    new T.Vector3(x*1.39,.97,.25),new T.Vector3(x*1.48,.84,-.67)
   ]),12,.062,6),0xa0673a);
   parent.add(hose);
  }
  wheels(parent,[[.66,.30,.76],[.06,.30,.76],[-.54,.30,.76]]);
 }
 function vinasseTank(parent,color){
  const tank=0xb39b64;
  block(parent,1.50,.17,2.91,color,0,.57);
  cylinder(parent,.61,2.79,tank,0,1.25,-.13,'z');
  for(const z of [-1.53,1.27]){
   const cap=mesh('vinasse-tank-cap',()=>new T.SphereGeometry(.608,16,8),tank);
   cap.scale.z=.30;
   cap.position.set(0,1.25,z);
   parent.add(cap);
  }
  for(const z of [-1,-.28,.48])cylinder(parent,.619,.051,0x8a774e,0,1.25,z,'z');
  cylinder(parent,.163,.098,0x826d44,0,1.87,-.59);
  for(const x of [-.56,.56]){
   block(parent,.098,.51,.097,color,x,.25,-.93);
   block(parent,.26,.052,.24,color,x,.028,-.93);
  }
  for(const y of [.73,1,1.27,1.54])block(parent,.28,.052,.052,steel,-.62,y,-1.43);
  for(const x of [-.76,-.50])block(parent,.045,1,.043,steel,x,1.12,-1.43);
  wheels(parent,[[.61,.31,.70],[1.13,.31,.70]]);
 }
 function machine(row,running,section){
  const model=new T.Group();
  // Sem formato escolhido em Administração → Cadastros → Ícones e formatos 3D, vale o do nome do equipamento e da classe.
  const automatic=autoModel(row.equipment,row.class);
  const kind=Object.hasOwn(paints,row.sceneModel)?row.sceneModel:automatic;
  // Formato 3D próprio: base do catálogo com cor e proporções escolhidas em Administração.
  const color=/^#[0-9a-f]{6}$/i.test(row.sceneColor||'')?parseInt(row.sceneColor.slice(1),16):paints[kind];
  if(!['bike','shelter','applicator','vinasse-tank'].includes(kind))block(model,1.48,.26,['truck','combine','trailer','tanker'].includes(kind)?2.84:2.15,frame,0,.43);
  if(kind==='shelter')shelter(model,color);
  else if(kind==='applicator')applicator(model,color);
  else if(kind==='vinasse-tank')vinasseTank(model,color);
  else if(kind==='pump'){
   block(model,1.22,.46,.91,color,0,.70,.30);
   cylinder(model,.47,.78,color,0,.68,-.51,'x');
   cylinder(model,.18,.66,steel,.54,.96,-.51);
   cylinder(model,.16,.25,steel,.54,1.29,-.55,'z');
   for(const x of [-.67,.67])block(model,.10,.21,2.15,steel,x,.18);
  }else if(kind==='reel'){
   wheels(model,[[.42,.37,.78]]);
   cylinder(model,.51,1.08,frame,0,.93,.24,'x');
   for(const x of [-.63,.63]){
    cylinder(model,.64,.12,color,x,.93,.24,'x');
    cylinder(model,.17,.19,steel,x,.93,.24,'x');
   }
   block(model,.12,.12,1,steel,0,.38,-1.14);
  }else if(kind==='trailer'||kind==='truck'){
   const truck=kind==='truck';
   if(truck)cab(model,1.48,.68,.94,color);
   const length=truck?1.70:2.48, z=truck?-.50:0;
   block(model,1.59,.17,length,steel,0,.70,z);
   for(const x of [-.78,.78])block(model,.105,.49,length,color,x,.99,z);
   block(model,1.54,.47,.10,color,0,.97,z-length*.49);
   block(model,1.54,.31,.10,color,0,.90,z+length*.49);
   for(const side of [-1,1]){
    for(let i=1;i<6;i++)block(model,.055,.48,.055,steel,side*.84,1.01,z-length/2+i*length/6);
    block(model,.075,.08,length,steel,side*.81,1.25,z);
    block(model,.13,.12,.08,0xb52c29,side*.66,.68,z-length*.51);
   }
   if(!truck){for(const side of [-1,1])block(model,.09,.10,.76,frame,side*.21,.41,z+length*.5+.30).rotation.y=-side*.35;}

   wheels(model,truck?[[1.09,.32,.74],[-.86,.34,.74],[-.20,.34,.74]]:
    [[-.85,.30,.77],[-.18,.30,.77],[.51,.30,.77]]);
  }else if(kind==='tanker'){
   cab(model,1.48,.68,.94,color);
   cylinder(model,.60,2.0,steel,0,1.16,-.55,'z');
   for(const z of [-1.15,-.55,.05])cylinder(model,.62,.09,color,0,1.16,z,'z');
   cylinder(model,.15,.10,frame,0,1.78,-.55);
   block(model,.10,.10,.46,frame,.66,.70,-1.45);
   wheels(model,[[1.09,.32,.74],[-.86,.34,.74],[-.20,.34,.74]]);
  }else if(kind==='car'){
   block(model,1.32,.34,2.0,color,0,.80,0);
   block(model,1.18,.36,1.05,glass,0,1.14,-.12);
   block(model,1.24,.07,1.10,color,0,1.35,-.12);
   block(model,1.20,.08,.50,color,0,.99,.78);
   wheels(model,[[.68,.32,.70],[-.68,.32,.70]]);
  }else if(kind==='bike'){
   for(const z of [-.78,.78]){
    cylinder(model,.42,.13,rubber,0,.42,z,'x');
    cylinder(model,.20,.15,steel,0,.42,z,'x');
   }
   block(model,.16,.18,1.10,color,0,.72,-.05);
   block(model,.34,.30,.50,color,0,.96,.18);
   block(model,.30,.10,.62,rubber,0,.95,-.40);
   block(model,.32,.34,.44,steel,0,.55,.04);
   block(model,.08,.62,.08,steel,0,.80,.70).rotation.x=-.3;
   block(model,.72,.06,.06,steel,0,1.22,.66);
   block(model,.10,.12,.40,steel,.12,.50,-.62);
  }else if(kind==='generic'){
   block(model,1.20,.80,1.50,color,0,.99,0);
   block(model,1.24,.10,1.54,steel,0,1.44,0);
   block(model,.70,.28,.70,frame,0,1.63,-.10);
   wheels(model,[[.65,.24,.72],[-.65,.24,.72]]);
  }else if(kind==='combine'){
   block(model,1.48,.67,1.89,color,0,1,-.42);
   cab(model,1.13,.63,.62,color);
   block(model,2.50,.24,.59,color,0,.44,1.59);
   cylinder(model,.14,2.26,frame,0,.57,1.71,'x');
   block(model,.14,.16,1.5,steel,.70,1.44,-.26).rotation.x=-.26;
   block(model,.13,.12,1.11,color,1.11,1.79,-.73).rotation.y=-.67;
   wheels(model,[[.55,.46,.8],[-.81,.41,.8]]);
  }else{
   const loader=kind==='loader';
   block(model,1.02,.50,1.05,color,0,.91,.50);
   cab(model,loader?.94:.84,.67,-.31,color);
   wheels(model,[[.68,loader?.44:.33,.72],[-.70,.48,.75]]);
   if(loader){
    for(const x of [-.63,.63])block(model,.14,.13,1.39,color,x,.85,.88).rotation.x=.26;
    block(model,1.49,.16,.56,steel,0,.39,1.57);
    block(model,1.49,.30,.12,steel,0,.53,1.39);
   }else block(model,.10,.42,.10,frame,.40,1.24,.60);
  }
  if(!style.machines){
   model.clear();
   cylinder(model,.78,.34,color,0,.17,0);
   cylinder(model,.46,.12,steel,0,.4,0);
  }
  const label=new T.Vector3(0,style.machines?2.13:1.1,0);
  const ground=new T.Vector3();
  const plate=tag(row,()=>model.localToWorld(label),()=>model.localToWorld(ground),running,section);
  const beacon=new T.Mesh(beaconGeometry,beaconAmber);
  beacon.position.set(...(style.machines?beaconMount[kind]:[0,.66,0]));
  model.add(beacon);
  if(style.shadows){
   if(!shadowMaterial){
    const canvas=document.createElement('canvas');
    canvas.width=canvas.height=128;
    const ctx=canvas.getContext('2d');
    const gradient=ctx.createRadialGradient(64,64,6,64,64,62);
    gradient.addColorStop(0,'rgba(10,28,24,.46)');
    gradient.addColorStop(.6,'rgba(10,28,24,.22)');
    gradient.addColorStop(1,'rgba(10,28,24,0)');
    ctx.fillStyle=gradient;ctx.fillRect(0,0,128,128);
    shadowTexture=new T.CanvasTexture(canvas);
    shadowMaterial=new T.MeshBasicMaterial({map:shadowTexture,transparent:true,depthWrite:false});
    geometry.set('shadow',new T.PlaneGeometry(4.2,5.2));
   }
   const blob=new T.Mesh(geometry.get('shadow'),shadowMaterial);
   blob.rotation.x=-Math.PI/2;
   blob.position.set(0,.012,-.1);
   blob.userData.paintLayer=2.7;
   model.add(blob);
  }
  if(Array.isArray(row.sceneScale)&&row.sceneScale.length===3&&row.sceneScale.every(v=>v>=.5&&v<=2.5))model.scale.set(row.sceneScale[1],row.sceneScale[2],row.sceneScale[0]);
  plate.beacon=beacon;
  plate.node.dataset.model=kind;
  model.traverse(part=>pickFleet(part,plate));
  pickGroups.push({group:model,keep:new Set([beacon])});
  return {model,plate};
 }

 const zones=plant.zones||[];
 const columns=Math.max(1,Math.ceil(Math.max(1,...zones.map(zone=>zone.x+zone.w))));
 const rows=Math.max(1,Math.ceil(Math.max(1,...zones.map(zone=>zone.y+zone.h))));
 const stepX=5.8, stepZ=6.6, width=columns*stepX+.9, depth=rows*stepZ+.8;
 const apron=1.4;
 const sections=(plant.blocks||[]).map(block=>({id:block.id,label:block.label,start:block.x0,
  end:Math.min(columns,block.x1),count:0})).filter(block=>block.end>block.start);
 const sectionById=new Map(sections.map(section=>[section.id,section]));
 const sectionAt=column=>sections.find(section=>column>=section.start&&column<section.end);
 const concrete=colors.floor;
 const metal=custom('structure')??(darkFloor?0x5f7e80:0x778d92);
 const shade=(hex,toward,amount)=>new T.Color(hex).lerp(new T.Color(toward),amount).getHex();
 const toneColors=Object.fromEntries(['done','progress','start','critical','free'].filter(tone=>/^#[0-9a-f]{6}$/i.test(toneHex[tone])).map(tone=>[tone,new T.Color(toneHex[tone]).getHex()]));
 block(scene,width,.32,depth+apron,colors.base,0,-.22,apron/2).userData.paintLayer=0;
 const rear=-depth/2+.32, front=depth/2-.30;
 if(architecture){
  const walls=shade(concrete,metal,.45);
  const footing=shade(colors.base,0x000000,.17);
  const glazing=darkFloor?0x365856:0x69898d;
  const cladding=shade(metal,0xffffff,.37);
  // Fechamento no fundo e laterais baixas. A frente aberta mantém os boxes legíveis.
  block(scene,width-.46,1.33,.19,walls,0,.67,rear);
  block(scene,width-.43,.19,.24,footing,0,.13,rear+.04);
  block(scene,width-.42,.12,.24,cladding,0,1.38,rear);
  for(const side of [-1,1]){
   const x=side*(width/2-.23);
   block(scene,.21,.62,depth-.66,walls,x,.32,0);
   block(scene,.25,.10,depth-.66,cladding,x,.69,0);
  }
  for(let i=0;i<=columns;i++){
   const x=(i-columns/2)*stepX;
   block(scene,.22,3.52,.24,metal,x,1.82,rear);
   block(scene,.46,.29,.49,footing,x,.16,rear);
   if(i<columns&&i%2===0){
    const center=x+stepX/2;
    block(scene,stepX*.64,.48,.07,metal,center,1.07,rear+.11);
    block(scene,stepX*.59,.33,.08,glazing,center,1.07,rear+.15);
    for(const bar of [-1,0,1])block(scene,.057,.35,.095,cladding,center+bar*stepX*.14,1.07,rear+.17);
   }
  }
  const overhang=Math.min(1.25,depth/4);
  block(scene,width-.33,.13,overhang,cladding,0,3.59,rear+overhang*.28).rotation.x=-.11;
  block(scene,width-.27,.14,.16,metal,0,3.48,rear+overhang*.76);
  const portals=new Set([0,columns,...sections.map(section=>section.start)]);
  for(const i of portals){
   const x=(i-columns/2)*stepX;
   block(scene,.24,2.68,.24,metal,x,1.39,front);
   block(scene,.49,.29,.49,footing,x,.16,front);
   const mid=(rear+front)/2, peak=4.25;
   for(const [near,low] of [[rear,3.55],[front,2.68]]){
    const run=mid-near, rise=peak-low;
    block(scene,.13,.15,Math.hypot(run,rise),metal,x,(peak+low)/2,(near+mid)/2).rotation.x=-Math.atan(rise/run);
   }
  }
 }else{
  for(let i=0;i<=columns;i++){
   const x=(i-columns/2)*stepX;
   block(scene,.14,3.76,.14,metal,x,1.83,rear);
   if(i%2===0)block(scene,.14,2.82,.14,metal,x,1.36,front);
  }
  block(scene,width-.6,.15,.14,metal,0,3.63,rear);
 }
 for(const section of sections){
  section.x=(section.start+section.end-columns)*stepX/2;
  section.width=(section.end-section.start)*stepX;
  const z=(depth+apron)/2;
  block(scene,section.width-.23,.12,apron,concrete,section.x,0,z).userData.paintLayer=2;
  paintName(scene,section.label,.067,z,{height:1.19,width:5.7}).position.x=section.x;
 }

 const mapping=new Map(boxes.flatMap(box=>box.positionIds.map(id=>[id,box])));
 function fixtures(group,type){
  if(type==='ramp'){
   for(const side of [-1,1]){
    block(group,.52,.18,3.75,0x7f9398,side*.78,.17,-.70);
    block(group,.52,.06,3.52,0xaab8b8,side*.78,.28,-.70);
    block(group,.52,.12,.83,0x7f9398,side*.78,.15,1.53).rotation.x=.23;
   }
   return;
  }
  if(type==='blocked'){
   for(const x of [-1.35,0,1.35])block(group,.18,.04,4.2,0xc28b58,x,.132).rotation.y=.52;
   return;
  }
  if(type==='bench'||type==='painting'){
   const color=type==='painting'?0xc28d5b:0xbba889;
   block(group,2.60,.18,.76,color,0,.89,-2.13);
   for(const x of [-1.05,1.05])block(group,.12,.72,.58,metal,x,.45,-2.13);
   block(group,.65,.19,.48,0x688e95,.47,1.06,-2.12);
   cylinder(group,.13,.72,0xab6455,-1.48,.44,-2.07);
   return;
  }
  if(type==='tires'){
   for(const [x,levels] of [[-1.62,3],[-.58,2]])for(let i=0;i<levels;i++){
    const y=.23+i*.24;
    cylinder(group,.40,.22,rubber,x,y,-2.09);
    cylinder(group,.18,.23,steel,x,y,-2.09);
   }
  }
 }
 for(const zone of zones){
  const x=(zone.x+zone.w/2-columns/2)*stepX, z=(zone.y+zone.h/2-rows/2)*stepZ;
  const cw=zone.w*stepX-.17, cd=zone.h*stepZ-.21;
  const shelterIcon='/office-icons/42_area_vivencia.webp';
  const showShelter=style.machines&&zone.icon==='42_area_vivencia';
  if(zone.fixture==='pcm'&&!showShelter){
   const bw=zone.w*stepX-.4, bd=zone.h*stepZ-.35;
   const wall=custom('building')??0x376477;
   block(scene,bw,2.48,bd,wall,x,1.18,z);
   block(scene,bw+.1,.21,bd+.1,custom('building')!==null?shade(wall,0xffffff,.24):0x548295,x,2.52,z);
   block(scene,Math.min(1.16,bw*.5),1.65,.10,custom('building')!==null?shade(wall,0x000000,.4):0x254751,x,1.00,z+bd/2+.035);
   if(architecture){
    const glass=shade(wall,0xadcabd,.4);
    const trim=shade(wall,0xffffff,.42);
    for(const side of [-1,1]){
     const wx=x+side*bw*.32;
     block(scene,bw*.23,.64,.085,trim,wx,1.45,z+bd/2+.05);
     block(scene,bw*.205,.51,.101,glass,wx,1.45,z+bd/2+.06);
     block(scene,.055,.53,.11,trim,wx,1.45,z+bd/2+.07);
    }
    block(scene,Math.min(1.5,bw*.47),.12,.59,trim,x,1.88,z+bd/2+.19);
   }
   paintName(scene,zone.name,2.635,z-Math.min(1.35,bd/4),{roof:true,scale:Math.min(1,bw/5.32+.2)}).position.x=x;
   continue;
  }
  const box=mapping.get(zone.id);
  const section=sectionAt(zone.x+zone.w/2);
  const group=new T.Group();
  scene.add(group);
  group.position.set(x,0,z);
  const color=box?(box.tone&&toneColors[box.tone]!==undefined?toneColors[box.tone]:bayColors[box.state]):
   zone.fixture==='blocked'?(custom('blocked')!==null?shade(custom('blocked'),0x000000,.2):0xae6f4e):metal;
  const floorColor=(Math.floor(zone.x*2)+Math.floor(zone.y*2))%2===0?concrete:colors.alternate;
  // A laje recebe uma parte da cor da situação: o mapa mostra o avanço de cada box sem precisar ler as placas.
  const tint=zone.color&&/^#[0-9a-f]{6}$/i.test(zone.color)?new T.Color(zone.color).getHex():color;
  const slabColor=zone.fixture==='blocked'?(custom('blocked')??(darkFloor?0x59493f:0xd7c7b5)):box||zone.color?new T.Color(floorColor).lerp(new T.Color(tint),zone.color ? .34 : .16).getHex():floorColor;
  const slab=block(group,cw,.18,cd,slabColor);
  slab.userData.paintLayer=2;
  const ramp=zone.fixture==='ramp';
  const named=box?.name||box?.id||zone.name;
  const floorName=box?.positionIds.length>1&&named===zone.box?zone.name:named;
  const nameScale=Math.max(.34,Math.min(1.5,(cw-.3)/5.32,(cd-.4)/3.2));
  if(zone.label?.show!==false)paintName(group,box?.futureCount!=null?floorName+' · '+box.futureCount+' prev.':box?.twinLabel?floorName+' · '+box.twinLabel:box?.queueCount?floorName+' · '+box.queueCount+' em fila':floorName,.097,cd/2-(ramp?.715:1.125),{height:ramp?1.27:2.08,scale:nameScale*(zone.label?.scale||1)});
  if(box){
   slab.userData.pick=[box.id,''];
   targets.push(slab);
  }
  for(const side of [-1,1]){
   block(group,.053,.032,cd-.26,color,side*(cw/2-.085),.101);
   block(group,cw-.17,.032,.046,color,0,.101,side*(cd/2-.125));
  }
  const kit=new T.Group();
  const kitScale=Math.min(1,cw/5.63,cd/6.39);
  kit.scale.setScalar(kitScale);
  kit.position.set(0,0,-cd/2+3.195*kitScale);
  group.add(kit);
  fixtures(kit,zone.fixture);
  // Schematic floor markings, not new physical zones or resources.
  if(box&&!zone.fixture){
   for(const side of [-1,1])block(group,.065,.012,Math.max(.2,cd-2.1),darkFloor?0xaebdb7:0xf3f7f1,side*(cw/2-.23),.104,-.25);
  }

  const occupants=box?.rows.filter((_,index)=>index%box.positionIds.length===box.positionIds.indexOf(zone.id))||[];
  if(!occupants.length&&(showShelter||style.machines&&box?.art===shelterIcon)){
   const structure=new T.Group();
   const scale=Math.min(1,cw/2.45,cd/4.45);
   structure.scale.setScalar(scale);
   structure.position.set(.12*scale,.092,-cd*.1);
   shelter(structure,paints.shelter);
   group.add(structure);
  }
  if(!box)continue;
  const outline=(thickness,color)=>{
   const outlineGroup=new T.Group();
   outlineGroup.visible=false;
   group.add(outlineGroup);
   for(const side of [-1,1]){
    block(outlineGroup,thickness,.05,cd-1.05,color,side*(cw/2-.155),.121);
    block(outlineGroup,cw-.29,.05,thickness,color,0,.121,side*(cd/2-.545));
   }
   return outlineGroup;
  };
  if(!spots.has(box.id))spots.set(box.id,{x,z,name:box.name||box.id,section,outlines:[],count:box.rows.length});
  spots.get(box.id).outlines.push({chosen:outline(.10,0x40b28a),hover:outline(.065,dark?0x3d977a:0x64a68d),
   icon:occupants.length?null:floorIcon(group,box.art,ramp,cd)});
  if(section)section.count+=occupants.length;
  const across=Math.ceil(Math.sqrt(occupants.length));
  const deep=across?Math.ceil(occupants.length/across):0;
  const slotWidth=(cw-.91)/Math.max(1,across),slotDepth=(cd-1.87)/Math.max(1,deep);
  for(const [j,row] of occupants.entries()){
   const running=row.status==='Em andamento'||box.actual?.some(position=>position.fleet===row.fleet&&position.inferred);
   const {model,plate}=machine(row,running,section);
   const names=row.technicians||[];
   const scale=Math.min(1,slotWidth/(names.length&&style.technicians?3.65:2.56),slotDepth/3.63);
   const line=Math.floor(j/across),lineLength=Math.min(across,occupants.length-line*across);
   model.position.set((j%across-(lineLength-1)/2)*slotWidth,.092,(line-(deep-1)/2)*slotDepth-cd*.1);
   model.scale.setScalar(scale);
   group.add(model);
   if(!style.technicians)continue;
   for(const [i,name] of names.entries()){
    const side=i%2?1:-1;
    const step=Math.floor(i/2),ranks=Math.ceil(names.length/2);
    const offset=(step-(ranks-1)/2)*2.1/Math.max(2,ranks)+side*.32;
    technician(group,name,model.position.x+side*1.47*scale,model.position.z+offset*scale,scale,side,plate);
   }
  }
 }

 scene.updateMatrixWorld(true);
 const pickBatches=webgl?pickGroups.flatMap(({group,keep})=>mergePickParts(group,keep)):[];
 if(pickBatches.length){
  const replaced=new Set(pickBatches.flatMap(batch=>batch.replaced));
  const merged=pickBatches.map(batch=>batch.mesh);
  for(const list of [targets,fleetTargets]){
   const kept=list.filter(part=>!replaced.has(part));
   list.length=0;
   list.push(...kept,...merged);
  }
 }
 const batches=webgl?[...batchFixedMeshes(scene),...pickBatches.map(batch=>batch.mesh.geometry)]:[];
 scene.updateMatrixWorld(true);
 scene.traverse(part=>{part.matrixAutoUpdate=false;});
 scene.matrixWorldAutoUpdate=false;
 const inTv=Boolean(el.closest('.tv-mode'));
 const defaults={...cameraPreset('operation',inTv),mode:'operation',zoom:1,box:'',block:'',tour:false};
 const view={...defaults,...savedView};
 if(view.box&&!spots.has(view.box))Object.assign(view,defaults);
 if(!sectionById.has(view.block))view.block='';
 view.names=true;
 let activeBox='',activeFleet='',hovered=null,focused=null,tourPlate=null,pointer=null;
 let clearTimer=0,tourTimer=0,frameTimer=0,frameId=0,lastFrame=-Infinity;
 let clickSample=null,hoverSample=null,hoverDirty=false,ignoreClick=false;
 let shownWidth=0,shownHeight=0,w=el.clientWidth,h=el.clientHeight;
 let cameraDirty=true,sceneDirty=true,labelsDirty=true,tv=Boolean(el.closest('.tv-mode'));
 let floorScale=1,floorFootprints=[];
 const point=new T.Vector3(),origin=new T.Vector3(),ray=new T.Raycaster(),ndc=new T.Vector2();
 const everyLabel=[...markers,...staff];
 const labelByNode=new Map(everyLabel.map(mark=>[mark.node,mark]));
 for(const mark of everyLabel){
  mark.world=mark.anchor();
  if(mark.ground)mark.floor=mark.ground();
 }
 const tvTitleSize={width:0,height:0};
 const controls=[['','Visão geral'],...sections.map(({id,label})=>[id,label])].map(([id,label],index)=>{
  const button=document.createElement('button');
  button.type='button';button.dataset.officeBlock=id;button.textContent=label;
  button.setAttribute('aria-keyshortcuts',String(index));
  button.addEventListener('click',()=>move(id?'block':'reset',id));
  blockControls.append(button);
  return [id,button];
 });
 const modeButtons=[['operation','Operação ao vivo'],['isometric','Isométrica'],['top','Superior']].map(([id,title])=>{
  const button=document.createElement('button');button.type='button';button.className='digital-camera-preset';button.textContent=title;
  button.dataset.cameraPreset=id;button.addEventListener('click',()=>move('preset',id));blockControls.append(button);return [id,button];
 });
 const namesButton=document.createElement('button');namesButton.type='button';namesButton.className='office-names-toggle';namesButton.textContent='Nomes fixos';namesButton.disabled=true;
 namesButton.title='Os nomes ficam centralizados na placa da frota';blockControls.append(namesButton);
 const tourButton=document.createElement('button');tourButton.type='button';tourButton.className='digital-tour-toggle';tourButton.textContent='Percorrer blocos';tourButton.addEventListener('click',()=>move('tour'));blockControls.append(tourButton);
 let blockTimer=0;

 const previousShortcuts=scroller.getAttribute('aria-keyshortcuts');
 const previousTabIndex=scroller.getAttribute('tabindex');
 if(previousTabIndex===null)scroller.tabIndex=0;
 scroller.setAttribute('aria-keyshortcuts',controls.map((_,index)=>index).join(' '));

 function schedule(){
  if(frameId||frameTimer)return;
  const wait=tv?50-(performance.now()-lastFrame):0;
  if(wait>0){
   frameTimer=setTimeout(()=>{
    frameTimer=0;
    frameId=requestAnimationFrame(drawFrame);
   },Math.ceil(wait));
  }else frameId=requestAnimationFrame(drawFrame);
 }
 function updateOverlay(){
  const floating=tv?tourPlate:hovered;
  for(const marker of markers){
   const chosen=marker.fleet===activeFleet&&marker.box===activeBox;
   marker.node.classList.toggle('chosen',chosen);
   marker.node.classList.toggle('hovered',marker===floating&&!chosen&&(tv||marker!==focused));
   marker.node.setAttribute('aria-pressed',String(chosen));
  }
  for(const mark of staff){
   const p=mark.plate;
   const reveal=false; // nomes somente na placa da frota
   mark.node.classList.toggle('revealed',reveal);
   mark.reveal=reveal;
  }
  for(const [id,spot] of spots)for(const outline of spot.outlines){
   const chosen=id===activeBox, hover=!chosen&&id===floating?.box;
   showFloorIcon(outline.icon,chosen&&!tv);
   if(outline.chosen.visible!==chosen||outline.hover.visible!==hover)sceneDirty=true;
   outline.chosen.visible=chosen;outline.hover.visible=hover;
  }
  canvas.classList.toggle('fleet-target',!tv&&Boolean(hovered));
  labelsDirty=true;
  schedule();
 }
 function applyHover(mark){
  clearTimeout(clearTimer);clearTimer=0;
  if(hovered===mark)return;
  hovered=mark;
  updateOverlay();
 }
 function updateHover(mark){
  if(mark)applyHover(mark);
  else if(hovered&&!clearTimer)clearTimer=setTimeout(()=>applyHover(null),hoverGrace);
 }
 function positionCamera(){
  const target=spots.get(view.box), section=sectionById.get(view.block);
  origin.set(target?.x??section?.x??0,.35,target?.z??apron/2);
  const length=60,flat=Math.cos(view.pitch)*length;
  camera.position.set(origin.x+Math.sin(view.angle)*flat,origin.y+Math.sin(view.pitch)*length,origin.z+Math.cos(view.angle)*flat);
  camera.lookAt(origin);
  camera.updateMatrixWorld(true);
  const aspect=w/h;
  let fit=Math.max(4.30,3.5/aspect), centerX=0, centerY=0;
  if(!target){
   const halfWidth=(section?.width??width)/2;
   let left=Infinity,right=-Infinity,bottom=Infinity,top=-Infinity;
   for(const x of [-halfWidth,halfWidth])for(const z of [-depth/2,depth/2+apron]){
    for(const y of [0,architecture?4.3:2.7]){
     point.set(origin.x+x,y,z).applyMatrix4(camera.matrixWorldInverse);
     left=Math.min(left,point.x);right=Math.max(right,point.x);
     bottom=Math.min(bottom,point.y);top=Math.max(top,point.y);
    }
   }
   centerX=(left+right)/2;centerY=(bottom+top)/2;
   fit=Math.max((right-left)/(2*aspect),(top-bottom)/2);
   fit=tv?fit*1.055+.22:section?fit*1.05+.38:fit*1.045+.30;
  }
  const halfH=fit*view.zoom, halfW=halfH*aspect;
  camera.left=centerX-halfW;camera.right=centerX+halfW;
  camera.top=centerY+halfH;camera.bottom=centerY-halfH;
  camera.updateProjectionMatrix();
  const scale=target||section ? .78 : 1;
  if(scale!==floorScale){
   floorScale=scale;
   for(const {mesh,roof,base} of floorLabels){
    if(roof)continue;
    mesh.scale.set(scale*base,scale*base,1);
    mesh.updateMatrix();
    mesh.updateWorldMatrix(false,false);
   }
  }
  floorFootprints=floorLabels.map(({mesh,width,height})=>{
   let left=w,right=0,top=h,bottom=0;
   for(const x of [-width/2,width/2])for(const y of [-height/2,height/2]){
    point.set(x,y,0).applyMatrix4(mesh.matrixWorld).project(camera);
    const screenX=(point.x+1)*w/2, screenY=(1-point.y)*h/2;
    left=Math.min(left,screenX);right=Math.max(right,screenX);
    top=Math.min(top,screenY);bottom=Math.max(bottom,screenY);
   }
   return {left,top,width:right-left,height:bottom-top};
  }).filter(rect=>rect.left<w&&rect.top<h&&rect.left+rect.width>0&&rect.top+rect.height>0);
  if(shownWidth!==w||shownHeight!==h){
   renderer.setSize(w,h,false);
   shownWidth=w;shownHeight=h;
  }
 }
 const rank=mark=>mark.box===activeBox?(mark.fleet===activeFleet?0:1):2;
 function layoutLabels(){
  const placed=[];
  if(tv&&tvTitleSize.width)placed.push({left:14,top:14,...tvTitleSize});
  const labels=[...markers.filter(mark=>!mark.node.hidden).sort((a,b)=>rank(a)-rank(b)),...staff];
  for(const mark of labels){
   const {node,width=0,height=0,side}=mark;
   if(side&&!mark.reveal)continue;
   point.copy(mark.world).project(camera);
   const x=(point.x+1)*w/2,y=(1-point.y)*h/2;
   const withinView=value=>T.MathUtils.clamp(value,2,w-width-2);
   let spot;
   if(width&&height&&x>=0&&x<=w&&y>=0&&y<=h){
    const baseLeft=withinView(x-width/2);
    const baseTop=T.MathUtils.clamp(y-height-(side?3:7),2,h-height-2);
    const offsets=side?[0,side*(width*.55+3),-side*(width*.55+3)]:[0,-width*.55,width*.55];
    const candidates=[[baseLeft,baseTop]];
    for(const step of [0,1,2,3])for(const offset of offsets){
     if(step||offset)candidates.push([withinView(baseLeft+offset),baseTop-step*(height+4)]);
     if(!side||step)candidates.push([withinView(baseLeft+offset),y+4+step*(height+4)]);
    }
    const clear=([left,top],rect)=>left+width+3<=rect.left||left>=rect.left+rect.width+3||
      top+height+3<=rect.top||top>=rect.top+rect.height+3;
    const available=candidates.filter(candidate=>candidate[1]>=2&&candidate[1]+height<=h-2&&placed.every(rect=>clear(candidate,rect)));
    spot=available.find(candidate=>floorFootprints.every(rect=>clear(candidate,rect)))||available[0];
    // A dense map can still show a label to either side without crossing the canvas boundary.
    if(!spot){
     for(const radius of [1,2,3,4,5]){
      const nearby=[];
      for(const dx of [-1,1])for(const dy of [-1,0,1])nearby.push([withinView(baseLeft+dx*radius*(width/2+5)),baseTop+dy*radius*(height+4)]);
      spot=nearby.find(c=>c[1]>=2&&c[1]+height<=h-2&&placed.every(rect=>clear(c,rect)));
      if(spot)break;
     }
    }
   }
   node.classList.toggle('outside',!spot);
   if(!side)node.tabIndex=spot&&!tv?0:-1;
   if(mark.leader){
    const offset=spot&&!node.hidden&&(Math.abs(spot[0]+width/2-x)>5||Math.abs(spot[1]+height+7-y)>8);
    mark.leader.setAttribute('visibility',offset?'visible':'hidden');
    if(offset){
     const floor=point.copy(mark.floor).project(camera);
     const xx=(floor.x+1)*w/2, yy=(1-floor.y)*h/2;
     const [left,top]=spot;
     mark.leader.setAttribute('x1',xx);
     mark.leader.setAttribute('y1',yy);
     mark.leader.setAttribute('x2',T.MathUtils.clamp(xx,left,left+width));
     mark.leader.setAttribute('y2',T.MathUtils.clamp(yy,top,top+height));
    }
   }
   if(!spot)continue;
   const [left,top]=spot;
   node.style.left=left+'px';node.style.top=top+'px';
   placed.push({left,top,width,height});
  }
 }
 function hitTest(sample,meshes){
  if(!sample||sample.x<0||sample.x>w||sample.y<0||sample.y>h)return;
  ndc.set(sample.x/w*2-1,1-sample.y/h*2);
  ray.setFromCamera(ndc,camera);
  return ray.intersectObjects(meshes,false)[0]?.object.userData.pick;
 }
 function drawFrame(){
  if(!w||!h){frameId=0;return;}
  lastFrame=performance.now();
  if(cameraDirty){
   positionCamera();cameraDirty=false;sceneDirty=true;labelsDirty=true;
  }
  // Clicks can also pick the floor. Hover uses only fleet and technician meshes.
  if(clickSample){
   const {open,...sample}=clickSample;
   const pick=hitTest(sample,targets);
   clickSample=null;
   select(...(pick||['','']),open);
  }else if(hoverDirty){
   const sample=hoverSample;
   hoverDirty=false;
   if(!pointer&&!tv)updateHover(sample?.plate||byPick.get(hitTest(sample?.canvas,fleetTargets)));
  }
  if(sceneDirty){renderer.render(scene,camera);sceneDirty=false;}
  if(labelsDirty){layoutLabels();labelsDirty=false;}
  frameId=0;
  if(cameraDirty||hoverDirty)schedule();
 }
 // Progress text, font changes and TV can resize the labels between renders.
 // A resize notification updates their cached dimensions outside the draw loop.
 const resize=new ResizeObserver(entries=>{
  for(const entry of entries){
   if(entry.target===el){
    w=Math.round(entry.contentRect.width);h=Math.round(entry.contentRect.height);cameraDirty=true;
   }else{
    const label=entry.target===tvTitle?tvTitleSize:labelByNode.get(entry.target);
    const size=entry.borderBoxSize?.[0];
    label.width=size?.inlineSize??entry.target.offsetWidth;
    label.height=size?.blockSize??entry.target.offsetHeight;
   }
  }
  labelsDirty=true;
  schedule();
 });
 resize.observe(el);
 resize.observe(tvTitle);
 for(const mark of everyLabel)resize.observe(mark.node);

 const events=new AbortController();
 const listen=(node,event,callback,options={})=>node.addEventListener(event,callback,{signal:events.signal,...options});
 function trackHover(event){
  if(tv||pointer||event.pointerType==='touch')return;
  hoverSample=event.target===canvas?{canvas:{x:event.offsetX,y:event.offsetY}}:
   {plate:byNode.get(event.target.closest('.office-fleet-plate,.office-tech-name'))};
  hoverDirty=true;
  schedule();
 }
 listen(el,'pointermove',trackHover);
 listen(el,'pointerover',trackHover);
 listen(el,'pointerleave',()=>{
  hoverSample=null;
  hoverDirty=true;
  schedule();
 });
 listen(el,'focusin',event=>{
  const marker=byNode.get(event.target);
  if(marker&&event.target.matches('.office-fleet-plate:focus-visible')){
   focused=marker;
   updateOverlay();
  }
 });
 listen(el,'focusout',event=>{
  if(event.target!==focused?.node)return;
  focused=null;
  updateOverlay();
 });
 listen(canvas,'pointerdown',event=>{
  if(event.button!==0||pointer)return;
  ignoreClick=false;
  pointer={id:event.pointerId,x:event.clientX,y:event.clientY,dragged:false};
  canvas.setPointerCapture(event.pointerId);
 });
 listen(canvas,'pointermove',event=>{
  if(pointer?.id!==event.pointerId)return;
  const dx=event.clientX-pointer.x,dy=event.clientY-pointer.y;
  if(!pointer.dragged&&Math.hypot(dx,dy)<5)return;
  if(!pointer.dragged){
   pointer.dragged=true;
   applyHover(null);
   hoverSample=null;hoverDirty=false;
  }
  pointer.x=event.clientX;pointer.y=event.clientY;
  view.angle-=dx*.01;
  view.pitch=T.MathUtils.clamp(view.pitch+dy*.006,.44,1.46);
  cameraDirty=true;
  schedule();
 });
 function finishPointer(event){
  if(pointer?.id!==event.pointerId)return;
  pointer=null;
 }
 listen(canvas,'pointercancel',finishPointer);
 listen(canvas,'lostpointercapture',finishPointer);
 listen(canvas,'pointerup',event=>{
  if(pointer?.id!==event.pointerId)return;
  ignoreClick=pointer.dragged;
  finishPointer(event);
 });
 listen(canvas,'click',event=>{
  if(ignoreClick)return;
  clickSample={x:event.offsetX,y:event.offsetY,open:event.detail===2};
  schedule();
 });
 function updateViewControls(){
  const spot=spots.get(view.box);
  const section=sectionById.get(view.block)||spot?.section;
  const title=spot?.name||section?.label||'Visão geral';
  tvTitle.textContent=title;
  const count=spot?.count??section?.count??markers.length;
  const label=spot?'Box '+spot.name+' em foco':section?section.label+' em foco':title;
  const message=label+', '+count+(count===1?' equipamento':' equipamentos');
  if(live.textContent!==message)live.textContent=message;
  for(const [id,button] of controls)button.setAttribute('aria-pressed',String(!view.box&&view.block===id));
  namesButton.setAttribute('aria-pressed','true');
  for(const [id,button] of modeButtons)button.setAttribute('aria-pressed',String(view.mode===id));
  tourButton.setAttribute('aria-pressed',String(Boolean(view.tour)));

 }
 function updateTour(){
  clearTimeout(tourTimer);tourPlate=null;
  const available=tour&&tv&&view.block&&webgl&&animate&&!reduced.matches
   ? markers.filter(marker=>marker.section?.id===view.block&&marker.count>0):[];
  if(!available.length)return;
  const started=clock();
  function rotate(){
   tourPlate=available[Math.max(0,Math.floor((clock()-started)/6000)-1)%available.length];
   updateOverlay();
   tourTimer=setTimeout(rotate,6000);
  }
  tourTimer=setTimeout(rotate,6000);
 }
 function scheduleBlockTour(){
  clearInterval(blockTimer);blockTimer=0;
  if(!view.tour||sections.length<2||reduced.matches)return;
  blockTimer=setInterval(()=>{
   const rect=el.getBoundingClientRect();
   if(disposed||document.hidden||pointer||!canTour()||rect.bottom<=0||rect.top>=innerHeight)return;
   const index=sections.findIndex(section=>section.id===view.block);
   move('block',sections[(index+1)%sections.length].id);
  },10000);
 }
 function move(type,box){
  if(type==='tour'){view.tour=!view.tour;scheduleBlockTour();updateViewControls();return;}
  if(type==='preset'&&['operation','isometric','top'].includes(box))Object.assign(view,cameraPreset(box,tv),{mode:box,zoom:1,box:'',block:''});
  if(type==='names'){
   view.names=true;
   updateViewControls();updateOverlay();
   return;
  }
  if(type==='reset')Object.assign(view,cameraPreset(view.mode||'operation',tv),{zoom:1,box:'',block:''});
  if(type==='top')Object.assign(view,cameraPreset('top',tv),{mode:'top',zoom:1,box:'',block:''});
  if(type==='focus'&&spots.has(box))Object.assign(view,{box,zoom:1,block:''});
  if(type==='block'&&sectionById.has(box))Object.assign(view,{box:'',zoom:1,block:box});
  if(type==='left'||type==='right')view.angle+=(type==='left'?-1:1)*.28;
  if(type==='in'||type==='out')view.zoom=T.MathUtils.clamp(view.zoom*(type==='in'?.80:1.25),.28,2.4);
  hoverSample=null;hoverDirty=false;
  applyHover(null);
  cameraDirty=true;
  updateViewControls();updateTour();updateOverlay();
 }
 listen(scroller,'keydown',event=>{
  if(tv||event.altKey||event.ctrlKey||event.metaKey||event.shiftKey||!/^[0-3]$/.test(event.key))return;
  const control=controls[Number(event.key)];
  if(!control)return;
  event.preventDefault();
  move(control[0]?'block':'reset',control[0]);
 });
 listen(canvas,'wheel',e=>{
  if(!e.ctrlKey&&!e.metaKey)return;
  e.preventDefault();move(e.deltaY<0?'in':'out');
 },{passive:false});
 const lost=e=>{e.preventDefault();onUnavailable?.();};
 listen(canvas,'webglcontextlost',lost);
 function motion(){
  signs.toggleAttribute('data-still',!webgl||!animate||reduced.matches);
  updateTour();
  updateOverlay();
 }
 const mode=new MutationObserver(()=>{
  const next=Boolean(el.closest('.tv-mode'));
  if(tv===next)return;
  tv=next;hoverSample=null;hoverDirty=false;
  applyHover(null);motion();
 });
 mode.observe(shell,{attributes:true,attributeFilter:['class']});
 listen(reduced,'change',()=>{motion();scheduleBlockTour();});
 updateViewControls();
 motion();
 scheduleBlockTour();
 const stop=()=>{
  disposed=true;
  clearInterval(blockTimer);
  events.abort();
  resize.disconnect();
  mode.disconnect();
  cancelAnimationFrame(frameId);clearTimeout(frameTimer);clearTimeout(clearTimer);clearTimeout(tourTimer);
  if(previousTabIndex===null)scroller.removeAttribute('tabindex');
  if(previousShortcuts===null)scroller.removeAttribute('aria-keyshortcuts');
  else scroller.setAttribute('aria-keyshortcuts',previousShortcuts);
  for(const batch of batches)batch.dispose();
  beaconGeometry.dispose();beaconAmber.dispose();beaconRed.dispose();
  for(const item of geometry.values())item.dispose();
  for(const item of materials.values())item.dispose();
  for(const {material} of floorMaterials.values()){material.map.dispose();material.dispose();}
  for(const {material,texture} of floorIcons.values()){texture.dispose();material.dispose();}
  shadowTexture?.dispose();shadowMaterial?.dispose();
  renderer.dispose?.();renderer.forceContextLoss?.();
  canvas.remove();signs.remove();blockControls.remove();el.classList.remove('digital-office');
 };
 stop.move=move;
 stop.getView=()=>({...view});
 stop.isInteracting=()=>pointer!==null;
 stop.redraw=()=>{cameraDirty=true;schedule();};
 stop.stats=()=>({
  backend:webgl?'webgl2':'canvas2d',architecture,drawCalls:renderer.info?.render.calls??null,
  triangles:renderer.info?.render.triangles??null,pixelRatio:renderer.getPixelRatio()
 });
 stop.setSelection=(box,fleet)=>{
  activeBox=box;activeFleet=fleet;
  updateOverlay();
 };
 stop.setProgress=(progress,executing)=>{
  for(const plate of markers){
   if(plate.routine)continue;
   if(executing)markExecution(plate,executing.has(plate.fleet));
   const stats=progress?.get(plate.fleet);
   const pct=stats?.realized_pct;
   plate.bar.style.width=Number.isFinite(pct)?`${Math.max(0,Math.min(100,pct))}%`:'0%';
   const deviation=stats?.deviation_pp;
   const behind=Number.isFinite(deviation)&&Math.round(deviation*10)<0;
   const material=behind?beaconRed:beaconAmber;
   if(plate.beacon.material===material)continue;
   plate.beacon.material=material;
   if(behind)plate.node.setAttribute('aria-description','Avanço abaixo do planejamento aprovado');
   else plate.node.removeAttribute('aria-description');
   sceneDirty=true;
  }
  if(sceneDirty)schedule();
 };
 return stop;
}
