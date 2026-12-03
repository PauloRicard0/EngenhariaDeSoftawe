"""Assistente local; não eleva privilégios, não altera firewall ou certificados."""
import ipaddress, json, os, socket, ssl, sys, tempfile
from pathlib import Path
from urllib.parse import urlsplit
from deployment import operational_origin
import storage
import server_policy as policy
import onedrive_support as od


def resolve_path(value, root):
    p = Path(value).expanduser()
    return (p if p.is_absolute() else Path(root)/p).resolve()


def synced_path(path):
    p = Path(path).resolve()
    if any(part.casefold().startswith('onedrive') for part in p.parts):
        return True
    for key in ('OneDrive','OneDriveCommercial','OneDriveConsumer'):
        if os.environ.get(key) and p.is_relative_to(Path(os.environ[key]).resolve()):
            return True
    return False


def detect_ips():
    ips=set()
    try:
        for a in socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET):
            ips.add(a[4][0])
    except OSError: pass
    # UDP connect chooses a local route; no packet is sent.
    try:
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
            s.connect(('192.0.2.1',9)); ips.add(s.getsockname()[0])
    except OSError: pass
    available = []
    for value in sorted(ips):
        address = ipaddress.ip_address(value)
        if address.is_loopback or address.is_unspecified or address.is_link_local:
            continue
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
                probe.bind((value, 0))
        except OSError:
            continue
        available.append(value)
    return available


def local_replica_default():
    p=(od.local_database_default().resolve().parent.parent/'replicas').resolve()
    if synced_path(p): raise ValueError('Selecione uma pasta de backup local não sincronizada.')
    return p

def validate_replica_destination(value, db):
    """Validate an explicitly chosen existing folder without silently creating a fallback."""
    if not value or not str(value).strip():
        raise ValueError('Selecione explicitamente a pasta de destino dos backups.')
    folder=Path(value).expanduser().resolve()
    if not folder.is_dir(): raise ValueError('Pasta de backup inexistente ou inacessível: '+str(folder))
    if folder.is_relative_to(Path(db).resolve().parent):
        raise ValueError('Destino dos backups deve ficar fora da pasta do banco operacional.')
    with tempfile.NamedTemporaryFile(prefix='.pcm-diagnostico-',dir=folder): pass
    return str(folder)


def defaults(root):
    return dict(**policy.DEFAULTS, approved_by_it=False, mode='direct', origin='',bind='',port=8081,db='dados/oficina.sqlite3',tls_cert='',tls_key='',replica='',hourly_retention=48,backup_retention=30)


def normalize(raw,root):
    c=policy.normalize(raw)
    for k in ('db','tls_cert','tls_key','replica','replica_secondary'):
        if str(c.get(k,'')).strip(): c[k]=str(resolve_path(c[k],root))
        else: c[k]=''
    for k in ('port','hourly_retention','backup_retention'):
        v=c.get(k,{'hourly_retention':48,'backup_retention':30}.get(k))
        if isinstance(v,bool) or not isinstance(v,(str,int)): raise ValueError('Valor inteiro inválido: '+k)
        c[k]=int(v)
    if c['mode']=='iis': c['bind']='127.0.0.1'
    return c


