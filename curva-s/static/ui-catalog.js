const theme=document.querySelector('[data-theme-toggle]');
theme.addEventListener('click',()=>{
 const dark=document.documentElement.dataset.theme!=='dark';
 document.documentElement.dataset.theme=dark?'dark':'light';
 theme.setAttribute('aria-pressed',String(dark));theme.textContent=dark?'Usar tema claro':'Usar tema escuro';
});
document.querySelector('[data-open-dialog]').addEventListener('click',()=>document.querySelector('#catalog-dialog').showModal());
document.querySelector('#catalog-form').addEventListener('submit',event=>{
 event.preventDefault();event.currentTarget.querySelector('[data-form-result]').textContent='Exemplo validado. Nenhum registro foi enviado ou salvo.';
});
