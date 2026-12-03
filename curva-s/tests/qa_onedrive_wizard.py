import json, os, socket, tempfile, tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox, filedialog
from unittest.mock import patch
import corporate_setup as s, corporate_server as c, storage
with tempfile.TemporaryDirectory() as tmp:
    base=Path(tmp); cloud=base/'OneDrive - Empresa'; root=cloud/'curva-s'; (root/'dados').mkdir(parents=True); storage.Store(root/'dados'/'oficina.sqlite3')
    dest=base/'local'/'oficina.sqlite3'; conf=root/'corporate.json'; raw=s.defaults(root); raw.update(mode='iis',origin='https://pcm.example',approved_by_it=True)
    with socket.socket() as sock: sock.bind(('127.0.0.1',0)); raw['port']=sock.getsockname()[1]
    c.atomic_json(conf,raw); os.environ['LOCALAPPDATA']=str(base/'localapp'); win=tk.Tk(); win.withdraw(); s.show_wizard(win,root,conf,c.atomic_json,lambda:False); win.update()
    def descendants(w):
        for x in w.winfo_children(): yield x; yield from descendants(x)
    widgets=list(descendants(win)); buttons={w.cget('text'):w for w in widgets if isinstance(w,ttk.Button)}
    with patch.dict(os.environ,{'LOCALAPPDATA':str(base/'localapp')}), patch.object(messagebox,'askyesno',return_value=True), patch.object(filedialog,'asksaveasfilename',return_value=str(dest)),patch.object(messagebox,'showinfo'),patch.object(messagebox,'showerror',side_effect=AssertionError('unexpected error')),patch.object(messagebox,'showwarning',side_effect=AssertionError('unexpected warning')):
        buttons['Preparar banco local (OneDrive)'].invoke(); win.update(); assert dest.is_file()
        buttons['Salvar configuração'].invoke(); win.update()
    raw=json.loads(conf.read_text()); assert raw['db']==str(dest); assert raw['replica']==str(s.local_replica_default()); assert not c.load_config(conf)['onedrive_enabled']; win.destroy()
print('GUI Tk/Xvfb: cópia local, sugestão de réplica local, diagnóstico e gravação da configuração: OK')
