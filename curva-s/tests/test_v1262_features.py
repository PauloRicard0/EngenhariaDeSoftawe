"""12.6.2: dias sem execução, serviços em centro de custo e fonte automática da planilha de O.S."""
import tempfile
import threading
import unittest
import uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cost_center
import planning
import routine_maintenance as routine
import storage
from box_release import OFFICE_TZ


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = storage.Store(Path(self.tmp.name) / 'test.sqlite3')
        self.clock = datetime(2026, 11, 30, 8, 0, tzinfo=OFFICE_TZ)   # segunda-feira
        self.config = storage.default_config()
        self.config['calendar']['holidays'] = []
        self.config['equipment'] = [dict(fleet=f, equipment='Trator ' + f, group='Máquinas', **{'class': 'Trator'}) for f in ('A', 'B')]
        self.config['resources'] = {
            'boxes': [dict(id='M', name='Mecânica', kind='Principal', classes=['Trator'], capacity=2)],
            'people': [dict(id='P', name='Mecânico', team='T'), dict(id='Q', name='Mecânico 2', team='T'),
                       dict(id='S', name='Soldador', team='W'),
                       dict(id='F', name='Folguista', team='T', scale='5x1', cycle_start='2026-11-26')],
            'teams': [dict(id='T', origin='Mecânica', skills=['Mecânica'], capacity=3),
                      dict(id='W', origin='Solda', skills=['Solda'], capacity=1)],
            'absences': []}
        self.write_config()

    def write_config(self):
        with self.store.db(True) as db:
            self.identity = self.store.identity(db)
            db.execute('UPDATE settings SET data=?', (storage.encode(self.config),))

    def routine(self, people=('P',), start='2026-11-30T07:30', end='2026-11-30T11:30', fleet='A', **stage):
        p = dict(action='save', id=str(uuid.uuid4()), version=0, database_id=self.identity, fleet=fleet, type='Corretiva',
                 description='Teste', os='1', priority='Normal',
                 stages=[dict(name='Reparo', sector='Mecânica', box='M', people=list(people), start=start, end=end, **stage)])
        with self.store.db(True, actor='t') as db:
            return routine.save(self.store, db, p, 't', lambda *x: None, ['plan', 'edit'], self.clock)['order']

    def cc(self, action='cc_save', **payload):
        with self.store.db(True, actor='t') as db:
            return cost_center.save(self.store, db, dict(action=action, database_id=self.identity, **payload), 't', ['plan', 'edit'], self.clock)

    def service(self, people=('S',), start='2026-11-30T07:30', end='2026-11-30T11:30', sector='Solda', **stage):
        return self.cc(id=str(uuid.uuid4()), version=0, cost_center='4100', os='77', description='Portão da balança',
                       stages=[dict(name='Soldar portão', sector=sector, people=list(people), start=start, end=end, **stage)])['service']


class SkipDays(Base):
    def test_pause_frees_people_and_keeps_box(self):
        # Seg 07:30 a Qua 16:30 pulando a terça: duas janelas de dia, P livre na terça.
        o = self.routine(start='2026-11-30T07:30', end='2026-12-02T16:30', multi_shift=True, skip_days=['2026-12-01'])
        days = {w['start'][:10] for w in o['stages'][0]['planned_slots']}
        self.assertEqual(days, {'2026-11-30', '2026-12-02'})
        self.routine(people=('P',), start='2026-12-01T07:30', end='2026-12-01T11:30', fleet='B')  # P livre na terça
        with self.assertRaisesRegex(ValueError, 'Conflito de agenda'):
            self.routine(people=('P',), start='2026-12-02T07:30', end='2026-12-02T11:30', fleet='B')
        with self.store.db() as db:   # a frota segue reservada no box durante a pausa
            boxes = [r for r in routine.reservations(routine.listing(db)) if r[3] == 'M' and r[2] == 'A']
            self.assertEqual(boxes[0][1].date().isoformat(), '2026-12-02')

    def test_validation(self):
        for days, multi in ((['2026-11-30'], True), (['2026-12-05'], True), (['x'], True), (['2026-12-01'], False)):
            with self.assertRaises(ValueError):
                self.routine(start='2026-11-30T07:30', end='2026-12-02T16:30', multi_shift=multi, skip_days=days)

    def test_folga_of_executor(self):
        # F folga na terça (ciclo 5x1 a partir de 26/11 → 01/12 é folga). Sem pular, recusa; pulando, aceita.
        with self.assertRaisesRegex(ValueError, 'folga'):
            self.routine(people=('F',), start='2026-11-30T07:30', end='2026-12-03T16:30', multi_shift=True)
        self.routine(people=('F',), start='2026-11-30T07:30', end='2026-12-03T16:30', multi_shift=True, skip_days=['2026-12-01'])

    def test_backlog_skips_folga(self):
        off = routine.off_days(self.config, ['F'], True)
        w = routine.backlog_window(self.config['calendar'], '2026-11-30T07:30', 24, 1, off=off)
        self.assertEqual(w['skip_days'], ['2026-12-01'])
        self.assertTrue(w['multi_shift'])
        plain = routine.backlog_window(self.config['calendar'], '2026-11-30T07:30', 24, 1)
        self.assertLess(plain['end'], w['end'])


