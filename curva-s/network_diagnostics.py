"""Read-only application diagnostics. Only the configured PCM endpoints are contacted.
No shell, credential capture, port scanning, trust-store or firewall changes.
"""
import concurrent.futures as cf
import datetime as dt
import gzip
import hashlib
import http.client
import json
import platform
import re
import socket
import ssl
import sys
from pathlib import Path
from urllib.parse import urlsplit

import static_delivery

LIMIT=8*1024*1024
TIMEOUT=4
JS_MIME={'application/javascript','text/javascript'}


def item(scope, test, status, detail):
    return dict(scope=scope,test=test,status=status,detail=str(detail))


def endpoint(origin):
    u=urlsplit(origin)
    if u.scheme not in ('http','https') or not u.hostname or u.username or u.password or u.path not in ('','/') or u.query or u.fragment:
        raise ValueError('Origem inválida.')
    if u.scheme=='http' and u.hostname!='127.0.0.1':
        from hosting_manager import private_ipv4
        private_ipv4(u.hostname)
    return u


def packaged_version():
    import update_center
    return update_center.packaged_version()

def request(origin, path, ctx=None, expected=None, encoding='identity'):
    u=endpoint(origin)
    conn=(http.client.HTTPSConnection(u.hostname,u.port or 443,context=ctx,timeout=TIMEOUT)
          if u.scheme=='https' else http.client.HTTPConnection(u.hostname,u.port or 80,timeout=TIMEOUT))
    try:
        conn.connect()
        if expected is not None and conn.sock.getpeercert(binary_form=True)!=expected:
            raise ssl.SSLError('Certificado apresentado difere do PEM configurado.')
        conn.request('GET',path,headers={'Accept-Encoding':encoding,'Cache-Control':'no-cache','User-Agent':'PCM-Diagnostico/'+packaged_version()})
        r=conn.getresponse(); data=r.read(LIMIT+1)
        if len(data)>LIMIT: raise ValueError('Resposta excede limite de diagnóstico.')
        length=r.getheader('Content-Length')
        if length is not None and int(length)!=len(data): raise ValueError('Content-Length incorreto.')
        cod=r.getheader('Content-Encoding','identity').lower()
        if cod=='gzip':
            import io
            with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream: data=stream.read(LIMIT+1)
            if len(data)>LIMIT: raise ValueError('Resposta descomprimida excede limite.')
        elif cod!='identity': raise ValueError('Content-Encoding inesperado: '+cod)
        return r.status,r.getheader('Content-Type','').split(';')[0].lower(),cod,data
    finally: conn.close()


def pin_context(cert):
    pem=re.search(r'-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----',Path(cert).read_text(encoding='ascii'),re.S)
    if pem is None: raise ValueError('PEM inválido.')
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    ctx.load_verify_locations(cadata=pem.group())
    return ctx,ssl.PEM_cert_to_DER_cert(pem.group())


def error_text(e):
    if isinstance(e,ssl.SSLCertVerificationError): return 'TLS não validado: '+str(e.verify_message)
    if isinstance(e,(TimeoutError,socket.timeout)): return 'Tempo limite; confira serviço, rota e regras de rede autorizadas.'
    if isinstance(e,ConnectionRefusedError): return 'Conexão recusada; confira se o serviço está em execução.'
    return f'{type(e).__name__}: {e}'


def inspect_assets(root):
    static=Path(root)/'static'; files=['index.html','mobile-check.html','boot.js','app.js']
    files+=sorted(p.name for p in static.iterdir() if p.suffix in ('.js','.css') and p.name not in files)
    # Literal references from the boot loader and modules; no execution or remote fetching.
    for name in list(files):
        p=static/name
        if not p.is_file(): continue
        if p.suffix not in ('.js','.html'): continue
        for ref in re.findall(r'''["'](/[-a-zA-Z0-9_]+\.(?:js|css))(?:\?[^"']*)?["']''',p.read_text(encoding='utf-8')):
            if ref[1:] not in files: files.append(ref[1:])
    return files


def asset_probe(origin,name,local,ctx=None,expected=None,encoding='identity'):
    route='/' if name=='index.html' else '/mobile-check' if name=='mobile-check.html' else '/'+name
    status,mime,cod,data=request(origin,route,ctx,expected,encoding)
    if status!=200: raise ValueError(f'HTTP {status}')
    valid=JS_MIME if name.endswith('.js') else {'text/css'} if name.endswith('.css') else {'text/html'}
    if mime not in valid: raise ValueError(f'MIME incorreto: {mime or "ausente"}')
    if not data: raise ValueError('Resposta vazia.')
    if local is not None and hashlib.sha256(data).digest()!=hashlib.sha256(local).digest():
        raise ValueError('Conteúdo diverge do arquivo da versão local (cache, proxy ou outra versão).')
    return f'HTTP 200 • {mime} • {cod} • {len(data)} bytes • conteúdo conferido' if local is not None else f'HTTP 200 • {mime} • {cod} • {len(data)} bytes'


