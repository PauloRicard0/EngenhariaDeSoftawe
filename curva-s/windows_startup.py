"""Opt-in Windows Task Scheduler. Credentials are entered only in schtasks.
No auto-login, service account elevation, password storage or firewall changes.
"""
import os
import re
import subprocess
import sys
import uuid
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

NAME='PCM-Maity-Logon'  # retain the old name: one task, not two competing tasks
NS='http://schemas.microsoft.com/windows/2004/02/mit/task'


def task_xml(exe, user, *, mode='login', delay=30, restarts=0, arguments=None, working_directory=None):
    if mode not in ('login','boot'): raise ValueError('Modalidade inválida.')
    if type(delay) is not int or not 0<=delay<=300: raise ValueError('Espera deve estar entre 0 e 300 segundos.')
    if type(restarts) is not int or not 0<=restarts<=5: raise ValueError('Reinícios devem estar entre 0 e 5.')
    user=str(user).strip()
    if not user or any(ord(x)<32 for x in user): raise ValueError('Informe uma conta Windows válida.')
    if user.casefold() in ('system','localsystem','localservice','networkservice','nt authority\\system','nt authority\\localservice','nt authority\\networkservice','s-1-5-18','s-1-5-19','s-1-5-20'):
        raise ValueError('Use uma conta Windows nominal de privilégios mínimos; contas de sistema não são aceitas.')
    exe=Path(exe).absolute()
    ET.register_namespace('',NS)
    root=ET.Element('{'+NS+'}Task',version='1.3')
    def add(parent,tag,value=None,**attrs):
        x=ET.SubElement(parent,'{'+NS+'}'+tag,attrs); x.text=value; return x
    reg=add(root,'RegistrationInfo');add(reg,'Description','PCM Maity: inicialização autorizada, sem login automático no Windows.')
    t=add(add(root,'Triggers'),'BootTrigger' if mode=='boot' else 'LogonTrigger');add(t,'Enabled','true')
    if mode=='login': add(t,'UserId',user)
    if delay: add(t,'Delay',f'PT{delay}S')
    p=add(add(root,'Principals'),'Principal',id='Author');add(p,'UserId',user);add(p,'LogonType','Password' if mode=='boot' else 'InteractiveToken');add(p,'RunLevel','LeastPrivilege')
    s=add(root,'Settings');add(s,'MultipleInstancesPolicy','IgnoreNew');add(s,'DisallowStartIfOnBatteries','false');add(s,'StopIfGoingOnBatteries','false');add(s,'StartWhenAvailable','true');add(s,'ExecutionTimeLimit','PT0S');add(s,'Enabled','true');add(s,'Hidden','false')
    if restarts:
        retry=add(s,'RestartOnFailure');add(retry,'Interval','PT1M');add(retry,'Count',str(restarts))
    a=add(add(root,'Actions',Context='Author'),'Exec');add(a,'Command',str(exe))
    if arguments: add(a,'Arguments',arguments)
    add(a,'WorkingDirectory',str(working_directory or exe.parent))
    return ET.tostring(root,encoding='utf-16',xml_declaration=True)


def _system():
    if os.name!='nt': raise ValueError('Inicialização automática disponível somente no Windows.')
    return Path(os.environ['SystemRoot'])/'System32'


def _cmd(args):
    try:
        return subprocess.run(args,check=True,timeout=30,creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.PIPE,stderr=subprocess.STDOUT).stdout
    except subprocess.CalledProcessError as e:
        raise ValueError('Agendador de Tarefas: '+(e.stdout or b'').decode(errors='replace').strip()) from e


def current_user():
    user=_cmd([str(_system()/'whoami.exe')]).decode('oem' if os.name=='nt' else 'utf-8',errors='replace').strip()
    if not user: raise ValueError('Conta Windows não identificada.')
    return user


