"""Encerramento local e autorizado do PCM. Sem shell, sem finalizar processos à força."""
import json
import socket
import time
from pathlib import Path


def configuration(*, with_path=False):
    import corporate_server as s
    cfg=s.control_config_path()
    if (cfg.parent.parent/'atualizacoes'/'pendente.json').exists():
        raise ValueError('Atualização em andamento ou pendente. Use a Central de atualizações para concluir a operação.')
    if not cfg.is_file():
        raise ValueError('Configuração permanente não encontrada. Use a conta que configurou o PCM ou confirme o acesso à tarefa do Agendador.')
    c=s.runtime_config(cfg)
    if c.get('approved_by_it') is not True:
        raise ValueError('Configuração não autorizada.')
    if c.get('mode') not in ('direct','iis','http'):
        raise ValueError('Modo de hospedagem inválido.')
    return (cfg,c) if with_path else c


def port_status(c):
    import os
    host='127.0.0.1' if c['mode']=='iis' else c['bind']
    port=int(c['port'])
    try:
        with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock:
            if os.name=='nt': sock.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            else: sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            sock.bind((host,port))
        return True,f'{host}:{port} — disponível no teste de bind.'
    except OSError as exc:
        return False,f'{host}:{port} — não foi possível confirmar liberação ({exc}). Nenhum outro processo foi encerrado.'


def stop_and_backup(c, report=print, timeout=None, *, config_path=None):
    import corporate_server as s
    import pcm_install as p
    import storage
    import sqlite3
    import backup_engine
    cfg=Path(config_path or p.config_path())
    pending=cfg.parent.parent/'atualizacoes'/'pendente.json'
    if pending.exists(): raise ValueError('Atualização pendente. Nenhuma parada solicitada.')
    d=s.runtime(c)
    report('Banco: '+c['db'])
    report('Verificando supervisor do PCM…')
    requested=time.time()
    active=p.locked_db(c['db'])
    if active:
        report('Solicitando encerramento controlado; aguarde as gravações e o backup do supervisor.')
        p.stop_if_running(c,timeout=timeout,report=report)
    else:
        report('Não há supervisor com bloqueio ativo para este banco.')
    # Hold both locks in the same order as the supervisor. Do not race a new launch.
    with s.exclusive(cfg.parent/'instance.lock'), s.exclusive(d/'server.lock'):
        if pending.exists(): raise ValueError('Atualização iniciada durante a operação; interrompendo a verificação.')
        state={}
        try: state=json.loads((d/'state.json').read_text(encoding='utf-8'))
        except (OSError,ValueError): pass
        if active and state.get('status')!='Parado':
            raise ValueError('O bloqueio foi liberado, mas o supervisor não confirmou parada normal. Verifique os logs; não force processos.')
        report('Supervisor encerrado; bloqueios adquiridos para verificação.')
        free,detail=port_status(c)
        report(detail)
        if not free and not active:
            raise ValueError('Porta não confirmada como livre. Pode haver outra instância ou outro serviço. Não será finalizado à força.')
        backup=None
        current=backup_engine.snapshot_metadata(c['db'])
        report('Geração da base: '+current['database_id'])
        # Reutiliza apenas o snapshot do encerramento desta solicitação, validado localmente.
        if active:
            try:
                import datetime as dt
                status=json.loads((d/'onedrive_backup.json').read_text(encoding='utf-8'))
                candidate=Path(status['local_copy']).resolve()
                folder=(Path(c['db']).resolve().parent/'backups').resolve()
                if (backup_engine.status_matches(status,current['database_id']) and status.get('ok') and status.get('kind')=='encerramento'
                    and dt.datetime.fromisoformat(status['last_success']).timestamp()>=requested
                    and candidate.parent in (folder,folder/('pcm-'+current['database_id']))
                    and candidate.name.startswith('pcm-encerramento-')
                    and backup_engine.snapshot_metadata(candidate)==current):
                    with storage.readonly(candidate) as db: storage.verify_database(db)
                    backup=candidate
            except (OSError,ValueError,KeyError,TypeError,sqlite3.Error): pass
        if backup is None:
            report('Criando backup local consistente…')
            backup=s.backup(c)
        else: report('Reutilizando backup de encerramento do supervisor…')
        with storage.readonly(backup) as db: storage.verify_database(db)
        report('Backup verificado: '+str(backup))
        if c.get('replica'):
            import corporate_setup as setup
            if setup.synced_path(setup.resolve_path(c['replica'],cfg.parent)):
                try:
                    st=json.loads((d/'onedrive_backup.json').read_text(encoding='utf-8'))
                    if backup_engine.status_matches(st,current['database_id']):
                        report('Última réplica da base atual: '+str(st.get('last_success','não confirmada'))+' | '+('OK' if st.get('ok') else 'falha ou pendente')+'. Upload na nuvem não verificado.')
                    else:report('Réplica da geração atual ainda não confirmada; backup local preservado.')
                except (OSError,ValueError): report('Réplica OneDrive não confirmada; backup local preservado.')
        report('Encerramento concluído. A inicialização agendada permanece como estava.')
        return backup


