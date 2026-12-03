"""Opt-in incremental state response. Stores only field hashes, never credentials or state values."""
from collections import OrderedDict
import hashlib
import json
import threading

class DeltaCache:
    def __init__(self, limit=128):
        self.limit=limit
        self.entries=OrderedDict()
        self.lock=threading.Lock()

    def envelope(self,session,state,base):
        # Caller authenticates and scopes the state BEFORE invoking this function.
        key=hashlib.sha256(session.encode()).hexdigest()
        hashes={k:hashlib.sha256(json.dumps(v,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(',',':')).encode()).hexdigest() for k,v in state.items()}
        tag=hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
        with self.lock:
            previous=self.entries.get(key)
            self.entries[key]=(tag,hashes)
            self.entries.move_to_end(key)
            while len(self.entries)>self.limit: self.entries.popitem(last=False)
        if not previous or previous[0]!=base:
            return {'pcm_delta':1,'tag':tag,'state':state}
        old=previous[1]
        return {'pcm_delta':1,'tag':tag,'base':base,'changes':{k:v for k,v in state.items() if old.get(k)!=hashes[k]},'removed':[k for k in old if k not in hashes]}
