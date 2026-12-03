/* Personalizar esta tela (Administrador): edita, na própria página, o que o Layout guarda em "Conteúdo por página" e
   "Dimensões e ordem" — exibir/ocultar, título, largura e ordem de cada bloco, por perfil. Não muda permissões nem dados:
   salva o mesmo layout da tela Administração → Layout e Modo TV. */
import {PAGE_CONTENT,CONTENT_ROLES,blockElements,shown,HIDDEN_BY_DEFAULT} from './page-content.js';

let state=null, observer=null, timer=0, hooks=null;
import {esc} from './util.js';
const clone=v=>JSON.parse(JSON.stringify(v||{}));
const blocks=page=>PAGE_CONTENT[page]?.[1]||[];
export const editable=page=>blocks(page).length>0;
export const active=()=>!!state;

// O que a página deve aplicar enquanto edita: no modo edição nada some (blocos ocultos ficam esmaecidos);
// em "Ver como este perfil" vale o rascunho, exatamente como o perfil verá depois de salvar.
export function binding(page){
 if(!state||state.page!==page)return null;
 return {content:state.preview?state.content:{},presentation:state.presentation,role:state.role};
}

function setFlag(id,value){
 const {role,page}=state, pages=(state.content[role]??={}), entry=(pages[page]??={});
 if(value===undefined)delete entry[id];else entry[id]=value;
 if(!Object.keys(entry).length)delete pages[page];
 if(!Object.keys(pages).length)delete state.content[role];
}
function setProp(id,key,value){
 const {role,page}=state, pages=(state.presentation[role]??={}), entry=((pages[page]??={})[id]??={});
 if(value===undefined||value===''||value==='auto')delete entry[key];else entry[key]=value;
 if(!Object.keys(entry).length)delete pages[page][id];
 if(!Object.keys(pages[page]).length)delete pages[page];
 if(!Object.keys(pages).length)delete state.presentation[role];
}
const own=(id,key)=>state.presentation?.[state.role]?.[state.page]?.[id]?.[key];
const effective=(id,key)=>own(id,key)??state.presentation?.geral?.[state.page]?.[id]?.[key];
const flag=id=>state.content?.[state.role]?.[state.page]?.[id];
const visible=id=>shown(state.content,state.role,state.page,id);

function count(){
 let n=0;
 const walk=(a,b)=>{for(const k of new Set([...Object.keys(a||{}),...Object.keys(b||{})])){const x=a?.[k],y=b?.[k];if(x&&typeof x==='object'&&y&&typeof y==='object')walk(x,y);else if(JSON.stringify(x)!==JSON.stringify(y))n++;}};
 walk(state.content,state.base.content);walk(state.presentation,state.base.presentation);
 return n;
}

function tools(id,label,el){
 const v=visible(id), f=flag(id), grid=getComputedStyle(el.parentElement).display.includes('grid');
 const vis=state.role==='geral'?(v?'Exibido':'Oculto'):f===undefined?`Herda (${v?'exibido':'oculto'})`:f?'Exibido':'Oculto';
 const size=effective(id,'size')||'auto';
 return `<div class="pcm-edit-tools" data-pcm-tools="${esc(id)}" contenteditable="false">
  <b title="${esc(label)}">${esc(label)}</b>
  <button type="button" data-pcm-edit="toggle" data-id="${esc(id)}" aria-pressed="${!v}" title="Exibir ou ocultar para ${esc(CONTENT_ROLES[state.role])}">${v?'👁':'⦸'} ${esc(vis)}</button>
  <button type="button" data-pcm-edit="rename" data-id="${esc(id)}" title="Trocar o título deste bloco">Título</button>
  ${grid?`<button type="button" data-pcm-edit="size" data-id="${esc(id)}" title="Largura na grade">${{auto:'Largura: automática',full:'Largura: inteira',column:'Largura: metade'}[size]}</button>`:''}
  <button type="button" data-pcm-edit="up" data-id="${esc(id)}" aria-label="Mover ${esc(label)} para antes" title="Mover para antes">↑</button>
  <button type="button" data-pcm-edit="down" data-id="${esc(id)}" aria-label="Mover ${esc(label)} para depois" title="Mover para depois">↓</button></div>`;
}

