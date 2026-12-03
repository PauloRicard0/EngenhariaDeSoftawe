import {esc} from './util.js';
const n=v=>Number(v||0).toLocaleString('pt-BR',{maximumFractionDigits:1});
const kb=v=>n(v/1024)+' KiB';
const time=v=>v?esc(new Date(v).toLocaleString('pt-BR',{timeZone:'America/Sao_Paulo'})):'—';
const metric=(t,v,d)=>`<article class="kpi perf-kpi"><div class="kpi-title">${esc(t)}</div><strong>${esc(v)}</strong><small>${esc(d)}</small></article>`;
const kinds={login_ok:'Login realizado',login_failed:'Login recusado',login_limited:'Limite de login',login_blocked:'Login bloqueado',login_block_created:'Bloqueio aplicado',network_denied:'Rede negada',denied:'Acesso negado',server_error:'Erro servidor',logout:'Saída',export:'Exportação',post_ok:'Operação enviada',session_revoked:'Sessões revogadas'};
const table=(headers,rows)=>`<div class="perf-table-wrap"><table><thead><tr>${headers.map(h=>`<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.length?rows.join(''):`<tr><td colspan="${headers.length}">Nenhum registro.</td></tr>`}</tbody></table></div>`;
const row=vals=>`<tr>${vals.map(v=>`<td>${v}</td>`).join('')}</tr>`;
const windows={hour:3600000,day:86400000};
export function securityEvents(events,query={},sampledAt){
 const since=windows[query.period]?Date.parse(sampledAt)-windows[query.period]:null;
 return events.filter(event=>(!query.account||event.account===query.account)&&(!query.kind||event.kind===query.kind)&&
  (since===null||Date.parse(event.stamp)>=since));
}
export function securityEventResults(sample,query){
 const events=securityEvents(sample.history,query,sample.sampled_at);
 return `<p class="panel-copy" role="status">${n(events.length)} de ${n(sample.history.length)} eventos nesta leitura.</p>`+
  table(['Data / hora','IP','Conta','Evento','Rota','HTTP','Alvo'],events.map(e=>row([time(e.stamp),esc(e.ip),esc(e.account||'—'),
   esc(kinds[e.kind]||e.kind),esc(e.route),esc(e.status??'—'),esc(e.target||'—')])));
}
function eventFilters(events,query){
 const options=(field,rows,label)=>'<option value="">'+label+'</option>'+rows.map(([value,name])=>
  `<option value="${esc(value)}"${query[field]===value?' selected':''}>${esc(name)}</option>`).join('');
 const accountNames=[...new Set(events.map(event=>event.account).filter(Boolean).concat(query.account||[]))].sort();
 const kindNames=[...new Set(events.map(event=>event.kind).filter(Boolean).concat(query.kind||[]))].sort();
 return `<div class="fields security-event-filters" aria-label="Filtrar eventos">
  <label>Conta<select data-security-filter="account">${options('account',accountNames.map(name=>[name,name]),'Todas')}</select></label>
  <label>Evento<select data-security-filter="kind">${options('kind',kindNames.map(kind=>[kind,kinds[kind]||kind]),'Todos')}</select></label>
  <label>Período<select data-security-filter="period">${options('period',[['hour','Última hora'],['day','Últimas 24 horas']],'Todo o período')}</select></label>
 </div>`;
}
export function securityView(s,{embedded=false,query={}}={}){
 const b=s.buckets||[], max=Math.max(1,...b.flatMap(x=>[x.rx,x.tx]));
 const points=key=>b.map((x,i)=>`${10+i*780/Math.max(1,b.length-1)},${108-95*x[key]/max}`).join(' ');
 return `<div class="perf-top"><div><h2>${embedded?'Segurança e tráfego':'Central de segurança e tráfego'}</h2><small>Última leitura: ${time(s.sampled_at)} · ${esc(s.transport==='iis'?'IIS / proxy reverso':s.transport==='direct'?'HTTPS direto':'HTTP local')}</small></div><span class="perf-pill">Somente tráfego PCM · 5 minutos</span></div>
 ${s.truncated?'<p class="notice">Amostra limitada pelo volume; contadores podem estar incompletos.</p>':''}
 ${!s.history_available||s.history_dropped?`<p class="notice">Histórico indisponível ou incompleto. Eventos não gravados: ${n(s.history_dropped)}.</p>`:''}
 <div class="perf-grid">${embedded?'':metric('Contas com atividade',n(s.users),'Últimos 5 minutos')}${metric('IPs distintos',n(s.ips),'Últimos 5 minutos')}${metric('Requisições/min',n(s.requests_min),'Últimos 60 segundos')}${metric('Acessos negados',n(s.denied),'HTTP 401 / 403 / 429 · 5 min')}${metric('Recebido',kb(s.rx_min),'Corpos HTTP lidos · 60 s')}${metric('Enviado',kb(s.tx_min),'Corpos HTTP escritos · 60 s')}${metric('Sessões válidas',n(s.sessions.reduce((a,x)=>a+x.sessions,0)),'Não equivale a conexões simultâneas')}${metric('IPs bloqueados',n(s.blocked.length),'Bloqueios temporários de login')}</div>
 <section class="panel perf-panel"><h2>Volume por intervalo de 10 segundos</h2><svg viewBox="0 0 800 130" width="100%" role="img" aria-label="Volume de corpos HTTP recebidos e enviados"><path d="M10 108 H790 M10 60 H790 M10 13 H790" stroke="currentColor" opacity=".16" fill="none"/><polyline points="${points('rx')}" stroke="#3895d3" stroke-width="2" fill="none"/><polyline points="${points('tx')}" stroke="#34936c" stroke-width="2" fill="none"/><text x="10" y="125" fill="currentColor" font-size="10">5 min atrás</text><text x="790" y="125" text-anchor="end" fill="currentColor" font-size="10">Agora</text></svg><small>Azul: recebido · Verde: enviado · Pico ${kb(max)} / 10 s. Não inclui cabeçalhos, TLS, retransmissões ou sondas de monitoramento bem-sucedidas.</small></section>
 <section class="panel perf-panel"><h2>Alertas e política</h2>${s.alerts.length?s.alerts.map(a=>`<p class="notice">${esc(a.kind==='login'?'Tentativas repetidas de acesso · '+a.ip:a.kind==='volume'?'Volume elevado · últimas 60 s':'Falhas no histórico')} · ${n(a.count)}</p>`).join(''):'<p>Nenhum alerta na amostra atual.</p>'}<p>Redes autorizadas: ${esc(s.policy.allowed_networks.join(', ')||'Sem restrição adicional (firewall continua aplicável)')}</p><p>Bloqueio adicional de login: ${esc(s.policy.login_block_after?`${s.policy.login_block_after} falhas em 60 s / ${s.policy.login_block_seconds} s`:'Desativado; limite de login original permanece ativo.')}</p>${s.blocked.map(x=>`<p>${esc(x.ip)} · ${n(x.seconds_remaining)} s restantes</p>`).join('')}<small>Política opcional administrada localmente em logs/security-policy.json; alterações exigem reinício.</small></section>
 ${embedded?'':`<section class="panel perf-panel"><h2>Certificado HTTPS</h2><p>${esc(s.certificate?.message||({valid:'Válido',warning:'Próximo do vencimento',expired:'Expirado',not_yet_valid:'Ainda não válido'}[s.certificate?.status]||'Não disponível'))}${s.certificate?.days_remaining!=null?' · '+n(s.certificate.days_remaining)+' dias restantes':''}</p>${s.certificate?.expires_at?`<small>Vencimento: ${time(s.certificate.expires_at)} · ${s.certificate.managed?'Renovação PCM':'Gerenciado externamente'}</small>`:''}</section>`}
 <section class="panel perf-panel"><h2>Atividade autenticada recente</h2>${table(['Conta','IP observado','Requisições','Última atividade'],s.activity.map(a=>row([esc(a.account),esc(a.ip),n(a.requests),time(a.last_seen)])))}</section>
 <section class="panel perf-panel"><h2>Sessões válidas por conta</h2>${table(['Conta','Sessões','Expiração mais distante','Ação'],s.sessions.map(a=>row([esc(a.account),n(a.sessions),time(a.expires),a.account===s.current_account?'Conta atual':`<button type="button" class="btn secondary" data-security-revoke="${esc(a.account)}" data-session-count="${a.sessions}">Revogar sessões</button>`])))}</section>
 <section class="panel perf-panel"><div class="perf-top"><h2>Eventos de segurança</h2><button type="button" class="btn secondary" data-security-export>Exportar histórico filtrado (JSON)</button></div>
 ${eventFilters(s.history,query)}<div data-security-event-results>${securityEventResults(s,query)}</div>
 <small>A tabela mostra a leitura mais recente. A exportação aplica os filtros a até ${n(s.history_limit)} eventos nos últimos ${n(s.retention_days)} dias.</small></section>`;
}
