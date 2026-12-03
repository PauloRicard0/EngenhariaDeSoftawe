"""Manual/headless Tk smoke test: xvfb-run -a python tests/qa_network_portability_gui.py."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import tkinter as tk
from unittest.mock import patch
import network_portability as net

root=tk.Tk(); root.geometry("300x180"); checked=[]
def descendants(w):
    for child in w.winfo_children():
        yield child
        yield from descendants(child)
def check():
    widgets=list(descendants(root))
    buttons={w.cget('text'):w for w in widgets if w.winfo_class()=='TButton'}
    try:
        for label in ('Detectar IP','Carregar','Testar porta','Selecionar PEM / chave','Confirmar seleção','Cancelar'):
            assert label in buttons,label
        assert buttons['Confirmar seleção'].winfo_ismapped()
        checked.append(True)
    finally:
        buttons['Cancelar'].invoke()
root.after(300,check)
with patch.object(net.setup,'detect_ips',return_value=['192.168.1.22']):
    result=net.ask(root,dict(mode='direct',origin='https://10.99.254.31:8081',bind='10.99.254.31',port=8081,replica='C:/backup',db='C:/base.sqlite3'))
assert result is None and checked==[True]
root.destroy(); print('Assistente Tk: controles e cancelamento OK')
