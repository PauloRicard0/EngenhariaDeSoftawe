import {date,esc,fmt} from './util.js';

const money=new Intl.NumberFormat('pt-BR',{style:'currency',currency:'BRL'});
const states={pending:'Pendente de conferência',kept:'Custo mantido',excluded:'Excluído do realizado'};
const sources={detail:'Lançamentos detalhados',balance:'Saldo consolidado',mixed:'Detalhes e saldo'};
const commands={keep:'Manter custo',exclude:'Excluir do realizado',reopen:'Reabrir'};
const messages={keep:'Custo mantido no realizado.',exclude:'Custo excluído do realizado.',reopen:'O.S. reaberta para conferência.'};
const label=(item)=>'Frota '+item.fleet+' · O.S. '+(item.os||'Sem O.S.');
const amount=value=>value==null?'Não informado':money.format(value);

export function costOrderReviewPayload(item,action){
 if(!(item.status==='pending'?['keep','exclude'].includes(action):['kept','excluded'].includes(item.status)&&action==='reopen'))return null;
 return {fleet:item.fleet,os:item.os,revision:item.revision,action};
}

export function costOrderReviewCard(item,index,stamp=date){
 const title='cost-review-item-'+index;
 const dates=[item.first_day,item.last_day].filter(Boolean);
 const period=dates.length?date(dates[0])+(dates[1]&&dates[1]!==dates[0]?' a '+date(dates[1]):''):'';
 const decided=item.status==='kept'||item.status==='excluded';
 const reviewed=decided?[item.reviewed_at?stamp(item.reviewed_at):'',item.reviewed_by].filter(Boolean).join(' · '):'';
 const source=[sources[item.kind],Number.isInteger(item.line_count)?fmt(item.line_count,0)+(item.line_count===1?' linha':' linhas'):''].filter(Boolean).join(' · ');
 const controls=(decided?['reopen']:item.status==='pending'?['keep','exclude']:[]).map(action=>
  `<button class="btn ${action==='exclude'?'danger':'secondary'}" type="button" data-cost-review-action="${action}" data-cost-review-index="${index}" aria-describedby="${title}">${commands[action]}</button>`).join('');
 return `<li class="cost-order-review-card"><div><h3 id="${title}">${esc(label(item))}</h3>${item.name?`<p>${esc(item.name)}</p>`:''}${source?`<small>${esc(source)}</small>`:''}${period?`<small>Período ${esc(period)}</small>`:''}</div>
  <div><strong>${esc(amount(item.amount))}</strong><span class="chip ${item.status==='pending'?'amber':item.status==='kept'?'green':'muted'}">${states[item.status]||'Situação indisponível'}</span>${reviewed?`<small>${esc(reviewed)}</small>`:''}</div>
  ${controls?`<div class="actions no-print">${controls}</div>`:''}</li>`;
}

