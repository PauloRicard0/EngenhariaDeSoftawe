"""Tk window using mocked Windows task status; no actual Windows registration."""
import sys, tempfile, time
from pathlib import Path
from unittest.mock import patch
import tkinter as tk
from tkinter import ttk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import windows_startup as w
from recoverable_dialog import active
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as d:
    home=Path(d); cfg=home/'config'/'corporate.json'; cfg.parent.mkdir(); cfg.write_text('{}')
    task=w.parse_task(w.task_definition(ROOT,home,r'MAITY\pcm',mode='boot',delay=120,restarts=5))
    win=tk.Tk(); win.geometry('700x490')
    with patch.object(w,'_system',return_value=home),patch.object(w,'current_user',return_value=r'MAITY\operador'),patch.object(w,'query',return_value=task),patch('pcm_install.config_path',return_value=cfg):
        w.show(win,ROOT); dlg=active(win); assert dlg is not None
        def descendants(root):
            for x in root.winfo_children(): yield x; yield from descendants(x)
        deadline=time.monotonic()+5
        while time.monotonic()<deadline:
            win.update(); time.sleep(.05)
            labels=[x.cget('text') for x in descendants(dlg) if isinstance(x,ttk.Label)]
            if any('MAITY\\pcm' in x for x in labels): break
        else: raise AssertionError(labels)
        for width,height in [(770,650),(650,490),(600,420)]:
            dlg.geometry(f'{width}x{height}+0+0'); win.update()
            buttons=[x for x in descendants(dlg) if isinstance(x,ttk.Button) and x.cget('text') in ('Cadastrar','Consultar tarefa','Testar partida','Abrir log','Remover','Fechar')]
            assert len(buttons)==6
            for b in buttons:
                assert b.winfo_ismapped() and b.winfo_rooty()+b.winfo_height()<=dlg.winfo_rooty()+dlg.winfo_height(),(width,height,b.cget('text'))
        dlg.destroy(); win.update(); assert active(win) is None
    win.destroy()
    print('Tk: consulta de tarefa existente e seis ações acessíveis em 770×650, 650×490 e 600×420 (Windows simulado).')
