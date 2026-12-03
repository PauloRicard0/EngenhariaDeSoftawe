"""Cálculo do planejamento em outro processo: mesmo resultado, progresso, cancelamento, falhas e retorno ao cálculo local."""
import http.client
import io
import json
import tempfile
import textwrap
import threading
import time
import unittest
from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import planning
import planning_process as pp
from app import API, Store, task_data, today
from motor import STATES, annual_calendar, schedule
from support import freeze_module

setUpModule, tearDownModule = freeze_module()
ROOT = Path(__file__).resolve().parents[1]


class Quiet(API):
    def log_message(self, *args):
        pass


def task(fleet, stage='1', **kwargs):
    return task_data(dict(fleet=fleet, stage=stage, equipment=fleet, group='Colheita', sector='Mecânica', backlog=40,
                          duration=4, crew=1) | {'class': 'Colhedoras'} | kwargs)


def resources():
    return dict(people=[dict(id='Ana', team='M'), dict(id='Bia', team='M'), dict(id='Caio', team='E')],
                teams=[dict(id='M', skills=['Mecânica', 'Lubrificação'], origin='Oficina', capacity=1),
                       dict(id='E', skills=['Elétrica'], capacity=1)],
                boxes=[dict(id='01', kind='Principal', classes=[], capacity=1), dict(id='02', kind='Pintura', classes=[], capacity=1)],
                loans=[])


def comparable(plan):
    """O plano sem o tempo de cálculo, que muda de uma execução para outra."""
    return json.loads(json.dumps({key: value for key, value in plan.items() if key != 'calculation'}, default=str))


def scenario(count=12):
    start = today() - timedelta(days=today().weekday() + 7)
    jobs = [task(str(number), group='AB'[number % 2], duration=2, earliest=str(start)) for number in range(count)]
    return jobs, start


class Messages(unittest.TestCase):
    def test_a_message_survives_the_round_trip(self):
        stream = io.BytesIO()
        for message in [('ready',), ('progress', 0.25), ('result', {'when': datetime(2026, 11, 26, 14), 'ids': {'a', 'b'}})]:
            pp.write_message(stream, message)
        stream.seek(0)
        self.assertEqual(pp.read_message(stream), ('ready',))
        self.assertEqual(pp.read_message(stream), ('progress', 0.25))
        self.assertEqual(pp.read_message(stream), ('result', {'when': datetime(2026, 11, 26, 14), 'ids': {'a', 'b'}}))
        self.assertIsNone(pp.read_message(stream))

    def test_a_truncated_stream_is_not_a_message(self):
        stream = io.BytesIO()
        pp.write_message(stream, ('result', list(range(1000))))
        for cut in (3, 12, len(stream.getvalue()) - 1):
            with self.subTest(cut=cut):
                self.assertIsNone(pp.read_message(io.BytesIO(stream.getvalue()[:cut])))

    def test_the_process_is_on_unless_switched_off(self):
        self.assertTrue(pp.enabled({}))
        self.assertTrue(pp.enabled({'PCM_PLANNING_PROCESS': '1'}))
        for value in ('0', 'off', 'FALSE', ' não '):
            with self.subTest(value=value):
                self.assertFalse(pp.enabled({'PCM_PLANNING_PROCESS': value}))

    def test_engine_errors_come_back_as_the_server_expects(self):
        self.assertIsInstance(pp.rebuild(('error', 'InterruptedError', '', '')), InterruptedError)
        self.assertIsInstance(pp.rebuild(('error', 'RecursionError', 'fundo', '')), RecursionError)
        # O servidor mostra só o texto; o de um KeyError já vem entre aspas.
        error = pp.rebuild(('error', 'KeyError', "'0|1'", ''))
        self.assertIsInstance(error, ValueError)
        self.assertEqual(str(error), "'0|1'")
        failure = pp.rebuild(('error', 'TypeError', 'Falha interna', 'Traceback...\nTypeError: x'))
        self.assertIsInstance(failure, pp.Failed)
        self.assertIn('TypeError: x', str(failure))


