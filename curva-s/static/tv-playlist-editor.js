/* As programações compartilham o formulário e nunca são desmontadas ao trocar de perfil. */
import {esc} from './util.js';

const PAGES={executive:'Resumo Geral',curve:'Curva S',office:'Oficina 3D',actions:'Frotas',week:'Programação Semanal',completed:'Reformas finalizadas',costs:'Painel de custos',reliability:'Confiabilidade'};
const searchKey=value=>value.normalize('NFD').replace(/\p{Diacritic}/gu,'').toLocaleLowerCase('pt-BR');
export let tvEditorScope='global';

function rowHtml(scope,id,meta,index,count,seconds,dis){
 const global=scope==='global';
 const pageName=PAGES[meta.route]||meta.route;
 const hidden=global?`<input type="checkbox" name="tv_section" value="${esc(id)}" checked hidden><input type="hidden" name="global_order_${esc(id)}" value="${index+1}">`
  :`<input type="checkbox" name="show_${esc(scope)}_${esc(id)}" checked hidden><input type="hidden" name="order_${esc(scope)}_${esc(id)}" value="${index+1}">`;
 return `<li class="tv-b-item" data-tv-id="${esc(id)}"${dis?'':' draggable="true"'}>
  ${dis?'':'<span class="tv-b-handle" aria-hidden="true">⠿</span>'}<span class="tv-b-pos" aria-hidden="true">${index+1}</span>
  <span class="tv-b-title"><b>${esc(meta.title)}</b>${pageName===meta.title?'':`<small>${esc(pageName)}</small>`}</span>
  <div class="tv-b-controls">
   ${global?'':`<label class="tv-b-time"><input type="number" name="time_${esc(scope)}_${esc(id)}" min="5" max="300" required value="${esc(seconds)}" aria-label="Segundos em ${esc(meta.title)}"${dis}> s</label>`}
   ${dis?'':`<button type="button" data-tv-b="up" aria-label="Subir ${esc(meta.title)}" title="Subir"${index===0?' disabled':''}>↑</button>
    <button type="button" data-tv-b="down" aria-label="Descer ${esc(meta.title)}" title="Descer"${index===count-1?' disabled':''}>↓</button>
    <button type="button" data-tv-b="remove" aria-label="Tirar ${esc(meta.title)} da apresentação" ${count===1?'title="Adicione outra tela antes de remover esta" disabled':'title="Tirar da apresentação"'}>✕</button>`}
  </div>${hidden}</li>`;
}

export function tvBuilder({scope,chosen,all,durations={},dwell=15,dis=''}){
 const ids=chosen.filter(id=>all[id]);
 const rest=Object.keys(all).filter(id=>!ids.includes(id));
 const groups={};
 for(const id of rest)(groups[all[id].route]??=[]).push(id);
 return `<div class="tv-builder" data-tv-builder="${esc(scope)}" data-dwell="${esc(dwell)}">
  <section class="tv-b-chosen"><header><h3>Ordem de exibição</h3><small>${ids.length} ${ids.length===1?'tela':'telas'}</small></header>
   <ol class="tv-b-list" aria-label="Ordem da apresentação">${ids.map((id,i)=>rowHtml(scope,id,all[id],i,ids.length,durations[id]??dwell,dis)).join('')||'<li class="tv-b-empty">Adicione uma tela à programação.</li>'}</ol>
  </section>
  <section class="tv-b-available"><header><h3>Telas disponíveis</h3><small data-tv-results role="status">${rest.length} ${rest.length===1?'tela':'telas'}</small></header>
   <label class="tv-b-search" for="tv-search-${esc(scope)}">Buscar telas disponíveis
    <input type="search" id="tv-search-${esc(scope)}" data-tv-search placeholder="Nome ou grupo" autocomplete="off"${rest.length?'':' disabled'}>
   </label>
   <div class="tv-b-catalogue" data-tv-catalogue role="region" tabindex="0" aria-label="Lista de telas disponíveis">
    ${Object.entries(groups).map(([route,list])=>{
     const pageName=PAGES[route]||route;
     return `<section class="tv-b-group" data-tv-group aria-label="${esc(pageName)}">${list.length>1||all[list[0]].title!==pageName?`<h4>${esc(pageName)}</h4>`:''}
      ${list.map(id=>`<button type="button" class="tv-b-add" data-tv-b="add" data-tv-id="${esc(id)}" data-tv-search-key="${esc(searchKey(pageName+' '+all[id].title))}"${dis}>+ ${esc(all[id].title)}</button>`).join('')}</section>`;
    }).join('')}
    <p class="tv-b-empty" data-tv-no-results${rest.length?' hidden':''}>${rest.length?'Nenhuma tela encontrada.':'Todas as telas já estão na apresentação.'}</p>
   </div>
   <div hidden>${rest.map((id,i)=>scope==='global'?`<input type="checkbox" name="tv_section" value="${esc(id)}" hidden><input type="hidden" name="global_order_${esc(id)}" value="${ids.length+i+1}">`
    :`<input type="checkbox" name="show_${esc(scope)}_${esc(id)}" hidden><input type="hidden" name="order_${esc(scope)}_${esc(id)}" value="${ids.length+i+1}"><input type="hidden" name="time_${esc(scope)}_${esc(id)}" value="${esc(durations[id]??dwell)}"${Object.hasOwn(durations,id)?' data-tv-duration-set':''}>`).join('')}</div></section></div>`;
}

