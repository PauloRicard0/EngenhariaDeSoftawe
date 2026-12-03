"""Real HTTP writes for shared shifts, concurrency and existing reservation review."""
from copy import deepcopy
from datetime import timedelta
from pathlib import Path
import tempfile
import unittest
from uuid import uuid4

import agenda_storage
from app import (save_excel_catalog, today, validate_config,
                 validate_structure_dependencies)
from excel_import import prepare_catalog, read_catalog
import motor
import planning
from recovery_check import content_hashes
import shift_catalog
from storage import Store, encode
from support import freeze_module
from test_curva import resources, task
from test_scope import ScopeFixture


setUpModule, tearDownModule = freeze_module()

NEW_PERIODS = [['06:00', '12:00'], ['13:00', '18:00']]


class ShiftCatalogueAPI(ScopeFixture, unittest.TestCase):
    def current(self):
        status, state = self.request(self.admin, 'state')
        self.assertEqual(status, 200, state)
        return state

    @staticmethod
    def person(config, ident):
        return next(person for person in config['resources']['people'] if person['id'] == ident)

    def save(self, before, edited, sections=None, *, client=None, confirm=False):
        payload = dict(revision=before['revision'], config=edited)
        if sections is not None:
            payload.update(sections=sections, base_sections=before['config_sections'])
        if confirm:
            payload['confirm_resource_review'] = True
        return self.request(client or self.admin, 'config', payload)

    def install_shift(self, people=('Ana', 'Bia')):
        state = self.current()
        edited = deepcopy(state['config'])
        edited['shift_catalog'] = [dict(id='shift_adm', name='Administrativo', active=True,
                                       periods=deepcopy(edited['calendar']['shifts']))]
        status, result = self.save(state, edited, ['shifts'])
        self.assertEqual(status, 200, result)
        state = self.current()
        edited = deepcopy(state['config'])
        for ident in people:
            self.person(edited, ident)['shift_id'] = 'shift_adm'
        status, result = self.save(state, edited, ['people'])
        self.assertEqual(status, 200, result)
        return self.current()

    def historical_hashes(self):
        hashes = content_hashes(self.path)
        return {key: hashes[key] for key in ('baseline', 'actual')}

    def test_catalogue_edit_updates_two_people_without_rewriting_history(self):
        # A nonempty realized record makes the immutability check exercise data,
        # rather than merely proving that an empty table remains empty.
        with self.store.db(True, actor='Preparação') as db:
            baseline, _ = self.store.baselines(db)
            old = next(row for row in baseline['plan']['rows'] if row['id'] == '0|1')
            completed = dict(status='Encerrada', pct=100, actual_start=old['start'],
                             actual_end=old['end'], people=old['people'])
            db.execute('INSERT INTO actual VALUES(?,?,?)', ('0|1', 1, encode(completed)))
        before = self.historical_hashes()
        state = self.install_shift()
        edited = deepcopy(state['config'])
        edited['shift_catalog'][0]['periods'] = deepcopy(NEW_PERIODS)
        status, result = self.save(state, edited, ['shifts'], confirm=True)
        self.assertEqual(status, 200, result)
        after = self.current()
        for ident in ('Ana', 'Bia'):
            person = self.person(after['config'], ident)
            self.assertEqual((person['shift_id'], person['shifts']), ('shift_adm', NEW_PERIODS))
        self.assertEqual(self.historical_hashes()['baseline'], before['baseline'])
        with self.store.db() as db:
            saved = self.store.actual(db)['0|1']
        self.assertEqual({key:saved[key] for key in completed}, completed)
        snapshot = saved['legacy_calendar_snapshot']
        self.assertEqual(snapshot['source'], 'legacy_catalog_at_cutover')
        self.assertNotEqual(snapshot['calendar']['shifts'], NEW_PERIODS)
        self.assertTrue(all(person.get('shifts') != NEW_PERIODS for person in snapshot['resources']['people']))

    def test_inactive_shift_keeps_existing_people_but_refuses_a_new_assignment(self):
        state = self.install_shift()
        edited = deepcopy(state['config'])
        edited['shift_catalog'][0]['active'] = False
        status, result = self.save(state, edited, ['shifts'])
        self.assertEqual(status, 200, result)
        inactive = self.current()
        self.assertFalse(inactive['config']['shift_catalog'][0]['active'])
        for ident in ('Ana', 'Bia'):
            self.assertEqual(self.person(inactive['config'], ident), self.person(state['config'], ident))
        edited = deepcopy(inactive['config'])
        self.person(edited, 'Caio')['shift_id'] = 'shift_adm'
        status, result = self.save(inactive, edited, ['people'])
        self.assertEqual(status, 422, result)
        self.assertIn('inativo', result['error'])
        self.assertEqual(self.current()['revision'], inactive['revision'])
        self.assertNotIn('shift_id', self.person(self.current()['config'], 'Caio'))

    def test_delete_of_an_assigned_shift_is_refused_atomically(self):
        state = self.install_shift()
        edited = deepcopy(state['config'])
        edited['shift_catalog'] = []
        before = content_hashes(self.path)
        status, result = self.save(state, edited, ['shifts'])
        self.assertEqual(status, 422, result)
        self.assertIn('vinculado', result['error'])
        after = content_hashes(self.path)
        self.assertEqual(after['settings'], before['settings'])
        self.assertEqual(self.current()['revision'], state['revision'])

    def test_people_edit_detects_concurrent_catalogue_rename(self):
        state = self.install_shift()
        renamed = deepcopy(state['config'])
        renamed['shift_catalog'][0]['name'] = 'Turno administrativo'
        status, result = self.save(state, renamed, ['shifts'])
        self.assertEqual(status, 200, result)
        # Only the catalogue changed; expanded checking must still protect a
        # person editor whose list of available shifts was captured earlier.
        edited = deepcopy(state['config'])
        self.person(edited, 'Ana')['name'] = 'Ana Silva'
        status, result = self.save(state, edited, ['people'])
        self.assertEqual(status, 409, result)
        self.assertEqual(result['sections'], ['shifts'])
        current = self.current()
        self.assertEqual(current['config']['shift_catalog'][0]['name'], 'Turno administrativo')
        self.assertEqual(current['config']['resources']['people'], state['config']['resources']['people'])

    def test_catalogue_edit_detects_concurrent_people_change(self):
        state = self.install_shift()
        renamed = deepcopy(state['config'])
        self.person(renamed, 'Ana')['name'] = 'Ana Silva'
        status, result = self.save(state, renamed, ['people'])
        self.assertEqual(status, 200, result)
        edited = deepcopy(state['config'])
        edited['shift_catalog'][0]['name'] = 'Turno antigo'
        status, result = self.save(state, edited, ['shifts'])
        self.assertEqual(status, 409, result)
        self.assertEqual(result['sections'], ['people'])
        current = self.current()
        self.assertEqual(self.person(current['config'], 'Ana')['name'], 'Ana Silva')
        self.assertEqual(current['config']['shift_catalog'], state['config']['shift_catalog'])

    def test_identity_merge_preserves_new_catalogue_and_materialized_hours(self):
        state = self.install_shift()
        changed = deepcopy(state['config'])
        changed['shift_catalog'][0]['periods'] = deepcopy(NEW_PERIODS)
        status, result = self.save(state, changed, ['shifts'], confirm=True)
        self.assertEqual(status, 200, result)
        stale_identity = deepcopy(state['config'])
        stale_identity['organization'] = 'Oficina de teste'
        status, result = self.save(state, stale_identity, ['identity'])
        self.assertEqual(status, 200, result)
        current = self.current()
        self.assertEqual(current['config']['organization'], 'Oficina de teste')
        self.assertEqual(current['config']['shift_catalog'][0]['periods'], NEW_PERIODS)
        for ident in ('Ana', 'Bia'):
            self.assertEqual(self.person(current['config'], ident)['shifts'], NEW_PERIODS)
        # The section contract also applies when the global revision is current.
        unrelated = deepcopy(current['config'])
        unrelated['organization'] = 'Outra oficina'
        unrelated['shift_catalog'] = stale_identity['shift_catalog']
        status, result = self.save(current, unrelated, ['identity'])
        self.assertEqual(status, 200, result)
        self.assertEqual(self.current()['config']['shift_catalog'][0]['periods'], NEW_PERIODS)

    def test_explicit_blank_link_inherits_office_without_changing_other_people(self):
        state = self.install_shift()
        edited = deepcopy(state['config'])
        self.person(edited, 'Ana')['shift_id'] = ''
        # Deliberately retain the old materialized field: explicit inheritance
        # must clear it instead of silently leaving an individual override.
        status, result = self.save(state, edited, ['people'])
        self.assertEqual(status, 200, result)
        config = self.current()['config']
        self.assertNotIn('shift_id', self.person(config, 'Ana'))
        self.assertNotIn('shifts', self.person(config, 'Ana'))
        self.assertEqual(motor.crew_calendar(config, ['Ana'])['shifts'], config['calendar']['shifts'])
        self.assertEqual(self.person(config, 'Bia'), self.person(state['config'], 'Bia'))

    def test_older_client_omission_preserves_links_and_catalogue_authority(self):
        state = self.install_shift()
        edited = deepcopy(state['config'])
        edited.pop('shift_catalog')
        for person in edited['resources']['people']:
            person.pop('shift_id', None)
        self.person(edited, 'Ana').update(name='Ana Silva', shifts=[['09:00', '10:00']])
        status, result = self.save(state, edited)
        self.assertEqual(status, 200, result)
        config = self.current()['config']
        self.assertEqual(config['shift_catalog'], state['config']['shift_catalog'])
        self.assertEqual(self.person(config, 'Ana')['name'], 'Ana Silva')
        for ident in ('Ana', 'Bia'):
            self.assertEqual(self.person(config, ident)['shift_id'], 'shift_adm')
            self.assertEqual(self.person(config, ident)['shifts'], config['shift_catalog'][0]['periods'])

    def test_configuration_role_gate_applies_to_global_and_scoped_users(self):
        state = self.current()
        edited = deepcopy(state['config'])
        edited['shift_catalog'] = [dict(id='shift_adm', name='ADM', active=True,
                                       periods=edited['calendar']['shifts'])]
        for user in ('grupoa', 'avulsa', 'classe', 'livre'):
            with self.subTest(user=user):
                status, result = self.save(state, edited, ['shifts'], client=self.login(user))
                self.assertEqual(status, 403, result)
        self.assertEqual(self.current()['revision'], state['revision'])
        status, result = self.save(state, edited, ['shifts'], client=self.login('plano'))
        self.assertEqual(status, 200, result)
        self.assertEqual(self.current()['config']['shift_catalog'][0]['id'], 'shift_adm')

    def test_adopting_identical_periods_does_not_mark_operational_reservations(self):
        with self.store.db(True, actor='Preparação') as db:
            config, _ = self.store.config(db)
            config['equipment'] = [dict(fleet='10', equipment='10', group='A', **{'class': 'Colhedoras'})]
            agenda_storage.write_settings(db, (encode(config),))
        state = self.current()
        edited = deepcopy(state['config'])
        for person in edited['resources']['people']:
            person['shifts'] = deepcopy(edited['calendar']['shifts'])
        status, result = self.save(state, edited, ['people'])
        self.assertEqual(status, 200, result)
        state = self.current()
        start = today() + timedelta(days=1)
        while start.weekday() > 4:
            start += timedelta(days=1)
        job = task('10', group='A', duration=0.25, earliest=str(start), resource='Principal')
        plan = motor.schedule([job], state['config']['resources'], state['config']['calendar'],
                              start, start + timedelta(days=7))
        self.assertFalse(plan['errors'])
        plan['fleet_sequence'] = ['10']
        with self.store.db(True, actor='Preparação') as db:
            planning.add_plan_version(db, plan, 'Preparação', '2026-11-26T17:00:00Z')
        state = self.current()
        status, result = self.request(self.admin, 'routine', dict(
            action='agenda_enable', revision=state['revision'], database_id=state['database_id'],
            confirmed=True))
        self.assertEqual(status, 200, result)
        state = self.current()
        booking = dict(action='agenda_preview', revision=state['revision'],
                       database_id=state['database_id'], fleet='10', date=str(start))
        status, preview = self.request(self.admin, 'routine', booking)
        self.assertEqual(status, 200, preview)
        status, result = self.request(self.admin, 'routine', {
            **booking, 'action': 'agenda_save', 'preview_token': preview['preview_token']})
        self.assertEqual(status, 200, result)
        with self.store.db() as db:
            config, _ = self.store.config(db)
            reserved = deepcopy(config['operational_agenda']['entries']['10'])
        self.assertFalse(reserved.get('resource_warning'))
        history = self.historical_hashes()
        state = self.current()
        edited = deepcopy(state['config'])
        edited['shift_catalog'] = [dict(id='shift_adm', name='ADM', active=True,
                                       periods=deepcopy(edited['calendar']['shifts']))]
        for person in edited['resources']['people']:
            person['shift_id'] = 'shift_adm'
        status, result = self.save(state, edited, ['shifts', 'people'])
        self.assertEqual(status, 200, result)
        with self.store.db() as db:
            saved, _ = self.store.config(db)
            self.assertEqual(saved['operational_agenda']['entries']['10'], reserved)
        self.assertEqual(self.historical_hashes(), history)
        for person in saved['resources']['people']:
            self.assertEqual(person['shift_id'], 'shift_adm')
            self.assertEqual(person['shifts'], edited['calendar']['shifts'])

    def test_metadata_only_conversion_does_not_reopen_confirmed_routine_review(self):
        with self.store.db(True, actor='Preparação') as db:
            config, _ = self.store.config(db)
            config['equipment'] = [dict(fleet='30', equipment='30', group='B', **{'class': 'Reboques'})]
            agenda_storage.write_settings(db, (encode(config),))
        state = self.current()
        edited = deepcopy(state['config'])
        self.person(edited, 'Bia')['shifts'] = deepcopy(edited['calendar']['shifts'])
        status, result = self.save(state, edited, ['people'])
        self.assertEqual(status, 200, result)
        state = self.current()
        day = today() + timedelta(days=1)
        while day.weekday() > 4:
            day += timedelta(days=1)
        status, result = self.request(self.admin, 'routine', dict(
            action='save', id=str(uuid4()), version=0, database_id=state['database_id'],
            fleet='30', type='Preventiva', description='Reserva de teste', os='OS-TURNO', priority='Normal',
            stages=[dict(name='Revisão', sector='Mecânica', box='01', people=['Bia'],
                         start=str(day)+'T07:30', end=str(day)+'T08:30')]))
        self.assertEqual(status, 200, result)
        state = self.current()
        edited = deepcopy(state['config'])
        edited['resources']['absences'] = [dict(person='Bia', start=str(day), end=str(day), kind='Férias')]
        status, result = self.save(state, edited, ['absences'])
        self.assertEqual(status, 422, result)
        self.assertIn('REVISÃO DE ROTINA', result['error'])
        status, result = self.save(state, edited, ['absences'], confirm=True)
        self.assertEqual(status, 200, result)
        state = self.current()
        self.assertTrue(state['routine_orders'][0]['stages'][0]['resource_warning'])
        before = content_hashes(self.path)['routine_order']
        edited = deepcopy(state['config'])
        edited['shift_catalog'] = [dict(id='shift_adm', name='ADM', active=True,
                                       periods=deepcopy(self.person(edited, 'Bia')['shifts']))]
        self.person(edited, 'Bia')['shift_id'] = 'shift_adm'
        # The incompatibility was explicitly reviewed above. Adding only the
        # catalogue link must not demand that the operator approves it again.
        status, result = self.save(state, edited, ['shifts', 'people'])
        self.assertEqual(status, 200, result)
        self.assertEqual(content_hashes(self.path)['routine_order'], before)

    def test_shift_change_requires_existing_resource_review_for_future_reservation(self):
        state = self.current()
        start = today() + timedelta(days=1)
        while start.weekday() > 4:
            start += timedelta(days=1)
        job = task('10', group='A', duration=0.25, earliest=str(start), resource='Principal')
        plan = motor.schedule([job], state['config']['resources'], state['config']['calendar'],
                              start, start + timedelta(days=7))
        self.assertFalse(plan['errors'])
        row = plan['rows'][0]
        self.assertTrue(row['people'])
        plan['fleet_sequence'] = ['10']
        with self.store.db(True, actor='Preparação') as db:
            planning.add_plan_version(db, plan, 'Preparação', '2026-11-26T17:00:00Z')
        state = self.install_shift(tuple(row['people']))
        before = self.historical_hashes()
        edited = deepcopy(state['config'])
        edited['shift_catalog'][0]['periods'] = [['22:00', '23:00']]
        status, result = self.save(state, edited, ['shifts'])
        self.assertEqual(status, 422, result)
        self.assertIn('REVISÃO DE RECURSOS', result['error'])
        self.assertIn('Horário fora do calendário atual', result['error'])
        self.assertEqual(self.current()['revision'], state['revision'])
        self.assertEqual(self.historical_hashes(), before)
        status, result = self.save(state, edited, ['shifts'], confirm=True)
        self.assertEqual(status, 200, result)
        self.assertEqual(self.historical_hashes(), before)
        current = self.current()
        warning = next(item for item in current['resource_review'] if item['id'] == row['id'])
        self.assertIn('Horário fora do calendário atual', warning['reasons'])
        saved_row = next(item for item in current['baseline']['plan']['rows'] if item['id'] == row['id'])
        self.assertEqual((saved_row['start'], saved_row['end']), (row['start'], row['end']))


