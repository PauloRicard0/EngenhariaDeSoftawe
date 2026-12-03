"""Local corporate supervisor for PCM. No firewall changes or privilege elevation."""
import argparse, contextlib, datetime as dt, hashlib, ipaddress, json, logging, os, re, shutil, socket, sqlite3, ssl, stat, subprocess, sys, threading, time, uuid, zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit
import urllib.request
import urllib.error
import http.client
import pcm_install
import certificate_lifecycle as lifecycle
from logging.handlers import RotatingFileHandler
import storage
import corporate_setup
import server_policy as policy
import backup_engine
import runtime_health
import onedrive_support as od
from deployment import operational_origin

ROOT=Path(__file__).resolve().parent
CONFIG=pcm_install.config_path()
UTC=dt.timezone.utc

def load_config(path=CONFIG, *, allow_replica_unavailable=False):
    path=Path(path).resolve()
    if path==pcm_install.config_path().resolve():
        import installation_lifecycle as install_life
        if install_life.marker().exists(): raise ValueError("Instalação removida ou reinstalação pendente. Use Gerenciar instalação.")
    c=corporate_setup.normalize(json.loads(path.read_text(encoding='utf-8-sig')),path.parent)
    lifecycle.policy(c)
    if sys.version_info < (3,11): raise ValueError('Python 3.11 ou superior obrigatório.')
    if c.get('approved_by_it') is not True: raise ValueError('Confirme a autorização da TI no corporate.json.')
    if c.get('mode') not in ('direct','iis','http'): raise ValueError('Modo deve ser direct, iis ou http.')
    c['origin']=operational_origin(c['origin'],c['mode'],c['bind']); u=urlsplit(c['origin'])
    if not isinstance(c.get('port'),int) or not 1<=c['port']<=65535: raise ValueError('Porta inválida.')
    if c['mode']=='direct':
        if (u.port or 443)!=c['port']: raise ValueError('A porta da origem deve ser a porta do servidor.')
        addr=ipaddress.ip_address(c['bind'])
        if addr.version!=4 or addr.is_unspecified or addr.is_multicast or addr.is_loopback: raise ValueError('Informe o IPv4 específico autorizado pela TI.')
        for k in ('tls_cert','tls_key'):
            if not Path(c[k]).is_file(): raise ValueError('Certificado/chave PEM não encontrado: '+k)
        if corporate_setup.synced_path(c['tls_key']): raise ValueError('Chave privada em OneDrive. Utilize uma chave local protegida, fora da sincronização.')
        tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); tls.minimum_version=ssl.TLSVersion.TLSv1_2; tls.load_cert_chain(c['tls_cert'],c['tls_key'])
    elif c['mode']=='http':
        if (u.port or 80)!=c['port']: raise ValueError('A porta da URL HTTP deve ser a porta do servidor.')
    else: c['bind']='127.0.0.1'
    c['db']=str(Path(c['db']).resolve()); p=Path(c['db'])
    if not p.is_file(): raise ValueError('Banco operacional inexistente: '+str(p)+'\nUse Configurar servidor para selecionar o arquivo existente.')
    if corporate_setup.synced_path(p): raise ValueError('Banco em pasta OneDrive. Use disco local não sincronizado.')
    if os.name=='nt':
        import ctypes
        if ctypes.windll.kernel32.GetDriveTypeW(p.anchor)!=3: raise ValueError('SQLite operacional exige disco local fixo.')
    for k,default in [('hourly_retention',48),('backup_retention',30)]:
        c.setdefault(k,default)
        if type(c[k])!=int or not 1<=c[k]<=1000: raise ValueError('Retenção inválida: '+k)
    if not c.get('replica'): raise ValueError('Informe um destino de réplica autorizado pela TI.')
    replica=Path(c['replica']).resolve()
    if replica.is_relative_to(p.parent): raise ValueError('Réplica deve estar em pasta independente.')
    try: replica.mkdir(parents=True,exist_ok=True)
    except OSError as exc:
        if not allow_replica_unavailable: raise
        print('Réplica indisponível; contingência local autorizada. '+str(exc),flush=True)
    c['replica']=str(replica)
    if c.get('replica_secondary'):
        second=Path(c['replica_secondary']).resolve()
        if second==replica or second.is_relative_to(p.parent): raise ValueError('Réplica secundária deve ser diferente e independente do banco.')
        # Do not require secondary availability to start; failures are reported per destination.
        c['replica_secondary']=str(second)
    c['onedrive_enabled']=corporate_setup.synced_path(replica)
    with storage.readonly(p) as db:
        storage.verify_database(db)
        if db.execute('PRAGMA user_version').fetchone()[0]!=storage.SCHEMA_VERSION: raise ValueError('Versão do banco incompatível; use Gerenciador de instalação → Iniciar projeto a partir de backup para migrar uma cópia.')
    return c

def runtime_config(path=CONFIG):
    # Stop/status must still work when TLS or the replica is unavailable.
    path=Path(path).resolve(); raw=json.loads(path.read_text(encoding='utf-8-sig'))
    p=corporate_setup.resolve_path(raw['db'],path.parent)
    if not p.is_file() or corporate_setup.synced_path(p): raise ValueError('Banco local configurado não localizado.')
    return {**raw,'db':str(p)}

def runtime(c):
    d=Path(c['db']).parent/'corporate'; d.mkdir(exist_ok=True); return d

def atomic_json(path,obj):
    temp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    try: temp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8'); os.replace(temp,path)
    finally: temp.unlink(missing_ok=True)

@contextlib.contextmanager
def exclusive(path):
    f=open(path,'a+b'); f.seek(0,2)
    if not f.tell(): f.write(b'0'); f.flush()
    f.seek(0); locked=False
    try:
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        locked=True; yield
    finally:
        if locked:
            f.seek(0)
            if os.name=='nt': msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else: fcntl.flock(f,fcntl.LOCK_UN)
        f.close()

def backup(c):
    """Cópia manual local verificada (linha de comando e renovação de certificado)."""
    folder=Path(c['db']).parent/'backups'; folder.mkdir(exist_ok=True)
    stamp=dt.datetime.now(UTC).strftime('%Y%m%d-%H%M%S')
    target=folder/('pcm-manual-'+stamp+'-'+uuid.uuid4().hex[:8]+'.sqlite3')
    with exclusive(runtime(c)/'backup.lock'):
        if not target.exists():
            temp=folder/(uuid.uuid4().hex+'.tmp')
            try:
                with storage.readonly(c['db']) as source: storage.copy_database(source,temp)
                os.replace(temp,target)
            finally: temp.unlink(missing_ok=True)
        else:
            with storage.readonly(target) as db: storage.verify_database(db)
        try: backup_engine.catalog_add(folder,target,'manual')
        except OSError: pass
    return target

def onedrive_backup(c, *, kind='intervalo', now=None):
    """Confirm the revision in the immutable snapshot, never a later live state."""
    status=runtime(c)/'onedrive_backup.json'
    with exclusive(runtime(c)/'backup.lock'):
        try: previous=json.loads(status.read_text(encoding='utf-8'))
        except (OSError,ValueError): previous={}
        if not isinstance(previous,dict):previous={}
        current=backup_engine.snapshot_metadata(c['db'])
        if not backup_engine.status_matches(previous,current['database_id']):previous={}
        destinations=policy.destinations(c)
        expected={str(path) for path in destinations}
        confirmed=previous.get('destinations',[])
        same_destinations=(isinstance(confirmed,list) and {r.get('destination') for r in confirmed}==expected
                           and all(r.get('ok') and r.get('file') and Path(r['file']).is_file() for r in confirmed))
        if (kind=='intervalo' and previous.get('ok') and previous.get('marker')==current['marker']
                and previous.get('file') and previous.get('sha256') and same_destinations
                and previous.get('local_copy') and Path(previous['local_copy']).is_file()):
            try:
                saved=backup_engine.snapshot_metadata(previous['local_copy'])
                unchanged=(saved==current and od.digest(previous['local_copy'])==previous['sha256']
                           and all(od.digest(item['file'])==previous['sha256'] for item in confirmed))
            except (OSError,sqlite3.Error,ValueError):
                unchanged=False
            if unchanged:
                atomic_json(status,{**previous,'last_check':dt.datetime.now(UTC).isoformat(),'skipped_unchanged':True})
                return Path(previous['file'])
        local=None
        try:
            local=od.make_local_snapshot(c,kind=kind,now=now)
            saved=backup_engine.snapshot_metadata(local)
            if saved['database_id']!=current['database_id']:
                raise ValueError('A base mudou durante a cópia. Nenhuma réplica foi confirmada.')
            local_digest=od.digest(local)
            outcomes=[]; target=None
            for destination in destinations:
                try:
                    result=od.replicate({**c,'replica':str(destination)},local,kind=kind,now=now)
                    if target is None: target=result
                    outcomes.append({'destination':str(destination),'ok':True,'file':str(result)})
                except Exception as e:
                    outcomes.append({'destination':str(destination),'ok':False,'error':str(e),'conflict':isinstance(e,ValueError)})
            if not all(x['ok'] for x in outcomes):
                previous={**previous,'destinations':outcomes}
                message='Falha em destino(s): '+ '; '.join(x['destination']+': '+x.get('error','') for x in outcomes if not x['ok'])
                raise (ValueError if any(x.get('conflict') for x in outcomes) else OSError)(message)
            atomic_json(status,{'ok':True,'last_success':dt.datetime.now(UTC).isoformat(),'file':str(target),
                                'local_copy':str(local),'kind':kind,'replica':str(Path(c['replica']).resolve()),
                                'destinations':outcomes,**saved,'sha256':local_digest,'skipped_unchanged':False})
            return target
        except Exception as e:
            atomic_json(status,{**previous,'ok':False,'database_id':current['database_id'],
                                'last_attempt':dt.datetime.now(UTC).isoformat(),'error':str(e),
                                'local_copy':str(local) if local else '', 'replica':str(Path(c['replica']).resolve())})
            raise


def health_status(c):
    url=('http://127.0.0.1:'+str(c['port']) if c['mode']=='iis' else c['origin'])+'/healthz'
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url,timeout=4) as r:
            return (r.status==200 and json.load(r).get('ok') is True, '')
    except urllib.error.URLError as e:
        if c['mode']!='direct' or not isinstance(e.reason,ssl.SSLCertVerificationError):
            return False,str(e)
        # The exact explicitly configured PEM is a scoped trust anchor for the
        # supervisor only. No global trust changes, no insecure context, no redirects.
        try:
            pem=re.search(r'-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----',Path(c['tls_cert']).read_text(),re.S).group(0)
            expected=ssl.PEM_cert_to_DER_cert(pem)
            ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            ctx.minimum_version=ssl.TLSVersion.TLSv1_2
            ctx.load_verify_locations(cadata=pem)
            u=urlsplit(url)
            with contextlib.closing(http.client.HTTPSConnection(u.hostname,u.port or 443,timeout=4,context=ctx)) as conn:
                conn.connect()
                if conn.sock.getpeercert(binary_form=True)!=expected:
                    return False,'O certificado apresentado difere do PEM configurado.'
                conn.request('GET','/healthz'); r=conn.getresponse()
                ok=r.status==200 and json.load(r).get('ok') is True
                return ok,'TLS do supervisor validado com o PEM exato configurado; confiança nos navegadores/Windows ainda precisa ser validada pela TI.'
        except Exception as local_error:
            return False,'TLS: '+str(e.reason)+'; PEM local: '+str(local_error)
    except Exception as e:
        return False,str(e)


