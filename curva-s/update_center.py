"""Versioned PCM updates; no overwrite of production code or database.
Only approved ZIPs with the same database schema and update protocol are accepted.
"""
import ast
import hashlib
import zipfile
import datetime as dt
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import threading
import ssl
import http.client
from urllib.parse import urlsplit
import uuid

PROTOCOL=1
EXCLUDE={'dados','dados_homologacao','dados_teste_rede','corporate.json','certificados','certificados_teste','logs','backups','backups_pcm','pcm_backups','__pycache__','.git'}

def base():
    import pcm_install as p
    return p.config_path().parent.parent/'atualizacoes'

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def write(path,obj):
    import corporate_server as s
    path.parent.mkdir(parents=True,exist_ok=True)
    s.atomic_json(path,obj)

def timestamp(): return dt.datetime.now(dt.timezone.utc).isoformat()
def pending(): return base()/'pendente.json'
def pointer(): return base()/'ativa.json'

def active(root):
    if not pointer().exists(): return Path(root).resolve()
    p=Path(read(pointer())['root']).resolve()
    if not (p/'corporate_server.py').is_file() or not (p/'pcm_install.py').is_file():
        raise ValueError('Versão ativa não encontrada. Consulte status-atualizacao ou recupere a instalação; não será iniciada outra versão silenciosamente.')
    return p

def dispatch(root, script, args):
    """Entry point gate: pending transaction blocks normal launches; redirect stable launchers."""
    action=args[0] if args else ('gui' if script=='corporate_server.py' else 'iniciar')
    administrative=action in ('status-atualizacao','recuperar-atualizacao','parar','stop')
    if pending().exists() and not administrative:
        j=read(pending())
        if script=='corporate_server.py' and action=='gui': return False
        if not (script=='corporate_server.py' and action=='serve' and os.environ.get('PCM_UPDATE_TOKEN')==j['token'] and str(Path(root).resolve())==j.get('expected_root')):
            raise ValueError('Atualização pendente. Aguarde ou use pcm_install.py recuperar-atualizacao --confirmar.')
        return False
    if administrative: return False
    if action in ('iniciar','preparar','auto','serve') and (Path(root)/'version_manager.py').is_file():
        import version_manager
        if version_manager.inspect(root)['needs_choice']:
            raise ValueError('Versão ou esquema diferente detectado. Abra PCM_Server.exe da nova pasta e confirme a troca no Gerenciador de versões.')
    target=active(root)
    if target!=Path(root).resolve():
        # Same account, stable original launcher and scheduled task continue to work.
        flags=subprocess.CREATE_NO_WINDOW if os.name=='nt' and script=='corporate_server.py' else 0
        if script=='corporate_server.py':
            subprocess.Popen([sys.executable,str(target/script),*args],cwd=target,creationflags=flags)
            return True
        raise SystemExit(subprocess.call([sys.executable,str(target/script),*args],cwd=target))
    return False

def check_supervisor(root):
    """Recheck inside database lock, so a delayed process cannot start after rollback."""
    if pending().exists():
        j=read(pending())
        if os.environ.get('PCM_UPDATE_TOKEN')!=j['token'] or str(Path(root).resolve())!=j.get('expected_root'):
            raise ValueError('Partida não autorizada durante a atualização.')
    elif active(root)!=Path(root).resolve():
        raise ValueError('Esta versão não está ativa.')

def packaged_version(root=None):
    """Versão do pacote, lida de release.json: é a única fonte; nenhum outro arquivo repete o número."""
    return json.loads((Path(root or Path(__file__).resolve().parent)/'release.json').read_text(encoding='utf-8'))['version']

def release(root):
    root=Path(root); f=root/'release.json'
    if not f.is_file(): raise ValueError('Pacote sem release.json; use versão preparada para a Central de atualizações.')
    r=read(f)
    if not re.fullmatch(r'\d+\.\d+\.\d+',str(r.get('version',''))) or type(r.get('schema')) is not int or r.get('update_protocol')!=PROTOCOL:
        raise ValueError('Manifesto da versão inválido ou protocolo incompatível.')
    if r.get('product_id','pcm-maity')!='pcm-maity':
        raise ValueError('Identificador de produto incompatível com PCM Maity.')
    tree=ast.parse((root/'storage.py').read_text(encoding='utf-8'))
    vals=[ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='SCHEMA_VERSION' for t in n.targets)]
    if vals!=[r['schema']]: raise ValueError('Esquema declarado não corresponde ao código.')
    return r

