"""PCM-only connection metadata. No capture of packets, payloads or credentials.
Read-only client diagnosis; no firewall changes, scans or subprocesses.
"""
import collections
import datetime as dt
import ipaddress
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import time
from urllib.parse import urlsplit

MAX_BYTES=256*1024
COPIES=3
KINDS={'server_started','tcp_accepted','worker_rejected','tls_ok','tls_failed','tls_timeout','tls_disconnected','http_response','network_denied'}

def log_path(db):
    return Path(db).resolve().parent/'logs'/(Path(db).name+'.connections.jsonl')

class ConnectionLog:
    def __init__(self,db):
        self.path=log_path(db)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        self.logger=logging.Logger('pcm.connections',logging.INFO)
        handler=RotatingFileHandler(self.path,maxBytes=MAX_BYTES,backupCount=COPIES,encoding='utf-8')
        handler.setFormatter(logging.Formatter('%(message)s'))
        self.logger.addHandler(handler)
    def record(self,kind,ip=None,code=None):
        if kind not in KINDS: return
        try:
            row={'time':time.time(),'kind':kind}
            if ip is not None: row['ip']=str(ipaddress.ip_address(ip))
            if code is not None: row['code']=int(code)
            self.logger.info(json.dumps(row,separators=(',',':')))
        except (OSError,ValueError,TypeError):
            pass # telemetry must not prevent serving the application
    def close(self):
        for handler in self.logger.handlers[:]:
            handler.close(); self.logger.removeHandler(handler)

def events(db,since,ip):
    """Bounded rotating history; never exposes unrelated client IPs."""
    path=log_path(db); ip=str(ipaddress.ip_address(ip)); found=[]; oldest=None; newest=None; errors=[]; starts=[]
    for f in [Path(str(path)+f'.{i}') for i in range(COPIES,0,-1)]+[path]:
        try:
            with f.open('rb') as stream: data=stream.read(MAX_BYTES+4096)
        except FileNotFoundError: continue
        except OSError: errors.append(f.name); continue
        for line in data.splitlines():
            try:
                row=json.loads(line); stamp=float(row['time']); kind=row['kind']
                if kind not in KINDS: continue
                oldest=stamp if oldest is None else min(oldest,stamp)
                newest=stamp if newest is None else max(newest,stamp)
                if kind=='server_started': starts.append(stamp)
                if stamp>=since and row.get('ip')==ip: found.append(row)
            except (ValueError,TypeError,KeyError): continue
    return sorted(found,key=lambda r:r['time']),oldest,newest,errors,starts

def classify(rows,mode,covered):
    kinds=collections.Counter(r['kind'] for r in rows)
    if kinds['network_denied']: return 'O PCM recebeu requisição, mas registrou rede não autorizada (403). Confira a política de acesso.'
    if kinds['http_response']: return 'Há resposta HTTP registrada para este IP. Confira o código e o horário; investigue o navegador ou retorno da rede.'
    if kinds['tls_ok']: return 'TCP e TLS chegaram ao PCM; nenhuma resposta HTTP foi registrada no período. Confira o navegador e o caminho de retorno.'
    if kinds['tls_failed'] or kinds['tls_timeout'] or kinds['tls_disconnected']: return 'TCP chegou ao PCM, mas houve falha, timeout ou desconexão durante TLS. Isso não prova erro de certificado.'
    if kinds['worker_rejected']: return 'TCP chegou ao PCM, mas o limite de conexões simultâneas foi atingido.'
    if kinds['tcp_accepted']: return 'TCP chegou ao PCM; ainda não há confirmação de TLS/HTTP. Aguarde a conclusão e atualize.'
    if mode=='iis': return 'Sem evento HTTP para este IP no backend. TCP/TLS terminam no IIS; consulte os logs do IIS e firewall. O proxy pode apresentar outro IP.'
    if not covered: return 'Não há evidência suficiente: histórico ausente, incompleto ou servidor sem instrumentação. Confirme a versão ativa e reinicie a observação.'
    return 'Nenhuma conexão deste IP foi registrada no período observado. Verifique rota, VLAN, ACL, firewall local, IP de origem ou NAT; ausência no log não prova bloqueio.'

