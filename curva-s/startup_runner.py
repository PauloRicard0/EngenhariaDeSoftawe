"""Headless Task Scheduler entry point. Never discovers/creates a database.
The installation home is explicit, not the execution account's LOCALAPPDATA.
"""
import argparse
import contextlib
import json
import os
from pathlib import Path
import sys
import traceback


def target_installation(home, launcher_root):
    home=Path(home)
    if not home.is_absolute() or not home.is_dir():
        raise ValueError('Pasta da instalação PCM inexistente ou não absoluta.')
    home=home.resolve()
    cfg=home/'config'/'corporate.json'
    if not cfg.is_file(): raise ValueError('Configuração explícita não encontrada; nenhuma base será criada.')
    updates=home/'atualizacoes'
    if (updates/'pendente.json').exists(): raise ValueError('Atualização pendente; finalize pelo PCM Server.')
    pointer=updates/'ativa.json'
    root=Path(launcher_root).resolve()
    if pointer.exists():
        p=Path(json.loads(pointer.read_text(encoding='utf-8'))['root'])
        if not p.is_absolute(): raise ValueError('Ponteiro da versão inválido.')
        root=p.resolve()
    for name in ('startup_runner.py','corporate_server.py','pcm_install.py','release.json'):
        if not (root/name).is_file(): raise ValueError('Versão ativa ausente ou não compatível com inicialização independente: '+str(root))
    return home,cfg,root


def run(home, launcher_root, fallback=False):
    home,cfg,root=target_installation(home,launcher_root)
    # Explicit home is inherited by supervisor and its child. Never change the
    # Windows profile or create a parallel installation for the task account.
    os.environ['PCM_DATA_HOME']=str(home)
    os.environ.pop('PCM_UPDATE_TOKEN',None)
    sys.path.insert(0,str(root))
    os.chdir(root)
    import pcm_install as install
    import corporate_server as server
    import update_center
    if install.config_path().resolve()!=cfg.resolve(): raise ValueError('Configuração não corresponde à instalação autorizada.')
    update_center.check_supervisor(root)
    c=server.runtime_config(cfg)
    if install.locked_db(c['db']):
        print('Banco já está em uso por supervisor; não inicia uma segunda instância.',flush=True)
        return
    c=server.load_config(cfg,allow_replica_unavailable=fallback)
    server.supervisor(c,cfg)


def main(argv=None):
    p=argparse.ArgumentParser(); p.add_argument('--home',required=True); p.add_argument('--root',required=True); p.add_argument('--local-contingency',action='store_true'); a=p.parse_args(argv)
    # Fail if the explicitly configured home is unavailable. No fallback to the
    # account profile. Early errors appear as nonzero Task Scheduler results.
    home=Path(a.home)
    if not home.is_absolute() or not (home/'config'/'corporate.json').is_file():
        print('Instalação autorizada não localizada.',file=sys.stderr); return 1
    try:
        folder=home/'logs'; folder.mkdir(exist_ok=True)
        log=folder/'scheduled-startup.log'
        if log.exists() and log.stat().st_size>2*1024*1024:
            os.replace(log,folder/'scheduled-startup.log.1')
        with log.open('a',encoding='utf-8',buffering=1) as out,contextlib.redirect_stdout(out),contextlib.redirect_stderr(out):
            print('\nPCM | Inicialização agendada | '+str(__import__('datetime').datetime.now().astimezone()))
            try: run(home,a.root,a.local_contingency)
            except Exception:
                traceback.print_exc(); return 1
            return 0
    except OSError as e:
        print('Não foi possível gravar o log da instalação: '+str(e),file=sys.stderr); return 1

if __name__=='__main__': raise SystemExit(main())