def files(root,strict=False):
    import corporate_server as s
    result={}
    for p in Path(root).rglob('*'):
        rel=p.relative_to(root)
        if strict and p.is_symlink(): raise ValueError('Link não permitido no pacote preparado: '+str(rel))
        if any(part.casefold() in EXCLUDE for part in rel.parts) or p.suffix.lower() in ('.pyc','.sqlite3','.sqlite','.db','.pem','.pfx','.key'):
            continue
        if p.is_file() and not p.is_symlink(): result[rel.as_posix()]=s.sha256(p)
    return result

def difference(old,new):
    a,b=files(old),files(new)
    return dict(adicionados=sorted(b.keys()-a.keys()),removidos=sorted(a.keys()-b.keys()),modificados=sorted(k for k in a.keys()&b.keys() if a[k]!=b[k]))

def verify_signature(digest, signature=None):
    """Mandatory local trust anchor, independently installed by administrator.
    Signature is Ed25519 over the 32 raw SHA-256 digest bytes.
    No unsigned package may be prepared or activated by the update center.
    """
    key=base().parent/'config'/'release-signing-public.pem'
    if not key.exists():
        raise ValueError('Configure a chave pública Ed25519 confiável fora do pacote. Atualizações sem assinatura não são aceitas.')
    try:
        from cryptography.hazmat.primitives.serialization import load_pem_public_key
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError as exc:
        raise ValueError('Instale cryptography no Python utilizado pela Central de atualizações.') from exc
    if signature is None: raise ValueError('Assinatura Ed25519 obrigatória pela política local.')
    pub=load_pem_public_key(key.read_bytes())
    if not isinstance(pub,Ed25519PublicKey): raise ValueError('Chave de atualização deve ser Ed25519.')
    try: pub.verify(bytes.fromhex(signature),bytes.fromhex(digest))
    except Exception as e: raise ValueError('Assinatura do pacote inválida.') from e
    return {'mode':'ed25519','signature':signature}


def prepare_selected(root, selected):
    """Open a signed envelope or a legacy ZIP with an adjacent binary signature."""
    import tempfile
    selected=Path(selected)
    with zipfile.ZipFile(selected) as bundle:
        if 'pacote.zip' in bundle.namelist():
            names=bundle.namelist()
            if sorted(names)!=['pacote.sig','pacote.zip']:
                raise ValueError('Conteúdo inesperado no pacote de atualização.')
            archive=bundle.getinfo('pacote.zip')
            signature=bundle.getinfo('pacote.sig')
            if archive.file_size>500*1024**2 or signature.file_size!=64:
                raise ValueError('Tamanho de pacote ou assinatura inválido.')
            with tempfile.TemporaryDirectory() as temp:
                path=Path(temp)/'pacote.zip'
                with bundle.open(archive) as src, path.open('wb') as dst:
                    shutil.copyfileobj(src,dst)
                sig=Path(temp)/'pacote.sig'
                sig.write_bytes(bundle.read(signature))
                import corporate_server
                return prepare(root,path,corporate_server.sha256(path),signature=sig)
    sig=Path(str(selected)+'.sig')
    if not sig.is_file():
        raise ValueError('Selecione o pacote único assinado ou coloque o arquivo .zip.sig ao lado do ZIP desta versão.')
    import corporate_server
    return prepare(root,selected,corporate_server.sha256(selected),signature=sig)