class ShiftCatalogueExcel(unittest.TestCase):
    def test_people_spreadsheet_keeps_shift_link_hours_scale_and_coverage(self):
        from openpyxl import Workbook
        workbook = Workbook()
        roster = workbook.active
        roster.title = 'PADRONIZAÇÕES_OFICINA'
        roster.append(['Cadastro da oficina'])
        roster.append(['EQUIPES', 'EXECUTANTES'])
        roster.append(['M', 'Ana - Ana Silva'])
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder) / 'shifts.xlsx.sqlite3')
            with store.db(True, actor='Preparação') as db:
                config, _ = store.config(db)
                config['resources'] = resources()
                config['shift_catalog'] = [dict(id='shift_adm', name='ADM', active=True,
                                               periods=deepcopy(NEW_PERIODS))]
                config['resources']['people'][0].update(
                    shift_id='shift_adm', scale='5x1', cycle_start='2026-11-23',
                    classes=['Colhedoras'], secondary_classes=['Reboques'], skills=['Mecânica'])
                config = shift_catalog.prepare_config(config, {})
                original = deepcopy(config)
                catalog = read_catalog(workbook, ('people',))
                settings, changed, totals, templates = prepare_catalog(
                    store, db, config, catalog, validate_config, validate_structure_dependencies,
                    str(today()), {}, sections=('people',))
                self.assertEqual(changed, [])
                self.assertEqual(templates, [])
                self.assertEqual([row['label'] for row in totals], ['Executantes'])
                self.assertEqual(settings['shift_catalog'], original['shift_catalog'])
                first = next(person for person in settings['resources']['people'] if person['id'] == 'Ana')
                self.assertEqual(first['name'], 'Ana Silva')
                for field in ('shift_id', 'shifts', 'scale', 'cycle_start', 'classes',
                              'secondary_classes', 'skills'):
                    self.assertEqual(first[field], original['resources']['people'][0][field], field)
                self.assertEqual(settings['resources']['people'][1:], original['resources']['people'][1:])
                self.assertEqual(settings['resources']['teams'], original['resources']['teams'])
                self.assertEqual(settings['resources']['boxes'], original['resources']['boxes'])
                self.assertEqual(settings['calendar'], original['calendar'])
                self.assertEqual(config, original)
                save_excel_catalog(db, config, settings, changed, templates)
                saved, _ = store.config(db)
                saved_person = next(person for person in saved['resources']['people'] if person['id'] == 'Ana')
                self.assertEqual(saved_person['shift_id'], 'shift_adm')
                self.assertEqual(saved_person['shifts'], NEW_PERIODS)
