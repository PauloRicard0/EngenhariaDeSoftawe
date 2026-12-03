"""Actual Tk dashboard with long diagnostic paths; no real server/config writes."""
import json, sys, tempfile, threading, time
import os
from pathlib import Path
from unittest.mock import patch
import tkinter as tk
from tkinter import ttk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import corporate_server as server
import server_dashboard as dashboard
import update_center
import installation_lifecycle
import storage
import preflight
import pcm_parar
import version_manager
import windows_startup
from recoverable_dialog import active


def descendants(w):
    for child in w.winfo_children():
        yield child
        yield from descendants(child)


def inside(button, canvas):
    return (button.winfo_rooty() >= canvas.winfo_rooty()-1 and
            button.winfo_rooty()+button.winfo_height() <= canvas.winfo_rooty()+canvas.winfo_height()+1 and
            button.winfo_rootx() >= canvas.winfo_rootx()-1 and
            button.winfo_rootx()+button.winfo_width() <= canvas.winfo_rootx()+canvas.winfo_width()+1)

def close_test_window(win):
    for callback in win.tk.splitlist(win.tk.call('after','info')):
        win.tk.call('after','cancel',callback)
    win.destroy()

with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp); db=root/'dados'/'oficina.sqlite3'; db.parent.mkdir(); storage.Store(db)
    identity=dashboard.database_identity(db)
    runtime=db.parent/'corporate';runtime.mkdir(); config=root/'corporate.json'
    replica=root/'backup';replica.mkdir()
    config.write_text(json.dumps(dict(db=str(db),mode='iis',origin='https://pcm.office.test',port=8082,replica=str(replica),approved_by_it=True)))
    long_code='C:/Users/Operador/OneDrive - Empresa/Área de Trabalho/'+('PCM - Controle e gestão/'*8)+'curva-s'
    long_db='C:/Users/Operador/AppData/Local/PCM-Maity/'+('dados-versoes/'*8)+'oficina.sqlite3'
    long_replica='X:/Diretório Corporativo/'+('ARQUIVOS COMUNS/'*8)+'BACKUPS'
    long_message='TLS do supervisor validado com o PEM exato configurado; confiança nos navegadores/Windows ainda precisa ser validada pela TI. '*4
    (runtime/'state.json').write_text(json.dumps(dict(status='Online',origin='https://pcm.office.test',heartbeat=time.time(),started=time.time()-65,restarts=0,version='11.2.3',code_root=long_code,detail=long_message,database=str(db),database_id=identity,schema=storage.SCHEMA_VERSION,corporate_https=dict(state='unavailable',code='tls',checked_at=server.runtime_health.utc_stamp()))))
    path_text='Banco configurado: '+long_db+'\nDestino dos backups: '+long_replica
    results=[]
    checks_called=threading.Event()
    finish_checks=threading.Event()
    owner=threading.current_thread()
    def slow_verify(*args,**kwargs):
        assert threading.current_thread() is not owner, 'Verificação executada na thread da janela'
        checks_called.set()
        if not finish_checks.wait(5):
            raise TimeoutError('A janela não confirmou progresso')
        return [dict(state='ok',label='Banco íntegro e na versão certa',detail=long_db,fix='',
                     schema=storage.SCHEMA_VERSION,database_id=identity)]
    def run(win):
        win.update()
        names=['Visão geral','Acesso e rede','Dados e backups','Manutenção']
        nav={x.cget('text'):x for x in descendants(win) if isinstance(x,tk.Button) and x.cget('text') in names}
        assert list(nav)==names,nav
        for width,height in [(760,610),(1080,730),(700,490)]:
            win.geometry(f'{width}x{height}+0+0');win.update()
            for name in names:
                nav[name].invoke();win.update()
                canvas=next(x for x in descendants(win) if isinstance(x,tk.Canvas) and x.winfo_ismapped());page=canvas.master
                buttons=[x for x in descendants(page) if isinstance(x,ttk.Button)]
                assert canvas.winfo_height()>55,(width,height,name,canvas.winfo_height())
                assert canvas.winfo_rooty()+canvas.winfo_height()<=win.winfo_rooty()+win.winfo_height(),(width,height,name)
                for button in buttons:
                    if not button.winfo_viewable(): continue
                    button.event_generate('<FocusIn>');win.update();assert inside(button,canvas),(width,height,name,button.cget('text'),canvas.yview(),button.winfo_rooty(),canvas.winfo_rooty(),canvas.winfo_height())
                canvas.yview_moveto(0);win.update()
            results.append((width,height,canvas.winfo_height()))
        nav['Visão geral'].invoke();win.geometry('1080x730+0+0');win.update()
        def find_button(text):
            return next(child for child in descendants(win) if isinstance(child,ttk.Button)
                        and child.winfo_viewable() and child.cget('text')==text)
        menu=next(child for child in descendants(win) if isinstance(child,ttk.Menubutton) and child.cget('text')=='Mais ações')
        entries=win.nametowidget(menu.cget('menu'))
        assert [entries.entrycget(i,'label') for i in range(3)]==['Copiar URL','Reiniciar','Parar']
        online=next(child for child in descendants(win) if isinstance(child,ttk.Label) and child.cget('textvariable')
                    and str(win.getvar(child.cget('textvariable'))).startswith('Tempo online: '))
        assert win.getvar(online.cget('textvariable'))=='Tempo online: 00h 01min'
        assert any(isinstance(child,ttk.Label) and child.cget('text')=='Serviço web'
                   and child.winfo_viewable() for child in descendants(win))
        button=find_button('Ver diagnóstico web');button.invoke();win.update()
        find_button('Certificados HTTPS')
        find_button('Selecionar ZIP assinado')
        find_button('Ver requisitos de migração')
        test_button=find_button('Testar de novo');test_button.invoke()
        assert checks_called.wait(1) and test_button.instate(['disabled'])
        nav['Acesso e rede'].invoke();win.update()
        find_button('Escolher hospedagem')
        nav['Manutenção'].invoke();win.update()
        assert test_button.instate(['disabled'])
        finish_checks.set()
        deadline=time.monotonic()+4
        while test_button.instate(['disabled']) and time.monotonic()<deadline:
            win.update();time.sleep(0.02)
        assert not test_button.instate(['disabled'])
        find_button('Copiar resumo para a TI').invoke()
        support=win.clipboard_get()
        assert 'HTTPS corporativo – Indisponível' in support and 'Banco íntegro e na versão certa – OK' in support, support
        assert not any(value in support for value in (long_db,long_code,long_message,'pcm.office.test')),support
        nav['Visão geral'].invoke();win.update()
        if os.environ.get('PCM_GUI_CAPTURE'):
            from PIL import ImageGrab
            ImageGrab.grab(bbox=(win.winfo_rootx(),win.winfo_rooty(),win.winfo_rootx()+win.winfo_width(),win.winfo_rooty()+win.winfo_height())).save(os.environ['PCM_GUI_CAPTURE'])
        button=next(x for x in descendants(win) if isinstance(x,ttk.Button) and x.cget('text')=='Detalhes e caminhos');button.invoke();win.update()
        dlg=active(win);assert dlg is not None
        text=next(x for x in descendants(dlg) if isinstance(x,tk.Text));content=text.get('1.0','end')
        for value in (long_code,long_db,long_replica,long_message,'https://pcm.office.test'):assert value in content,value
        copy=next(x for x in descendants(dlg) if isinstance(x,ttk.Button) and x.cget('text')=='Copiar todos os detalhes');copy.invoke();win.update();assert long_db in win.clipboard_get()
        dlg.destroy();win.update();assert active(win) is None
        close_test_window(win)
    with server.exclusive(runtime/'server.lock'),patch.object(server,'CONFIG',config),patch.object(server.pcm_install,'config_path',return_value=config),patch.object(dashboard,'configured_database',return_value=path_text),patch.object(update_center,'pending',return_value=root/'pending.json'),patch.object(installation_lifecycle,'marker',return_value=root/'marker.json'),patch.object(tk.Tk,'mainloop',run),patch.object(preflight,'run',side_effect=slow_verify),patch.object(server,'health_status',return_value=(True,'')),patch.object(server.runtime_health,'probe_corporate_https',return_value=dict(state='unavailable',code='tls',checked_at=server.runtime_health.utc_stamp())):
        server.gui(suppress_auto=True)
    checks_called.clear()
    finish_checks.clear()
    def slow_start(*args,**kwargs):
        slow_verify(*args,**kwargs)
        return [preflight.item('fail','Banco operacional','Indisponível','Abra Dados e backups.')]
    def start_blocked(win):
        win.update()
        start=next(child for child in descendants(win) if isinstance(child,ttk.Button) and child.cget('text')=='Iniciar')
        start.invoke()
        assert checks_called.wait(1) and start.instate(['disabled'])
        assert any(isinstance(child,ttk.Label) and child.cget('textvariable') and
                   win.getvar(child.cget('textvariable'))=='Verificando partida…' for child in descendants(win))
        finish_checks.set()
        deadline=time.monotonic()+3
        while not warning.called and time.monotonic()<deadline:
            win.update();time.sleep(0.02)
        assert warning.called and 'Banco operacional' in warning.call_args.args[1]
        assert any(isinstance(child,ttk.Label) and child.winfo_viewable() and child.cget('text')=='Diagnóstico e atualização'
                   for child in descendants(win))
        assert not ensure.called
        close_test_window(win)
    with patch.object(server,'CONFIG',config),patch.object(server.pcm_install,'config_path',return_value=config),patch.object(update_center,'pending',return_value=root/'pending.json'),patch.object(installation_lifecycle,'marker',return_value=root/'marker.json'),patch.object(tk.Tk,'mainloop',start_blocked),patch.object(preflight,'run',side_effect=slow_start),patch.object(tk.messagebox,'showwarning') as warning,patch.object(server.pcm_install,'ensure') as ensure:
        server.gui(suppress_auto=True)
    registered=root/'agendado'/'config'/'corporate.json'
    registered.parent.mkdir(parents=True)
    registered.write_text(config.read_text())
    state=json.loads((runtime/'state.json').read_text())
    state.update(heartbeat=time.time(),started=time.time()-85,token='c'*32)
    server.atomic_json(runtime/'state.json',state)
    local=root/'perfil-local'/'config'/'corporate.json'
    info=dict(root=str(root),version='16.4.1',old_version='16.4.0',old_root=str(root/'versao-anterior'),
              schema=storage.SCHEMA_VERSION,target_schema=storage.SCHEMA_VERSION,
              db=str(db),config_error=None,downgrade=False,pending=False)

    def wizard_running(win):
        def wait_for(predicate):
            deadline=time.monotonic()+5
            while time.monotonic()<deadline:
                win.update()
                if predicate():return
                time.sleep(0.02)
            raise AssertionError('O Gerenciador de versões não confirmou a transição esperada.')

        def texts():
            return [str(win.getvar(child.cget('textvariable'))) for child in descendants(win)
                    if isinstance(child,ttk.Label) and child.cget('textvariable')]
        win.geometry('680x550+0+0')
        stop=next(child for child in descendants(win) if isinstance(child,ttk.Button)
                  and child.cget('text')=='Encerrar servidor atual')
        assert stop.instate(['disabled'])
        wait_for(lambda:stop.instate(['!disabled']))
        assert any('Tempo online: 00h 01min' in text and 'Serviço web:' in text
                   and 'outra configuração' in text for text in texts())
        update=next(child for child in descendants(win) if isinstance(child,ttk.Button)
                    and child.cget('text')=='Atualizar usando o banco operacional atual')
        update.invoke()
        assert warning.called and not activation.called
        assert str(db) in warning.call_args.args[1]
        stop.invoke()
        wait_for(lambda:'Servidor encerrado e backup verificado.' in texts())
        assert confirmed.call_args.args[0]=='Encerrar servidor atual'
        assert stop_worker.call_args.args[0]['db']==str(db)
        assert stop_worker.call_args.kwargs['config_path']==registered
        update.invoke()
        assert warning.call_count==2 and not activation.called
        close_test_window(win)

    with server.exclusive(runtime/'server.lock'),patch.dict(os.environ),patch.object(server.pcm_install,'config_path',return_value=local),patch.object(update_center,'pending',return_value=root/'pending.json'),patch.object(windows_startup,'registered_config',return_value=registered),patch.object(tk.Tk,'mainloop',wizard_running),patch.object(tk.messagebox,'askyesno',return_value=True) as confirmed,patch.object(tk.messagebox,'showwarning') as warning,patch.object(pcm_parar,'stop_and_backup') as stop_worker,patch.object(version_manager,'activate') as activation:
        os.environ.pop('PCM_DATA_HOME',None)
        assert version_manager.show(root,info) is False
    print('Tk: rolagem e ações acessíveis em três resoluções; diagnóstico assíncrono e resumos conferidos. Dimensões da área de abas:',results)