function state(builder){
 const scope=builder.dataset.tvBuilder;
 const dwell=Number(builder.closest('form')?.elements.namedItem('tv_dwell')?.value)||Number(builder.dataset.dwell)||15;
 const chosen=[...builder.querySelectorAll('.tv-b-item')].map(li=>li.dataset.tvId);
 const prefix='time_'+scope+'_';
 const durations=Object.fromEntries([...builder.querySelectorAll('.tv-b-time input,[data-tv-duration-set]')].map(input=>[input.name.slice(prefix.length),input.value]));
 return {scope,chosen,durations,dwell};
}

function showScope(control,scope=control.value){
 tvEditorScope=scope;control.value=scope;
 for(const panel of control.closest('#layout-tv').querySelectorAll('[data-tv-scope-panel]'))panel.hidden=panel.dataset.tvScopePanel!==scope;
}

export function revealTvScope(target){
 const panel=target.closest('[data-tv-scope-panel]');
 if(panel)showScope(panel.closest('#layout-tv').querySelector('[data-tv-scope]'),panel.dataset.tvScopePanel);
}

function filterCatalogue(input){
 const builder=input.closest('.tv-builder');
 const terms=searchKey(input.value).trim().split(/\s+/).filter(Boolean);
 const groups=builder.querySelectorAll('[data-tv-group]');
 let count=0;
 for(const group of groups){
  let hasMatch=false;
  for(const button of group.querySelectorAll('[data-tv-search-key]')){
   button.hidden=!terms.every(term=>button.dataset.tvSearchKey.includes(term));
   if(!button.hidden){hasMatch=true;count++;}
  }
  group.hidden=!hasMatch;
 }
 builder.querySelector('[data-tv-results]').textContent=count+' '+(count===1?'tela':'telas');
 builder.querySelector('[data-tv-no-results]').hidden=count>0;
}