export function decorate(host){
 if(!state||!host)return;
 for(const el of host.querySelectorAll('.pcm-edit-tools'))if(!el.parentElement?.closest('.pcm-editable'))el.remove();
 if(state.preview){for(const el of host.querySelectorAll('.pcm-editable'))el.classList.remove('pcm-editable','pcm-edit-hidden');for(const el of host.querySelectorAll('.pcm-edit-tools'))el.remove();return;}
 for(const [id,label,selector] of blocks(state.page)){
  for(const el of blockElements(host,selector)){
   el.classList.add('pcm-editable');el.dataset.pcmEditId=id;
   el.classList.toggle('pcm-edit-hidden',!visible(id));
   // Em <details>, a barra vai dentro do <summary> (o conteúdo fica oculto quando recolhido); nos demais, no início do bloco.
   const anchor=el.tagName==='DETAILS'?el.querySelector(':scope > summary')||el:el;
   const html=tools(id,label,el), current=anchor.querySelector(':scope > .pcm-edit-tools');
   if(current&&current.dataset.html===html)continue;
   const box=document.createElement('div');box.innerHTML=html;const node=box.firstElementChild;node.dataset.html=html;
   if(current)current.replaceWith(node);else if(anchor===el)el.prepend(node);else anchor.append(node);
  }
 }
}

function bar(){
 let el=document.querySelector('#pcm-edit-bar');
 if(!state){el?.remove();return;}
 if(!el){el=document.createElement('div');el.id='pcm-edit-bar';el.className='pcm-edit-bar no-print';el.setAttribute('role','region');el.setAttribute('aria-label','Personalizar esta tela');document.body.append(el);}
 const n=count(), hidden=blocks(state.page).filter(([id])=>!visible(id)).length;
 el.innerHTML=`<div><strong>Personalizar: ${esc(PAGE_CONTENT[state.page][0])}</strong><small>${blocks(state.page).length} blocos · ${hidden} oculto(s) para ${esc(CONTENT_ROLES[state.role])} · ${n?n+' alteração(ões) não salva(s)':'sem alterações'}</small></div>
  <label>Perfil <select data-pcm-edit="role">${Object.entries(CONTENT_ROLES).map(([k,v])=>`<option value="${k}"${k===state.role?' selected':''}>${esc(v)}</option>`).join('')}</select></label>
  <label class="pcm-edit-preview"><input type="checkbox" data-pcm-edit="preview"${state.preview?' checked':''}> Ver como este perfil</label>
  <button type="button" class="secondary" data-pcm-edit="reset" title="Remove as personalizações desta página para o perfil escolhido">Restaurar página</button>
  <button type="button" class="secondary" data-pcm-edit="discard">Descartar</button>
  <button type="button" class="primary" data-pcm-edit="save"${n?'':' disabled'}>Salvar para todos</button>
  <button type="button" class="secondary" data-pcm-edit="close" aria-label="Fechar o modo de personalização">Fechar</button>
  <p class="pcm-edit-help">${state.role==='geral'?'Padrão geral: vale para todos os perfis que não tiverem escolha própria.':'Perfil '+esc(CONTENT_ROLES[state.role])+': "Herda" segue o padrão geral; clique para exibir ou ocultar só para este perfil.'} Títulos, largura e ordem valem nesta tela; o Modo TV tem programação própria.</p>
  <p class="pcm-edit-status" role="status"></p>`;
}

function refresh(){hooks.rerender();}
function reorder(id,step){
 const host=hooks.host(), el=[...host.querySelectorAll(`[data-pcm-edit-id="${CSS.escape(id)}"]`)][0];if(!el)return;
 const parent=el.parentElement;
 const siblings=[...parent.children].filter(x=>x.dataset.pcmEditId&&!x.classList.contains('pcm-content-hidden'))
  .map((x,i)=>({x,i,o:Number.parseInt(x.style.order||'0',10)||0})).sort((a,b)=>a.o-b.o||a.i-b.i).map(v=>v.x);
 const at=siblings.indexOf(el), to=at+step;
 if(at<0||to<0||to>=siblings.length){hooks.note('Este bloco já está na '+(step<0?'primeira':'última')+' posição do seu grupo.');return;}
 [siblings[at],siblings[to]]=[siblings[to],siblings[at]];
 siblings.forEach((x,i)=>setProp(x.dataset.pcmEditId,'order',i+1));
 refresh();
}