class Engine(unittest.TestCase):
    def arguments(self, count=12):
        jobs, start = scenario(count)
        return 'schedule', (jobs, resources(), annual_calendar(), start, start + timedelta(days=21)), \
            dict(allow_late=True, preparation=(), fleet_sequence=[str(n) for n in range(count)], fleet_weeks=None,
                 prioritize_box_release=False)

    def test_the_process_gives_the_same_plan_as_the_thread(self):
        kind, args, kwargs = self.arguments()
        expected = comparable(pp.local(kind, args, kwargs, lambda: False, lambda value: None))
        self.assertTrue(expected['rows'])
        seen = []
        actual = comparable(pp.run(kind, args, kwargs, lambda: False, seen.append))
        self.assertEqual(actual, expected)
        self.assertEqual(seen, sorted(seen))
        self.assertTrue(seen and 0 <= seen[0] <= seen[-1] <= 1)

    def test_a_replan_gives_the_same_plan_as_the_thread(self):
        jobs, start = scenario(6)
        original = schedule(jobs, resources(), annual_calendar(), start, start + timedelta(days=14))
        done = dict(status=STATES[2], pct=100, actual_start=str(start) + 'T07:30', actual_end=str(start) + 'T08:30')
        kwargs = dict(order=['5', '3', '1', '0', '2', '4'], preparation=(), allow_late=True, fleet_weeks=None,
                      prioritize_box_release=False, plan={**original, 'rows': original['rows']}, previous_plan=original,
                      actual={'0|1': done}, history={}, observed=datetime.combine(today(), datetime.min.time()), occupied={})
        expected = comparable(pp.local('replan', (), kwargs, lambda: False, lambda value: None))
        actual = comparable(pp.run('replan', (), kwargs, lambda: False, lambda value: None))
        self.assertEqual(actual, expected)
        self.assertEqual(actual['rows'][0]['id'][:1] in '0123456789', True)

    def test_cancelling_ends_the_process_quickly(self):
        kind, args, kwargs = self.arguments(count=60)
        stop, children = threading.Event(), []

        def progress(value):
            if value > 0.0:
                stop.set()

        began = time.monotonic()
        with self.assertRaises(InterruptedError):
            pp.run(kind, args, kwargs, stop.is_set, progress, started=children.append)
        self.assertLess(time.monotonic() - began, pp.STOP_WAIT + 5)
        self.assertIsNotNone(children[0].poll(), 'o processo de cálculo continuou vivo depois do cancelamento')

    def test_cancelling_before_the_first_message_also_works(self):
        kind, args, kwargs = self.arguments()
        children = []
        with self.assertRaises(InterruptedError):
            pp.run(kind, args, kwargs, lambda: True, lambda value: None, started=children.append)
        self.assertIsNotNone(children[0].poll())

    def test_an_unknown_kind_is_a_startup_problem_not_a_plan_error(self):
        with self.assertRaises(pp.Unavailable) as caught:
            pp.run('inexistente', (), {}, lambda: False, lambda value: None)
        self.assertIn('inexistente', str(caught.exception))


