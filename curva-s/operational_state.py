"""Read-side cache and least-privilege presentation for operational state."""
from copy import deepcopy
from threading import Lock


class ProjectionCache:
    """Cache only immutable read snapshots, not validation or write operations."""
    def __init__(self):
        self.lock=Lock()
        self.key=None
        self.value=None

    def get(self, store, db, revision, baseline, observed, build):
        # Every audited operation invalidates the cache; revision and actual/order
        # versions cover legacy imports and writes that bypass audit events.
        serials=tuple(db.execute(sql).fetchone()[0] for sql in (
            'SELECT COALESCE(MAX(id),0) FROM audit_event',
            'SELECT COALESCE(SUM(version),0) FROM actual',
            'SELECT COALESCE(SUM(version),0) FROM routine_order',
            'SELECT COALESCE(MAX(id),0) FROM location'))
        key=(store.identity(db),revision,baseline,observed.isoformat(timespec='minutes'),serials)
        with self.lock:
            if self.key!=key:
                self.value=deepcopy(build())
                self.key=key
            # Capture the immutable cached snapshot under lock, but copy per client
            # outside it. A replacement by another thread cannot mutate this object.
            snapshot=self.value
        return deepcopy(snapshot)


def baseline_reference(base):
    """Keep dates, physical weights and team-level plan; omit named assignments.

    This intentionally does not claim the aggregate approved plan is confidential:
    physical comparison and authorized dashboards still need it.
    """
    if not base:return base
    plan=base['plan']
    rows=[{**r,'people':[], 'crew':r.get('crew',len(r.get('people',[])))} for r in plan.get('rows',[])]
    return {**base,'plan':{**plan,'rows':rows}}
