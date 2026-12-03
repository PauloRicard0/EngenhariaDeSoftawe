"""Bounded in-memory queue for opt-in physical report generation."""
from collections import deque
from dataclasses import dataclass
from logging import getLogger
from secrets import token_hex
from threading import Lock, Thread
from time import monotonic


class QueueFull(Exception):
    """Every available generation slot is in use."""


@dataclass
class Entry:
    id: str
    owner: tuple
    status: str = 'queued'
    error: str = ''
    result: tuple | None = None
    expires: float = 0

    def public(self):
        data = {'id': self.id, 'status': self.status}
        if self.error:
            data['error'] = self.error
        return data


class ReportJobs:
    def __init__(self, *, active_limit=3, retained_limit=12, ttl=900, clock=monotonic):
        self._lock = Lock()
        self._pending = deque()
        self._entries = {}
        self._active = 0
        self._worker = None
        self._active_limit = active_limit
        self._retained_limit = retained_limit
        self._ttl = ttl
        self._clock = clock

    def _prune(self):
        now = self._clock()
        for job in tuple(self._entries.values()):
            if job.expires and job.expires <= now:
                del self._entries[job.id]

    def submit(self, owner, render):
        with self._lock:
            self._prune()
            if self._active >= self._active_limit:
                raise QueueFull()
            if len(self._entries) >= self._retained_limit:
                oldest = next((job for job in self._entries.values() if job.expires), None)
                if oldest is None:
                    raise QueueFull()
                del self._entries[oldest.id]
            job = Entry(token_hex(16), owner)
            self._entries[job.id] = job
            self._pending.append((job, render))
            self._active += 1
            if self._worker is None:
                self._worker = Thread(target=self._run, name='pcm-report-jobs', daemon=True)
                try:
                    self._worker.start()
                except RuntimeError as exc:
                    self._worker = None
                    self._active -= 1
                    self._pending.pop()
                    del self._entries[job.id]
                    raise QueueFull() from exc
            return job.public()

    def read(self, job_id, owner):
        """Return immutable response data only to the original authorized session."""
        with self._lock:
            self._prune()
            job = self._entries.get(job_id)
            if job is None or job.owner != owner:
                return None
            return job.public(), job.result

    def _run(self):
        while True:
            with self._lock:
                if not self._pending:
                    self._worker = None
                    return
                job, render = self._pending.popleft()
                job.status = 'running'
            status, error, result = 'ready', '', None
            try:
                result = render()
            except (ValueError, PermissionError) as exc:
                status, error = 'failed', str(exc)
            except Exception:
                getLogger(__name__).exception('Falha na geração de relatório em segundo plano.')
                status, error = 'failed', 'Não foi possível gerar o relatório. Tente novamente.'
            with self._lock:
                job.status, job.error, job.result = status, error, result
                job.expires = self._clock() + self._ttl
                self._active -= 1


jobs = ReportJobs()
