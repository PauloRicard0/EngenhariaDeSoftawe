"""Read-only summaries for the local supervisor UI."""
from pathlib import Path
import datetime as dt
import json
import sqlite3
import time

def elapsed(seconds):
    seconds=max(0,int(seconds)); hours,rem=divmod(seconds,3600); minutes=rem//60
    return f'{hours:02d}h {minutes:02d}min'

def log_tail(path, *, query='', level='Todos', limit=250):
    path=Path(path)
    with path.open('rb') as stream:
        size=stream.seek(0,2); stream.seek(max(0,size-256*1024))
        text=stream.read().decode('utf-8',errors='replace')
    lines=text.splitlines()
    if size>256*1024 and lines: lines=lines[1:]
    query=query.casefold().strip()
    tokens={'Erros':('error','critical','traceback','erro','falha'), 'Alertas':('warning','warn','alerta','aviso'), 'Informações':('info',)}
    patterns=tokens.get(level,())
    return '\n'.join(line for line in lines if query in line.casefold() and (not patterns or any(t in line.casefold() for t in patterns)))[-200000:] if limit is None else '\n'.join([line for line in lines if query in line.casefold() and (not patterns or any(t in line.casefold() for t in patterns))][-limit:])

def backup_caption(record, destination, database_id=None):
    import backup_engine
    if database_id is not None and not backup_engine.status_matches(record,database_id):
        return 'Base atual · cópia pendente'
    if not record.get('file') or not destination: return 'Sem réplica confirmada'
    if not Path(record['file']).resolve().is_relative_to(Path(destination).resolve()): return 'Destino alterado'
    raw=record.get('last_success','')
    try: stamp=dt.datetime.fromisoformat(raw.replace('Z','+00:00')).astimezone().strftime('%d/%m %H:%M')
    except (TypeError,ValueError): stamp=raw or '—'
    return stamp+(' · gravada' if record.get('ok') else ' · falha recente')


def drill_caption(record,database_id):
    import backup_engine
    if not backup_engine.status_matches(record,database_id):return 'Base atual ainda não ensaiada'
    raw=record.get('stamp','')
    try:stamp=dt.datetime.fromisoformat(raw.replace('Z','+00:00')).astimezone().strftime('%d/%m %H:%M')
    except (TypeError,ValueError):stamp='—'
    return ('Validado' if record.get('ok') else 'Falhou')+' · '+stamp


def database_identity(path, *, interactive=False):
    import storage
    with storage.readonly(path) as db:
        if interactive: db.execute('PRAGMA busy_timeout=100')
        row=db.execute('SELECT value FROM database_identity WHERE id=1').fetchone()
    return str(row[0]) if row else ''


def configured_database(config):
    """Display the explicit persistent binding even when the service is stopped."""
    import pcm_install
    path=Path(config)
    if not path.is_file(): return 'Banco configurado: nenhum. Selecione o backup autorizado.'
    try:
        c=pcm_install.read_config(path,path.parent)
        db=Path(c['db'])
        return 'Banco configurado: '+str(db)+(' (não encontrado)' if not db.is_file() else '')+'\nDestino dos backups: '+(c.get('replica') or 'não selecionado')
    except (OSError,ValueError,KeyError,TypeError):
        return 'Banco configurado: configuração inválida. Abra o Gerenciador de instalação.'


def start_confirmation_text(config):
    return ('Banco configurado nesta conta Windows:\n'+str(config['db'])+
            '\n\nDestino dos backups: '+(config.get('replica') or 'não selecionado')+
            '\nRéplica secundária: '+(config.get('replica_secondary') or 'não configurada')+
            '\nIntervalo: '+str(config.get('backup_interval_minutes',30))+' min; horário diário: '+(config.get('backup_daily_time') or 'primeiro backup UTC')+
            '\n\nEndereço: '+str(config.get('origin','—'))+
            '\n\nSim: iniciar com este banco e este destino de backups.\nNão: abrir o Gerenciador para trocar a base ou o destino dos backups.\nCancelar: manter o servidor parado.')


