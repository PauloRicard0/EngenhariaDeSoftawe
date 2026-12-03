"""PCM-only security telemetry. No packet sniffing, payloads, query strings or credentials.
Persistent security events are isolated from the operational database.
"""
from collections import Counter, deque
from datetime import datetime, timezone, timedelta
from ipaddress import ip_address, ip_network
from pathlib import Path
import json, logging, sqlite3, threading, time

WINDOW=300
MAX_RECENT=20000
MAX_HISTORY=50000
RETENTION=30
EXPORT_ROUTES={'/api/report.pdf','/api/actual-times.xlsx','/api/config-package'}
POLL_ROUTES={'/api/performance','/api/security','/api/tv-heartbeat'}

def utc(): return datetime.now(timezone.utc).isoformat(timespec='seconds')

def read_policy(path):
    if not path.exists(): return (),0,300
    value=json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(value,dict) or set(value)-{'allowed_networks','login_block_after','login_block_seconds'}:
        raise ValueError('Política de rede inválida.')
    raw=value.get('allowed_networks',[])
    if not isinstance(raw,list) or len(raw)>100 or any(not isinstance(x,str) for x in raw):
        raise ValueError('allowed_networks deve ser uma lista de redes CIDR.')
    networks=tuple(ip_network(x,strict=True) for x in raw)
    threshold=value.get('login_block_after',0); duration=value.get('login_block_seconds',300)
    if type(threshold) is not int or threshold not in (0,*range(10,241)) or type(duration) is not int or not 60<=duration<=1800:
        raise ValueError('Limites de login inválidos (0 ou 10–240; 60–1800 segundos).')
    return networks,threshold,duration

