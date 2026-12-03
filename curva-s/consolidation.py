"""Administrative tools; independent copies, no changes to approved planning or source DB."""
import datetime as dt
import hashlib
import json
import os
import sqlite3
import time
from collections import defaultdict
from contextlib import closing
from pathlib import Path

import storage


def inspect_database(path):
    """One read transaction; report integrity, foreign keys, counts and reference identity."""
    path=Path(path).resolve()
    if not path.is_file(): raise ValueError('Banco inexistente.')
    with storage.readonly(path) as db:
        db.execute('BEGIN')
        storage.verify_database(db)
        schema=db.execute('PRAGMA user_version').fetchone()[0]
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        counts={t:db.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('activity','actual','baseline','users','location','entry_reservation') if t in tables}
        violations=db.execute('PRAGMA foreign_key_check').fetchmany(101)
        identity=db.execute('SELECT value FROM database_identity WHERE id=1').fetchone() if 'database_identity' in tables else None
        versions=[]
        for ident,payload in db.execute('SELECT id,data FROM baseline ORDER BY id'):
            plan=json.loads(payload)
            versions.append({'id':ident,'reference_version':plan.get('reference_version'),'rows':len(plan.get('rows',[])),'sha256':hashlib.sha256(payload.encode()).hexdigest()})
        return {'path':str(path),'size_bytes':path.stat().st_size,'schema':schema,'expected_schema':storage.SCHEMA_VERSION,'identity':identity[0] if identity else None,'integrity':'ok','foreign_keys_ok':not violations,'foreign_key_errors':[list(r) for r in violations[:100]],'foreign_key_errors_truncated':len(violations)>100,'counts':counts,'planning_versions':versions}


def migration_copy(source,target):
    """Migrate only a new independent file using existing Store migrations. Never replace source."""
    import corporate_setup
    import pcm_install
    source=Path(source).resolve(); target=Path(target).resolve()
    if target.exists() or target==source: raise ValueError('Destino deve ser novo e independente.')
    if corporate_setup.synced_path(target): raise ValueError('Destino deve ficar fora do OneDrive.')
    if pcm_install.locked_db(source): raise ValueError('Pare o servidor antes da migração de ensaio.')
    before=inspect_database(source)
    if not before['foreign_keys_ok']: raise ValueError('Banco de origem com violações referenciais.')
    target.parent.mkdir(parents=True,exist_ok=True)
    # Old versions may not contain session table; SQLite backup does not depend on schema.
    os.close(os.open(target,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600))
    try:
        with storage.readonly(source) as src, closing(sqlite3.connect(target)) as dest: src.backup(dest)
        st=storage.Store(target)
        with st.db(True,actor='Migração em cópia') as db:
            db.execute('DELETE FROM session')
            db.execute('UPDATE database_identity SET value=lower(hex(randomblob(16))) WHERE id=1')
        with closing(sqlite3.connect(target)) as db: db.execute('PRAGMA wal_checkpoint(TRUNCATE)'); db.execute('PRAGMA journal_mode=DELETE')
        after=inspect_database(target)
        if not after['foreign_keys_ok'] or after['schema']!=storage.SCHEMA_VERSION or before['planning_versions']!=after['planning_versions'] or any(after['counts'].get(k)!=v for k,v in before['counts'].items()):
            raise ValueError('Migração não preservou referências/contagens; cópia rejeitada.')
        return {'source':before,'copy':after,'activated':False,'note':'Cópia de homologação; não substitui o banco ativo.'}
    except BaseException:
        for p in (target,Path(str(target)+'-wal'),Path(str(target)+'-shm')): p.unlink(missing_ok=True)
        raise


def linear_physical(rows,actual,calendar,cut,history=None):
    """Alternative estimated appropriation, not the official audited curve. No future progress."""
    from progress import progress_points
    cut=dt.date.fromisoformat(str(cut)[:10]); days=defaultdict(float); issues=[]; undistributed=0.0
    for row in rows:
        ident=row['id']; rec=actual.get(ident,{})
        points=[(s,p) for s,p in progress_points((history or {}).get(ident),rec) if s[:10]<=cut.isoformat()]
        if not points or not rec.get('actual_start'): continue
        percent=points[-1][1]; start=dt.date.fromisoformat(rec['actual_start'][:10]); end=cut
        if percent==100: end=min(cut,dt.date.fromisoformat((rec.get('actual_end') or points[-1][0])[:10]))
        if end<start: issues.append(ident+': datas inconsistentes'); continue
        working=[start+dt.timedelta(days=i) for i in range((end-start).days+1) if (start+dt.timedelta(days=i)).weekday() in calendar['weekdays'] and (start+dt.timedelta(days=i)).isoformat() not in calendar['holidays']]
        if not working:
            issues.append(ident+': sem dia útil no intervalo; peso mantido em não distribuído'); undistributed+=row['backlog']*percent/100; continue
        weight=row['backlog']*percent/100/len(working)
        for d in working: days[d.isoformat()]+=weight
    return {'criterion':'estimativa linear por dias úteis; não substitui realizado auditado','real':dict(sorted(days.items())),'issues':issues,'undistributed_weight':undistributed,'denominator':sum(r['backlog'] for r in rows)}