def task_definition(root, home, user, mode='login', delay=60, restarts=3, fallback=True, python=None):
    root=Path(root).resolve(); home=Path(home).resolve(); python=Path(python or sys.executable).resolve()
    if not (home/'config'/'corporate.json').is_file(): raise ValueError('Configure a instalação antes de cadastrar a inicialização.')
    if not (root/'startup_runner.py').is_file() or not python.is_file(): raise ValueError('Inicializador ou Python não localizado.')
    # A fixed launcher outside version packages survives package cleanup.
    runner=home/'startup'/'startup_runner.py'
    args=['-B',str(runner),'--home',str(home),'--root',str(root)]
    if fallback: args.append('--local-contingency')
    return task_xml(python,user,mode=mode,delay=delay,restarts=restarts,arguments=subprocess.list2cmdline(args),working_directory=runner.parent)


def parse_task(data):
    root=ET.fromstring(data); ns={'t':NS}
    def get(path,default=''):
        return root.findtext('/'.join('t:'+p for p in path.split('/')),default=default,namespaces=ns)
    boot=root.find('t:Triggers/t:BootTrigger',ns) is not None
    trigger='BootTrigger' if boot else 'LogonTrigger'
    return {'user':get('Principals/Principal/UserId'),'mode':'boot' if boot else 'login','logon_type':get('Principals/Principal/LogonType'),'delay':get('Triggers/'+trigger+'/Delay','PT0S'),'enabled':get('Settings/Enabled','true')=='true','command':get('Actions/Exec/Command'),'arguments':get('Actions/Exec/Arguments'),'restarts':get('Settings/RestartOnFailure/Count','0')}


def query():
    # Do not interpret access denied or a failed query as absence.
    return parse_task(_cmd([str(_system()/'schtasks.exe'),'/Query','/TN',NAME,'/XML']))


def config_from_task(task, arguments):
    """Use only the fixed startup runner registered by PCM."""
    command=Path(task.get('command') or '')
    if (not command.is_absolute() or
            not re.fullmatch(r'python(?:w|[0-9]+(?:\.[0-9]+)?)?\.exe',command.name,re.I)):
        return None
    if len(arguments) not in (6,7) or arguments[0]!='-B' or arguments[2]!='--home' or arguments[4]!='--root':
        return None
    if len(arguments)==7 and arguments[6]!='--local-contingency':
        return None
    runner,home,root=map(Path,(arguments[1],arguments[3],arguments[5]))
    if not all(path.is_absolute() and not path.drive.startswith('\\\\') for path in (runner,home,root)):
        return None
    if runner!=home/'startup'/'startup_runner.py':
        return None
    config=home/'config'/'corporate.json'
    return config if runner.is_file() and config.is_file() else None


def _windows_arguments(arguments):
    import ctypes
    from ctypes import wintypes
    shell=ctypes.WinDLL('shell32',use_last_error=True)
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    parse=shell.CommandLineToArgvW
    parse.argtypes=(wintypes.LPCWSTR,ctypes.POINTER(ctypes.c_int))
    parse.restype=ctypes.POINTER(wintypes.LPWSTR)
    free=kernel.LocalFree
    free.argtypes=(wintypes.HLOCAL,)
    free.restype=wintypes.HLOCAL
    count=ctypes.c_int()
    parsed=parse('pcm '+arguments,ctypes.byref(count))
    if not parsed:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return [parsed[i] for i in range(1,count.value)]
    finally:
        free(ctypes.cast(parsed,wintypes.HLOCAL))


def registered_config():
    if os.name!='nt':
        return None
    try:
        task=query()
        return config_from_task(task,_windows_arguments(task['arguments']))
    except (OSError,ValueError,ET.ParseError,subprocess.TimeoutExpired,KeyError):
        return None


def describe(t):
    return ('Conta: '+t['user']+' | '+('Ao ligar' if t['mode']=='boot' else 'Após login')+' | '+('Ativada' if t['enabled'] else 'Desativada')+'\nTipo: '+t['logon_type']+' | Espera: '+t['delay']+' | Tentativas: '+t['restarts']+'\nComando: '+t['command']+' '+t['arguments'])