def policy_info(db,ip):
    from network_security import read_policy
    path=Path(db).resolve().parent/'logs'/'security-policy.json'
    try:
        networks,_,_=read_policy(path)
        if not networks: return 'Sem lista CIDR restritiva configurada no PCM (ou arquivo ausente).'
        addr=ipaddress.ip_address(ip); permitted=any(addr in n for n in networks)
        return ('IP incluído' if permitted else 'IP NÃO incluído')+' na lista CIDR configurada: '+', '.join(map(str,networks))+'. Política em disco; mudanças podem exigir reinício.'
    except (ValueError,OSError): return 'Política não legível ou inválida.'

def firewall_info(ip,port,dest):
    """Optional existing default Windows firewall log, never enable logging or request elevation."""
    if os.name!='nt': return 'Log do Firewall Windows não aplicável neste ambiente.'
    root=os.environ.get('SystemRoot')
    if not root: return 'SystemRoot indisponível.'
    path=Path(root)/'System32'/'LogFiles'/'Firewall'/'pfirewall.log'
    try:
        with path.open('rb') as stream:
            header=stream.read(8192).decode('ascii','replace')
            stream.seek(0,2); stream.seek(max(0,stream.tell()-MAX_BYTES)); tail=stream.read(MAX_BYTES).decode('ascii','replace')
    except OSError: return 'Log padrão do firewall inexistente ou sem permissão. Nenhuma regra foi consultada ou alterada.'
    fields=[]
    for line in header.splitlines():
        if line.startswith('#Fields:'): fields=line.split()[1:]
    required={'date','time','action','protocol','src-ip','dst-ip','dst-port'}
    if not required.issubset(fields): return 'Formato do log padrão não reconhecido; consulte a TI.'
    matches=[]
    for line in tail.splitlines():
        if line.startswith('#Fields:'): fields=line.split()[1:]; continue
        if not line or line.startswith('#') or not required.issubset(fields): continue
        row=dict(zip(fields,line.split()))
        if row.get('protocol')=='TCP' and row.get('src-ip')==ip and row.get('dst-ip')==dest and row.get('dst-port')==str(port):
            matches.append(' '.join(row.get(k,'?') for k in ('date','time','action','protocol')))
    return 'Log padrão legível (trecho final, horários do arquivo, não necessariamente da observação). '+('\n'+'\n'.join(matches[-10:]) if matches else 'Sem correspondências no trecho; não prova ausência de bloqueio.')

def report(c,ip,since,prefix='',notebook=''):
    ip=str(ipaddress.IPv4Address(ip)); origin=c['origin']; mode=c['mode']; dest=urlsplit(origin).hostname or ''
    port=urlsplit(origin).port or (80 if urlsplit(origin).scheme=='http' else 443)
    rows,oldest,newest,errors,starts=events(c['db'],since,ip)
    # Evidence that instrumentation was already running and that history spans the observation.
    covered=oldest is not None and oldest<=since and any(s<=since for s in starts) and not errors
    counts=collections.Counter(r['kind'] for r in rows)
    stamp=lambda s:dt.datetime.fromtimestamp(s,dt.timezone.utc).astimezone().strftime('%Y-%m-%d %H:%M:%S %z')
    lines=['PCM | Diagnóstico de acesso móvel',f'Período: {stamp(since)} até {stamp(time.time())}',f'Modo: {mode} | URL: {origin}',f'Bind local: {c["bind"]}:{c["port"]}',f'Android informado: {ip}',f'Histórico de conexão: {"legível" if oldest is not None and not errors else "ausente/incompleto"}',f'Cobertura histórica desde início: {"sim" if covered else "não confirmada"}',f'Último evento geral: {stamp(newest) if newest is not None else "indisponível"}']
    if prefix:
        network=ipaddress.IPv4Network(f'{ip}/{prefix}',strict=False); lines.append(f'Sub-rede Android (prefixo informado): {network}')
        if notebook:
            nb=ipaddress.IPv4Address(notebook); lines.append(f'Notebook {nb}: {"dentro" if nb in network else "fora"} da sub-rede informada do Android. Não prova igualdade de VLAN ou permissões.')
    elif notebook: lines.append(f'Notebook: {ipaddress.IPv4Address(notebook)} (sem prefixo, não é possível comparar sub-redes).')
    try:
        state=json.loads((Path(c['db']).parent/'corporate'/'state.json').read_text(encoding='utf-8'))
        age=time.time()-float(state['heartbeat'])
        live=0<=age<=20 and state.get('status')=='Online'
        lines.append('Supervisor: '+('Online (heartbeat recente)' if live else 'estado não confirmado ou heartbeat antigo')+' | versão '+str(state.get('version','?')))
    except (OSError,ValueError,KeyError,TypeError):
        lines.append('Supervisor: estado não disponível. Confirme se o servidor está em execução.')
    lines+=['','Política PCM: '+policy_info(c['db'],ip),'','Eventos observados (somente IP informado):']
    for kind in sorted(KINDS-{'server_started'}): lines.append(f'  {kind}: {counts[kind]}')
    lines+=['','Conclusão: '+classify(rows,mode,covered),'','Últimos eventos:']
    for row in rows[-30:]: lines.append(f'  {stamp(row["time"])} | {row["kind"]}'+(f' | HTTP {row["code"]}' if 'code' in row else ''))
    lines+=['','Firewall: '+firewall_info(ip,port,dest),'','Apenas metadados do próprio PCM. Não há captura de pacotes ou alteração de regras. /healthz não aplica a lista CIDR do PCM: teste também a página inicial. Em IIS, TCP/TLS pertencem ao proxy. NAT, logs rotacionados, IP incorreto ou servidor parado podem limitar o diagnóstico.']
    return '\n'.join(lines)