def health(c):
    return health_status(c)[0]

def crash_limit_reached(crashes, limit=3, window_minutes=10, now=None):
    """Desiste só com `limit` quedas dentro da janela; quedas antigas não acumulam (12.6, antes o contador nunca zerava)."""
    now=time.monotonic() if now is None else now
    recent=[t for t in crashes if now-t<=window_minutes*60]
    crashes[:]=recent
    return len(recent)>=limit


def restart_delay(crashes, window_minutes=10, now=None):
    """Espera crescente entre reinícios dentro da janela: 5 s, 30 s, 120 s."""
    now=time.monotonic() if now is None else now
    recent=sum(1 for t in crashes if now-t<=window_minutes*60)
    return (5,30,120)[min(max(recent,1),3)-1]


def rotate_child_log(path, limit=5*1024*1024, keep=3):
    """Rotaciona o log do processo filho na partida (antes só havia um aviso acima de 5 MiB)."""
    path=Path(path)
    try:
        if not path.exists() or path.stat().st_size<=limit: return
        for index in range(keep,0,-1):
            older=path.with_name(f'{path.name}.{index}')
            newer=path.with_name(f'{path.name}.{index-1}') if index>1 else path
            if newer.exists(): os.replace(newer,older)
    except OSError:
        logging.exception('Não foi possível rotacionar %s',path)


def server_args(c):
    # O supervisor é dono das cópias (intervalo, diária GFS, encerramento): o app não grava a sua cópia diária paralela.
    a=[sys.executable,str(ROOT/'app.py'),'serve','--db',c['db'],'--bind',c['bind'],'--port',str(c['port']),'--backup-retention',str(c['backup_retention']),'--no-daily-backup']
    if c['mode']!='http': a+=['--secure-cookie']
    if c['mode']=='iis': a+=['--public-origin',c['origin']]
    elif c['mode']=='direct': a+=['--tls-cert',c['tls_cert'],'--tls-key',c['tls_key']]
    else: a+=['--lan-http']
    return a

def supervisor(c, config=CONFIG):
    from backup_worker import BackupWorker,record_failure
    print('PCM MAITY | Servidor Python',flush=True)
    print('URL:',c['origin'],flush=True)
    print('Banco:',c['db'],flush=True)
    print('Réplica:',c['replica'],flush=True)
    print('Acompanhe o status e encerre pelo painel PCM_Server.',flush=True)
    d=runtime(c); state=d/'state.json'; stop=d/'stop.json'; token=uuid.uuid4().hex
    handler=RotatingFileHandler(d/'supervisor.log',maxBytes=c.get('log_size_mib',1)*1024*1024,backupCount=c.get('log_retention',5),encoding='utf-8')
    logging.basicConfig(level=logging.INFO,handlers=[handler],format='%(asctime)s %(levelname)s %(message)s')
    with contextlib.ExitStack() as locks:
        if Path(config).resolve()==pcm_install.config_path().resolve():
            locks.enter_context(exclusive(pcm_install.config_path().parent/'instance.lock'))
        locks.enter_context(exclusive(d/'server.lock'))
        if Path(config).resolve()==pcm_install.config_path().resolve():
            import update_center
            update_center.check_supervisor(ROOT)
        # Refuse port already used rather than adopting unknown process.
        with socket.socket() as s:
            if os.name=='nt': s.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            else: s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            s.bind((c['bind'],c['port']))
        # Um snapshot do intervalo já protege a partida e é reutilizado pela réplica.
        if c.get('backup_on_start',True):
            with exclusive(runtime(c)/'backup.lock'):
                od.make_local_snapshot(c)
        def refresh_certificate():
            nonlocal c
            info=lifecycle.certificate_info(c)
            logging.log(logging.WARNING if info.get('status') in ('warning','expired','not_yet_valid') else logging.INFO,'Certificado: %s',lifecycle.describe(info))
            if lifecycle.needs_renewal(c):
                new=lifecycle.prepare_rotation(c)
                lifecycle.commit_rotation(config,c,new)
                c=new
                logging.warning('Certificado de teste renovado. Clientes podem precisar confiar no novo PEM. %s',lifecycle.describe(lifecycle.certificate_info(c)))
                return True
            return False
        refresh_certificate()
        certificate=lifecycle.certificate_info(c)
        if certificate.get('status') in ('expired','not_yet_valid'):
            raise ValueError('Certificado TLS inválido: '+lifecycle.describe(certificate)+'. Corrija o certificado ou o relógio do sistema antes de iniciar.')
        next_certificate_check=time.monotonic()+lifecycle.policy(c)['tls_check_seconds']
        started=time.time(); last_slot=None if c.get('backup_on_start',True) else od.slot(dt.datetime.now(UTC),c.get('backup_interval_minutes',30)); last_daily=None; next_daily_attempt=0; next_replica_attempt=0; child=None; failures=0; restart_count=0; crashes=[]; drill_thread=None
        database_id=backup_engine.snapshot_metadata(c['db'])['database_id']
        copier=BackupWorker(d)
        corporate_probe=runtime_health.CorporateProbe()
        last_https_state=None
        backup_result=None
        def stopping():
            try: return json.loads(stop.read_text())['token']==token
            except (OSError,ValueError,KeyError): return False
        running_version=__import__('update_center').release(ROOT)['version']
        def publish(status,detail=''):
            nonlocal last_https_state
            https=corporate_probe.sample(c['origin'] if c['mode'] in ('iis','direct') and status in ('Online','Verificar') else None)
            if https:
                signature=(https['state'],https.get('code'),https.get('http_status'))
                if signature!=last_https_state:
                    evidence=runtime_health.corporate_status(c['mode'],https)
                    logging.log(logging.INFO if signature[0]=='available' else logging.WARNING,
                                'HTTPS corporativo: %s %s',evidence['detail'],evidence['action'])
                    last_https_state=signature
            atomic_json(state,dict(token=token,status=status,detail=detail,pid=os.getpid(),child_pid=child.pid if child else None,started=started,heartbeat=time.time(),restarts=restart_count,origin=c['origin'],code_root=str(ROOT),database=c['db'],database_id=database_id,version=running_version,certificate=certificate,backup_job=copier.state(),backup_result=backup_result,corporate_https=https))
        try:
            while not stopping():
                publish('Iniciando')
                rotate_child_log(d/'child.log')
                with open(d/'child.log','ab',buffering=0) as out:
                    child_stop=d/'child-stop.json'; child_token=uuid.uuid4().hex; rotate=False
                    env=dict(os.environ,PCM_SUPERVISOR_STOP_FILE=str(child_stop),PCM_SUPERVISOR_TOKEN=child_token,PCM_TLS_MANAGED='1' if certificate.get('managed') else '0')
                    child=subprocess.Popen(server_args(c),cwd=ROOT,stdout=out,stderr=subprocess.STDOUT,env=env,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
                    failures=0
                    try:
                        while child.poll() is None and not stopping():
                            completed=copier.poll()
                            if completed:
                                backup_result=completed
                                if completed['ok']:
                                    copied_at=dt.datetime.fromisoformat(completed['now'])
                                    if completed['kind']=='intervalo':last_slot=od.slot(copied_at,c.get('backup_interval_minutes',30))
                                    elif completed['kind']=='diario':last_daily=policy.daily_date(c,copied_at)
                                else:logging.error('Backup não concluído: %s',completed.get('error','Consulte backup-worker.log.'))
                            ok,reason=health_status(c)
                            failures=0 if ok else failures+1
                            publish('Online' if ok else 'Verificar', reason if ok else 'Healthz indisponível: '+reason)
                            if failures==1: logging.warning('Healthz: %s',reason)
                            now=dt.datetime.now(UTC); current_slot=od.slot(now,c.get('backup_interval_minutes',30))
                            day=policy.daily_date(c,now)
                            if not copier.running and c.get('backup_daily_time') and day is not None and day!=last_daily and time.monotonic()>=next_daily_attempt:
                                next_daily_attempt=time.monotonic()+60
                                try:copier.start(c,kind='diario',now=now)
                                except Exception:logging.exception('Processo de backup diário indisponível; nova tentativa em 60 s.')
                            elif not copier.running and current_slot!=last_slot and time.monotonic()>=next_replica_attempt:
                                next_replica_attempt=time.monotonic()+60
                                try:copier.start(c,now=now)
                                except Exception:logging.exception('Processo de réplica indisponível; nova tentativa em 60 s.')
                            if time.monotonic()>=next_certificate_check:
                                next_certificate_check=time.monotonic()+lifecycle.policy(c)['tls_check_seconds']
                                certificate=lifecycle.certificate_info(c)
                                try:
                                    if lifecycle.needs_renewal(c):
                                        backup(c)
                                        rotate=refresh_certificate()
                                        certificate=lifecycle.certificate_info(c)
                                        if rotate:
                                            publish('Renovando TLS','Reinício controlado; novo certificado de teste pode exigir confiança nos clientes.')
                                            break
                                    else: logging.log(logging.WARNING if certificate.get('status') in ('warning','expired','not_yet_valid') else logging.INFO,'Certificado: %s',lifecycle.describe(certificate))
                                except Exception:
                                    logging.exception('Renovação TLS falhou; mantendo par anterior e tentando novamente em uma hora.')
                                    next_certificate_check=time.monotonic()+3600
                            if drill_thread is None or not drill_thread.is_alive():
                                drill_file=d/'restore_drill.json'
                                if backup_engine.drill_due(drill_file,database_id=database_id):
                                    folder=Path(c['db']).parent/'backups'
                                    drill_thread=threading.Thread(target=lambda:logging.info('Ensaio de restauração: %s',backup_engine.restore_drill(folder,drill_file,database_id=database_id)),daemon=True)
                                    drill_thread.start()
                            # Do not kill a busy server merely because health check fails.
                            if stopping(): break
                            time.sleep(3)
                    finally:
                        if child.poll() is None:
                            publish('Encerrando')
                            atomic_json(child_stop,{'token':child_token})
                            try: child.wait(timeout=60)
                            except subprocess.TimeoutExpired:
                                publish('Encerramento pendente','Processo ainda ativo; aguardando mais 120 s antes de encerrar à força.')
                                logging.warning('Processo do PCM não encerrou em 60 s; nova espera de 120 s.')
                                try: child.wait(timeout=120)
                                except subprocess.TimeoutExpired:
                                    # O SQLite em WAL mantém a última transação confirmada; o último snapshot bom continua no catálogo.
                                    logging.error('Processo do PCM encerrado à força após 180 s sem resposta (pid %s).',child.pid)
                                    child.kill(); child.wait(timeout=30)
                if stopping(): break
                if rotate:
                    publish('Reiniciando TLS'); continue
                restart_count+=1; logging.warning('Processo finalizado: %s',child.returncode)
                crashes.append(time.monotonic())
                if crash_limit_reached(crashes,c.get('restart_limit',3),c.get('restart_window_minutes',10)):
                    raise RuntimeError('Limite de reinícios atingido: '+str(c.get('restart_limit',3))+' quedas em '
                                       +str(c.get('restart_window_minutes',10))+' minutos; consulte logs.')
                wait=restart_delay(crashes,c.get('restart_window_minutes',10))
                publish('Reiniciando','Nova tentativa em '+str(wait)+' s.'); time.sleep(wait)
        finally:
            shutdown_detail=''
            while copier.running:
                completed=copier.poll()
                if completed:
                    backup_result=completed
                    if not completed['ok']:shutdown_detail=completed.get('error','Cópia anterior não confirmada.')
                else:
                    publish('Finalizando cópia','Servidor web encerrado; aguardando o processo de cópia com prazo controlado.')
                    time.sleep(1)
            if c.get('backup_on_stop',True) and stopping() and child is not None and child.poll() is not None:
                publish('Backup final')
                try:
                    copier.start(c,kind='encerramento')
                    while copier.running:
                        completed=copier.poll()
                        if completed:
                            backup_result=completed
                            if not completed['ok']:raise OSError(completed.get('error','Réplica final não confirmada.'))
                            shutdown_detail='Cópia final verificada e replicada.'
                        else:
                            publish('Backup final','A cópia está em processo separado; o painel continuará atualizado.')
                            time.sleep(1)
                except Exception as error:
                    logging.exception('Réplica final não confirmada; preservando snapshot local após encerramento.')
                    try:
                        with exclusive(runtime(c)/'backup.lock'):
                            local=od.make_local_snapshot(c,kind='encerramento')
                        record_failure(c,error,local)
                        shutdown_detail='Cópia final local preservada; réplica pendente. '+str(error)
                    except Exception:
                        logging.exception('Falha também na cópia local final.')
                        shutdown_detail='Cópia final não confirmada. Consulte os logs antes de desligar o computador.'
            publish('Parado',shutdown_detail)

def request_stop(c):
    d=runtime(c); st=json.loads((d/'state.json').read_text())
    if st['status']=='Parado' or time.time()-st['heartbeat']>90: raise ValueError('Supervisor não está ativo ou precisa de diagnóstico.')
    atomic_json(d/'stop.json',{'token':st['token']})

def sha256(path):
    with open(path,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def stage_update(c,archive,expected,destination):
    # Hash must be independently supplied by IT. No automatic code execution or activation.
    if not re.fullmatch('[0-9a-fA-F]{64}',expected) or sha256(archive)!=expected.lower(): raise ValueError('SHA-256 não corresponde ao aprovado pela TI.')
    destination=Path(destination).resolve()
    if destination.exists(): raise ValueError('Use pasta nova para homologação da versão.')
    if destination.is_relative_to(Path(c['db']).parent) or destination.is_relative_to(ROOT): raise ValueError('Use pasta externa à instalação e aos dados.')
    with zipfile.ZipFile(archive) as z:
        entries=z.infolist(); seen=set(); total=0
        for item in entries:
            name=item.filename; p=PurePosixPath(name); parts=p.parts
            if not parts or parts[0]!='curva-s' or any(x in ('..','.') or ':' in x or x.endswith(('.', ' ')) or re.search(r'[<>"|?*\x00-\x1f]',x) or x.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))} for x in parts) or '\\' in name or p.is_absolute() or stat.S_ISLNK(item.external_attr>>16): raise ValueError('Caminho não permitido no ZIP: '+name)
            key='/'.join(parts).casefold()
            if key in seen: raise ValueError('Entrada duplicada no ZIP.')
            seen.add(key); total+=item.file_size
            if len(parts)>1 and parts[1].casefold() in {'dados','dados_homologacao','dados_teste_rede','corporate.json','certificados','certificados_teste','logs','backups','backups_pcm','pcm_backups'} and '/'.join(parts).casefold() not in {'curva-s/dados','curva-s/dados/leia-me.txt'}: raise ValueError('Pacote contém dados/configuração operacional.')
            if not item.is_dir() and (p.suffix.casefold() in {'.sqlite3','.sqlite','.db','.pem','.pfx','.key','.wal','.shm','.pyc','.pyo'} or p.name.casefold()=='corporate.json'): raise ValueError('Arquivo operacional não permitido: '+name)
            if total>500*1024**2 or len(entries)>20000: raise ValueError('Pacote excede limites de extração.')
        if 'curva-s/app.py' not in seen or 'curva-s/storage.py' not in seen: raise ValueError('Pacote não contém aplicação PCM.')
        destination.mkdir(parents=True)
        try:
            z.extractall(destination)
            atomic_json(destination/'pacote_verificado.json',{'sha256':expected.lower(),'archive':Path(archive).name,'staged_at':dt.datetime.now(UTC).isoformat()})
        except BaseException:
            shutil.rmtree(destination); raise
    return destination