export function mountCostOrderReview(host,{api,confirm,onChanged,authorized,stamp}){
 let reading=null,busy=false,filter='';
 host.innerHTML=`<section class="panel cost-order-review" aria-labelledby="cost-review-title">
  <div class="panel-head"><div><h2 id="cost-review-title">O.S. para conferir</h2><p class="panel-copy">A conferência cruza a O.S. do custo importado com as O.S. apontadas na própria frota.</p></div>
   <button type="button" class="btn secondary no-print" data-cost-review-refresh>Atualizar lista</button></div>
  <p class="panel-copy" data-cost-review-summary></p><p class="panel-copy" data-cost-review-status role="status" tabindex="-1"></p><p class="notice" data-cost-review-error role="alert" tabindex="-1"></p>
  <label class="cost-order-review-filter no-print">Situação<select data-cost-review-filter><option value="">Todas</option>${Object.entries(states).map(([key,text])=>`<option value="${key}">${text}</option>`).join('')}</select></label>
  <div data-cost-review-results></div></section>`;
 const summary=host.querySelector('[data-cost-review-summary]'),status=host.querySelector('[data-cost-review-status]'),error=host.querySelector('[data-cost-review-error]');
 const results=host.querySelector('[data-cost-review-results]'),refreshButton=host.querySelector('[data-cost-review-refresh]'),picker=host.querySelector('[data-cost-review-filter]');
 const active=()=>host.isConnected&&authorized();
 const lock=value=>{
  busy=value;
  results.setAttribute('aria-busy',String(value));
  host.querySelectorAll('[data-cost-review-action]').forEach(button=>{button.disabled=value;});
  picker.disabled=value;
  refreshButton.disabled=value;
 };
 const paint=()=>{
  picker.closest('label').hidden=!reading?.items.length;
  summary.textContent=reading?`${fmt(reading.pending_count,0)} ${reading.pending_count===1?'O.S. pendente':'O.S. pendentes'} · ${amount(reading.pending_amount)}`:'';
  if(!reading){results.replaceChildren();return;}
  const items=reading.items.map((item,index)=>({item,index})).filter(({item})=>!filter||item.status===filter);
  items.sort((a,b)=>Number(b.item.status==='pending')-Number(a.item.status==='pending'));
  results.innerHTML=items.length?`<ul class="cost-order-review-list">${items.map(({item,index})=>costOrderReviewCard(item,index,stamp)).join('')}</ul>`:
   `<p class="empty">${filter?'Sem O.S. nesta situação.':'Nenhuma O.S. para conferir.'}</p>`;
 };
 const read=async()=>{
  reading=null;
  const latest=await api('cost-order-review');
  if(active())reading=latest;
 };
 const refresh=async(manual=false)=>{
  if(busy||!active())return;
  lock(true);error.textContent='';status.textContent='Consultando a conferência…';
  try{await read();status.textContent=manual?'Lista atualizada.':'';}
  catch(failure){status.textContent='';error.textContent='Não foi possível consultar a conferência. '+failure.message;}
  finally{host.removeAttribute('aria-busy');paint();lock(false);}
 };
 const decide=async(action,item,trigger)=>{
  const payload=costOrderReviewPayload(item,action);
  if(!payload||busy||!active())return;
  lock(true);status.textContent='';error.textContent='';
  let submitted=false,committed=false;
  try{
   if(action==='exclude'&&!await confirm(label(item)+'\nValor '+amount(item.amount)+'\n\nO custo deixará de compor o realizado. Os lançamentos importados permanecerão no histórico.','Excluir do realizado'))return;
   if(!active())return;
   submitted=true;status.textContent='Registrando decisão…';
   await api('cost-order-review',payload);
   committed=true;
   onChanged();
   if(!active())return;
   status.textContent=messages[action];
   await read();
  }catch(failure){
   if(committed){status.textContent=messages[action];error.textContent='A gravação foi confirmada. Use Atualizar lista para carregar a conferência.';}
   else if(failure.status===409||failure.status===404){
    onChanged();
    status.textContent='';error.textContent='A situação desta O.S. mudou. Confira a lista atual antes de decidir.';
    try{await read();}catch{error.textContent+=' Use Atualizar lista para tentar a consulta novamente.';}
   }else if(submitted&&(failure instanceof TypeError||[502,503,504].includes(failure.status)||/resposta inválida/i.test(failure.message||''))){
    onChanged();
    reading=null;status.textContent='';error.textContent='A confirmação do servidor não chegou. Atualize a lista para conferir a situação da O.S.';
   }else{
    if([401,403].includes(failure.status))reading=null;
    status.textContent='';error.textContent=failure.message;
   }
  }finally{
   if(submitted){paint();(error.textContent?error:status).focus({preventScroll:true});}
   lock(false);
   if(!submitted)trigger.focus({preventScroll:true});
  }
 };
 refreshButton.addEventListener('click',()=>void refresh(true));
 picker.addEventListener('change',()=>{filter=picker.value;paint();});
 results.addEventListener('click',event=>{
  const button=event.target.closest('[data-cost-review-action]');
  const item=button&&reading?.items[Number(button.dataset.costReviewIndex)];
  if(item)void decide(button.dataset.costReviewAction,item,button);
 });
 host.addEventListener('cost-order-review-refresh',()=>void refresh());
 void refresh();
}
