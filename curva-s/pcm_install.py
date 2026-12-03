"""PCM: instalação/reconfiguração Python sem perguntas. Uma instância por conta Windows."""
import argparse, ipaddress, json, os, re, sys, time, webbrowser, subprocess
from pathlib import Path
from urllib.parse import urlsplit
import corporate_setup as setup
import onedrive_support as od
import certificate_lifecycle as life
from Configurar_PCM_OneDrive import verify_db, require_local, install_crypto, generate_tls, validate_tls, save_config, check_port
from deployment import https_origin, operational_origin

ROOT=Path(__file__).resolve().parent

def config_path():
    return od.local_database_default().resolve().parent.parent/'config'/'corporate.json'

def read_config(path, root):
    raw=json.loads(Path(path).read_text(encoding='utf-8-sig'))
    if not isinstance(raw,dict) or raw.get('approved_by_it') is not True:
        raise ValueError('Configuração não autorizada.')
    c=setup.normalize({**setup.defaults(root),**raw},root)
    if c['mode'] not in ('direct','iis','http'): raise ValueError('Modo inválido.')
    operational_origin(c['origin'],c['mode'],c['bind'])
    if urlsplit(c['origin']).hostname=='pcm.empresa.example': raise ValueError('Configuração de exemplo.')
    return c

def persist(c, cfg=None):
    cfg=Path(cfg or config_path()); cfg.parent.mkdir(parents=True,exist_ok=True)
    require_local(cfg)
    # save_config writes atomically and preserves prior versions outside the project.
    return save_config(cfg.parent,c,od.local_database_default().resolve().parent.parent)

def locked_db(db):
    import corporate_server as server
    lock=Path(db).parent/'corporate'/'server.lock'
    if not lock.exists(): return False
    try:
        with server.exclusive(lock): return False
    except OSError: return True

def stop_if_running(c, timeout=None, report=None):
    import corporate_server as server
    from backup_worker import SHUTDOWN_TIMEOUT_SECONDS
    timeout=SHUTDOWN_TIMEOUT_SECONDS if timeout is None else timeout
    if not isinstance(timeout,(int,float)) or not 0<timeout<=SHUTDOWN_TIMEOUT_SECONDS:
        raise ValueError('Prazo de encerramento inválido.')
    if not locked_db(c['db']): return
    server.request_stop(c)
    limit=time.monotonic()+timeout
    last_status=None;last_report=-float('inf')
    while locked_db(c['db']):
        if time.monotonic()>=limit: raise ValueError('O servidor ainda está encerrando. Nenhum processo foi forçado a parar.')
        if report is not None:
            try:state=json.loads((server.runtime(c)/'state.json').read_text(encoding='utf-8'))
            except (OSError,ValueError):state={}
            if not isinstance(state,dict):state={}
            current=state.get('status','Aguardando encerramento')
            stamp=time.monotonic()
            if current!=last_status or stamp-last_report>=10:
                job=state.get('backup_job') or {}
                if not isinstance(job,dict):job={}
                detail=(' · cópia '+str(job.get('elapsed_seconds',0))+' / '+str(job.get('timeout_seconds','—'))+' s') if job.get('running') else ''
                heartbeat=state.get('heartbeat',0)
                if not isinstance(heartbeat,(int,float)):heartbeat=0
                report(str(current)+detail+(' · sem sinal recente do supervisor' if time.time()-heartbeat>90 else ''))
                last_status=current;last_report=stamp
        time.sleep(.5)

