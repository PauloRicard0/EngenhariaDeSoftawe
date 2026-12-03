"""Explicit, local-only network profiles. Never switch database, firewall or hosting mode."""
import ipaddress
from pathlib import Path
from urllib.parse import urlsplit
import corporate_setup as setup
import pcm_install as install
import certificate_lifecycle as tls
from hosting_manager import private_ipv4
from deployment import operational_origin

FIELDS=('mode','bind','port','origin','replica','replica_secondary','tls_cert','tls_key','tls_managed')


def candidates():
    result=[]
    for value in setup.detect_ips():
        try: result.append(private_ipv4(value))
        except ValueError: pass
    return sorted(set(result))


def needs_attention(c):
    if c['mode']!='iis' and c.get('bind') not in candidates():
        return 'IPv4 anterior indisponível. Selecione uma interface autorizada desta máquina.'
    return ''


def prepare(c, choice, *, check_replica=True):
    """Apply only whitelisted network fields, after explicit selection. No persistence."""
    if not choice: return dict(c)
    if choice.get('confirmed') is not True: raise ValueError('Confirme a configuração de rede.')
    new=dict(c); mode=c['mode']
    if choice.get('mode',mode)!=mode: raise ValueError('Não altere hospedagem durante a troca de rede. Use o assistente de hospedagem.')
    port=int(choice.get('port',c['port']))
    if not 1<=port<=65535: raise ValueError('Porta inválida.')
    addr='127.0.0.1' if mode=='iis' else private_ipv4(choice.get('bind',c['bind']))
    if mode!='iis' and addr not in candidates(): raise ValueError('IPv4 selecionado não está disponível. Atualize a lista de redes.')
    new.update(bind=addr,port=port)
    if mode=='iis':
        if port!=c['port']: raise ValueError('Porta IIS deve ser alterada com a TI no proxy e no PCM.')
    else:
        host=addr if mode=='http' else (choice.get('host') or urlsplit(c['origin']).hostname)
        if mode=='direct':
            try: literal=ipaddress.ip_address(host)
            except ValueError: literal=None
            if literal is not None and str(literal)!=addr: raise ValueError('O IP da URL HTTPS deve corresponder ao IPv4 selecionado. Use DNS autorizado ou o IP atual.')
        new['origin']=operational_origin(f'{"http" if mode=="http" else "https"}://{host}:{port}',mode,addr)
        if mode=='direct':
            for k in ('tls_cert','tls_key','tls_managed'):
                if k in choice: new[k]=choice[k]
            if choice.get('new_test') is True:
                if host!=addr: raise ValueError('Certificado de teste gerado pelo PCM exige URL pelo IPv4 selecionado.')
                cert,key=install.generate_tls(tls.generated_base(),addr,tls.policy(new)['tls_days'])
                new.update(tls_cert=str(cert),tls_key=str(key),tls_managed=True)
            try:
                install.require_local(Path(new['tls_key']))
                install.validate_tls(Path(new['tls_cert']),Path(new['tls_key']),host)
            except (OSError,ValueError,KeyError) as exc:
                if not choice.get('renew_test') or not tls.managed_pair(new) or host!=addr:
                    raise ValueError('Certificado incompatível com a URL ou indisponível. Importe PEM autorizado ou confirme renovação de certificado de teste gerenciado. '+str(exc)) from exc
                cert,key=install.generate_tls(tls.generated_base(),addr,tls.policy(new)['tls_days'])
                new.update(tls_cert=str(cert),tls_key=str(key),tls_managed=True)
    for k in ('replica','replica_secondary'):
        if k in choice: new[k]=str(choice[k])
    if choice.get('local_replica'):
        local=setup.local_replica_default(); install.require_local(local); local.mkdir(parents=True,exist_ok=True)
        new['replica']=str(local)
    if check_replica:
        new['replica']=setup.validate_replica_destination(new['replica'],new['db'])
        if new.get('replica_secondary'):
            second=Path(new['replica_secondary']).resolve()
            if second==Path(new['replica']).resolve() or second.is_relative_to(Path(new['db']).resolve().parent): raise ValueError('Réplica secundária deve ser independente e diferente.')
            new['replica_secondary']=setup.validate_replica_destination(second,new['db'])
    selection=choice.get('selection','assisted')
    if selection not in ('assisted','fixed'): raise ValueError('Modo de seleção inválido.')
    profiles=dict(c.get('network_profiles',{}))
    # Keep original profile and selected profile on this installation only.
    oldname=c.get('network_profile') or 'Anterior'
    profiles[oldname]={k:c[k] for k in FIELDS if k in c}
    name=str(choice.get('name','')).strip()
    if not name or len(name)>80: raise ValueError('Informe um nome de perfil (até 80 caracteres).')
    if name==oldname and any(new.get(k)!=c.get(k) for k in FIELDS):
        label=oldname+' (anterior)'; i=2
        while label in profiles:
            label=oldname+f' (anterior {i})'; i+=1
        profiles[label]=profiles[oldname]
    profiles[name]={k:new[k] for k in FIELDS if k in new}
    new.update(network_profiles=profiles,network_profile=name,network_selection=selection)
    return new


