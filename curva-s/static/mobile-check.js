(function(){
 'use strict';
 var byId=function(id){return document.getElementById(id);};
 var rows=[]; var active=false;var changes=0;var connection=navigator.connection||navigator.mozConnection||navigator.webkitConnection;
 function networkState(event){if(event)changes++;var detail=(navigator.onLine?'Navegador indica conexão':'Navegador indica offline');if(connection&&connection.type)detail+=' · tipo '+connection.type;byId('network-state').textContent=detail+' · mudanças observadas: '+changes+' (não comprova acesso à LAN)';}
 window.addEventListener('online',networkState);window.addEventListener('offline',networkState);if(connection&&connection.addEventListener)connection.addEventListener('change',networkState);networkState();
 byId('origin').textContent=location.origin;
 byId('transport').textContent=location.protocol==='https:'?'HTTPS: a página abriu; a confiança depende da política do navegador.':'HTTP sem criptografia: use somente rede privada autorizada.';
 byId('summary').textContent='JavaScript do diagnóstico executado. Pronto para testar.';
 function add(name,ok,detail){
  var li=document.createElement('li');li.className=ok?'ok':'error';li.textContent=(ok?'OK':'FALHA')+' · '+name+' · '+detail;byId('results').appendChild(li);rows.push(li.textContent);
 }
 function probe(name,path,kind){
  var control=typeof AbortController==='function'?new AbortController():null;
  var start=Date.now(),timer;
  var opts={credentials:'omit',cache:'no-store',redirect:'error'};if(control)opts.signal=control.signal;
  var task=fetch(path,opts).then(function(r){
   var type=(r.headers.get('content-type')||'').split(';')[0];
   if(!r.ok||!kind.test(type))throw new Error('HTTP '+r.status+'; MIME '+type);
   return r.text().then(function(body){if(!body.length)throw new Error('Resposta vazia');if(path==='/healthz'&&JSON.parse(body).ok!==true)throw new Error('Healthz não confirmou PCM');return 'HTTP '+r.status+' · '+(Date.now()-start)+' ms';});
  });
  return Promise.race([task,new Promise(function(_,reject){timer=setTimeout(function(){if(control)control.abort();reject(new Error('Tempo limite'));},8000);})]).then(function(msg){add(name,true,msg);},function(e){add(name,false,e.message||String(e));}).then(function(){clearTimeout(timer);});
 }
 byId('run').addEventListener('click',function(){
  if(active)return;active=true;this.disabled=true;rows=[];byId('results').textContent='';byId('report').value='';byId('summary').textContent='Verificando…';
  add('HTML e JavaScript clássico',true,'Página e script executados');
  add('CSS aplicado',getComputedStyle(document.documentElement).getPropertyValue('--pcm-mobile-css').trim()==='loaded','Estilo do diagnóstico');
  add('Módulos JavaScript',window.pcmMobileModuleReady===true,'Módulo independente');
  var checks=[['API pública /healthz','/healthz',/^application\/json$/],['Página de entrada','/',/^text\/html$/],['Carregador','/boot.js',/^(application|text)\/javascript$/],['Aplicação','/app.js',/^(application|text)\/javascript$/],['Estilo principal','/style.css',/^text\/css$/]];
  if(typeof fetch!=='function'||typeof Promise!=='function'){add('Fetch/Promise',false,'Navegador incompatível');finish();return;}
  var chain=Promise.resolve();checks.forEach(function(c){chain=chain.then(function(){return probe(c[0],c[1],c[2]);});});chain.then(finish,finish);
 });
 function finish(){var fail=rows.filter(function(x){return x.indexOf('FALHA')===0;}).length;byId('summary').textContent=fail?fail+' verificações com falha. Envie o relatório à TI.':'Testes básicos aprovados. Login e execução integral ainda não foram verificados.';byId('report').value='PCM Mobile Check\n'+new Date().toISOString()+'\n'+location.origin+'\n'+rows.join('\n')+'\n'+byId('network-state').textContent+'\n'+byId('summary').textContent;active=false;byId('run').disabled=false;}
 byId('copy').addEventListener('click',function(){var area=byId('report');area.focus();area.select();if(navigator.clipboard&&window.isSecureContext){navigator.clipboard.writeText(area.value).catch(function(){byId('summary').textContent='Selecione e copie o relatório manualmente.';});}else{try{if(!document.execCommand('copy'))throw new Error();}catch(e){byId('summary').textContent='Selecione e copie o relatório manualmente.';}}});
})();
