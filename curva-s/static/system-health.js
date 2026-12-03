import {esc} from './util.js';

const dates=new Intl.DateTimeFormat('pt-BR',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit',timeZone:'America/Sao_Paulo'});
const states={
 available:['Disponível','green'],unavailable:['Indisponível','red'],verified:['Verificado','green'],
 unverified:['A confirmar','amber'],not_configured:['Não configurado','muted']
};
const safety=[
 ['application','Aplicação Python'],['corporate_https','HTTPS corporativo'],['local_backup','Backup local'],
 ['replica','Réplica de backup'],['recovery','Ensaio de restauração']
];
const mailNames={weekly:'Relatório semanal',daily:'Cobrança diária',test:'Teste de e-mail',shift:'Programação do turno',
 changes:'Aviso de alteração',reliability:'Relatório de confiabilidade',costs:'Relatório de custos',company:'Síntese gerencial'};
const importNames={os:'Importação de O.S.',costs:'Importação de custos'};
const importStates={running:'Em andamento',importado:'Importada','sem alteração':'Sem alteração',falha:'Falha',interrompido:'Interrompida'};
const mailStates={sent:'Aceito pelo SMTP',uncertain:'Confirmação pendente',failed:'Falha no envio',
 pending:'Em envio',closed_unverified:'Encerrado sem confirmação',none:'Sem pendências'};

export function systemTime(value){
 if(typeof value!=='string')return '—';
 const local=/^(\d{4})-(\d{2})-(\d{2})T(\d{2}:\d{2})(?::\d{2})?$/.exec(value);
 if(local)return local[3]+'/'+local[2]+' '+local[4]+' (servidor)';
 const stamp=Date.parse(value);
 return Number.isFinite(stamp)?dates.format(stamp):'—';
}
const age=seconds=>{
 const minutes=Math.floor(seconds/60), days=Math.floor(minutes/1440), hours=Math.floor(minutes/60)%24;
 if(days)return days+' d'+(hours?' '+hours+' h':'');
 return hours?hours+' h '+minutes%60+' min':minutes+' min';
};
const heading=(id,title)=>`<h2 id="${id}">${title}</h2>`;
const detailButton=(key,label)=>`<button type="button" class="btn secondary" data-action="monitor-detail" data-id="${esc(key)}">${esc(label)}</button>`;

function healthRows(data){
 return safety.map(([key,name])=>{
  const record=data.health?.[key]??{};
  const [status,tone]=states[record.state]??states.unverified;
  const label=key==='corporate_https'?'Ver origem':'Ver detalhes';
  return {key,name,status,tone,label,stamp:record.checked_at,age:record.age_seconds,detail:record.detail,
   next:record.action,lastSuccess:record.last_success,attention:record.state==='unavailable'};
 });
}
const importRoute=dataset=>dataset==='os'?'confiabilidade':dataset==='costs'?'fonte-custos':null;

function importRows(data){
 return (data.automations?.imports??[]).map(item=>{
  const label=importNames[item.dataset]??'Importação automática';
  const checks=item.summary??{};
  const stats=[['rows','linhas conferidas'],['inserted','novas'],['updated','atualizadas'],['skipped','ignoradas']]
   .filter(([field])=>Number.isFinite(checks[field])).map(([field,label])=>checks[field]+' '+label).join(' · ');
  const failed=['falha','interrompido'].includes(item.result);
  return {key:'import-'+item.id,name:label,status:importStates[item.result]??'Resultado registrado',
   stamp:item.started,finished:item.finished,reference:item.id,scheduled:item.next_attempt,attention:failed,
   tone:failed?'amber':item.result==='running'?'blue':'green',
   detail:failed?'O último lote válido permanece em uso. Consulte a execução para conferir a origem da falha.':stats||'Tentativa registrada pela fonte automática.',
   next:item.next_attempt?'Próxima tentativa prevista em '+systemTime(item.next_attempt)+'.':'Consulte o histórico e a configuração da fonte.',
   label:'Ver histórico',route:importRoute(item.dataset)};
 });
}

function deliveryRows(data){
 const groups=new Map();
 for(const item of data.automations?.deliveries??[]){
  const key='delivery-'+item.kind+'-'+item.edition, current=groups.get(key);
  if(current){current.count++;continue;}
  groups.set(key,{key,name:mailNames[item.kind]??'Envio de e-mail',count:1,status:'Confirmação pendente',
   tone:'amber',stamp:item.stamp,attention:true,reference:item.edition,
   detail:'Resultado do envio pendente de confirmação do provedor. Confira as tentativas antes de decidir pelo reenvio.',
   next:'Confira a entrega e registre a conciliação em E-mails e relatórios.',
   route:'emails',label:'Conciliar envio'});
 }
 return [...groups.values()];
}

function mailRows(data){
 return (data.automations?.mail_log??[]).map(item=>({
  key:'mail-'+item.id,name:mailNames[item.kind]??'Envio de e-mail',status:mailStates[item.status]??'Resultado registrado',
  stamp:item.stamp,tone:item.status==='sent'?'green':['failed','uncertain'].includes(item.status)?'amber':'muted',
  detail:'Resultado registrado pelo processo de e-mail.',
  next:'Consulte o registro de envios em E-mails e relatórios.',route:'emails',label:'Ver histórico'
 }));
}

export function systemMonitorDetails(sample,key){
 if(!sample)return null;
 return [...healthRows(sample),...importRows(sample),...deliveryRows(sample),...mailRows(sample)].find(row=>row.key===key)??null;
}

const badge=row=>`<span class="chip ${row.tone}">${esc(row.status)}</span>`;

function cards(rows,kind=''){
 return `<div class="system-health-cards${kind?' '+kind:''}">${rows.map(row=>`<article class="panel system-health-card">
  <h3>${row.name}</h3>${badge(row)}
  <p class="panel-copy">${esc(row.detail||'Aguardando evidência desta instância.')}</p>
  ${row.stamp?`<small>Leitura ${esc(systemTime(row.stamp))}${row.age!=null?' · há '+age(row.age):''}</small>`:''}
  ${row.lastSuccess?`<small>Última confirmação ${esc(systemTime(row.lastSuccess))}</small>`:''}
  ${row.detail&&row.key!=='application'?detailButton(row.key,row.label):''}</article>`).join('')}</div>`;
}

function rowsTable(rows,empty){
 if(!rows.length)return `<p class="empty">${empty}</p>`;
 return `<div class="table-wrap"><table class="system-automation-table"><thead><tr><th scope="col">Processo</th><th scope="col">Situação</th>
  <th scope="col">Última tentativa</th><th scope="col">Ação</th></tr></thead><tbody>${rows.map(row=>`<tr>
  <td><strong>${esc(row.name)}</strong>${row.count>1?`<small>${row.count} confirmações nesta leitura</small>`:''}</td>
  <td>${badge(row)}${row.scheduled&&row.attention?`<small>Próxima tentativa ${esc(systemTime(row.scheduled))}</small>`:''}</td>
  <td>${esc(systemTime(row.stamp))}</td><td>${detailButton(row.key,row.label)}</td></tr>`).join('')}</tbody></table></div>`;
}

export function systemHealthView(sample){
 const rows=healthRows(sample);
 const latest=new Map();
 for(const row of importRows(sample)){
  if(!latest.has(row.name))latest.set(row.name,row);
 }
 const attention=[...deliveryRows(sample),...[...latest.values()].filter(row=>row.attention),...rows.filter(row=>row.attention)];
 return heading('system-health-title','Saúde da aplicação')+cards(rows.slice(0,3))+
  cards(rows.slice(3),'is-backup-detail')+
  `<section class="panel perf-panel"><h3>Ocorrências que pedem atenção</h3>
   ${rowsTable(attention,'Nenhuma ocorrência na última leitura disponível.')}
   ${sample.automations?.state==='unavailable'?'<p class="notice">Consulta de automações indisponível nesta leitura.</p>':''}</section>`;
}

export function systemAutomationsView(sample){
 const data=sample.automations;
 const headingHtml=heading('system-automations-title','Automações recentes');
 if(!data||data.state!=='available')return headingHtml+'<p class="notice">Dados das automações indisponíveis para esta leitura.</p>';
 return headingHtml+`<section class="panel perf-panel"><h3>Confirmações de e-mail</h3>
  ${rowsTable(deliveryRows(sample),'Nenhum envio aguardando confirmação nesta leitura.')}</section>
  <section class="panel perf-panel"><h3>Execuções de importação</h3>
  ${rowsTable(importRows(sample),'Nenhuma busca registrada.')}</section>
  <section class="panel perf-panel"><h3>Tentativas recentes de e-mail</h3>
  ${rowsTable(mailRows(sample),'Nenhum envio registrado.')}</section>`;
}
