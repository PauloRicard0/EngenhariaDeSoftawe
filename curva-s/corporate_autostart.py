"""Partida não interativa do PCM a partir da configuração autorizada existente.
Não instala certificados no Windows, não altera firewall e não escolhe entre bancos divergentes.
"""
import json, os, shutil, uuid, ipaddress
from pathlib import Path
import corporate_setup as setup
import onedrive_support as od
import storage
import certificate_lifecycle as lifecycle


def prepare(config, *, migrate=False, output=print):
    config=Path(config).resolve(); root=config.parent
    if not config.is_file():
        raise ValueError('Primeira instalação: salve a configuração autorizada no assistente uma vez.')
    raw=json.loads(config.read_text(encoding='utf-8-sig'))
    if raw.get('approved_by_it') is not True:
        raise ValueError('A configuração ainda não registra autorização da TI.')
    c=setup.normalize(raw,root)
    source=Path(c['db'])
    if not source.is_file(): raise ValueError('Banco configurado não encontrado: '+str(source)+'\nSelecione o banco correto no assistente. Nenhum banco vazio será criado.')
    migration=setup.synced_path(source)
    if migration:
        dest=od.local_database_default().resolve()
        if dest.exists(): raise ValueError('Existe um banco local. Selecione explicitamente o banco operacional correto; não será substituído nem escolhido automaticamente.')
        if not migrate: raise ValueError('Banco ainda no OneDrive. Use Preparar banco local no assistente ou a opção de migração confirmada.')
    rows=setup.diagnostics({**c,'db':str(dest)} if migration else c,root)
    errors=[]
    for name,status,message in rows:
        if migration and name=='Banco de dados': continue
        output(f'{status} | {name}: {message}')
        if status=='ERRO': errors.append(name+': '+message)
    if errors: raise ValueError('\n'.join(errors))
    if migration:
        import corporate_server as server
        # Local lock serializes preparation on this machine. Port and all other
        # instances must be stopped, as confirmed by the operator beforehand.
        dest.parent.mkdir(parents=True,exist_ok=True)
        with server.exclusive(dest.parent/'preparacao.lock'):
            od.prepare_local_database(source,dest,stopped=True)
            c['db']=str(dest)
            backup=dest.parent/'config_backups'; backup.mkdir(exist_ok=True)
            shutil.copyfile(config,backup/('corporate-'+uuid.uuid4().hex+'.json'))
            server.atomic_json(config,c)
        output('Banco preparado localmente; origem intacta. Novas partidas usarão o banco local.')
        output(f'Banco: {dest}')
    return c


