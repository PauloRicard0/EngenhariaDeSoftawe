"""Actual Tk dashboard with long diagnostic paths; no real server/config writes."""
import json, sys, tempfile, time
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

with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp); db=root/'dados'/'oficina.sqlite3'; db.parent.mkdir(); storage.Store(db)
    identity=dashboard.database_identity(db)
    runtime=db.parent/'corporate';runtime.mkdir(); config=root/'corporate.json'
    replica=root/'backup';replica.mkdir()
    config.write_text(json.dumps(dict(db=str(db),mode='direct',origin='https://10.99.254.31:8082',replica=str(replica))))
    long_code='C:/Users/Operador/OneDrive - Empresa/Área de Trabalho/'+('PCM - Controle e gestão/'*8)+'curva-s'
    long_db='C:/Users/Operador/AppData/Local/PCM-Maity/'+('dados-versoes/'*8)+'oficina.sqlite3'
    long_replica='X:/Diretório Corporativo/'+('ARQUIVOS COMUNS/'*8)+'BACKUPS'
    long_message='TLS do supervisor validado com o PEM exato configurado; confiança nos navegadores/Windows ainda precisa ser validada pela TI. '*4
    (runtime/'state.json').write_text(json.dumps(dict(status='Online',origin='https://10.99.254.31:8082',heartbeat=time.time(),started=time.time()-65,restarts=0,version='11.2.3',code_root=long_code,detail=long_message,database_id=identity)))
    path_text='Banco configurado: '+long_db+'\nDestino dos backups: '+long_replica
    results=[]
    def run(win):
        win.update(); counts=[]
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
                    button.event_generate('<FocusIn>');win.update();assert inside(button,canvas),(width,height,name,button.cget('text'),canvas.yview(),button.winfo_rooty(),canvas.winfo_rooty(),canvas.winfo_height())
                canvas.yview_moveto(0);win.update();counts.append(len(buttons))
            results.append((width,height,canvas.winfo_height()))
        assert counts==[3,6,8,9]*3,counts
        nav['Visão geral'].invoke();win.geometry('1080x730+0+0');win.update()
        import os
        if os.environ.get('PCM_GUI_CAPTURE'):
            from PIL import ImageGrab
            ImageGrab.grab(bbox=(win.winfo_rootx(),win.winfo_rooty(),win.winfo_rootx()+win.winfo_width(),win.winfo_rooty()+win.winfo_height())).save(os.environ['PCM_GUI_CAPTURE'])
        button=next(x for x in descendants(win) if isinstance(x,ttk.Button) and x.cget('text')=='Detalhes e caminhos');button.invoke();win.update()
        dlg=active(win);assert dlg is not None
        text=next(x for x in descendants(dlg) if isinstance(x,tk.Text));content=text.get('1.0','end')
        for value in (long_code,long_db,long_replica,long_message,'https://10.99.254.31:8082'):assert value in content,value
        copy=next(x for x in descendants(dlg) if isinstance(x,ttk.Button) and x.cget('text')=='Copiar todos os detalhes');copy.invoke();win.update();assert long_db in win.clipboard_get()
        dlg.destroy();win.update();assert active(win) is None
        win.destroy()
    with server.exclusive(runtime/'server.lock'),patch.object(server,'CONFIG',config),patch.object(server.pcm_install,'config_path',return_value=config),patch.object(dashboard,'configured_database',return_value=path_text),patch.object(update_center,'pending',return_value=root/'pending.json'),patch.object(installation_lifecycle,'marker',return_value=root/'marker.json'),patch.object(tk.Tk,'mainloop',run):
        server.gui(suppress_auto=True)
    print('Tk: 26 atalhos acessíveis em cada resolução; detalhes e cópia íntegros. Dimensões da área de abas:',results)