def show(parent,config):
    import tkinter as tk
    import queue, threading, webbrowser
    from tkinter import ttk,filedialog,messagebox
    import pcm_install as p
    cfg=Path(config or p.config_path()); win=tk.Toplevel(parent); win.title('PCM Connect | Conectar dispositivos'); win.geometry('880x740'); win.minsize(600,480)
    frame=ttk.Frame(win,padding=12); frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='PCM Connect · Conectar dispositivos',font=('Segoe UI',17,'bold')).pack(anchor='w')
    ttk.Label(frame,text='1. Confira o endereço e teste o servidor. 2. Abra Mobile Check no dispositivo (QR ou URL). 3. Informe seu IPv4 e observe as conexões. Exporte o relatório para a TI.',wraplength=650).pack(anchor='w',pady=6)
    fields=ttk.Frame(frame); fields.pack(fill='x'); ip=tk.StringVar(); prefix=tk.StringVar(); notebook=tk.StringVar(); device=tk.StringVar(value='Celular')
    ttk.Label(fields,text='Dispositivo').grid(row=0,column=3,sticky='w',padx=3); ttk.Combobox(fields,textvariable=device,values=('Celular','Computador','Televisão'),state='readonly',width=14).grid(row=1,column=3,sticky='w',padx=3)
    for col,(label,var,width) in enumerate([('IPv4 dispositivo',ip,18),('Prefixo (opcional)',prefix,12),('IPv4 notebook (opcional)',notebook,18)]):
        ttk.Label(fields,text=label).grid(row=0,column=col,sticky='w',padx=3); ttk.Entry(fields,textvariable=var,width=width).grid(row=1,column=col,sticky='w',padx=3)
    url=tk.StringVar(value=''); ttk.Label(frame,textvariable=url,wraplength=760).pack(anchor='w',pady=6)
    try: url.set(p.read_config(cfg,cfg.parent)['origin'].rstrip('/')+'/mobile-check')
    except Exception: pass
    controls=ttk.Frame(frame); controls.pack(fill='x'); status=tk.StringVar(value='Aguardando início'); ttk.Label(frame,textvariable=status).pack(anchor='w')
    text=tk.Text(frame,wrap='word',font=('Consolas',10),state='disabled'); text.pack(fill='both',expand=True,pady=8)
    since=None; session=None; current=''; job=None; local=''; observing=''; busy=False
    def paint():
        nonlocal current
        current='\n\n'.join(x for x in (local,observing) if x)
        text.configure(state='normal');text.delete('1.0','end');text.insert('1.0',current);text.configure(state='disabled')
    def render():
        nonlocal observing
        if session is None:return
        c,addr,pre,nb=session
        try: observing=report(c,addr,since,pre,nb).replace('Android informado:',device.get()+' informado:')
        except Exception as e: observing='Falha ao ler diagnóstico: '+str(e)
        paint()
    def tick():
        nonlocal job
        job=None; render()
        left=max(0,90-int(time.time()-since)); status.set(f'Observando: {left}s restantes' if left else 'Observação concluída. Atualize se necessário.')
        if left:job=win.after(5000,tick)
    def start():
        nonlocal since,session,job
        try:
            c=p.read_config(cfg,cfg.parent); addr=str(ipaddress.IPv4Address(ip.get().strip()));pre=prefix.get().strip();nb=notebook.get().strip()
            if pre: ipaddress.IPv4Network(f'{addr}/{pre}',strict=False)
            if nb: ipaddress.IPv4Address(nb)
        except Exception as e: messagebox.showerror('PCM',str(e),parent=win);return
        if job is not None:win.after_cancel(job)
        since=time.time(); session=(c,addr,pre,nb); url.set(c['origin'].rstrip('/')+'/mobile-check');tick()
    def save():
        if not current:return
        f=filedialog.asksaveasfilename(parent=win,defaultextension='.txt',initialfile='PCM-diagnostico-movel.txt',filetypes=[('Texto','*.txt')])
        if f:
            try:Path(f).write_text(current,encoding='utf-8')
            except OSError as e:messagebox.showerror('PCM',str(e),parent=win)
    def close():
        if job is not None:win.after_cancel(job)
        win.destroy()
    def copy_url():
        if url.get():win.clipboard_clear();win.clipboard_append(url.get())
    def local_test():
        nonlocal busy
        if busy:return
        try: c=p.read_config(cfg,cfg.parent)
        except Exception as e: messagebox.showerror('PCM',str(e),parent=win);return
        url.set(c['origin'].rstrip('/')+'/mobile-check'); busy=True
        result=queue.Queue(); local_status.set('Testando endereço configurado…')
        def work():
            import network_diagnostics as nd
            try:
                root=Path(__file__).resolve().parent
                rows=nd.probe_origin(c['origin'],['index.html','mobile-check.html','mobile-check.js','mobile-check.css','mobile-module.js'],root,'Servidor',cert=c.get('tls_cert') if c['mode']=='direct' else None)
                if c['mode']=='iis': rows+=nd.probe_origin('http://127.0.0.1:'+str(c['port']),['index.html'],root,'Backend IIS')
                result.put(nd.format_report(rows))
            except Exception as e:result.put('Erro no teste local: '+str(e))
        def poll():
            nonlocal local,busy
            try: local=result.get_nowait()
            except queue.Empty:win.after(150,poll);return
            busy=False;local_status.set('Teste local concluído; não comprova acesso remoto.');paint()
        threading.Thread(target=work,daemon=True).start();win.after(150,poll)
    def qr():
        if not url.get():messagebox.showinfo('PCM','Configure a hospedagem primeiro.',parent=win);return
        try:
            import qrcode
            matrix=qrcode.QRCode(border=4,box_size=1);matrix.add_data(url.get());matrix.make(fit=True);cells=matrix.get_matrix()
            child=tk.Toplevel(win);child.title('PCM | Escanear no dispositivo');scale=max(3,320//len(cells));size=len(cells)*scale
            canvas=tk.Canvas(child,width=size,height=size,bg='white',highlightthickness=0);canvas.pack(padx=12,pady=12)
            for y,row in enumerate(cells):
                for x,on in enumerate(row):
                    if on:canvas.create_rectangle(x*scale,y*scale,(x+1)*scale,(y+1)*scale,fill='black',outline='')
            ttk.Label(child,text=url.get(),wraplength=350).pack(padx=12,pady=6)
        except Exception as e:messagebox.showerror('QR Code',str(e),parent=win)
    toolbar=ttk.Frame(frame);toolbar.pack(fill='x',before=controls,pady=4)
    local_status=tk.StringVar(value='Teste local ainda não executado.')
    for title,fn in [('Testar servidor',local_test),('QR Code',qr),('Certificados HTTPS',lambda:__import__('certificate_center').show(win,cfg,can_edit=lambda:False)),('Abrir Mobile Check',lambda:webbrowser.open(url.get()) if url.get() else None)]:ttk.Button(toolbar,text=title,command=fn).pack(side='left',padx=3)
    ttk.Label(frame,textvariable=local_status,wraplength=760).pack(anchor='w',before=controls)
    for title,fn in [('Iniciar observação (90s)',start),('Atualizar',render),('Copiar endereço',copy_url),('Exportar',save)]:ttk.Button(controls,text=title,command=fn).pack(side='left',padx=2)
    win.protocol('WM_DELETE_WINDOW',close)
