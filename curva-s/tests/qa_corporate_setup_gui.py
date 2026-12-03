import tempfile, pathlib, json, socket, tkinter as tk
from tkinter import ttk, messagebox
from unittest.mock import patch
import corporate_setup as s, corporate_server as c, storage
with tempfile.TemporaryDirectory() as tmp:
    root=pathlib.Path(tmp); (root/'dados').mkdir(); storage.Store(root/'dados'/'oficina.sqlite3'); (root/'replica').mkdir()
    conf=root/'corporate.json'; raw=s.defaults(root); raw.update(mode='iis',origin='https://pcm.example',approved_by_it=True,replica='replica')
    with socket.socket() as sock: sock.bind(('127.0.0.1',0)); raw['port']=sock.getsockname()[1]
    c.atomic_json(conf,raw)
    win=tk.Tk(); win.withdraw(); s.show_wizard(win,root,conf,c.atomic_json,lambda:False); win.update()
    def descendants(w):
        for x in w.winfo_children(): yield x; yield from descendants(x)
    widgets=list(descendants(win)); buttons={w.cget('text'):w for w in widgets if isinstance(w,ttk.Button)}
    interval=next(w for w in widgets if isinstance(w,ttk.Combobox) and '1440' in w.cget('values')); interval.set('15')
    with patch.object(messagebox,'showinfo') as info:
        buttons['Testar porta'].invoke(); assert info.called
    buttons['Diagnosticar'].invoke(); win.update(); text=next(w for w in widgets if isinstance(w,tk.Text)).get('1.0','end'); assert 'ERRO |' not in text,text; assert 'Banco de dados' in text
    with patch.object(messagebox,'showinfo'),patch.object(messagebox,'showwarning',side_effect=AssertionError('Unexpected warning')):
        buttons['Salvar configuração'].invoke()
    assert json.loads(conf.read_text())['db']==str(root/'dados'/'oficina.sqlite3')
    assert json.loads(conf.read_text())['backup_interval_minutes']==15
    win.destroy(); print('GUI Tk/Xvfb: abrir, diagnosticar, salvar e reabrir JSON absoluto: OK')
