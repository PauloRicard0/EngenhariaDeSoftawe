// Entry point independent of app.js: catches module-load and top-level errors.
const root=document.getElementById('root');
const loading=()=>root?.querySelector('.initial-load');
// The server derives the diagnostic graph from index.html and actual local
// imports. A missing module remains listed, instead of disappearing from a
// manually maintained inventory. This manifest contains public asset paths only.
async function diagnosticAssets(){
 const control=new AbortController(),timer=setTimeout(()=>control.abort(),7000);
 try{
  const response=await fetch('/asset-manifest.json',{cache:'no-store',credentials:'omit',redirect:'error',signal:control.signal});
  if(!response.ok||(response.headers.get('content-type')||'').split(';')[0].toLowerCase()!=='application/json')throw new Error('Inventário indisponível (HTTP '+response.status+').');
  const manifest=await response.json();
  if(!Array.isArray(manifest.assets)||!manifest.assets.length||manifest.assets.length>500||
     manifest.assets.some(path=>typeof path!=='string'||!/^\/[a-z0-9][a-z0-9_\/-]*\.(?:js|css)$/.test(path)||path.includes('..')))throw new Error('Inventário de arquivos inválido.');
  return manifest;
 }finally{clearTimeout(timer);}
}
async function browserProbe(panel,button){
 button.disabled=true;
 const result=document.createElement('pre');result.style.cssText='white-space:pre-wrap;overflow-wrap:anywhere;max-height:50vh;overflow:auto;font-size:13px;line-height:1.5';
 result.textContent='Verificando arquivos no navegador…';panel.append(result);
 const rows=[];
 let manifest;
 try{manifest=await diagnosticAssets();}
 catch(error){
  result.textContent='ERRO | /asset-manifest.json | '+(error.name==='AbortError'?'Tempo limite':error.message||String(error))+'\nO inventário não pôde ser lido. O diagnóstico está incompleto.';
  button.disabled=false;button.textContent='Repetir diagnóstico';return;
 }
 const checks=['/healthz',...manifest.assets];
 result.textContent='Build '+manifest.build+' · '+manifest.assets.length+' arquivos referenciados.\n';
 async function probe(path){
  const control=new AbortController();const timer=setTimeout(()=>control.abort(),7000);
  try{
   const response=await fetch(path,{cache:'no-store',credentials:'omit',redirect:'error',signal:control.signal});
   const type=(response.headers.get('content-type')||'').split(';')[0].toLowerCase();
   const valid=path==='/healthz'?type==='application/json':path.split('?')[0].endsWith('.js')?['application/javascript','text/javascript'].includes(type):type==='text/css';
   const data=await response.arrayBuffer();
   if(!response.ok||!valid||!data.byteLength)throw new Error(`HTTP ${response.status}; MIME ${type||'ausente'}; ${data.byteLength} bytes`);
   if(path==='/healthz'&&JSON.parse(new TextDecoder().decode(data)).ok!==true)throw new Error('Healthz não confirmou PCM');
   return `OK | ${path} | HTTP ${response.status} | ${type} | ${data.byteLength} bytes`;
  }catch(error){return `ERRO | ${path} | ${error.name==='AbortError'?'Tempo limite':error.message||String(error)}`;}
  finally{clearTimeout(timer);}
 }
 for(let i=0;i<checks.length;i+=4){rows.push(...await Promise.all(checks.slice(i,i+4).map(probe)));result.textContent='Build '+manifest.build+' · inventário derivado dos arquivos desta versão.\n'+rows.join('\n');}
 result.textContent+= '\n\n'+rows.filter(x=>x.startsWith('ERRO')).length+' falhas. Se todos os arquivos carregarem, consulte F12 > Console para erros de execução ou de importação. O diagnóstico não altera certificados, cache armazenado ou apontamentos.';
 button.textContent='Diagnóstico concluído';
}

function showFailure(message){
 if(!loading())return;
 const panel=document.createElement('main');panel.className='boot-error';panel.setAttribute('role','alert');
 const h=document.createElement('h1');h.textContent='Não foi possível iniciar o PCM';
 const detail=document.createElement('p');detail.textContent=message;
 const help=document.createElement('p');help.textContent='Verifique o certificado HTTPS, a disponibilidade dos arquivos do projeto e o console do navegador (F12). Não limpe o armazenamento do navegador: pode conter apontamentos pendentes.';
 const button=document.createElement('button');button.type='button';button.className='primary';button.textContent='Tentar novamente';button.addEventListener('click',()=>location.reload());
 const diag=document.createElement('button');diag.type='button';diag.className='primary';diag.style.marginLeft='8px';diag.textContent='Testar arquivos';diag.addEventListener('click',()=>browserProbe(panel,diag));
 const mobile=document.createElement('a');mobile.href='/mobile-check';mobile.textContent='Abrir Mobile Check';mobile.style.display='block';panel.append(h,detail,help,button,diag,mobile);root.replaceChildren(panel);
}
const timeout=setTimeout(()=>showFailure('O carregamento inicial excedeu 45 segundos.'),45000);
try{await import('/app.js');}catch(error){console.error('PCM: falha na inicialização',error);showFailure('Falha ao carregar a aplicação: '+(error?.message||String(error)));}
// app.js inicia a consulta de sessão assincronamente; preserve o watchdog até a tela mudar.
const observer=new MutationObserver(()=>{if(!loading()){clearTimeout(timeout);observer.disconnect();}});
if(loading())observer.observe(root,{childList:true,subtree:true});else clearTimeout(timeout);
