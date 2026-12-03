// A committed command and a refreshed screen are different outcomes.
// Network uncertainty never schedules a physical action for an automatic retry.
export async function sendOperational(api,path,payload,{timeout=15000}={}){
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),timeout);
 try{return await api(path,payload,controller.signal);}
 catch(error){
  if(error.name==='AbortError'||[502,503,504].includes(error.status)||!error.status&&/fetch|network|conex|servidor indisponível|resposta inválida/i.test(error.message||'')){
   const uncertain=new Error('A confirmação do servidor não chegou. A operação pode ter sido gravada. Mantenha este formulário e tente confirmar novamente sem alterar os campos; o mesmo identificador evita duplicação.');
   uncertain.cause=error;uncertain.uncertain=true;throw uncertain;
  }
  throw error;
 }finally{clearTimeout(timer);}
}

export async function showCommitted({message,close,refresh,notify,document:doc=globalThis.document}={}){
 close?.();
 try{await refresh();doc?.getElementById('pcm-operation-feedback')?.remove();notify?.(message);return {saved:true,refreshed:true};}
 catch{
  // Never report a successfully committed write as a failed submission.
  notify?.(message+' A tela ainda não recebeu a leitura atualizada.');
  if(doc){
   doc.getElementById('pcm-operation-feedback')?.remove();
   const box=doc.createElement('section');box.id='pcm-operation-feedback';box.className='operation-feedback';box.setAttribute('role','status');
   const text=doc.createElement('p');text.textContent=message+' Atualização da tela pendente. A gravação já foi confirmada.';
   const button=doc.createElement('button');button.type='button';button.className='btn secondary';button.textContent='Atualizar a tela';
   button.onclick=async()=>{button.disabled=true;try{await refresh();box.remove();notify?.('Tela atualizada.');}catch{button.disabled=false;text.textContent=message+' Sem nova leitura do servidor. Tente atualizar a tela quando a conexão voltar.';}};
   box.append(text,button);const root=doc.getElementById('root');if(root?.parentNode)root.parentNode.insertBefore(box,root);else doc.body.append(box);
  }
  return {saved:true,refreshed:false};
 }
}
