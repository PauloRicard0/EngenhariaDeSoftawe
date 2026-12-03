"""Central work shifts, explicit legacy adoption and coupled catalogue concurrency."""
from copy import deepcopy
from datetime import datetime
import tempfile
import unittest
from pathlib import Path

import config_package
import config_sections
import motor
import operational_calendar
import planning
import shift_catalog
import standards
from app import (equipment_data, structure_data, task_data, validate_config,
                 validate_structure_dependencies)
from storage import Store, encode
from test_curva import resources


PERIODS = [['06:00', '12:00'], ['13:00', '18:00']]


def sample():
    config = dict(calendar=motor.annual_calendar(), resources=resources(),
                  shift_catalog=[dict(id='shift_adm', name='ADM', periods=deepcopy(PERIODS), active=True)])
    for person in config['resources']['people'][:2]:
        person['shift_id'] = 'shift_adm'
    return config


class CentralShifts(unittest.TestCase):
    def test_people_share_authoritative_shift_without_shared_mutable_lists(self):
        config = sample()
        config['resources']['people'][0]['shifts'] = [['01:00', '02:00']]
        original = deepcopy(config)
        result = shift_catalog.prepare_config(config, {})
        first, second = result['resources']['people'][:2]
        self.assertEqual(first['shifts'], PERIODS)
        self.assertEqual(second['shifts'], PERIODS)
        self.assertEqual(config, original)
        first['shifts'][0][0] = '07:00'
        self.assertEqual(second['shifts'], PERIODS)
        self.assertEqual(result['shift_catalog'][0]['periods'], PERIODS)
        normalized = standards.normalize_resources(result['resources'])
        self.assertEqual(normalized['people'][0]['shift_id'], 'shift_adm')

    def test_catalogue_timing_edit_updates_both_people_and_preserves_snapshots(self):
        before = shift_catalog.prepare_config(sample(), {})
        stage = dict(people=['Ana', 'Bia'], box='01', start='2026-12-02T06:00', end='2026-12-02T07:00',
                     actual_start='2026-12-02T06:00', actual_end='2026-12-02T07:00', status='Encerrada')
        operational_calendar.capture(stage, before, stage['actual_start'])
        saved_stage = deepcopy(stage)
        changed = deepcopy(before)
        changed['shift_catalog'][0]['periods'] = [['07:00', '11:00'], ['12:00', '17:00']]
        after = shift_catalog.prepare_config(changed, before)
        self.assertTrue(all(p['shifts']==changed['shift_catalog'][0]['periods'] for p in after['resources']['people'][:2]))
        self.assertEqual([list(w) for w in motor.crew_calendar(before, ['Ana', 'Bia'])['shifts']], PERIODS)
        self.assertEqual([list(w) for w in motor.crew_calendar(after, ['Ana', 'Bia'])['shifts']], changed['shift_catalog'][0]['periods'])
        self.assertEqual(before['resources']['people'][0]['shifts'], PERIODS)
        measured = operational_calendar.metrics(stage, after, datetime(2026, 12, 2, 8))
        self.assertEqual(measured['actual_working_hours'], 1)
        self.assertEqual(stage, saved_stage)

    def test_linking_existing_periods_does_not_mark_the_approved_plan_as_outdated(self):
        legacy = sample()
        for person in legacy['resources']['people'][:2]:
            person.pop('shift_id')
            person['shifts'] = deepcopy(PERIODS)
        baseline = dict(resources=deepcopy(legacy['resources']))
        requested = deepcopy(legacy)
        for person in requested['resources']['people'][:2]:
            person['shift_id'] = 'shift_adm'
        linked = shift_catalog.prepare_config(requested, legacy)
        self.assertFalse(planning.resources_changed(baseline, linked['resources']))
        requested['shift_catalog'][0]['periods'] = [['08:00', '12:00']]
        changed = shift_catalog.prepare_config(requested, linked)
        self.assertTrue(planning.resources_changed(baseline, changed['resources']))
        self.assertEqual(baseline['resources']['people'][0]['shifts'], PERIODS)

    def test_renaming_catalogue_does_not_change_resource_timing(self):
        before = shift_catalog.prepare_config(sample(), {})
        changed = deepcopy(before)
        changed['shift_catalog'][0]['name'] = 'Turno administrativo'
        after = shift_catalog.prepare_config(changed, before)
        self.assertEqual(after['resources'], before['resources'])
        self.assertEqual(after['shift_catalog'][0]['id'], 'shift_adm')
        summary = shift_catalog.assignment_summary(after)[0]
        self.assertEqual((summary['assigned'], summary['hours']), (2, 11))
        self.assertEqual(summary['people'], ['Ana', 'Bia'])

    def test_deactivate_preserves_assignments_but_new_links_are_refused(self):
        before = shift_catalog.prepare_config(sample(), {})
        changed = deepcopy(before)
        changed['shift_catalog'][0]['active'] = False
        after = shift_catalog.prepare_config(changed, before)
        self.assertEqual(after['resources'], before['resources'])
        changed['resources']['people'][2]['shift_id'] = 'shift_adm'
        with self.assertRaisesRegex(ValueError, 'inativo'):
            shift_catalog.prepare_config(changed, before)
        imported = shift_catalog.prepare_config(changed, before, importing=True)
        self.assertEqual(imported['resources']['people'][2]['shifts'], PERIODS)

    def test_deleting_linked_shift_requires_explicit_unlink_first(self):
        before = shift_catalog.prepare_config(sample(), {})
        changed = deepcopy(before)
        changed['shift_catalog'] = []
        with self.assertRaisesRegex(ValueError, 'vinculado'):
            shift_catalog.prepare_config(changed, before)
        for person in changed['resources']['people'][:2]:
            person['shift_id'] = ''
        after = shift_catalog.prepare_config(changed, before)
        for person in after['resources']['people']:
            self.assertNotIn('shift_id', person)
            self.assertNotIn('shifts', person)

    def test_older_client_omission_preserves_link_and_explicit_blank_uses_office(self):
        before = shift_catalog.prepare_config(sample(), {})
        old_client = deepcopy(before)
        old_client.pop('shift_catalog')
        old_client['resources']['people'][0].pop('shift_id')
        old_client['resources']['people'][0]['shifts'] = [['09:00', '10:00']]
        after = shift_catalog.prepare_config(old_client, before)
        self.assertEqual(after['resources']['people'][0]['shifts'], PERIODS)
        self.assertEqual(after['resources']['people'][0]['shift_id'], 'shift_adm')
        old_client['resources']['people'][0]['shift_id'] = ''
        after = shift_catalog.prepare_config(old_client, before)
        self.assertNotIn('shifts', after['resources']['people'][0])
        self.assertEqual(motor.crew_calendar(after, ['Ana'])['shifts'], before['calendar']['shifts'])

    def test_legacy_groups_are_read_only_and_do_not_change_scale_or_cycles(self):
        legacy = dict(calendar=motor.annual_calendar(), resources=resources())
        for i, person in enumerate(legacy['resources']['people'][:2]):
            person.update(shifts=deepcopy(PERIODS), scale='5x1', cycle_start=f'2026-12-0{i+1}')
        before = deepcopy(legacy)
        groups = shift_catalog.legacy_groups(legacy)
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]['people'], ['Ana', 'Bia'])
        self.assertEqual(shift_catalog.prepare_config(legacy, before), before)
        self.assertEqual(legacy, before)
        converted = deepcopy(legacy)
        converted['shift_catalog'] = [dict(id='saved_shift', name='Jornada existente', periods=groups[0]['periods'], active=True)]
        for person in converted['resources']['people'][:2]:
            person['shift_id'] = 'saved_shift'
        after = shift_catalog.prepare_config(converted, legacy)
        for i, person in enumerate(after['resources']['people'][:2]):
            self.assertEqual(person['shifts'], PERIODS)
            self.assertEqual((person['scale'], person['cycle_start']), ('5x1', f'2026-12-0{i+1}'))

    def test_invalid_periods_duplicates_unknown_links_and_identifier_are_refused(self):
        for value in ([], [['18:00','18:00']], [['08:00','12:00'],['11:00','15:00']],
                      [['02:00','07:00'],['22:00','06:00']], [['13:00','17:00'],['08:00','12:00']],
                      [['24:00','01:00']], [['23:00','24:01']], None, True):
            with self.subTest(periods=value), self.assertRaises(ValueError):
                shift_catalog.normalize_catalog([dict(id='a', name='A', periods=value)])
        rows = [dict(id='a', name='Adm', periods=PERIODS), dict(id='b', name='ADM', periods=PERIODS)]
        with self.assertRaisesRegex(ValueError, 'nome diferente'):
            shift_catalog.normalize_catalog(rows)
        rows[1].update(id='a', name='B')
        with self.assertRaisesRegex(ValueError, 'repetido'):
            shift_catalog.normalize_catalog(rows)
        bad = sample()
        bad['resources']['people'][0]['shift_id'] = 'missing'
        with self.assertRaises(ValueError):
            shift_catalog.prepare_config(bad, {})
        for value in ('../escape', 'x'*81, 10, None):
            with self.subTest(identifier=value), self.assertRaises(ValueError):
                shift_catalog.identifier(value)

    def test_overnight_and_full_day_periods_use_exact_durations(self):
        config = sample()
        config['shift_catalog'] = [dict(id='shift_adm', name='Noite', periods='22h às 6h'),
                                   dict(id='all',name='Dia inteiro',periods=[['00:00','24:00']])]
        result = shift_catalog.prepare_config(config)
        self.assertEqual(result['resources']['people'][0]['shifts'],[['22:00','06:00']])
        self.assertEqual(standards.normalize_resources(result['resources'])['people'][0]['shifts'],[['22:00','06:00']])
        self.assertEqual([item['hours'] for item in shift_catalog.assignment_summary(result)],[8,24])
        self.assertEqual(shift_catalog.normalize_periods([['06:00','22:00'],['22:00','06:00']]),
                         [['06:00','22:00'],['22:00','06:00']])

    def test_office_24h_is_an_explicit_optional_flag(self):
        original=sample()
        unchanged=deepcopy(original)
        unchanged['calendar']['open_24h']=False
        self.assertEqual(standards.normalize_calendar(unchanged['calendar']),original['calendar'])
        self.assertFalse(operational_calendar.execution_calendar_changed(original,unchanged))
        unchanged['calendar']['open_24h']=True
        self.assertTrue(operational_calendar.execution_calendar_changed(original,unchanged))
        self.assertEqual(standards.normalize_calendar(unchanged['calendar'])['shifts'], original['calendar']['shifts'])

    def test_new_catalogue_identifiers_can_be_generated_and_period_text_normalized(self):
        result = shift_catalog.normalize_catalog([dict(name='Turno A', periods='6h às 12h\n13h às 18h')])
        self.assertTrue(result[0]['id'].startswith('shift_'))
        self.assertEqual(result[0]['periods'], PERIODS)
        self.assertEqual(shift_catalog.normalize_catalog(result), result)

    def test_roster_template_supplies_scale_and_each_person_keeps_their_start_date(self):
        proposed = sample()
        proposed['shift_catalog'][0]['scale'] = '5 × 1'
        first, second = proposed['resources']['people'][:2]
        first.update(scale='5x2', cycle_start='2026-11-23')
        second['cycle_start'] = '2026-11-25'
        saved = shift_catalog.prepare_config(proposed)
        roster = saved['resources']['people'][:2]
        self.assertEqual(saved['shift_catalog'][0]['scale'], '5x1')
        self.assertEqual([(p['scale'], p['cycle_start']) for p in roster],
                         [('5x1', '2026-11-23'), ('5x1', '2026-11-25')])
        edited = deepcopy(saved)
        edited['shift_catalog'][0].pop('scale')
        self.assertEqual(shift_catalog.prepare_config(edited, saved), saved)
        edited['shift_catalog'][0]['scale'] = ''
        removed = shift_catalog.prepare_config(edited, saved)
        self.assertNotIn('scale', removed['shift_catalog'][0])
        self.assertEqual(removed['resources'], saved['resources'])
        second['cycle_start'] = ''
        with self.assertRaisesRegex(ValueError, 'início do ciclo.*Bia'):
            shift_catalog.prepare_config(proposed)

    def test_concurrent_people_and_catalogue_edits_conflict_without_merging_extra_fields(self):
        before = shift_catalog.prepare_config(sample(), {})
        base = config_sections.fingerprints(before)
        current = deepcopy(before)
        current['shift_catalog'][0]['periods'] = [['08:00', '12:00']]
        self.assertEqual(config_sections.stale_sections(current, ['people'], base), ['shifts'])
        current = deepcopy(before)
        current['resources']['people'].append(dict(id='Novo', team='M'))
        self.assertEqual(config_sections.stale_sections(current, ['shifts'], base), ['people'])
        edited = deepcopy(before)
        edited['shift_catalog'][0]['name'] = 'Alteração indevida fora da seção'
        edited['resources']['people'][0]['name'] = 'Ana Maria'
        merged = config_sections.merge(current, edited, ['people'])
        self.assertEqual(merged['shift_catalog'], current['shift_catalog'])
        self.assertEqual(merged['resources']['people'][0]['name'], 'Ana Maria')
        shifted = config_sections.merge(current, edited, ['shifts'])
        self.assertEqual(shifted['resources']['people'], current['resources']['people'])
        self.assertEqual(shifted['shift_catalog'], edited['shift_catalog'])

    def test_configuration_export_and_import_preserve_ids_materialized_periods_and_inactive_links(self):
        validators = (validate_config, structure_data, validate_structure_dependencies, task_data, equipment_data)
        with tempfile.TemporaryDirectory() as folder:
            first, second = [Store(Path(folder)/name) for name in ('source.sqlite3', 'target.sqlite3')]
            with first.db(True) as db:
                current, _ = first.config(db)
                populated = shift_catalog.prepare_config({**current, **sample()}, current)
                populated['shift_catalog'][0]['active'] = False
                db.execute('UPDATE settings SET data=? WHERE id=1', (encode(populated),))
                exported = config_package.export(db, first, 'test')
            with second.db(True) as db:
                preview, changes = config_package.review(db, second, exported, validators, {}, '2026-12-02')
                self.assertTrue(preview['changed'])
                config_package.apply(db, changes)
                imported, _ = second.config(db)
                self.assertEqual(imported['shift_catalog'], populated['shift_catalog'])
                self.assertEqual(imported['resources']['people'], populated['resources']['people'])
                self.assertEqual(config_package.export(db, second, 'again')['checksum'], exported['checksum'])


if __name__ == '__main__':
    unittest.main()