def bootstrap_local(config, *, ip=None, output=print):
    """Explicit operator opt-in: prepare direct LAN using a single existing DB.
    Never changes an IIS config, never replaces a database or existing corporate PEM.
    """
    from Configurar_PCM_OneDrive import install_crypto, generate_tls, validate_tls, save_config
    from urllib.parse import urlsplit
    import corporate_server as server
    config=Path(config).resolve(); root=config.parent
    raw=setup.defaults(root)
    if config.exists():
        raw.update(json.loads(config.read_text(encoding='utf-8-sig')))
        if raw['mode']!='direct': raise ValueError('Configuração IIS existente: preserve-a ou altere o modo explicitamente no assistente.')
    raw['approved_by_it']=True  # explicit operator invocation of this mode
    raw['auto_start']=True
    raw['auto_prepare_local']=True
    raw['mode']='direct'
    c=setup.normalize(raw,root)
    candidates=setup.detect_ips()
    chosen=ip or (c['bind'] if c['bind'] in candidates else (candidates[0] if len(candidates)==1 else None))
    if not chosen: raise ValueError('Mais de um IPv4 ou nenhum IPv4 identificado. Use --ip com o endereço autorizado.')
    addr=ipaddress.IPv4Address(chosen)
    if not any(addr in ipaddress.ip_network(net) for net in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
        raise ValueError('Preparação automática de rede local exige IPv4 privado RFC1918.')
    if str(addr) not in candidates: raise ValueError('IPv4 não pertence a uma interface identificada neste computador.')
    old_origin=c.get('origin','')
    if old_origin:
        host=urlsplit(old_origin).hostname
        if host and host != str(addr):
            try: ipaddress.IPv4Address(host)
            except ValueError: raise ValueError('DNS já configurado: não será substituído automaticamente.')
    c['bind']=str(addr); c['origin']=f'https://{addr}:{c["port"]}'
    source=Path(c['db']); dest=od.local_database_default().resolve()
    if not source.is_file(): raise ValueError('Banco configurado não encontrado: '+str(source))
    if setup.synced_path(source) and dest.exists(): raise ValueError('Banco local já existe; selecione explicitamente a origem operacional no assistente.')
    # Port check before any changes; no termination of an unknown process.
    import socket
    with socket.socket() as sock:
        if os.name=='nt': sock.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        sock.bind((str(addr),c['port']))
    with storage.readonly(source) as db:
        storage.verify_database(db)
        if db.execute('PRAGMA user_version').fetchone()[0]!=storage.SCHEMA_VERSION: raise ValueError('Esquema incompatível.')
    if not c.get('replica'):
        c['replica']=str((root/'PCM_Backups').resolve())
    replica=Path(c['replica'])
    if replica.is_relative_to(dest.parent if setup.synced_path(source) else source.parent): raise ValueError('Réplica deve ser independente do banco.')
    replica.mkdir(parents=True,exist_ok=True)
    local=dest.parent.parent
    if setup.synced_path(local): raise ValueError('Pasta local padrão está sincronizada.')
    cert=Path(c['tls_cert']) if c['tls_cert'] else None; key=Path(c['tls_key']) if c['tls_key'] else None
    install_crypto()
    generated=lifecycle.managed_pair(c)
    if cert and key and not generated:
        # Do not replace corporate certs or relocate their private keys silently.
        if setup.synced_path(key): raise ValueError('Chave corporativa sincronizada: importe uma chave local protegida pelo assistente.')
        validate_tls(cert,key,str(addr))
    elif cert and key and not setup.synced_path(key):
        try:
            validate_tls(cert,key,str(addr))
            if lifecycle.needs_renewal(c): cert,key=generate_tls(local/'certificados_teste',str(addr),lifecycle.DAYS)
        except (OSError,ValueError): cert,key=generate_tls(local/'certificados_teste',str(addr),lifecycle.DAYS)
    else:
        if (cert or key) and not generated: raise ValueError('Par PEM incompleto; confira a configuração.')
        cert,key=generate_tls(local/'certificados_teste',str(addr),lifecycle.DAYS)
    c['tls_cert']=str(cert); c['tls_key']=str(key)
    if generated or (cert.parent/'pcm-generated.json').is_file() and lifecycle.managed_pair({**c,'tls_managed':None}): c['tls_managed']=True
    if setup.synced_path(source):
        # Check all other requirements before copying; retain original database.
        rows=setup.diagnostics({**c,'db':str(dest)},root)
        errs=[n+': '+m for n,s,m in rows if s=='ERRO' and n!='Banco de dados']
        if errs: raise ValueError('\n'.join(errs))
        dest.parent.mkdir(parents=True,exist_ok=True)
        with server.exclusive(dest.parent/'preparacao.lock'):
            od.prepare_local_database(source,dest,stopped=True)
        c['db']=str(dest)
    rows=setup.diagnostics(c,root)
    errs=[n+': '+m for n,s,m in rows if s=='ERRO']
    if errs: raise ValueError('\n'.join(errs))
    save_config(root,c,local)
    output('Configuração local gravada: '+str(config))
    output('Certificado de teste, se gerado, não foi instalado como confiável no Windows.')
    return c