def main():
    import tkinter as tk
    from tkinter import ttk,messagebox
    import threading,queue
    win=tk.Tk(); win.title('PCM Maity | Encerrar servidor'); win.geometry('720x470'); win.minsize(560,380)
    win.configure(bg='#eaf0ec')
    win.update_idletasks(); win.geometry(f'+{max(0,(win.winfo_screenwidth()-720)//2)}+{max(0,(win.winfo_screenheight()-470)//2)}'); win.deiconify(); win.lift()
    header=tk.Frame(win,bg='#164b36'); header.pack(fill='x'); tk.Label(header,text='PCM MAITY / ENCERRAMENTO',bg='#164b36',fg='white',font=('Segoe UI',16,'bold'),padx=18,pady=16).pack(anchor='w')
    body=ttk.Frame(win,padding=16); body.pack(fill='both',expand=True)
    ttk.Label(body,text='Encerra o supervisor da instalação PCM configurada ou confirmada no Agendador e verifica o backup do banco.',wraplength=650).pack(anchor='w',pady=(0,10))
    status=tk.StringVar(value='Aguardando confirmação.'); ttk.Label(body,textvariable=status,font=('Segoe UI',12,'bold')).pack(anchor='w')
    out=tk.Text(body,height=12,wrap='word',state='disabled'); out.pack(fill='both',expand=True,pady=8)
    q=queue.Queue(); busy=False
    def append(msg):
        out.configure(state='normal'); out.insert('end',msg+'\n'); out.see('end'); out.configure(state='disabled')
    def resolve():
        try:
            q.put(('target',configuration(with_path=True)))
        except Exception as exc: q.put(('error',str(exc)))
    def worker(cfg,c):
        try:
            q.put(('log','Instalação: '+str(cfg.parent.parent)))
            stop_and_backup(c,lambda m:q.put(('log',m)),config_path=cfg)
            q.put(('done','Servidor parado e backup verificado.'))
        except Exception as exc: q.put(('error',str(exc)))
    def start():
        nonlocal busy
        if busy: return
        busy=True; button.state(['disabled']); status.set('Localizando a instalação PCM…')
        threading.Thread(target=resolve,daemon=True).start()
    def poll():
        nonlocal busy
        try:
            while True:
                kind,value=q.get_nowait()
                if kind=='target':
                    cfg,c=value
                    if messagebox.askyesno('Confirmar encerramento','Encerrar o servidor deste banco e verificar o backup? Os usuários serão desconectados.\n\n'+c['db'],parent=win):
                        status.set('Encerramento em andamento…')
                        threading.Thread(target=worker,args=(cfg,c),daemon=True).start()
                    else:
                        busy=False; status.set('Aguardando confirmação.'); button.state(['!disabled'])
                    continue
                append(value)
                if kind!='log':
                    busy=False; status.set(value if kind=='done' else 'Encerramento não confirmado. Consulte o relatório.'); button.state(['!disabled'])
        except queue.Empty: pass
        win.after(150,poll)
    def close():
        if busy: messagebox.showinfo('PCM','Aguarde a conclusão da operação.',parent=win)
        else: win.destroy()
    actions=ttk.Frame(body); actions.pack(fill='x'); button=ttk.Button(actions,text='Parar servidor e fazer backup',command=start); button.pack(side='left'); ttk.Button(actions,text='Fechar',command=close).pack(side='right')
    win.protocol('WM_DELETE_WINDOW',close); poll(); win.mainloop()

if __name__=='__main__': main()
