"""12.6 — regras de negócio: retirada pendente do box (R1), prazo nas metas, supervisor e réplica."""
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import corporate_server
import targets
import storage
from box_release import OFFICE_TZ, pending_exits
from motor import STATES
from support import freeze_module

setUpModule, tearDownModule = freeze_module()

LUB = dict(id='LUB', kind='Lubrificação', classes=[], capacity=3)
BOR = dict(id='BOR', kind='Borracharia', classes=[], capacity=1)
NOW = datetime(2026, 11, 18, 15, 0, tzinfo=OFFICE_TZ)


def job(fleet, stage, resource):
    return dict(fleet=fleet, stage=stage, id=f'{fleet}|{stage}', resource=resource, **{'class': 'C'})


def done(end):
    return dict(status=STATES[2], pct=100, actual_start='2026-11-18T08:00', actual_end=end)


class PendingExits(unittest.TestCase):
    def test_a_finished_visit_is_pending_with_hours_and_overdue_after_the_grace(self):
        tasks = [job('A', '1', 'Lubrificação'), job('A', '2', 'Principal')]
        positions = {'A': dict(fleet='A', box='LUB', stamp='2026-11-18T07:00:00-03:00')}
        found = pending_exits(tasks, {'A|1': done('2026-11-18T12:00')}, positions, [LUB], observed=NOW, grace_hours=4)
        self.assertEqual([(i['fleet'], i['box'], i['waiting_hours'], i['overdue']) for i in found], [('A', 'LUB', 3.0, False)])
        found = pending_exits(tasks, {'A|1': done('2026-11-18T10:00')}, positions, [LUB], observed=NOW, grace_hours=4)
        self.assertTrue(found[0]['overdue'])

    def test_a_fully_completed_fleet_in_an_unmapped_box_is_pending(self):
        tasks = [job('B', '1', 'Principal'), job('B', '2', 'Pintura')]
        positions = {'B': dict(fleet='B', box='BOR', stamp='2026-11-18T07:00:00-03:00')}
        actual = {'B|1': done('2026-11-18T09:00'), 'B|2': done('2026-11-18T11:00')}
        found = pending_exits(tasks, actual, positions, [BOR], observed=NOW)
        self.assertEqual([(i['fleet'], i['box'], i['activity']) for i in found], [('B', 'BOR', 'B|2')])
        self.assertEqual(pending_exits(tasks, {'B|1': done('2026-11-18T09:00')}, positions, [BOR], observed=NOW), [])

    def test_a_fleet_that_entered_after_finishing_everything_is_not_pending(self):
        tasks = [job('C', '1', 'Principal')]
        positions = {'C': dict(fleet='C', box='BOR', stamp='2026-11-18T13:00:00-03:00')}
        self.assertEqual(pending_exits(tasks, {'C|1': done('2026-11-18T09:00')}, positions, [BOR], observed=NOW), [])

    def test_the_grace_is_part_of_the_targets(self):
        self.assertEqual(targets.current({})['exit_grace_hours'], 4)
        base = dict(tolerance=dict(attention_pp=2, critical_pp=5), stale_hours=16, block_reasons=['A', 'B'])
        self.assertEqual(targets.normalize(base | dict(exit_grace_hours='8'))['exit_grace_hours'], 8)
        with self.assertRaises(ValueError):
            targets.normalize(base | dict(exit_grace_hours=0))


class Supervisor(unittest.TestCase):
    def test_old_crashes_do_not_accumulate(self):
        crashes = [0.0, 1000.0]
        self.assertFalse(corporate_server.crash_limit_reached(crashes, 3, 10, now=2000.0))
        self.assertEqual(crashes, [])
        crashes = [1900.0, 1950.0, 1990.0]
        self.assertTrue(corporate_server.crash_limit_reached(crashes, 3, 10, now=2000.0))

    def test_restart_waits_grow_inside_the_window(self):
        self.assertEqual(corporate_server.restart_delay([100.0], 10, now=101.0), 5)
        self.assertEqual(corporate_server.restart_delay([100.0, 150.0], 10, now=151.0), 30)
        self.assertEqual(corporate_server.restart_delay([90.0, 100.0, 150.0, 160.0], 10, now=161.0), 120)

    def test_the_child_log_is_rotated(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / 'child.log'
            log.write_bytes(b'x' * 20)
            corporate_server.rotate_child_log(log, limit=10)
            self.assertFalse(log.exists())
            self.assertEqual((Path(tmp) / 'child.log.1').read_bytes(), b'x' * 20)


class Replica(unittest.TestCase):
    def test_the_daily_replica_keeps_the_database_identity(self):
        from backup_schedule import daily_backup
        from storage import Store
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'dados').mkdir()
            store = Store(Path(tmp) / 'dados' / 'oficina.sqlite3')
            copy = daily_backup(store, (NOW - timedelta(days=0)).date(), replica=Path(tmp) / 'replica')
            import sqlite3
            ident = lambda path: sqlite3.connect(path).execute('SELECT value FROM database_identity').fetchone()[0]
            with store.db() as db:
                original = store.identity(db)
            self.assertEqual(ident(copy), original)
            self.assertEqual(ident(Path(tmp) / 'replica' / copy.name), original)


if __name__ == '__main__':
    unittest.main()


