/* Drill-down uses exactly the page's permitted fleets and cutoff. No independent data fetch. */
import {financialSnapshot} from './financial-model.js';
import {esc} from './util.js';
import {csvCell} from './csv.js';
import {financialLedger} from './financial-ledger.js';
export {financialLedger} from './financial-ledger.js';
const money=v=>v==null?'—':Number(v).toLocaleString('pt-BR',{style:'currency',currency:'BRL'});
const number=v=>Number(v||0).toLocaleString('pt-BR',{maximumFractionDigits:2});
const sourceName={posting:'Importado · lançamento',manual:'Manual conciliado',balance:'Importado · saldo observado'};
const table=(headers,rows)=>`<div class="table-wrap"><table><thead><tr>${headers.map(h=>`<th scope="col">${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.join('')||`<tr><td colspan="${headers.length}" class="empty">Sem registros neste recorte.</td></tr>`}</tbody></table></div>`;
const traceKinds={'':'Todos os lançamentos',unplanned:'Sem referência aprovada',undated:'Sem data'};
const matchesKind=(r,kind,plan)=>kind==='unplanned'?r.included&&!Object.hasOwn(plan,r.fleet):kind==='undated'?!r.included:true;
export function financialLedgerCSV(payload,fleets,{cut=payload.today,group='',fleet='',os='',kind=''}={}){
 const records=financialLedger(payload,fleets,cut).filter(r=>(!group||r.group===group)&&(!fleet||r.fleet===fleet)&&(!os||r.os===os)&&matchesKind(r,kind,payload.plan||{}));
 const headers=['Corte','Referência financeira','Baseline física (vazia se independente)','Grupo','Frota','O.S.','Data de referência','Fonte','Sistema','Código','Descrição','Quantidade','Valor R$','Compõe realizado datado','Compõe Curva S comparável'];
 const rows=records.map(r=>[cut,payload.financial_baseline?.id??'',payload.financial_baseline?.physical_id??'',r.group,r.fleet,r.os,r.day,sourceName[r.source]||r.source,r.system,r.code,r.item,r.qty,r.amount,r.included?'Sim':'Não: sem data',r.included&&Object.hasOwn(payload.plan||{},r.fleet)?'Sim':r.included?'Não: sem orçamento aprovado':'Não: sem data']);
 return '\ufeff'+[headers,...rows].map(r=>r.map(csvCell).join(';')).join('\r\n');
}
export function financialFleetCSV(payload,fleets,cut=payload.today){
 const snapshot=financialSnapshot(payload,fleets,cut);
 const headers=['Corte','Referência financeira','Baseline física','Grupo','Frota','Orçamento aprovado R$','Planejado até corte R$','Realizado até corte R$','Desvio R$','Desvio %'];
 return '\ufeff'+[headers,...snapshot.fleets.map(r=>[cut,snapshot.reference?.id??'',snapshot.reference?.physical_id??'',r.group,r.fleet,r.budget,r.hasPlan?r.planned:null,r.real,r.deviation,r.deviationPercent])].map(r=>r.map(csvCell).join(';')).join('\r\n');
}
export function mountFinancialTraceability(host,payload,fleets,{cut=payload.today,selection={}}={}){
 if(!host)return;
 const ledger=financialLedger(payload,fleets,cut),all=financialSnapshot(payload,fleets,cut);
 const groups=[...new Set([...fleets.values()].map(r=>r.group||'Sem grupo'))].sort((a,b)=>a.localeCompare(b,'pt-BR'));
 let selectedGroup=groups.includes(selection.group)?selection.group:'';
 let selectedFleet=fleets.has(selection.fleet)?selection.fleet:'';
 if(selectedFleet&&selectedGroup&&(fleets.get(selectedFleet).group||'Sem grupo')!==selectedGroup)selectedFleet='';
 let selectedOrder=ledger.some(r=>r.fleet===selectedFleet&&r.os===selection.os)?selection.os:'';
 let selectedKind=Object.hasOwn(traceKinds,selection.kind)?selection.kind:'';
 let page=selection.page||0;
 const subset=()=>new Map([...fleets].filter(([id,info])=>(!selectedGroup||(info.group||'Sem grupo')===selectedGroup)&&(!selectedFleet||id===selectedFleet)));
 const selectedLines=()=>ledger.filter(r=>(!selectedGroup||r.group===selectedGroup)&&(!selectedFleet||r.fleet===selectedFleet)&&(!selectedOrder||r.os===selectedOrder)&&matchesKind(r,selectedKind,payload.plan||{}));
 const paint=()=>{
  const open=selection.open||!!host.querySelector('details')?.open;
  const chosen=subset(),snapshot=financialSnapshot(payload,chosen,cut),lines=selectedLines();
  const limit=25,pages=Math.max(1,Math.ceil(lines.length/limit));page=Math.min(page,pages-1);
  Object.assign(selection,{group:selectedGroup,fleet:selectedFleet,os:selectedOrder,kind:selectedKind,page,open});
  const orderMap=new Map();for(const row of lines){const key=JSON.stringify([row.fleet,row.os]);const item=orderMap.get(key)||{fleet:row.fleet,os:row.os,dated:0,undated:0};item[row.included?'dated':'undated']+=row.amount;orderMap.set(key,item);}
  const ref=snapshot.reference;
  const selectedDated=lines.filter(r=>r.included).reduce((n,r)=>n+r.amount,0),selectedUndated=lines.filter(r=>!r.included).reduce((n,r)=>n+r.amount,0);
  const difference=snapshot.reconciliation.difference;
  host.innerHTML=`<details class="panel financial-traceability"><summary>Conferir valores e lançamentos</summary>
   <p class="panel-copy">Corte ${esc(cut)} · ${ref?'Referência financeira '+esc(String(ref.id))+(ref.physical_id==null?' · escopo financeiro independente':' · origem: baseline física '+esc(String(ref.physical_id))):'Sem referência financeira aprovada'}. As tabelas mostram o realizado completo e identificam o que compõe a comparação com orçamento. O orçamento por O.S. não é inferido quando a aprovação existe apenas por etapa ou frota.</p>
   <div class="actions no-print"><label>Grupo<select data-financial-trace-group><option value="">Todos do recorte</option>${groups.map(g=>`<option value="${esc(g)}"${g===selectedGroup?' selected':''}>${esc(g)}</option>`).join('')}</select></label>
   <label>Lançamentos<select data-financial-trace-kind>${Object.entries(traceKinds).map(([key,label])=>`<option value="${key}"${selectedKind===key?' selected':''}>${label}</option>`).join('')}</select></label>
   <button type="button" class="btn secondary btn-default" data-financial-trace="reset">Voltar ao recorte completo</button>
   <button type="button" class="btn secondary btn-default" data-financial-trace="export-fleets" aria-describedby="financial-export-scope">CSV por frota</button>
   <button type="button" class="btn secondary btn-default" data-financial-trace="export-lines" aria-describedby="financial-export-scope">CSV de lançamentos</button></div>
   <p id="financial-export-scope" class="panel-copy">Corte ${esc(cut)}. CSV por frota usa grupo e frota. CSV de lançamentos usa grupo, frota, O.S. e tipo de lançamento.</p>
   <p role="status" class="panel-copy">${selectedFleet?'Frota '+esc(selectedFleet)+(selectedOrder?' · O.S. '+esc(selectedOrder):''):'Todas as frotas'+(selectedGroup?' · '+esc(selectedGroup):'')} · ${number(lines.length)} registro(s). ${selectedOrder?'Subtotal da O.S. selecionada: datado '+money(selectedDated)+' · sem data '+money(selectedUndated)+'. ':''}Total das frotas no recorte: realizado datado ${money(snapshot.real)} · sem data ${money(snapshot.undated)} · pendente de conciliação ${money(snapshot.pending)}.</p>
   ${Math.abs(difference)>=.01?`<p class="notice" role="status">Diferença de ${money(difference)} entre lançamentos datados disponíveis e a série acumulada. ${snapshot.reconciliation.scope==='historical_cut'&&payload.balance_mode?'Os registros disponíveis não reproduzem integralmente este corte histórico; confira as coletas e suas associações.':'Confira vínculos e datas antes de usar este recorte para decisão.'}</p>`:''}
   <h3>Grupo e frota no mesmo corte</h3>${table(['Grupo','Frota','Planejado até corte','Realizado até corte','Desvio R$','Desvio %'],snapshot.fleets.filter(r=>r.hasPlan||r.real||lines.some(l=>l.fleet===r.fleet)).map(r=>`<tr><td>${esc(r.group)}</td><th scope="row"><button type="button" class="btn secondary btn-compact" data-financial-trace-fleet="${esc(r.fleet)}">${esc(r.fleet)}</button></th><td>${money(r.hasPlan?r.planned:null)}</td><td>${money(r.real)}</td><td>${money(r.deviation)}</td><td>${r.deviationPercent==null?'—':number(r.deviationPercent)+'%'}</td></tr>`))}
   ${selectedFleet?`<h3>Realizado por O.S.</h3>${table(['Frota','O.S.','Datado até corte','Sem data'],[...orderMap.values()].map(r=>`<tr><td>${esc(r.fleet)}</td><th scope="row"><button type="button" class="btn secondary btn-compact" data-financial-trace-os="${esc(r.os)}">${esc(r.os||'Sem O.S.')}</button></th><td>${money(r.dated)}</td><td>${money(r.undated)}</td></tr>`))}`:''}
   <p class="panel-copy">Realizado comparável: ${money(snapshot.comparableReal)} · realizado sem orçamento: ${money(snapshot.unplannedReal)}. O desvio usa somente as frotas com referência aprovada.</p>
   <h3>Lançamentos que compõem os valores</h3>${table(['Frota / O.S.','Data de referência','Fonte','Descrição','Valor','Apropriação'],lines.slice(page*limit,(page+1)*limit).map(r=>`<tr><td>${esc(r.fleet)} · ${esc(r.os||'Sem O.S.')}</td><td>${esc(r.day||'Sem data')}</td><td>${esc(sourceName[r.source]||r.source)}</td><td>${esc(r.item||r.code||'Saldo observado')}<small>${esc(r.system)}</small></td><td>${money(r.amount)}</td><td>${r.included?(Object.hasOwn(payload.plan||{},r.fleet)?'Curva S comparável e total':'Somente realizado total: sem orçamento'):'Fora das curvas: sem data'}</td></tr>`))}
   <div class="actions no-print"><button type="button" class="btn secondary btn-default" data-financial-trace="previous"${page===0?' disabled':''}>Anterior</button><span>Página ${page+1}/${pages} · ${number(lines.length)} registros</span><button type="button" class="btn secondary btn-default" data-financial-trace="next"${page+1>=pages?' disabled':''}>Próxima</button></div>
   <p class="panel-copy">Duplicados manuais conciliados: ${money(snapshot.dispositions.duplicate)} · excluídos: ${money(snapshot.dispositions.excluded)}. Esses valores não são somados ao realizado. ${payload.balance_mode?'Saldos são valores observados; sua curva usa saldo inicial e variações, sem repetir o total em cada coleta. ':''}Compare o desvio financeiro com o avanço físico: gastar menos também pode acompanhar execução atrasada.</p>
   </details>`;
  const details=host.querySelector('details');
  if(details){details.open=open;details.addEventListener('toggle',()=>{selection.open=details.open;});}
 };
 const exportFile=(name,contents)=>{const url=URL.createObjectURL(new Blob([contents],{type:'text/csv;charset=utf-8'}));const link=document.createElement('a');link.href=url;link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
 host.addEventListener('change',event=>{
  const field=event.target;
  if(field.matches?.('[data-financial-trace-group]')){selectedGroup=field.value;selectedFleet='';selectedOrder='';}
  else if(field.matches?.('[data-financial-trace-kind]'))selectedKind=field.value;
  else return;
  page=0;selection.open=true;paint();
  host.querySelector(field.matches('[data-financial-trace-group]')?'[data-financial-trace-group]':'[data-financial-trace-kind]')?.focus?.();
 });
 host.addEventListener('financial-trace-kind',event=>{selectedKind=event.detail;selectedGroup='';selectedFleet='';selectedOrder='';page=0;selection.open=true;paint();});
 host.addEventListener('click',event=>{
  const fleet=event.target.closest('[data-financial-trace-fleet]');if(fleet){selectedFleet=fleet.dataset.financialTraceFleet;selectedOrder='';page=0;paint();host.querySelector('[data-financial-trace="reset"]')?.focus?.();return;}
  const order=event.target.closest('[data-financial-trace-os]');if(order){selectedOrder=order.dataset.financialTraceOs;page=0;paint();host.querySelector('[data-financial-trace="reset"]')?.focus?.();return;}
  const action=event.target.closest('[data-financial-trace]')?.dataset.financialTrace;
  if(action==='export-fleets')return exportFile('PCM-custos-frotas-'+cut+'.csv',financialFleetCSV(payload,subset(),cut));
  if(action==='export-lines')return exportFile('PCM-custos-lancamentos-'+cut+'.csv',financialLedgerCSV(payload,fleets,{cut,group:selectedGroup,fleet:selectedFleet,os:selectedOrder,kind:selectedKind}));
  if(action==='reset'){selectedGroup='';selectedFleet='';selectedOrder='';selectedKind='';page=0;}
  else if(action==='previous')page=Math.max(0,page-1);else if(action==='next')page++;else return;
  paint();host.querySelector('details')?.setAttribute('open','');
 });
 paint();return all;
}