async function act(action,id,control){
 if(action==='role'){state.role=control.value;refresh();return;}
 if(action==='preview'){state.preview=control.checked;refresh();return;}
 if(action==='toggle'){
  if(state.role==='geral'){const base=!HIDDEN_BY_DEFAULT.has(state.page+'.'+id);setFlag(id,visible(id)?(base?false:undefined):(base?undefined:true));}
  else{const f=flag(id);setFlag(id,f===undefined?!visible(id):f===!visible(id)?undefined:!f);}
  refresh();return;
 }
 if(action==='rename'){
  const label=blocks(state.page).find(b=>b[0]===id)?.[1]||'';
  const value=await hooks.ask('Título deste bloco para '+CONTENT_ROLES[state.role]+' (vazio volta ao original)',own(id,'title')||'','Personalizar esta tela');
  if(value===null)return;
  if(value.length>100){hooks.note('Use até 100 caracteres.');return;}
  setProp(id,'title',value.trim());refresh();hooks.note(value.trim()?'Título de "'+label+'" alterado.':'Título original restaurado.');return;
 }
 if(action==='size'){const next={auto:'full',full:'column',column:'auto'}[effective(id,'size')||'auto'];setProp(id,'size',next);refresh();return;}
 if(action==='up'||action==='down'){reorder(id,action==='up'?-1:1);return;}
 if(action==='reset'){
  for(const store of [state.content,state.presentation]){if(store[state.role]){delete store[state.role][state.page];if(!Object.keys(store[state.role]).length)delete store[state.role];}}
  refresh();hooks.note('Personalizações desta página removidas para '+CONTENT_ROLES[state.role]+'. Salve para aplicar.');return;
 }
 if(action==='discard'){state.content=clone(state.base.content);state.presentation=clone(state.base.presentation);refresh();return;}
 if(action==='close'){if(count()&&!await hooks.confirm('Fechar sem salvar as alterações desta personalização?'))return;stop();return;}
 if(action==='save'){
  control.disabled=true;
  try{await hooks.save(state.content,state.presentation);const page=state.page;stop(false);hooks.note('Personalização salva para todos os usuários.');hooks.after?.(page);}
  catch(error){control.disabled=false;const s=document.querySelector('.pcm-edit-status');if(s)s.textContent=error.message;}
 }
}

function listen(event){
 const control=event.target.closest('[data-pcm-edit]');if(!control||!state)return;
 if(event.type==='click'&&control.tagName==='SELECT')return;
 if(event.type==='change'&&!['role','preview'].includes(control.dataset.pcmEdit))return;
 if(event.type==='click'&&['role','preview'].includes(control.dataset.pcmEdit))return;
 event.preventDefault();event.stopPropagation();
 void act(control.dataset.pcmEdit,control.dataset.id,control);
}

export function start(page,layout,options){
 hooks=options;
 state={page,role:'geral',preview:false,content:clone(layout?.page_content),presentation:clone(layout?.block_presentation)};
 state.base={content:clone(state.content),presentation:clone(state.presentation)};
 document.addEventListener('click',listen,true);document.addEventListener('change',listen,true);
 // O app recria #content a cada atualização: o observador é religado ao elemento atual a cada pintura (watch).
 observer=new MutationObserver(()=>{clearTimeout(timer);timer=setTimeout(()=>{observer?.disconnect();decorate(hooks.host());bar();watch();},120);});
 document.body.classList.add('pcm-editing');
 refresh();
 after();
}
function watch(){const host=hooks?.host();if(observer&&host)observer.observe(host,{childList:true,subtree:true});}
export function stop(render=true){
 observer?.disconnect();observer=null;clearTimeout(timer);
 document.removeEventListener('click',listen,true);document.removeEventListener('change',listen,true);
 for(const el of document.querySelectorAll('.pcm-edit-tools'))el.remove();
 for(const el of document.querySelectorAll('.pcm-editable'))el.classList.remove('pcm-editable','pcm-edit-hidden');
 document.body.classList.remove('pcm-editing');
 state=null;bar();
 if(render)hooks?.rerender();
}
export function after(){if(state){observer?.disconnect();decorate(hooks.host());bar();watch();}}
