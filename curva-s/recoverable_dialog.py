"""Recoverable configuration window: independent WM window, no Tk grab.

Block parent input while editing, but allow the user to recover the child
through the parent or its own taskbar entry. Never pin it above other apps.
"""
import tkinter as tk


def active(parent):
    w = getattr(parent, '_pcm_config_dialog', None)
    return w if w is not None and w.winfo_exists() else None


def present(w):
    if not w.winfo_exists():
        return
    w.deiconify()
    w.lift()
    w.focus_set()


def open_dialog(parent, title, width, height):
    existing = active(parent)
    if existing is not None:
        present(existing)
        return None
    w = tk.Toplevel(parent)
    w.withdraw()
    w.title(title)
    # Deliberately not transient: Windows can expose this window in the taskbar.
    sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
    width, height = min(width, max(1, sw-40)), min(height, max(1, sh-100))
    w.geometry(f'{width}x{height}+{max(0,(sw-width)//2)}+{max(0,(sh-height)//2)}')
    w.minsize(min(600,width), min(420,height))
    parent._pcm_config_dialog = w
    tag = f'PCMConfigGuard{id(w)}'
    tagged = []
    old_close = parent.protocol('WM_DELETE_WINDOW')

    def recover(_event=None):
        present(w)
        return 'break'

    # Guard parent input before the widget/class bindings. Do not block the
    # OS, other applications, the configuration window, or its native dialogs.
    def guard(widget):
        if widget.winfo_toplevel() != parent:
            return
        widget.bindtags((tag, *widget.bindtags()))
        tagged.append(widget)
        for child in widget.winfo_children():
            guard(child)

    guard(parent)
    events = ('<ButtonPress>', '<ButtonRelease>', '<KeyPress>', '<MouseWheel>')
    for event in events:
        parent.bind_class(tag, event, recover)
    parent.protocol('WM_DELETE_WINDOW', recover)
    w.protocol('WM_DELETE_WINDOW', w.destroy)
    w.bind('<Escape>', lambda _event: w.destroy())

    def cleanup(event):
        if event.widget != w:
            return
        parent._pcm_config_dialog = None
        if not parent.winfo_exists():
            return
        for widget in tagged:
            if widget.winfo_exists():
                widget.bindtags(tuple(t for t in widget.bindtags() if t != tag))
        for sequence in events:
            parent.unbind_class(tag, sequence)
        # Restore Tcl callback script, not a Python function wrapping it.
        parent.tk.call('wm', 'protocol', parent._w, 'WM_DELETE_WINDOW', old_close)
        parent.after_idle(lambda: present(parent) if parent.winfo_exists() else None)

    w.bind('<Destroy>', cleanup, add='+')
    w.after_idle(lambda: present(w))
    return w
