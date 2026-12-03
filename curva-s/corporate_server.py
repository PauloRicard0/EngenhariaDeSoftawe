"""Local corporate supervisor for PCM. No firewall changes or privilege elevation."""
import argparse, contextlib, datetime as dt, errno, hashlib, ipaddress, json, logging, os, re, shutil, socket, sqlite3, ssl, stat, subprocess, sys, threading, time, uuid, zipfile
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

def supervisor_state(c):
    """Read the control state only when it identifies the configured database."""
    if c.get('approved_by_it') is not True:
        return {}
    db=Path(c['db'])
    st=runtime_health.read_status(db.parent/'corporate'/'state.json')
    token=st.get('token')
    if (not isinstance(st.get('status'),str) or st['status']=='Parado'
            or not isinstance(token,str) or not re.fullmatch(r'[0-9a-f]{32}',token)):
        return {}
    try:
        from server_dashboard import database_identity
        if Path(st['database']).resolve()!=db.resolve():
            return {}
        identity=database_identity(db,interactive=True).lower()
        if not re.fullmatch(r'[0-9a-f]{32}',identity) or st.get('database_id')!=identity:
            return {}
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error):
        return {}
    return st

def active_config_path(primary, scheduled=None):
    """Keep the configured instance first; discover only a confirmed PCM task."""
    if os.environ.get('PCM_DATA_HOME') or primary==scheduled:
        scheduled=None
    starting=None
    for path in (primary,scheduled):
        if path is None:
            continue
        try:
            c=runtime_config(path)
            if c.get('approved_by_it') is not True or not supervisor_lock_held(c['db']):
                continue
            if (path==primary and scheduled is None) or supervisor_state(c):
                return path
            if path==primary:
                starting=path
        except (OSError,ValueError,TypeError,KeyError):
            continue
    return starting

def control_config_path():
    primary=pcm_install.config_path()
    if os.environ.get('PCM_DATA_HOME'):
        return primary
    try:
        c=runtime_config(primary)
        if supervisor_state(c) and supervisor_lock_held(c['db']):
            return primary
    except (OSError,ValueError,TypeError,KeyError):
        pass
    from windows_startup import registered_config
    return active_config_path(primary,registered_config()) or primary

def atomic_json(path,obj):
    temp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    try:
        temp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
        for attempt in range(4):
            try:
                os.replace(temp,path)
                break
            except OSError as error:
                if getattr(error,'winerror',None) not in (5,32,33) or attempt==3:
                    raise
                time.sleep(.04*(attempt+1))
    finally: temp.unlink(missing_ok=True)

class LockContended(OSError):
    """The OS refused the non-blocking lock on an already opened file."""


def supervisor_lock_held(db):
    lock=Path(db).parent/'corporate'/'server.lock'
    if not lock.is_file():
        return False
    try:
        with exclusive(lock):
            return False
    except LockContended:
        return True