def preflight(root):
    import pcm_install as p
    import update_center as u
    from corporate_server import runtime_config
    cfg=p.config_path()
    if u.pending().exists(): raise ValueError('Finalize a atualização antes de cadastrar a tarefa.')
    c=p.read_config(cfg,cfg.parent)
    if not Path(c['db']).is_file(): raise ValueError('Banco operacional inexistente; não será criado outro.')
    runtime_config(cfg)
    from Configurar_PCM_OneDrive import verify_db
    verify_db(Path(c['db']))
    if p.locked_db(c['db']): raise ValueError('Pare o PCM de forma segura antes de alterar ou testar a tarefa.')
    return cfg.parent.parent,c


def register(root, user, mode, delay, restarts, fallback):
    home,c=preflight(root)
    system=_system(); sch=str(system/'schtasks.exe')
    data=task_definition(root,home,user,mode,delay,restarts,fallback)
    folder=home/'startup'; folder.mkdir(exist_ok=True)
    runner=folder/'startup_runner.py'; temp=folder/('runner-'+uuid.uuid4().hex+'.tmp')
    try:
        temp.write_bytes((Path(root)/'startup_runner.py').read_bytes()); os.replace(temp,runner)
    finally: temp.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as d:
        file=Path(d)/'task.xml'; file.write_bytes(data)
        args=[sch,'/Create','/TN',NAME,'/XML',str(file),'/F']
        if mode=='boot':
            # Native Windows prompt in a visible console. No secret passed to
            # Python, command arguments, files or captured output.
            args+=['/RU',user,'/RP','*']
            rc=subprocess.run(args,creationflags=subprocess.CREATE_NEW_CONSOLE).returncode
            if rc: raise ValueError('Cadastro não concluído pelo Windows (código '+str(rc)+'). Verifique a senha e as permissões com a TI.')
        else:
            _cmd(args)
    actual=query()
    if actual['mode']!=mode or actual['logon_type']!=('Password' if mode=='boot' else 'InteractiveToken') or 'startup_runner.py' not in actual['arguments']:
        raise ValueError('Tarefa retornada pelo Windows difere da configuração solicitada. Confira no Agendador.')
    return 'Tarefa registrada pelo Windows. Confirme a execução com Testar partida.\n'+describe(actual)


def manage(action,root):
    sch=str(_system()/'schtasks.exe')
    if action=='status': return describe(query())
    if action=='disable':
        preflight(root); _cmd([sch,'/Delete','/TN',NAME,'/F']); return 'Inicialização removida. Banco preservado.'
    if action=='test':
        home,_=preflight(root)
        actual=query()
        if 'startup_runner.py' not in actual['arguments'] or str(home/'startup'/'startup_runner.py').casefold() not in actual['arguments'].casefold(): raise ValueError('Tarefa antiga ou vinculada a outra instalação. Cadastre-a novamente antes de testar.')
        if not actual['enabled']: raise ValueError('Tarefa desativada. Cadastre ou ative no Agendador antes de testar.')
        _cmd([sch,'/Run','/TN',NAME]); return 'Solicitação enviada ao Agendador. Consulte o status do PCM e o log; isto não confirma que o servidor iniciou.'
    if action!='enable': raise ValueError('Ação inválida.')
    # Legacy CLI / version-manager checkbox must not silently replace a
    # password-based or other existing registration with a logon task.
    try: existing=query()
    except ValueError:
        # Only create when PowerShell confirms the task is absent; access
        # denied must not be misinterpreted as permission to replace a task.
        ps=_system()/'WindowsPowerShell'/'v1.0'/'powershell.exe'
        script="$ErrorActionPreference='Stop'; if (Get-ScheduledTask | Where-Object {$_.TaskName -eq 'PCM-Maity-Logon' -and $_.TaskPath -eq '\\'}) { Write-Output 'PRESENT' } else { Write-Output 'ABSENT' }"
        result=_cmd([str(ps),'-NoProfile','-NonInteractive','-Command',script]).decode(errors='replace').strip()
        if result!='ABSENT': raise ValueError('Não foi possível consultar a tarefa existente. Confira permissões no Agendador.')
        return register(root,current_user(),'login',30,0,True)
    return 'Tarefa existente preservada. Confira em Inicialização com Windows.\n'+describe(existing)