def diagnostics(raw,root):
    rows=[]
    def check(name,fn):
        try: rows.append((name,'OK',str(fn() or 'Verificado')))
        except Exception as e: rows.append((name,'ERRO',str(e)))
    def require(cond,msg):
        if not cond: raise ValueError(msg)
    def config_check():
        require(raw.get('mode') in ('direct','iis','http'),'Selecione HTTPS direto, IIS ou HTTP privado.')
        c=normalize(raw,root)
        require(1<=c['port']<=65535,'Porta inválida.')
        require(all(1<=c[k]<=1000 for k in ('hourly_retention','backup_retention')),'Retenção entre 1 e 1000.')
        origin=operational_origin(c['origin'],c['mode'],c['bind'])
        if c['mode'] in ('direct','http'): require((urlsplit(origin).port or (80 if c['mode']=='http' else 443))==c['port'],'A porta da URL deve ser igual à porta do servidor.')
        return origin
    def database():
        require(bool(raw.get('db')),'Selecione o arquivo existente.')
        p=resolve_path(raw['db'],root)
        require(p.is_file(),'Banco não encontrado: '+str(p))
        require(not synced_path(p),'Banco em OneDrive. Transfira para disco local não sincronizado, com servidor parado.')
        if os.name=='nt':
            import ctypes
            require(ctypes.windll.kernel32.GetDriveTypeW(p.anchor)==3,'Banco precisa estar em disco local fixo.')
        with storage.readonly(p) as db:
            storage.verify_database(db)
            require(db.execute('PRAGMA user_version').fetchone()[0]==storage.SCHEMA_VERSION,'Esquema incompatível. Use Gerenciador de instalação → Iniciar projeto a partir de backup para migração guiada.')
        return f'Íntegro · esquema {storage.SCHEMA_VERSION} · {p}'
    def network():
        c=normalize(raw,root); addr=ipaddress.ip_address(c['bind']); require(addr.version==4 and not addr.is_unspecified and not addr.is_multicast,'Informe IPv4 específico.')
        if c['mode']=='direct': require(not addr.is_loopback,'Selecione IPv4 da rede autorizado pela TI.')
        with socket.socket() as s:
            if os.name=='nt': s.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            else: s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            s.bind((str(addr),c['port']))
        return f'{addr}:{c["port"]} disponível neste momento'
    def tls():
        if raw.get('mode')=='http': return 'HTTP operacional SEM criptografia. Use somente rede privada isolada e autorizada.'
        if raw.get('mode')=='iis': return 'TLS termina no IIS; certificado e proxy devem ser validados pela TI.'
        c=normalize(raw,root); require(c['tls_cert'] and c['tls_key'],'Selecione certificado e chave PEM.')
        require(not synced_path(c['tls_key']),'Chave privada em OneDrive. Selecione uma chave local protegida.')
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.minimum_version=ssl.TLSVersion.TLSv1_2; ctx.load_cert_chain(c['tls_cert'],c['tls_key'])
        import certificate_lifecycle as lifecycle
        info=lifecycle.certificate_info(c)
        require(info.get('status')!='not_yet_valid','Certificado ainda não válido; confira o relógio e o PEM.')
        require(info.get('status')!='expired' or info.get('managed'),'Certificado vencido; solicite renovação à TI.')
        msg=lifecycle.describe(info)
        if lifecycle.needs_renewal(c): msg+=' · renovação prevista na próxima partida.'
        return 'Par PEM carregado · '+msg+' · Confiança nos clientes deve ser verificada.'
    def replica():
        require(bool(raw.get('replica')),'Selecione uma pasta existente autorizada.')
        p=resolve_path(raw['replica'],root); d=resolve_path(raw['db'],root).parent
        require(p.is_dir(),'Pasta de réplica inexistente ou inacessível.')
        require(not p.is_relative_to(d),'Réplica precisa estar fora da pasta de dados.')
        with tempfile.NamedTemporaryFile(prefix='.pcm-diagnostico-',dir=p): pass
        c=normalize(raw,root)
        if c['replica_secondary']:
            second=validate_replica_destination(c['replica_secondary'],c['db'])
            require(Path(second)!=p,'Destinos principal e secundário devem ser diferentes.')
        return 'Escrita verificada: '+str(p)+f' · Intervalo: {c["backup_interval_minutes"]} min. Sincronização externa não confirmada.'
    check('Python',lambda: require(sys.version_info >= (3,11),'Python 3.11+ obrigatório.'))
    check('Configuração e URL',config_check); check('Banco de dados',database); check('Rede e porta',network); check('Certificado',tls); check('Réplica de backup',replica)
    check('Autorização da TI',lambda: require(raw.get('approved_by_it') is True,'Autorização ainda não confirmada.'))
    rows.append(('Infraestrutura','VERIFICAR','Firewall, DNS, confiança TLS, NTFS e BitLocker: validação externa pela TI.'))
    return rows