def prepare(root,archive,expected,output=print,*,signature=None):
    import corporate_server as s
    import storage
    root=active(root)
    c=s.load_config(s.pcm_install.config_path())
    folder=base()/('pacote-'+uuid.uuid4().hex); folder.mkdir(parents=True)
    snapshot=folder/'entrada.zip'
    try:
        shutil.copyfile(archive,snapshot)
        actual=s.sha256(snapshot)
        if actual!=expected.lower(): raise ValueError('SHA-256 divergente.')
        authenticity=verify_signature(actual,Path(signature).read_bytes().hex() if signature else None)
        target=s.stage_update(c,snapshot,expected,folder/'validado')/'curva-s'
        old,new=release(root),release(target)
        if tuple(map(int,new['version'].split('.')))<=tuple(map(int,old['version'].split('.'))): raise ValueError(f"Versão técnica do pacote {new['version']} não é superior à ativa {old['version']}. O nome do ZIP e a versão comercial não definem a ordem.")
        if new['schema']!=old['schema'] or new['schema']!=storage.SCHEMA_VERSION: raise ValueError('Migração de esquema não suportada pela atualização automática; homologue separadamente.')
        for rel in ('corporate_server.py','pcm_install.py','update_center.py','app.py','storage.py','static/index.html','static/app.js','static/boot.js','PCM_Server.exe'):
            if not (target/rel).is_file(): raise ValueError('Arquivo essencial ausente: '+rel)
        for f in target.glob('*.py'): compile(f.read_bytes(),str(f),'exec')
        # Validate imports only after the independently approved digest is checked.
        out=subprocess.run([sys.executable,'-B','-c','import app,corporate_server,storage,update_center; print(storage.SCHEMA_VERSION)'],cwd=target,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        if out.returncode or out.stdout.decode(errors='replace').strip().splitlines()[-1:]!=[str(new['schema'])]: raise ValueError('Falha de dependências/importação da versão: '+out.stdout.decode(errors='replace')[-2000:])
        diff=difference(root,target)
        report=dict(old=str(root),new=str(target),old_version=old['version'],new_version=new['version'],schema=new['schema'],sha256=expected.lower(),files=diff,manifest=files(target,strict=True),prepared_at=timestamp(),authenticity=authenticity)
        write(folder/'relatorio.json',report)
        output('Pacote validado: '+new['version'])
        return folder/'relatorio.json',report
    except BaseException:
        shutil.rmtree(folder,ignore_errors=True); raise
    finally:
        if not (folder/'relatorio.json').is_file() or not signature: snapshot.unlink(missing_ok=True)

def verify_endpoints(c):
    """Check UI delivery and unauthenticated session without disabling network policy or TLS."""
    if c['mode']=='iis':
        connection=http.client.HTTPConnection('127.0.0.1',c['port'],timeout=5)
        expected=None
    elif c['mode']=='http':
        origin=urlsplit(c['origin'])
        if origin.scheme!='http' or not origin.hostname:
            raise ValueError('Origem HTTP inválida para o teste de atualização.')
        connection=http.client.HTTPConnection(origin.hostname,origin.port or c['port'],timeout=5)
        expected=None
    else:
        host=urlsplit(c['origin']).hostname
        connection=http.client.HTTPSConnection(host,c['port'],timeout=5,context=ssl.create_default_context())
        expected=None
        try: connection.connect()
        except ssl.SSLCertVerificationError:
            connection.close()
            pem=re.search(r'-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----',Path(c['tls_cert']).read_text(),re.S).group(0)
            context=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); context.minimum_version=ssl.TLSVersion.TLSv1_2; context.load_verify_locations(cadata=pem)
            expected=ssl.PEM_cert_to_DER_cert(pem)
            connection=http.client.HTTPSConnection(host,c['port'],timeout=5,context=context)
    try:
        for path,kind in (('/','html'),('/app.js','javascript'),('/api/session','json')):
            if connection.sock is None: connection.connect()
            if expected is not None and connection.sock.getpeercert(binary_form=True)!=expected: raise ValueError('Certificado apresentado não corresponde ao PEM configurado.')
            connection.request('GET',path); response=connection.getresponse(); data=response.read(2*1024**2+1)
            if response.status==403:
                # Existing allowlist may deny the local monitoring client (especially IIS).
                try: denied=json.loads(data).get('error')=='Rede não autorizada.'
                except (ValueError,AttributeError): denied=False
                if denied: return 'Política de rede preservada; interface precisa de teste por cliente autorizado.'
            if response.status!=200 or not data or kind not in response.getheader('Content-Type','').lower(): raise ValueError('Falha no teste de '+path+': HTTP '+str(response.status))
            if kind=='json' and json.loads(data).get('user','missing') is not None: raise ValueError('API de sessão não retornou estado anônimo esperado.')
        return 'Página, JavaScript e sessão respondendo.'
    finally: connection.close()

