"""Explicit installation lifecycle; no automatic restoration or database deletion."""
import contextlib, datetime as dt, json, os, sqlite3, uuid
from pathlib import Path


def local_root():
    import pcm_install as p
    return p.config_path().parent.parent


def marker():
    return local_root()/'installation_reset.json'


def history_paths(root):
    local=local_root()
    paths=[local/'config_last_good.json',Path(root)/'corporate.json']
    for folder in (local/'config_backups',local/'dados'/'config_backups'):
        paths.extend(sorted(folder.glob('corporate-*.json')))
    return [x for x in paths if x.is_file()]


def candidates(root):
    import pcm_install as p
    result=[]
    for f in history_paths(root):
        try:
            c=p.read_config(f,Path(root) if f==Path(root)/'corporate.json' else f.parent)
            result.append((f,c))
        except (ValueError,OSError,KeyError,TypeError): pass
    return result


def status(root):
    import pcm_install as p
    cfg=p.config_path(); default=p.od.local_database_default().resolve()
    return dict(config=str(cfg),active_config=cfg.is_file(),reset_pending=marker().is_file(),local_database=str(default),local_database_exists=default.is_file(),recovery_candidates=[str(f) for f,_ in candidates(root)],archives=str(local_root()/'instalacoes_arquivadas'))


def select_data(root, explicit=None):
    import pcm_install as p
    cfg=p.config_path(); previous=None
    if cfg.exists(): previous=p.read_config(cfg,cfg.parent)
    recorded=json.loads(marker().read_text(encoding='utf-8')) if marker().exists() else {}
    if explicit:
        chosen=p.setup.resolve_path(explicit,root)
        if previous and chosen==Path(previous['db']).resolve(): return p.find_db(root,None,previous)
        if not previous and recorded.get('db') and chosen==Path(recorded['db']).resolve():
            p.require_local(chosen); p.verify_db(chosen); return chosen
        return p.find_db(root,explicit,None)
    if previous: return p.find_db(root,None,previous)
    if recorded.get('db'):
        chosen=Path(recorded['db']).resolve(); p.require_local(chosen); p.verify_db(chosen); return chosen
    return p.find_db(root,None,None)


