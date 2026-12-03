// Fonte automática de planilha (OneDrive/SharePoint): o servidor busca o arquivo no intervalo e importa só se mudou.
import {esc} from './util.js';

const INTERVAL_NAMES={15:'A cada 15 min',30:'A cada 30 min',60:'A cada 1 hora',120:'A cada 2 horas',240:'A cada 4 horas',720:'A cada 12 horas',1440:'1 vez por dia'};
const when=v=>v?new Date(v).toLocaleString('pt-BR',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}):'—';
const tone=s=>s.result==='falha'?'red':s.result==='importado'?'green':s.result?'slate':'slate';

function summaryText(s){
 const x=s.summary||{};
 if(s.result!=='importado')return '';
 if(x.mode==='balance')return ` · ${Number(x.orders||0)} O.S. · ${Number(x.balance_changed||0)} alteradas · ${Number(x.balance_missing||0)} ausentes (saldo mantido)`;
 const parts=[['inserted','novas'],['updated','atualizadas'],['unchanged','iguais'],['rows','linhas']].filter(([k])=>x[k]!=null).map(([k,n])=>`${Number(x[k]).toLocaleString('pt-BR')} ${n}`);
 return parts.length?' · '+parts.join(' · '):'';
}

const runLabel={running:'Busca em andamento',importado:'Importado','sem alteração':'Sem alteração',falha:'Falhou',interrompido:'Interrompido'};
function stateText(item,manualReview,localCopy){
 const c=item.config,s=item.status||{};
 if(s.result==='running')return runLabel.running;
 if(localCopy&&c.enabled)return 'Agendamento pausado nesta cópia';
 if(manualReview&&c.mode==='link'&&!c.enabled)return c.url?'Link salvo · uso manual':'Aguardando cadastro do link';
 if(!c.enabled)return '<span class="ds-dot ds-off"></span>Desligada';
 const label={falha:'Falha na última busca',importado:'Atualizado','sem alteração':'Sem alteração',interrompido:'Última busca interrompida'};
 return `<span class="ds-dot ds-${tone(s)}"></span>${label[s.result]||'Aguardando a primeira busca'}`;
}
function progress(item,runs,open=false){
 const s=item.status||{},c=item.config;
 const history=runs.filter(run=>run.dataset===item.dataset);
 return `<dl class="ds-facts"><div><dt>Última busca</dt><dd>${when(s.checked)}</dd></div><div><dt>Última mudança importada</dt><dd>${when(s.changed)}${esc(summaryText(s))}</dd></div><div><dt>Próxima busca</dt><dd>${s.result==='running'?'Aguardando esta busca':c.enabled?when(item.next):'—'}</dd></div></dl>
 ${s.error?`<p class="ds-error" role="alert">${esc(s.error)}</p>`:''}
 ${history.length?`<details${open?' open':''}><summary>Buscas recentes</summary><ul>${history.map(run=>`<li>${when(run.started)} · ${esc(runLabel[run.result]||run.result)}</li>`).join('')}</ul></details>`:''}`;
}
function render(item,editing,manualReview,localCopy,runs){
 const stored=item.config,s=item.status||{};
 const c=manualReview&&!stored.url&&!stored.path?{...stored,mode:'link'}:stored;
 return `<section class="ds-card" data-ds="${esc(item.dataset)}">
  <header><div><b>${manualReview?'Origem da planilha':'Fonte automática'}</b> <small>${esc(item.name)}</small></div><span class="ds-state" role="status">${stateText(item,manualReview,localCopy)}</span></header>
  <div data-ds-progress>${progress(item,runs)}</div>
  ${editing?`<form class="ds-form" data-ds-form>
   <fieldset class="ds-mode"><legend>De onde buscar</legend>
    <label class="check"><input type="radio" name="mode" value="folder"${c.mode==='folder'?' checked':''}> Pasta do OneDrive sincronizada no servidor <small>(recomendado: sem senha, o OneDrive mantém o arquivo atualizado)</small></label>
    <label class="check"><input type="radio" name="mode" value="link"${c.mode==='link'?' checked':''}> Link de compartilhamento <small>(somente fonte autorizada)</small></label></fieldset>
   <label class="ds-wide" data-ds-show="folder">Caminho do arquivo no servidor<input name="path" value="${esc(c.path)}" placeholder="C:\\Users\\pcm\\OneDrive - Empresa\\PROJETOS\\Tabelas Fato x Dimensões\\dOrdemdeServiço.xlsx" spellcheck="false"></label>
   <label class="ds-wide" data-ds-show="link">Link do OneDrive/SharePoint<input name="url" value="${esc(c.url)}" placeholder="https://empresa-my.sharepoint.com/:x:/g/personal/…" spellcheck="false"></label>
   <label>Frequência<select name="interval">${Object.entries(INTERVAL_NAMES).map(([k,n])=>`<option value="${k}"${+k===c.interval?' selected':''}>${n}</option>`).join('')}</select></label>
   <label data-ds-daily>Horário<input name="at" type="time" value="${esc(c.at||'')}"></label>
   <label class="check ds-wide"><input type="checkbox" name="enabled"${c.enabled?' checked':''}${localCopy?' disabled':''}> ${localCopy?'Busca automática pausada nesta cópia de homologação':'Buscar automaticamente'}</label>
   <div class="actions ds-wide"><button type="submit" class="btn primary">Salvar fonte</button>${manualReview&&c.mode==='link'&&c.url?'<a class="btn secondary" href="#finance" data-cost-review>Abrir importação de custos</a>':localCopy?'':`<button type="button" class="btn secondary" data-ds-run ${s.result==='running'?'disabled':''}>Buscar agora</button>`}<span class="panel-copy" data-ds-note role="status"></span></div>
   <details class="ds-help ds-wide"><summary>Como obter o caminho ou o link</summary>
    <p><b>Pasta sincronizada:</b> no computador do PCM SERVER, entre com a conta da empresa no OneDrive, sincronize a pasta da planilha e marque “Sempre manter neste dispositivo”. Copie o caminho do arquivo (Shift + botão direito → Copiar como caminho).</p>
    <p><b>Link:</b> use apenas links autorizados pela TI. O PCM não autentica em links que exigem login Microsoft; para dados internos, prefira a pasta sincronizada com a conta corporativa. Não publique dados financeiros para contornar autenticação.</p>
    <p>${manualReview?'Em Custos e materiais, use Analisar link cadastrado para conferir a prévia e confirmar com seu usuário. A busca automática, quando habilitada, registra o lote como Fonte automática.':'O histórico das buscas programadas identifica o autor como Fonte automática.'}</p></details>
  </form>`:''}
 </section>`;
}

