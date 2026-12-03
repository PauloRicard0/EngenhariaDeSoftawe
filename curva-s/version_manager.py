"""Explicit activation of an extracted newer package; schema migration on a separate local copy."""
import contextlib
import json
import os
import subprocess
import sqlite3
import sys
import uuid
from pathlib import Path

import update_center as u
import pcm_install as p
import project_migration as migration
import storage

KIND = 'extracted-version-switch'


def number(value):
    try:
        parts=tuple(int(x) for x in value.split('.'))
        return parts if len(parts)==3 else ()
    except (AttributeError, ValueError):
        return ()


def inspect(root):
    """Read-only discovery: registered code and last supervisor are separate evidence."""
    root=Path(root).resolve(); candidate=u.release(root)
    cfg=p.config_path(); previous=None; state={}; schema=None; running=False
    config_error=None
    if cfg.is_file():
        try:
            previous=p.read_config(cfg,cfg.parent)
            db=Path(previous['db'])
            if db.is_file():
                running=p.locked_db(db)
                try: state=u.read(db.parent/'corporate'/'state.json')
                except (OSError,ValueError): pass
                with storage.readonly(db) as conn:
                    schema=conn.execute('PRAGMA user_version').fetchone()[0]
        except Exception as exc:
            config_error=str(exc)
    registered=u.read(u.pointer()) if u.pointer().exists() else None
    old_root=Path(registered['root']).resolve() if registered else None
    old_version=None
    if registered:
        old_version=registered.get('version')
        try: old_version=u.release(old_root)['version']
        except (OSError,ValueError,KeyError): pass
    elif state.get('code_root'):
        old_root=Path(state['code_root']).resolve()
        old_version=state.get('version')
    old_number=number(old_version); new_number=number(candidate['version'])
    # Older stable launchers still follow the registered newer version normally.
    # If supervisor belongs to a different path, only show the new package after consent.
    newer=bool(old_number and new_number>old_number and old_root!=root)
    mismatch=bool(running and state.get('code_root') and Path(state['code_root']).resolve()!=root and (not registered or old_root==root))
    unsupported=bool(schema is not None and schema!=candidate['schema'] and (not registered or old_root==root or newer))
    missing_target=bool(registered and old_root!=root and not (old_root/'corporate_server.py').is_file() and (not old_number or new_number>=old_number))
    runtime_newer=bool(running and number(state.get('version')) and new_number<number(state.get('version')))
    downgrade=bool(not registered and old_number and new_number<old_number)
    return dict(root=str(root),version=candidate['version'],target_schema=candidate['schema'],
                registered=registered,old_root=str(old_root) if old_root else None,old_version=old_version,
                running=running,running_version=state.get('version') if running else None,
                running_root=state.get('code_root') if running else None,db=previous['db'] if previous else None,
                schema=schema,config=previous,needs_choice=newer or mismatch or unsupported or downgrade or missing_target,config_error=config_error,
                downgrade=downgrade or runtime_newer or bool(old_number and new_number<old_number),pending=u.pending().exists())


def _restore_record(j):
    """Only while pending blocks both old and new supervisors. Never roll back live writes."""
    import corporate_server as s
    cfg=p.config_path(); archive=Path(j['archive'])
    if not archive.is_relative_to(u.base().parent/'instalacoes_arquivadas'):
        raise ValueError('Arquivo de recuperação fora da instalação.')
    with contextlib.ExitStack() as locks:
        locks.enter_context(s.exclusive(cfg.parent/'install.lock'))
        locks.enter_context(s.exclusive(cfg.parent/'instance.lock'))
        for db in {j.get('old_db'),j.get('new_db')} - {None}:
            if p.locked_db(db): raise ValueError('Encerre todas as instâncias antes de recuperar.')
        original=archive/'corporate-antes.json'
        # Re-read exact pre-switch configuration; atomic replacement.
        p.persist(json.loads(original.read_text(encoding='utf-8-sig')),cfg)
        if j['previous_pointer'] is None: u.pointer().unlink(missing_ok=True)
        else: u.write(u.pointer(),j['previous_pointer'])
        u.history({**j,'result':'switch-aborted'})
        u.pending().unlink()
    return 'Configuração anterior recuperada. Bases preservadas. Inicie a versão anterior explicitamente.'


