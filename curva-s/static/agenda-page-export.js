// Export only the rendered agenda, with its current filters, mode and expanded panels.
// Local browser rendering; no request for additional operational data, no legacy report model.
const props=`display position box-sizing width height min-width max-width min-height max-height margin-top margin-right margin-bottom margin-left padding-top padding-right padding-bottom padding-left top right bottom left z-index overflow-x overflow-y background-color background-image background-size background-position background-repeat border-top-width border-right-width border-bottom-width border-left-width border-top-style border-right-style border-bottom-style border-left-style border-top-color border-right-color border-bottom-color border-left-color border-top-left-radius border-top-right-radius border-bottom-left-radius border-bottom-right-radius box-shadow color opacity visibility font-family font-size font-weight font-style font-variant-numeric line-height letter-spacing text-align text-decoration-line text-transform text-overflow white-space overflow-wrap word-break vertical-align flex-direction flex-wrap flex-grow flex-shrink flex-basis align-items align-content align-self justify-content justify-items justify-self order gap row-gap column-gap grid-template-columns grid-template-rows grid-auto-flow grid-auto-rows grid-auto-columns grid-column-start grid-column-end grid-row-start grid-row-end border-collapse border-spacing table-layout list-style-type list-style-position object-fit object-position transform transform-origin fill fill-opacity fill-rule stroke stroke-width stroke-opacity stroke-linecap stroke-linejoin stroke-dasharray stroke-dashoffset text-anchor dominant-baseline paint-order clip-path color-scheme -webkit-line-clamp -webkit-box-orient`.split(' ');
const enc=new TextEncoder();
const sleepFrame=()=>new Promise(r=>requestAnimationFrame(r));
const readData=blob=>new Promise((resolve,reject)=>{const f=new FileReader();f.onload=()=>resolve(f.result);f.onerror=reject;f.readAsDataURL(blob);});
const escapeXml=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const safeName=w=>String(w||'semana').replace(/[^0-9a-z-]/gi,'');
const omit='.agenda-shade,.agenda-export-menu,.agenda-filter,.agenda-fleet-search,.week-views,.agenda-day-picker,.agenda-empty-add,.agenda-day-add,.setup-callout,.routine-message,.routine-error,.no-print,.print-hide,.wo-toggle,.wo-tip,dialog,script,iframe,object,embed,datalist';
const infoButton='.week-entry,.agenda-wait-card,.agenda-rail-item,.agenda-month-day,.kpi-link,.office-fleet-link,.box-risk-alert,.wo-seg,.agenda-box-meter,[data-wo=segment]';
function filterText(root){
 const labels=[...root.querySelectorAll('.agenda-filter select')].filter(s=>s.value&&s.value!=='Todas').map(s=>`${s.closest('label')?.firstChild?.textContent?.trim()||s.name}: ${s.selectedOptions[0]?.textContent||s.value}`);
 const search=root.querySelector('#agenda-fleet-search [name=fleetSearch]')?.value?.trim();
 if(search)labels.push('Frota ou O.S.: '+search);
 return labels.length?'Filtros: '+labels.join(' · '):'Filtros: todos os registros permitidos';
}
// A folded card is exported as its visible summary. Do not serialize hidden details or modal data.
export function cloneAgenda(root){
 const copy=root.cloneNode(true),filters=filterText(root);
 for(const el of copy.querySelectorAll('details:not([open])'))for(const child of [...el.children])if(child.tagName!=='SUMMARY')child.remove();
 copy.querySelectorAll(omit).forEach(el=>el.remove());
 copy.querySelectorAll('.panel-head > .actions,.agenda-selection .actions,.week-controls > .actions,.routine-more-actions').forEach(el=>el.remove());
 for(const b of copy.querySelectorAll('button'))if(!b.matches(infoButton)&&!b.closest('.agenda-kpis-new,.week-overview,.team-heatmap,.agenda-timeline'))b.remove();
 // The filters are recorded even if their editor is closed.
 const note=document.createElement('p');note.className='agenda-export-filter-note';note.textContent=filters+' · Cópia visual da tela; conteúdo em imagem.';
 const controls=copy.querySelector('.week-controls');if(controls)controls.after(note);else copy.prepend(note);
 for(const el of copy.querySelectorAll('input,select,textarea'))el.remove();
 for(const el of copy.querySelectorAll('[id]'))if(!el.closest('svg'))el.removeAttribute('id');
 for(const img of copy.querySelectorAll('img')){img.loading='eager';img.removeAttribute('srcset');}
 return copy;
}
function widen(copy){
 const scrolls='.table-wrap,.agenda-kanban-scroll,.agenda-grid-panel,.week-grid,.operational-week-grid,.agenda-resource-rail,.agenda-timeline-scroll,.rel-heat-wrap,.team-heatmap,.agenda-selection';
 for(const el of copy.querySelectorAll(scrolls)){el.style.setProperty('overflow','visible','important');el.style.setProperty('max-height','none','important');el.style.setProperty('height','auto','important');}
 for(const el of copy.querySelectorAll('.operational-week-grid th,.operational-week-grid td,.agenda-kanban-lane>header,.weekly-group-header,.weekly-group-label')){el.style.setProperty('position','static','important');el.style.setProperty('box-shadow','none','important');}
 for(const el of copy.querySelectorAll('.week-entry,.week-activity,.weekly-fleet-head small')){el.style.setProperty('white-space','normal','important');el.style.setProperty('overflow','visible','important');el.style.setProperty('-webkit-line-clamp','unset','important');el.style.setProperty('text-overflow','clip','important');}
}
async function inlineImages(copy){
 const cache=new Map();await Promise.all([...copy.querySelectorAll('img')].map(async img=>{
  const url=img.src;if(!url||url.startsWith('data:'))return;
  if(new URL(url,location.href).origin!==location.origin){img.removeAttribute('src');return;}
  if(!cache.has(url))cache.set(url,fetch(url,{credentials:'same-origin'}).then(r=>{if(!r.ok)throw Error('Imagem indisponível');return r.blob();}).then(readData));
  try{img.src=await cache.get(url);await img.decode();}catch{img.removeAttribute('src');}
 }));
}
function legendMarkers(copy){
 for(const el of copy.querySelectorAll('.agenda-category-legend>span')){const c=getComputedStyle(el,'::before');if(c.content==='none'||c.content==='normal')continue;const dot=document.createElement('i');dot.style.cssText=`display:inline-block;width:${c.width};height:${c.height};border-radius:${c.borderRadius};background-color:${c.backgroundColor};margin-right:${c.marginRight==='0px'?'5px':c.marginRight};flex:none;`;el.prepend(dot);}
}
function progressBars(copy){
 for(const p of copy.querySelectorAll('progress')){const r=p.getBoundingClientRect(),v=Math.max(0,Math.min(1,p.value/(p.max||1))),cs=getComputedStyle(p);const b=document.createElement('div'),f=document.createElement('div');b.style.cssText=`width:${r.width}px;height:${Math.max(4,r.height)}px;background:rgba(128,150,140,.25);border-radius:4px;overflow:hidden;`;f.style.cssText=`width:${100*v}%;height:100%;background:${cs.accentColor==='auto'?'#168565':cs.accentColor};border-radius:4px;`;b.append(f);p.replaceWith(b);}
}
function pageBreaks(root,top){
 const protectedRanges=[];
 // Prefer cuts outside text lines (even when columns have different card heights).
 const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);let node;
 while(node=walker.nextNode()){if(!node.textContent.trim())continue;const r=document.createRange();r.selectNodeContents(node);for(const b of r.getClientRects())if(b.height&&b.width)protectedRanges.push([b.top-top,b.bottom-top]);}
 const cards=[...root.querySelectorAll('tr,.weekly-fleet-card,.week-entry,.agenda-kpis-new,.week-overview,.panel-head')].map(el=>el.getBoundingClientRect()).filter(r=>r.height).map(r=>[r.top-top,r.bottom-top]);
 return {protectedRanges,cards};
}
export function pageSlices(height,target,{protectedRanges=[],cards=[]}={}){
 const pages=[];let y=0;
 while(y<height){let end=Math.min(height,y+target);if(end<height){const lo=Math.max(y+Math.floor(target*.62),end-180);let best=end,bestScore=Infinity;for(let cut=Math.floor(end);cut>=lo;cut--){let score=(end-cut)*.015;for(const [a,b] of protectedRanges)if(a+1<cut&&cut<b-1)score+=100;for(const [a,b] of cards)if(a+1<cut&&cut<b-1)score+=2;if(score<bestScore){bestScore=score;best=cut;}if(score===0)break;}end=best;}
  pages.push({y,h:end-y});y=end;
 }return pages;
}
function freezeStyles(root){
 // Use classes for repeated computed styles, keeping the SVG data URL compact.
 const rules=[],seen=new Map(),nodes=[root,...root.querySelectorAll('*')];
 const styles=nodes.map(el=>{const c=getComputedStyle(el);return props.map(k=>{let v=c.getPropertyValue(k);if(k==='background-image'&&v.includes('url('))v='none';return v?`${k}:${v}`:'';}).filter(Boolean).join(';');});
 for(let i=0;i<nodes.length;i++){const el=nodes[i],s=styles[i];if(!seen.has(s)){const name='pcmexp'+seen.size;seen.set(s,name);rules.push('.'+name+'{'+s+'}');}el.setAttribute('class',seen.get(s));el.removeAttribute('style');}
 return {html:new XMLSerializer().serializeToString(root),css:rules.join('\n')};
}
export async function captureAgendaPage(host,format){
 const root=host.querySelector('.agenda-workspace');if(!root)throw Error('Programação não encontrada.');
 const wrapper=document.createElement('div');wrapper.style.cssText='position:fixed;left:-100000px;top:0;z-index:-1;pointer-events:none;';
 const width=Math.ceil(Math.max(1240,root.getBoundingClientRect().width,root.querySelector('.weekly-group-grid,.agenda-kanban')?.scrollWidth||0,root.querySelector('.operational-week-grid table')?.scrollWidth||0));
 wrapper.style.width=width+'px';const copy=cloneAgenda(root);copy.style.setProperty('width','100%','important');copy.style.setProperty('max-width','none','important');copy.style.setProperty('height','auto','important');copy.style.setProperty('overflow','visible','important');wrapper.append(copy);(root.closest('#shell')||document.body).append(wrapper);
 try{
  widen(copy);await inlineImages(copy);legendMarkers(copy);await document.fonts?.ready;await sleepFrame();progressBars(copy);await sleepFrame();
  // Remove display:none descendants before serializing. Never disclose hidden panel content.
  for(const el of [...copy.querySelectorAll('*')])if(el.isConnected&&getComputedStyle(el).display==='none')el.remove();
  const rect=copy.getBoundingClientRect(),height=Math.ceil(Math.max(rect.height,copy.scrollHeight)),w=Math.ceil(Math.max(rect.width,copy.scrollWidth));
  if(!height||!w)throw Error('Página vazia.');if(w>5000||height>180000)throw Error('Recorte muito grande; aplique um filtro antes de exportar.');
  const header=copy.querySelector('.operational-week-grid thead,.weekly-group-header,.agenda-kanban-lane>header,.team-heatmap thead');
  const schedule=header?.closest('.operational-week-grid,.weekly-group-grid,.agenda-kanban,.team-heatmap');
  const hr=header?.getBoundingClientRect(),sr=schedule?.getBoundingClientRect();
  const repeat=hr&&sr?{y:Math.floor(hr.top-rect.top),h:Math.ceil(hr.height),end:sr.bottom-rect.top}:null;
  const target=Math.max(160,Math.floor(w*(format==='pdf'?.69:.55))-(repeat?.h||0)-4);const slices=pageSlices(height,target,pageBreaks(copy,rect.top));
  const bg=getComputedStyle(copy).backgroundColor;const {html,css}=freezeStyles(copy);const results=[];
  async function imagePart(part){const svg=`<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${part.h}" viewBox="0 0 ${w} ${part.h}"><style>${escapeXml(css)}</style><foreignObject x="0" y="${-part.y}" width="${w}" height="${height}">${html}</foreignObject></svg>`;
   const im=new Image();im.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svg);await im.decode();return im;}
  const repeatImage=repeat&&slices.some(p=>p.y>=repeat.y+repeat.h&&p.y<repeat.end)?await imagePart(repeat):null;
  for(const part of slices){
   const im=await imagePart(part),extra=repeatImage&&part.y>=repeat.y+repeat.h&&part.y<repeat.end?repeat.h+4:0;
   const canvas=document.createElement('canvas'),scale=Math.min(2,3500/w);canvas.width=Math.round(w*scale);canvas.height=Math.round((part.h+extra)*scale);const ctx=canvas.getContext('2d');ctx.fillStyle=bg==='rgba(0, 0, 0, 0)'?'#ffffff':bg;ctx.fillRect(0,0,canvas.width,canvas.height);
   if(extra)ctx.drawImage(repeatImage,0,0,canvas.width,Math.round(repeat.h*scale));
   ctx.drawImage(im,0,Math.round(extra*scale),canvas.width,Math.round(part.h*scale));
   results.push({width:canvas.width,height:canvas.height,data:canvas.toDataURL('image/jpeg',.94)});canvas.width=canvas.height=1;
  }return results;
 }finally{wrapper.remove();}
}
// Minimal binary PDF writer: image-based pages from the same captured view as the PPTX.
export function buildPagePdf(pages){
 const W=1190.55,H=841.89,margin=18,objects=[null,null],kids=[];
 const bytes=s=>enc.encode(s),join=parts=>{const size=parts.reduce((a,p)=>a+p.length,0),out=new Uint8Array(size);let pos=0;for(const p of parts){out.set(p,pos);pos+=p.length;}return out;};
 for(const page of pages){const bin=Uint8Array.from(atob(page.data.split(',')[1]),c=>c.charCodeAt(0));const image=objects.length+1,content=image+1,id=image+2;const scale=Math.min((W-2*margin)/page.width,(H-2*margin)/page.height),w=page.width*scale,h=page.height*scale;
  objects.push(join([bytes(`<< /Type /XObject /Subtype /Image /Width ${page.width} /Height ${page.height} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${bin.length} >>\nstream\n`),bin,bytes('\nendstream')]));
  const stream=`q ${w.toFixed(3)} 0 0 ${h.toFixed(3)} ${((W-w)/2).toFixed(3)} ${(H-margin-h).toFixed(3)} cm /Im0 Do Q\n`;
  objects.push(bytes(`<< /Length ${stream.length} >>\nstream\n${stream}endstream`),bytes(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${W} ${H}] /Resources << /XObject << /Im0 ${image} 0 R >> >> /Contents ${content} 0 R >>`));kids.push(`${id} 0 R`);
 }
 objects[0]=bytes('<< /Type /Catalog /Pages 2 0 R >>');objects[1]=bytes(`<< /Type /Pages /Count ${kids.length} /Kids [${kids.join(' ')}] >>`);
 const parts=[bytes('%PDF-1.4\n')],offsets=[0];let offset=parts[0].length;
 objects.forEach((obj,i)=>{offsets.push(offset);const a=bytes(`${i+1} 0 obj\n`),b=bytes('\nendobj\n');parts.push(a,obj,b);offset+=a.length+obj.length+b.length;});
 parts.push(bytes(`xref\n0 ${offsets.length}\n0000000000 65535 f \n${offsets.slice(1).map(n=>String(n).padStart(10,'0')+' 00000 n \n').join('')}trailer\n<< /Size ${offsets.length} /Root 1 0 R >>\nstartxref\n${offset}\n%%EOF\n`));return join(parts);
}
let pptLoading;
function loadPptx(){if(globalThis.PptxGenJS)return Promise.resolve(globalThis.PptxGenJS);if(!pptLoading)pptLoading=new Promise((resolve,reject)=>{const s=document.createElement('script');s.src='/pptxgen-bundle.js';s.onload=()=>globalThis.PptxGenJS?resolve(globalThis.PptxGenJS):reject(Error('Biblioteca PowerPoint indisponível.'));s.onerror=()=>{pptLoading=null;s.remove();reject(Error('Biblioteca PowerPoint indisponível.'));};document.head.append(s);});return pptLoading;}
export function buildPagePptx(PptxGenJS,pages){const pptx=new PptxGenJS();pptx.layout='LAYOUT_WIDE';pptx.author='PCM Maity';pptx.title='Programação semanal';for(const p of pages){const s=pptx.addSlide(),scale=Math.min(13.1/p.width,7.25/p.height),w=p.width*scale,h=p.height*scale;s.addImage({data:p.data,x:(13.333-w)/2,y:.12,w,h});}return pptx;}
function download(bytes,name,type){const url=URL.createObjectURL(new Blob([bytes],{type}));const a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),60000);}
export async function exportAgendaPage(host,format,week){const pages=await captureAgendaPage(host,format),base='PCM-programacao-'+safeName(week);if(format==='pdf')download(buildPagePdf(pages),base+'.pdf','application/pdf');else{const Pptx=await loadPptx();await buildPagePptx(Pptx,pages).writeFile({fileName:base+'.pptx'});}}