export async function mountDataSource(host,{api,dataset,editing=true,onImported,manualReview=false,localCopy=false,onReview}){
 if(!host)return;
 let items=[],runs=[],watching=false;
 const assign=result=>{items=result.sources;runs=result.runs||[];};
 const item=()=>items.find(x=>x.dataset===dataset);
 const paint=()=>{const it=item();if(!it){host.innerHTML='';return;}host.innerHTML=render(it,editing,manualReview,localCopy,runs);sync();};
 const sync=()=>{const f=host.querySelector('[data-ds-form]');if(!f)return;const mode=f.querySelector('[name=mode]:checked')?.value||'folder';
  f.querySelectorAll('[data-ds-show]').forEach(n=>n.hidden=n.dataset.dsShow!==mode);
  f.querySelector('[data-ds-daily]').hidden=f.elements.interval.value!=='1440';};
 const note=t=>{const n=host.querySelector('[data-ds-note]');if(n)n.textContent=t;};
 const refreshProgress=()=>{
  const it=item(),detail=host.querySelector('[data-ds-progress]'),state=host.querySelector('.ds-state');
  if(!it||!detail||!state)return;
  state.innerHTML=stateText(it,manualReview,localCopy);
  detail.innerHTML=progress(it,runs,Boolean(detail.querySelector('details[open]')));
  const button=host.querySelector('[data-ds-run]');if(button)button.disabled=it.status?.result==='running';
 };
 const watch=async()=>{
  if(watching)return;
  watching=true;
  try{
   while(host.isConnected&&item()?.status?.result==='running'){
    await new Promise(resolve=>setTimeout(resolve,1500));
    if(!host.isConnected)return;
    assign(await api('data-source',{action:'list'}));refreshProgress();
   }
   if(host.isConnected&&item()?.status?.result==='importado')onImported?.();
  }catch(error){note(error.message);const button=host.querySelector('[data-ds-run]');if(button)button.disabled=false;}
  finally{watching=false;}
 };
 const read=f=>({enabled:f.elements.enabled.checked,mode:f.querySelector('[name=mode]:checked')?.value||'folder',path:f.elements.path.value.trim(),url:f.elements.url.value.trim(),interval:Number(f.elements.interval.value),at:f.elements.at.value});
 host.addEventListener('change',sync);
 host.addEventListener('submit',async e=>{const f=e.target.closest('[data-ds-form]');if(!f)return;e.preventDefault();
  try{assign(await api('data-source',{action:'save',dataset,config:read(f)}));paint();note('Fonte salva.');}catch(err){note(err.message);}});
 host.addEventListener('click',async e=>{if(e.target.closest('[data-cost-review]')&&onReview){e.preventDefault();onReview();return;}const b=e.target.closest('[data-ds-run]');if(!b)return;b.disabled=true;note('Buscando o arquivo…');
  try{const f=host.querySelector('[data-ds-form]');if(f)assign(await api('data-source',{action:'save',dataset,config:read(f)}));
   assign(await api('data-source',{action:'run',dataset,background:true}));refreshProgress();note('');
   void watch();
  }catch(err){note(err.message);b.disabled=false;}});
 try{assign(await api('data-source',{action:'list'}));paint();if(item()?.status?.result==='running')void watch();}catch(err){host.innerHTML=`<p class="notice">${esc(err.message)}</p>`;}
}