def find_db(root, explicit=None, previous=None):
    dest=od.local_database_default().resolve()
    if explicit:
        source=setup.resolve_path(explicit,root); verify_db(source)
        if dest.exists() and source!=dest:
            raise ValueError('Já existe banco local. Não será substituído. Use o banco local ou restaure em pasta independente após arquivá-lo.')
        return source
    if previous:
        p=Path(previous['db'])
        if not p.is_file(): raise ValueError('Banco da configuração anterior não localizado. Recupere o backup; não será usado outro banco automaticamente: '+str(p))
        verify_db(p); return p
    paths={p.resolve() for folder in (root,root/'dados') if folder.is_dir() for pat in ('*.sqlite3','*.db','*.sqlite') for p in folder.glob(pat) if p.is_file()}
    if dest.is_file(): paths.add(dest)
    valid=[]
    for p in sorted(paths):
        # An invalid explicitly named file is not silently replaced by another.
        try: verify_db(p); valid.append(p)
        except (ValueError,OSError):
            if p==dest or p.name=='oficina.sqlite3': raise
    if len(valid)!=1:
        raise ValueError(('Nenhum banco PCM encontrado. Coloque oficina.sqlite3 em dados ou use --banco.' if not valid else 'Mais de um banco válido encontrado. Use --banco para indicar o operacional:\n'+'\n'.join(map(str,valid))))
    return valid[0]

