import {MENUS} from './page-registry.js';
import {OPTIONAL_MODULES} from './navigation.js';
import {PAGE_CONTENT,CONTENT_ROLES,HIDDEN_BY_DEFAULT,shown} from './page-content.js';
import {esc} from './util.js';

const drafts=new WeakMap();
const pages=MENUS.flatMap(([, ...items])=>items)
 .filter(([id])=>PAGE_CONTENT[id]?.[1].length);
const roles=Object.entries(CONTENT_ROLES).filter(([id])=>id!=='tv');
const menuChecks=(layout)=>MENUS.map(([group,...items])=>{
 const options=items.filter(([id])=>Object.hasOwn(OPTIONAL_MODULES,id));
 return options.length? `<fieldset class="display-menu-group"><legend>${esc(group)}</legend>
  ${options.map(([id,label])=>`<label><input type="checkbox" name="display_menu_${esc(id)}"${layout.optional_modules?.[id]!==false?' checked':''}><span>${esc(label)}</span></label>`).join('')}
 </fieldset>`:'';
}).join('');
const options=items=>items.map(([value,label])=>`<option value="${esc(value)}">${esc(label)}</option>`).join('');

export function displayOptionsPanel(layout,revision,base){
 return `<section class="panel display-options" aria-labelledby="display-options-title">
  <div class="panel-head"><div><h2 id="display-options-title">Telas, plantas e gráficos</h2>
  <p class="panel-copy">Escolha as telas do menu e o conteúdo visível em cada perfil. O acesso aos dados é definido em Usuários.</p></div></div>
  <form id="display-options-form" data-revision="${Number(revision)}" data-base="${esc(base||'')}">
   <fieldset data-display-fields class="display-fields">
    <legend class="sr-only">Opções globais de exibição</legend>
    <div class="actions display-save"><button class="primary" type="submit" disabled>Salvar exibição</button>
     <button class="secondary" type="button" data-action="display-options-refresh" hidden>Carregar versão atual</button>
    </div>
    <div class="display-block">
     <h3>Conteúdo das telas</h3>
     <div class="display-selects">
      <label>Tela<select name="display_page">${options(pages)}</select></label>
      <label>Perfil<select name="display_role">${options(roles)}</select></label>
     </div>
     <div class="display-tools">
      <p class="panel-copy" data-display-summary role="status"></p>
      <button type="button" class="secondary" data-display-bulk="show">Exibir todos</button>
      <button type="button" class="secondary" data-display-bulk="hide">Ocultar todos</button>
      <button type="button" class="secondary" data-display-bulk="inherit">Restaurar padrão</button>
     </div>
     <div data-display-blocks></div>
    </div>
    <details class="display-block display-menu-options">
     <summary>Telas no menu</summary>
     <p class="panel-copy">Desmarque as telas que deseja retirar da navegação principal. Links diretos continuam sujeitos às permissões. Administração e Layout ficam acessíveis para ajustar a configuração.</p>
     <div class="display-menu-grid">${menuChecks(layout)}</div>
    </details>
    <div class="display-tv-link"><h3>Modo TV</h3><p class="panel-copy">A apresentação tem uma sequência própria por perfil.</p>
     <a class="btn secondary" href="#layout">Configurar telas da TV</a>
    </div>
   </fieldset>
   <p class="notice" role="status" aria-live="polite"></p>
  </form>
 </section>`;
}

function pageFlags(content,role,page,id,value){
 if(value===undefined){
  const blocks=content[role]?.[page];
  if(!blocks)return;
  delete blocks[id];
  if(!Object.keys(blocks).length)delete content[role][page];
  if(!Object.keys(content[role]).length)delete content[role];
 }else{
  ((content[role]??={})[page]??={})[id]=value;
 }
}

function menuFlags(form){
 return Object.fromEntries(Object.keys(OPTIONAL_MODULES)
  .filter(id=>!form.elements.namedItem('display_menu_'+id)?.checked)
  .map(id=>[id,false]));
}

function sameMap(a,b){
 const clean=value=>JSON.stringify(Object.keys(value||{}).sort().map(key=>{
  const item=value[key];
  return [key,item&&typeof item==='object'?clean(item):item];
 }));
 return clean(a)===clean(b);
}

export function bindDisplayOptions(form,layout,selection,onDirty){
 if(!form)return;
 const content=structuredClone(layout.page_content||{});
 drafts.set(form,content);
 const pagePicker=form.elements.namedItem('display_page'),rolePicker=form.elements.namedItem('display_role');
 const list=form.querySelector('[data-display-blocks]');
 const summary=form.querySelector('[data-display-summary]');
 const save=form.querySelector('button[type="submit"]');
 pagePicker.value=pages.some(([id])=>id===selection.page)?selection.page:'office';
 rolePicker.value=roles.some(([id])=>id===selection.role)?selection.role:'geral';
 const updateSummary=()=>{
  const page=pagePicker.value,role=rolePicker.value;
  const items=PAGE_CONTENT[page][1],visible=items.filter(([id])=>shown(content,role,page,id)).length;
  summary.textContent=`${visible} de ${items.length} visíveis · ${CONTENT_ROLES[role]}`;
 };
 const paint=()=>{
  const page=pagePicker.value,role=rolePicker.value;
  list.innerHTML=PAGE_CONTENT[page][1].map(([id,label])=>{
   const current=content[role]?.[page]?.[id];
   const inherited=role==='geral'?!HIDDEN_BY_DEFAULT.has(page+'.'+id):shown(content,'geral',page,id);
   return `<label class="display-option-row"><span>${esc(label)}</span>
    <select data-display-option="${esc(id)}">
     <option value="inherit"${current===undefined?' selected':''}>${role==='geral'?'Padrão':'Herdar'} · ${inherited?'Visível':'Oculto'}</option>
     <option value="show"${current===true?' selected':''}>Exibir</option>
     <option value="hide"${current===false?' selected':''}>Ocultar</option>
    </select></label>`;
  }).join('');
  updateSummary();
 };
 const dirty=()=>{
  const changed=!sameMap(content,layout.page_content)||!sameMap(menuFlags(form),layout.optional_modules);
  save.disabled=!changed||form.dataset.displayConflict==='true';
  onDirty(changed);
 };
 form.addEventListener('change',event=>{
  const control=event.target;
  if(control===pagePicker||control===rolePicker){
   selection.page=pagePicker.value;selection.role=rolePicker.value;
   paint();return;
  }
  if(control.dataset.displayOption){
   pageFlags(content,rolePicker.value,pagePicker.value,control.dataset.displayOption,control.value==='inherit'?undefined:control.value==='show');
   updateSummary();
  }
  dirty();
 });
 form.addEventListener('click',event=>{
  const action=event.target.closest('[data-display-bulk]')?.dataset.displayBulk;
  if(!action)return;
  const page=pagePicker.value,role=rolePicker.value;
  const value=action==='inherit'?undefined:action==='show';
  for(const [id] of PAGE_CONTENT[page][1])pageFlags(content,role,page,id,value);
  paint();dirty();
 });
 paint();
}

export function displayOptionsPayload(form){
 return {page_content:structuredClone(drafts.get(form)),optional_modules:menuFlags(form)};
}