class BackupEngine(unittest.TestCase):
    def test_daily_retention_keeps_recent_weekly_and_monthly(self):
        import backup_engine
        from datetime import date
        names = [f'pcm-diario-{(date(2026, 11, 28) - timedelta(days=i)).strftime("%Y%m%d")}.sqlite3' for i in range(400)]
        keep = backup_engine.keep_daily(names, 14)
        self.assertTrue(all(name in keep for name in names[:14]))
        self.assertLessEqual(len(keep), 14 + 8 + 12)
        self.assertIn('pcm-diario-20260131.sqlite3', keep)          # último de janeiro
        self.assertNotIn('pcm-diario-20250101.sqlite3', keep)       # mais de 12 meses
        self.assertIn('outro.sqlite3', set(names + ['outro.sqlite3']) - keep)   # arquivos alheios nunca entram na conta

    def test_the_marker_changes_only_with_data_and_the_drill_records_its_result(self):
        import json as _json
        import backup_engine
        from storage import Store, copy_database, readonly
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = Store(root / 'oficina.sqlite3')
            first = backup_engine.changes_marker(store.path)
            self.assertEqual(first, backup_engine.changes_marker(store.path))
            store.user('admin', 'senha-forte-2026', 'administrador')
            self.assertNotEqual(first, backup_engine.changes_marker(store.path))
            folder = root / 'backups'; folder.mkdir()
            with readonly(store.path) as source:
                copy_database(source, folder / 'pcm-30min-20261128-1200.sqlite3')
            backup_engine.catalog_add(folder, folder / 'pcm-30min-20261128-1200.sqlite3', 'intervalo')
            self.assertEqual(backup_engine.catalog(folder)[0]['kind'], 'intervalo')
            status = root / 'drill.json'
            self.assertTrue(backup_engine.drill_due(status))
            result = backup_engine.restore_drill(folder, status)
            self.assertTrue(result['ok'], result)
            self.assertFalse(backup_engine.drill_due(status))
            self.assertTrue(_json.loads(status.read_text())['ok'])

    def test_an_old_schema_is_copied_before_migrating_in_place(self):
        import sqlite3
        from storage import Store
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'oficina.sqlite3'
            Store(path)
            with sqlite3.connect(path) as db:
                db.execute('PRAGMA user_version=15')
            Store(path)
            with sqlite3.connect(path) as db:
                source, target, snapshot = db.execute('SELECT source,target,snapshot FROM schema_migration').fetchone()
            self.assertEqual((source, target), (15, storage.SCHEMA_VERSION))
            self.assertTrue(Path(snapshot).is_file())


class Preflight(unittest.TestCase):
    def test_a_database_without_administrator_blocks_the_start_with_a_fix(self):
        import json as _json
        import preflight
        from storage import Store
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'dados').mkdir(); (root / 'replica').mkdir()
            previous_probe=root/'replica'/'.pcm-preflight'
            previous_probe.write_text('arquivo existente',encoding='utf-8')
            store = Store(root / 'dados' / 'oficina.sqlite3')
            config = root / 'corporate.json'
            config.write_text(_json.dumps(dict(db=str(store.path), mode='iis', origin='https://pcm.office.test', port=8099,
                                               replica=str(root / 'replica'), approved_by_it=True)))
            checks = preflight.run(config, port_probe=lambda host, port: True)
            blockers = preflight.blocking(checks)
            self.assertEqual([c['label'] for c in blockers], ['Existe ao menos um administrador'])
            self.assertIn('Contas de administrador', blockers[0]['fix'])
            self.assertIn('impedimento', preflight.summary(checks))
            self.assertEqual(previous_probe.read_text(encoding='utf-8'),'arquivo existente')
            self.assertEqual(list(previous_probe.parent.glob('.pcm-preflight-*')),[])
            store.user('admin', 'senha-forte-2026', 'administrador')
            checks = preflight.run(config, port_probe=lambda host, port: (host, port) != ('127.0.0.1', 8099))
            port_issue, = preflight.blocking(checks)
            self.assertEqual(port_issue['label'], 'Porta interna 8099 do PCM')
            self.assertIn('não identificou o serviço', port_issue['detail'])
            self.assertIn('Inicialização com Windows', port_issue['fix'])
            self.assertNotIn('PCM_Parar', port_issue['fix'])
            checks = preflight.run(config, running=True, port_probe=lambda *_: self.fail('Servidor ativo já identificado'))
            self.assertFalse(preflight.blocking(checks))
            invalid=_json.loads(config.read_text())
            config.write_text(_json.dumps({**invalid,'port':'8099','origin':'http://pcm.office.test'}))
            checks=preflight.run(config)
            self.assertEqual([c['label'] for c in preflight.blocking(checks)],['Hospedagem configurada'])
            admin = next(c for c in checks if c['label'] == 'Existe ao menos um administrador')
            self.assertEqual(admin['state'], 'warn')                     # um só administrador e sem códigos

    def test_a_missing_configuration_is_reported_not_raised(self):
        import preflight
        checks = preflight.run('/nao/existe/corporate.json')
        self.assertEqual(checks[-1]['state'], 'fail')

    def test_windows_json_encoding_and_invalid_config_shape(self):
        import preflight
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'corporate.json'
            path.write_text('{"approved_by_it": true}', encoding='utf-8-sig')
            self.assertEqual(preflight._read_json(path), {'approved_by_it': True})
            path.write_text('[]', encoding='utf-8')
            self.assertEqual(preflight.run(path)[-1]['label'], 'Configuração da instalação')


class FleetLabels(unittest.TestCase):
    def test_labels_link_to_the_fleet_and_refuse_foreign_origins(self):
        import fleet_labels
        result = fleet_labels.labels('https://pcm.maity.local:8081', ['QA-101'])
        self.assertEqual(result[0]['link'], 'https://pcm.maity.local:8081/mobile#frota=QA-101')
        self.assertTrue(result[0]['path'].startswith('M'))
        self.assertGreaterEqual(result[0]['size'], 29)
        with self.assertRaises(ValueError):
            fleet_labels.labels('javascript:alert(1)', ['QA-101'])
        with self.assertRaises(ValueError):
            fleet_labels.labels('https://pcm.local', ['QA-101'], allowed=lambda fleet: False)