def choose_ip(explicit=None, preferred=None):
    nets=[ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')]
    candidates=[x for x in setup.detect_ips() if any(ipaddress.IPv4Address(x) in n for n in nets)]
    if explicit:
        if explicit not in candidates: raise ValueError('IPv4 informado não está disponível na rede privada local.')
        return explicit
    if preferred in candidates: return preferred
    if len(candidates)==1: return candidates[0]
    raise ValueError('Não foi possível escolher uma única interface privada. Informe --ip. Encontrados: '+', '.join(candidates))

def replica_default(root):
    # New installations use local storage. A saved or explicit replica is respected.
    return setup.local_replica_default()

def ensure(root=ROOT, *, db=None, ip=None, replica=None, port=None, mode=None, origin=None, cfg=None, change=False, output=print, fresh=False, previous_override=None):
    """Explicit run authorizes this local installation. A known configuration is authoritative."""
    import corporate_server as server
    root=Path(root).resolve(); cfg=Path(cfg or config_path()).resolve(); dest=od.local_database_default().resolve()
    require_local(dest); require_local(cfg); cfg.parent.mkdir(parents=True,exist_ok=True)
    with server.exclusive(cfg.parent/'install.lock'):
        import installation_lifecycle as lifecycle
        if lifecycle.marker().exists() and not fresh:
            raise ValueError("Instalação removida ou reinstalação pendente. Use reinstalar ou recuperar explicitamente.")
        previous=previous_override
        if cfg.exists():
            if fresh: raise ValueError("Configuração ativa existente; operação não pode sobrescrevê-la.")
            previous=read_config(cfg,cfg.parent) # corruption is explicit, not silent fallback
        elif not fresh and lifecycle.candidates(root):
            raise ValueError("Configuração ativa ausente. Escolha Recuperar instalação ou Reinstalar — manter dados. Nenhuma restauração automática foi feita.")
        if previous and locked_db(previous['db']):
            if cfg.exists() and not change and not any(x is not None for x in (db,ip,replica,port,mode,origin)):
                return previous
            raise ValueError('Encerre o PCM antes de alterar a configuração.')
        if not previous and not db:
            raise ValueError('Primeira instalação: abra o Gerenciador de instalação e selecione explicitamente o backup ou banco operacional autorizado. Nenhum banco será escolhido automaticamente.')
        source=find_db(root,db,previous)
        if locked_db(source): raise ValueError('Banco já está em operação. Encerre o servidor antes de preparar.')
        if source!=dest and dest.exists():
            # A previously authorized config may name another local database. Preserve it instead of migrating over default.
            if previous and not setup.synced_path(source) and not source.is_relative_to(root) and not db: target=source
            else: raise ValueError('Já existe banco local e não é a origem selecionada. Nenhuma cópia será sobrescrita.')
        else:
            target=source if previous and not setup.synced_path(source) and not source.is_relative_to(root) else dest
        c={**setup.defaults(root),**(previous or {})}; old_mode=c['mode']; c['mode']=mode or old_mode
        c.update(approved_by_it=True,auto_prepare_local=True,db=str(target)); c.setdefault('auto_start',True)
        if previous and previous.get('network_selection') in ('fixed','assisted') and c['mode'] in ('http','direct') and old_mode==c['mode'] and not ip:
            ip=c.get('bind')  # profile changes always require a new explicit selection
        if port is not None: c['port']=port
        if not 1<=c['port']<=65535: raise ValueError('Porta inválida.')
        if c['mode']=='iis':
            c['bind']='127.0.0.1'; c['origin']=https_origin(origin or c['origin'])
            if not previous or old_mode!='iis': c['direct_origin']=(previous or {}).get('origin',''); c['direct_bind']=(previous or {}).get('bind','')
            if urlsplit(c['origin']).hostname=='pcm.empresa.example': raise ValueError('Informe a URL HTTPS real do IIS.')
        elif c['mode']=='http':
            addr=choose_ip(ip,c.get('bind') if old_mode in ('direct','http') else c.get('direct_bind'))
            c['bind']=addr; c['origin']=operational_origin(origin or f'http://{addr}:{c["port"]}', 'http', addr)
        else:
            addr=choose_ip(ip,c.get('bind') if old_mode=='direct' else c.get('direct_bind'))
            previous_origin=c.get('origin') if old_mode=='direct' else c.get('direct_origin')
            old_host=urlsplit(previous_origin or '').hostname
            if old_host and not life.managed_pair({**c,'mode':'direct'}) and c.get('tls_cert') and old_host!=addr:
                # Imported DNS certificate remains on its existing hostname if the bind is changed explicitly.
                try: ipaddress.ip_address(old_host)
                except ValueError: pass
                else: raise ValueError('Certificado importado vinculado a outro IP. Configure PEM autorizado no assistente.')
                host=old_host
            else: host=addr
            c['bind']=addr; c['origin']=f'https://{host}:{c["port"]}'
            install_crypto()
            cert=Path(c['tls_cert']) if c.get('tls_cert') else None; key=Path(c['tls_key']) if c.get('tls_key') else None
            managed=life.managed_pair(c)
            # A previously managed missing pair cannot be verified; generate a new TEST pair only if ownership recorded and paths stay in dedicated local directory.
            missing_owned=bool(c.get('tls_managed') is True and cert and key and cert.is_relative_to(life.generated_base()) and key.is_relative_to(life.generated_base()) and (not cert.exists() or not key.exists()))
            renew=not cert and not key or missing_owned
            if cert and key and not renew:
                require_local(key)
                try: validate_tls(cert,key,host)
                except (OSError,ValueError):
                    if not managed: raise
                    renew=True
                if managed and life.needs_renewal(c): renew=True
            elif (cert or key) and not renew: raise ValueError('Par PEM incompleto. Configure o certificado existente no assistente.')
            if renew:
                cert,key=generate_tls(life.generated_base(),addr,life.policy(c)['tls_days']); c['tls_managed']=True
            c.update(tls_cert=str(cert),tls_key=str(key))
        check_port(c['bind'],c['port'])
        rp=setup.resolve_path(replica,root) if replica else Path(c['replica']) if c.get('replica') else replica_default(root)
        if rp.resolve().is_relative_to(target.parent): raise ValueError('Réplica precisa ser independente da pasta do banco.')
        rp.mkdir(parents=True,exist_ok=True); c['replica']=str(rp.resolve())
        if target!=source:
            target.parent.mkdir(parents=True,exist_ok=True)
            with server.exclusive(target.parent/'preparacao.lock'):
                od.prepare_local_database(source,target,stopped=True)
            output('Banco copiado para disco local; origem preservada: '+str(target))
        c['db']=str(target)
        errors=[]
        for name,status,msg in setup.diagnostics(c,root):
            output(f'{status} | {name}: {msg}')
            if status=='ERRO': errors.append(name+': '+msg)
        if errors: raise ValueError('\n'.join(errors))
        if c!=previous or not cfg.exists(): persist(c,cfg)
        if fresh: lifecycle.marker().unlink(missing_ok=True)
        return c

def iis_files(c, destination):
    """Create dedicated proxy config for actual backend port; no IIS global change."""
    from xml.etree import ElementTree as ET
    p=Path(destination).resolve()
    local=od.local_database_default().resolve().parent.parent
    if setup.synced_path(p) or any(p.is_relative_to(x) or x.is_relative_to(p) for x in (ROOT,local)):
        raise ValueError('Raiz IIS deve ser uma pasta local dedicada, fora do projeto, banco e OneDrive.')
    if p.exists() and any(x.name!='web.config' for x in p.iterdir()):
        raise ValueError('Raiz IIS não vazia. Use pasta exclusiva contendo apenas web.config.')
    p.mkdir(parents=True,exist_ok=True)
    tree=ET.parse(ROOT/'iis'/'web.config')
    tree.find('.//action').set('url',f'http://127.0.0.1:{c["port"]}/{{R:1}}')
    path=p/'web.config'; temp=p/'web.config.pcm.tmp'
    if path.exists():
        existing=path.read_bytes(); import io
        buf=io.BytesIO(); tree.write(buf,encoding='utf-8',xml_declaration=True)
        if existing==buf.getvalue(): return path
        raise ValueError('web.config já existe e difere. Escolha pasta dedicada nova; não será sobrescrito.')
    try:
        with temp.open('xb') as f: tree.write(f,encoding='utf-8',xml_declaration=True)
        os.replace(temp,path)
    finally: temp.unlink(missing_ok=True)
    return path

def provision_iis(c, folder, site, thumbprint, *, preflight=False):
    if os.name!='nt': raise ValueError('Provisionamento IIS requer Windows.')
    u=urlsplit(https_origin(c['origin'])); host=u.hostname
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.-]*',host or '') or '.' not in host:
        raise ValueError('Use um nome DNS real para o vínculo IIS.')
    try: ipaddress.ip_address(host)
    except ValueError: pass
    else: raise ValueError('Provisionamento IIS exige DNS, não IP.')
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',site): raise ValueError('Nome de site inválido.')
    thumbprint=re.sub(r'\s+','',thumbprint).upper()
    if not re.fullmatch(r'[A-F0-9]{40}',thumbprint): raise ValueError('Thumbprint Windows deve ter 40 caracteres hexadecimais.')
    ps=Path(os.environ['WINDIR'])/'System32'/'WindowsPowerShell'/'v1.0'/'powershell.exe'
    args=[str(ps),'-NoProfile','-NonInteractive','-File',str(ROOT/'iis'/'provisionar.ps1'),'-Site',site,'-DnsName',host,'-HttpsPort',str(u.port or 443),'-WebRoot',str(Path(folder).resolve()),'-Thumbprint',thumbprint]
    if preflight: args.append('-Preflight')
    subprocess.run(args,check=True,timeout=180)


