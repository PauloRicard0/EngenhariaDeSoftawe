/* Programação do Modo TV no Layout: lista ordenada (arrastar, ↑ ↓, remover) + telas disponíveis por página.
   Mantém os mesmos nomes de campo que layoutFromForm lê (tv_section/global_order_*; show_/order_/time_ por perfil),
   então o formato salvo no servidor não muda. As telas fora da apresentação também têm os campos (desmarcados e
   ocultos), como no formulário anterior: automações e testes que marcam a caixa continuam funcionando. */
import {esc} from './util.js';
const PAGES={executive:'Resumo Geral',curve:'Curva S',office:'Oficina 3D',actions:'Frotas',week:'Programação Semanal',completed:'Reformas finalizadas',costs:'Painel de custos',reliability:'Confiabilidade'};

function rowHtml(scope,id,meta,index,seconds,dis){
 const global=scope==='global';
 const pageName=PAGES[meta.route]||meta.route;
 const hidden=global?`<input type="checkbox" name="tv_section" value="${esc(id)}" checked hidden><input type="hidden" name="global_order_${esc(id)}" value="${index+1}">`
  :`<input type="checkbox" name="show_${esc(scope)}_${esc(id)}" checked hidden><input type="hidden" name="order_${esc(scope)}_${esc(id)}" value="${index+1}">`;
 return `<li class="tv-b-item" data-tv-id="${esc(id)}"${dis?'':' draggable="true"'}>
  <span class="tv-b-handle" aria-hidden="true">⠿</span><span class="tv-b-pos">${index+1}</span>
  <span class="tv-b-title"><b>${esc(meta.title)}</b>${pageName===meta.title?'':`<small>${esc(pageName)}</small>`}</span>
  ${global?'':`<label class="tv-b-time">s<input type="number" name="time_${esc(scope)}_${esc(id)}" min="5" max="300" value="${esc(seconds)}" aria-label="Segundos em ${esc(meta.title)}"${dis}></label>`}
  ${dis?'':`<button type="button" data-tv-b="up" aria-label="Subir ${esc(meta.title)}" title="Subir">↑</button><button type="button" data-tv-b="down" aria-label="Descer ${esc(meta.title)}" title="Descer">↓</button><button type="button" data-tv-b="remove" aria-label="Tirar ${esc(meta.title)} da apresentação" title="Tirar da apresentação">✕</button>`}
  ${hidden}</li>`;
}

// scope: 'global' ou o perfil; chosen: ids na ordem; all: {id:{title,route}}; durations: {id:s}; dwell: padrão.
export function tvBuilder({scope,chosen,all,durations={},dwell=15,dis=''}){
 const ids=chosen.filter(id=>all[id]);
 const total=scope==='global'?ids.length*dwell:ids.reduce((s,id)=>s+Number(durations[id]??dwell),0);
 const rest=Object.keys(all).filter(id=>!ids.includes(id));
 const groups={};for(const id of rest)(groups[all[id].route]??=[]).push(id);
 return `<div class="tv-builder" data-tv-builder="${esc(scope)}" data-dwell="${esc(dwell)}">
  <section class="tv-b-chosen"><header><b>Na apresentação</b><small>${ids.length} tela(s) · volta completa ≈ ${Math.max(1,Math.round(total/60))} min</small></header>
   <ol class="tv-b-list" aria-label="Ordem da apresentação">${ids.map((id,i)=>rowHtml(scope,id,all[id],i,durations[id]??dwell,dis)).join('')||'<li class="tv-b-empty">Nenhuma tela. Adicione ao lado.</li>'}</ol>
   ${dis?'':'<p class="tv-b-hint">Arraste pela alça ⠿ ou use ↑ ↓. A ordem vale de cima para baixo.</p>'}</section>
  <section class="tv-b-available"><header><b>Telas disponíveis</b><small>${rest.length} fora da apresentação</small></header>
   ${Object.entries(groups).map(([route,list])=>{
    const pageName=PAGES[route]||route;
    const showGroup=list.length>1||all[list[0]].title!==pageName;
    return `<div class="tv-b-group">${showGroup?`<small>${esc(pageName)}</small>`:''}${list.map(id=>`<button type="button" class="tv-b-add" data-tv-b="add" data-tv-id="${esc(id)}"${dis}>+ ${esc(all[id].title)}</button>`).join('')}</div>`;
   }).join('')||'<p class="panel-copy">Todas as telas já estão na apresentação.</p>'}
   <div hidden>${rest.map((id,i)=>scope==='global'?`<input type="checkbox" name="tv_section" value="${esc(id)}" hidden><input type="hidden" name="global_order_${esc(id)}" value="${ids.length+i+1}">`
    :`<input type="checkbox" name="show_${esc(scope)}_${esc(id)}" hidden><input type="hidden" name="order_${esc(scope)}_${esc(id)}" value="${ids.length+i+1}"><input type="hidden" name="time_${esc(scope)}_${esc(id)}" value="${esc(durations[id]??dwell)}">`).join('')}</div></section></div>`;
}