def compact_line(value, limit=100):
    """Short preview only: retain both ends of long paths and diagnostic text."""
    value=str(value)
    if len(value)<=limit: return value
    left=(limit-1)//2
    return value[:left]+'…'+value[-(limit-1-left):]


def update_summary(root):
    """Safe read-only status: deliberately omit internal update tokens and raw journals."""
    import update_center
    try:
        current=update_center.status(root)
        if not isinstance(current,dict):raise ValueError('Status inválido')
        pending=current.get('pending')
        active=current.get('active') or {}
        if pending:
            return dict(state='pending',label='Atualização pendente',version=active.get('version',''),
                        stamp=pending.get('started_at',''),phase=pending.get('phase',''),
                        action='Abra Atualizar por ZIP ou Gerenciar versões para concluir ou recuperar a operação.')
        history=current.get('history') or []
        last=update_center.read(history[0]) if history else {}
        result=last.get('result','')
        captions={'success':'Atualização concluída','rollback':'Versão anterior recuperada',
                  'switch-activated-stopped':'Versão selecionada; aguardando início',
                  'switch-aborted':'Troca de versão cancelada', 'switch-restored':'Configuração anterior recuperada'}
        return dict(state=result or 'unrecorded',label=captions.get(result,'Sem atualização registrada'),
                    version=active.get('version',''),stamp=last.get('finished_at',''),phase='',
                    action='Confira o resultado nos detalhes antes de iniciar.' if result in ('rollback','switch-aborted') else '')
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        return dict(state='unavailable',label='Status de atualização indisponível',version='',stamp='',phase='',
                    action='Abra o histórico da Central de atualizações para conferir.')


def web_status(mode, https, application):
    """For private HTTP, the application and web endpoint use the same direct probe."""
    if mode in ('iis','direct'):
        if application['state']=='stopped':
            detail='Aplicação do PCM parada. O serviço do IIS é administrado separadamente.' if mode=='iis' else 'Aplicação do PCM parada.'
            return dict(state='stopped',detail=detail,action='')
        return https
    if mode=='http':
        state=application['state']
        return dict(state=state,checked_at=application.get('checked_at'),
                    detail={'available':'HTTP privado respondeu no endereço configurado.',
                            'unavailable':'O endereço HTTP privado não respondeu corretamente.',
                            'stopped':'Aplicação do PCM parada.'}.get(state,'Aguardando resposta do endereço HTTP privado.'),
                    action='Confira a rede e o endereço em Acesso e rede.' if state=='unavailable' else '')
    return dict(state='not_configured',detail='Endereço do PCM por configurar.',action='')