def main():
    import update_center as updates
    if updates.dispatch(ROOT,"pcm_install.py",sys.argv[1:]): return
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',nargs='?',default='iniciar',choices=['iniciar','preparar','diagnostico','parar','iis','direct','verificar-iis','manual','ativar-inicio','desativar-inicio','status-inicio','reinstalar','recuperar','desinstalar','renovar-certificado','configurar-rede','status','preparar-atualizacao','instalar-atualizacao','status-atualizacao','recuperar-atualizacao','politica-tls','integridade','migrar-copia','auditar-planejamento','limpar-versoes','instancia','verificar-restauracao','diagnostico-rede','http'])
    p.add_argument('--banco'); p.add_argument('--ip'); p.add_argument('--replica'); p.add_argument('--porta',type=int); p.add_argument('--url'); p.add_argument('--pasta-iis'); p.add_argument('--provisionar-iis',action='store_true'); p.add_argument('--thumbprint'); p.add_argument('--site',default='PCM-Maity'); p.add_argument('--iniciar',action='store_true'); p.add_argument('--sem-navegador',action='store_true'); p.add_argument('--confirmar',action='store_true'); p.add_argument('--config'); p.add_argument('--zip'); p.add_argument('--sha256'); p.add_argument('--relatorio'); p.add_argument('--validade',type=int); p.add_argument('--antecedencia',type=int); p.add_argument('--intervalo',type=int); p.add_argument('--destino'); p.add_argument('--corte'); p.add_argument('--benchmark',action='store_true'); p.add_argument('--assinatura'); a=p.parse_args()
    import corporate_server as server
    cfg=config_path()
    if a.action=="diagnostico-rede":
        import network_diagnostics as nd
        report=nd.format_report(nd.diagnose(ROOT,cfg)); print(report)
        if a.destino: Path(a.destino).write_text(report,encoding="utf-8")
        return
    if a.action=="preparar-atualizacao":
        if not a.zip or not a.sha256: p.error("Informe --zip e --sha256.")
        path,r=updates.prepare(ROOT,a.zip,a.sha256,signature=a.assinatura); print(path); return
    if a.action=="instalar-atualizacao":
        if not a.relatorio: p.error("Informe --relatorio.")
        print(json.dumps(updates.apply(ROOT,a.relatorio,a.confirmar),ensure_ascii=False)); return
    if a.action=="status-atualizacao": print(json.dumps(updates.status(ROOT),ensure_ascii=False,indent=2)); return
    if a.action=="recuperar-atualizacao": print(updates.recover(a.confirmar)); return
    import consolidation as tools
    if a.action=='instancia': print(json.dumps(tools.instance_status(ROOT),ensure_ascii=False,indent=2)); return
    if a.action=='limpar-versoes': print(json.dumps(updates.prune(ROOT,confirmed=a.confirmar),ensure_ascii=False,indent=2)); return
    if a.action in ('integridade','migrar-copia','auditar-planejamento','verificar-restauracao'):
        source=Path(a.banco).resolve() if a.banco else Path(read_config(cfg,cfg.parent)['db'])
        if a.action in ('migrar-copia','verificar-restauracao'):
            if not a.destino: p.error('Informe --destino para uma cópia nova.')
            result=tools.migration_copy(source,a.destino)
        elif a.action=='integridade': result=tools.inspect_database(source)
        else: result=tools.planning_report(source,a.corte,a.benchmark)
        print(json.dumps(result,ensure_ascii=False,indent=2)); return
    if a.action=='politica-tls':
        c=read_config(cfg,cfg.parent)
        changes={k:v for k,v in zip(('tls_days','tls_renew_before','tls_check_seconds'),(a.validade,a.antecedencia,a.intervalo)) if v is not None}
        if changes:
            if not a.confirmar: raise ValueError('Use --confirmar para alterar a política TLS.')
            if c['mode']!='direct' or not life.managed_pair(c): raise ValueError('Política somente para certificado local gerenciado.')
            if locked_db(c['db']): raise ValueError('Pare o servidor antes de mudar a política TLS.')
            with server.exclusive(cfg.parent/'install.lock'):
                c=read_config(cfg,cfg.parent); c.update(changes); life.policy(c); persist(c,cfg)
        print(json.dumps(life.policy(c),ensure_ascii=False,indent=2)); return
    import installation_lifecycle as lifecycle
    if a.action=='status': print(json.dumps(lifecycle.status(ROOT),ensure_ascii=False,indent=2)); return
    if a.action in ('reinstalar','desinstalar'):
        result=lifecycle.reset(ROOT,explicit=a.banco,uninstall=a.action=='desinstalar',confirmed=a.confirmar,ip=a.ip,port=a.porta,replica=a.replica)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        if a.iniciar and a.action=='reinstalar': server.gui(bootstrap=True)
        return
    if a.action=='recuperar':
        print(json.dumps(lifecycle.recover(ROOT,a.config,confirmed=a.confirmar),ensure_ascii=False,indent=2))
        if a.iniciar: server.gui(bootstrap=True)
        return
    if a.action=='renovar-certificado': print(json.dumps(lifecycle.rotate(ROOT),ensure_ascii=False,indent=2)); return
    if a.action=='http':
        if not a.confirmar: raise ValueError('HTTP sem criptografia: use --confirmar somente em rede privada autorizada.')
        if cfg.exists(): stop_if_running(read_config(cfg,cfg.parent))
        c=ensure(mode='http',ip=a.ip,port=a.porta,origin=a.url,change=True); print(c['origin'])
        if a.iniciar: server.gui(bootstrap=True)
        return
    if a.action=='configurar-rede':
        if not cfg.exists(): raise ValueError('Instalação não configurada; use reinstalar ou recuperar.')
        c=read_config(cfg,cfg.parent)
        if c['mode']=='iis': raise ValueError('Modo IIS: use o comando iis para reconfigurar.')
        stop_if_running(c); ensure(ip=a.ip,port=a.porta,replica=a.replica,change=True)
        if a.iniciar: server.gui(bootstrap=True)
        return
    if a.action in ('ativar-inicio','desativar-inicio','status-inicio'):
        import windows_startup
        print(windows_startup.manage({'ativar-inicio':'enable','desativar-inicio':'disable','status-inicio':'status'}[a.action],ROOT)); return
    if a.action=='manual':
        webbrowser.open((ROOT/'MANUAL_GERAL_PCM.html').as_uri()); return
    if a.action=='parar': stop_if_running(server.runtime_config(cfg)); return
    if a.action=='verificar-iis':
        import urllib.request, ssl
        c=server.load_config(cfg)
        if c['mode']!='iis': raise ValueError('Configure primeiro o modo IIS.')
        ok,msg=server.health_status(c)
        if not ok: raise ValueError('Backend local não responde: '+msg)
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
        with opener.open(c['origin']+'/healthz',timeout=10) as r:
            if r.status!=200 or json.load(r).get('ok') is not True: raise ValueError('IIS não retornou healthz válido.')
        print('Backend loopback e HTTPS publicado pelo IIS: OK.'); return
    if a.action=='diagnostico':
        c=server.load_config(cfg); print(json.dumps(c,ensure_ascii=False,indent=2)); print('Servidor ativo:',locked_db(c['db'])); return
    if a.action in ('iis','direct'):
        # Validate mandatory arguments before stopping existing server.
        if a.action=='iis':
            if not a.url: raise ValueError('Informe --url https://nome-dns-real e --pasta-iis para a raiz dedicada do site.')
            https_origin(a.url)
            if not a.pasta_iis: raise ValueError('Informe --pasta-iis.')
            old=read_config(cfg,cfg.parent) if cfg.exists() else None
            new_port=a.porta or (old or {}).get('port',8081)
            if new_port==(urlsplit(a.url).port or 443): raise ValueError('Porta interna deve ser diferente da porta HTTPS do IIS.')
            if a.provisionar_iis:
                if not a.thumbprint: raise ValueError('Informe --thumbprint do certificado corporativo instalado em LocalMachine/My.')
                provision_iis({'origin':a.url},a.pasta_iis,a.site,a.thumbprint,preflight=True)
            iis_files({'port':new_port},a.pasta_iis)
        if cfg.exists():
            active=server.runtime_config(cfg); stop_if_running(active)
        c=ensure(db=a.banco,ip=a.ip,replica=a.replica,port=a.porta,mode=a.action,origin=a.url,change=True)
        print('Modo configurado:',c['mode'],'Origem:',c['origin'])
        if a.action=='iis':
            if a.provisionar_iis:
                try: provision_iis(c,a.pasta_iis,a.site,a.thumbprint)
                except Exception:
                    if old and cfg.exists() and old['db']==c['db']: persist(old,cfg)
                    raise
            else: print('Proxy preparado em',a.pasta_iis,'; conclua vínculo HTTPS e ARR conforme manual antes de publicar.')
        if a.iniciar: server.gui(bootstrap=True)
        return
    c=ensure(db=a.banco,ip=a.ip,replica=a.replica,port=a.porta)
    if a.action=='preparar': print('Configuração persistente:',cfg); return
    if a.sem_navegador:
        if not locked_db(c['db']): server.supervisor(server.load_config(cfg),cfg)
        else: print('Servidor já ativo.')
    else: server.gui()

if __name__=='__main__':
    try: main()
    except Exception as e: print('PCM | ERRO:',e,file=sys.stderr); sys.exit(1)
