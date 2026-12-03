"""Local TLS administration. Never installs trust anchors or exports private keys."""
import datetime as dt
import hashlib
import ipaddress
import json
import socket
import ssl
from pathlib import Path
from urllib.parse import urlsplit

import certificate_lifecycle as lifecycle
from deployment import operational_origin


def endpoint(c):
    if c.get('mode') not in ('direct', 'iis'):
        raise ValueError('HTTP não utiliza TLS. Configure HTTPS ou IIS primeiro.')
    u = urlsplit(operational_origin(c['origin'], c['mode'], c.get('bind')))
    return u.hostname, u.port or 443


def leaf(path):
    from cryptography import x509
    return x509.load_pem_x509_certificate(Path(path).read_bytes())


def san_matches(cert, host):
    from cryptography import x509
    try:
        san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    except x509.ExtensionNotFound:
        return False
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        name = host.lower().rstrip('.')
        names = [n.lower().rstrip('.') for n in san.get_values_for_type(x509.DNSName)]
        return any(name == n or (n.startswith('*.') and name.endswith(n[1:]) and name.count('.') == n.count('.')) for n in names)
    return addr in san.get_values_for_type(x509.IPAddress)


def configured_info(c):
    host, _ = endpoint(c)
    if c['mode'] == 'iis':
        return {'status': 'external', 'message': 'TLS termina no IIS. Use Testar HTTPS publicado; a configuração do certificado cabe à TI.'}
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    cert = leaf(c['tls_cert'])
    try:
        san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        names = [str(n.value) for n in san if isinstance(n, (x509.DNSName, x509.IPAddress))]
    except x509.ExtensionNotFound:
        names = []
    info = lifecycle.certificate_info(c)
    info.update(subject=cert.subject.rfc4514_string(), issuer=cert.issuer.rfc4514_string(),
                san=names, host_matches=san_matches(cert, host), self_issued=cert.subject == cert.issuer,
                fingerprint=cert.fingerprint(hashes.SHA256()).hex())
    try:
        import corporate_setup as setup
        if setup.synced_path(c['tls_key']):
            raise ValueError('Chave em pasta sincronizada.')
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(c['tls_cert'], c['tls_key'], password=lambda: '')
        info['pair_ok'] = True
    except (OSError, ValueError, ssl.SSLError):
        info['pair_ok'] = False
    return info


def probe(c, timeout=4):
    """Strict TLS handshake against the configured URL, using this Python trust store.
    No unverified fallback, credentials, HTTP request, redirect or trust installation.
    """
    host, port = endpoint(c)
    try:
        ctx = ssl.create_default_context()
        ctx.hostname_checks_common_name = False
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        with socket.create_connection((host, port), timeout=timeout) as sock:
            with ctx.wrap_socket(sock, server_hostname=host) as tls:
                return {'status': 'trusted_local', 'tls': tls.version(),
                        'fingerprint': hashlib.sha256(tls.getpeercert(binary_form=True)).hexdigest(),
                        'message': 'Cadeia e identidade verificadas pelo Python desta máquina. Teste também os navegadores e dispositivos.'}
    except ssl.SSLCertVerificationError as e:
        return {'status': 'untrusted', 'code': e.verify_code, 'message': e.verify_message}
    except (OSError, ssl.SSLError) as e:
        return {'status': 'unreachable', 'message': str(e)}


def report(c, live=None):
    lines = ['PCM | Diagnóstico HTTPS', 'Data UTC: '+dt.datetime.now(dt.timezone.utc).isoformat(),
             'Modo: '+str(c.get('mode')), 'Origem: '+str(c.get('origin'))]
    try:
        info = configured_info(c)
        if info.get('status') == 'external':
            lines.append(info['message'])
        else:
            lines.extend(['Validade: '+lifecycle.describe(info), 'Titular: '+info['subject'], 'Emissor: '+info['issuer'],
                          'SAN: '+(', '.join(info['san']) or 'ausente'),
                          'Identidade URL/SAN: '+('compatível' if info['host_matches'] else 'INCOMPATÍVEL'),
                          'Par certificado/chave: '+('carregado' if info['pair_ok'] else 'inválido/inacessível'),
                          'Autoemitido: '+('sim (não comprova confiança)' if info['self_issued'] else 'não'),
                          'SHA-256 folha: '+info['fingerprint']])
    except Exception as e:
        info = {}; lines.append('Certificado local: '+str(e))
    if live:
        lines.append('Teste publicado: '+live['status']+' — '+live['message'])
        if 'code' in live: lines.append('Código OpenSSL: '+str(live['code']))
        if 'tls' in live: lines.append('Protocolo: '+live['tls'])
        if 'fingerprint' in live:
            lines.append('SHA-256 servido: '+live['fingerprint'])
            if info.get('fingerprint') and info['fingerprint'] != live['fingerprint']:
                lines.append('ALERTA: certificado servido difere do certificado configurado.')
    else:
        lines.append('Confiança do HTTPS publicado: ainda não testada.')
    lines.append('A confiança em Android, Chrome, Edge e TV deve ser validada em cada dispositivo. Não ignore alertas; solicite à TI uma cadeia confiável e SAN correto. Nenhum certificado raiz foi instalado.')
    return '\n'.join(lines)