def runtime_summary(config,state,*,root,version,running,database_id,backup=None,drill=None,update=None,now=None):
    """One contract for configured vs running installation; a stale signal never means ready."""
    import runtime_health
    config=config or {};state=state or {};backup=backup or {};drill=drill or {};update=update or {}
    now=time.time() if now is None else now
    try:age=now-float(state.get('heartbeat',0))
    except (TypeError,ValueError):age=float('inf')
    generation=bool(database_id and state.get('database_id')==database_id)
    configured=Path(config['db']).resolve() if config.get('db') else None
    published=Path(state['database']).resolve() if state.get('database') else None
    binding=bool(configured and published==configured)
    fresh=bool(running and generation and binding and 0<=age<90)
    phase=None
    status='Parado'
    if running:
        transitions=('Iniciando','Reiniciando','Renovando TLS','Reiniciando TLS','Encerrando','Encerramento pendente','Finalizando cópia','Backup final')
        phase=state.get('status') if fresh else None
        status='Pronto' if phase=='Online' else phase if phase in transitions else 'Verificar'
    observed=dt.datetime.fromtimestamp(now,dt.timezone.utc)
    application=dict(state=('available' if phase=='Online' else 'unavailable' if phase=='Verificar'
                            else 'unverified' if running else 'stopped'),
                     checked_at=runtime_health.utc_stamp(observed-dt.timedelta(seconds=age)) if fresh else None)
    probe=state.get('corporate_https')
    https=runtime_health.corporate_status(config.get('mode'),probe if fresh and isinstance(probe,dict) else {},observed)
    web=web_status(config.get('mode'),https,application)
    started=state.get('started')
    started_at=started if fresh and type(started) in (float,int) and 0<started<=now else None
    uptime=elapsed(now-started_at) if started_at is not None else '—'
    local_backup=(runtime_health.backup_status(configured,database_id,observed)['local_backup']
                  if configured and database_id else dict(state='unverified'))
    action='Inicie o servidor após conferir a base e o destino das cópias.'
    if running and published is None:action='Caminho do banco não publicado pelo supervisor. Confira a instalação e teste a comunicação antes de tratar a base configurada como ativa.'
    elif running and not fresh:action='Confira a instalação e teste a comunicação. O sinal disponível não confirma esta base em execução.'
    elif status=='Pronto' and web['state']=='unavailable':
        action='Aplicação Python disponível. '+web['detail']+' '+web['action']
    elif status=='Pronto':action='Servidor respondendo. Use Testar de novo no diagnóstico para conferir o acesso deste computador.'
    elif running:action='Consulte a mensagem de estado e os logs antes de retomar a operação.'
    if update.get('state')=='pending':
        status='Atualização pendente'
        action=update.get('action','Conclua ou recupere a atualização pendente.')
    return dict(state=status,ready=status=='Pronto',fresh=fresh,next_action=action,
                panel_version=str(version),running_version=str(state.get('version','')) if fresh else '',
                installation=str(Path(root).resolve()),code_root=str(state.get('code_root','')) if fresh else '',
                configured_database=str(configured or ''),active_database=str(configured) if fresh else '',
                active_database_id=database_id if fresh else '',started_at=started_at,uptime=uptime,
                supervisor_detail=str(state.get('detail') or '') if fresh else '',
                active_schema=state.get('schema') if fresh and type(state.get('schema')) is int else None,
                observed_at=runtime_health.utc_stamp(observed),
                address=str(state.get('origin') if fresh else config.get('origin') or ''),
                port=config.get('port'),mode={'direct':'HTTPS direto','iis':'IIS','http':'HTTP privado'}.get(config.get('mode'),'Não configurado'),
                application=application,https=https,web=web,local_backup=local_backup,backup=backup_caption(backup,config.get('replica',''),database_id),
                recovery=drill_caption(drill,database_id),update=update.get('label','Sem atualização registrada'),
                update_stamp=update.get('stamp',''),update_state=update.get('state',''))


def health_caption(evidence):
    import runtime_health
    labels={'available':'Disponível','unavailable':'Indisponível','verified':'Verificado na criação',
            'unverified':'A confirmar','not_configured':'Não configurado','stopped':'Parado'}
    label=labels.get(evidence.get('state'),'A confirmar')
    when=runtime_health.parse_stamp(evidence.get('checked_at'))
    text=label+(' · '+when.astimezone().strftime('%d/%m %H:%M') if when else '')
    age=evidence.get('age_seconds')
    return text+(' · há '+elapsed(age) if age is not None else '')


