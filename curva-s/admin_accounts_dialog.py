"""PCM Server → Acesso e rede → Contas de administrador (12.6).

Cria o primeiro administrador de um banco novo, redefine a senha de um administrador que a perdeu e gera códigos de
recuperação. É a única tela que faz isso sem sessão web: quem está no computador servidor já tem acesso ao banco.
"""
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import local_admin
from storage import Store

STATUS_TEXT = {
    'no_accounts': 'Banco sem nenhuma conta. Crie o administrador para liberar o acesso pela web.',
    'no_admin': 'Há contas, mas nenhum administrador ativo. Crie ou redefina um administrador.',
    'ready': 'Administradores ativos: {admins}.',
}


def database_path(config):
    import pcm_install
    path = Path(config)
    c = pcm_install.read_config(path, path.parent)
    db = Path(c['db'])
    if not db.is_file():
        raise ValueError('Banco configurado não encontrado: ' + str(db))
    return db


def summary(store):
    state = local_admin.status(store)
    text = STATUS_TEXT[state['setup']].format(admins=', '.join(state['admins']) or '—')
    if state['collisions']:
        text += '\nAtenção: logins que só diferem em maiúsculas: ' + '; '.join(' / '.join(g) for g in state['collisions']) + \
                '. Só a grafia exata entra até que uma das contas seja renomeada ou desativada.'
    return state, text


def show(parent, config, open_dialog=None):
    from recoverable_dialog import open_dialog as default_open
    try:
        store = Store(database_path(config))
    except (OSError, ValueError) as error:
        messagebox.showerror('PCM | Contas de administrador', str(error), parent=parent)
        return None
    dlg = (open_dialog or default_open)(parent, 'PCM | Contas de administrador', 720, 600)
    if dlg is None:
        return None
    frame = ttk.Frame(dlg, padding=16)
    frame.pack(fill='both', expand=True)
    ttk.Label(frame, text='Contas de administrador', font=('Segoe UI', 16, 'bold')).pack(anchor='w')
    status = tk.StringVar()
    ttk.Label(frame, textvariable=status, wraplength=660, justify='left').pack(anchor='w', pady=(4, 12))
    form = ttk.Frame(frame)
    form.pack(fill='x')
    values = {key: tk.StringVar() for key in ('name', 'display', 'password', 'repeat')}
    rows = (('Login do administrador', 'name', ''), ('Nome de exibição (opcional)', 'display', ''),
            ('Nova senha (12+ caracteres)', 'password', '•'), ('Repita a senha', 'repeat', '•'))
    for row, (label, key, mask) in enumerate(rows):
        ttk.Label(form, text=label).grid(row=row, column=0, sticky='w', pady=3, padx=(0, 10))
        ttk.Entry(form, textvariable=values[key], show=mask, width=40).grid(row=row, column=1, sticky='ew', pady=3)
    form.columnconfigure(1, weight=1)
    note = ttk.Label(frame, text='Se o login já é de um administrador, a senha é redefinida e a conta reativada. '
                                 'Todas as sessões dessa conta são encerradas e a ação fica no histórico.',
                     wraplength=660, foreground='#516b5e')
    note.pack(anchor='w', pady=(8, 8))
    codes_box = ttk.LabelFrame(frame, text='Códigos de recuperação (mostrados uma única vez)', padding=8)
    codes = tk.Text(codes_box, height=6, font=('Consolas', 11), state='disabled')
    codes.pack(fill='both', expand=True)
    buttons = ttk.Frame(codes_box)
    buttons.pack(fill='x', pady=(6, 0))

    def refresh():
        state, text = summary(store)
        status.set(text)
        if not values['name'].get() and state['admins']:
            values['name'].set(state['admins'][0])
        return state

    def show_codes(name, items):
        codes.configure(state='normal')
        codes.delete('1.0', 'end')
        codes.insert('1.0', f'PCM Maity — códigos de recuperação de {name}\nCada código vale uma vez. Guarde em local seguro.\n\n'
                     + '\n'.join(items))
        codes.configure(state='disabled')
        codes_box.pack(fill='both', expand=True, pady=(4, 0))

    def copy_codes():
        dlg.clipboard_clear()
        dlg.clipboard_append(codes.get('1.0', 'end').strip())

    def save_codes():
        target = filedialog.asksaveasfilename(parent=dlg, title='Salvar códigos de recuperação', defaultextension='.txt',
                                              initialfile='pcm-codigos-recuperacao.txt', filetypes=[('Texto', '*.txt')])
        if target:
            Path(target).write_text(codes.get('1.0', 'end').strip() + '\n', encoding='utf-8')

    ttk.Button(buttons, text='Copiar', command=copy_codes).pack(side='left')
    ttk.Button(buttons, text='Salvar em arquivo…', command=save_codes).pack(side='left', padx=6)

    def apply():
        name = ' '.join(values['name'].get().split())
        password, repeat = values['password'].get(), values['repeat'].get()
        if not name:
            messagebox.showwarning('PCM', 'Informe o login do administrador.', parent=dlg); return
        if password != repeat:
            messagebox.showwarning('PCM', 'As senhas não conferem.', parent=dlg); return
        try:
            result = local_admin.set_admin(store, name, password, display=values['display'].get().strip())
        except ValueError as error:
            messagebox.showerror('PCM', str(error), parent=dlg); return
        values['password'].set(''); values['repeat'].set('')
        refresh()
        show_codes(result['name'], result['codes'])
        messagebox.showinfo('PCM', ('Administrador criado: ' if result['created'] else 'Senha redefinida: ') + result['name']
                            + '.\nGuarde os códigos de recuperação antes de fechar.', parent=dlg)

    def only_codes():
        name = ' '.join(values['name'].get().split())
        if not name:
            messagebox.showwarning('PCM', 'Informe o login do administrador.', parent=dlg); return
        if not messagebox.askyesno('PCM', 'Gerar 10 códigos novos? Os anteriores deixam de valer.', parent=dlg):
            return
        try:
            show_codes(name, local_admin.recovery_codes(store, name))
        except ValueError as error:
            messagebox.showerror('PCM', str(error), parent=dlg)

    actions = ttk.Frame(frame)
    actions.pack(fill='x', pady=(4, 8))
    ttk.Button(actions, text='Criar ou redefinir administrador', style='Primary.TButton', command=apply).pack(side='left')
    ttk.Button(actions, text='Somente gerar novos códigos', command=only_codes).pack(side='left', padx=6)
    ttk.Button(actions, text='Fechar', command=dlg.destroy).pack(side='right')
    refresh()
    dlg.deiconify()
    return dlg