def restore_copy(source,destination):
    dest=Path(destination).resolve()
    if dest.exists(): raise ValueError('Restaure em arquivo novo; nunca sobreponha produção.')
    if corporate_setup.synced_path(dest): raise ValueError('Restaure em pasta local não sincronizada.')
    dest.parent.mkdir(parents=True,exist_ok=True); storage.restore_database(source,dest); return dest

def present_window(win):
    """Bring a user-opened window onto the current screen, without persistent topmost."""
    win.update_idletasks()
    win.deiconify()
    win.state('normal')
    w=min(win.winfo_width(),max(1,win.winfo_screenwidth()-40))
    h=min(win.winfo_height(),max(1,win.winfo_screenheight()-80))
    x=max(0,(win.winfo_screenwidth()-w)//2); y=max(0,(win.winfo_screenheight()-h)//2)
    win.geometry(f'{w}x{h}+{x}+{y}')
    win.lift()
    win.focus_set()


def window_version():
    """Versão e canal do pacote para o título das janelas, lidos de release.json."""
    try:
        manifest=json.loads((ROOT/'release.json').read_text(encoding='utf-8'))
        suffix=' — pré-homologação' if manifest.get('channel')=='pre-homologacao' else ''
        return (manifest.get('commercial_version')+' | técnica '+manifest['version'] if manifest.get('commercial_version') else manifest['version'])+suffix
    except (OSError,ValueError,KeyError):
        return ''

def gui(bootstrap=False, ip=None, manager=False, suppress_auto=False):
    import tkinter as tk
    from tkinter import ttk,messagebox,filedialog,simpledialog
    import webbrowser
    win=tk.Tk(); win.title('PCM Maity | Corporate Server '+window_version()); win.geometry(f'{min(1080,win.winfo_screenwidth()-40)}x{min(730,win.winfo_screenheight()-90)}'); win.minsize(min(700,win.winfo_screenwidth()-40),min(490,win.winfo_screenheight()-80)); win.configure(bg='#eaf0ec')
    win.after_idle(lambda:present_window(win))
    style=ttk.Style(); style.theme_use('clam'); style.configure('TButton',padding=8); style.configure('Primary.TButton',background='#176447',foreground='white',font=('Segoe UI',10,'bold')); style.map('Primary.TButton',background=[('disabled','#b6c9bf'),('active','#20815d')],foreground=[('disabled','#65766d')]); style.configure('TFrame',background='#eaf0ec'); style.configure('TCheckbutton',background='#eaf0ec'); style.configure('TLabel',background='#eaf0ec',foreground='#173e30',font=('Segoe UI',10))
    top=tk.Frame(win,bg='#164c37',padx=18,pady=9); top.pack(fill='x'); tk.Label(top,text='PCM MAITY  /  CENTRAL DO SERVIDOR',bg='#164c37',fg='white',font=('Segoe UI',17,'bold')).pack(anchor='w'); tk.Label(top,text='Controle local da instalação • '+window_version(),bg='#164c37',fg='#b8dac8',font=('Segoe UI',10)).pack(anchor='w')
    body=ttk.Frame(win,padding=12); body.pack(fill='both',expand=True)
    status=tk.StringVar(value='Carregando'); detail=tk.StringVar(); detail_summary=tk.StringVar()
    status_row=ttk.Frame(body); status_row.pack(fill='x')
    ttk.Label(status_row,textvariable=status,font=('Segoe UI',20,'bold')).pack(side='left',fill='x',expand=True)
    ttk.Button(status_row,text='Detalhes e caminhos',command=lambda:action(show_details)()).pack(side='right')
    # Stable height: long paths and TLS messages cannot push management tabs off screen.
    summary=tk.Label(body,textvariable=detail_summary,bg='#eaf0ec',fg='#173e30',font=('Segoe UI',10),anchor='nw',justify='left',height=2)
    summary.pack(fill='x',pady=(3,6))
    detail.trace_add('write',lambda *_:detail_summary.set('\n'.join(detail.get().splitlines()[:2])))
    body.bind('<Configure>',lambda event:summary.configure(wraplength=max(100,event.width-26)),add='+')
    def action(fn):
        def run():
            try:
                from recoverable_dialog import active, present
                dialog=active(win)
                if dialog is not None: present(dialog); return
                import update_center
                if restarting: raise ValueError('Aguarde o encerramento e a reinicialização do servidor.')
                if update_center.pending().exists() and fn not in (stage,stop,open_logs): raise ValueError('Atualização pendente. Abra Central de atualizações e recupere a versão anterior.')
                fn()
            except Exception as e: messagebox.showerror('PCM',str(e))
        return run
    # Configuration and integrity checks run off the Tk thread. No stdin prompts.
    import queue
    start_queue=queue.Queue(); starting=False; open_pending=False; launched_at=0; launch_proc=None; restarting=False
    def start():
        nonlocal starting
        if starting or open_pending or restarting or is_running(): return
        cfg=pcm_install.config_path()
        if not cfg.exists():
            installation_manager(); return
        import preflight
        checks=preflight.run(cfg,running=False)
        paint_checks(checks)
        blockers=preflight.blocking(checks)
        if blockers:
            select_screen('Visão geral')
            messagebox.showwarning('PCM | Verificação antes de iniciar','O servidor não foi iniciado:\n\n'+'\n'.join('✗ '+c['label']+(' — '+c['detail'] if c['detail'] else '')+('\n   → '+c['fix'] if c['fix'] else '') for c in blockers))
            return
        selected=pcm_install.read_config(cfg,cfg.parent)
        import network_portability as net
        if net.needs_attention(selected):
            network=net.ask(win,selected)
            if network is None: return
            selected=net.apply_current(network,selected)
        choice=messagebox.askyesnocancel('Confirmar banco operacional',dashboard.start_confirmation_text(selected),parent=win,default='cancel')
        if choice is False:
            installation_manager(); return
        if choice is not True: return
        starting=True; status.set('Preparando servidor…'); detail.set('Validando configuração, banco, porta e certificado.')
        def worker():
            try:
                current=pcm_install.read_config(cfg,cfg.parent)
                if current!=selected: raise ValueError('Configuração mudou. Confirme novamente antes de iniciar.')
                corporate_setup.validate_replica_destination(current.get('replica'),current['db'])
                pcm_install.ensure(ROOT,ip=current['bind'] if current['mode']!='iis' else None,output=print)
                load_config()
                start_queue.put((True,''))
            except Exception as e: start_queue.put((False,str(e)))
        threading.Thread(target=worker,daemon=True).start()
        win.after(100,finish_start)
    def finish_start():
        nonlocal starting,open_pending,launched_at,launch_proc
        try: ok,msg=start_queue.get_nowait()
        except queue.Empty: win.after(100,finish_start); return
        starting=False
        if not ok:
            status.set('Configuração pendente'); detail.set(msg)
            messagebox.showerror('Inicialização automática',msg+'\n\nSe mudou de rede ou o backup está indisponível, use Rede e hospedagem → Perfis de rede / trocar IP.',parent=win); return
        if is_running(): return
        try:
            log_dir=runtime(load_config())
            with (log_dir/'startup.log').open('ab') as output:
                launch_proc=subprocess.Popen([sys.executable,'-u',str(Path(__file__).resolve()),'serve'],cwd=ROOT,stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
            open_pending=True; launched_at=time.time(); status.set('Iniciando servidor Python…')
        except Exception as e: messagebox.showerror('PCM',str(e),parent=win)
    def stop():
        if messagebox.askyesno('Encerrar','Encerrar servidor? Os usuários serão desconectados.'): request_stop(runtime_config())
    manual_backup=None
    def make_backup():
        nonlocal manual_backup
        from backup_worker import BackupWorker
        if manual_backup and manual_backup.running:
            messagebox.showinfo('Backup','Uma cópia manual já está em andamento.',parent=win);return
        c=load_config();manual_backup=BackupWorker(runtime(c))
        manual_backup.start(c,kind='manual')
        dialog=tk.Toplevel(win);dialog.title('PCM | Cópia de segurança');dialog.geometry('540x200');dialog.transient(win)
        message=tk.StringVar(value='Preparando cópia local e conferindo os destinos…')
        ttk.Label(dialog,textvariable=message,wraplength=480,padding=20).pack(fill='both',expand=True)
        close=ttk.Button(dialog,text='Fechar',command=dialog.destroy,state='disabled');close.pack(pady=10)
        dialog.protocol('WM_DELETE_WINDOW',lambda:dialog.withdraw() if manual_backup.running else dialog.destroy())
        def poll_backup():
            result=manual_backup.poll()
            if result is None:
                win.after(250,poll_backup);return
            if dialog.winfo_exists():
                message.set('Cópia verificada:\n'+result['file'] if result['ok'] else 'Cópia não confirmada:\n'+result.get('error','Consulte os logs.'))
                close.configure(state='normal');dialog.deiconify()
        win.after(250,poll_backup)
    def recover():
        src=filedialog.askopenfilename(filetypes=[('SQLite','*.sqlite3')]); dst=filedialog.asksaveasfilename(defaultextension='.sqlite3') if src else ''
        if dst: messagebox.showinfo('Cópia restaurada',str(restore_copy(src,dst)))
    def stage():
        import update_center as u
        if starting or open_pending: raise ValueError('Aguarde a partida do servidor.')
        from recoverable_dialog import open_dialog
        dlg=open_dialog(win,'PCM | Central de atualizações',720,520)
        if dlg is None:return
        frame=ttk.Frame(dlg,padding=15); frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='Central de atualizações',font=('Segoe UI',17,'bold')).pack(anchor='w')
        ttk.Label(frame,text='Use um ZIP assinado para atualizar sem mudar o esquema do banco. Para migrar o esquema, abra o pacote extraído e siga Gerenciar versões / migrar.',wraplength=640).pack(anchor='w',pady=8)
        active_manifest=u.release(u.active(ROOT)); msg=tk.StringVar(value='Versão ativa: '+active_manifest['version']+' | Comercial: '+active_manifest.get('commercial_version','—')+' | Esquema: '+str(active_manifest['schema'])); ttk.Label(frame,textvariable=msg,wraplength=640).pack(anchor='w',pady=8)
        chosen=[None]; result=queue.Queue(); busy=[False]
        def job(fn,done):
            nonlocal starting
            if busy[0]: return
            busy[0]=True; starting=True; msg.set('Processando… não feche o PCM.')
            def worker():
                try: result.put((True,fn()))
                except Exception as e: result.put((False,str(e)))
            def poll():
                nonlocal starting
                try: ok,value=result.get_nowait()
                except queue.Empty: win.after(150,poll); return
                busy[0]=False; starting=False
                if ok: done(value)
                else: msg.set(value); messagebox.showerror('Atualização',value,parent=dlg)
            threading.Thread(target=worker,daemon=True).start(); win.after(150,poll)
        def select():
            if busy[0]: return
            chosen[0]=None
            z=filedialog.askopenfilename(parent=dlg,title='Selecionar atualização assinada',filetypes=[('Atualização PCM','*.zip')])
            if not z: return
            key=u.base().parent/'config'/'release-signing-public.pem'
            if not key.is_file():
                source=filedialog.askopenfilename(parent=dlg,title='Primeiro uso: selecione a chave pública fornecida pelo responsável pelas versões',filetypes=[('Chave pública','*.pem')])
                if not source: return
                from cryptography.hazmat.primitives.serialization import load_pem_public_key
                from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
                raw=Path(source).read_bytes()
                if not isinstance(load_pem_public_key(raw),Ed25519PublicKey): raise ValueError('Selecione uma chave pública Ed25519.')
                fingerprint=hashlib.sha256(raw).hexdigest()
                if not messagebox.askyesno('Confiar na chave de atualização?', 'Confira a impressão digital com o responsável pelas versões antes de confirmar.\n\n'+fingerprint,parent=dlg): return
                with key.open('xb') as dest: dest.write(raw)
            def done(value):
                path,r=value; chosen[0]=path; counts={k:len(v) for k,v in r['files'].items()}
                msg.set(f"{r['old_version']} → {r['new_version']} | esquema {r['schema']}\n"+str(counts)+'\nRelatório completo: '+str(path))
            job(lambda:u.prepare_selected(ROOT,z),done)
        def install():
            if not chosen[0]: raise ValueError('Valide primeiro um ZIP.')
            if not messagebox.askyesno('Instalar versão','O servidor será interrompido. Confirma pacote aprovado e janela de manutenção? Não haverá restauração automática de dados.',parent=dlg): return
            def done(r):
                messagebox.showinfo('Atualização concluída','Versão '+r['version']+' online. Backup: '+r['backup'],parent=dlg)
                subprocess.Popen([sys.executable,str(Path(r['root'])/'corporate_server.py'),'gui'],cwd=r['root'],creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
                win.destroy()
            job(lambda:u.apply(ROOT,chosen[0],confirmed=True),done)
        def recover_update():
            if messagebox.askyesno('Recuperar','Retornar à versão anterior sem restaurar dados?',parent=dlg): job(lambda:u.recover(True),lambda r:msg.set(r))
        def stage_action(fn):
            try: fn()
            except Exception as e: messagebox.showerror('Atualização',str(e),parent=dlg)
        for label,fn in [('Selecionar e validar ZIP',select),('Instalar pacote validado',install),('Recuperar atualização interrompida',recover_update),('Histórico e status',lambda:messagebox.showinfo('Status',json.dumps(u.status(ROOT),ensure_ascii=False,indent=2),parent=dlg)),('Abrir relatório',lambda:os.startfile(str(chosen[0])) if chosen[0] and os.name=='nt' else None)]:
            ttk.Button(frame,text=label,command=lambda f=fn:stage_action(f)).pack(fill='x',pady=3)
        dlg.protocol('WM_DELETE_WINDOW',lambda:None if busy[0] else dlg.destroy())
        dlg.bind('<Escape>',lambda _e:None if busy[0] else dlg.destroy())
    def replica_status():
        c=runtime_config()
        if not c.get('replica'): messagebox.showinfo('Backups','Destino não configurado'); return
        try: st=json.loads((runtime(c)/'onedrive_backup.json').read_text(encoding='utf-8'))
        except (OSError,ValueError): messagebox.showinfo('Backups','Nenhuma réplica registrada ainda. Destino: '+str(c['replica'])); return
        database_id=dashboard.database_identity(c['db'])
        if not backup_engine.status_matches(st,database_id):
            messagebox.showinfo('Backups','A geração atual ainda não tem cópia confirmada.\nBase: '+c['db']+'\nGeração: '+database_id,parent=win);return
        if not st.get('file') or not Path(st['file']).resolve().is_relative_to(Path(c['replica']).resolve()):
            messagebox.showinfo('Backups','Ainda não há confirmação de cópia no destino ativo: '+str(c['replica'])); return
        messagebox.showinfo('Backups',('Base: '+c['db']+'\nGeração: '+database_id+'\nÚltima réplica gravada (UTC): '+st.get('last_success','—')+'\n'+st.get('file','')+'\n'+('Última tentativa: OK' if st.get('ok') else 'Falha: '+st.get('error',''))+'\nCópia local: '+st.get('local_copy','')+'\nDestino ativo: '+str(c['replica'])+'\nDestinos da última tentativa: '+json.dumps(st.get('destinations',[]),ensure_ascii=False)+('\nA sincronização na nuvem deve ser conferida no OneDrive.' if corporate_setup.synced_path(c['replica']) else '')))
    def open_logs():
        c=load_config(); p=runtime(c); os.startfile(str(p)) if os.name=='nt' else None
    def is_running():
        try:
            raw=json.loads(CONFIG.read_text(encoding='utf-8-sig'))
            d=corporate_setup.resolve_path(raw['db'],CONFIG.parent).parent/'corporate'
            if not (d/'server.lock').exists(): return False
            try:
                with exclusive(d/'server.lock'): return False
            except OSError: return True
        except (OSError,ValueError,KeyError): return False
    def network_profiles():
        if starting or open_pending or restarting or is_running(): raise ValueError('Encerre o servidor antes de trocar a rede.')
        import network_portability as net
        cfg=pcm_install.config_path(); current=pcm_install.read_config(cfg,cfg.parent)
        choice=net.ask(win,current)
        if choice:
            new=net.apply_current(choice,current)
            status.set('Parado'); detail.set('Rede configurada: '+new['origin']+' — clique Iniciar.')
    def configure(initial_mode=None):
        if manual_backup and manual_backup.running:raise ValueError('Aguarde a cópia manual antes de alterar a configuração.')
        if starting or open_pending: raise ValueError('Aguarde a conclusão da partida antes de alterar a configuração.')
        import installation_lifecycle as install_life
        if install_life.marker().exists(): raise ValueError('Use Gerenciar instalação para reinstalar ou recuperar primeiro.')
        if not pcm_install.config_path().exists():
            installation_manager(); return
        corporate_setup.show_wizard(win,ROOT,CONFIG,lambda path,c: pcm_install.persist(c,path),is_running,initial_mode=initial_mode)
    def hosting():
        try: raw=json.loads(CONFIG.read_text(encoding='utf-8-sig'))
        except (OSError,ValueError): raw={}
        __import__('hosting_manager').show(win,configure,raw)
    def backup_destination():
        if starting or open_pending or is_running() or (manual_backup and manual_backup.running): raise ValueError('Pare o servidor e aguarde o backup de encerramento antes de mudar o destino.')
        c=pcm_install.read_config(CONFIG,CONFIG.parent)
        choice=messagebox.askyesnocancel('Destino dos backups','Destino atual: '+c['replica']+'\nSim: usar pasta local padrão.\nNão: escolher outra pasta autorizada (inclusive OneDrive).\nCancelar: manter atual. Os backups antigos não serão movidos.',parent=win)
        if choice is None: return
        p=corporate_setup.local_replica_default() if choice else filedialog.askdirectory(parent=win)
        if not p: return
        p=Path(p).resolve(); db=Path(c['db']).resolve()
        if p.is_relative_to(db.parent): raise ValueError('Réplica precisa ficar fora da pasta do banco.')
        p.mkdir(parents=True,exist_ok=True)
        with exclusive(CONFIG.parent/'install.lock'):
            fresh=pcm_install.read_config(CONFIG,CONFIG.parent)
            if fresh!=c or pcm_install.locked_db(c['db']): raise ValueError('Configuração mudou ou servidor ativo.')
            import tempfile
            with tempfile.NamedTemporaryFile(prefix='.pcm-diagnostico-',dir=p): pass
            fresh['replica']=str(p)
            if fresh.get('replica_secondary') and Path(fresh['replica_secondary']).resolve()==p: fresh['replica_secondary']=''
            pcm_install.persist(fresh,CONFIG)
        messagebox.showinfo('Backups','Destino salvo: '+str(p)+'\nInicie o servidor para aplicar. Os backups antigos permanecem no local anterior.',parent=win)
    def backup_storage():
        c=pcm_install.read_config(CONFIG,CONFIG.parent)
        lines=[]
        for folder in [Path(c['db']).parent/'backups',*policy.destinations(c)]:
            try:
                usage=shutil.disk_usage(folder if folder.exists() else folder.parent)
                lines.append(f'{folder}\nEspaço livre: {usage.free/1024**3:.2f} GiB / {usage.total/1024**3:.2f} GiB')
            except OSError as e: lines.append(str(folder)+'\nIndisponível: '+str(e))
        lines.append(f"Intervalo: {c['backup_interval_minutes']} min; até {policy.periodic_limit(c)} cópias periódicas por geração e destino.")
        messagebox.showinfo('Armazenamento de backups','\n\n'.join(lines),parent=win)
    def config_history():
        folder=pcm_install.od.local_database_default().resolve().parent.parent/'config_backups'
        if not folder.is_dir(): messagebox.showinfo('Histórico','Nenhuma configuração anterior arquivada.',parent=win); return
        if os.name=='nt': os.startfile(str(folder))
        else: webbrowser.open(folder.as_uri())
    def diag():
        if is_running():
            messagebox.showinfo('Diagnóstico','Servidor em execução. A porta está em uso pelo PCM.\nBanco íntegro; esquema '+str(storage.SCHEMA_VERSION)); return
        configure()
    def homolog():
        p=ROOT/'Iniciar_Homologacao_PCM.exe'
        if os.name!='nt' or not p.is_file(): raise ValueError('Iniciador Windows de homologação não encontrado.')
        if messagebox.askyesno('Homologação','Abrir ambiente independente de teste? Use uma cópia autorizada. Nenhuma configuração de produção será alterada.'):
            subprocess.Popen([str(p)],cwd=ROOT,creationflags=subprocess.CREATE_NEW_CONSOLE)

    def startup_settings():
        import windows_startup
        windows_startup.show(win, ROOT)

    def choose_backup_folder(parent, target):
        folder=filedialog.askdirectory(parent=parent,title='Escolha o DESTINO dos próximos backups (local, rede ou OneDrive autorizado)',mustexist=True)
        if not folder: return None
        chosen=corporate_setup.validate_replica_destination(folder,target)
        if not messagebox.askyesno('Confirmar destino de backups','Os próximos backups serão gravados em:\n'+chosen+'\n\nA pasta de origem da restauração e os backups antigos permanecerão intactos. Confirmar?',parent=parent): return None
        return chosen

    def installation_manager():
        import installation_lifecycle as install_life
        if starting or open_pending or is_running() or (manual_backup and manual_backup.running): raise ValueError('Pare o servidor e aguarde o backup antes de gerenciar a instalação.')
        from recoverable_dialog import open_dialog
        dlg=open_dialog(win,'PCM | Gerenciar dados e instalação',760,740)
        if dlg is None:return
        scroll=ttk.Scrollbar(dlg,orient='vertical'); scroll.pack(side='right',fill='y')
        canvas=tk.Canvas(dlg,bg='#eaf0ec',highlightthickness=0,yscrollcommand=scroll.set); canvas.pack(side='left',fill='both',expand=True); scroll.configure(command=canvas.yview)
        panel=ttk.Frame(canvas,padding=16); item=canvas.create_window((0,0),window=panel,anchor='nw')
        panel.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all'))); canvas.bind('<Configure>',lambda e:canvas.itemconfigure(item,width=e.width))
        ttk.Label(panel,text='PCM | Gerenciador de instalação',font=('Segoe UI',17,'bold')).pack(anchor='w')
        ttk.Label(panel,text='Escolha como iniciar, recuperar ou transferir o projeto. Nenhum banco será substituído sem confirmação e arquivo de segurança.',wraplength=550).pack(anchor='w',pady=8)
        ttk.Label(panel,text=dashboard.configured_database(pcm_install.config_path()),wraplength=620).pack(anchor='w',pady=(0,8))
        def job(fn, start_after=False):
            if not messagebox.askyesno('Confirmar','Todas as instâncias e serviços externos estão encerrados? Confirma esta operação?',parent=dlg): return
            dlg.destroy()
            nonlocal starting
            starting=True; status.set('Gerenciando instalação…'); detail.set('Validando dados e configuração. Não feche a janela.')
            result=queue.Queue()
            def worker():
                try: result.put((True,str(fn())))
                except Exception as e: result.put((False,str(e)))
            def poll():
                nonlocal starting
                try: ok,msg=result.get_nowait()
                except queue.Empty: win.after(100,poll); return
                starting=False; status.set('Configuração concluída' if ok else 'Configuração pendente'); detail.set(msg)
                if ok:
                    messagebox.showinfo('PCM',msg,parent=win)
                    if start_after: start()
                else: messagebox.showerror('PCM',msg,parent=win)
            threading.Thread(target=worker,daemon=True).start(); win.after(100,poll)
        def reinstall(uninstall=False):
            try:
                if not pcm_install.config_path().exists(): raise ValueError('Selecione explicitamente o banco.')
                src=install_life.select_data(ROOT)
            except Exception:
                src=filedialog.askopenfilename(parent=dlg,title='Selecione o banco operacional',filetypes=[('SQLite','*.sqlite3 *.db *.sqlite')])
                if not src: return
            mode='direct'; addr=None
            if not uninstall:
                mode=simpledialog.askstring('Hospedagem','Reinstalar em http ou direct (HTTPS)',initialvalue='direct',parent=dlg)
                if mode not in ('direct','http'): return
                if mode=='http' and not messagebox.askyesno('HTTP privado','HTTP não criptografa dados ou senhas. Confirma rede privada isolada autorizada pela TI?',parent=dlg): return
                addr=simpledialog.askstring('Rede','IPv4 local (vazio = detectar)',parent=dlg)
                if addr is None: return
            replica=None if uninstall else choose_backup_folder(dlg,src)
            if not uninstall and not replica: return
            job(lambda:install_life.reset(ROOT,explicit=str(src),uninstall=uninstall,confirmed=True,mode=mode,ip=addr or None,replica=replica),not uninstall)
        def restore_project():
            import project_migration as migration
            folder=filedialog.askdirectory(parent=dlg,title='Selecione a pasta ATUAL do último backup autorizado',mustexist=True)
            if not folder: return
            f=filedialog.askopenfilename(parent=dlg,title='Selecione e confira o último backup desta pasta',initialdir=folder,filetypes=[('Backup PCM','*.zip *.sqlite3 *.db *.sqlite')])
            if not f: return
            m=migration.inspect(f)
            if m['schema']!=storage.SCHEMA_VERSION and not messagebox.askyesno('Migração de esquema',f"Backup esquema {m['schema']}. Será migrada apenas a cópia restaurada para {storage.SCHEMA_VERSION}. Use primeiro ambiente de homologação. Continuar?",parent=dlg): return
            facts=m['facts']
            comparison=''
            try:
                current=Path(pcm_install.read_config(pcm_install.config_path(),pcm_install.config_path().parent)['db']) if pcm_install.config_path().exists() else pcm_install.od.local_database_default()
                if current.exists():
                    old=migration.database_facts(current)
                    comparison=f"\nBanco atual: {current}\nÚltimo evento {old['last_audit'] or 'sem registro'}; {old['actual_count']} apontamentos; {old['movement_count']} movimentos; {old['baseline_count']} baselines."
                    if any(facts[k]<old[k] for k in ('actual_count','movement_count','baseline_count')) or (old['last_audit'] and (not facts['last_audit'] or facts['last_audit']<old['last_audit'])):
                        comparison+='\nATENÇÃO: a cópia apresenta indícios de dados anteriores.'
            except (OSError, ValueError, sqlite3.Error):
                comparison='\nNão foi possível comparar com o banco atual.'
            if not messagebox.askyesno('Conferir backup',f"Arquivo selecionado: {f}\nData do arquivo: {m['created_at']} ({m.get('date_source','manifesto')})\nEsquema: {m['schema']}\nÚltimo evento: {facts['last_audit'] or 'sem registro'}; {facts['actual_count']} apontamentos; {facts['movement_count']} movimentos; {facts['baseline_count']} baselines.{comparison}\nA restauração invalida envios móveis anteriores. Arquivar banco atual e restaurar?",parent=dlg): return
            mode=addr=port=None
            if not pcm_install.config_path().exists():
                mode=simpledialog.askstring('Hospedagem','Modo da nova instalação: http ou direct (HTTPS)',initialvalue='direct',parent=dlg)
                if mode not in ('http','direct'): return
                if mode=='http' and not messagebox.askyesno('HTTP privado','HTTP não protege credenciais ou dados. Confirma rede privada isolada e autorização da TI?',parent=dlg): return
                addr=simpledialog.askstring('Rede','IPv4 local (vazio = detectar)',parent=dlg)
                if addr is None: return
                port=simpledialog.askinteger('Porta interna','Escolha a porta de 1 a 65535 (ex.: 8081, 8082, 8443).',initialvalue=8081,minvalue=1,maxvalue=65535,parent=dlg)
                if port is None: return
            cfg=pcm_install.config_path()
            target=pcm_install.read_config(cfg,cfg.parent)['db'] if cfg.exists() else pcm_install.od.local_database_default()
            replica=choose_backup_folder(dlg,target)
            if not replica: return
            job(lambda:migration.restore(ROOT,f,confirmed=True,expected_sha=m['sha256'],mode=mode,ip=addr or None,port=port,replica=replica),True)
        def select_operational():
            f=filedialog.askopenfilename(parent=dlg,title='Selecione o banco operacional autorizado',filetypes=[('SQLite','*.sqlite3 *.db *.sqlite')])
            if not f: return
            if not messagebox.askyesno('Confirmar banco operacional',f'Usar explicitamente este banco?\n{f}\nPara restaurar uma cópia, utilize Iniciar projeto a partir de backup.',parent=dlg): return
            mode=simpledialog.askstring('Hospedagem','Modo: http ou direct (HTTPS)',initialvalue='direct',parent=dlg)
            if mode not in ('http','direct'): return
            if mode=='http' and not messagebox.askyesno('HTTP privado','Confirma rede privada isolada autorizada pela TI? HTTP não criptografa dados.',parent=dlg): return
            addr=simpledialog.askstring('Rede','IPv4 local (vazio = detectar)',parent=dlg)
            if addr is None: return
            port=simpledialog.askinteger('Porta interna','Escolha a porta de 1 a 65535.',initialvalue=8081,minvalue=1,maxvalue=65535,parent=dlg)
            if port is None: return
            replica=choose_backup_folder(dlg,pcm_install.od.local_database_default())
            if not replica: return
            job(lambda:pcm_install.ensure(ROOT,db=f,mode=mode,ip=addr or None,port=port,replica=replica),True)
        def export_project():
            import project_migration as migration
            f=filedialog.asksaveasfilename(parent=dlg,title='Exportar pacote de migração',defaultextension='.zip',initialfile='PCM-projeto-migracao.zip',filetypes=[('Pacote PCM','*.zip')])
            if f: job(lambda:migration.export(ROOT,f))
        def recover_config():
            f=filedialog.askopenfilename(parent=dlg,title='Escolha a configuração histórica',initialdir=str(install_life.local_root()),filetypes=[('Configuração JSON','*.json')])
            if not f: return
            replica=choose_backup_folder(dlg,pcm_install.od.local_database_default())
            if replica: job(lambda:install_life.recover(ROOT,f,confirmed=True,replica=replica),True)
        def network():
            addr=simpledialog.askstring('Rede','IPv4 local (vazio = detectar):',parent=dlg)
            if addr is None: return
            job(lambda:pcm_install.ensure(ROOT,ip=addr or None,change=True),True)
        def tls_policy():
            c=pcm_install.read_config(pcm_install.config_path(),pcm_install.config_path().parent)
            if not lifecycle.managed_pair(c): raise ValueError('Certificado externo: gerenciado pela TI.')
            current=lifecycle.policy(c)
            days=simpledialog.askinteger('TLS','Validade em dias (2–365)',initialvalue=current['tls_days'],minvalue=2,maxvalue=365,parent=dlg)
            if days is None: return
            advance=simpledialog.askinteger('TLS','Renovar quantos dias antes?',initialvalue=min(current['tls_renew_before'],days-1),minvalue=1,maxvalue=days-1,parent=dlg)
            if advance is None: return
            interval=simpledialog.askinteger('TLS','Intervalo de verificação (segundos)',initialvalue=int(current['tls_check_seconds']),minvalue=60,maxvalue=86400,parent=dlg)
            if interval is None: return
            def save():
                cfg=pcm_install.config_path()
                with exclusive(cfg.parent/'install.lock'):
                    fresh=pcm_install.read_config(cfg,cfg.parent)
                    if pcm_install.locked_db(fresh['db']) or not lifecycle.managed_pair(fresh): raise ValueError('Configuração mudou ou servidor ativo.')
                    fresh.update(tls_days=days,tls_renew_before=advance,tls_check_seconds=interval); lifecycle.policy(fresh); pcm_install.persist(fresh,cfg)
                return 'Política salva. Novo prazo será aplicado ao gerar o próximo certificado.'
            job(save)
        def install_action(fn):
            try:fn()
            except Exception as e:messagebox.showerror('PCM',str(e),parent=dlg)
        for name,fn in [('Iniciar instalação existente',lambda:(dlg.destroy(),start()) if pcm_install.config_path().exists() else messagebox.showinfo('Primeira instalação','Escolha o backup atual ou selecione explicitamente o banco operacional.',parent=dlg)),('Reinstalar mantendo dados',lambda:reinstall()),('Trocar base / iniciar projeto a partir de backup',restore_project),('Selecionar banco operacional explicitamente',select_operational),('Escolher destino dos backups',lambda:(dlg.destroy(),backup_destination())),('Exportar projeto para outro computador',export_project),('Política TLS',tls_policy),('Recuperar configuração anterior',recover_config),('Renovar certificado agora',lambda:job(lambda:install_life.rotate(ROOT),True)),('Configurar rede',network),('Desinstalar configuração — manter dados',lambda:reinstall(True)),('Status / caminhos',lambda:messagebox.showinfo('Instalação',json.dumps(__import__('consolidation').instance_status(ROOT),ensure_ascii=False,indent=2),parent=dlg))]:
            ttk.Button(panel,text=name,command=lambda f=fn:install_action(f)).pack(fill='x',pady=3)

    import server_dashboard as dashboard
    def copy_address():
        address=runtime_config()['origin']; win.clipboard_clear(); win.clipboard_append(address)
        feedback.set('Endereço copiado: '+address)
    def restart():
        nonlocal restarting
        from backup_worker import SHUTDOWN_TIMEOUT_SECONDS
        if restarting or starting or open_pending: return
        if not is_running(): start(); return
        if not messagebox.askyesno('Reiniciar PCM','Encerrar com segurança, aguardar o backup e iniciar novamente? Os usuários serão desconectados.',parent=win): return
        restart_config=runtime_config();request_stop(restart_config); restarting=True; deadline=time.monotonic()+SHUTDOWN_TIMEOUT_SECONDS
        feedback.set('Aguardando encerramento seguro…')
        def wait():
            nonlocal restarting
            if not is_running():
                restarting=False; feedback.set('Servidor encerrado; iniciando novamente.'); action(start)(); return
            if time.monotonic()>=deadline:
                restarting=False; feedback.set('Tempo limite de encerramento. Consulte Diagnóstico e Logs; nenhuma interrupção forçada foi feita.'); return
            try:
                stop_state=json.loads((runtime(restart_config)/'state.json').read_text(encoding='utf-8'))
                job=stop_state.get('backup_job') or {}
                feedback.set(stop_state.get('status','Encerrando')+(' · cópia '+str(job.get('elapsed_seconds',0))+' s' if job.get('running') else ''))
            except (OSError,ValueError):pass
            win.after(500,wait)
        win.after(500,wait)
    probe_pending=False
    def probe():
        nonlocal probe_pending
        if probe_pending:return
        c=runtime_config(); feedback.set('Verificando aplicação e acesso corporativo…'); result=queue.Queue()
        probe_pending=True
        def worker():
            began=time.monotonic()
            try:
                ok,msg=health_status(c)
            except Exception as e:
                ok,msg=False,str(e)
            ms=round((time.monotonic()-began)*1000)
            evidence=runtime_health.probe_corporate_https(c['origin']) if c['mode'] in ('iis','direct') else {}
            https=runtime_health.corporate_status(c['mode'],evidence)
            result.put((ok,msg,ms,https))
        def poll():
            nonlocal probe_pending
            try: ok,msg,ms,https=result.get_nowait()
            except queue.Empty: win.after(100,poll); return
            probe_pending=False
            application='Aplicação Python disponível · '+str(ms)+' ms' if ok else 'Aplicação Python sem resposta confirmada'
            detail=application+(' · '+msg if msg else '')+'\n'+https['detail']+' '+https['action']
            feedback.set(detail)
            messagebox.showinfo('Teste de comunicação',detail,parent=win)
        threading.Thread(target=worker,daemon=True).start(); win.after(100,poll)
    def logs_panel():
        folder=runtime(runtime_config()); dlg=tk.Toplevel(win); dlg.title('PCM | Logs locais'); dlg.geometry('880x560'); dlg.transient(win)
        bar=ttk.Frame(dlg,padding=10); bar.pack(fill='x'); file=tk.StringVar(value='supervisor.log'); level=tk.StringVar(value='Todos'); query=tk.StringVar()
        ttk.Combobox(bar,textvariable=file,values=('supervisor.log','child.log','startup.log','backup-worker.log'),state='readonly',width=18).pack(side='left',padx=4)
        ttk.Combobox(bar,textvariable=level,values=('Todos','Erros','Alertas','Informações'),state='readonly',width=13).pack(side='left',padx=4)
        ttk.Entry(bar,textvariable=query).pack(side='left',fill='x',expand=True,padx=4)
        area=ttk.Frame(dlg,padding=10); area.pack(fill='both',expand=True)
        text=tk.Text(area,wrap='word',font=('Consolas',10),state='disabled'); scroll=ttk.Scrollbar(area,command=text.yview); text.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');text.pack(fill='both',expand=True)
        def load_log():
            try: value=dashboard.log_tail(folder/file.get(),query=query.get(),level=level.get()) or 'Nenhuma linha corresponde ao filtro.'
            except OSError as e: value=str(e)
            text.configure(state='normal');text.delete('1.0','end');text.insert('end',value);text.configure(state='disabled');text.see('end')
        ttk.Button(bar,text='Filtrar / atualizar',command=load_log).pack(side='right');load_log()
    def recovery_test():
        source=filedialog.askopenfilename(parent=win,title='Selecione um backup independente para ensaio',filetypes=[('Backup PCM','*.sqlite3 *.sqlite *.db *.zip'),('Todos os arquivos','*.*')])
        if not source:return
        if not messagebox.askyesno('Ensaio de recuperação','O PCM criará e descartará uma cópia temporária local. Não substituirá a base operacional nem iniciará outro servidor. Continuar?',parent=win):return
        progress=tk.Toplevel(win);progress.title('Ensaio de recuperação');progress.geometry('540x260')
        msg=tk.StringVar(value='Conferindo e migrando a cópia temporária…');ttk.Label(progress,textvariable=msg,wraplength=480,padding=20).pack(fill='both',expand=True)
        result=queue.Queue()
        def worker():
            try:
                from recovery_check import check
                result.put((True,check(source)))
            except Exception as error:result.put((False,str(error)))
        def poll():
            if not progress.winfo_exists():return
            try:ok,value=result.get_nowait()
            except queue.Empty:progress.after(250,poll);return
            if ok:
                warning=value['foreign_key_violations']
                msg.set(('Conferência estrutural com ressalvas' if warning else 'Ensaio estrutural concluído')+'\nEsquema '+str(value['source_schema'])+' → '+str(value['target_schema'])+'\nAtividades: '+str(value['counts']['activity'])+' · Apontamentos: '+str(value['counts']['actual'])+' · Baselines: '+str(value['counts']['baseline'])+'\nTabelas com conteúdo conferido: '+str(value['content_tables_verified'])+'\nViolações de referência: '+str(warning)+'\nOrigem preservada. Cópia descartada. Não substitui homologação funcional.')
            else:msg.set('Ensaio não concluído: '+value)
            ttk.Button(progress,text='Fechar',command=progress.destroy).pack(pady=8)
        threading.Thread(target=worker,daemon=True).start();progress.after(250,poll)
    quick=ttk.Frame(body);quick.pack(fill='x',pady=(0,8));quick_buttons={}
    for i,(name,fn) in enumerate([('Iniciar',start),('Abrir PCM',lambda:webbrowser.open(load_config()['origin'])),('Copiar URL',copy_address),('Reiniciar',restart),('Parar',stop)]):
        button=ttk.Button(quick,text=name,command=action(fn),style='Primary.TButton' if name=='Iniciar' else 'TButton');button.grid(row=0,column=i,sticky='ew',padx=3);quick.columnconfigure(i,weight=1);quick_buttons[name]=button
    db_display=tk.StringVar(value=dashboard.configured_database(CONFIG))
    runtime_context=tk.StringVar(value='Instalação aberta: '+str(ROOT)+'\nPainel: '+window_version())
    runtime_next=tk.StringVar(value='Confira a base configurada antes de iniciar.')
    feedback=tk.StringVar(value='Selecione uma opção para administrar o servidor.')
    # Show a compact preview; the unabridged strings are always available and copyable.
    path_preview=tk.StringVar(); feedback_preview=tk.StringVar()
    def compact_paths(*_):
        path_preview.set('  |  '.join(dashboard.compact_line(line,52) for line in db_display.get().splitlines()))
    def compact_feedback(*_):
        feedback_preview.set(dashboard.compact_line(' '.join(feedback.get().split()),100))
    db_display.trace_add('write',compact_paths); compact_paths()
    feedback.trace_add('write',compact_feedback); compact_feedback()
    def show_details():
        from recoverable_dialog import open_dialog
        dlg=open_dialog(win,'PCM | Detalhes e caminhos',860,570)
        if dlg is None:return
        footer=ttk.Frame(dlg,padding=10);footer.pack(side='bottom',fill='x')
        area=ttk.Frame(dlg,padding=10);area.pack(fill='both',expand=True)
        text=tk.Text(area,wrap='word',font=('Segoe UI',10),state='disabled',height=8)
        scroll=ttk.Scrollbar(area,command=text.yview);scroll.pack(side='right',fill='y');text.configure(yscrollcommand=scroll.set);text.pack(fill='both',expand=True)
        def content():
            return '\n\n'.join((runtime_context.get(),status.get(),detail.get(),db_display.get(),feedback.get(),'Atualizações e recuperação exigem confirmação. HTTP somente em rede privada autorizada; sem alterações automáticas de firewall.'))
        def load():
            text.configure(state='normal');text.delete('1.0','end');text.insert('1.0',content());text.configure(state='disabled')
        def copy():
            dlg.clipboard_clear();dlg.clipboard_append(content())
        ttk.Button(footer,text='Copiar todos os detalhes',command=copy).pack(side='left')
        ttk.Button(footer,text='Atualizar detalhes',command=load).pack(side='left',padx=6)
        ttk.Button(footer,text='Fechar',command=dlg.destroy).pack(side='right');load()
    # Sidebar is the navigation; only one task-oriented screen is visible.
    shell=ttk.Frame(body);shell.pack(fill='both',expand=True,pady=(3,0))
    sidebar=tk.Frame(shell,bg='#173e30',padx=7,pady=7);sidebar.pack(side='left',fill='y')
    pages=ttk.Frame(shell);pages.pack(side='left',fill='both',expand=True,padx=(10,0))
    nav={};screens={}
    def select_screen(name):
        for key,screen in screens.items():
            screen.pack_forget();nav[key].configure(bg='#28624c' if key==name else '#173e30',fg='white' if key==name else '#d3e8db')
        screens[name].pack(fill='both',expand=True)
    def screen(name,title,description):
        outer=ttk.Frame(pages);screens[name]=outer
        button=tk.Button(sidebar,text=name,command=lambda:select_screen(name),anchor='w',bg='#173e30',fg='#d3e8db',activebackground='#28624c',activeforeground='white',relief='flat',bd=0,padx=9,pady=6,font=('Segoe UI',10,'bold'),width=15)
        button.pack(fill='x',pady=1);nav[name]=button
        canvas=tk.Canvas(outer,bg='#eaf0ec',highlightthickness=0,height=180)
        scrollbar=ttk.Scrollbar(outer,orient='vertical',command=canvas.yview);scrollbar.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True);canvas.configure(yscrollcommand=scrollbar.set)
        frame=ttk.Frame(canvas,padding=(5,2,7,8));inner=canvas.create_window((0,0),window=frame,anchor='nw')
        frame.bind('<Configure>',lambda _e:canvas.configure(scrollregion=canvas.bbox('all')))
        wrap=[]
        def resize(e):
            canvas.itemconfigure(inner,width=e.width)
            for label in wrap:label.configure(wraplength=max(100,e.width-32))
        canvas.bind('<Configure>',resize)
        def bind_wheel(widget):
            def wheel(event):
                delta=event.delta if getattr(event,'delta',0) else (120 if event.num==4 else -120)
                canvas.yview_scroll(-max(1,abs(delta)//120) if delta>0 else max(1,abs(delta)//120),'units');return 'break'
            for seq in ('<MouseWheel>','<Button-4>','<Button-5>'):widget.bind(seq,wheel)
            for child in widget.winfo_children():bind_wheel(child)
        def text(parent,value,**kw):
            label=ttk.Label(parent,text=value,wraplength=480,justify='left',**kw);label.pack(anchor='w',fill='x');wrap.append(label);return label
        text(frame,title,font=('Segoe UI',16,'bold'));text(frame,description,foreground='#516b5e')
        def tile(name,desc,fn,primary=False):
            box=ttk.Frame(frame,padding=(6,6));box.pack(fill='x',pady=3)
            button=ttk.Button(box,text=name,command=action(fn),style='Primary.TButton' if primary else 'TButton');button.pack(fill='x')
            text(box,desc,foreground='#516b5e',font=('Segoe UI',9))
            def reveal(_event):
                top=box.winfo_y();bottom=top+button.winfo_y()+button.winfo_height()+6;height=max(1,frame.winfo_height());offset=canvas.canvasy(0)
                if top<offset:canvas.yview_moveto(top/height)
                elif bottom>offset+canvas.winfo_height():canvas.yview_moveto(max(0,bottom-canvas.winfo_height())/height)
            button.bind('<FocusIn>',reveal,add='+');bind_wheel(box)
        bind_wheel(frame);bind_wheel(canvas)
        return frame,tile
    # 12.6: quatro áreas, estado em primeiro lugar; cada ação aparece uma única vez.
    home,home_tile=screen('Visão geral','Visão geral','Estado do servidor, proteção dos dados e verificação antes de iniciar.')
    cards=ttk.Frame(home);cards.pack(fill='x',pady=(0,8)); values={}
    for i,(key,label) in enumerate([('application','APLICAÇÃO PYTHON'),('https','HTTPS CORPORATIVO'),
                                  ('local_backup','BACKUP LOCAL'),('backup','RÉPLICA DE BACKUP'),
                                  ('drill','ENSAIO DE RESTAURAÇÃO'),('mode','HOSPEDAGEM'),
                                  ('version','VERSÃO EM EXECUÇÃO'),('update','ATUALIZAÇÃO'),('uptime','TEMPO ONLINE')]):
        card=tk.Frame(cards,bg='white',highlightbackground='#cbd9d0',highlightthickness=1,padx=8,pady=6);card.grid(row=i//2,column=i%2,sticky='nsew',padx=3,pady=3);cards.columnconfigure(i%2,weight=1)
        values[key]=tk.StringVar(value='—');tk.Label(card,text=label,bg='white',fg='#54695e',font=('Segoe UI',9,'bold')).pack(anchor='w');tk.Label(card,textvariable=values[key],bg='white',fg='#164c37',font=('Segoe UI',12,'bold'),wraplength=260,justify='left').pack(anchor='w',pady=(3,0))
    values['heartbeat']=tk.StringVar(value='—')
    ttk.Label(home,textvariable=runtime_next,wraplength=540,font=('Segoe UI',10)).pack(fill='x',pady=(2,6))
    for var in (path_preview,feedback_preview):
        tk.Label(home,textvariable=var,bg='#eaf0ec',fg='#173e30',font=('Segoe UI',9),anchor='w',height=1).pack(fill='x',pady=(1,2))
    verify_slot=ttk.Frame(home);verify_slot.pack(fill='x')
    checks_box=ttk.LabelFrame(home,text='Resultado da verificação',padding=8);checks_box.pack(fill='x',pady=(2,4))
    checks_title=tk.StringVar(value='Clique em Verificar para conferir banco, contas, cópias, porta e certificado.')
    ttk.Label(checks_box,textvariable=checks_title,font=('Segoe UI',10,'bold')).pack(anchor='w')
    checks_text=tk.Text(checks_box,height=7,wrap='word',font=('Segoe UI',9),relief='flat',background='#f6f8f7',state='disabled')
    checks_text.tag_configure('ok',foreground='#067647');checks_text.tag_configure('warn',foreground='#b54708');checks_text.tag_configure('fail',foreground='#b42318')
    checks_text.tag_configure('fix',foreground='#516b5e')
    checks_text.pack(fill='x',pady=(4,4))
    def paint_checks(items):
        checks_title.set(__import__('preflight').summary(items))
        checks_text.configure(state='normal');checks_text.delete('1.0','end')
        for check in items:
            mark={'ok':'✓','warn':'!','fail':'✗'}[check['state']]
            checks_text.insert('end',f"{mark} {check['label']}",check['state'])
            if check['detail']: checks_text.insert('end',' — '+check['detail'])
            if check['fix'] and check['state']!='ok': checks_text.insert('end','\n    → '+check['fix'],'fix')
            checks_text.insert('end','\n')
        checks_text.configure(state='disabled',height=min(14,max(5,len(items)+sum(1 for c in items if c['fix'] and c['state']!='ok'))))
    def verify():
        import preflight
        def worker():
            try: result=preflight.run(CONFIG,running=is_running())
            except Exception as error: result=[preflight.item('fail','Verificação',str(error),'Consulte os logs.')]
            win.after(0,lambda:paint_checks(result))
        checks_title.set('Verificando…');threading.Thread(target=worker,daemon=True).start()
    home_tile('Verificar antes de iniciar','Confere banco, administradores, cópias, ensaio de restauração, IP, porta e certificado. Roda também ao clicar em Iniciar.',verify)
    home.winfo_children()[-1].pack_configure(before=checks_box)
    home_tile('Testar comunicação','Confira separadamente a aplicação Python e o endereço HTTPS corporativo.',probe)
    home_tile('Conferir instalação em execução','Versão, pasta, banco ativo, endereço, porta, cópia e recuperação da base atual.',show_details)
    _,tile=screen('Acesso e rede','Acesso e rede','Contas de administrador, endereço, HTTPS e dispositivos. Alterações de hospedagem exigem servidor parado.')
    tile('Contas de administrador','Crie o primeiro administrador, redefina uma senha perdida e gere códigos de recuperação.',lambda:__import__('admin_accounts_dialog').show(win,CONFIG),True)
    tile('Trocar rede / IP e porta','Detecte a interface disponível, salve perfis locais e valide a porta.',network_profiles)
    tile('Escolher hospedagem','HTTP privado, HTTPS direto ou IIS. O modo não é alterado automaticamente.',hosting)
    tile('Certificados HTTPS','Confira validade, identidade e confiança; importe certificado autorizado pela TI.',lambda:__import__('certificate_center').show(win,CONFIG,can_edit=lambda:not(starting or open_pending or restarting or is_running())))
    tile('Conectar celulares e TVs','PCM Connect: endereço, QR Code e verificação de acesso. As TVs são pareadas na Central de Administração.',lambda:__import__('mobile_diagnostics').show(win,CONFIG))
    tile('Diagnóstico de rede','Confira IP, porta, certificado e orientações para acesso externo.',lambda:__import__('network_diagnostics').show(win,ROOT,CONFIG))
    _,tile=screen('Dados e backups','Dados e backups','Confira a proteção atual, faça uma nova cópia ou teste a recuperação antes de trocar o banco.')
    tile('Gerenciar banco e instalação','Primeiro acesso, troca de base, restauração ou transferência. Preserve o original.',installation_manager,True)
    tile('Conferir última cópia','Resultado e caminho da última réplica. Use Testar recuperação para verificar se ela pode ser restaurada.',replica_status)
    tile('Fazer backup agora','Gere uma cópia de segurança verificada.',make_backup)
    tile('Testar recuperação','Valide e migre uma cópia temporária, sem substituir a produção.',recovery_test)
    tile('Restaurar em arquivo separado','Crie uma cópia SQLite sem substituir o banco operacional.',recover)
    tile('Escolher destino dos backups','Troque a pasta principal com o servidor parado; as cópias antigas permanecem.',backup_destination)
    tile('Frequência e retenção','Intervalo, horário diário, retenção e destino secundário.',configure)
    tile('Espaço de armazenamento','Espaço livre e quantidade máxima de cópias.',backup_storage)
    _,tile=screen('Manutenção','Manutenção','Versões, inicialização com o Windows, logs e ferramentas técnicas.')
    tile('Atualizar por ZIP','Use um pacote assinado com o mesmo esquema do banco. Confira o resultado da validação antes de instalar.',stage,True)
    tile('Gerenciar versões / migrar','Use o pacote novo extraído para migrar uma cópia do banco. O banco anterior será preservado.',lambda:subprocess.Popen([sys.executable,str(ROOT/'corporate_server.py'),'gui','--gerenciador-versoes'],cwd=ROOT,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0))
    tile('Inicialização com Windows','Conta, partida após login ou ao ligar; consulte e teste a tarefa.',startup_settings)
    tile('Visualizar logs','Filtre mensagens de erro e alertas do supervisor.',logs_panel)
    tile('Detalhes e caminhos','Copie os caminhos completos, versão e mensagens técnicas para a TI.',show_details)
    tile('Histórico de configurações','Consulte os arquivos de configuração anteriores.',config_history)
    tile('Abrir pasta de logs','Acesse os arquivos técnicos diretamente.',open_logs)
    tile('Homologação independente','Abra o iniciador de testes em ambiente separado.',homolog)
    tile('Manual de utilização','Abra o guia do projeto.',lambda:os.startfile(str(ROOT/'MANUAL_GERAL_PCM.html')) if os.name=='nt' else webbrowser.open((ROOT/'MANUAL_GERAL_PCM.html').as_uri()))
    select_screen('Visão geral')
    win.after(600,verify)
    ttk.Label(body,textvariable=feedback_preview,foreground='#516b5e',font=('Segoe UI',9)).pack(fill='x',pady=(3,0))
    # Policy text is retained in the details window rather than consuming tab space.
    # Avoid repeated integrity checks in the UI polling loop.
    def refresh():
        nonlocal open_pending
        busy=starting or open_pending or restarting
        db_display.set(dashboard.configured_database(CONFIG))
        running=is_running()
        for name,button in quick_buttons.items():
            disabled=busy or (name=='Iniciar' and running) or (name in ('Parar','Reiniciar','Abrir PCM') and not running)
            button.configure(state='disabled' if disabled else 'normal')
        if starting or restarting:
            win.after(3000,refresh); return
        if open_pending and launch_proc is not None and launch_proc.poll() is not None:
            open_pending=False; status.set('Configuração pendente'); detail.set('Processo Python encerrou durante a partida (código '+str(launch_proc.returncode)+'). Consulte Logs e Diagnóstico.'); win.after(3000,refresh); return
        if open_pending and time.time()-launched_at>120:
            open_pending=False
        if status.get()=='Configuração pendente' and not is_running():
            win.after(3000,refresh); return
        try:
            raw=json.loads(CONFIG.read_text(encoding='utf-8-sig')); active_db=corporate_setup.resolve_path(raw['db'],CONFIG.parent);p=active_db.parent/'corporate'/'state.json'; st=json.loads(p.read_text()); fresh=time.time()-st['heartbeat']<90
            database_id=dashboard.database_identity(active_db)
            same_generation=st.get('database_id')==database_id
            if running and not same_generation:fresh=False
            if open_pending and st['started']<launched_at-1:
                win.after(3000,refresh); return
            status.set(st['status'] if fresh and running else 'Sem sinal recente' if running else 'Parado');
            values['mode'].set({'direct':'Direct HTTPS','iis':'IIS','http':'Direct HTTP'}.get(raw.get('mode'),'—'))
            values['uptime'].set(dashboard.elapsed(time.time()-st['started']) if running and fresh else '—')
            values['heartbeat'].set(str(max(0,int(time.time()-st['heartbeat'])))+' s desde sinal' if running and fresh else 'Sem sinal')
            values['backup'].set('Sem réplica confirmada')
            b={}
            info=(st['origin'] if running else raw.get('origin','—'))+'  •  Reinícios: '+str(st['restarts'])+'\nPainel: '+window_version()+' | Supervisor: '+str(st.get('version','não identificado'))+'\nBase ativa: '+str(active_db)+'\nGeração: '+database_id+'\nCódigo em execução: '+str(st.get('code_root','—'))+'\n'+st.get('detail','')
            if raw.get('replica'):
                try:
                    b=json.loads((p.parent/'onedrive_backup.json').read_text(encoding='utf-8'));
                    if not b.get('file') or not Path(b['file']).resolve().is_relative_to(Path(raw['replica']).resolve()): raise ValueError('Destino alterado')
                    values['backup'].set(dashboard.backup_caption(b,raw['replica'],database_id));
                    if backup_engine.status_matches(b,database_id):
                        info+='\nRéplica: '+('cópia gravada ' if b.get('ok') else 'falha na última tentativa; última cópia ')+b.get('last_success','—')+' (UTC)\nSnapshot local: '+b.get('local_copy','—')
                    else:info+='\nRéplica: sem confirmação para a geração atual.'
                except (OSError,ValueError): info+='\nRéplica: aguardando primeira cópia.'
            drill_info=None
            try: drill_info=json.loads((p.parent/'restore_drill.json').read_text(encoding='utf-8'))
            except (OSError,ValueError): pass
            values['drill'].set(dashboard.drill_caption(drill_info,database_id))
            if backup_engine.status_matches(drill_info,database_id):info+='\nEnsaio: '+drill_info.get('detail','')+'\nCópia ensaiada: '+drill_info.get('file','—')
            if st.get('backup_job',{}).get('running') and fresh:
                job=st['backup_job'];values['backup'].set('Copiando · '+str(job['elapsed_seconds'])+' s')
            if st.get('certificate'): info+='\nTLS: '+lifecycle.describe(st['certificate'])
            summary=dashboard.runtime_summary({**raw,'db':str(active_db)},st,root=ROOT,version=window_version(),
                                              running=running,database_id=database_id,backup=b,drill=drill_info,
                                              update=dashboard.update_summary(ROOT))
            runtime_context.set(dashboard.runtime_text(summary));runtime_next.set(summary['next_action'])
            for key in ('application','https','local_backup'):
                values[key].set(dashboard.health_caption(summary[key]))
            values['version'].set(summary['running_version'] or 'Não confirmada')
            values['update'].set(summary['update'])
            detail.set(info)
            if open_pending and fresh and st['started']>=launched_at-1 and st['status']=='Online':
                open_pending=False; webbrowser.open(st['origin'])
            elif open_pending and time.time()-launched_at>120: open_pending=False
        except Exception:
            if not open_pending and status.get()!='Configuração pendente':
                status.set('Parado / não configurado'); [v.set('—') for v in values.values()]; detail.set('Em Dados e backups, escolha Gerenciar banco e instalação. Em Acesso e rede, revise IP e porta.')
                summary=dashboard.read_runtime_summary(CONFIG,ROOT,window_version(),running)
                runtime_context.set(dashboard.runtime_text(summary));runtime_next.set(summary['next_action'])
                for key in ('application','https','local_backup'):
                    values[key].set(dashboard.health_caption(summary[key]))
                values['update'].set(summary['update'])
        win.after(3000,refresh)
    refresh()
    import installation_lifecycle as install_life
    import update_center
    if update_center.pending().exists():
        status.set('Atualização pendente'); win.after(400,action(stage))
    elif manager or install_life.marker().exists(): win.after(400,action(installation_manager))
    elif not pcm_install.config_path().exists():
        win.after(400,action(installation_manager))
    elif suppress_auto: pass
    elif bootstrap: win.after(400,action(start))
    elif not is_running():
        try: auto=json.loads(CONFIG.read_text(encoding='utf-8-sig')).get('auto_start',True) is True
        except (OSError,ValueError): auto=False
        if auto: win.after(400,action(start))
    win.protocol("WM_DELETE_WINDOW",lambda: messagebox.showwarning("PCM","Aguarde a operação em andamento.") if starting or restarting or (manual_backup and manual_backup.running) else win.destroy())
    win.mainloop()

def main():
    import update_center
    args=sys.argv[1:]
    if (not args or args[0]=='gui') and '--diagnostico-painel' not in args:
        import version_manager as versions
        try:
            pending=update_center.read(update_center.pending()) if update_center.pending().exists() else None
            # The old automatic update dialog owns same-schema transactions.
            if not pending or pending.get('kind')==versions.KIND:
                info=versions.inspect(ROOT)
                if info['needs_choice'] or pending or '--gerenciador-versoes' in args:
                    if versions.show(ROOT,info): return gui(suppress_auto=True)
                    return
        except Exception as exc:
            import tkinter as tk
            from tkinter import messagebox
            win=tk.Tk(); win.withdraw(); messagebox.showerror('PCM | Gerenciador de versões',str(exc),parent=win); win.destroy(); return
    if "--diagnostico-painel" not in args and update_center.dispatch(ROOT,"corporate_server.py",args): return
    p=argparse.ArgumentParser(); p.add_argument('action',nargs='?',default='gui',choices=['gui','serve','auto','stop','backup','diagnose','stage','restore']); p.add_argument('--archive'); p.add_argument('--sha256'); p.add_argument('--destination'); p.add_argument('--source'); p.add_argument('--migrar-banco-confirmado',action='store_true',help='Somente após encerrar todas as instâncias e confirmar origem única autorizada.'); p.add_argument('--rede-local-autorizada',action='store_true',help='Preparação direta de rede privada; encerre todas as instâncias antes do primeiro uso.'); p.add_argument('--ip'); p.add_argument('--diagnostico-painel',action='store_true'); p.add_argument('--gerenciador-instalacao',action='store_true'); a=p.parse_args()
    if a.action=='gui':
        if a.diagnostico_painel:
            import tkinter as tk
            import network_diagnostics as nd
            win=tk.Tk()
            # Independent diagnostic remains available even when the active version is older.
            try: target=update_center.active(ROOT)
            except (ValueError,OSError,KeyError): target=ROOT
            nd.show(win,target,CONFIG,standalone=True)
            win.after_idle(lambda:present_window(win)); win.mainloop(); return
        return gui(a.rede_local_autorizada,a.ip,a.gerenciador_instalacao)
    if a.action=='restore': print(restore_copy(a.source,a.destination)); return
    if a.action=='stop': request_stop(runtime_config()); return
    if a.action=='auto':
        pcm_install.ensure(ROOT,ip=a.ip)
    c=load_config()
    if a.action in ('serve','auto'): supervisor(c,CONFIG)
    elif a.action=='backup': print(onedrive_backup(c,kind='manual') if c.get('onedrive_enabled') else backup(c))
    elif a.action=='diagnose': print('Banco íntegro; esquema',storage.SCHEMA_VERSION,'SQLite',sqlite3.sqlite_version,'modo',c['mode'])
    elif a.action=='stage': print(stage_update(c,a.archive,a.sha256,a.destination))
if __name__=='__main__': main()