export function installTvBuilders(all){
 if(installTvBuilders.done)return;installTvBuilders.done=true;
 const redraw=(builder,next,{notify=true}={})=>{
  const oldSearch=builder.querySelector('[data-tv-search]');
  const oldOrder=builder.querySelector('.tv-b-list');
  const oldCatalogue=builder.querySelector('[data-tv-catalogue]');
  const listScroll=oldOrder.scrollTop,catalogueScroll=oldCatalogue.scrollTop;
  const box=document.createElement('div');box.innerHTML=tvBuilder({...next,all:all()});
  const fresh=box.firstElementChild;builder.replaceWith(fresh);
  const search=fresh.querySelector('[data-tv-search]');
  search.value=oldSearch.value;
  filterCatalogue(search);
  fresh.querySelector('.tv-b-list').scrollTop=listScroll;
  fresh.querySelector('[data-tv-catalogue]').scrollTop=catalogueScroll;
  const form=fresh.closest('form');
  if(next.scope!=='global')for(const select of form.querySelectorAll(`select[name^="slot_screen_${CSS.escape(next.scope)}_"]`)){
   const value=select.value;
   select.innerHTML='<option value="">Desativado</option>'+next.chosen.map(id=>`<option value="${esc(id)}"${id===value?' selected':''}>${esc(all()[id]?.title||id)}</option>`).join('');
  }
  if(notify)form.dispatchEvent(new Event('input',{bubbles:true}));
  return fresh;
 };

 const configureProfile=(input,panel)=>{
  const settings=panel.querySelector('[data-tv-profile-settings]');
  settings.hidden=!input.checked;
  settings.disabled=!input.checked;
  panel.querySelector('[data-tv-inherited]').hidden=input.checked;
  if(!input.checked||settings.hasAttribute('data-tv-customized'))return;
  settings.setAttribute('data-tv-customized','');
  const form=input.form,builder=settings.querySelector('[data-tv-builder]');
  const source=form.querySelector('[data-tv-builder=global]');
  const {chosen,dwell}=state(source);
  const next={scope:builder.dataset.tvBuilder,chosen,durations:{},dwell};
  const refresh=form.elements.namedItem('refresh_'+next.scope);
  refresh.value=form.elements.namedItem('refresh').value;
  form.querySelector(`output[data-for="${refresh.name}"]`).value=refresh.value+' s';
  form.elements.namedItem('autoplay_'+next.scope).checked=form.elements.namedItem('tv_autoplay').checked;
  redraw(builder,next,{notify:false});
 };
 function readControl(event){
  const target=event.target;
  if(target.matches?.('[data-tv-scope]'))showScope(target);
  if(event.type==='input'&&target.matches?.('[data-tv-search]')){
   filterCatalogue(target);
   target.closest('.tv-builder').querySelector('[data-tv-catalogue]').scrollTop=0;
  }
  if(!target.matches?.('input[name^=profile_]'))return;
  const panel=target.closest('.tv-admin-profile');
  if(panel)configureProfile(target,panel);
 }
 document.addEventListener('input',readControl,true);
 document.addEventListener('change',readControl,true);

 document.addEventListener('click',event=>{
  const button=event.target.closest('[data-tv-b]');if(!button||button.matches(':disabled'))return;
  const builder=button.closest('.tv-builder');if(!builder)return;
  event.preventDefault();
  const next=state(builder),action=button.dataset.tvB,id=button.dataset.tvId||button.closest('.tv-b-item')?.dataset.tvId;
  const at=next.chosen.indexOf(id);
  if(action==='add'){
   if(at>=0)return;
   next.chosen.push(id);
   next.durations[id]??=next.dwell;
  }else if(action==='remove'){
   if(next.chosen.length===1)return;
   next.chosen.splice(at,1);
  }else{
   const to=at+(action==='up'?-1:1);
   if(to<0||to>=next.chosen.length)return;
   [next.chosen[at],next.chosen[to]]=[next.chosen[to],next.chosen[at]];
  }
  const fresh=redraw(builder,next);
  const focusId=action==='remove'?next.chosen[Math.min(at,next.chosen.length-1)]:id;
  const row=fresh.querySelector(`.tv-b-item[data-tv-id="${CSS.escape(focusId)}"]`);
  const search=fresh.querySelector('[data-tv-search]');
  const focused=action==='add'&&search.value&&!search.disabled?search:
   row?.querySelector(`[data-tv-b="${action}"]:not([disabled])`)||row?.querySelector('button:not([disabled])')||(!search.disabled&&search);
  focused?.focus();
 });

 let dragged=null;
 document.addEventListener('dragstart',event=>{
  const li=event.target.closest?.('.tv-b-item[draggable]');if(!li)return;
  dragged=li;li.classList.add('is-dragging');event.dataTransfer.effectAllowed='move';event.dataTransfer.setData('text/plain',li.dataset.tvId);
 });
 document.addEventListener('dragover',event=>{
  const li=event.target.closest?.('.tv-b-item');
  if(!dragged||!li||li===dragged||li.parentElement!==dragged.parentElement)return;
  event.preventDefault();
  const rect=li.getBoundingClientRect();
  li.parentElement.insertBefore(dragged,event.clientY<rect.top+rect.height/2?li:li.nextSibling);
 });
 document.addEventListener('dragend',()=>{
  if(!dragged)return;
  const builder=dragged.closest('.tv-builder');dragged.classList.remove('is-dragging');dragged=null;
  if(builder?.isConnected)redraw(builder,state(builder));
 });
}