class Dead(unittest.TestCase):
    """Processos que não se comportam: o servidor tem de reagir sem travar."""
    def script(self, body):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / 'child.py'
        path.write_text(textwrap.dedent(f'''
            import os, sys
            sys.path.insert(0, {str(ROOT)!r})
            import planning_process as pp
            ''') + textwrap.dedent(body), encoding='utf-8')
        return patch.object(pp, 'SCRIPT', path)

    def test_dying_before_ready_is_unavailable(self):
        with self.script('sys.exit(3)'), self.assertRaises(pp.Unavailable):
            pp.run('schedule', (), {}, lambda: False, lambda value: None)

    def test_dying_after_ready_is_a_failure(self):
        body = 'pp.read_message(sys.stdin.buffer); pp.write_message(sys.stdout.buffer, ("ready",)); print("sem memória", file=sys.stderr); sys.stderr.flush(); os._exit(9)'
        with self.script(body), self.assertRaises(pp.Failed) as caught:
            pp.run('schedule', (), {}, lambda: False, lambda value: None)
        self.assertIn('código 9', str(caught.exception))
        self.assertIn('sem memória', str(caught.exception))

    def test_a_missing_interpreter_is_unavailable(self):
        with patch.object(pp.sys, 'executable', str(ROOT / 'nao-existe' / 'python')), self.assertRaises(pp.Unavailable):
            pp.run('schedule', (), {}, lambda: False, lambda value: None)

    def test_a_stray_print_in_the_engine_does_not_corrupt_the_channel(self):
        # Roda o `main` de verdade (protocolo, prioridade, vigia da entrada) com um motor de mentira que imprime.
        body = """
def calculation(kind):
    def work(args, kwargs, cancelled, progress):
        print("texto solto no meio do cálculo")
        progress(0.5)
        return {"ok": kind}
    return work
pp.calculation = calculation
os._exit(pp.main())
"""
        seen = []
        with self.script(body):
            self.assertEqual(pp.run('schedule', (), {}, lambda: False, seen.append), {'ok': 'schedule'})
        self.assertEqual(seen, [0.5])

    def test_an_engine_that_raises_is_reported_with_its_traceback(self):
        body = """
def calculation(kind):
    def work(args, kwargs, cancelled, progress):
        raise ZeroDivisionError("divisão")
    return work
pp.calculation = calculation
os._exit(pp.main())
"""
        with self.script(body), self.assertRaises(pp.Failed) as caught:
            pp.run('schedule', (), {}, lambda: False, lambda value: None)
        self.assertIn('ZeroDivisionError', str(caught.exception))
        self.assertIn('Traceback', str(caught.exception))

    def test_a_value_error_in_the_engine_reaches_the_server_as_a_value_error(self):
        body = """
def calculation(kind):
    def work(args, kwargs, cancelled, progress):
        raise ValueError("Frota sem etapas.")
    return work
pp.calculation = calculation
os._exit(pp.main())
"""
        with self.script(body), self.assertRaisesRegex(ValueError, '^Frota sem etapas.$'):
            pp.run('schedule', (), {}, lambda: False, lambda value: None)


class Worker(unittest.TestCase):
    def test_without_the_process_the_calculation_stays_in_the_thread(self):
        worker = planning.SimulationWorker(object())
        self.assertFalse(worker.process)
        with patch.object(pp, 'run', side_effect=AssertionError('não deveria usar o processo')), \
                patch.object(pp, 'local', return_value='plano') as local:
            self.assertEqual(worker.calculate('schedule', (1,), {}, lambda: False, lambda v: None), 'plano')
        local.assert_called_once()

    def test_an_unavailable_process_falls_back_to_the_thread_and_stays_there(self):
        worker = planning.SimulationWorker(object(), process=True)
        with patch.object(pp, 'run', side_effect=pp.Unavailable('Sem processo.')) as run, \
                patch.object(pp, 'local', return_value='plano') as local, self.assertLogs(level='WARNING') as logged:
            self.assertEqual(worker.calculate('schedule', (), {}, lambda: False, lambda v: None), 'plano')
            self.assertEqual(worker.calculate('schedule', (), {}, lambda: False, lambda v: None), 'plano')
        self.assertFalse(worker.process)
        self.assertEqual((run.call_count, local.call_count), (1, 2))
        self.assertIn('Sem processo.', logged.output[0])

    def test_a_failure_in_the_process_is_not_hidden_by_a_second_attempt(self):
        worker = planning.SimulationWorker(object(), process=True)
        with patch.object(pp, 'run', side_effect=pp.Failed('morreu')), patch.object(pp, 'local') as local:
            with self.assertRaises(pp.Failed):
                worker.calculate('schedule', (), {}, lambda: False, lambda v: None)
        local.assert_not_called()
        self.assertTrue(worker.process)