@contextlib.contextmanager
def exclusive(path):
    f=open(path,'a+b'); f.seek(0,2)
    if not f.tell(): f.write(b'0'); f.flush()
    f.seek(0); locked=False
    try:
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as error:
            busy=(errno.EACCES,errno.EAGAIN) if os.name=='nt' else (errno.EAGAIN,errno.EWOULDBLOCK)
            if error.errno in busy or getattr(error,'winerror',None)==33:
                raise LockContended(*error.args) from error
            raise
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
            atomic_json(state,dict(token=token,status=status,detail=detail,pid=os.getpid(),child_pid=child.pid if child else None,started=started,heartbeat=time.time(),restarts=restart_count,origin=c['origin'],code_root=str(ROOT),database=c['db'],database_id=database_id,schema=storage.SCHEMA_VERSION,version=running_version,certificate=certificate,backup_job=copier.state(),backup_result=backup_result,corporate_https=https))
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
    st=supervisor_state(c)
    if not st or not supervisor_lock_held(c['db']):
        raise ValueError('Supervisor PCM não confirmado para o banco configurado. Confira a instalação e os logs da inicialização.')
    path=Path(c['db']).parent/'corporate'/'stop.json'
    # Repeat clicks keep the request for this supervisor generation. A new
    # supervisor ignores a previous generation's token.
    if runtime_health.read_status(path).get('token')!=st['token']:
        atomic_json(path,{'token':st['token']})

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
    for name,background,foreground in (('Good','#e5f3e9','#206644'),('Warning','#fff0d8','#784811'),('Bad','#fae8e4','#942c23'),('Neutral','#e8effb','#234d81')):
        style.configure('Status'+name+'.TLabel',background=background,foreground=foreground,padding=(7,4),font=('Segoe UI',9,'bold'))
    style.configure('Panel.TFrame',background='white');style.configure('Card.TFrame',background='white',borderwidth=1,relief='solid');style.configure('Panel.TLabel',background='white')
    top=tk.Frame(win,bg='#164c37',padx=18,pady=9); top.pack(fill='x'); tk.Label(top,text='PCM MAITY  /  CENTRAL DO SERVIDOR',bg='#164c37',fg='white',font=('Segoe UI',17,'bold')).pack(anchor='w'); tk.Label(top,text='Controle local da instalação • '+window_version(),bg='#164c37',fg='#b8dac8',font=('Segoe UI',10)).pack(anchor='w')
    body=ttk.Frame(win,padding=12); body.pack(fill='both',expand=True)
    status=tk.StringVar(value='Carregando'); detail=tk.StringVar(); detail_summary=tk.StringVar()
    status_row=ttk.Frame(body); status_row.pack(fill='x')
    online_time=tk.StringVar(value='Tempo online: —')
    ttk.Label(status_row,textvariable=online_time,font=('Segoe UI',10,'bold')).pack(side='right')
    ttk.Label(status_row,textvariable=status,font=('Segoe UI',20,'bold')).pack(side='left',fill='x',expand=True)
    # Stable height: long paths and TLS messages cannot push management tabs off screen.
    summary=tk.Label(body,textvariable=detail_summary,bg='#eaf0ec',fg='#173e30',font=('Segoe UI',10),anchor='nw',justify='left',height=2)
    summary.pack(fill='x',pady=(3,6))
    detail.trace_add('write',lambda *_:detail_summary.set('\n'.join(detail.get().splitlines()[:2])))
    body.bind('<Configure>',lambda event:summary.configure(wraplength=max(100,event.width-26)),add='+')
    def action(fn, *, allow_external=False):
        def run():
            try:
                from recoverable_dialog import active, present
                dialog=active(win)
                if dialog is not None: present(dialog); return
                import update_center
                if restarting: raise ValueError('Aguarde o encerramento e a reinicialização do servidor.')
                if scheduled_lookup_pending:
                    raise ValueError('Aguarde a consulta ao Agendador do Windows.')
                external=operation_config_path()!=CONFIG
                if external and not allow_external:
                    raise ValueError('Abra o PCM Server na conta que configurou a tarefa para alterar esta instalação.')
                if not external and update_center.pending().exists() and fn not in (stage,stop,open_logs): raise ValueError('Atualização pendente. Abra Central de atualizações e recupere a versão anterior.')
                fn()
            except Exception as e: messagebox.showerror('PCM',str(e))
        return run
    # Configuration and integrity checks run off the Tk thread. No stdin prompts.
    import queue
    start_queue=queue.Queue(); starting=False; open_pending=False; launched_at=0; launch_proc=None; restarting=False
    scheduled_config=None
    selected_scheduled=None
    scheduled_lookup_pending=os.name=='nt' and not os.environ.get('PCM_DATA_HOME') and not active_config_path(CONFIG)
    verification_busy=False
    verification=None
    communication=None
    def config_revision(path):
        try: digest=hashlib.sha256(path.read_bytes()).digest()
        except OSError: digest=None
        return path.resolve(),digest
    def verify_in_background(cfg, *, running, for_start=False, callback=None):
        nonlocal verification_busy
        if verification_busy: return False
        import preflight
        verification_busy=True
        result=queue.Queue()
        checks_title.set('Verificando instalação e conectividade…' if not for_start else 'Verificando condições de partida…')
        checked_label.set('Verificando instalação…')
        progress.pack(fill='x',pady=(3,6),before=checks_table);progress.start(45)
        verify_button.state(['disabled']); home_verify.state(['disabled'])
        quick_buttons['Iniciar'].state(['disabled'])
        def worker():
            revision=config_revision(cfg)
            observed=None
            try:
                items=preflight.run(cfg,running=running)
            except Exception:
                items=[preflight.item('fail','Verificação da instalação','A verificação não foi concluída.','Consulte os logs locais e teste novamente.')]
            if not for_start and running:
                try:observed=check_communication(cfg)
                except Exception:logging.exception('Teste local de conectividade não concluído')
            result.put((revision,items,observed))
        def poll():
            nonlocal verification_busy, verification, communication
            try: revision,items,observed=result.get_nowait()
            except queue.Empty: win.after(100,poll);return
            verification_busy=False
            progress.stop();progress.pack_forget()
            verify_button.state(['!disabled']); home_verify.state(['!disabled'])
            if revision!=config_revision(cfg) or (not for_start and (
                    is_running()!=running or revision[0]!=operation_config_path().resolve())):
                checks_title.set('A instalação mudou durante o teste. Verifique novamente.')
                checked_label.set(checks_title.get())
                if callback: callback(None,revision)
                return
            verification=(revision,runtime_health.utc_stamp(),items)
            if observed is not None: communication=(revision,observed)
            if last_summary:paint_status(last_summary)
            if callback: callback(items,revision)
            if not (starting or open_pending or restarting or is_running()): quick_buttons['Iniciar'].state(['!disabled'])
        threading.Thread(target=worker,daemon=True).start()
        win.after(100,poll)
        return True
    def start():
        nonlocal starting
        if starting or open_pending or restarting or verification_busy or scheduled_lookup_pending or is_running(): return
        cfg=pcm_install.config_path()
        if not cfg.exists():
            installation_manager(); return
        import preflight
        starting=True;status.set('Verificando partida…');detail.set('Conferindo banco, conta administrativa, cópias, porta e certificado.')
        def verified(checks,revision):
            nonlocal starting
            keep_busy=False
            try:
                if is_running(): return
                if checks is None: raise ValueError('A configuração mudou durante a verificação. Confira a instalação e clique em Iniciar novamente.')
                if __import__('update_center').pending().exists(): raise ValueError('Abra a Central de atualizações para resolver a atualização pendente.')
                blockers=preflight.blocking(checks)
                if blockers:
                    select_screen('Manutenção')
                    messagebox.showwarning('PCM | Verificação antes de iniciar','Resolva os bloqueios para iniciar o servidor:\n\n'+'\n'.join('• '+c['label']+('\n  '+c['fix'] if c['fix'] else '') for c in blockers),parent=win)
                    return
                selected=pcm_install.read_config(cfg,cfg.parent)
                import network_portability as net
                if net.needs_attention(selected):
                    network=net.ask(win,selected)
                    if network is None: return
                    if revision!=config_revision(cfg): raise ValueError('A configuração mudou. Confira a instalação antes de iniciar.')
                    net.apply_current(network,selected)
                    verify_in_background(cfg,running=False,for_start=True,callback=verified)
                    keep_busy=True
                    return
                choice=messagebox.askyesnocancel('Confirmar banco operacional',dashboard.start_confirmation_text(selected),parent=win,default='cancel')
                if choice is False:
                    starting=False;installation_manager();return
                if choice is not True:return
                status.set('Preparando servidor…');detail.set('Validando os requisitos e preparando a aplicação.')
                def worker():
                    try:
                        current=pcm_install.read_config(cfg,cfg.parent)
                        if config_revision(cfg)!=revision or current!=selected: raise ValueError('Configuração mudou. Confirme novamente antes de iniciar.')
                        corporate_setup.validate_replica_destination(current.get('replica'),current['db'])
                        pcm_install.ensure(ROOT,ip=current['bind'] if current['mode']!='iis' else None,output=print)
                        load_config()
                        start_queue.put((True,''))
                    except Exception as e: start_queue.put((False,str(e)))
                threading.Thread(target=worker,daemon=True).start()
                win.after(100,finish_start)
                keep_busy=True
            except Exception as error:
                messagebox.showerror('PCM | Partida',str(error),parent=win)
            finally:
                if not keep_busy:
                    starting=False;status.set('Servidor em execução' if is_running() else 'Parado')
                    detail.set('Confira o resultado em Diagnóstico e atualização.')
        verify_in_background(cfg,running=False,for_start=True,callback=verified)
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
        cfg=operation_config_path()
        c=runtime_config(cfg)
        if messagebox.askyesno('Encerrar','Encerrar o servidor deste banco? Os usuários serão desconectados.\n\n'+c['db'],parent=win):
            request_stop(c)
            feedback.set('Encerramento solicitado. Aguarde a confirmação e a cópia final.')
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
        ttk.Label(frame,text='Use um ZIP assinado para atualizar com o mesmo esquema do banco. Para migrar o esquema, consulte os requisitos em Diagnóstico e atualização.',wraplength=640).pack(anchor='w',pady=8)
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
        c=runtime_config(operation_config_path())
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
        c=runtime_config(operation_config_path()); p=runtime(c); os.startfile(str(p)) if os.name=='nt' else None
    def operation_config_path():
        nonlocal selected_scheduled
        path=active_config_path(CONFIG,scheduled_config)
        if path is not None and path!=CONFIG:
            selected_scheduled=path
        return path or selected_scheduled or CONFIG
    def is_running():
        return active_config_path(CONFIG,scheduled_config) is not None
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
    def operating_address():
        cfg=operation_config_path()
        return pcm_install.read_config(cfg,cfg.parent)['origin']
    def copy_address():
        address=operating_address(); win.clipboard_clear(); win.clipboard_append(address)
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
    def check_communication(cfg):
        try: c=pcm_install.read_config(cfg,cfg.parent)
        except (OSError,ValueError,TypeError,KeyError): return None
        state_path=Path(c['db']).parent/'corporate'/'state.json'
        started=runtime_health.read_status(state_path).get('started')
        began=time.monotonic()
        ok,msg=health_status(c)
        backend=dict(state='available' if ok else 'unavailable',checked_at=runtime_health.utc_stamp(),
                     detail=('Resposta local · '+str(round((time.monotonic()-began)*1000))+' ms' if ok else 'Sem resposta local confirmada.'),
                     technical=msg)
        evidence=runtime_health.probe_corporate_https(c['origin']) if c['mode'] in ('iis','direct') else {}
        if started!=runtime_health.read_status(state_path).get('started'):return None
        https=runtime_health.corporate_status(c['mode'],evidence)
        return dict(started_at=started,application=backend,web=dashboard.web_status(c['mode'],https,backend))
    def logs_panel():
        folder=runtime(runtime_config(operation_config_path())); dlg=tk.Toplevel(win); dlg.title('PCM | Logs locais'); dlg.geometry('880x560'); dlg.transient(win)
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
    for name,fn in (('Iniciar',start),('Abrir PCM',lambda:webbrowser.open(operating_address()))):
        button=ttk.Button(quick,text=name,command=action(fn,allow_external=name=='Abrir PCM'),style='Primary.TButton' if name=='Iniciar' else 'TButton')
        button.pack(side='left',padx=(0,6));quick_buttons[name]=button
    more=ttk.Menubutton(quick,text='Mais ações');more.pack(side='left')
    more_menu=tk.Menu(more,tearoff=False);more.configure(menu=more_menu)
    for name,fn in (('Copiar URL',copy_address),('Reiniciar',restart),('Parar',stop)):
        more_menu.add_command(label=name,command=action(fn,allow_external=name!='Reiniciar'))
    db_display=tk.StringVar(value=dashboard.configured_database(CONFIG))
    runtime_context=tk.StringVar(value='Instalação aberta: '+str(ROOT)+'\nPainel: '+window_version())
    feedback=tk.StringVar(value='Selecione uma opção para administrar o servidor.')
    feedback_preview=tk.StringVar()
    def compact_feedback(*_):
        feedback_preview.set(dashboard.compact_line(' '.join(feedback.get().split()),100))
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
    nav={};screens={};screen_bindings={}
    def select_screen(name):
        for key,screen in screens.items():
            screen.pack_forget();nav[key].configure(bg='#28624c' if key==name else '#173e30',fg='white' if key==name else '#d3e8db')
        screens[name].pack(fill='both',expand=True)
        screen_bindings[name]()
    def screen(name,title,description):
        outer=ttk.Frame(pages);screens[name]=outer
        button=tk.Button(sidebar,text=name,command=lambda:select_screen(name),anchor='w',bg='#173e30',fg='#d3e8db',activebackground='#28624c',activeforeground='white',relief='flat',bd=0,padx=9,pady=6,font=('Segoe UI',10,'bold'),width=15)
        button.pack(fill='x',pady=1);nav[name]=button
        canvas=tk.Canvas(outer,bg='#eaf0ec',highlightthickness=0,width=1,height=180)
        scrollbar=ttk.Scrollbar(outer,orient='vertical',command=canvas.yview);scrollbar.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True);canvas.configure(yscrollcommand=scrollbar.set)
        frame=ttk.Frame(canvas,padding=(5,2,7,8));inner=canvas.create_window((0,0),window=frame,anchor='nw',width=1)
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
            for seq in ('<MouseWheel>','<Button-4>','<Button-5>'):
                if not widget.bind(seq):widget.bind(seq,wheel)
            if isinstance(widget,(ttk.Button,ttk.Menubutton)) and not widget.bind('<FocusIn>'):
                def reveal(_event):
                    top=widget.winfo_rooty()-frame.winfo_rooty();bottom=top+widget.winfo_height()+6
                    height=max(1,frame.winfo_height());offset=canvas.canvasy(0)
                    if top<offset:canvas.yview_moveto(top/height)
                    elif bottom>offset+canvas.winfo_height():canvas.yview_moveto(max(0,bottom-canvas.winfo_height())/height)
                widget.bind('<FocusIn>',reveal)
            for child in widget.winfo_children():bind_wheel(child)
        def text(parent,value,**kw):
            label=ttk.Label(parent,text=value,wraplength=480,justify='left',**kw);label.pack(anchor='w',fill='x');wrap.append(label);return label
        if title: text(frame,title,font=('Segoe UI',16,'bold'))
        if description: text(frame,description,foreground='#516b5e')
        def tile(name,desc,fn,primary=False,*,allow_external=False):
            box=ttk.Frame(frame,padding=(6,6));box.pack(fill='x',pady=3)
            button=ttk.Button(box,text=name,command=action(fn,allow_external=allow_external),style='Primary.TButton' if primary else 'TButton');button.pack(fill='x')
            text(box,desc,foreground='#516b5e',font=('Segoe UI',9))
        screen_bindings[name]=lambda:bind_wheel(outer)
        return frame,tile
    home,_=screen('Visão geral','','')
    home_head=ttk.Frame(home);home_head.pack(fill='x',pady=(2,7))
    ttk.Label(home_head,text='Estado do servidor',font=('Segoe UI',16,'bold')).pack(anchor='w')
    home_tools=ttk.Frame(home_head);home_tools.pack(fill='x',pady=(5,0))
    home_verify=ttk.Button(home_tools,text='Verificar novamente',command=lambda:action(verify,allow_external=True)());home_verify.pack(side='left')
    checked_label=tk.StringVar(value='Aguardando verificação')
    ttk.Label(home_head,textvariable=checked_label,foreground='#516b5e',font=('Segoe UI',9)).pack(anchor='w',pady=(4,0))
    cards=ttk.Frame(home);cards.pack(fill='x')
    state_cards={};state_labels=[]
    for column,(key,label) in enumerate((('application','Aplicação Python'),('web','Serviço web'),('local_backup','Backup local'))):
        card=ttk.Frame(cards,padding=8,style='Card.TFrame');card.grid(row=0,column=column,sticky='nsew',padx=3)
        cards.columnconfigure(column,weight=1,uniform='summary')
        title=ttk.Label(card,text=label,style='Panel.TLabel',font=('Segoe UI',10,'bold'));title.pack(anchor='w')
        badge=ttk.Label(card,text='A confirmar',style='StatusNeutral.TLabel',justify='left');badge.pack(anchor='w',pady=5)
        explanation=ttk.Label(card,style='Panel.TLabel',foreground='#516b5e',justify='left',font=('Segoe UI',9));explanation.pack(anchor='w',fill='x')
        state_labels.extend((title,badge,explanation))
        state_cards[key]=(badge,explanation)
    def wrap_cards(event):
        for widget in state_labels:widget.configure(wraplength=max(55,event.width//3-24))
    cards.bind('<Configure>',wrap_cards)
    callout=ttk.Frame(home,padding=9,style='Card.TFrame');callout.pack(fill='x',pady=(8,8))
    callout_title=ttk.Label(callout,text='Conferir a instalação',style='Panel.TLabel',font=('Segoe UI',10,'bold'));callout_title.pack(anchor='w')
    callout_detail=ttk.Label(callout,style='Panel.TLabel',foreground='#516b5e',justify='left',font=('Segoe UI',9));callout_detail.pack(fill='x',pady=(2,5))
    callout.bind('<Configure>',lambda event:callout_detail.configure(wraplength=max(80,event.width-20)))
    callout_button=ttk.Button(callout,text='Ver diagnóstico',style='Primary.TButton');callout_button.pack(anchor='w')
    installation=ttk.Frame(home,padding=8,style='Card.TFrame');installation.pack(fill='x',pady=(0,4))
    install_head=ttk.Frame(installation,style='Panel.TFrame');install_head.pack(fill='x')
    ttk.Label(install_head,text='Instalação em execução',style='Panel.TLabel',font=('Segoe UI',10,'bold')).pack(side='left')
    ttk.Button(install_head,text='Detalhes e caminhos',command=action(show_details,allow_external=True)).pack(side='right')
    install_fields=ttk.Frame(installation,style='Panel.TFrame');install_fields.pack(fill='x',pady=(4,0))
    install_values={}
    for column,(key,caption) in enumerate((('version','Versão em execução'),('database','Banco ativo'),('mode','Hospedagem'))):
        install_fields.columnconfigure(column,weight=1,uniform='installation')
        ttk.Label(install_fields,text=caption,style='Panel.TLabel',foreground='#516b5e',font=('Segoe UI',9)).grid(row=0,column=column,sticky='nw',padx=3)
        install_values[key]=ttk.Label(install_fields,text='A confirmar',style='Panel.TLabel',justify='left',font=('Segoe UI',10,'bold'))
        install_values[key].grid(row=1,column=column,sticky='nw',padx=3)
    def wrap_install(event):
        for label in install_values.values():label.configure(wraplength=max(65,event.width//3-10))
    install_fields.bind('<Configure>',wrap_install)
    def open_certificates():
        __import__('certificate_center').show(win,CONFIG,can_edit=lambda:not(starting or open_pending or restarting or is_running()))
    def go_diagnostics():
        select_screen('Manutenção')
    def verify():
        if starting or open_pending or restarting or scheduled_lookup_pending:return
        verify_in_background(operation_config_path(),running=is_running())
    _,tile=screen('Acesso e rede','Acesso e rede','Contas de administrador, endereço, HTTPS e dispositivos. Alterações de hospedagem exigem servidor parado.')
    tile('Contas de administrador','Crie o primeiro administrador, redefina uma senha perdida e gere códigos de recuperação.',lambda:__import__('admin_accounts_dialog').show(win,CONFIG),True)
    tile('Trocar rede / IP e porta','Detecte a interface disponível, salve perfis locais e valide a porta.',network_profiles)
    tile('Escolher hospedagem','HTTP privado, HTTPS direto ou IIS. O modo não é alterado automaticamente.',hosting)
    tile('Certificados HTTPS','Confira validade, identidade e confiança; importe certificado autorizado pela TI.',open_certificates)
    tile('Conectar celulares e TVs','PCM Connect: endereço, QR Code e verificação de acesso. As TVs são pareadas na Central de Administração.',lambda:__import__('mobile_diagnostics').show(win,CONFIG))
    tile('Diagnóstico de rede','Confira IP, porta, certificado e orientações para acesso externo.',lambda:__import__('network_diagnostics').show(win,ROOT,operation_config_path()),allow_external=True)
    from backup_dashboard import mount as mount_backups
    backups, _ = screen('Dados e backups', 'Dados e backups', 'Proteção, réplicas e recuperação da instalação.')
    mount_backups(backups, operation_config_path, backup=action(make_backup), recovery=action(recovery_test), configure=action(configure), actions=[
        ('Conferir última cópia', action(replica_status,allow_external=True)),
        ('Espaço de armazenamento', action(backup_storage)),
        ('Escolher destino dos backups', action(backup_destination)),
        ('Restaurar em arquivo separado', action(recover)),
        ('Gerenciar banco e instalação', action(installation_manager)),
    ])
    maintenance,tile=screen('Manutenção','','')
    maintenance_head=ttk.Frame(maintenance);maintenance_head.pack(fill='x',pady=(2,8))
    ttk.Label(maintenance_head,text='Diagnóstico e atualização',font=('Segoe UI',16,'bold')).pack(anchor='w')
    last_summary={}
    def current_results():
        revision=config_revision(operation_config_path())
        checked,items=(verification[1:] if verification and verification[0]==revision else (None,[]))
        observed={}
        if communication and communication[0]==revision:
            results=communication[1];started=last_summary.get('started_at')
            if started is not None and started==results.get('started_at'):
                for key in ('application','web'):
                    evidence=results[key]
                    stamp=runtime_health.parse_stamp(evidence.get('checked_at'))
                    current=runtime_health.parse_stamp(last_summary.get(key,{}).get('checked_at'))
                    if stamp and 0<=(dt.datetime.now(UTC)-stamp).total_seconds()<=runtime_health.HEALTH_MAX_AGE and (current is None or stamp>=current):
                        observed[key]=evidence
        return checked,items,observed
    def copy_support():
        checked,items,observed=current_results()
        win.clipboard_clear();win.clipboard_append(dashboard.support_summary({**last_summary,**observed},items,checked))
        feedback.set('Resumo de diagnóstico copiado para compartilhar com a TI.')
    ttk.Button(maintenance_head,text='Copiar resumo para a TI',command=copy_support,style='Primary.TButton').pack(anchor='w',pady=(5,0))
    checks_box=ttk.Frame(maintenance,padding=8,style='Card.TFrame');checks_box.pack(fill='x')
    ttk.Label(checks_box,text='Verificação da instalação',style='Panel.TLabel',font=('Segoe UI',10,'bold')).pack(anchor='w')
    checks_title=tk.StringVar(value='Aguardando verificação deste computador.')
    ttk.Label(checks_box,textvariable=checks_title,style='Panel.TLabel',foreground='#516b5e').pack(anchor='w',pady=(3,5))
    checks_actions=ttk.Frame(checks_box,style='Panel.TFrame');checks_actions.pack(fill='x',pady=(0,5))
    verify_button=ttk.Button(checks_actions,text='Testar de novo',command=action(verify,allow_external=True));verify_button.pack(side='left')
    progress=ttk.Progressbar(checks_box,mode='indeterminate')
    checks_table=ttk.Frame(checks_box,style='Panel.TFrame');checks_table.pack(fill='x')
    descriptions=[];row_buttons={}
    def wrap_checks(width):
        for label in descriptions:label.configure(wraplength=max(135,width-270))
    checks_table.bind('<Configure>',lambda event:wrap_checks(event.width))
    extra_checks=False
    rendered_rows=None
    def toggle_checks():
        nonlocal extra_checks
        extra_checks=not extra_checks
        paint_checks()
    more_checks=ttk.Button(checks_actions,text='Mais verificações',command=toggle_checks)
    tones={'ok':'Good','warn':'Warning','fail':'Bad','info':'Neutral'}
    state_text={'available':'Respondendo','unavailable':'Indisponível','not_configured':'Não configurado','unverified':'A confirmar','stopped':'Parado','verified':'Cópia confirmada'}
    state_tone={'available':'ok','unavailable':'warn','verified':'ok'}
    def paint_checks(summary=None):
        nonlocal rendered_rows
        if summary is None: summary=last_summary
        checked,items,observed=current_results()
        if not verification_busy:
            stamp=runtime_health.parse_stamp(checked)
            checks_title.set('Último teste em '+stamp.astimezone().strftime('%d/%m %H:%M')+' · '+__import__('preflight').summary(items)
                             if stamp else 'Aguardando verificação desta configuração.')
        if items:
            more_checks.configure(text='Recolher verificações' if extra_checks else 'Mais verificações')
            if not more_checks.winfo_manager():more_checks.pack(side='left',padx=(5,0))
        elif more_checks.winfo_manager():more_checks.pack_forget()
        def state_row(key,label):
            e=observed.get(key) or summary.get(key) or {}
            state=e.get('state','unverified')
            text=state_text[state];details=e.get('detail') or '';action_text=e.get('action');button='';fn=None
            if key=='web' and state=='unavailable':
                if e.get('code')=='tls':
                    text='Confiança TLS a verificar'
                    button,fn='Certificados HTTPS',open_certificates
                else:
                    button,fn='Acesso e rede',open_network
            if key=='application':
                details=details or {'available':'Sinal recente do supervisor para a base ativa.',
                                    'unverified':'Aguardando sinal recente da aplicação.',
                                    'stopped':'Conclua as verificações antes de iniciar.'}.get(state,'')
                if state=='unavailable':
                    details=details or 'Sem resposta local confirmada.'
                    action_text='Confira o processo local e os logs do supervisor.'
                    button,fn='Visualizar logs',logs_panel
            return (label,text,state_tone.get(state,'info'),
                    ' '.join(part for part in (details,e.get('technical'),action_text) if part),button,fn)
        rows=[state_row('application','Aplicação Python'),state_row('web','Serviço web')]
        db_check=next((check for check in items if check['label'] in ('Banco íntegro e na versão certa','Banco operacional')),None)
        if db_check:
            state=db_check['state']
            rows.append(('Banco operacional',{'ok':'Íntegro','warn':'Atenção','fail':'Bloqueio'}[state],state,
                         ' '.join(part for part in (db_check['detail'],db_check['fix']) if part),
                         'Gerenciar banco' if state=='fail' else '',installation_manager if state=='fail' else None))
        else:
            rows.append(('Banco operacional','A confirmar','info','Use Testar de novo para verificar a integridade.','',None))
        if items and extra_checks:
            for check in items:
                if check is db_check:continue
                state=check['state'];label=check['label']
                button,fn='',None
                if state!='ok':
                    if 'administrador' in label: button,fn='Contas de administrador',open_admins
                    elif 'IP desta' in label or label.startswith(('Porta ','Hospedagem')):button,fn='Acesso e rede',open_network
                    elif 'cópia' in label or 'restauração' in label or 'gravável' in label:button,fn='Dados e backups',open_data
                    elif 'Certificado' in label:button,fn='Certificados HTTPS',open_certificates
                    elif 'Autorização' in label:button,fn='Revisar configuração',configure
                rows.append((label,{'ok':'OK','warn':'Atenção','fail':'Bloqueio'}[state],state,
                             ' '.join(part for part in (check['detail'],check['fix']) if part and (part!=check['fix'] or state!='ok')),button,fn))
        if rendered_rows==rows:return
        rendered_rows=rows
        focus=win.focus_get();focused_row=next((key for key,widget in row_buttons.items() if widget is focus),None)
        for child in checks_table.winfo_children():child.destroy()
        descriptions.clear();row_buttons.clear()
        for col,title in enumerate(('Verificação','Situação','Próxima ação')):
            ttk.Label(checks_table,text=title,style='Panel.TLabel',font=('Segoe UI',9,'bold')).grid(row=0,column=col,sticky='nw',padx=3,pady=(2,3))
        checks_table.columnconfigure(0,weight=1)
        checks_table.columnconfigure(2,weight=3)
        for i,(label,text,tone,description,button,fn) in enumerate(rows,1):
            ttk.Label(checks_table,text=label,style='Panel.TLabel',wraplength=125,justify='left').grid(row=i,column=0,sticky='nw',padx=3,pady=6)
            ttk.Label(checks_table,text=text,style='Status'+tones[tone]+'.TLabel',wraplength=100,justify='left').grid(row=i,column=1,sticky='nw',padx=3,pady=4)
            cell=ttk.Frame(checks_table,style='Panel.TFrame');cell.grid(row=i,column=2,sticky='ew',padx=3,pady=4)
            desc=ttk.Label(cell,text=description or '—',style='Panel.TLabel',justify='left',foreground='#516b5e',font=('Segoe UI',9),wraplength=200)
            desc.pack(fill='x');descriptions.append(desc)
            if fn:
                control=ttk.Button(cell,text=button,command=action(fn,allow_external=fn in (logs_panel,open_network,open_data)));control.pack(anchor='w',pady=(4,0))
                row_buttons[(label,button)]=control
        wrap_checks(checks_table.winfo_width())
        screen_bindings['Manutenção']()
        if focused_row:(row_buttons.get(focused_row) or verify_button).focus_set()
    def open_network():
        select_screen('Acesso e rede')
    def open_data():
        select_screen('Dados e backups')
    def open_admins():
        __import__('admin_accounts_dialog').show(win,CONFIG)

    import update_center as update_ui
    def signing_key_registered():
        return (update_ui.base().parent/'config'/'release-signing-public.pem').is_file()
    def open_versions():
        if starting or open_pending or restarting:raise ValueError('Aguarde a operação em andamento.')
        subprocess.Popen([sys.executable,str(ROOT/'corporate_server.py'),'gui','--gerenciador-versoes'],cwd=ROOT,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    def migration_requirements():
        if signing_key_registered():
            messagebox.showinfo('Requisitos de migração','A política de assinatura local exige um procedimento autorizado pela TI. Ensaie em uma cópia verificada do banco. A atualização automática por ZIP exige o mesmo esquema e não migra a base.',parent=win)
            return
        open_versions()
    update_panel=ttk.Frame(maintenance,padding=8,style='Card.TFrame');update_panel.pack(fill='x',pady=(8,3))
    ttk.Label(update_panel,text='Atualizar ou migrar',style='Panel.TLabel',font=('Segoe UI',10,'bold')).pack(anchor='w')
    signing_policy=ttk.Label(update_panel,text='Assinatura Ed25519 obrigatória',style='StatusNeutral.TLabel');signing_policy.pack(anchor='w',pady=(4,5))
    update_cards=ttk.Frame(update_panel,style='Panel.TFrame');update_cards.pack(fill='x')
    update_values={}
    update_buttons={}
    for column,(key,label,button_name,fn) in enumerate((('archive','Atualizar por ZIP','Selecionar ZIP assinado',stage),
                                                       ('migration','Migrar o esquema','Ver requisitos de migração',migration_requirements))):
        update_cards.columnconfigure(column,weight=1,uniform='updates')
        option=ttk.Frame(update_cards,style='Card.TFrame',padding=6);option.grid(column=column,row=0,sticky='nsew',padx=2)
        ttk.Label(option,text=label,style='Panel.TLabel',font=('Segoe UI',10,'bold')).pack(anchor='w')
        badge=ttk.Label(option,style='StatusNeutral.TLabel',justify='left');badge.pack(anchor='w',pady=(4,0))
        description=ttk.Label(option,style='Panel.TLabel',justify='left',foreground='#516b5e',font=('Segoe UI',9),wraplength=200)
        description.pack(fill='x',pady=4)
        update_buttons[key]=ttk.Button(option,text=button_name,command=action(fn));update_buttons[key].pack(anchor='w')
        update_values[key]=(badge,description)
    def wrap_options(event):
        for labels in update_values.values():
            for widget in labels:widget.configure(wraplength=max(65,event.width//2-20))
    update_cards.bind('<Configure>',wrap_options)
    tile('Inicialização com Windows','Conta, partida após login ou ao ligar; consulte e teste a tarefa.',startup_settings)
    tile('Visualizar logs','Filtre mensagens de erro e alertas do supervisor.',logs_panel,allow_external=True)
    tile('Histórico de configurações','Consulte os arquivos de configuração anteriores.',config_history)
    tile('Abrir pasta de logs','Acesse os arquivos técnicos diretamente.',open_logs,allow_external=True)
    tile('Homologação independente','Abra o iniciador de testes em ambiente separado.',homolog)
    tile('Manual de utilização','Abra o guia do projeto.',lambda:os.startfile(str(ROOT/'MANUAL_GERAL_PCM.html')) if os.name=='nt' else webbrowser.open((ROOT/'MANUAL_GERAL_PCM.html').as_uri()))

    def paint_status(summary):
        nonlocal last_summary
        last_summary=summary
        checked,items,observed=current_results()
        def set_badge(label,state,tone):
            label.configure(text=state,style='Status'+tones[tone]+'.TLabel')
        for key,(badge,caption) in state_cards.items():
            value=observed.get(key) or summary[key];state=value['state']
            set_badge(badge,state_text[state],state_tone.get(state,'info'))
            timestamp=runtime_health.parse_stamp(value.get('checked_at'))
            signal=timestamp.astimezone().strftime('Verificado em %d/%m às %H:%M.') if timestamp else ''
            text=value.get('detail') or signal or 'Aguardando confirmação do servidor.'
            caption.configure(text=(signal+'\n'+text if key=='local_backup' and signal and text!=signal else text))
        checked_at=runtime_health.parse_stamp(summary.get('observed_at'))
        checked_label.set('Verificando instalação…' if verification_busy else
                          'Painel atualizado às '+checked_at.astimezone().strftime('%H:%M') if checked_at else 'Aguardando sinal da instalação')
        install_values['version'].configure(text=summary['running_version'] or 'A confirmar')
        active=Path(summary['active_database']).name if summary['active_database'] else ''
        schema=summary.get('active_schema')
        if schema is None and active:
            active_check=next((c for c in items if type(c.get('schema')) is int and c.get('database_id')==summary.get('active_database_id')),None)
            if active_check:schema=active_check['schema']
        if type(schema) is int:active+=' · esquema '+str(schema)
        install_values['database'].configure(text=active or 'A confirmar')
        install_values['mode'].configure(text=summary['mode'])
        web=(observed.get('web') or summary['web'])
        pending=summary['update_state']=='pending'
        if pending:
            next_step=('Resolver atualização pendente',summary['next_action'],'Abrir Central de atualizações',stage)
        elif summary['application']['state']=='stopped':
            next_step=('Conferir a instalação antes de iniciar',summary['next_action'],'Ver diagnóstico',go_diagnostics)
        elif (observed.get('application') or summary['application'])['state']!='available':
            next_step=('Conferir a aplicação Python','Confira o teste local e os logs do supervisor.','Ver diagnóstico',go_diagnostics)
        elif web['state']=='unavailable':
            next_step=('Investigar o acesso web',web['detail']+' '+web['action'],'Ver diagnóstico web',go_diagnostics)
        elif summary['local_backup']['state']=='unverified' and summary['configured_database']:
            next_step=('Conferir a proteção da base',summary['local_backup'].get('action','Abra Dados e backups.'),'Ver dados e backups',open_data)
        else:
            next_step=('Acompanhar a instalação',summary['next_action'],'Ver diagnóstico',go_diagnostics)
        title,body,button,fn=next_step
        callout_title.configure(text=title);callout_detail.configure(text=body)
        callout_button.configure(text=button,command=action(fn,allow_external=fn in (go_diagnostics,open_data)))
        has_key=signing_key_registered()
        signing_policy.configure(text='Política de assinatura ativa · chave registrada' if has_key else 'Assinatura obrigatória · chave da TI a configurar')
        badge,desc=update_values['archive']
        set_badge(badge,'Recuperação pendente' if pending else 'Aguardando pacote' if has_key else 'Chave da TI necessária','warn' if pending or not has_key else 'info')
        requirement='Assinatura Ed25519 válida e esquema igual ao do banco.' if schema is None else 'Assinatura Ed25519 válida e esquema '+str(schema)+', igual ao do banco ativo.'
        desc.configure(text=requirement)
        update_buttons['archive'].configure(text='Recuperar atualização' if pending else 'Selecionar ZIP assinado')
        badge,desc=update_values['migration']
        set_badge(badge,'Procedimento da TI' if has_key else 'Migração em cópia','warn' if has_key else 'info')
        desc.configure(text='Ensaie em uma cópia do banco. Solicite o procedimento assinado à TI.' if has_key else 'Abra o gerenciador para verificar compatibilidade e migrar uma cópia do banco.')
        paint_checks(summary)
    select_screen('Visão geral')
    win.after(600,verify)
    ttk.Label(body,textvariable=feedback_preview,foreground='#516b5e',font=('Segoe UI',9)).pack(fill='x',pady=(3,0))
    # Policy text is retained in the details window rather than consuming tab space.
    # Avoid repeated integrity checks in the UI polling loop.
    def refresh():
        nonlocal open_pending
        active_cfg=operation_config_path()
        external=active_cfg!=CONFIG
        db_display.set(dashboard.configured_database(active_cfg))
        running=is_running()
        busy=starting or open_pending or restarting or scheduled_lookup_pending
        for name,button in quick_buttons.items():
            disabled=busy or (name=='Iniciar' and (running or verification_busy or external)) or (name=='Abrir PCM' and not running)
            button.configure(state='disabled' if disabled else 'normal')
        for name in ('Copiar URL','Reiniciar','Parar'):
            blocked=busy or (name!='Copiar URL' and not running) or (name=='Reiniciar' and external)
            more_menu.entryconfigure(name,state='disabled' if blocked else 'normal')
        if starting or restarting or scheduled_lookup_pending:
            win.after(3000,refresh);return
        if open_pending and launch_proc is not None and launch_proc.poll() is not None:
            open_pending=False;status.set('Configuração pendente')
            detail.set('Processo Python encerrou durante a partida (código '+str(launch_proc.returncode)+'). Consulte os logs e o diagnóstico.')
        if open_pending and time.time()-launched_at>120:open_pending=False
        summary=dashboard.read_runtime_summary(active_cfg,ROOT,window_version(),running)
        source_note='Instalação do Agendador do Windows.' if external else ''
        runtime_context.set('\n'.join(part for part in (dashboard.runtime_text(summary),source_note) if part))
        online_time.set('Tempo online: '+summary['uptime'])
        paint_status(summary)
        if not open_pending and not (status.get()=='Configuração pendente' and not running):
            status.set(summary['state'])
            states='  •  '.join(label+': '+state_text[summary[key]['state']] for key,label in (
                ('application','Aplicação Python'),('web','Serviço web')))
            version='Painel: '+summary['panel_version']+' · Em execução: '+(summary['running_version'] or 'a confirmar')
            detail.set('\n'.join([states,source_note or version,summary['supervisor_detail']]))
        if open_pending and summary['ready'] and isinstance(summary['started_at'],(int,float)) and summary['started_at']>=launched_at-1:
            open_pending=False;webbrowser.open(summary['address'])
        win.after(3000,refresh)
    refresh()
    def initial_actions():
        import installation_lifecycle as install_life
        import update_center
        if operation_config_path()!=CONFIG:
            feedback.set('Para alterar esta instalação, abra o PCM Server na conta que configurou a tarefa.')
        elif update_center.pending().exists():
            status.set('Atualização pendente'); win.after(400,action(stage))
        elif manager or install_life.marker().exists(): win.after(400,action(installation_manager))
        elif is_running(): return
        elif not pcm_install.config_path().exists(): win.after(400,action(installation_manager))
        elif suppress_auto: return
        elif bootstrap: win.after(400,action(start))
        else:
            try: auto=json.loads(CONFIG.read_text(encoding='utf-8-sig')).get('auto_start',True) is True
            except (OSError,ValueError): auto=False
            if auto: win.after(400,action(start))
    if scheduled_lookup_pending:
        from windows_startup import registered_config
        discovery=queue.Queue()
        threading.Thread(target=lambda:discovery.put(registered_config()),daemon=True).start()
        def finish_discovery():
            nonlocal scheduled_config,scheduled_lookup_pending
            try: scheduled_config=discovery.get_nowait()
            except queue.Empty: win.after(100,finish_discovery);return
            scheduled_lookup_pending=False
            initial_actions()
            verify()
        win.after(100,finish_discovery)
    else:
        initial_actions()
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
    if a.action=='stop': request_stop(runtime_config(control_config_path())); return
    if a.action=='auto':
        pcm_install.ensure(ROOT,ip=a.ip)
    c=load_config()
    if a.action in ('serve','auto'): supervisor(c,CONFIG)
    elif a.action=='backup': print(onedrive_backup(c,kind='manual') if c.get('onedrive_enabled') else backup(c))
    elif a.action=='diagnose': print('Banco íntegro; esquema',storage.SCHEMA_VERSION,'SQLite',sqlite3.sqlite_version,'modo',c['mode'])
    elif a.action=='stage': print(stage_update(c,a.archive,a.sha256,a.destination))
if __name__=='__main__': main()
