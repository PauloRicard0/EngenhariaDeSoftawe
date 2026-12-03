// Um mesmo formulário para a fila e para o detalhe de qualquer modalidade.
import {esc} from './util.js';

export async function reviewOrder(api, databaseId, item) {
 if (!item) {
  const {items}=await api('order-review',{action:'queue'});
  const picker=document.createElement('dialog');
  picker.className='maintenance-command';
  picker.innerHTML='<form method="dialog"><h2>Regularizar O.S.</h2><p></p><div class="actions"></div><button class="btn secondary">Fechar</button></form>';
  picker.querySelector('p').textContent=items.length ? 'Selecione a atividade para informar a O.S.' : 'Todas as atividades executadas no seu escopo têm O.S.';
  for(const row of items){
   const button=document.createElement('button');
   button.className='btn secondary';button.type='button';
   button.textContent=row.subject+' · '+row.name;
   button.onclick=()=>{item=row;picker.close();};
   picker.querySelector('.actions').append(button);
  }
  document.body.append(picker);
  await new Promise(resolve=>{picker.onclose=resolve;picker.showModal();});
  picker.remove();if(!item)return false;
 }
 const dialog=document.createElement('dialog');
 dialog.className='maintenance-command';
 dialog.innerHTML='<form><h2>Regularizar ou corrigir O.S.</h2><p>'+esc(item.subject||item.id)+' · O.S. anterior '+esc(item.os_before||'A DEFINIR')+'</p><label>Nova O.S.<input name="os" required maxlength="100"></label><label>Justificativa<textarea name="reason" required maxlength="500"></textarea></label><p role="status" aria-live="polite"></p><div class="actions"><button type="button" class="btn secondary">Voltar</button><button class="btn primary" type="submit">Conferir impacto</button></div></form>';
 const form=dialog.querySelector('form'), status=form.querySelector('[role=status]'), save=form.querySelector('[type=submit]');
 let token=null, completed=false;
 form.oninput=()=>{token=null;status.textContent='';save.textContent='Conferir impacto';};
 form.elements.os.value=item.proposed||'';
 const cancel=form.querySelector('[type=button]');cancel.onclick=()=>dialog.close();
 form.onsubmit=async e=>{
  e.preventDefault();
  const common={id:item.id,version:item.version,os_before:item.os_before,os:form.elements.os.value.trim(),reason:form.elements.reason.value.trim()};
  const locked=[...form.elements];for(const field of locked)field.disabled=true;
  try{
   if(!token){
    const result=await api('order-review',{...common,mode:item.mode,action:'preview'});
    token=result.token;status.textContent=result.message+(result.observations!==undefined?' Observações relacionadas: '+result.observations+'. Últimos saldos observados dos pares: '+(result.last_cents/100).toLocaleString('pt-BR',{style:'currency',currency:'BRL'})+'.':'');
    save.textContent='Confirmar correção';
   }else{
    const reform=item.mode==='reform';await api(reform?'actual':'routine',{...common,action:item.mode==='cc'?'cc_correct_os':'correct_os',impact_token:token,...(reform?{}:{database_id:databaseId})});
    completed=true;dialog.close();
   }
  }catch(error){status.textContent=error.message;token=null;save.textContent='Conferir impacto';}
  finally{for(const field of locked)field.disabled=false;save.focus();}
 };
 document.body.append(dialog);
 await new Promise(resolve=>{dialog.onclose=resolve;dialog.showModal();form.elements.os.focus();});
 dialog.remove();return completed;
}
