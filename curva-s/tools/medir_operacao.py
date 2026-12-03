#!/usr/bin/env python3
"""Mede leitura e gravação HTTP numa base sintética, sem abrir dados da oficina.

python tools/medir_operacao.py --frotas 48 --etapas 6 --clientes 4 --pedidos 12 \
    --saida docs/resultados/MEDICAO_OPERACAO.json

`--projeto` permite repetir exatamente o mesmo ensaio sobre outra cópia do código.
Os resultados são uma amostra local, não uma certificação de capacidade de usuários.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import gzip
import hashlib
import http.cookiejar
import json
import math
from pathlib import Path
import platform
import secrets
import statistics
import sys
import tempfile
import threading
import time
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener


def summarize(samples):
    values = sorted(item['milliseconds'] for item in samples)
    statuses = {}
    for item in samples:
        key = str(item['status'])
        statuses[key] = statuses.get(key, 0) + 1
    return dict(requests=len(samples), statuses=statuses,
                mean_ms=round(statistics.mean(values), 2) if values else None,
                p50_ms=round(statistics.median(values), 2) if values else None,
                p95_ms=round(values[math.ceil(.95 * len(values)) - 1], 2) if values else None,
                max_ms=round(max(values), 2) if values else None,
                received_bytes=sum(item['wire_bytes'] for item in samples),
                decoded_bytes=sum(item['json_bytes'] for item in samples))


def seed(store, fleets, stages, reference):
    """Stable synthetic workload: approved forecast, closed preparation, open work."""
    from app import task_data
    from storage import encode
    import planning
    tasks, rows = [], []
    start = datetime.fromisoformat(reference + 'T07:30') + timedelta(days=14)
    with store.db(True, actor='Ensaio sintético') as db:
        config, _ = store.config(db)
        config['equipment'] = [dict(fleet=f'QA-{i:04d}', equipment=f'Trator sintético {i}',
                                   group='Grupo A' if i % 2 else 'Grupo B', **{'class': 'Trator'})
                               for i in range(fleets)]
        config['resources'] = dict(
            boxes=[dict(id=f'BOX-{i:02d}', name=f'Box {i}', kind='Principal',
                        classes=['Trator'], capacity=1) for i in range(8)],
            people=[dict(id=f'QA-P{i:02d}', name=f'Executante sintético {i}', team='QA-M')
                    for i in range(24)],
            teams=[dict(id='QA-M', skills=['Mecânica'], origin='Oficina', capacity=24)],
            absences=[])
        config['operational_agenda'] = dict(enabled=True, entries={})
        for i, equipment in enumerate(config['equipment']):
            for stage in range(1, stages + 1):
                task = task_data(dict(**equipment, stage=str(stage), sector='Mecânica',
                                     resource='' if stage == 1 else 'Principal',
                                     required_box='' if stage == 1 else f'BOX-{i % 8:02d}',
                                     backlog=2, duration=2, crew=1, os=str(10000 + i),
                                     deps=[f"{equipment['fleet']}|{stage - 1}"] if stage > 1 else []))
                tasks.append(task)
                begin = start + timedelta(days=i // 8 + stage)
                end = begin + timedelta(hours=2)
                a, b = begin.isoformat(timespec='minutes'), end.isoformat(timespec='minutes')
                rows.append(dict(**task, box='' if stage == 1 else f'BOX-{i % 8:02d}',
                                 people=[f'QA-P{i % 24:02d}'], team='QA-M', start=a, end=b,
                                 slots=[dict(start=a, end=b, weight=2, minutes=120)]))
                db.execute('INSERT INTO activity VALUES(?,?,?,?)',
                           (task['id'], task['fleet'], task['stage'], encode(task)))
                if stage == 1:
                    prior = (datetime.fromisoformat(reference) - timedelta(days=2)).date().isoformat()
                    db.execute('INSERT INTO actual VALUES(?,?,?)', (task['id'], 1, encode(dict(
                        status='Encerrada', pct=100, actual_start=prior + 'T07:30',
                        actual_end=prior + 'T09:30', people=[f'QA-P{i % 24:02d}'],
                        notes='Preparação sintética encerrada', author='Ensaio sintético'))))
        db.execute('UPDATE settings SET data=?,revision=1', (encode(config),))
        planning.add_plan_version(db, dict(rows=rows, stays=[], calendar=config['calendar'],
                                          resources=config['resources']),
                                  'Ensaio sintético', reference + 'T10:30:00Z')
    # Excludes random database/session identity, so comparisons can verify the same workload.
    return hashlib.sha256(json.dumps(dict(tasks=tasks, rows=rows, config=config),
                                     sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def run(args):
    project = args.projeto.resolve()
    if not (project / 'app.py').is_file() or not (project / 'release.json').is_file():
        raise ValueError('--projeto deve indicar a pasta codigo do PCM.')
    sys.path.insert(0, str(project))
    from app import API, BoundedServer
    from storage import Store
    import planning
    from release_fingerprint import fingerprint

    class Quiet(API):
        def log_message(self, *_args):
            pass

        def log_request(self, *_args, **_kwargs):
            pass

    password = secrets.token_urlsafe(24)
    with tempfile.TemporaryDirectory(prefix='pcm-medicao-') as temporary:
        store = Store(Path(temporary) / 'sintetico.sqlite3')
        dataset_hash = seed(store, args.frotas, args.etapas, args.referencia)
        with store.db() as db:
            approved_before = [tuple(row) for row in db.execute('SELECT id,approved,author,data FROM baseline')]
        for worker in range(args.clientes):
            store.user(f'ensaio-{worker}', password, 'encarregado', permissions=['edit'])
        server = BoundedServer(('127.0.0.1', 0), Quiet)
        server.store, server.secure, server.public_origin = store, False, None
        server.login_lock, server.attempts = threading.Lock(), {}
        server.planning = planning.SimulationWorker(store)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f'http://127.0.0.1:{server.server_port}'
        validators = {}

        def request(client, path, payload=None):
            started = time.perf_counter()
            headers = {'Content-Type': 'application/json', 'Accept-Encoding': 'gzip'}
            if args.condicional and path == '/api/state' and client in validators:
                headers['If-None-Match'] = validators[client]
            req = Request(url + path, data=json.dumps(payload).encode() if payload is not None else None,
                          headers=headers)
            try:
                response = client.open(req, timeout=60)
            except HTTPError as error:
                response = error
            with response:
                raw = response.read()
                body = gzip.decompress(raw) if response.headers.get('Content-Encoding') == 'gzip' else raw
                result = json.loads(body) if body else {}
                if path == '/api/state' and response.headers.get('ETag'):
                    validators[client] = response.headers['ETag']
                sample = dict(route=path, status=response.status,
                              milliseconds=(time.perf_counter() - started) * 1000,
                              wire_bytes=len(raw), json_bytes=len(body))
            if sample['status'] != 200 and not (args.condicional and path == '/api/state' and sample['status'] == 304):
                raise RuntimeError(f"Ensaio recusado: {path} HTTP {sample['status']}: {result.get('error', '')}")
            return sample, result

        clients = []
        try:
            for worker in range(args.clientes):
                client = build_opener(ProxyHandler({}), HTTPCookieProcessor(http.cookiejar.CookieJar()))
                request(client, '/api/login', dict(user=f'ensaio-{worker}', password=password))
                clients.append(client)
            # Cold read recorded separately; authentication is outside the measured workload.
            cold, _ = request(clients[0], '/api/state')
            for client in clients[1:]:
                request(client, '/api/state')
            phases = {}
            for mixed in (False, True):
                barrier = threading.Barrier(args.clientes)

                def worker(index):
                    client, samples, version = clients[index], [], 0
                    barrier.wait(timeout=30)
                    for number in range(args.pedidos):
                        if mixed and number % 4 == 0:
                            sample, _ = request(client, '/api/actual', dict(
                                id=f'QA-{index:04d}|{args.etapas}', version=version,
                                status='Não iniciada', pct=0,
                                notes=f'Conferência sintética {number}'))
                            version += 1
                        else:
                            sample, _ = request(client, '/api/state')
                        samples.append(sample)
                    return samples

                started = time.perf_counter()
                with ThreadPoolExecutor(max_workers=args.clientes) as pool:
                    samples = [item for batch in pool.map(worker, range(args.clientes)) for item in batch]
                elapsed = time.perf_counter() - started
                phases['leitura_e_gravacao' if mixed else 'leitura'] = dict(
                    **summarize(samples), elapsed_seconds=round(elapsed, 3),
                    requests_per_second=round(len(samples) / elapsed, 2),
                    routes={path: summarize([s for s in samples if s['route'] == path])
                            for path in sorted({s['route'] for s in samples})})
            with store.db() as db:
                saved = list(db.execute('SELECT id,version FROM actual WHERE id LIKE ?', (f'%|{args.etapas}',)))
                approved_after = [tuple(row) for row in db.execute('SELECT id,approved,author,data FROM baseline')]
                writes, baselines = len(saved), len(approved_after)
            expected_writes = args.clientes
            if (writes != expected_writes or approved_after != approved_before
                    or any(row['version'] != math.ceil(args.pedidos / 4) for row in saved)):
                raise RuntimeError('A amostra não conservou a baseline ou perdeu gravações confirmadas.')
            manifest = json.loads((project / 'release.json').read_text(encoding='utf-8'))
            return dict(version=manifest['version'], code=fingerprint(project),
                        measured_at=datetime.now(timezone.utc).isoformat(),
                        environment=dict(python=platform.python_version(), system=platform.system(),
                                         transport='HTTP loopback, gzip; sem navegador ou rede da oficina'),
                        workload=dict(fleets=args.frotas, stages_per_fleet=args.etapas,
                                      activities=args.frotas * args.etapas, clients=args.clientes,
                                      requests_per_client_per_phase=args.pedidos,
                                      conditional_reads=args.condicional,
                                      reference_date=args.referencia, dataset_sha256=dataset_hash),
                        cold_state=summarize([cold]), phases=phases,
                        integrity=dict(confirmed_records=writes, approved_plans=baselines),
                        monitor=server.monitor.snapshot(), state_cache=server.state_cache.stats(),
                        limitations=['Base sintética descartável; não representa volume, rede ou hardware corporativo.',
                                     'Não mede renderização, interação, TV/3D nem execução nativa em Windows.',
                                     'Amostra curta sem SLA de produção; repetir com carga representativa.'])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=10)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--projeto', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--frotas', type=int, default=48)
    parser.add_argument('--etapas', type=int, default=6)
    parser.add_argument('--clientes', type=int, default=4)
    parser.add_argument('--pedidos', type=int, default=12)
    parser.add_argument('--condicional', action='store_true', help='envia If-None-Match nas leituras de estado com ETag')
    parser.add_argument('--referencia', default='2026-12-02')
    parser.add_argument('--saida', type=Path, required=True)
    args = parser.parse_args(argv)
    if not (1 <= args.clientes <= 16 and args.clientes <= args.frotas <= 500
            and 2 <= args.etapas <= 20 and 4 <= args.pedidos <= 200):
        parser.error('Use 1–16 clientes, clientes ≤ frotas ≤ 500, 2–20 etapas e 4–200 pedidos.')
    try:
        datetime.strptime(args.referencia, '%Y-%m-%d')
        result = run(args)
        args.saida.parent.mkdir(parents=True, exist_ok=True)
        args.saida.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    except (ValueError, OSError, RuntimeError) as error:
        parser.exit(1, 'Medição não concluída: ' + str(error) + '\n')
    print(json.dumps(dict(version=result['version'], workload=result['workload'],
                          phases=result['phases'], output=str(args.saida)), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
