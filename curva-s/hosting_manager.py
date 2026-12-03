"""Temporary authorized HTTP connectivity probe; never imports the application or database."""
import ipaddress, threading, time, socket, sys
from http.server import BaseHTTPRequestHandler, HTTPServer

BODY = b'PCM: HTTP connectivity test OK. No operational data.\n'

def private_ipv4(value):
    addr=ipaddress.IPv4Address(value)
    if not any(addr in ipaddress.IPv4Network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
        raise ValueError('Informe um IPv4 privado autorizado.')
    return str(addr)

class Probe(HTTPServer):
    allow_reuse_address=False
    def __init__(self, bind, port, client, duration=90, *, confirmed=False):
        if confirmed is not True: raise ValueError('Confirme a autorização do teste HTTP.')
        self.client=private_ipv4(client); bind=private_ipv4(bind)
        if not 1<=int(port)<=65535 or not 15<=int(duration)<=180: raise ValueError('Porta 1–65535; duração 15–180 segundos.')
        self.duration=int(duration); self.cancel=threading.Event(); self.hits=0; self.denied=0
        super().__init__((bind,int(port)),Handler,bind_and_activate=False)
        try:
            if sys.platform=='win32': self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            self.server_bind(); self.server_activate(); self.timeout=.25
        except BaseException:
            self.server_close(); raise
    def verify_request(self, request, address):
        if address[0]!=self.client:
            self.denied+=1; return False
        return True
    def get_request(self):
        conn,addr=super().get_request(); conn.settimeout(1); return conn,addr
    def run(self):
        deadline=time.monotonic()+self.duration
        try:
            while not self.cancel.is_set() and time.monotonic()<deadline: self.handle_request()
        finally: self.server_close()

class Handler(BaseHTTPRequestHandler):
    server_version='PCM-Probe'; sys_version=''
    def log_message(self,*args): pass
    def do_GET(self):
        if self.path not in ('/','/healthz'):
            self.send_error(404); return
        self.server.hits+=1
        self.send_response(200); self.send_header('Content-Type','text/plain; charset=utf-8'); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(BODY))); self.send_header('Connection','close'); self.end_headers(); self.wfile.write(BODY)
    def do_POST(self): self.send_error(405)


def show(parent, configure, raw):
    import tkinter as tk
    from tkinter import ttk,messagebox
    import corporate_setup as setup
    dlg=tk.Toplevel(parent); dlg.title('PCM | Gerenciador de hospedagem'); dlg.geometry('650x590'); dlg.transient(parent)
    f=ttk.Frame(dlg,padding=16); f.pack(fill='both',expand=True)
    ttk.Label(f,text='Modos de hospedagem',font=('Segoe UI',16,'bold')).pack(anchor='w')
    ttk.Label(f,text='Modo operacional: '+({'iis':'IIS','direct':'Direct HTTPS','http':'Direct HTTP operacional'}.get(raw.get('mode'),'Não configurado')),wraplength=600).pack(anchor='w',pady=5)
    def select_mode(mode):
        close()
        try: configure(mode)
        except Exception as e: messagebox.showerror('Hospedagem',str(e),parent=parent)
    ttk.Button(f,text='Direct HTTPS — configurar',command=lambda:select_mode('direct')).pack(fill='x',pady=4)
    ttk.Button(f,text='IIS — configurar proxy',command=lambda:select_mode('iis')).pack(fill='x',pady=4)
    ttk.Button(f,text='Direct HTTP — operação em rede privada (sem criptografia)',command=lambda:select_mode('http')).pack(fill='x',pady=4)
    ttk.Separator(f).pack(fill='x',pady=8)
    ttk.Label(f,text='Direct HTTP — diagnóstico isolado',font=('Segoe UI',12,'bold')).pack(anchor='w')
    ttk.Label(f,text='Resposta de teste sem login, banco ou cookies. Não altera o servidor ativo nem o firewall. Para comparar na mesma porta, encerre primeiro o servidor operacional.',wraplength=600).pack(anchor='w',pady=4)
    ips=setup.detect_ips(); ip=tk.StringVar(value=raw.get('bind') if raw.get('bind') in ips else ips[0] if len(ips)==1 else ''); port=tk.StringVar(value='8080'); client=tk.StringVar(); msg=tk.StringVar(value='Informe o IP do Android autorizado. Teste dura 90 segundos.')
    for label,var in [('IPv4 local',ip),('Porta de teste',port),('IPv4 do Android',client)]:
        r=ttk.Frame(f); r.pack(fill='x',pady=3); ttk.Label(r,text=label,width=19).pack(side='left'); ttk.Entry(r,textvariable=var).pack(side='left',fill='x',expand=True)
    active=[None,None]
    def poll():
        if not dlg.winfo_exists(): return
        probe,thread=active
        if probe:
            msg.set(f'http://{probe.server_address[0]}:{probe.server_address[1]}/healthz\nRespostas ao Android: {probe.hits} | outras conexões recusadas: {probe.denied}'+(' | Encerrado' if not thread.is_alive() else ' | Em teste'))
            if thread.is_alive(): dlg.after(300,poll)
    def start():
        if active[1] and active[1].is_alive(): return
        try:
            if ip.get() not in setup.detect_ips(): raise ValueError('Escolha um IP desta máquina.')
            if not messagebox.askyesno('Teste autorizado','Confirma a autorização para abrir temporariamente esta porta e testar somente o Android informado? Não serão alteradas políticas de rede.',parent=dlg): return
            probe=Probe(ip.get(),int(port.get()),client.get(),confirmed=True); th=threading.Thread(target=probe.run,daemon=True); active[:]=[probe,th]; th.start(); poll()
        except Exception as e: messagebox.showerror('HTTP',str(e),parent=dlg)
    def stop():
        if active[0]: active[0].cancel.set()
    def close(): stop(); dlg.destroy()
    ttk.Button(f,text='Iniciar teste HTTP (90 s)',command=start).pack(fill='x',pady=5)
    ttk.Button(f,text='Encerrar teste HTTP',command=stop).pack(fill='x')
    def copy_url():
        try:
            url=f'http://{private_ipv4(ip.get())}:{int(port.get())}/healthz'
            dlg.clipboard_clear(); dlg.clipboard_append(url)
        except Exception as e: messagebox.showerror('HTTP',str(e),parent=dlg)
    ttk.Button(f,text='Copiar endereço de teste',command=copy_url).pack(fill='x',pady=3)
    ttk.Label(f,textvariable=msg,wraplength=600).pack(anchor='w',pady=6)
    dlg.protocol('WM_DELETE_WINDOW',close)