class CostCenter(Base):
    def setUp(self):
        super().setUp()
        self.cc('cc_center_save', code='4100', name='manutencao predial', area='Indústria')

    def test_catalog(self):
        r = self.cc('cc_center_import', text='código;nome;área\n4200;Fábrica de peças;Oficina\n4300;Apoio a industria')
        self.assertEqual(r['imported'], 2)
        names = {c['code']: c['name'] for c in r['cost_centers']}
        self.assertEqual(names['4100'], 'Manutenção Predial')
        self.assertEqual(names['4300'], 'Apoio a Indústria')
        with self.assertRaises(ValueError):
            self.cc('cc_center_save', code='x' * 40, name='Longo')
        self.service()
        with self.assertRaisesRegex(ValueError, 'arquivar'):
            self.cc('cc_center_archive', code='4100', archived=True)

    def test_service_blocks_people_both_ways(self):
        s = self.service(people=('P',), sector='Mecânica')
        self.assertEqual(len(s['stages'][0]['planned_slots']), 1)
        with self.assertRaisesRegex(ValueError, 'Conflito de agenda'):
            self.routine(people=('P',))
        self.routine(people=('Q',))
        with self.assertRaisesRegex(ValueError, 'frota A'):
            self.service(people=('Q',), sector='Mecânica')
        with self.store.db() as db:   # o planejamento da reforma também enxerga a ocupação
            self.assertTrue(any(r['fleet'] == 'CC 4100' and r['people'] == ['P'] for r in routine.planning_reservations(db, self.config)))

    def test_qualification_capacity_and_lifecycle(self):
        with self.assertRaisesRegex(ValueError, 'habilitados'):
            self.service(people=('P',), sector='Solda')
        s = self.service()
        with self.assertRaisesRegex(ValueError, 'Conflito'):
            self.service()
        with self.assertRaises(planning.Conflict):
            self.cc(id=s['id'], version=0, cost_center='4100', description='x', stages=[])
        s = self.cc('cc_start', id=s['id'], version=s['version'], stage=0)['service']
        self.assertEqual(s['stages'][0]['status'], 'Em andamento')
        s = self.cc('cc_progress', id=s['id'], version=s['version'], stage=0, pct=40)['service']
        s = self.cc('cc_finish', id=s['id'], version=s['version'], stage=0)['service']
        self.assertEqual(s['stages'][0]['pct'], 100)
        with self.store.db() as db:
            self.assertEqual(cost_center.reservations(db), [])
            entities = {r[0] for r in db.execute('SELECT entity FROM audit_event')}
            self.assertIn('Serviço em centro de custo', entities)
            self.assertIn('Centro de custo', entities)

    def test_permissions(self):
        with self.store.db(True) as db:
            with self.assertRaises(PermissionError):
                cost_center.save(self.store, db, dict(action='cc_center_save', code='1', name='A'), 't', ['edit'], self.clock)
            with self.assertRaises(PermissionError):
                cost_center.save(self.store, db, dict(action='cc_save'), 't', ['plan'], self.clock, restricted=True)