def export_public(c, destination):
    from cryptography.hazmat.primitives import serialization
    if c.get('mode') != 'direct':
        raise ValueError('Exportação local disponível somente no Direct HTTPS; solicite o certificado ao IIS/TI.')
    # Parse and reserialize exactly the public leaf, even if source contains a chain/key.
    data = leaf(c['tls_cert']).public_bytes(serialization.Encoding.PEM)
    with Path(destination).open('xb') as out:
        out.write(data)


def replace(config, operation, *, cert=None, key=None, days=365):
    import pcm_install as p
    import corporate_setup as setup
    import corporate_server as server
    from Configurar_PCM_OneDrive import generate_tls, import_tls, require_local
    cfg = Path(config).resolve()
    if cfg.name != 'corporate.json': raise ValueError('Configuração inválida.')
    with server.exclusive(cfg.parent/'install.lock'), server.exclusive(cfg.parent/'instance.lock'):
        raw = json.loads(cfg.read_text(encoding='utf-8-sig'))
        c = p.read_config(cfg, cfg.parent)
        if c['mode'] != 'direct': raise ValueError('Alterações locais apenas no Direct HTTPS. IIS é administrado pela TI.')
        if p.locked_db(c['db']): raise ValueError('Pare o servidor antes de alterar certificados.')
        host, _ = endpoint(c)
        if operation == 'generate':
            from hosting_manager import private_ipv4
            if private_ipv4(host) != c['bind'] or host not in setup.detect_ips():
                raise ValueError('Geração de teste exige o IPv4 privado local autorizado na URL. Para DNS, importe certificado da TI.')
            cp, kp = generate_tls(lifecycle.generated_base(), host, days)
            changes = {'tls_cert': str(cp), 'tls_key': str(kp), 'tls_managed': True}
        elif operation == 'import':
            require_local(Path(key).resolve())
            cp, kp = import_tls(lifecycle.generated_base().parent/'certificados_corporativos', Path(cert), Path(key), host)
            changes = {'tls_cert': str(cp), 'tls_key': str(kp), 'tls_managed': False}
        elif operation == 'renew':
            new = lifecycle.prepare_rotation(c)
            changes = {k: new[k] for k in ('tls_cert', 'tls_key', 'tls_managed')}
        else: raise ValueError('Operação desconhecida.')
        if p.locked_db(c['db']) or json.loads(cfg.read_text(encoding='utf-8-sig')) != raw:
            raise ValueError('Configuração mudou ou servidor iniciou. Nenhuma substituição realizada.')
        p.persist({**raw, **changes}, cfg)
    return changes