def audit_slots(plan):
    """Independent nominal overlap and planned weight checks; findings are diagnostic only."""
    seen=defaultdict(list); issues=[]; calendar=plan['calendar']
    for row in plan['rows']:
        slots=row.get('slots',[])
        if row.get('outside'): continue
        weight=sum(float(slot.get('weight',0)) for slot in slots)
        if abs(weight-float(row['backlog']))>max(1e-5,abs(row['backlog'])*1e-7):
            issues.append({'type':'weight','activity':row['id'],'expected':row['backlog'],'allocated':weight})
        for slot in slots:
            a=slot['start']; b=slot['end']; d=dt.date.fromisoformat(a[:10])
            if b<=a or d.weekday() not in calendar['weekdays'] or a[:10] in calendar['holidays']:
                issues.append({'type':'calendar','activity':row['id'],'start':a,'end':b})
            for person in set(slot.get('people',row.get('people',[]))): seen[person].append((a,b,row['id']))
    for person,intervals in seen.items():
        current=None
        for a,b,ident in sorted(intervals):
            if current and a<current[1]: issues.append({'type':'nominal_overlap','person':person,'activity':ident,'other':current[2],'start':a,'end':min(b,current[1])})
            if current is None or b>current[1]: current=(a,b,ident)
    return {'issue_count':len(issues),'issues':issues[:500],'truncated':len(issues)>500,'note':'Conferência independente de slots; não substitui validação completa de capacidade, precedência ou exceções aprovadas.'}


def planning_report(path,cut=None,benchmark=False):
    """Read a consistent SQLite snapshot, report all references separately; optionally resimulate baseline."""
    import planning, motor
    cut=dt.date.fromisoformat(cut) if cut else dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).date()
    with storage.readonly(path) as db:
        db.row_factory=sqlite3.Row; db.execute('BEGIN'); storage.verify_database(db)
        bid=planning.current_baseline(db)
        if bid is None: raise ValueError('Nenhuma baseline aprovada.')
        baseline=json.loads(db.execute('SELECT data FROM baseline WHERE id=?',(bid,)).fetchone()[0]); rows=baseline['rows']
        actual={r['id']:json.loads(r['data']) for r in db.execute('SELECT id,data FROM actual')}
        # These read helpers don't initialize or migrate the source DB.
        store=object.__new__(storage.Store); store.path=Path(path)
        history=store.progress_history(db,[r['id'] for r in rows])
        tasks=store.tasks(db); config,_=store.config(db)
        versions=[{'id':r['id'],'reference_version':json.loads(r['data']).get('reference_version')} for r in db.execute('SELECT id,data FROM baseline ORDER BY id')]
    official=motor.physical(rows,actual,cut,baseline['calendar'],history=history)
    p=sum(v for d,v in official['planned'].items() if d<=cut.isoformat()); a=sum(official['real'].values()); total=official['denominator']
    result={'baseline_id':bid,'references':versions,'cut':cut.isoformat(),'physical':official,'linear_estimate':linear_physical(rows,actual,baseline['calendar'],cut,history),'indicators':{'planned_pct':100*p/total if total else None,'real_pct':100*a/total if total else None,'spi_physical':a/p if p else None},'slot_audit':audit_slots(baseline),'decision_evidence':{'entry_observations':baseline.get('entry_observations',{}),'entry_waits':baseline.get('entry_waits',{}),'entry_delays':baseline.get('entry_delays',{}),'errors':baseline.get('errors',[]),'deadline_alerts':baseline.get('deadline_alerts',[])}}
    if benchmark:
        start=time.perf_counter(); sim=motor.schedule(tasks,config['resources'],config['calendar'],dt.date.fromisoformat(baseline['start']),dt.date.fromisoformat(baseline.get('target_end',baseline['end'])),allow_late=baseline.get('allow_late',False),fleet_sequence=baseline.get('fleet_sequence',[]))
        old={r['id']:(r.get('start'),r.get('end')) for r in rows}; new={r['id']:(r.get('start'),r.get('end')) for r in sim['rows']}
        result['benchmark']={'seconds':round(time.perf_counter()-start,3),'tasks':len(tasks),'scheduled':len(new),'errors':sim['errors'],'date_changes':sum(old[k]!=new[k] for k in old.keys()&new.keys()),'missing':sorted(old.keys()-new.keys()),'new':sorted(new.keys()-old.keys()),'calculation':sim.get('calculation'),'slot_audit':audit_slots(sim),'note':'Simulação com cadastros vigentes; divergência não implica erro; nenhuma aprovação automática.'}
    return result


def instance_status(root):
    import pcm_install as p, update_center as u, installation_lifecycle as i
    cfg=p.config_path(); data=i.status(root)
    data.update(launcher_root=str(Path(root).resolve()),active_code=str(u.active(root)),updates=u.status(root))
    if cfg.exists():
        c=p.read_config(cfg,cfg.parent)
        data.update(db=c['db'],mode=c['mode'],origin=c['origin'],replica=c['replica'],running=p.locked_db(c['db']),certificate=p.life.certificate_info(c))
        state=Path(c['db']).parent/'corporate'/'state.json'
        if state.is_file():
            data['last_supervisor_state']={k:v for k,v in json.loads(state.read_text(encoding='utf-8')).items() if k in ('status','code_root','database','version','pid','heartbeat','restarts')}
        data['tls_policy']=p.life.policy(c)
    return data