class SecurityMonitor:
    def __init__(self,db_path,clock=time.monotonic):
        folder=Path(db_path).resolve().parent/'logs'; folder.mkdir(mode=0o700,parents=True,exist_ok=True)
        self.path=folder/(Path(db_path).name+'.security.sqlite3')
        self.policy_path=folder/'security-policy.json'
        self.networks,self.threshold,self.duration=read_policy(self.policy_path)
        self.clock=clock; self.lock=threading.Lock(); self.history_lock=threading.Lock(); self.events=deque(maxlen=MAX_RECENT)
        self.truncated_until=0; self.failures={}; self.blocks={}; self.dropped=0; self.last_prune=-float('inf')
        self.history_available=True
        try:
            with self.db() as db:
                db.execute('CREATE TABLE IF NOT EXISTS event(id INTEGER PRIMARY KEY, stamp TEXT NOT NULL, ip TEXT NOT NULL, account TEXT, method TEXT NOT NULL, route TEXT NOT NULL, status INTEGER, rx INTEGER NOT NULL, tx INTEGER NOT NULL, kind TEXT NOT NULL, target TEXT)')
                self.prune_db(db)
        except (OSError,sqlite3.Error):
            self.history_available=False; logging.getLogger('pcm.security').warning('Histórico de segurança indisponível.')
    def db(self):
        # Closing connection even after exceptions; writes commit before returning.
        from contextlib import contextmanager
        @contextmanager
        def opened():
            db=sqlite3.connect(self.path,timeout=.2)
            db.row_factory=sqlite3.Row
            try:
                with db: yield db
            finally: db.close()
        return opened()
    def prune_db(self,db):
        limit=(datetime.now(timezone.utc)-timedelta(days=RETENTION)).isoformat(timespec='seconds')
        db.execute('DELETE FROM event WHERE stamp<? OR id <= (SELECT max(id)-? FROM event)',(limit,MAX_HISTORY))
        self.last_prune=self.clock()
    def permits(self,ip,proxy_missing=False):
        if not self.networks: return True
        if proxy_missing: return False
        try: address=ip_address(ip)
        except ValueError: return False
        return any(address in network for network in self.networks)
    def _prune(self,now):
        while self.events and self.events[0][0]<=now-WINDOW: self.events.popleft()
        for ip,until in list(self.blocks.items()):
            if until<=now: del self.blocks[ip]
        for ip,times in list(self.failures.items()):
            if not times or times[-1]<=now-60: del self.failures[ip]
    def blocked(self,ip):
        with self.lock:
            now=self.clock(); self._prune(now)
            return self.blocks.get(ip,0)>now
    def record(self,ip,account,method,route,status,rx=0,tx=0,kind=None,target=None):
        with self.lock:
            now=self.clock(); self._prune(now)
            if route=='/api/login' and status==401 and kind is None:
                if self.threshold and (ip in self.failures or len(self.failures)<5000):
                    times=self.failures.setdefault(ip,deque(maxlen=240)); times.append(now)
                    while times and times[0]<=now-60: times.popleft()
                    if len(times)>=self.threshold and ip not in self.blocks and len(self.blocks)<5000:
                        self.blocks[ip]=now+self.duration; times.clear(); kind='login_block_created'
            kind=kind or ('login_ok' if route=='/api/login' and status==200 else
                'login_failed' if route=='/api/login' and status==401 else
                'login_limited' if route=='/api/login' and status==429 else
                'denied' if status in (401,403,429) else 'server_error' if status is not None and status>=500 else
                'logout' if route=='/api/logout' and status==200 else
                'export' if route in EXPORT_ROUTES and method=='GET' and status==200 else
                'post_ok' if method=='POST' and status==200 and route not in ('/api/physical','/api/fleet-progress','/api/box-time','/api/baseline-version') else 'request')
            if len(self.events)==MAX_RECENT: self.truncated_until=max(self.truncated_until,self.events[0][0]+WINDOW)
            item=(now,utc(),ip,account,method,route,status,max(0,rx),max(0,tx),kind,target)
            self.events.append(item)
        if kind!='request':
            with self.history_lock:
                try:
                    with self.db() as db:
                        db.execute('INSERT INTO event(stamp,ip,account,method,route,status,rx,tx,kind,target) VALUES(?,?,?,?,?,?,?,?,?,?)',item[1:])
                        if now-self.last_prune>=60 or db.execute('SELECT max(id) FROM event').fetchone()[0]%1000==0: self.prune_db(db)
                    self.history_available=True
                except (OSError,sqlite3.Error):
                    self.dropped+=1; self.history_available=False
                    if self.dropped==1 or self.dropped%100==0: logging.getLogger('pcm.security').warning('Falha de gravação de evento de segurança; total %s.',self.dropped)
    def report(self,limit=200):
        with self.lock:
            now=self.clock(); self._prune(now)
            events=list(self.events)
            truncated=now<self.truncated_until
            blocked=[dict(ip=ip,seconds_remaining=int(until-now+1)) for ip,until in self.blocks.items()]
        last=[e for e in events if e[0]>now-60]; ips={e[2] for e in events}; users={e[3] for e in events if e[3]}
        failed=Counter(e[2] for e in last if e[9] in ('login_failed','login_block_created','login_limited','login_blocked'))
        groups={}
        buckets=[dict(seconds_ago=i*10,rx=0,tx=0) for i in range(WINDOW//10)]
        for event in events:
            bucket=buckets[int((now-event[0])//10)]
            bucket['rx']+=event[7];bucket['tx']+=event[8]
            if event[3]:
                row=groups.setdefault((event[3],event[2]),dict(account=event[3],ip=event[2],requests=0,last_seen=event[1]))
                row['requests']+=1;row['last_seen']=event[1]
        history=[]
        with self.history_lock:
            try:
                with self.db() as db:
                    if now-self.last_prune>=60: self.prune_db(db)
                    history=[dict(r) for r in db.execute('SELECT stamp,ip,account,method,route,status,rx,tx,kind,target FROM event ORDER BY id DESC LIMIT ?', (min(MAX_HISTORY,max(1,int(limit))),))]
                self.history_available=True
            except (OSError,sqlite3.Error): self.history_available=False
            available,dropped=self.history_available,self.dropped
        alerts=[dict(kind='login',ip=ip,count=n) for ip,n in failed.most_common(10) if n>=5]
        if len(last)>=600: alerts.append(dict(kind='volume',count=len(last)))
        if not available or dropped: alerts.append(dict(kind='history',count=dropped))
        return dict(sampled_at=utc(),window_seconds=WINDOW,requests_min=len(last),requests_5min=len(events),ips=len(ips),users=len(users),denied=sum(e[6] in (401,403,429) for e in events),rx_min=sum(e[7] for e in last),tx_min=sum(e[8] for e in last),buckets=list(reversed(buckets)),activity=sorted(groups.values(),key=lambda r:r['last_seen'],reverse=True)[:200],history=history,history_available=available,history_dropped=dropped,retention_days=RETENTION,history_limit=MAX_HISTORY,truncated=truncated,alerts=alerts,blocked=blocked,policy=dict(allowed_networks=[str(n) for n in self.networks],login_block_after=self.threshold,login_block_seconds=self.duration))
