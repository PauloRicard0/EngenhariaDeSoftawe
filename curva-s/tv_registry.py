"""Ephemeral authenticated TV presence and refresh requests. No remote execution."""
from collections import OrderedDict
from datetime import datetime, timezone
import hashlib
import re
import threading
import time
import secrets

class Registry:
    def __init__(self, clock=time.monotonic, limit=256):
        self.clock=clock;self.limit=limit;self.entries=OrderedDict();self.lock=threading.Lock()

    def prune(self, now):
        for key in list(self.entries):
            if now-self.entries[key]['seen']>3600: del self.entries[key]

    def heartbeat(self, token, user, role, tab, section, ack='', healthy=True):
        if not isinstance(tab,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{16,80}',tab): raise ValueError('Identificação da TV inválida.')
        if not isinstance(section,str) or len(section)>80: raise ValueError('Tela da TV inválida.')
        key=hashlib.sha256((token+'\0'+tab).encode()).hexdigest()[:32];now=self.clock()
        with self.lock:
            self.prune(now)
            old=self.entries.get(key,{})
            command=old.get('command','') if now-old.get('issued',0)<90 else ''
            if ack==command: command=''
            self.entries[key]={'id':key,'user':user,'role':role,'section':section,'seen':now,'stamp':datetime.now(timezone.utc).isoformat(),'healthy':healthy is True,'command':command,'issued':old.get('issued',0)}
            self.entries.move_to_end(key)
            while len(self.entries)>self.limit:self.entries.popitem(last=False)
            return {'command':command}

    def listing(self):
        now=self.clock()
        with self.lock:
            self.prune(now)
            return [{**{k:v for k,v in row.items() if k not in ('seen','issued','command')},'online':now-row['seen']<=45,'pending':bool(row['command'] and now-row['issued']<90)} for row in reversed(self.entries.values())]

    def refresh(self,key):
        now=self.clock()
        with self.lock:
            self.prune(now);row=self.entries.get(key)
            if not row or now-row['seen']>45:raise ValueError('TV desconectada. Aguarde novo sinal.')
            row['command']=secrets.token_hex(12);row['issued']=now
            return {'ok':True}