def apply_current(choice, expected):
    """Reconfigure stopped installation without invoking schema migration or DB replacement."""
    import corporate_server as s
    import update_center as u
    import installation_lifecycle as life
    cfg=install.config_path()
    u.base().mkdir(parents=True,exist_ok=True)
    with s.exclusive(u.base()/'update.lock'),s.exclusive(cfg.parent/'install.lock'),s.exclusive(cfg.parent/'instance.lock'):
        if u.pending().exists() or life.marker().exists(): raise ValueError('Recupere a transação de instalação antes de alterar a rede.')
        c=install.read_config(cfg,cfg.parent)
        if c!=expected: raise ValueError('Configuração mudou. Abra novamente o assistente.')
        if install.locked_db(c['db']): raise ValueError('Encerre o servidor antes de alterar a rede.')
        new=prepare(c,choice); install.check_port(new['bind'],new['port'])
        install.persist(new,cfg)
        return new


def ask(parent,c):
    """A modal proposal; cancel does not write config or generate certificates."""
    import tkinter as tk
    from tkinter import ttk,messagebox,filedialog
    from recoverable_dialog import open_dialog
    w=open_dialog(parent,'PCM | Rede e perfis locais',800,690)
    if w is None: return None
    outer=ttk.Frame(w); outer.pack(fill='both',expand=True)
    canvas=tk.Canvas(outer,highlightthickness=0); scrollbar=ttk.Scrollbar(outer,orient='vertical',command=canvas.yview)
    canvas.configure(yscrollcommand=scrollbar.set); scrollbar.pack(side='right',fill='y'); canvas.pack(side='left',fill='both',expand=True)
    f=ttk.Frame(canvas,padding=18); item=canvas.create_window((0,0),window=f,anchor='nw'); f.columnconfigure(1,weight=1)
    f.bind('<Configure>',lambda _e:canvas.configure(scrollregion=canvas.bbox('all')))
    canvas.bind('<Configure>',lambda e:canvas.itemconfigure(item,width=e.width))
    ips=candidates(); profiles={n:v for n,v in c.get('network_profiles',{}).items() if isinstance(v,dict) and v.get('mode')==c['mode']}
    mode=c['mode']; result=[None]
    current= c.get('bind',''); host=urlsplit(c['origin']).hostname or ''
    assisted=c.get('network_selection','assisted')!='fixed'
    stale=bool(needs_attention(c))
    if mode=='direct' and host==current and current not in ips and len(ips)==1 and assisted: host=ips[0]
    values={'name':tk.StringVar(value=('Nova rede' if stale and c.get('network_profile') else c.get('network_profile') or 'Rede atual')),'bind':tk.StringVar(value=current if current in ips or mode=='iis' else ips[0] if len(ips)==1 and assisted else ''),'port':tk.StringVar(value=str(c['port'])),'host':tk.StringVar(value=host),'replica':tk.StringVar(value=c['replica']),'replica_secondary':tk.StringVar(value=c.get('replica_secondary',''))}
    cert={k:c.get(k,'') for k in ('tls_cert','tls_key','tls_managed')}
    selection=tk.StringVar(value='IP fixo' if not assisted else 'IP automático assistido'); saved=tk.StringVar(); renew=tk.BooleanVar(value=False); local=tk.BooleanVar(value=False); fresh_cert=tk.BooleanVar(value=False); cert_caption=tk.StringVar(value=Path(cert['tls_cert']).name if cert['tls_cert'] else 'Não selecionado')
    ttk.Label(f,text='Configuração de rede desta instalação',font=('Segoe UI',16,'bold')).grid(row=0,columnspan=3,sticky='w')
    ttk.Label(f,text=f'Hospedagem: {mode} | IPv4 anterior: {current}\n'+(needs_attention(c) or 'Selecione a rede autorizada. O banco não será alterado.'),wraplength=660).grid(row=1,columnspan=3,sticky='w',pady=10)
    ttk.Label(f,text='Seleção').grid(row=2,column=0,sticky='w'); ttk.Combobox(f,textvariable=selection,values=('IP automático assistido','IP fixo'),state='readonly').grid(row=2,column=1,sticky='ew')
    ttk.Label(f,text='Perfil salvo').grid(row=3,column=0,sticky='w'); ttk.Combobox(f,textvariable=saved,values=list(profiles),state='readonly').grid(row=3,column=1,sticky='ew')
    def use_profile():
        p=profiles.get(saved.get());
        if not p: return
        values['name'].set(saved.get())
        for k in ('bind','port','replica','replica_secondary'): values[k].set(str(p.get(k,'')))
        values['host'].set(urlsplit(p['origin']).hostname or '')
        cert.update({k:p.get(k,'') for k in cert}); local.set(False); renew.set(False); fresh_cert.set(False); cert_caption.set(Path(cert['tls_cert']).name if cert['tls_cert'] else 'Não selecionado')
    ttk.Button(f,text='Carregar',command=use_profile).grid(row=3,column=2)
    def field(row,k,label,folder=False):
        ttk.Label(f,text=label).grid(row=row,column=0,sticky='w',pady=5); ttk.Entry(f,textvariable=values[k]).grid(row=row,column=1,sticky='ew')
        if folder:
            def browse():
                path=filedialog.askdirectory(parent=w)
                if path: values[k].set(path)
            ttk.Button(f,text='Procurar',command=browse).grid(row=row,column=2)
    field(4,'name','Nome do perfil')
    ttk.Label(f,text='IPv4 de escuta').grid(row=5,column=0,sticky='w'); combo=ttk.Combobox(f,textvariable=values['bind'],values=['127.0.0.1'] if mode=='iis' else ips,state='readonly'); combo.grid(row=5,column=1,sticky='ew')
    def refresh(): combo.configure(values=['127.0.0.1'] if mode=='iis' else candidates())
    ttk.Button(f,text='Detectar IP',command=refresh).grid(row=5,column=2)
    field(6,'port','Porta'); field(7,'host','Nome DNS / IP HTTPS')
    ttk.Button(f,text='Usar IPv4 na URL',command=lambda:values['host'].set(values['bind'].get())).grid(row=7,column=2)
    field(8,'replica','Backup principal',True); field(9,'replica_secondary','Backup secundário',True)
    ttk.Button(f,text='Limpar secundário',command=lambda:values['replica_secondary'].set('')).grid(row=10,column=2,sticky='e')
    ttk.Checkbutton(f,text='Usar destino local de backup (preservar perfil anterior)',variable=local).grid(row=10,columnspan=2,sticky='w',pady=5)
    ttk.Checkbutton(f,text='Renovar certificado de teste gerenciado se incompatível (nova confiança nos clientes)',variable=renew).grid(row=11,columnspan=3,sticky='w',pady=5)
    def select_pem():
        cp=filedialog.askopenfilename(parent=w,title='Certificado autorizado pela TI (PEM)',filetypes=[('PEM / CRT','*.pem *.crt'),('Todos','*')])
        if not cp: return
        kp=filedialog.askopenfilename(parent=w,title='Chave privada local correspondente (PEM)',filetypes=[('PEM / KEY','*.pem *.key'),('Todos','*')])
        if not kp: return
        cert.update(tls_cert=cp,tls_key=kp,tls_managed=False); renew.set(False); fresh_cert.set(False); cert_caption.set(Path(cp).name)
    if mode=='direct':
        ttk.Label(f,textvariable=cert_caption).grid(row=12,column=0,columnspan=2,sticky='w')
        ttk.Button(f,text='Selecionar PEM / chave',command=select_pem).grid(row=12,column=2,sticky='e')
        ttk.Checkbutton(f,text='Gerar NOVO certificado de teste (não confiável por padrão; não apaga o anterior)',variable=fresh_cert).grid(row=13,columnspan=3,sticky='w',pady=5)
    ttk.Label(f,text='HTTPS corporativo: mantenha o DNS e PEM válidos. IIS: porta e DNS administrados pela TI. Nenhuma alteração no firewall.',wraplength=660).grid(row=14,columnspan=3,sticky='w',pady=6)
    def test():
        try: install.check_port(values['bind'].get(),int(values['port'].get())); messagebox.showinfo('Porta','Disponível localmente. Não comprova acesso remoto.',parent=w)
        except Exception as exc: messagebox.showerror('Porta',str(exc),parent=w)
    def accept():
        try:
            if not 1<=int(values['port'].get())<=65535: raise ValueError('Porta inválida.')
            if mode!='iis' and values['bind'].get() not in candidates(): raise ValueError('Escolha um IPv4 local disponível.')
            if not values['name'].get().strip(): raise ValueError('Informe o nome do perfil.')
            if mode=='direct' and values['host'].get()==current and values['bind'].get()!=current:
                raise ValueError('A URL HTTPS ainda usa o IP antigo. Clique Usar IPv4 na URL e confira o certificado.')
        except Exception as exc: messagebox.showerror('Rede',str(exc),parent=w); return
        if not messagebox.askyesno('Rede autorizada','Confirma a rede, porta, destino de backup e eventual renovação de certificado de teste? Nenhum firewall será alterado.',parent=w,default='no'): return
        if fresh_cert.get() and not messagebox.askyesno('Novo certificado de teste','O certificado novo será autoassinado; navegadores podem rejeitá-lo até autorização da TI. O certificado anterior permanecerá preservado. Confirmar?',parent=w,default='no'): return
        result[0]={**{k:v.get() for k,v in values.items()},**cert,'mode':mode,'confirmed':True,'selection':'fixed' if selection.get()=='IP fixo' else 'assisted','renew_test':renew.get(),'new_test':fresh_cert.get(),'local_replica':local.get()}; w.destroy()
    buttons=ttk.Frame(w,padding=12); buttons.pack(fill='x')
    ttk.Button(buttons,text='Testar porta',command=test).pack(side='left'); ttk.Button(buttons,text='Confirmar seleção',command=accept).pack(side='right'); ttk.Button(buttons,text='Cancelar',command=w.destroy).pack(side='right')
    ttk.Label(w,text='Esc: cancelar · clique no painel para recuperar esta janela',padding=(12,0,12,8)).pack(anchor='w')
    parent.wait_window(w); return result[0]
