"""Headless real HTTP supervisor with an explicit installation and alternate profile."""
import json, os, shutil, socket, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import storage
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='pcm-tarefa-') as d:
    root=Path(d); home=root/'instalacao'; cfg=home/'config'/'corporate.json'; cfg.parent.mkdir(parents=True)
    db=home/'dados-versoes'/'operacional.sqlite3'; db.parent.mkdir(); storage.Store(db)
    with socket.socket() as sock: sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
    broken=root/'rede-indisponivel'; broken.write_text('inacessível')
    conf=dict(approved_by_it=True,mode='iis',origin='https://pcm.intra.example',port=port,db=str(db),replica=str(broken/'backup'),backup_on_start=True,backup_on_stop=True)
    cfg.write_text(json.dumps(conf)); before=cfg.read_bytes(); state=db.parent/'corporate'/'state.json'; status=state.parent/'onedrive_backup.json'
    runner=home/'startup'/'startup_runner.py'; runner.parent.mkdir(); shutil.copyfile(ROOT/'startup_runner.py',runner)
    # Active pointer must override a now-missing old package.
    updates=home/'atualizacoes'; updates.mkdir(); (updates/'ativa.json').write_text(json.dumps({'root':str(ROOT)}))
    other=root/'outra-conta'; env={**os.environ,'LOCALAPPDATA':str(other)}; env.pop('PCM_DATA_HOME',None)
    cmd=[sys.executable,str(runner),'--home',str(home),'--root',str(root/'versao-antiga-removida'),'--local-contingency']
    proc=subprocess.Popen(cmd,env=env,cwd=runner.parent,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        deadline=time.monotonic()+35; st={}
        while time.monotonic()<deadline:
            if proc.poll() is not None: raise AssertionError((home/'logs'/'scheduled-startup.log').read_text())
            try:
                st=json.loads(state.read_text()); b=json.loads(status.read_text())
                if st['status']=='Online' and Path(b['local_copy']).is_file(): break
            except (OSError,ValueError,KeyError): pass
            time.sleep(.25)
        else: raise AssertionError('Supervisor não confirmou partida e backup de contingência: '+str(st))
        assert st['database']==str(db) and st['code_root']==str(ROOT),st
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/healthz',timeout=5) as response: assert response.status==200
        assert b['ok'] is False and Path(b['local_copy']).is_file(),b
        # Second task run must not take over or create a second base.
        assert subprocess.run(cmd,env=env,cwd=runner.parent,timeout=15).returncode==0
        assert json.loads(state.read_text())['pid']==proc.pid
        (state.parent/'stop.json').write_text(json.dumps({'token':st['token']}))
        assert proc.wait(timeout=30)==0
        assert json.loads(state.read_text())['status']=='Parado'
        assert not other.exists() and cfg.read_bytes()==before
        print('Partida headless real: HTTP 200; versão ativa resolvida; outra conta simulada não criou base; réplica indisponível preservou snapshot; segunda partida ignorada; saída cooperativa com código 0.')
    finally:
        if proc.poll() is None:
            if state.exists():
                try: (state.parent/'stop.json').write_text(json.dumps({'token':json.loads(state.read_text())['token']}))
                except Exception: pass
            try: proc.wait(timeout=30)
            except subprocess.TimeoutExpired: proc.terminate(); proc.wait(timeout=10)
