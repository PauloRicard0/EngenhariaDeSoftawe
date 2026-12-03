"""Real Tk widget tests under Xvfb; native Windows taskbar is not simulated."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch
from recoverable_dialog import open_dialog, active
import network_portability as net

root=tk.Tk(); root.geometry('300x200'); calls=[]
b=ttk.Button(root,text='Ação do painel',command=lambda:calls.append('action')); b.pack()
root.protocol('WM_DELETE_WINDOW',lambda:calls.append('close'))
root.update(); original=b.bindtags(); original_close=root.protocol('WM_DELETE_WINDOW')
for _ in range(3):
    w=open_dialog(root,'Configuração',800,690); root.update()
    assert active(root)==w and not w.transient() and w.grab_current() is None
    assert w.winfo_ismapped()
    assert open_dialog(root,'Outra',500,500) is None
    w.withdraw(); root.update(); assert w.state()=='withdrawn'
    b.event_generate('<ButtonPress-1>',x=5,y=5); b.event_generate('<ButtonRelease-1>',x=5,y=5); root.update()
    assert w.state()=='normal' and not calls
    w.withdraw(); root.update(); root.tk.eval(root.protocol('WM_DELETE_WINDOW')); root.update()
    assert w.state()=='normal' and not calls
    w.focus_force(); root.update(); w.event_generate('<Escape>'); root.update()
    assert active(root) is None and b.bindtags()==original and root.protocol('WM_DELETE_WINDOW')==original_close
    assert root.grab_current() is None
b.invoke(); assert calls==['action']
# Exercise actual network form, including footer on a short display and no config commit on cancel.
checked=[]
def descendants(w):
    for child in w.winfo_children():
        yield child
        yield from descendants(child)
def check():
    w=active(root); assert w is not None
    buttons={x.cget('text'):x for x in descendants(w) if x.winfo_class()=='TButton'}
    try:
        assert w.grab_current() is None and not w.transient()
        for k in ('Testar porta','Confirmar seleção','Cancelar'):
            button=buttons[k]; assert button.winfo_ismapped()
            assert button.winfo_rooty()+button.winfo_height() <= w.winfo_rooty()+w.winfo_height()
        w.withdraw(); root.update(); b.event_generate('<ButtonPress-1>',x=5,y=5); root.update(); assert w.state()=='normal'
        checked.append(True)
    finally: buttons['Cancelar'].invoke()
root.after(250,check)
with patch.object(net.setup,'detect_ips',return_value=['192.168.1.22']):
    result=net.ask(root,dict(mode='direct',origin='https://10.99.254.31:8081',bind='10.99.254.31',port=8081,replica='C:/backup',db='C:/base.sqlite3'))
assert result is None and checked==[True] and active(root) is None
root.destroy(); print('Tk: 3 ciclos de perda/recuperação, Esc, proteção do painel, restauração de bindings e formulário de rede OK')