def support_summary(summary, checks, checked_at=None):
    """Clipboard report for sharing, using only known categories and bounded versions."""
    import re
    import runtime_health
    web_label={'HTTP privado':'Serviço web HTTP','HTTPS direto':'HTTPS corporativo','IIS':'HTTPS corporativo'}.get(summary.get('mode'),'Serviço web')
    fields={'application':'Aplicação Python','web' if 'web' in summary else 'https':web_label,'local_backup':'Backup local'}
    states={'available':'Disponível','unavailable':'Indisponível','verified':'Cópia verificada',
            'unverified':'A confirmar','not_configured':'Não configurado','stopped':'Parado'}
    lines=['PCM Server | Resumo para a TI']
    for key,label in (('panel_version','Painel'),('running_version','Versão em execução')):
        value=summary.get(key,'')
        version=r'\d{1,4}(?:\.\d{1,4}){1,3}'
        if isinstance(value,str) and re.fullmatch(version+rf'(?: \| técnica {version})?(?: — pré-homologação)?',value):
            lines.append(f'{label} – {value}')
    mode=summary.get('mode')
    if mode in ('HTTPS direto','IIS','HTTP privado'): lines.append('Hospedagem – '+mode)
    for key,label in fields.items():
        lines.append(label+' – '+states.get(summary.get(key,{}).get('state'),'A confirmar'))
    cause=summary.get('web',summary.get('https',{})).get('code')
    if isinstance(cause,str) and cause in runtime_health.HTTPS_CAUSES:
        lines.append(runtime_health.HTTPS_CAUSES[cause][0])
    stamp=runtime_health.parse_stamp(checked_at)
    if stamp:
        lines.append('Verificação da instalação – '+stamp.astimezone().strftime('%d/%m/%Y %H:%M %Z'))
        counts={state:sum(check.get('state')==state for check in checks) for state in ('ok','warn','fail')}
        lines.append('{ok} aprovadas · {warn} alertas · {fail} bloqueios'.format(**counts))
        for check in checks:
            label=check.get('label')
            if label in ('Banco íntegro e na versão certa','Configuração da instalação','Autorização da TI registrada','Certificado HTTPS'):
                level={'ok':'OK','warn':'Atenção','fail':'Bloqueio'}.get(check.get('state'),'A confirmar')
                lines.append(label+' – '+level)
    return '\n'.join(lines)


def runtime_text(summary):
    """Complete, copyable local context; the compact panel can wrap this without truncating values."""
    lines=[f"Estado: {summary['state']}",
           f"Aplicação Python: {health_caption(summary['application'])}",
           f"Serviço web: {health_caption(summary['web'])} — {summary['web']['detail']}",
           f"Painel: {summary['panel_version']} · Em execução: {summary['running_version'] or 'não confirmado'}",
           f"Tempo online: {summary['uptime']}",
           f"Instalação aberta: {summary['installation']}",
           f"Código em execução: {summary['code_root'] or 'não confirmado'}",
           f"Base configurada: {summary['configured_database'] or 'nenhuma'}",
           f"Base ativa confirmada: {summary['active_database'] or 'não confirmada'}",
           f"Endereço: {summary['address'] or 'não configurado'} · Porta: {summary['port'] or '—'} · {summary['mode']}",
           f"Backup local: {health_caption(summary['local_backup'])}",
           f"Réplica de backup: {summary['backup']}",
           f"Ensaio da base: {summary['recovery']}",
           f"Atualização: {summary['update']}"+(f" · {summary['update_stamp']}" if summary['update_stamp'] else ''),
           summary['next_action']]
    if summary.get('supervisor_detail'): lines.append(summary['supervisor_detail'])
    return '\n'.join(lines)


def read_runtime_summary(config_path,root,version,running):
    """No integrity scan or remote backup access in the supervisor refresh loop."""
    import corporate_setup
    path=Path(config_path)
    try:
        config=json.loads(path.read_text(encoding='utf-8-sig'))
        if not isinstance(config,dict):raise ValueError('Configuração inválida')
        if config.get('db'):config['db']=str(corporate_setup.resolve_path(config['db'],path.parent))
        folder=Path(config['db']).parent/'corporate'
        def read(name):
            try:
                result=json.loads((folder/name).read_text(encoding='utf-8'))
                return result if isinstance(result,dict) else {}
            except (OSError,ValueError):return {}
        try:identity=database_identity(config['db'],interactive=True)
        except (OSError,ValueError,KeyError,TypeError,sqlite3.Error):identity=''
        return runtime_summary(config,read('state.json'),root=root,version=version,running=running,database_id=identity,
                               backup=read('onedrive_backup.json'),drill=read('restore_drill.json'),update=update_summary(root))
    except (OSError,ValueError,KeyError,TypeError):
        return runtime_summary({}, {},root=root,version=version,running=running,database_id='',update=update_summary(root))