def reset(root, *, explicit=None, uninstall=False, confirmed=False, ip=None, port=None, replica=None, mode="direct"):
    import pcm_install as p
    import corporate_server as server
    if mode not in ('direct','http'): raise ValueError('Modo de reinstalação inválido.')
    if not confirmed: raise ValueError('Confirme a operação com --confirmar. Encerre todas as instâncias, inclusive o IIS/serviço externo, antes.')
    root=Path(root).resolve(); cfg=p.config_path(); local=local_root(); local.mkdir(parents=True,exist_ok=True)
    p.require_local(local); cfg.parent.mkdir(parents=True,exist_ok=True)
    with server.exclusive(cfg.parent/'install.lock'):
        source=select_data(root,explicit); p.verify_db(source)
        # A migration may have authorized a new local database while preserving the old default.
        # Only the configured or recorded operational file may bypass the default-path guard.
        dest=p.od.local_database_default().resolve()
        old=p.read_config(cfg,cfg.parent) if cfg.exists() else None
        recorded=json.loads(marker().read_text(encoding='utf-8')) if marker().exists() else {}
        authorized=old['db'] if old else recorded.get('db')
        keep_path=bool(source!=dest and authorized and Path(authorized).resolve()==source and not p.setup.synced_path(source) and not source.is_relative_to(root))
        if keep_path: p.require_local(source)
        if source!=dest and dest.exists() and not keep_path: raise ValueError('Existe outro banco local; selecione o operacional explicitamente. Nenhuma substituição realizada.')
        if p.locked_db(source): raise ValueError('Encerre o servidor e aguarde o backup de encerramento.')
        if old and p.locked_db(old['db']): raise ValueError('Encerre o servidor ativo antes de reinstalar.')
        # Validate network before archiving when reinstalling.
        if not uninstall:
            addr=p.choose_ip(ip); target_port=port if port is not None else 8081
            if not 1<=target_port<=65535: raise ValueError('Porta inválida.')
            p.check_port(addr,target_port)
        if os.name=='nt':
            import windows_startup
            windows_startup.disable_if_present()
        archive=local/'instalacoes_arquivadas'/(dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:8]); archive.mkdir(parents=True,mode=0o700)
        # Independent, verified snapshot before changing any session or config.
        import storage
        snapshot=archive/'banco-antes.sqlite3'
        with storage.readonly(source) as db: storage.copy_database(db,snapshot,independent=False)
        p.verify_db(snapshot)
        if source!=dest and not keep_path:
            p.od.prepare_local_database(source,dest,stopped=True)
            source=dest
        # Guard persists if the operation fails; ordinary start must not recover old state.
        server.atomic_json(marker(),{'db':str(source),'archive':str(archive),'action':'desinstalar' if uninstall else 'reinstalar'})
        paths=([cfg] if cfg.exists() else [])+history_paths(root)
        manifest=[]
        for i,f in enumerate(dict.fromkeys(paths)):
            # Never move database files, private keys, or external files referenced in JSON.
            target=archive/(str(i).zfill(3)+'-'+f.name)
            with target.open('xb') as out: out.write(f.read_bytes()); out.flush(); os.fsync(out.fileno())
            manifest.append({'original':str(f),'archive':str(target)})
        server.atomic_json(archive/'manifest.json',{'db':str(source),'snapshot':str(snapshot),'files':manifest})
        for item in manifest: Path(item['original']).unlink()
        # Session tokens are invalidated, all business tables and existing backups retained.
        with contextlib.closing(sqlite3.connect(source,timeout=5)) as conn:
            conn.execute('PRAGMA foreign_keys=ON')
            with conn: conn.execute('DELETE FROM session')
        p.verify_db(source)
    if uninstall: return {'archive':str(archive),'db':str(source),'status':'desinstalado (dados preservados)'}
    if keep_path:
        # Fresh hosting settings; do not copy over or select the archived default DB.
        c=p.ensure(root,ip=addr,port=target_port,replica=replica,mode=mode,fresh=True,
                   previous_override={**p.setup.defaults(root),'db':str(source),'bind':addr,'mode':mode})
    else:
        c=p.ensure(root,db=str(source),ip=addr,port=target_port,replica=replica,mode=mode,fresh=True)
    return {'archive':str(archive),'db':c['db'],'origin':c['origin'],'status':'reinstalado'}


def recover(root, source=None, *, confirmed=False, replica=None):
    import pcm_install as p
    if not confirmed: raise ValueError('Use --confirmar para recuperar a configuração selecionada.')
    cfg=p.config_path()
    if cfg.exists(): raise ValueError('Configuração ativa existe. Não será substituída; use reinstalar ou o assistente.')
    root=Path(root).resolve()
    if source:
        f=Path(source).resolve(); base=root if f==root/'corporate.json' else f.parent
        manifest=f.parent/'manifest.json'
        if manifest.is_file():
            for item in json.loads(manifest.read_text(encoding='utf-8')).get('files',[]):
                if Path(item['archive']).resolve()==f: base=Path(item['original']).parent; break
        c=p.read_config(f,base)
    else:
        found=candidates(root)
        if not found: raise ValueError('Nenhuma configuração recuperável. Use reinstalar ou --config com o arquivo arquivado.')
        # All historical settings must be identical to select automatically.
        if any(c!=found[0][1] for _,c in found): raise ValueError('Há configurações diferentes. Escolha --config:\n'+'\n'.join(str(f) for f,_ in found))
        f,c=found[0]
    p.verify_db(Path(c['db']))
    if p.locked_db(c['db']): raise ValueError('Encerre o servidor antes de recuperar.')
    c=p.ensure(root,previous_override=c,replica=replica,fresh=True)
    return c


def rotate(root):
    import pcm_install as p
    import corporate_server as server
    cfg=p.config_path(); c=p.read_config(cfg,cfg.parent)
    if p.locked_db(c['db']): raise ValueError('Encerre o servidor antes de renovar manualmente.')
    with server.exclusive(cfg.parent/'install.lock'):
        new=p.life.prepare_rotation(c); p.life.commit_rotation(cfg,c,new)
    return p.life.certificate_info(new)
