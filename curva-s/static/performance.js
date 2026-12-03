// Operational telemetry: no user names, payloads or session tokens are displayed.
const number=(value,digits=0)=>value==null?'—':Number(value).toLocaleString('pt-BR',{maximumFractionDigits:digits});
const ms=value=>value==null?'—':`${number(value,1)} ms`;
const memory=value=>value==null?'—':`${number(value/1048576,1)} MB`;
const duration=seconds=>`${Math.floor(seconds/3600)} h ${Math.floor(seconds%3600/60)} min`;
const safe=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const metric=(title,value,desc,tone='')=>`<article class="kpi perf-kpi"><div class="kpi-title">${safe(title)}</div><strong class="${tone}">${safe(value)}</strong><small>${safe(desc)}</small></article>`;
const meter=(label,value,max,sub)=>`<div class="perf-meter"><div><b>${safe(label)}</b><strong>${safe(max==null?(value==null?'—':number(value,1)+'%'):number(value)+'/'+number(max))}</strong></div><div class="perf-track"><span class="${value!=null&&value/(max||100)>=.85?'perf-high':''}" style="width:${value==null?0:Math.max(0,Math.min(100,value/(max||100)*100))}%"></span></div><small>${safe(sub)}</small></div>`;
export function browserPerformanceView(sample){
 if(!sample)return '';
 const names={api:'Consultar / salvar',state:'Estado da oficina',render:'Montar tela',refresh:'Atualizar tela',load:'Abrir aplicação',transfer:'Rede / tamanho recebido',longtask:'Tarefa longa do navegador',navigation:'Carregar documento'};
 const modes={desktop:'Desktop',mobile:'Celular',tv:'TV','3d':'3D',tab:'Aba'};
 return `<section class="panel perf-panel" aria-labelledby="browser-performance-title"><div class="panel-head"><h2 id="browser-performance-title">Desempenho desta aba</h2><span class="perf-pill">${number(sample.retained)} de ${number(sample.limit)} amostras</span></div>
 <p class="panel-copy">Janela de ${number(sample.window_seconds/60)} min · ${number(sample.observed_seconds)} s de observação. Dados locais desta aba, sem envio de nomes, conteúdos ou credenciais. A duração de montagem mede o JavaScript; a pintura visual e componentes carregados depois exigem conferência no navegador.</p>
 ${sample.truncated?'<p class="notice" role="status">Limite de amostras atingido. Os números representam os registros retidos.</p>':''}
 <div class="perf-table-wrap"><table><thead><tr><th>Operação</th><th>Contexto</th><th>Amostras</th><th>Média</th><th>p95</th><th>Maior</th><th>Falhas</th><th>Dados recebidos*</th></tr></thead><tbody>${sample.rows?.length?sample.rows.map(r=>`<tr><td>${safe(names[r.kind]||r.kind)}</td><td>${safe(r.label)} · ${safe(modes[r.mode]||r.mode)}</td><td>${number(r.count)}</td><td>${ms(r.mean_ms)}</td><td>${ms(r.p95_ms)}</td><td>${ms(r.max_ms)}</td><td>${number(r.errors)}</td><td>${r.bytes==null?'—':number(r.bytes/1024,1)+' KB'}</td></tr>`).join(''):'<tr><td colspan="8">Use as telas de operação, programação, 3D ou TV para coletar amostras nesta aba.</td></tr>'}</tbody></table></div>
 <p class="perf-foot">* Tamanho informado pelo navegador; cache ou proteção do navegador podem omiti-lo. “Rede” e “Consultar / salvar” observam partes do mesmo pedido e não devem ser somadas. As amostras não comprovam capacidade máxima de usuários.</p></section>`;
}
export function performanceView(m,local=null){
 const s=m.security, date=new Date(m.sampled_at).toLocaleTimeString('pt-BR',{hour:'2-digit',minute:'2-digit',second:'2-digit'});
 const cert=s.certificate||{};
 const certStatus=({valid:'Válido',warning:'Vence em breve',expired:'Vencido',not_yet_valid:'Ainda não válido',external:'Gerenciado pelo IIS',unavailable:'Não disponível'})[cert.status]||'Não disponível';
 const transport=s.transport==='iis'?'HTTPS configurado via IIS':s.transport==='tls'?'HTTPS direto configurado':'HTTP local';
 return `<div class="perf-top"><div><h2>Servidor em operação</h2><small>Última leitura ${safe(date)} · Em execução há ${safe(duration(m.uptime_seconds))}</small></div><span class="perf-pill">Janela móvel de 5 min</span></div>
 ${m.instance?`<section class="panel perf-panel"><h2>Instância que respondeu</h2><dl class="details perf-instance"><div><dt>Versão e estado</dt><dd>${safe(m.instance.version||'Não identificada')} · ${safe(m.instance.state)}</dd></div><div><dt>Código em execução</dt><dd>${safe(m.instance.code_root)}</dd></div><div><dt>Banco ativo</dt><dd>${safe(m.instance.database)}</dd></div><div><dt>Endereço e porta</dt><dd>${safe(m.instance.address)} · ${safe(m.instance.port)} · ${safe(transport)}</dd></div></dl><p class="panel-copy">Para conferir a última cópia e o ensaio da geração atual do banco, abra “Conferir instalação em execução” no PCM Server.</p></section>`:''}
 ${m.truncated?'<p class="notice">Volume acima do limite da amostra. Os números da janela representam apenas os registros retidos.</p>':''}
 <div class="perf-grid">
 ${metric('Usuários ativos',number(m.users_recent),'Contas autenticadas com atividade recente')}
 ${metric('Editores ativos',number(m.editors_recent),'Contas com envios operacionais bem-sucedidos')}
 ${metric('Tempo médio',ms(m.mean_ms),`${number(m.requests)} requisições API`)}
 ${metric('Tempo p95',ms(m.p95_ms),'95% das respostas até este tempo')}
 ${metric('Conflitos de edição',number(m.conflicts),'Respostas HTTP 409',m.conflicts?'negative':'')}
 ${metric('Banco ocupado',number(m.database_busy),'Bloqueios SQLite detectados',m.database_busy?'negative':'')}
 ${metric('Erros do servidor',number(m.errors_5xx),'HTTP 5xx · inclui banco ocupado',m.errors_5xx?'negative':'')}
 ${metric('Memória do PCM',memory(m.rss_bytes),'Processo Python, não RAM total do servidor')}
 </div><div class="perf-columns">
 <section class="panel perf-panel"><h2>Capacidade em tempo real</h2>
 ${meter('Conexões em processamento',m.connections,m.worker_limit,'Inclui conexões HTTP e recursos estáticos')}
 ${meter('CPU do processo',m.cpu_pct,null,'Média desde a última leitura · % dos núcleos lógicos')}
 <div class="perf-facts"><span>Requisições API em curso <b>${number(m.active_requests)}</b></span><span>Fila TCP configurada <b>${number(m.queue_limit)}</b></span><span>Conexões recusadas por lotação desde a inicialização <b>${number(m.rejected_total)}</b></span><span>Requisições API desde a inicialização <b>${number(m.requests_total)}</b></span><span>Interrupções sem resposta <b>${number(m.disconnects)}</b></span><span>Respostas 401/403 <b>${number(m.unauthorized)}</b></span></div></section>
 <section class="panel perf-panel"><h2>Rotas com maior tempo médio</h2><div class="perf-table-wrap"><table><thead><tr><th>Operação</th><th>Requisições</th><th>Tempo médio</th><th>p95</th><th>Maior</th><th>Falhas*</th></tr></thead><tbody>${m.slow_routes.length?m.slow_routes.map(r=>`<tr><td>${safe(r.route.replace('/api/',''))}</td><td>${number(r.count)}</td><td>${ms(r.mean_ms)}</td><td>${ms(r.p95_ms)}</td><td>${ms(r.max_ms)}</td><td>${number(r.errors)}</td></tr>`).join(''):'<tr><td colspan="6">Sem amostras suficientes.</td></tr>'}</tbody></table></div><small>* HTTP 5xx ou sem resposta.</small></section></div>
 ${browserPerformanceView(local)}
 <section class="panel perf-panel"><h2>Segurança e recuperação</h2><div class="perf-security">
 <div><small>Transporte</small><b>${safe(transport)}</b><span>Certificado e acesso externo devem ser validados pela TI.</span></div>
 <div><small>Certificado HTTPS</small><b class="${['warning','expired','not_yet_valid'].includes(cert.status)?'negative':''}">${safe(certStatus)}${cert.days_remaining!=null?' · '+number(cert.days_remaining)+' dias':''}</b><span>${cert.expires_at?'Vencimento: '+safe(new Date(cert.expires_at).toLocaleString('pt-BR'))+' · '+(cert.managed?'Teste PCM: renovação automática':'Renovação pela TI'):safe(cert.message||'Validade não verificada.')}</span></div>
 <div><small>Cookie de sessão</small><b>${s.secure_cookie?'Secure · HttpOnly · SameSite':'HttpOnly · SameSite'}</b><span>${s.secure_cookie?'Configuração Secure habilitada.':'Secure depende do HTTPS.'}</span></div>
 <div><small>Senhas</small><b>${safe(s.password_hash)}</b><span>Hash com salt individual, não reversível.</span></div>
 <div><small>Criptografia do banco e backups</small><b>Não verificada</b><span>Recomenda-se BitLocker e controle de acesso ao volume.</span></div>
 <div><small>Última cópia diária local encontrada</small><b>${s.latest_local_backup?safe(s.latest_local_backup.split('-').reverse().join('/')):'Nenhuma localizada'}</b><span>Presença de arquivo não comprova restauração.</span></div>
 </div></section><p class="perf-foot">Métricas em memória desta instância. Reiniciam com o serviço. Não representam usuários conectados por WebSocket nem teste de carga.</p>`;
}
