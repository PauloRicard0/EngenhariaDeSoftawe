"""Short-lived, scoped state cache invalidated by committed business writes.

The revision is maintained in SQLite in the writer's transaction, including
other processes. Cached JSON is isolated per effective account and database.
The time bucket bounds aging of live time indicators to two seconds. A monotonic
deadline also expires retained entries when the civil clock is adjusted.
"""
from collections import OrderedDict
import hashlib
import json
import re
from threading import Lock
from time import monotonic

MAX_AGE_SECONDS = 2
# audit_event is a state source too: manual commitment causes are recorded only
# there. Relational projections are maintained by their source table triggers.
IGNORED = {'state_revision', 'session', 'schema_migration', 'sqlite_sequence'}


def install(db):
    db.execute('CREATE TABLE IF NOT EXISTS state_revision(id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL)')
    db.execute('INSERT OR IGNORE INTO state_revision VALUES(1,0)')
    names = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    for name in names:
        if name in IGNORED or name.startswith(('rel_', 'sqlite_', 'session_', 'login_', 'security_', 'paired_', 'recovery_', 'tv_')) or not re.fullmatch(r'[A-Za-z0-9_]+', name):
            continue
        for event in ('INSERT', 'UPDATE', 'DELETE'):
            db.execute(f'CREATE TRIGGER IF NOT EXISTS state_revision_{name}_{event.lower()} AFTER {event} ON "{name}" '
                       'BEGIN UPDATE state_revision SET revision=revision+1 WHERE id=1; END')


def key(db, user, observed):
    # The caller keeps this read snapshot open through authorization and building
    # the payload. One statement also keeps identity/revision coherent in isolation.
    identity, revision = db.execute('SELECT d.value,r.revision FROM database_identity d '
                                    'JOIN state_revision r ON r.id=d.id WHERE d.id=1').fetchone()
    access = {field: user[field] for field in ('name', 'role', 'permissions', 'scope', 'access', 'display') if field in user.keys()}
    scope = hashlib.sha256(json.dumps(access, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return identity, revision, scope, int(observed.timestamp()) // MAX_AGE_SECONDS


class StateCache:
    def __init__(self, limit=8, max_bytes=2_000_000, *, clock=monotonic):
        self.limit = limit
        self.max_bytes = max_bytes
        self.clock = clock
        self.values = OrderedDict()
        self.lock = Lock()
        self.hits = self.misses = 0

    def _expire(self):
        now = self.clock()
        for cache_key, (expires, _) in list(self.values.items()):
            if now >= expires:
                del self.values[cache_key]

    def get(self, cache_key):
        with self.lock:
            self._expire()
            entry = self.values.get(cache_key)
            if entry is None:
                self.misses += 1
                return None
            self.values.move_to_end(cache_key)
            self.hits += 1
            _, raw = entry
        return json.loads(raw)

    def put(self, cache_key, value):
        raw = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode()
        if len(raw) > self.max_bytes:
            return
        with self.lock:
            self._expire()
            self.values[cache_key] = (self.clock() + MAX_AGE_SECONDS, raw)
            self.values.move_to_end(cache_key)
            while len(self.values) > self.limit:
                self.values.popitem(last=False)

    def stats(self):
        with self.lock:
            self._expire()
            return dict(hits=self.hits, misses=self.misses, entries=len(self.values),
                        bytes=sum(len(raw) for _, raw in self.values.values()), max_age_seconds=MAX_AGE_SECONDS)
