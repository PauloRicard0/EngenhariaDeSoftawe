"""First physical entry and selected stage share real operational constraints."""
from copy import deepcopy
import unittest

from app import task_data
from motor import STATES
import operational_agenda
import precedence_exception
import reform_admission
import unified_admission
import test_routine_maintenance as fixtures


class EntryContext(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Routine()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.store = self.fixture.store
        self.config = deepcopy(self.fixture.config)
        self.config['operational_agenda'] = dict(enabled=True, entries={})
        self.clock = self.fixture.clock

    def task(self, stage='1', fleet='A', resource='Principal', deps=(), crew=1):
        return task_data(dict(fleet=fleet, stage=stage, equipment='Trator '+fleet,
            group='Máquinas', sector='Mecânica', resource=resource,
            required_box='M' if resource else '', os='1001', backlog=2, duration=2,
            crew=crew, deps=list(deps), **{'class': 'Trator'}))

    def baseline(self, tasks):
        return dict(rows=[dict(t, box=t.get('required_box', ''), start='2027-03-12T07:30',
            end='2027-03-12T09:30', people=['P'], team='T') for t in tasks], stays=[])

    def admission(self, tasks, reports=None, *, selected=None, people=None, baseline=None, occupancy=None):
        approved = baseline or self.baseline(tasks)
        before = deepcopy(approved)
        plan = operational_agenda.operation_plan(self.config, approved)
        execution = operational_agenda.execution_plan(self.config, approved)
        with self.store.db() as db:
            found, _ = unified_admission.build(db, tasks, plan, reports or {}, {}, occupancy or {},
                self.config, self.clock, execution_plan=execution,
                reform_target=('A', selected, 'M') if selected else None, entry_people=people)
        self.assertEqual(approved, before, 'Admission must not change the approved baseline')
        return found

    @staticmethod
    def entry(found, key='A|1'):
        return next((e for e in found['M']['operational'] if e['planned_id']==key), None)

    def test_completed_preparation_without_box_does_not_consume_first_physical_entry(self):
        prep, work = self.task('0', resource=''), self.task(deps=['A|0'])
        report = dict(status=STATES[2], pct=100, actual_start='2026-11-30T07:30', actual_end='2026-11-30T07:45')
        for selected in (None, work['id']):
            with self.subTest(selected=selected):
                entry = self.entry(self.admission([prep, work], {prep['id']: report}, selected=selected))
                self.assertTrue(entry['can_enter'])
                self.assertTrue(entry['direct_first_entry'])

    def test_running_preparation_keeps_its_crew_busy_but_not_the_first_entry(self):
        prep, work = self.task('0', resource=''), self.task()
        report = dict(status=STATES[1], pct=10, actual_start='2026-11-30T07:30', people=['P'])
        found = self.admission([prep, work], {prep['id']: report}, selected=work['id'], people=['Q'])
        self.assertEqual(self.entry(found)['staff_people'], ['Q'])
        self.assertTrue(self.entry(found)['can_enter'])

    def test_future_physical_history_does_not_count_as_an_elapsed_visit(self):
        future, work = self.task('0'), self.task()
        report = dict(status=STATES[1], pct=10, actual_start='2027-01-01T07:30', people=['P'])
        found = self.admission([future, work], {future['id']: report}, selected=work['id'], people=['Q'])
        self.assertTrue(self.entry(found)['can_enter'])

    def test_elapsed_physical_work_can_reenter_without_operational_reservation(self):
        prior, work = self.task('0'), self.task()
        report = dict(status=STATES[2], pct=100, actual_start='2026-11-27T07:30', actual_end='2026-11-27T09:30')
        found = self.admission([prior, work], {prior['id']: report}, selected=work['id'])
        self.assertTrue(self.entry(found)['can_enter'])
        self.assertIn('Sem reserva semanal', self.entry(found)['schedule_advisory'])

    def test_disabled_first_entry_hides_automatic_suggestion_but_keeps_explicit_entry(self):
        self.config['operational_policy'] = dict(first_entry=False)
        found = self.admission([self.task()], selected='A|1')
        self.assertTrue(self.entry(found)['can_enter'])
        self.assertIsNone(self.entry(self.admission([self.task()])))

    def test_future_weekly_reservation_is_advisory_for_real_entry(self):
        tasks = [self.task()]
        row = self.baseline(tasks)['rows'][0]
        self.config['operational_agenda']['entries']['A'] = dict(rows=[row], stays=[])
        for selected in (None, 'A|1'):
            with self.subTest(selected=selected):
                found = self.admission(tasks, selected=selected)
                self.assertTrue(self.entry(found)['can_enter'])
                self.assertTrue(self.entry(found)['eligibility_only'])
                self.assertIn('antecipada', self.entry(found)['schedule_advisory'])
        self.assertEqual(row, self.config['operational_agenda']['entries']['A']['rows'][0])

    def test_withdrawn_reservation_does_not_block_live_entry_but_attendance_suspension_does(self):
        for withdrawal in (dict(full=True), dict(ids=['A|1'])):
            with self.subTest(withdrawal=withdrawal):
                self.config['operational_agenda']['withdrawn'] = {'A': withdrawal}
                found = self.admission([self.task()], selected='A|1')
                self.assertTrue(self.entry(found)['can_enter'])
                self.assertIn('Reserva retirada', self.entry(found)['schedule_advisory'])
                self.config['operational_agenda']['withdrawn']['A']['kind']='suspended'
                found=self.admission([self.task()],selected='A|1')
                self.assertIsNone(self.entry(found))
                self.assertEqual(found['M']['requested_entry_code'],'ATTENDANCE_SUSPENDED')

    def test_unresolved_booking_reports_a_specific_action(self):
        self.config['operational_agenda']['entries']['A'] = dict(rows=[], stays=[], unresolved='recursos')
        found = self.admission([self.task()], selected='A|1')
        self.assertTrue(self.entry(found)['can_enter'])
        self.assertIn('previsão tem pendência', self.entry(found)['schedule_advisory'])

    def test_dependencies_apply_to_the_selected_stage_and_honor_an_existing_technical_grant(self):
        prep, work = self.task('0', resource=''), self.task(deps=['A|0'])
        found = self.admission([prep, work], selected='A|1')
        self.assertIsNone(self.entry(found))
        self.assertIn('predecessoras pendentes', found['M']['requested_entry_reason'])
        grant = precedence_exception.change(work, {}, {}, 'authorize', 'Serviço independente', 'admin', '2026-11-30T07:30')
        found = self.admission([prep, work], {work['id']: dict(precedence_exception=grant)}, selected='A|1')
        self.assertTrue(self.entry(found)['can_enter'])

    def test_selection_never_falls_back_to_a_different_released_stage(self):
        first, blocked = self.task(), self.task('2', deps=['A|1'])
        found = self.admission([first, blocked], selected='A|2')
        self.assertFalse(found['M']['operational'])
        self.assertIn('predecessoras pendentes', found['M']['requested_entry_reason'])

    def test_selected_stage_reserves_exact_crew_without_changing_baseline(self):
        found = self.admission([self.task(), self.task('2')], selected='A|2', people=['Q'])
        self.assertEqual([e['planned_id'] for e in found['M']['operational']], ['A|2'])
        self.assertEqual(self.entry(found, 'A|2')['staff_people'], ['Q'])

    def test_selected_crew_may_differ_from_due_booking_but_must_be_explicit(self):
        tasks = [self.task()]
        booked = dict(self.baseline(tasks)['rows'][0], start='2026-11-30T07:30', end='2026-11-30T09:30')
        self.config['operational_agenda']['entries']['A'] = dict(rows=[booked], stays=[])
        found = self.admission(tasks, selected='A|1', people=['Q'])
        self.assertEqual(self.entry(found)['staff_people'], ['Q'])
        self.assertTrue(self.entry(found)['can_enter'])
        self.assertEqual(booked['people'], ['P'])

    def test_busy_or_unqualified_selected_crew_is_not_silently_replaced(self):
        work, other = self.task(), self.task('0', fleet='B', resource='')
        report = dict(status=STATES[1], pct=10, actual_start='2026-11-30T07:30', people=['P'])
        for people in (['P'], ['R']):
            with self.subTest(people=people):
                found = self.admission([work, other], {other['id']: report}, selected='A|1', people=people)
                self.assertFalse(self.entry(found)['can_enter'])
                self.assertFalse(self.entry(found)['staff_people'])

    def test_incomplete_and_over_capacity_selected_crews_do_not_admit(self):
        found = self.admission([self.task()], selected='A|1', people=[])
        self.assertFalse(self.entry(found)['can_enter'])
        self.assertIn('incompleta', self.entry(found)['entry_reason'])
        found = self.admission([self.task(crew=2)], selected='A|1', people=['Q'])
        self.assertFalse(self.entry(found)['can_enter'])
        self.assertIn('incompleta', self.entry(found)['entry_reason'])
        self.config['resources']['teams'][0]['capacity'] = 1
        found = self.admission([self.task()], selected='A|1', people=['P', 'Q'])
        self.assertFalse(self.entry(found)['can_enter'])

    def test_queue_priority_is_advisory_but_physical_capacity_remains_mandatory(self):
        self.config['operational_agenda']['priorities'] = {'B': 50}
        tasks = [self.task(), self.task(fleet='B')]
        baseline = self.baseline(tasks)
        baseline['rows'][1]['people'] = ['Q']
        found = self.admission(tasks, selected='A|1', people=['P'], baseline=baseline)
        self.assertTrue(self.entry(found, 'B|1')['can_enter'])
        self.assertTrue(self.entry(found)['can_enter'])
        self.assertLess(self.entry(found,'B|1')['rank'],self.entry(found)['rank'])
        occupied=self.admission(tasks,selected='A|1',people=['P'],baseline=baseline,occupancy={'B':{'box':'M'}})
        self.assertFalse(self.entry(occupied)['can_enter'])
        self.assertEqual(self.entry(occupied)['entry_code'],'BOX_CAPACITY')

    def test_archived_and_completed_targets_do_not_enter_but_paused_return_is_eligible(self):
        for task, report, expected in (
            (dict(self.task(), archived=True), {}, 'arquivada'),
            (self.task(), dict(status=STATES[2], actual_start='2026-11-27T07:30', actual_end='2026-11-27T09:30'), 'encerrada'),
        ):
            with self.subTest(expected=expected):
                found = self.admission([task], {task['id']: report}, selected='A|1')
                self.assertIsNone(self.entry(found))
                self.assertIn(expected, found['M']['requested_entry_reason'])
        found=self.admission([self.task()],{'A|1':dict(status=STATES[1],actual_start='2026-11-27T07:30',paused=True)},selected='A|1')
        self.assertTrue(self.entry(found)['can_enter'])
        self.assertTrue(self.entry(found)['resume_pending'])

    def test_target_shape_and_crew_identifiers_cannot_cross_fleets_or_repeat(self):
        tasks = [self.task(), self.task(fleet='B')]
        invalid = [dict(entry_activity=key) for key in ('B|1', 'A|missing', '', [], True)]
        invalid += [dict(entry_activity='A|1', entry_people=crew)
                    for crew in (None, ['P', 'P'], [''], [1], 'P')]
        invalid.append(dict(entry_people=['P']))
        for payload in invalid:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    reform_admission.validate_target(tasks, 'A', payload)

    def test_selected_compatible_box_preserves_technical_required_box_and_forecast(self):
        task = self.task()
        task.pop('required_box')
        self.config['resources']['boxes'].append(dict(id='M2', kind='Principal', classes=[], capacity=1))
        reference = {task['id']: dict(task, box='M', start='2027-03-12T07:30', end='2027-03-12T09:30')}
        candidate, _, reason = reform_admission.selected_entry([task], {'rows': []}, {}, {}, self.config,
            '2026-11-30T08:00', reference, 'A', 'A|1', 'M2')
        self.assertIsNotNone(candidate)
        self.assertFalse(reason)
        self.assertEqual(reference[task['id']]['box'],'M')
        task['required_box']='M'
        candidate,_,reason=reform_admission.selected_entry([task],{'rows':[]},{},{},self.config,
            '2026-11-30T08:00',reference,'A','A|1','M2')
        self.assertIsNone(candidate)
        self.assertIn('não atende',reason)


if __name__ == '__main__':
    unittest.main()