def probe_origin(origin, files, root, scope, cert=None, compare=True):
    rows=[]; ctx=None; expected=None
    u=endpoint(origin)
    if u.scheme=='https': ctx=ssl.create_default_context(); ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    try:
        result=request(origin,'/healthz',ctx)
        if u.scheme=='https': rows.append(item(scope,'Confiança TLS do Python/SO','OK','Cadeia e identidade verificadas. O navegador pode usar política de confiança diferente.'))
    except ssl.SSLCertVerificationError as e:
        rows.append(item(scope,'Confiança TLS do Python/SO','ERRO',error_text(e)))
        if not cert: return rows
        try:
            ctx,expected=pin_context(cert); result=request(origin,'/healthz',ctx,expected)
            rows.append(item(scope,'TLS com PEM configurado','OK','PEM exato e identidade do servidor validados somente para diagnóstico. Não altera a confiança do navegador.'))
        except Exception as exc:
            rows.append(item(scope,'TLS com PEM configurado','ERRO',error_text(exc))); return rows
    except Exception as e:
        rows.append(item(scope,'Conexão','ERRO',error_text(e))); return rows
    try:
        status,mime,cod,data=result
        if status!=200 or mime!='application/json' or json.loads(data).get('ok') is not True: raise ValueError(f'Healthz não confirmou PCM (HTTP {status}).')
        rows.append(item(scope,'Healthz','OK','PCM respondeu corretamente.'))
    except Exception as e:
        rows.append(item(scope,'Healthz','ERRO',error_text(e))); return rows
    # No login, cookies, tokens or credentials are sent. No redirects followed.
    # O servidor reescreve as referências com a versão de build; compara com essa mesma representação.
    build=static_delivery.build_id(Path(root)/'static') if compare else ''
    def expected_bytes(path):
        return static_delivery.representation(path,'',build)[0]
    def check(name):
        try:
            path=Path(root)/'static'/name
            local=expected_bytes(path) if compare and path.is_file() else None
            return item(scope,name,'OK',asset_probe(origin,name,local,ctx,expected))
        except Exception as e: return item(scope,name,'ERRO',error_text(e))
    with cf.ThreadPoolExecutor(max_workers=4) as pool: rows.extend(pool.map(check,files))
    for name in ('boot.js','app.js','style.css'):
        try:
            local=expected_bytes(Path(root)/'static'/name) if compare else None
            rows.append(item(scope,name+' (gzip)','OK',asset_probe(origin,name,local,ctx,expected,'gzip')))
        except Exception as e: rows.append(item(scope,name+' (gzip)','ERRO',error_text(e)))
    return rows


def diagnose(root, config=None):
    import pcm_install as p
    import certificate_lifecycle as life
    import corporate_setup as setup
    import update_center
    root=Path(root).resolve(); config=Path(config or p.config_path()); rows=[]
    def add(test,status,detail): rows.append(item('Local',test,status,detail))
    add('Python','OK' if sys.version_info>=(3,11) else 'ERRO',platform.python_version())
    try: add('Versão ativa','OK',str(update_center.active(root)))
    except Exception as e: add('Versão ativa','ERRO',error_text(e))
    try:
        release=json.loads((root/'release.json').read_text()); add('Versão dos arquivos','OK',release['version'])
        files=inspect_assets(root)
        for name in files:
            f=root/'static'/name
            if not f.is_file() or f.stat().st_size==0: add(name,'ERRO','Arquivo ausente ou vazio.')
        add('Inventário estático','OK' if not any(r['status']=='ERRO' and r['test'] in files for r in rows) else 'ERRO',f'{len(files)} arquivos identificados.')
    except Exception as e: add('Inventário estático','ERRO',error_text(e)); files=['index.html','mobile-check.html','boot.js','app.js']
    try: c=p.read_config(config,config.parent)
    except Exception as e: add('Configuração','ERRO',error_text(e)); return rows
    add('Configuração','OK',c['mode']+' • '+c['origin'])
    db=Path(c['db']); add('Banco configurado','OK' if db.is_file() else 'ERRO',str(db))
    try:
        ips=setup.detect_ips(); add('IPv4 local','OK' if c['mode']=='iis' or c['bind'] in ips else 'ATENÇÃO',', '.join(ips) or 'Nenhum IPv4 elegível detectado.')
    except Exception as e: add('IPv4 local','ATENÇÃO',error_text(e))
    add('Políticas do Windows','INFO','Não são testadas executando terminais bloqueados. Consulte a TI para firewall, AppLocker/WDAC e regras de rede.')
    if c['mode']=='direct':
        info=life.certificate_info(c); add('Certificado configurado','OK' if info.get('status')=='valid' else 'ATENÇÃO',life.describe(info))
        rows.extend(probe_origin(c['origin'],files,root,'Direct',cert=c.get('tls_cert')))
    elif c['mode']=='http':
        add('Transporte','ATENÇÃO','HTTP operacional sem criptografia; restrito a rede privada.')
        rows.extend(probe_origin(c['origin'],files,root,'Direct HTTP'))
    else:
        rows.extend(probe_origin('http://127.0.0.1:'+str(c['port']),files,root,'Backend IIS'))
        rows.extend(probe_origin(c['origin'],files,root,'IIS público'))
    return rows