function state(builder){
 const scope=builder.dataset.tvBuilder, dwell=Number(builder.dataset.dwell)||15;
 const chosen=[...builder.querySelectorAll('.tv-b-item')].map(li=>li.dataset.tvId);
 const durations=Object.fromEntries(chosen.map(id=>[id,Number(builder.querySelector(`[name="time_${CSS.escape(scope)}_${CSS.escape(id)}"]`)?.value||dwell)]));
 return {scope,chosen,durations,dwell};
}

export function installTvBuilders(all){
 if(installTvBuilders.done)return;installTvBuilders.done=true;
 const redraw=(builder,next)=>{
  const html=tvBuilder({...next,all:all()});
  const box=document.createElement('div');box.innerHTML=html;const fresh=box.firstElementChild;
  builder.replaceWith(fresh);
  // Horários especiais do perfil: só telas que continuam na apresentação.
  if(next.scope!=='global')for(const select of document.querySelectorAll(`select[name^="slot_screen_${CSS.escape(next.scope)}_"]`)){
   const value=select.value;select.innerHTML='<option value="">—</option>'+next.chosen.map(id=>`<option value="${esc(id)}"${id===value?' selected':''}>${esc(all()[id]?.title||id)}</option>`).join('');
  }
  fresh.closest('form')?.dispatchEvent(new Event('input',{bubbles:true}));
  return fresh;
 };
 document.addEventListener('click',event=>{
  const button=event.target.closest('[data-tv-b]');if(!button)return;
  const builder=button.closest('.tv-builder');if(!builder)return;
  event.preventDefault();
  const s=state(builder), id=button.dataset.tvId||button.closest('.tv-b-item')?.dataset.tvId, at=s.chosen.indexOf(id);
  if(button.dataset.tvB==='add'){s.chosen.push(id);s.durations[id]=s.dwell;}
  else if(button.dataset.tvB==='remove'){if(s.chosen.length===1){alert('A apresentação precisa de ao menos uma tela.');return;}s.chosen.splice(at,1);}
  else{const to=at+(button.dataset.tvB==='up'?-1:1);if(to<0||to>=s.chosen.length)return;[s.chosen[at],s.chosen[to]]=[s.chosen[to],s.chosen[at]];}
  const fresh=redraw(builder,s);
  fresh.querySelector(`.tv-b-item[data-tv-id="${CSS.escape(id)}"] [data-tv-b="${button.dataset.tvB}"]`)?.focus();
 });
 let dragged=null;
 document.addEventListener('dragstart',event=>{const li=event.target.closest?.('.tv-b-item');if(!li)return;dragged=li;li.classList.add('is-dragging');event.dataTransfer.effectAllowed='move';event.dataTransfer.setData('text/plain',li.dataset.tvId);});
 document.addEventListener('dragover',event=>{
  const li=event.target.closest?.('.tv-b-item');if(!dragged||!li||li===dragged||li.parentElement!==dragged.parentElement)return;
  event.preventDefault();const r=li.getBoundingClientRect();li.parentElement.insertBefore(dragged,event.clientY<r.top+r.height/2?li:li.nextSibling);
 });
 document.addEventListener('dragend',()=>{if(!dragged)return;const builder=dragged.closest('.tv-builder');dragged.classList.remove('is-dragging');dragged=null;if(builder)redraw(builder,state(builder));});
}
