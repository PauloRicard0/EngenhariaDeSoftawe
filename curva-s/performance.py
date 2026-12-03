"""Bounded, process-local operational telemetry. No payloads, credentials or URLs with queries."""
from collections import deque
from datetime import datetime, timezone
from math import ceil
from pathlib import Path
import os
import json
import re
import sqlite3
import threading
import time

WINDOW = 300
MAX_EVENTS = 20000
MAX_ACCOUNTS = 5000
WRITE_ROUTES = frozenset({'/api/actual','/api/fleet-readiness','/api/location','/api/location-audit','/api/substitution',
    '/api/replan','/api/commitment','/api/finance','/api/approve','/api/planning-order',
    '/api/config','/api/task','/api/equipment','/api/user','/api/user-status','/api/layout',
    '/api/plant','/api/cost-plan','/api/cost-import','/api/excel-import','/api/maintenance-structure',
    '/api/catalog-archive','/api/catalog-reset','/api/planning-clear','/api/config-package',
    '/api/group-owners','/api/targets','/api/office-looks','/api/office-appearance','/api/cost-clear'})


def rss_bytes():
    try:
        if os.name == 'nt':
            import ctypes
            from ctypes import wintypes
            class PMC(ctypes.Structure):
                _fields_ = [('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD)] + [(n,ctypes.c_size_t) for n in (
                    'PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage',
                    'QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage')]
            kernel=ctypes.WinDLL('kernel32',use_last_error=True)
            kernel.GetCurrentProcess.restype=wintypes.HANDLE
            fn=ctypes.WinDLL('psapi',use_last_error=True).GetProcessMemoryInfo
            fn.argtypes=[wintypes.HANDLE,ctypes.POINTER(PMC),wintypes.DWORD]
            fn.restype=wintypes.BOOL
            p=PMC(); p.cb=ctypes.sizeof(p)
            return int(p.WorkingSetSize) if fn(kernel.GetCurrentProcess(),ctypes.byref(p),p.cb) else None
        with open('/proc/self/statm',encoding='ascii') as file:
            return int(file.read().split()[1])*os.sysconf('SC_PAGE_SIZE')
    except (OSError,ValueError,AttributeError,IndexError,ImportError):
        return None


def is_busy(error):
    code=getattr(error,'sqlite_errorcode',None)
    return isinstance(error,sqlite3.OperationalError) and ((isinstance(code,int) and (code & 255) in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED)) or (code is None and str(error).lower() in ('database is locked','database table is locked','database schema is locked')))


class Monitor:
    def __init__(self,clock=time.monotonic,cpu=time.process_time):
        self.clock,self.cpu=clock,cpu
        self.started=clock(); self.cpu_at=self.started; self.cpu_before=cpu(); self.cpu_pct=None
        self.lock=threading.Lock(); self.events=deque(maxlen=MAX_EVENTS)
        self.accounts={}; self.editors={}; self.active=0; self.connections=0; self.rejected=0
        self.total=0; self.truncated_until=0

    def connection(self,delta):
        with self.lock: self.connections+=delta

    def reject(self):
        with self.lock: self.rejected+=1

    def begin(self):
        with self.lock: self.active+=1
        return self.clock()

    def _prune(self,now):
        limit=now-WINDOW
        while self.events and self.events[0][0]<=limit: self.events.popleft()
        for table in (self.accounts,self.editors):
            for key,stamp in list(table.items()):
                if stamp<=limit: del table[key]

    def finish(self,start,path,status,user=None,method='GET',busy=False):
        with self.lock:
            now=self.clock()
            self.active-=1
            # Monitor polling itself is excluded from request latency/count statistics.
            if path=='/api/performance':
                if user and status==200: self._mark(self.accounts,user,now)
                return
            self._prune(now)
            if len(self.events)==MAX_EVENTS: self.truncated_until=max(self.truncated_until,self.events[0][0]+WINDOW)
            self.events.append((now,path,status,max(0,now-start)*1000,bool(busy)))
            self.total+=1
            if user:
                self._mark(self.accounts,user,now)
                if method=='POST' and path in WRITE_ROUTES and status==200:
                    self._mark(self.editors,user,now)

    def _mark(self,table,user,now):
        if user not in table and len(table)>=MAX_ACCOUNTS:
            oldest=min(table,key=table.get); self.truncated_until=max(self.truncated_until,table.pop(oldest)+WINDOW)
        table[user]=now

    def snapshot(self):
        with self.lock:
            now=self.clock()
            self._prune(now)
            elapsed=now-self.cpu_at
            if elapsed>=1:
                current=self.cpu()
                self.cpu_pct=round(max(0,(current-self.cpu_before)/elapsed*100/max(1,os.cpu_count() or 1)),1)
                self.cpu_before,self.cpu_at=current,now
            events=list(self.events); times=sorted(e[3] for e in events if e[2] is not None)
            routes={}
            for _,path,status,ms,busy in events:
                row=routes.setdefault(path,[]); row.append((ms,status))
            slow=[]
            for path, samples in routes.items():
                durations=sorted(ms for ms,_ in samples)
                slow.append(dict(route=path,count=len(samples),mean_ms=round(sum(durations)/len(durations),1),
                                 p95_ms=round(durations[ceil(.95*len(durations))-1],1),max_ms=round(durations[-1],1),
                                 errors=sum(status is None or status>=500 for _,status in samples)))
            slow=sorted(slow,key=lambda r:(-r['mean_ms'],r['route']))[:8]
            return dict(window_seconds=WINDOW,uptime_seconds=int(max(0,now-self.started)),
                active_requests=self.active,connections=self.connections,rejected_total=self.rejected,
                users_recent=len(self.accounts),editors_recent=len(self.editors),requests=len(events),requests_total=self.total,
                errors_5xx=sum(e[2] is not None and e[2]>=500 for e in events),disconnects=sum(e[2] is None for e in events),
                conflicts=sum(e[2]==409 for e in events),database_busy=sum(e[4] for e in events),
                unauthorized=sum(e[2] in (401,403) for e in events),
                mean_ms=round(sum(times)/len(times),1) if times else None,
                p95_ms=round(times[ceil(.95*len(times))-1],1) if times else None,
                truncated=now<self.truncated_until,cpu_pct=self.cpu_pct,slow_routes=slow)