def show_wizard(parent,root,config,save_json,is_running,initial_mode=None):
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    root=Path(root); config=Path(config)
    if is_running(): messagebox.showwarning('Configuração','Encerre o servidor antes de alterar a configuração.',parent=parent); return
    raw=defaults(root)
    original_bytes=config.read_bytes() if config.is_file() else None
    try:
        if original_bytes is not None: raw.update(json.loads(original_bytes.decode('utf-8-sig')))
    except ValueError: pass
    if initial_mode in ('direct','iis','http') and initial_mode!=raw.get('mode'):
        if initial_mode=='iis':
            raw['direct_bind']=raw.get('bind',''); raw['direct_origin']=raw.get('origin',''); raw['origin']=''
        else:
            ips=detect_ips(); candidate=raw.get('direct_bind','')
            raw['bind']=candidate if candidate in ips else ips[0] if len(ips)==1 else ''
            raw['origin']=(('http://' if initial_mode=='http' else 'https://')+raw['bind']+':'+str(raw['port'])) if raw['bind'] else ''
        raw['mode']=initial_mode
    from recoverable_dialog import open_dialog
    win=open_dialog(parent,'PCM | Assistente de configuração',900,710)
    if win is None: return
    header=tk.Frame(win,bg='#164c37',padx=20,pady=12); header.pack(fill='x'); tk.Label(header,text='CONFIGURAÇÃO DO SERVIDOR',bg='#164c37',fg='white',font=('Segoe UI',16,'bold')).pack(anchor='w'); tk.Label(header,text='Produção autorizada • configuração guiada, sem edição manual do JSON',bg='#164c37',fg='#cce5d8').pack(anchor='w')
    outer=ttk.Frame(win,padding=12); outer.pack(fill='both',expand=True)
    tabs=ttk.Notebook(outer); tabs.pack(fill='both',expand=True)
    formtab=ttk.Frame(tabs); results=ttk.Frame(tabs,padding=12); tabs.add(formtab,text='1  Configuração'); tabs.add(results,text='2  Diagnóstico')
    canvas=tk.Canvas(formtab,bg='#eaf0ec',highlightthickness=0); scroll=ttk.Scrollbar(formtab,orient='vertical',command=canvas.yview); canvas.configure(yscrollcommand=scroll.set); scroll.pack(side='right',fill='y'); canvas.pack(side='left',fill='both',expand=True)
    form=ttk.Frame(canvas,padding=12); item=canvas.create_window((0,0),window=form,anchor='nw'); form.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all'))); canvas.bind('<Configure>',lambda e:canvas.itemconfigure(item,width=e.width))
    fields={k:tk.StringVar(value=str(raw.get(k,''))) for k in ('mode','origin','bind','port','db','tls_cert','tls_key','replica','hourly_retention','backup_retention','backup_interval_minutes','backup_daily_time','replica_secondary','restart_limit','log_retention','log_size_mib')}; backup_start=tk.BooleanVar(value=raw.get('backup_on_start',True)); backup_stop=tk.BooleanVar(value=raw.get('backup_on_stop',True)); approved=tk.BooleanVar(value=raw.get('approved_by_it') is True); auto_start=tk.BooleanVar(value=raw.get('auto_start',True) is True)
    form.columnconfigure(1,weight=1)
    def select_path(key,folder=False):
        p=filedialog.askdirectory(parent=win) if folder else filedialog.askopenfilename(parent=win,filetypes=[('SQLite','*.sqlite3 *.db *.sqlite'),('Todos','*')] if key=='db' else [('PEM','*.pem *.crt *.key'),('Todos','*')]);
        if p: fields[key].set(p)
    def field(row,label,key,button=None):
        ttk.Label(form,text=label).grid(row=row,column=0,sticky='w',pady=6,padx=(0,10)); e=ttk.Entry(form,textvariable=fields[key]); e.grid(row=row,column=1,sticky='ew',pady=6)
        if button: ttk.Button(form,text=button[0],command=button[1]).grid(row=row,column=2,sticky='ew',padx=(8,0))
        return e
    ttk.Label(form,text='Hospedagem').grid(row=0,column=0,sticky='w'); mode=ttk.Combobox(form,textvariable=fields['mode'],values=('direct','iis','http'),state='readonly'); mode.grid(row=0,column=1,sticky='ew'); ttk.Label(form,text='direct = HTTPS; iis = proxy; http = rede privada').grid(row=0,column=2,padx=8)
    field(1,'Banco existente','db',('Procurar',lambda:select_path('db')))
    def find_db():
        p=od.local_database_default()
        if not p.is_file(): p=root/'dados'/'oficina.sqlite3'
        if p.is_file(): fields['db'].set(str(p)); messagebox.showinfo('Banco localizado',str(p),parent=win)
        else: messagebox.showwarning('Banco não encontrado','Selecione o banco existente com Procurar. Não será criado banco vazio.',parent=win)
    tools=ttk.Frame(form); tools.grid(row=2,column=1,columnspan=2,sticky='w')
    ttk.Button(tools,text='Localizar banco padrão',command=find_db).pack(side='left')
    def prepare_local():
        if is_running(): messagebox.showwarning('PCM','Encerre o servidor antes de copiar.',parent=win); return
        try:
            source=resolve_path(fields['db'].get(),root)
            if not source.is_file(): raise ValueError('Selecione o banco de origem primeiro.')
            suggested=od.local_database_default()
            if not messagebox.askyesno('Preparar banco local','Confirme: todas as instâncias foram encerradas, a origem é a versão autorizada e o banco local será a única fonte operacional. O original ficará intacto; as sessões serão encerradas na cópia. Prosseguir?',parent=win): return
            suggested.parent.mkdir(parents=True,exist_ok=True)
            destination=filedialog.asksaveasfilename(parent=win,initialdir=str(suggested.parent),initialfile=suggested.name,defaultextension='.sqlite3',filetypes=[('SQLite','*.sqlite3')])
            if not destination: return
            p=od.prepare_local_database(source,destination,stopped=True); fields['db'].set(str(p))
            messagebox.showinfo('Banco local preparado',str(p)+'\nConfira o destino da réplica e salve a configuração. Não inicie a cópia antiga no OneDrive.',parent=win)
        except Exception as e: messagebox.showerror('PCM',str(e),parent=win)
    ttk.Button(tools,text='Preparar banco local (OneDrive)',command=prepare_local).pack(side='left',padx=8)
    ipentry=field(3,'IPv4 de escuta','bind')
    def find_ip():
        ips=detect_ips()
        if not ips: messagebox.showwarning('Rede','Nenhum IPv4 identificado. Informe o IP autorizado pela TI.',parent=win); return
        pop=tk.Toplevel(win); pop.title('Escolher IPv4'); pop.transient(win); box=tk.Listbox(pop,height=min(6,len(ips))); box.pack(padx=12,pady=12,fill='x'); [box.insert('end',a) for a in ips]; box.selection_set(0)
        def use():
            if box.curselection(): fields['bind'].set(box.get(box.curselection()[0])); pop.destroy()
        ttk.Button(pop,text='Usar endereço',command=use).pack(pady=8)
    ipbutton=ttk.Button(form,text='Detectar IP',command=find_ip); ipbutton.grid(row=3,column=2,padx=(8,0),sticky='ew')
    ttk.Label(form,text='Porta interna').grid(row=4,column=0,sticky='w'); ttk.Combobox(form,textvariable=fields['port'],values=(80,443,8080,8081,8082,8083,8443,9000)).grid(row=4,column=1,sticky='ew'); field(5,'Endereço de acesso','origin')
    def suggest_url():
        if fields['mode'].get()!='iis' and fields['bind'].get(): fields['origin'].set(('http://' if fields['mode'].get()=='http' else 'https://')+fields['bind'].get()+':'+fields['port'].get())
    ttk.Button(form,text='Usar IP na URL',command=suggest_url).grid(row=5,column=2,padx=(8,0),sticky='ew')
    def test_port():
        try:
            policy.port_available('127.0.0.1' if fields['mode'].get()=='iis' else fields['bind'].get(),fields['port'].get()); messagebox.showinfo('Porta','Disponível neste momento. Não confirma acesso pelo firewall.',parent=win)
        except (ValueError,OSError,OverflowError) as e: messagebox.showerror('Porta',str(e),parent=win)
    ttk.Button(form,text='Testar porta',command=test_port).grid(row=4,column=2,sticky='ew',padx=8)
    cert=field(6,'Certificado PEM','tls_cert',('Selecionar',lambda:select_path('tls_cert'))); key=field(7,'Chave privada PEM','tls_key',('Selecionar',lambda:select_path('tls_key')))
    field(8,'Pasta de réplica','replica',('Selecionar',lambda:select_path('replica',True)))
    def local_backup():
        p=local_replica_default(); p.mkdir(parents=True,exist_ok=True); fields['replica'].set(str(p))
    ttk.Button(form,text='Usar backup local',command=local_backup).grid(row=14,column=1,sticky='w',pady=4)
    field(9,'Histórico periódico (horas)','hourly_retention'); field(10,'Cópias diárias a manter','backup_retention')
    ttk.Checkbutton(form,text='Confirmo que a TI autorizou esta implantação.',variable=approved).grid(row=11,column=0,columnspan=3,sticky='w',pady=8)
    ttk.Checkbutton(form,text='Iniciar automaticamente ao abrir o PCM_Server.',variable=auto_start).grid(row=13,column=0,columnspan=3,sticky='w',pady=8)
    ttk.Separator(form).grid(row=15,column=0,columnspan=3,sticky='ew',pady=8)
    ttk.Label(form,text='Política de backups e supervisor',font=('Segoe UI',12,'bold')).grid(row=16,column=0,columnspan=3,sticky='w')
    ttk.Label(form,text='Intervalo (minutos)').grid(row=17,column=0,sticky='w'); ttk.Combobox(form,textvariable=fields['backup_interval_minutes'],values=policy.INTERVALS,state='readonly').grid(row=17,column=1,sticky='ew')
    field(18,'Horário diário (HH:MM)','backup_daily_time'); ttk.Label(form,text='Hora local do servidor; vazio = UTC').grid(row=18,column=2,sticky='w')
    field(19,'Réplica secundária (opcional)','replica_secondary',('Selecionar',lambda:select_path('replica_secondary',True)))
    ttk.Checkbutton(form,text='Backup ao iniciar (intervalo atual)',variable=backup_start).grid(row=20,column=0,columnspan=3,sticky='w')
    ttk.Checkbutton(form,text='Backup no encerramento',variable=backup_stop).grid(row=21,column=0,columnspan=3,sticky='w')
    field(22,'Limite de reinícios','restart_limit'); field(23,'Arquivos de log retidos','log_retention'); field(24,'Tamanho do log (MiB)','log_size_mib')
    def mode_changed(*_):
        iis=fields['mode'].get()=='iis';
        if iis: fields['bind'].set('127.0.0.1')
        elif fields['bind'].get()=='127.0.0.1': fields['bind'].set('')
        for widget in (ipentry,ipbutton): widget.configure(state='disabled' if iis else 'normal')
        for widget in (cert,key): widget.configure(state='normal' if fields['mode'].get()=='direct' else 'disabled')
        if not iis: suggest_url()
    original_origin=fields['origin'].get(); fields['mode'].trace_add('write',mode_changed); mode_changed(); fields['origin'].set(original_origin)
    ttk.Label(form,text='IIS: use a URL HTTPS publicada pela TI; o Python escuta somente em 127.0.0.1.\nDireto: use certificado confiável e IP autorizado. Backup local por padrão; OneDrive apenas se selecionado explicitamente. A chave privada deve ficar fora do OneDrive.',wraplength=730).grid(row=12,column=0,columnspan=3,sticky='w',pady=6)
    view=tk.Text(results,wrap='word',font=('Segoe UI',10),height=18); vs=ttk.Scrollbar(results,orient='vertical',command=view.yview); view.configure(yscrollcommand=vs.set); vs.pack(side='right',fill='y'); view.pack(fill='both',expand=True); view.configure(state='disabled')
    def collect():
        c={**raw,**{k:v.get().strip() for k,v in fields.items()},'approved_by_it':approved.get(),'auto_start':auto_start.get(),'backup_on_start':backup_start.get(),'backup_on_stop':backup_stop.get()}
        if any(str(c.get(k,''))!=str(raw.get(k,'')) for k in ('tls_cert','tls_key')):
            import certificate_lifecycle as lifecycle
            candidate=normalize(c,root)
            c['tls_managed']=lifecycle.managed_pair({**candidate,'tls_managed':True})
        return c
    def run_diag():
        rows=diagnostics(collect(),root); view.configure(state='normal'); view.delete('1.0','end');
        for name,state,msg in rows: view.insert('end',f'{state} | {name}\n{msg}\n\n')
        view.configure(state='disabled'); tabs.select(results); return rows
    def save():
        if is_running(): messagebox.showerror('PCM','Servidor ativo: encerre antes de salvar.',parent=win); return
        if fields['mode'].get()=='http' and not messagebox.askyesno('HTTP sem criptografia','Credenciais, sessões e dados trafegam sem criptografia. Confirma uso em rede privada isolada, autorizada pela TI?',parent=win): return
        rows=run_diag()
        if any(s=='ERRO' for _,s,_ in rows): messagebox.showwarning('Configuração incompleta','Corrija os itens em ERRO antes de salvar a configuração de produção.',parent=win); return
        try:
            import corporate_server as server
            with server.exclusive(config.parent/'install.lock'):
                if is_running() or (config.read_bytes() if config.is_file() else None)!=original_bytes: raise ValueError('Configuração mudou ou servidor iniciou. Abra novamente o assistente.')
                save_json(config,normalize(collect(),root))
            messagebox.showinfo('Configuração salva','Arquivo corporate.json gravado. Volte ao painel e clique em Iniciar.',parent=win); win.destroy()
        except Exception as e: messagebox.showerror('PCM',str(e),parent=win)
    footer=ttk.Frame(outer); footer.pack(fill='x',pady=(10,0)); ttk.Button(footer,text='Diagnosticar',command=run_diag).pack(side='left'); ttk.Button(footer,text='Salvar configuração',command=save).pack(side='right'); ttk.Button(footer,text='Cancelar',command=win.destroy).pack(side='right',padx=6)