def launch(root,c,token,timeout=90):
    import corporate_server as s
    import pcm_install as p
    log=base()/'atualizacao.log'; log.parent.mkdir(parents=True,exist_ok=True)
    with log.open('ab') as f:
        proc=subprocess.Popen([sys.executable,'-u',str(Path(root)/'corporate_server.py'),'serve'],cwd=root,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,env={**os.environ,'PCM_UPDATE_TOKEN':token},creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    limit=time.monotonic()+timeout
    last_error=''
    while time.monotonic()<limit:
        if proc.poll() is not None: raise RuntimeError('Supervisor da versão saiu com código '+str(proc.returncode)+'. Consulte '+str(log))
        try:
            st=read(s.runtime(c)/'state.json')
            if st.get('pid')==proc.pid and st.get('status')=='Online':
                live=s.runtime_config(p.config_path())
                if live['db']!=c['db'] or live['origin']!=c['origin']: raise RuntimeError('Configuração mudou durante a atualização.')
                if s.health(live):
                    print(verify_endpoints(live),flush=True)
                    threading.Thread(target=proc.wait,daemon=True).start()
                    return proc.pid
        except (OSError,ValueError,http.client.HTTPException) as e: last_error=str(e)
        time.sleep(.5)
    # Do not terminate the process forcibly. Rollback will request cooperative stop.
    raise RuntimeError('Tempo limite de inicialização; '+last_error+'; consulte '+str(log))

def history(record):
    folder=base()/'historico'; folder.mkdir(parents=True,exist_ok=True)
    write(folder/(uuid.uuid4().hex+'.json'),{**record,'finished_at':timestamp()})

def rollback(j,c,output=print):
    import pcm_install as p
    output('Retornando ao código anterior; banco operacional não será restaurado.')
    j.update(phase='rollback',expected_root=j['old']); write(pending(),j)
    p.stop_if_running(c)
    # A previously running instance must return; a stopped instance remains stopped.
    if j['was_running']: launch(Path(j['old']),c,j['token'])
    write(pointer(),{'root':j['old'],'version':j['old_version'],'activated_at':timestamp()})
    history({**j,'result':'rollback'}); pending().unlink()

def apply(root,report_path,confirmed=False,output=print):
    import corporate_server as s
    import pcm_install as p
    if not confirmed: raise ValueError('Confirme explicitamente a instalação do pacote aprovado.')
    base().mkdir(parents=True,exist_ok=True)
    with s.exclusive(base()/'update.lock'):
        if pending().exists(): raise ValueError('Há atualização pendente; execute recuperação explícita.')
        report_path=Path(report_path).resolve()
        if not report_path.is_relative_to(base().resolve()) or report_path.name!='relatorio.json': raise ValueError('Selecione um relatório produzido pela Central.')
        r=read(report_path); old=active(root); new=Path(r['new']).resolve()
        if str(old)!=r['old'] or new!=report_path.parent/'validado'/'curva-s' or files(new,strict=True)!=r['manifest'] or release(new)['version']!=r['new_version']:
            raise ValueError('Pacote preparado foi alterado ou a versão ativa mudou; prepare novamente.')
        auth=verify_signature(r['sha256'],r.get('authenticity',{}).get('signature'))
        if auth['mode']=='ed25519':
            snapshot=report_path.parent/'entrada.zip'
            if not snapshot.is_file() or s.sha256(snapshot)!=r['sha256']: raise ValueError('Arquivo assinado original ausente ou alterado.')
            signed={}
            with zipfile.ZipFile(snapshot) as z:
                for item in z.infolist():
                    if item.is_dir(): continue
                    rel=Path(item.filename).relative_to('curva-s')
                    if any(part.casefold() in EXCLUDE for part in rel.parts) or rel.suffix.lower() in ('.pyc','.sqlite3','.sqlite','.db','.pem','.pfx','.key'): continue
                    signed[rel.as_posix()]=hashlib.sha256(z.read(item)).hexdigest()
            if signed!=r['manifest']: raise ValueError('Arquivos preparados divergem do pacote assinado.')
        c=s.load_config(p.config_path()); was_running=p.locked_db(c['db'])
        j={k:r[k] for k in ('old','new','old_version','new_version','schema','sha256')}
        j.update(token=uuid.uuid4().hex,was_running=was_running,started_at=timestamp(),phase='parando',expected_root=None)
        write(pending(),j)
        try:
            output('Encerrando servidor e aguardando backup final…'); p.stop_if_running(c)
            output('Criando backup consistente pré-atualização…')
            with s.exclusive(s.runtime(c)/'server.lock'):
                backup=s.backup(c)
            j.update(backup=str(backup),phase='verificando_backup'); write(pending(),j)
            import recovery_check
            verification=recovery_check.check(backup)
            j.update(backup_verification=verification,phase='iniciando',expected_root=str(new)); write(pending(),j)
            output('Iniciando e verificando a nova versão…'); launch(new,c,j['token'])
            write(pointer(),{'root':str(new),'version':r['new_version'],'activated_at':timestamp()})
            history({**j,'result':'success'}); pending().unlink()
            return dict(result='success',root=str(new),version=r['new_version'],backup=str(backup))
        except Exception as e:
            j.update(error=str(e),phase='rollback'); write(pending(),j)
            try: rollback(j,c,output)
            except Exception as failure:
                j.update(rollback_error=str(failure)); write(pending(),j)
                raise RuntimeError('Atualização e retorno falharam; partida bloqueada. '+str(e)+'; '+str(failure)) from failure
            raise RuntimeError('Atualização não concluída; versão anterior selecionada. '+str(e)) from e

def recover(confirmed=False,output=print):
    import corporate_server as s
    import pcm_install as p
    if not confirmed: raise ValueError('Use --confirmar para recuperar a atualização interrompida.')
    if pending().exists() and read(pending()).get('kind')=='extracted-version-switch':
        import version_manager
        return version_manager.recover(confirmed)
    with s.exclusive(base()/'update.lock'):
        j=read(pending()); c=s.load_config(p.config_path()); rollback(j,c,output)
    return 'Versão anterior selecionada. Banco mantido.'

def status(root):
    return dict(active=read(pointer()) if pointer().exists() else {'root':str(root),'version':release(root)['version']},pending=read(pending()) if pending().exists() else None,history=[str(x) for x in sorted((base()/'historico').glob('*.json'),key=lambda x:x.stat().st_mtime,reverse=True)])


def prune(root,confirmed=False):
    """Only older successfully installed staging directories; no unapproved packages,
    backups, external launcher folders or current rollback candidates are deleted.
    Preview by default. Explicit confirmation is necessary (old task paths may exist).
    """
    import corporate_server as server
    b=base(); b.mkdir(parents=True,exist_ok=True)
    with server.exclusive(b/'update.lock'):
        if pending().exists(): raise ValueError('Atualização pendente: limpeza bloqueada.')
        active_root=active(root).resolve(); launcher=Path(root).resolve()
        entries=[]
        for f in sorted((b/'historico').glob('*.json'),key=lambda x:x.stat().st_mtime,reverse=True):
            r=read(f)
            if r.get('result')=='success':
                for k in ('new','old'):
                    if r.get(k):
                        x=Path(r[k]).resolve()
                        if x not in entries: entries.append(x)
        keep={active_root,launcher,*[x for x in entries if x!=active_root][:2]}
        removable=[]
        for x in entries:
            if x in keep or not x.is_dir(): continue
            parent=x.parent.parent
            if x.name!='curva-s' or x.parent.name!='validado' or parent.parent!=b.resolve() or not re.fullmatch(r'pacote-[0-9a-f]{32}',parent.name): continue
            if any(k.is_relative_to(parent) for k in keep): continue
            if not (parent/'relatorio.json').is_file() or parent.is_symlink(): continue
            removable.append(parent)
        if confirmed:
            for folder in removable: shutil.rmtree(folder)
        return {'mode':'deleted' if confirmed else 'preview','keep':[str(x) for x in sorted(keep)],'packages':[str(x) for x in removable],'note':'Verifique atalhos e tarefas agendadas antes de confirmar; backups e pacotes não aprovados não são removidos.'}