def show(parent, config, *, can_edit=None):
    import tkinter as tk
    import threading, queue, webbrowser
    from tkinter import ttk, messagebox, filedialog, simpledialog
    import pcm_install as p
    cfg = Path(config)
    win = tk.Toplevel(parent); win.title('PCM | Central de certificados HTTPS'); win.geometry('840x650'); win.minsize(620, 500)
    frame = ttk.Frame(win, padding=15); frame.pack(fill='both', expand=True)
    ttk.Label(frame, text='Central de certificados HTTPS', font=('Segoe UI', 17, 'bold')).pack(anchor='w')
    ttk.Label(frame, text='Diagnóstico local e publicado • alterações somente com servidor parado • confiança dos clientes pela TI', wraplength=760).pack(anchor='w', pady=6)
    bar = ttk.Frame(frame); bar.pack(fill='x'); actions = ttk.Frame(frame); actions.pack(fill='x', pady=6)
    status = tk.StringVar(value=''); ttk.Label(frame, textvariable=status, wraplength=760).pack(anchor='w')
    area = ttk.Frame(frame); area.pack(fill='both', expand=True)
    text = tk.Text(area, wrap='word', state='disabled', font=('Consolas', 10)); scroll = ttk.Scrollbar(area, command=text.yview); text.configure(yscrollcommand=scroll.set); scroll.pack(side='right', fill='y'); text.pack(side='left', fill='both', expand=True)
    current = ''; busy = False
    def read(): return p.read_config(cfg, cfg.parent)
    def paint(value):
        nonlocal current
        current = value; text.configure(state='normal'); text.delete('1.0', 'end'); text.insert('1.0', value); text.configure(state='disabled')
    def refresh():
        if busy: return
        try: paint(report(read()))
        except Exception as e: paint('Configuração indisponível: '+str(e))
    def test():
        nonlocal busy
        if busy: return
        try: c = read(); endpoint(c)
        except Exception as e: messagebox.showerror('HTTPS', str(e), parent=win); return
        busy = True; status.set('Testando cadeia e identidade do endereço publicado…'); q = queue.Queue()
        def worker():
            try: q.put(report(c, probe(c)))
            except Exception as e: q.put(str(e))
        def poll():
            nonlocal busy
            if q.empty(): win.after(150, poll); return
            busy = False; status.set('Teste concluído nesta máquina.'); paint(q.get())
        threading.Thread(target=worker, daemon=True).start(); win.after(150, poll)
    def save_report():
        dest = filedialog.asksaveasfilename(parent=win, defaultextension='.txt', initialfile='PCM-diagnostico-HTTPS.txt')
        if dest: Path(dest).write_text(current, encoding='utf-8')
    def export():
        c = read(); dest = filedialog.asksaveasfilename(parent=win, defaultextension='.cer', initialfile='PCM-certificado-publico.cer')
        if dest:
            export_public(c, dest); messagebox.showinfo('Exportação', 'Somente certificado público PEM exportado. Não contém chave privada. Confiança deve ser autorizada pela TI.', parent=win)
    def change(op):
        if busy: raise ValueError('Aguarde o término do teste HTTPS.')
        if can_edit and not can_edit(): raise ValueError('Aguarde a partida ou encerre o servidor.')
        c = read()
        if c['mode'] != 'direct' or p.locked_db(c['db']): raise ValueError('Selecione Direct HTTPS e pare o servidor.')
        args = {}
        if op == 'generate':
            days = simpledialog.askinteger('Certificado de teste', 'Validade em dias (2–365):', initialvalue=365, minvalue=2, maxvalue=365, parent=win)
            if days is None: return
            args['days'] = days
        elif op == 'import':
            args['cert'] = filedialog.askopenfilename(parent=win, title='Certificado PEM / cadeia da TI')
            if not args['cert']: return
            args['key'] = filedialog.askopenfilename(parent=win, title='Chave PEM local protegida')
            if not args['key']: return
        if not messagebox.askyesno('Confirmar alteração', 'Confirma autorização da TI? A configuração anterior será preservada. Certificados de teste/renovados podem exigir nova confiança nos clientes. Nenhuma confiança será instalada automaticamente.', parent=win): return
        replace(cfg, op, **args); refresh(); status.set('Configuração salva. Inicie o servidor e teste o HTTPS publicado.')
    def guarded(fn):
        def call():
            try: fn()
            except Exception as e: messagebox.showerror('Certificados', str(e), parent=win)
        return call
    for name, fn in [('Atualizar diagnóstico', refresh), ('Testar HTTPS publicado', test), ('Exportar relatório TI', save_report), ('Abrir Mobile Check', lambda: webbrowser.open(read()['origin'].rstrip('/')+'/mobile-check'))]:
        ttk.Button(bar, text=name, command=guarded(fn)).grid(row=0 if name in ('Atualizar diagnóstico', 'Testar HTTPS publicado') else 1, column=0 if name in ('Atualizar diagnóstico','Exportar relatório TI') else 1, sticky='ew', padx=3, pady=2)
    for name, fn in [('Gerar teste', lambda: change('generate')), ('Importar PEM da TI', lambda: change('import')), ('Renovar teste', lambda: change('renew')), ('Exportar certificado público', export)]:
        ttk.Button(actions, text=name, command=guarded(fn)).grid(row=0 if name in ('Gerar teste','Importar PEM da TI') else 1, column=0 if name in ('Gerar teste','Renovar teste') else 1, sticky='ew', padx=3, pady=2)
    for panel in (bar, actions):
        for col in range(2): panel.columnconfigure(col, weight=1)
    refresh()