def recover(confirmed=False):
    import corporate_server as s
    if not confirmed: raise ValueError('Confirme a recuperação.')
    with s.exclusive(u.base()/'update.lock'):
        j=u.read(u.pending())
        if j.get('kind')!=KIND: raise ValueError('Use a Central de atualizações para esta transação.')
        return _restore_record(j)


def activate(root, *, confirmed=False, source=None, expected_sha=None, output=print, network_choice=None, expected_config=None):
    """Stop cooperatively, save an independent snapshot, migrate copy, activate only after validation.

    Starts no new server: the operator explicitly starts after reviewing the new paths.
    During the transaction legacy supervisors see the existing pending-file gate.
    """
    import corporate_server as s
    import recovery_check
    import installation_lifecycle as life
    if not confirmed: raise ValueError('Confirme explicitamente a troca de versão.')
    root=Path(root).resolve(); cfg=p.config_path()
    if not cfg.is_file(): raise ValueError('Não há instalação configurada. Use o Gerenciador de instalação.')
    u.base().mkdir(parents=True,exist_ok=True)
    with s.exclusive(u.base()/'update.lock'):
        if u.pending().exists(): raise ValueError('Existe uma atualização pendente. Recupere antes de continuar.')
        if (u.base().parent/'config'/'release-signing-public.pem').exists():
            raise ValueError('Política de assinatura ativa. A TI deve aprovar a migração por procedimento assinado; ativação direta bloqueada.')
        if life.marker().exists(): raise ValueError('Instalação removida/reinstalação pendente. Recupere a instalação primeiro.')
        info=inspect(root)
        if info['downgrade']: raise ValueError('Retorno a versão inferior não é uma atualização. Use backup compatível em ambiente independente.')
        c=info['config']
        if not c or info['config_error']: raise ValueError('Configuração atual inválida: '+str(info['config_error']))
        if expected_config is not None and c!=expected_config: raise ValueError('Configuração mudou. Reabra o Gerenciador de versões.')
        import network_portability as net
        if not network_choice and net.needs_attention(c):
            raise ValueError(net.needs_attention(c)+' Use Configurar rede nesta atualização.')
        old=Path(c['db']).resolve(); p.require_local(old)
        if info['schema'] not in range(12, storage.SCHEMA_VERSION + 1): raise ValueError('Esquema não suportado nesta migração.')
        chosen=Path(source).resolve() if source else None
        if chosen==old: raise ValueError('Para migrar o próprio banco, use a opção banco atual.')
        if chosen:
            selected=migration.inspect(chosen)
            if expected_sha and selected['sha256']!=expected_sha: raise ValueError('Backup selecionado mudou. Confira novamente.')
        archive=life.local_root()/'instalacoes_arquivadas'/('versao-'+uuid.uuid4().hex)
        p.require_local(archive); archive.mkdir(parents=True,mode=0o700)
        raw=cfg.read_bytes(); (archive/'corporate-antes.json').write_bytes(raw)
        if info['registered'] is not None: u.write(archive/'ativa-antes.json',info['registered'])
        separate=bool(chosen or info['schema']!=storage.SCHEMA_VERSION)
        dest=life.local_root()/'dados-versoes'/archive.name/'oficina.sqlite3' if separate else old
        j=dict(kind=KIND,token=uuid.uuid4().hex,expected_root=None,archive=str(archive),old_db=str(old),new_db=str(dest),
               previous_pointer=info['registered'],previous_version=info['old_version'],new_version=info['version'],new_root=str(root),phase='parando',started_at=u.timestamp())
        u.write(pending:=u.pending(),j)
        try:
            output('Parada · Encerrando o supervisor anterior com segurança…')
            p.stop_if_running(c)
            with contextlib.ExitStack() as locks:
                locks.enter_context(s.exclusive(cfg.parent/'install.lock'))
                locks.enter_context(s.exclusive(cfg.parent/'instance.lock'))
                locks.enter_context(s.exclusive(s.runtime(c)/'server.lock'))
                if cfg.read_bytes()!=raw or (u.read(u.pointer()) if u.pointer().exists() else None)!=info['registered']:
                    raise ValueError('Configuração ou versão ativa mudou durante a preparação.')
                migration.finalize_previous_database(old)
                # SQLite writer reservation protects the source even from an unrelated writer
                # that does not honor the PCM process locks. No transaction writes are made.
                guard=locks.enter_context(contextlib.closing(sqlite3.connect(storage.database_uri(old,mode='rw'),uri=True,timeout=2)))
                guard.execute('BEGIN IMMEDIATE')
                output('Cópia · Criando e verificando o backup local independente…')
                snapshot=archive/'banco-antes.sqlite3'
                migration.snapshot(old,snapshot)
                old_hashes=recovery_check.content_hashes(old)
                if recovery_check.content_hashes(snapshot)!=old_hashes: raise ValueError('Backup de segurança diverge da origem.')
                j.update(phase='backup-verificado',backup=str(snapshot)); u.write(pending,j)
                if separate:
                    output('Migração · Migrando a cópia separada e preservando a base anterior…')
                    p.require_local(dest); dest.parent.mkdir(parents=True,exist_ok=False)
                    with migration.unpack(chosen or snapshot) as (src,meta):
                        if chosen and expected_sha and meta['sha256']!=expected_sha: raise ValueError('Backup mudou após a confirmação.')
                        hashes=recovery_check.content_hashes(src)
                        with storage.readonly(src) as conn: storage.copy_database(conn,dest,independent=True)
                        migration.migrate_staged(dest)
                        after=recovery_check.content_hashes(dest)
                        if any(after.get(k)!=v for k,v in hashes.items()): raise ValueError('Conteúdo da cópia divergente após migração.')
                        with storage.readonly(dest) as conn:
                            if conn.execute('PRAGMA foreign_key_check').fetchone(): raise ValueError('Cópia apresenta violações referenciais.')
                        if migration.digest(src)!=meta['sha256']: raise ValueError('Origem mudou durante a migração.')
                else:
                    with storage.readonly(old) as conn:
                        if conn.execute('PRAGMA foreign_key_check').fetchone(): raise ValueError('Banco apresenta violações referenciais.')
                output('Validação · Conferindo dados e dependências antes de ativar…')
                # Verify dependencies before making activation visible.
                check=subprocess.run([sys.executable,'-B','-c','import app, corporate_server, storage; print(storage.SCHEMA_VERSION)'],cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
                if check.returncode or check.stdout.decode(errors='replace').strip().splitlines()[-1:]!=[str(storage.SCHEMA_VERSION)]: raise ValueError('Dependências da nova versão indisponíveis: '+check.stdout.decode(errors='replace')[-1200:])
                j.update(phase='ativando'); u.write(pending,j)
                output('Ativação · Registrando a versão e a base para partida manual…')
                new_config=net.prepare({**c,'db':str(dest)},network_choice)
                p.setup.validate_replica_destination(new_config['replica'],dest)
                p.persist(new_config,cfg)
                s.load_config(cfg)
                p.check_port(new_config['bind'],new_config['port'])
                u.write(u.pointer(),{'root':str(root),'version':info['version'],'activated_at':u.timestamp()})
                u.history({**j,'result':'switch-activated-stopped'})
                pending.unlink()
                return dict(version=info['version'],db=str(dest),backup=str(snapshot),archive=str(archive),old_db=str(old),schema=storage.SCHEMA_VERSION,migrated=separate)
        except Exception as e:
            # Roll back only our own partial commit, never a concurrent config edit.
            if j['phase']=='ativando':
                try: _restore_record(j)
                except Exception as rollback_error:
                    raise RuntimeError('Troca interrompida; partida bloqueada. Recupere pelo novo painel. '+str(rollback_error)) from e
            else:
                u.history({**j,'result':'switch-aborted','error':str(e)}); pending.unlink()
            raise


def show(root, info):
    """Return True only after an explicit successful activation/recovery. No automatic launch."""
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog
    import queue, threading
    win=tk.Tk(); win.title('PCM Maity | Gerenciador de versões'); win.geometry('780x650'); win.minsize(680,550)
    import corporate_server as s
    import server_dashboard as dashboard
    win.after_idle(lambda:s.present_window(win))
    frame=ttk.Frame(win,padding=22); frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='Gerenciador de versões',font=('Segoe UI',20,'bold')).pack(anchor='w')
    ttk.Label(frame,text=f"Pacote aberto: {info['version']}  |  Esquema necessário: {info['target_schema']}\nVersão registrada/anterior: {info['old_version'] or 'não identificada'}  |  Esquema do banco: {info['schema']}",wraplength=710).pack(anchor='w',pady=(12,4))
    live_caption=tk.StringVar(value='Consultando o servidor…')
    ttk.Label(frame,textvariable=live_caption,wraplength=630,justify='left').pack(anchor='w')
    ttk.Label(frame,text=f"Código aberto: {info['root']}\nCódigo anterior: {info['old_root'] or 'não identificado'}\nBanco atual: {info['db'] or 'não configurado'}",wraplength=710).pack(anchor='w',pady=8)
    if info['pending']:
        recommendation='Troca interrompida. Confira a recuperação antes de iniciar outra atualização.'
    elif (u.base().parent/'config'/'release-signing-public.pem').is_file():
        recommendation='Política de assinatura ativa. Solicite à TI o procedimento assinado para ativar esta versão.'
    elif info['downgrade']:
        recommendation='Pacote anterior à versão em uso. Use uma cópia compatível em instalação independente.'
    elif info['schema'] is None:
        recommendation='Banco ainda sem esquema identificado. Confira a instalação atual.'
    elif info['schema']!=info['target_schema']:
        recommendation='O banco precisa de migração. A troca verificará uma cópia e preservará o banco de origem.'
    else:
        recommendation='Esquema compatível. Confira versão, banco e janela de manutenção.'
    msg=tk.StringVar(value=info['config_error'] or recommendation)
    status=ttk.Label(frame,textvariable=msg,wraplength=710); status.pack(anchor='w',pady=10)
    progress=ttk.Progressbar(frame,mode='indeterminate')
    result=[False]; busy=[False]; buttons=[]
    live=None
    checked_live=False
    scheduled_database=None
    stop_control=None
    def enable_stop():
        if stop_control:
            stop_control.configure(state='normal' if live and live[1]['started_at'] is not None
                                   and not busy[0] and not u.pending().exists() else 'disabled')
    def close():
        if busy[0]: messagebox.showwarning('PCM','A operação ainda está em andamento.\n\n'+msg.get(),parent=win)
        else: win.destroy()
    win.protocol('WM_DELETE_WINDOW',close)
    def job(fn, recovery=False, *, shutdown=False):
        if busy[0]: return
        busy[0]=True
        for b in buttons: b.configure(state='disabled')
        progress.pack(fill='x',pady=(0,8),after=status)
        progress.start(12)
        q=queue.Queue()
        def worker():
            try: q.put(('ok',fn(lambda text:q.put(('progress',text)))))
            except Exception as exc: q.put(('error',str(exc)))
        def poll():
            nonlocal live
            try: kind,value=q.get_nowait()
            except queue.Empty: win.after(150,poll); return
            if kind=='progress': msg.set(value); win.after(10,poll); return
            busy[0]=False
            progress.stop(); progress.pack_forget()
            if kind=='ok':
                if shutdown:
                    live=None
                    live_caption.set('Conferindo o encerramento do servidor…')
                    msg.set('Servidor encerrado e backup verificado.')
                    for b in buttons:b.configure(state='normal')
                    enable_stop()
                    return
                if recovery:
                    messagebox.showinfo('Recuperação',str(value),parent=win); win.destroy(); return
                messagebox.showinfo('Versão selecionada',f"Versão {value['version']}\nBanco: {value['db']}\nBackup anterior: {value['backup']}\n\nServidor parado. Confira os dados e clique Iniciar no novo painel.",parent=win)
                if rebind.get():
                    try:
                        import windows_startup
                        messagebox.showinfo('Inicialização Windows',windows_startup.manage('enable',root),parent=win)
                    except Exception as exc: messagebox.showwarning('Inicialização Windows','Versão ativada, mas tarefa não atualizada: '+str(exc),parent=win)
                result[0]=True; win.destroy()
            else:
                msg.set(value); messagebox.showerror('Encerramento não concluído' if shutdown else 'Troca não concluída',value,parent=win)
                for b in buttons: b.configure(state='normal')
                enable_stop()
        msg.set('Conferindo instalação…'); threading.Thread(target=worker,daemon=True).start(); win.after(150,poll)
    def refresh_live():
        output=queue.Queue()
        cached=live[0] if live else None
        def read():
            try:
                cfg=s.active_config_path(p.config_path(),cached) or s.control_config_path()
                running=s.active_config_path(cfg) is not None
                current=dashboard.read_runtime_summary(cfg,root,info['version'],running)
                output.put((cfg,current) if running else None)
            except (OSError,ValueError,RuntimeError):
                output.put(None)
        def poll():
            nonlocal live, checked_live, scheduled_database
            try:live=output.get_nowait()
            except queue.Empty:win.after(150,poll);return
            checked_live=True
            if live:
                summary=live[1]
                version=summary['running_version'] or 'a confirmar'
                web=dashboard.health_caption(summary['web'])
                message=f"Servidor: {summary['state']} · versão {version}  ·  Serviço web: {web}  ·  Tempo online: {summary['uptime']}"
                if live[0].resolve()!=p.config_path().resolve():
                    scheduled_database=summary['active_database'] or scheduled_database or ''
                    message+='\nInstância da tarefa do Windows, vinculada a outra configuração.'
                live_caption.set(message)
            else:
                live_caption.set('Nenhuma instância ativa do PCM confirmada.')
            enable_stop()
            win.after(3000,refresh_live)
        threading.Thread(target=read,daemon=True).start();win.after(150,poll)
    def stop_current():
        if not live or live[1]['started_at'] is None or u.pending().exists():return
        cfg,summary=live
        database=summary['active_database']
        started=summary['started_at']
        if not messagebox.askyesno('Encerrar servidor atual','Desconectar usuários e verificar o backup desta base?\n\n'+database,parent=win,default='no'):
            return
        def stop(output):
            import pcm_parar
            path,config=pcm_parar.configuration(with_path=True)
            state=s.supervisor_state(config)
            if path.resolve()!=cfg.resolve() or config['db']!=database or state.get('started')!=started:
                raise ValueError('A instância mudou desde a verificação. Confira o servidor atual antes de encerrar.')
            pcm_parar.stop_and_backup(config,report=output,config_path=path)
        job(stop,shutdown=True)
    def check_local_context():
        if not checked_live:
            messagebox.showinfo('PCM','Aguarde a confirmação da instância ativa.',parent=win)
            return False
        if scheduled_database is not None:
            database='\n\nBase da tarefa: '+scheduled_database if scheduled_database else ''
            messagebox.showwarning('PCM','A instalação da tarefa do Windows usa outra configuração. Para alterá-la, use a conta que configurou a tarefa.'+database,parent=win)
            return False
        return True
    network_choice=[None]
    def choose_network():
        if not check_local_context():return
        import network_portability as net
        selected=net.ask(win,info['config'])
        if selected:
            network_choice[0]=selected
            msg.set(f"Rede selecionada: {selected['bind']}:{selected['port']} | Será aplicada somente na troca confirmada.")
    def switch(other=False):
        if not check_local_context():return
        import network_portability as net
        if network_choice[0] is None and net.needs_attention(info['config']):
            choose_network()
            if network_choice[0] is None: return
        source=filedialog.askopenfilename(parent=win,title='Selecione o backup autorizado',filetypes=[('Backup PCM','*.sqlite3 *.db *.sqlite *.zip')]) if other else None
        if other and not source: return
        expected=None; source_schema=info['schema']; last_audit=''
        if source:
            try:
                selected=migration.inspect(source); expected=selected['sha256']
                source_schema=selected['schema']
                last_audit=f"\nÚltima alteração auditada: {selected['facts']['last_audit']}"
            except Exception as exc:
                messagebox.showerror('Backup inválido',str(exc),parent=win); return
        separate=bool(source or source_schema!=info['target_schema'])
        destination='Nova cópia local em dados-versoes da instalação' if separate else info['db']
        explanation=(f"Origem dos dados: {source or info['db']}\n"
                     f"Esquema: {source_schema} → {info['target_schema']}{last_audit}\n"
                     f"Destino do banco: {destination}\nCódigo da nova versão: {info['root']}\n\n"
                     'O supervisor anterior será encerrado e uma cópia de segurança será preservada. '
                     'Confirme a janela de manutenção, a autorização da TI e a interrupção de gravações por serviços externos. '
                     'A nova versão ficará parada até você clicar Iniciar. Continuar?')
        if not messagebox.askyesno('Confirmar troca',explanation,parent=win,default='no'): return
        job(lambda output:activate(root,confirmed=True,source=source,expected_sha=expected,output=output,network_choice=network_choice[0],expected_config=info['config']))
    def previous():
        if not check_local_context():return
        old=Path(info['old_root'] or '')
        if not old.is_dir() or not (old/'corporate_server.py').is_file() or old.resolve()==Path(root).resolve():
            messagebox.showwarning('PCM','Pasta anterior não localizada. Nenhuma alteração feita.',parent=win); return
        subprocess.Popen([sys.executable,str(old/'corporate_server.py'),'gui'],cwd=old,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0); win.destroy()
    def add(text,fn):
        def run():
            from recoverable_dialog import active, present
            dialog=active(win)
            if dialog is not None: present(dialog); return
            fn()
        b=ttk.Button(frame,text=text,command=run); b.pack(fill='x',pady=4); buttons.append(b)
        return b
    rebind=tk.BooleanVar(value=False)
    if info['pending']:
        def recover_switch():
            if check_local_context() and messagebox.askyesno('Recuperar','Restaurar configuração anterior? Encerre serviços externos.',parent=win):
                job(lambda _output:recover(True),True)
        add('Recuperar troca interrompida (preservar bancos)',recover_switch)
    else:
        stop_control=add('Encerrar servidor atual',stop_current)
        enable_stop()
        if not info['downgrade'] and info['db'] and not info['config_error']:
            add('Configurar rede nesta atualização (IP, porta e backup)',choose_network)
            add('Atualizar usando o banco operacional atual',lambda:switch())
            add('Atualizar a partir de outro backup selecionado',lambda:switch(True))
            if os.name=='nt': ttk.Checkbutton(frame,text='Cadastrar/atualizar inicialização após login para esta versão',variable=rebind).pack(anchor='w',pady=4)
        add('Continuar na versão anterior (sem alterações)',previous)
        add('Orientação para homologação independente',lambda:messagebox.showinfo('Homologação','Não compartilhe o banco de produção. Use Iniciar_Homologacao_PCM.exe com uma cópia e porta independente, em ambiente autorizado pela TI. Nenhuma configuração foi alterada.',parent=win))
    add('Cancelar / fechar',close)
    refresh_live()
    win.mainloop(); return result[0]
