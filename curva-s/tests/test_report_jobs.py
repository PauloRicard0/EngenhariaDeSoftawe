"""The opt-in PDF worker preserves the synchronous report and authorization boundary."""
import json
import unittest
from threading import Event
from time import monotonic, sleep
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request

import report_jobs
from support import freeze_module
from test_scope import ScopeFixture

setUpModule, tearDownModule = freeze_module()


def wait_status(read, wanted):
    expires = monotonic() + 5
    while monotonic() < expires:
        result = read()
        if result['status'] in wanted:
            return result
        sleep(0.01)
    raise AssertionError('Relatório não chegou ao estado esperado.')


class ReportJobHttp(ScopeFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(report_jobs, 'jobs', report_jobs.ReportJobs()))
        state = self.request(self.admin, 'state')[1]
        self.options = dict(ids=['0|1'], cut=state['today'], snapshot=state['snapshot'],
                            filters={'group':'A'}, database_id=state['database_id'])

    def pdf(self, client, query='', payload=None):
        host, port = self.server.server_address
        request = Request(f'http://{host}:{port}/api/report.pdf{query}',
                          data=json.dumps(payload).encode() if payload is not None else None,
                          headers={'Content-Type':'application/json'})
        try:
            with client.open(request, timeout=10) as response:
                return response.status, response.read()
        except HTTPError as error:
            with error:
                return error.code, error.read()

    def test_async_pdf_is_identical_and_bound_to_session_and_database(self):
        code, body = self.pdf(self.admin, payload={**self.options, 'async':True})
        self.assertEqual(code, 202, body)
        job = json.loads(body)
        self.assertEqual(job['status'], 'queued')
        query = '?job='+job['id']

        def read():
            status, raw = self.pdf(self.admin, query)
            self.assertEqual(status, 200, raw)
            return json.loads(raw)

        ready = wait_status(read, {'ready','failed'})
        self.assertEqual(ready['status'], 'ready', ready)
        code, pdf = self.pdf(self.admin, query+'&download=1')
        self.assertEqual(code, 200)
        self.assertTrue(pdf.startswith(b'%PDF-1.4'))
        self.assertEqual(self.pdf(self.admin, payload=self.options), (200,pdf))
        self.assertEqual(self.pdf(self.login('admin'), query)[0], 404)
        self.assertEqual(self.pdf(self.login('livre'), query+'&download=1')[0], 404)
        limited = self.login('grupoa')
        self.assertEqual(self.pdf(limited, query)[0], 403)
        self.assertEqual(self.pdf(limited, payload={**self.options, 'async':True})[0], 403)
        with self.store.db(True, actor='Teste') as db:
            db.execute('UPDATE database_identity SET value=? WHERE id=1', ('outra-base',))
        self.assertEqual(self.pdf(self.admin, query+'&download=1')[0], 404)
        self.assertEqual(self.pdf(self.admin, payload={**self.options, 'async':True})[0], 409)

    def test_snapshot_error_surfaces_in_status_and_unready_download_has_no_pdf(self):
        code, body = self.pdf(self.admin, payload={**self.options, 'snapshot':[None,0], 'async':True})
        self.assertEqual(code, 202, body)
        query = '?job='+json.loads(body)['id']
        failed = wait_status(lambda:json.loads(self.pdf(self.admin,query)[1]), {'ready','failed'})
        self.assertEqual(failed['status'], 'failed')
        self.assertIn('Atualize a Curva S', failed['error'])
        self.assertEqual(self.pdf(self.admin, query+'&download=1')[0], 409)


class ReportJobCapacity(unittest.TestCase):
    def test_serial_queue_rejects_overflow_and_expires_completed_results(self):
        now = [0]
        jobs = report_jobs.ReportJobs(active_limit=2, retained_limit=2, ttl=30, clock=lambda:now[0])
        running, release = Event(), Event()
        owner = ('arquivo','base','conta','sessão')

        def render_first():
            running.set()
            if not release.wait(4):
                raise ValueError('Geração de teste sem liberação.')
            return '2026-11-26', b'primeiro'

        first = jobs.submit(owner, render_first)
        self.assertTrue(running.wait(3))
        try:
            second = jobs.submit(owner, lambda:('2026-11-26',b'segundo'))
            self.assertEqual(jobs.read(first['id'],owner)[0]['status'], 'running')
            self.assertEqual(jobs.read(second['id'],owner)[0]['status'], 'queued')
            self.assertIsNone(jobs.read(first['id'], ('outro proprietário',)))
            with self.assertRaises(report_jobs.QueueFull):
                jobs.submit(owner, lambda:None)
        finally:
            release.set()
        wait_status(lambda:jobs.read(second['id'],owner)[0], {'ready'})
        self.assertEqual(jobs.read(first['id'],owner)[1], ('2026-11-26',b'primeiro'))
        third = jobs.submit(owner, lambda:('2026-11-26',b'terceiro'))
        self.assertIsNone(jobs.read(first['id'],owner), 'A fila conserva somente os resultados mais recentes.')
        wait_status(lambda:jobs.read(third['id'],owner)[0], {'ready'})
        now[0] = 31
        self.assertIsNone(jobs.read(third['id'],owner))