class Sources(unittest.TestCase):
    def setUp(self):
        import os
        from test_v1261_features import ROWS, workbook
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = storage.Store(Path(self.tmp.name) / 'pcm.sqlite3')
        self.file = Path(self.tmp.name) / 'OneDrive - Empresa' / 'dOrdemdeServiço.xlsx'
        self.file.parent.mkdir()
        self.rows, self.workbook = ROWS, workbook
        self.file.write_bytes(workbook(ROWS))
        old = os.environ.get('PCM_FONTE_HOSTS')
        os.environ['PCM_FONTE_HOSTS'] = '127.0.0.1'
        self.addCleanup(lambda: os.environ.__setitem__('PCM_FONTE_HOSTS', old) if old is not None else os.environ.pop('PCM_FONTE_HOSTS', None))

    def configure(self, **config):
        import data_sources
        with self.store.db(True) as db:
            return data_sources.save(db, 'os', {'enabled': True, 'interval': 15, **config})

    def count(self):
        with self.store.db() as db:
            return db.execute('SELECT count(*) FROM work_order').fetchone()[0]

    def test_source_run_reserves_one_job_and_keeps_finished_history(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        from unittest.mock import patch
        import data_sources
        self.configure(mode='folder',path=str(self.file))
        began,release=Event(),Event()
        def fetch(config,opener=None):
            began.set()
            self.assertTrue(release.wait(5))
            return self.file.read_bytes()
        with patch.object(data_sources,'fetch',side_effect=fetch) as download, ThreadPoolExecutor(max_workers=1) as group:
            first=group.submit(data_sources.run,self.store,'os')
            try:
                self.assertTrue(began.wait(5))
                concurrent=data_sources.run(self.store,'os',force=True)
                self.assertEqual(concurrent['result'],'running')
            finally:
                release.set()
            result=first.result(timeout=5)
            self.assertEqual(download.call_count,1)
        self.assertEqual((result['run_id'],result['result']),(concurrent['run_id'],'importado'))
        with self.store.db() as db:
            runs=data_sources.recent_runs(db)
            self.assertEqual([(run['id'],run['result']) for run in runs],[(result['run_id'],'importado')])
            self.assertTrue(runs[0]['finished'])
            self.assertNotIn('sheet',runs[0]['summary'])

    def test_source_recovers_interrupted_job_after_reopen(self):
        import data_sources
        self.configure(mode='folder',path=str(self.file))
        done=data_sources.run(self.store,'os')
        size=self.count()
        with self.store.db(True) as db:
            db.execute("INSERT INTO data_source_run(id,dataset,started,result) VALUES('old','os',?,'running')",
                       (done['started'],))
        data_sources.recover_interrupted(self.store)
        with self.store.db() as db:
            self.assertEqual(data_sources.listing(db)[0]['status']['result'],'interrompido')
            self.assertEqual({r['result'] for r in data_sources.recent_runs(db)},{'interrompido','importado'})
        self.assertEqual(self.count(),size)

    def test_folder_imports_only_when_changed(self):
        import data_sources
        self.configure(mode='folder', path=str(self.file))
        status = data_sources.run(self.store, 'os')
        self.assertEqual(status['result'], 'importado', status)
        first = self.count()
        self.assertGreater(first, 0)
        self.assertEqual(data_sources.run(self.store, 'os')['result'], 'sem alteração')
        self.file.write_bytes(self.workbook([*self.rows, ('99', '50', 'OFICINA CAMPO', 'MANUTENCAO CORRETIVA NAO PLANEJADA', 'X',
                                                           datetime(2026, 3, 9, 8), None, None, datetime(2026, 3, 9, 10), '')]))
        self.assertEqual(data_sources.run(self.store, 'os')['result'], 'importado')
        self.assertEqual(self.count(), first + 1)
        with self.store.db() as db:
            self.assertTrue(db.execute("SELECT count(*) FROM audit_event WHERE actor='Fonte automática'").fetchone()[0])
            item = data_sources.listing(db)[0]
            self.assertTrue(item['next'] > item['status']['checked'][:16])
        self.file.unlink()
        status = data_sources.run(self.store, 'os')
        self.assertEqual(status['result'], 'falha')
        self.assertIn('sincronizado', status['error'])

    def test_link_download_and_login_page(self):
        import data_sources
        body = {'data': self.workbook(self.rows)}

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                payload = body['data']
                self.send_response(200)
                self.send_header('Content-Length', str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *a):
                pass
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        self.configure(mode='link', url=f'http://127.0.0.1:{server.server_port}/arquivo.xlsx')
        self.assertEqual(data_sources.run(self.store, 'os')['result'], 'importado')
        body['data'] = b'<!DOCTYPE html><html>Entrar na Microsoft</html>'
        status = data_sources.run(self.store, 'os', force=True)
        self.assertEqual(status['result'], 'falha')
        self.assertIn('login', status['error'])

    def test_urls(self):
        import data_sources
        share = 'https://empresa-my.sharepoint.com/:x:/g/personal/paulo/EAbc123?e=XyZ'
        self.assertTrue(data_sources.direct_url(share).endswith('e=XyZ&download=1'))
        self.assertTrue(data_sources.direct_url('https://1drv.ms/x/s!Abc').startswith('https://api.onedrive.com/v1.0/shares/u!'))
        powerbi = 'https://empresa-my.sharepoint.com/personal/paulo/Documents/%C3%81rea/dOrdem.xlsx'
        with self.assertRaisesRegex(ValueError, 'Power BI'):
            data_sources.direct_url(powerbi)
        for bad in ('http://empresa.sharepoint.com/:x:/a', 'https://example.com/a.xlsx', 'file:///c:/a.xlsx'):
            with self.assertRaises(ValueError):
                data_sources.direct_url(bad)
        with self.assertRaises(ValueError):
            self.configure(mode='folder', path='C:/pasta/arquivo.csv')
        with self.assertRaises(ValueError):
            self.configure(mode='folder', path=str(self.file), interval=7)
