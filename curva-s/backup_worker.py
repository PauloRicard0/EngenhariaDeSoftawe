"""Bounded backup subprocess: remote I/O never blocks the supervisor heartbeat."""
import argparse
import datetime as dt
import json
import logging
from pathlib import Path
import subprocess
import sys
import time
import uuid

import backup_engine

ROOT=Path(__file__).resolve().parent
TIMEOUT_SECONDS=180
# Includes graceful web shutdown, an outstanding copy and the final copy.
# Callers may supply a shorter explicit limit for an independently bounded task.
SHUTDOWN_TIMEOUT_SECONDS=600


def record_failure(config,error,local_copy=None):
    """Keep the last verified copy visible, but never label a failed job success."""
    import corporate_server as server
    folder=server.runtime(config)
    try:
        with server.exclusive(folder/'backup.lock'):
            identity=backup_engine.snapshot_metadata(config['db'])['database_id']
            status=folder/'onedrive_backup.json'
            try:previous=json.loads(status.read_text(encoding='utf-8'))
            except (OSError,ValueError):previous={}
            if not backup_engine.status_matches(previous,identity):previous={}
            if local_copy is None:
                try:local_copy=backup_engine.latest_snapshot(Path(config['db']).parent/'backups',identity)
                except Exception:logging.exception('Não foi possível identificar a última cópia local após falha.')
            backup_engine.write_status(status,{**previous,'database_id':identity,'ok':False,
                'last_attempt':dt.datetime.now(dt.timezone.utc).isoformat(),
                'error':str(error),'local_copy':str(local_copy) if local_copy else previous.get('local_copy','')})
    except Exception:
        logging.exception('Não foi possível registrar a falha do processo de backup.')


class BackupWorker:
    """One owned subprocess at a time; poll is nonblocking except bounded reaping."""
    def __init__(self,folder,*,timeout=TIMEOUT_SECONDS,clock=time.monotonic):
        self.folder=Path(folder)
        self.timeout=timeout
        self.clock=clock
        self.process=None
        self.job=None
        self.started=0

    @property
    def running(self):
        return self.process is not None

    def start(self,config,*,kind='intervalo',now=None):
        if self.running:return False
        if kind not in ('intervalo','diario','encerramento','manual'):
            raise ValueError('Tipo de cópia inválido.')
        now=now or dt.datetime.now(dt.timezone.utc)
        self.folder.mkdir(parents=True,exist_ok=True)
        job_file=self.folder/('backup-job-'+uuid.uuid4().hex+'.json')
        payload=dict(config=dict(config),kind=kind,now=now.isoformat())
        backup_engine.write_status(job_file,payload)
        result_file=job_file.with_suffix('.result.json')
        try:
            from corporate_server import rotate_child_log
            log_path=self.folder/'backup-worker.log'
            rotate_child_log(log_path,limit=1024*1024,keep=3)
            with log_path.open('ab',buffering=0) as log:
                process=subprocess.Popen([sys.executable,'-B',str(ROOT/'backup_worker.py'),'--job',str(job_file)],
                    cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,
                    creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except BaseException:
            job_file.unlink(missing_ok=True)
            raise
        self.started=self.clock()
        self.job={**payload,'job_file':job_file,'result_file':result_file}
        self.process=process
        return True

    def state(self):
        if not self.running:return {'running':False}
        return dict(running=True,kind=self.job['kind'],started_at=self.job['now'],
                    elapsed_seconds=int(max(0,self.clock()-self.started)),timeout_seconds=self.timeout)

    def poll(self):
        if not self.running:return None
        error=None
        code=self.process.poll()
        if code is None:
            if self.clock()-self.started<self.timeout:return None
            error=f'O destino não concluiu a cópia em {self.timeout:g} s. As cópias já concluídas foram preservadas.'
            self.process.terminate()
            try:self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill();self.process.wait(timeout=3)
        result=None
        if error is None:
            try:
                result=json.loads(self.job['result_file'].read_text(encoding='utf-8'))
                if not isinstance(result,dict) or type(result.get('ok')) is not bool:
                    raise ValueError('Resultado de cópia inválido.')
                if code and result.get('ok'):
                    raise ValueError('Processo encerrou com erro após a cópia.')
            except (OSError,ValueError) as exc:
                error='O processo de backup encerrou sem confirmação: '+str(exc)
        if error:
            record_failure(self.job['config'],error)
            result=dict(ok=False,error=error)
        completed={**result,'kind':self.job['kind'],'now':self.job['now']}
        self.job['job_file'].unlink(missing_ok=True)
        self.job['result_file'].unlink(missing_ok=True)
        self.process=None;self.job=None
        return completed


def main(argv=None):
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--job',required=True,type=Path)
    args=cli.parse_args(argv)
    result_file=args.job.with_suffix('.result.json')
    try:
        payload=json.loads(args.job.read_text(encoding='utf-8'))
        import corporate_server
        copied=corporate_server.onedrive_backup(payload['config'],kind=payload['kind'],
                                               now=dt.datetime.fromisoformat(payload['now']))
        result=dict(ok=True,file=str(copied))
    except Exception as error:
        logging.exception('Falha no processo de cópia.')
        result=dict(ok=False,error=str(error))
    backup_engine.write_status(result_file,result)
    return 0 if result['ok'] else 1


if __name__=='__main__':
    sys.exit(main())