def show(parent,root):
    import tkinter as tk
    from tkinter import ttk,messagebox
    from recoverable_dialog import open_dialog
    import queue,threading
    from pcm_install import config_path
    _system()
    me=current_user()
    w=open_dialog(parent,'PCM | Inicialização com Windows',770,650)
    if w is None: return
    outer=ttk.Frame(w,padding=12); outer.pack(fill='both',expand=True)
    canvas=tk.Canvas(outer,highlightthickness=0); scroll=ttk.Scrollbar(outer,orient='vertical',command=canvas.yview)
    canvas.configure(yscrollcommand=scroll.set); scroll.pack(side='right',fill='y'); canvas.pack(side='left',fill='both',expand=True)
    f=ttk.Frame(canvas,padding=12); item=canvas.create_window((0,0),window=f,anchor='nw'); f.columnconfigure(0,weight=1)
    f.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all'))); canvas.bind('<Configure>',lambda e:canvas.itemconfigure(item,width=e.width))
    mode=tk.StringVar(value='login'); user=tk.StringVar(value=me); delay=tk.StringVar(value='60'); restarts=tk.StringVar(value='3'); fallback=tk.BooleanVar(value=True)
    status=tk.StringVar(value='Clique em Consultar tarefa para conferir a configuração efetiva do Windows.')
    ttk.Label(f,text='Inicialização automática',font=('Segoe UI',15,'bold')).pack(anchor='w')
    ttk.Label(f,text='Escolha quando o servidor inicia e sob qual conta. Não é necessário deixar o Windows desbloqueado.',wraplength=560).pack(anchor='w',pady=6)
    ttk.Radiobutton(f,text='Ao entrar no Windows (conta selecionada)',variable=mode,value='login').pack(anchor='w')
    ttk.Radiobutton(f,text='Ao ligar o computador (sem login interativo)',variable=mode,value='boot').pack(anchor='w')
    ttk.Label(f,text='Conta de execução (DOMÍNIO\\usuário ou COMPUTADOR\\usuário)').pack(anchor='w',pady=(10,2))
    ttk.Entry(f,textvariable=user).pack(fill='x'); ttk.Button(f,text='Usar conta atual',command=lambda:user.set(me)).pack(anchor='w',pady=3)
    fields=ttk.Frame(f); fields.pack(fill='x',pady=8)
    ttk.Label(fields,text='Aguardar rede (segundos)').grid(row=0,column=0,sticky='w'); ttk.Combobox(fields,textvariable=delay,values=('0','15','30','60','120','300'),width=8,state='readonly').grid(row=1,column=0,sticky='w',padx=(0,20))
    ttk.Label(fields,text='Tentativas após falha').grid(row=0,column=1,sticky='w'); ttk.Combobox(fields,textvariable=restarts,values=('0','1','2','3','4','5'),width=8,state='readonly').grid(row=1,column=1,sticky='w')
    ttk.Checkbutton(f,text='Permitir contingência local se a réplica estiver indisponível',variable=fallback).pack(anchor='w')
    ttk.Label(f,text='Instalação vinculada: '+str(config_path().parent.parent),wraplength=560).pack(anchor='w',pady=8)
    ttk.Label(f,text='Pare o PCM antes de cadastrar. Para iniciar ao ligar, o Windows solicitará a senha em uma janela própria. A TI deve autorizar a conta, o Python, a pasta do projeto, dados, certificados e backups. Use UNC, não unidade X:.',wraplength=560).pack(anchor='w',pady=4)
    ttk.Separator(f).pack(fill='x',pady=7)
    ttk.Label(f,textvariable=status,wraplength=560,justify='left').pack(fill='x',anchor='w')
    foot=ttk.Frame(w,padding=8); foot.pack(fill='x',side='bottom',before=outer); buttons=[]; busy=[False]
    def wheel(e): canvas.yview_scroll(-1 if e.delta>0 else 1,'units')
    w.bind('<MouseWheel>',wheel,add='+')
    def job(fn, on_success=None, quiet=False):
        if busy[0]: return
        busy[0]=True; status.set('Executando… Para cadastrar ao ligar, confira a janela do Windows.'); [b.configure(state='disabled') for b in buttons]
        q=queue.Queue()
        def worker():
            try: q.put((True,fn()))
            except Exception as exc: q.put((False,str(exc)))
        def poll():
            if not w.winfo_exists(): return
            try: ok,msg=q.get_nowait()
            except queue.Empty: w.after(150,poll); return
            busy[0]=False; [b.configure(state='normal') for b in buttons]
            if ok and on_success: on_success(msg)
            else: status.set(msg)
            if not ok and not quiet: messagebox.showwarning('Inicialização Windows',msg,parent=w)
        threading.Thread(target=worker,daemon=True).start(); w.after(150,poll)
    def save():
        values=(user.get().strip(),mode.get(),int(delay.get()),int(restarts.get()),fallback.get())
        if not values[0]: messagebox.showerror('PCM','Informe a conta Windows.',parent=w); return
        if not messagebox.askyesno('Confirmar tarefa','Cadastrar ou substituir a tarefa PCM-Maity-Logon para '+values[0]+'?\nA conta deve ter privilégios mínimos e acesso autorizado à instalação. A senha não será solicitada pelo PCM.',parent=w,default='no'): return
        job(lambda:register(root,*values))
    def remove():
        if messagebox.askyesno('Remover tarefa','Remover a inicialização automática? Nenhum dado será apagado.',parent=w,default='no'): job(lambda:manage('disable',root))
    def test():
        if messagebox.askyesno('Testar partida','Iniciar o PCM pela tarefa cadastrada agora? Use uma janela de manutenção.',parent=w,default='no'): job(lambda:manage('test',root))
    def close(*_):
        if busy[0]: messagebox.showinfo('PCM','Conclua ou cancele a operação na janela do Windows.',parent=w)
        else: w.destroy()
    w.protocol('WM_DELETE_WINDOW',close); w.bind('<Escape>',close)
    def loaded(t):
        status.set(describe(t)); mode.set(t['mode']); user.set(t['user'])
        import re
        match=re.fullmatch(r'PT(?:(\d+)M)?(?:(\d+)S)?',t['delay'])
        if match:
            seconds=int(match[1] or 0)*60+int(match[2] or 0)
            if 0<=seconds<=300: delay.set(str(seconds))
        restarts.set(t['restarts'] if t['restarts'] in ('0','1','2','3','4','5') else '3')
        fallback.set('--local-contingency' in t['arguments'])
    def consult(): job(query,loaded)
    def open_log():
        path=config_path().parent.parent/'logs'/'scheduled-startup.log'
        if not path.is_file(): messagebox.showinfo('PCM','Nenhum log de partida agendada ainda. Teste a tarefa e confira o histórico do Agendador.',parent=w); return
        try: os.startfile(str(path))
        except OSError as exc: messagebox.showwarning('PCM',str(exc),parent=w)
    for i,(label,fn) in enumerate([('Cadastrar',save),('Consultar tarefa',consult),('Testar partida',test),('Abrir log',open_log),('Remover',remove),('Fechar',close)]):
        b=ttk.Button(foot,text=label,command=fn); b.grid(row=i//3,column=i%3,sticky='ew',padx=2,pady=2); buttons.append(b)
    for i in range(3): foot.columnconfigure(i,weight=1)
    w.after_idle(lambda:job(query,loaded,quiet=True))


def disable_if_present():
    """Query registered tasks first; failures are not mistaken for absence."""
    if os.name!='nt': return
    system=_system(); ps=system/'WindowsPowerShell'/'v1.0'/'powershell.exe'
    cmd="$ErrorActionPreference='Stop'; $t=Get-ScheduledTask | Where-Object {$_.TaskName -eq 'PCM-Maity-Logon' -and $_.TaskPath -eq '\\'}; if ($t) { Unregister-ScheduledTask -TaskName 'PCM-Maity-Logon' -TaskPath '\\' -Confirm:$false }"
    subprocess.run([str(ps),'-NoProfile','-NonInteractive','-Command',cmd],check=True,timeout=30,creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