class Server(unittest.TestCase):
    """O fluxo completo pela API (gerar, reordenar e ler o cenário) dá o mesmo resultado nos dois modos."""
    def start(self, process):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        store = Store(Path(folder.name) / 'p.sqlite3')
        store.user('admin', 'admin-pass-2026', 'administrador')
        server = ThreadingHTTPServer(('127.0.0.1', 0), Quiet)
        server.store, server.secure = store, False
        server.planning = planning.SimulationWorker(store, process=process)
        server.login_lock, server.attempts = threading.Lock(), {}
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.server, self.store = server, store
        self.cookie = None
        self.assertEqual(self.post('login', dict(user='admin', password='admin-pass-2026'))[0], 200)

    def post(self, route, payload=None):
        host, port = self.server.server_address
        connection = http.client.HTTPConnection(host, port, timeout=30)
        headers = {'Content-Type': 'application/json'}
        if self.cookie:
            headers['Cookie'] = self.cookie
        try:
            connection.request('GET' if payload is None else 'POST', '/api/' + route,
                               None if payload is None else json.dumps(payload), headers)
            response = connection.getresponse()
            if response.getheader('Set-Cookie'):
                self.cookie = response.getheader('Set-Cookie').split(';')[0]
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def flow(self, process):
        self.start(process)
        jobs, start = scenario(5)
        order = [row['fleet'] for row in jobs]
        res = resources()
        with self.store.db(True, actor='Preparação') as db:
            config, _ = self.store.config(db)
            config['resources'] = res
            db.execute('UPDATE settings SET data=?', (json.dumps(config),))
            for row in jobs:
                db.execute('INSERT INTO activity VALUES(?,?,?,?)', (row['id'], row['fleet'], row['stage'], json.dumps(row)))
            original = schedule(jobs, res, annual_calendar(), start, start + timedelta(days=14))
            original['fleet_sequence'] = order
            approved = planning.add_plan_version(db, original, 'Preparação', '2026-11-19T10:00:00Z')
        revision = self.post('state')[1]['revision']

        def ready(payload):
            code, job = self.post('simulation', payload)
            self.assertEqual(code, 200, job)
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                _, job = self.post('simulation', {'action': 'status'})
                if job['state'] not in planning.RUNNING:
                    break
                time.sleep(0.05)
            self.assertEqual(job['state'], 'ready', job)
            return job

        generated = ready({'ids': ['1|1', '2|1'], 'revision': revision})
        reordered = ready(dict(action='resequence', baseline=approved, revision=revision,
                               fleet_sequence=['4', '3', '2', '1', '0'], replace=generated['id']))
        return comparable(generated['result']), comparable(reordered['result'])

    def test_the_whole_flow_gives_the_same_result_in_both_modes(self):
        in_thread = self.flow(False)
        self.assertTrue(in_thread[0]['rows'] and in_thread[1]['rows'])
        in_process = self.flow(True)
        self.assertEqual(in_process, in_thread)

    def test_cancelling_a_running_process_leaves_a_cancelled_cenario(self):
        self.start(True)
        jobs, start = scenario(60)
        with self.store.db(True, actor='Preparação') as db:
            config, _ = self.store.config(db)
            config['resources'] = resources()
            db.execute('UPDATE settings SET data=?', (json.dumps(config),))
            for row in jobs:
                db.execute('INSERT INTO activity VALUES(?,?,?,?)', (row['id'], row['fleet'], row['stage'], json.dumps(row)))
        dates = dict(start=str(start), end=str(start + timedelta(days=60)))
        code, job = self.post('simulation', dates)
        self.assertEqual(code, 200, job)
        self.assertEqual(self.post('simulation', dict(action='cancel', id=job['id']))[0], 200)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            _, current = self.post('simulation', {'action': 'status'})
            if current['state'] not in planning.RUNNING:
                break
            time.sleep(0.05)
        self.assertEqual(current['state'], 'cancelled', current)
        deadline = time.monotonic() + 10
        while self.server.planning.active and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertEqual(self.server.planning.active, {})


if __name__ == '__main__':
    unittest.main()