def latest_backup(path):
    """Presence only, not a claim that the backup remains intact or restorable."""
    path=Path(path); folder=path.resolve().parent/'backups'
    pattern=re.compile(re.escape(path.stem)+r'-automatico-(\d{4}-\d{2}-\d{2})\.sqlite3')
    try:
        days=[m.group(1) for p in folder.iterdir() if (m:=pattern.fullmatch(p.name)) and p.is_file()]
        return max(days,default=None)
    except OSError:
        return None


def report(server, *, include_health=False, include_automations=False):
    m=server.monitor.snapshot()
    import certificate_lifecycle as lifecycle
    mode='iis' if getattr(server,'public_origin',None) else 'direct' if getattr(server,'tls_enabled',False) else 'local'
    cert=lifecycle.certificate_info({'mode':mode,'tls_cert':getattr(server,'tls_cert',None)})
    if mode=='direct' and 'expires_at' in cert:
        cert['managed']=os.environ.get('PCM_TLS_MANAGED')=='1'
    cert.pop('fingerprint',None)
    state_cache=getattr(server,'state_cache',None)
    root=Path(__file__).resolve().parent
    try:version=json.loads((root/'release.json').read_text(encoding='utf-8')).get('version')
    except (OSError,ValueError):version=None
    address=getattr(server,'server_address',(None,None))
    instance=dict(version=version,code_root=str(root),database=str(Path(server.store.path).resolve()),
                  address=getattr(server,'public_origin',None) or str(address[0] or 'local'),port=address[1],
                  state='Respondendo nesta instância',mode=mode)
    result=dict(**m,rss_bytes=rss_bytes(),worker_limit=getattr(server,'worker_limit',None),
                instance=instance,
                state_cache=state_cache.stats() if state_cache else None,
                queue_limit=getattr(server,'request_queue_size',None),sampled_at=datetime.now(timezone.utc).isoformat(),
                security=dict(certificate=cert,transport='iis' if getattr(server,'public_origin',None) else 'tls' if getattr(server,'tls_enabled',False) else 'local_http',
                    secure_cookie=bool(getattr(server,'secure',False)),password_hash='PBKDF2-SHA256 · 600.000 iterações',
                    database_encryption='not_verified',backup_encryption='not_verified',
                    latest_local_backup=latest_backup(server.store.path)))
    if include_health:
        import runtime_health
        with server.store.db() as db:
            identity=server.store.identity(db)
        result['health']=runtime_health.read_system_health(server.store.path,identity,mode=mode,child_pid=os.getpid())
        if include_automations:
            import data_sources
            import mailer
            try:
                with server.store.db() as db:
                    result['automations']=dict(state='available',imports=data_sources.recent_runs(db),
                                               deliveries=mailer.delivery_attention(db),
                                               mail_log=[dict(row) for row in db.execute(
                                                   'SELECT id,stamp,kind,status FROM mail_log ORDER BY id DESC LIMIT 20')])
            except (sqlite3.Error, ValueError):
                result['automations']=dict(state='unavailable')
    return result