def format_report(rows):
    counts={s:sum(r['status']==s for r in rows) for s in ('OK','ERRO','ATENÇÃO','INFO')}
    return 'PCM | Diagnóstico de comunicação — '+dt.datetime.now(dt.timezone.utc).isoformat()+'\n'+', '.join(f'{k}: {v}' for k,v in counts.items())+'\n\n'+'\n'.join(f'[{r["status"]}] {r["scope"]} / {r["test"]}\n{r["detail"]}\n' for r in rows)+'\nOs testes do servidor não substituem os testes do navegador remoto. Nenhuma política de segurança foi alterada.\n'


def log_tail(config=None):
    import pcm_install as p
    path=Path(config or p.config_path()); c=p.read_config(path,path.parent)
    folder=Path(c['db']).parent/'corporate'
    result=[]
    for f in (folder/'startup.log',folder/'supervisor.log',folder/'child.log',path.parent.parent/'logs'/'launcher.log'):
        try:
            with f.open('rb') as stream:
                stream.seek(max(0,f.stat().st_size-32000)); content=stream.read(32000).decode('utf-8',errors='replace')
            result.append(f'--- {f.name} ---\n'+content)
        except OSError: result.append(f'--- {f.name}: indisponível ---')
    return '\n\n'.join(result)


def show(parent,root,config,standalone=False):
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    import queue,threading
    window=parent if standalone else tk.Toplevel(parent); window.title('PCM | Central de diagnóstico'); window.geometry('900x680'); window.minsize(620,420)
    frame=ttk.Frame(window,padding=12); frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='Diagnóstico de comunicação e arquivos',font=('Segoe UI',17,'bold')).pack(anchor='w')
    ttk.Label(frame,text='Somente o PCM configurado. Nenhuma alteração de rede ou certificado.').pack(anchor='w',pady=(4,8))
    bar=ttk.Frame(frame); bar.pack(fill='x'); state=tk.StringVar(value='Pronto'); ttk.Label(bar,textvariable=state).pack(side='right')
    content=ttk.Frame(frame); content.pack(fill='both',expand=True,pady=8)
    text=tk.Text(content,wrap='word',font=('Consolas',10),state='disabled'); scroll=ttk.Scrollbar(content,command=text.yview); text.configure(yscrollcommand=scroll.set); scroll.pack(side='right',fill='y'); text.pack(fill='both',expand=True)
    report=''; busy=False; results=queue.Queue()
    def display(value):
        text.configure(state='normal'); text.delete('1.0','end'); text.insert('1.0',value); text.configure(state='disabled')
    def run():
        nonlocal busy
        if busy:return
        busy=True; state.set('Testando…'); run_button.configure(state='disabled'); save_button.configure(state='disabled'); logs_button.configure(state='disabled')
        def worker():
            try: results.put(format_report(diagnose(root,config)))
            except Exception as e: results.put('Falha de diagnóstico: '+error_text(e))
        threading.Thread(target=worker,daemon=True).start()
        def poll():
            nonlocal busy,report
            try: report=results.get_nowait()
            except queue.Empty: window.after(150,poll); return
            busy=False; state.set('Concluído'); display(report); run_button.configure(state='normal'); save_button.configure(state='normal'); logs_button.configure(state='normal')
        window.after(150,poll)
    def save():
        if not report:return
        p=filedialog.asksaveasfilename(parent=window,defaultextension='.txt',initialfile='PCM-diagnostico.txt',filetypes=[('Texto','*.txt')]);
        if p:
            try: Path(p).write_text(report,encoding='utf-8')
            except OSError as e: messagebox.showerror('PCM',str(e),parent=window)
    def logs():
        try: display('Logs locais (podem conter informações internas). Não incluídos na exportação.\n\n'+log_tail(config))
        except Exception as e: messagebox.showerror('PCM',str(e),parent=window)
    run_button=ttk.Button(bar,text='Executar testes',command=run); run_button.pack(side='left',padx=3)
    save_button=ttk.Button(bar,text='Exportar diagnóstico',command=save,state='disabled'); save_button.pack(side='left',padx=3)
    logs_button=ttk.Button(bar,text='Logs recentes',command=logs); logs_button.pack(side='left',padx=3)
    ttk.Button(bar,text='Ver relatório',command=lambda:display(report)).pack(side='left',padx=3)
    ttk.Button(frame,text='PCM Connect / Conectar dispositivos',command=lambda:__import__('mobile_diagnostics').show(window,config)).pack(anchor='w',pady=3)
    if not standalone:
        window.after_idle(lambda:__import__('corporate_server').present_window(window))
    window.after(100,run)
