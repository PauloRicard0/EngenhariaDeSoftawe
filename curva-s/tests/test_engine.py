"""Verificações do motor: diagnóstico antecipado, grafo de predecessoras e invariantes de programação."""
import copy
import random
import sys
import unittest
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import motor
from app import task_data
from motor import annual_calendar, check_graph, preflight, schedule

START = date(2026, 12, 1)


def job(fleet='A', stage='1', **kwargs):
    base = dict(fleet=fleet, stage=stage, equipment='E', group='G', sector='Mecânica', backlog=10, duration=2,
                crew=1, earliest=str(START))
    return task_data(base | {'class': 'C'} | kwargs)


def resources():
    return dict(people=[dict(id='Ana', team='M'), dict(id='Bia', team='M'), dict(id='Caio', team='E')],
                teams=[dict(id='M', skills=['Mecânica', 'Lubrificação'], origin='Oficina', capacity=2),
                       dict(id='E', skills=['Elétrica'], capacity=1)],
                boxes=[dict(id='01', kind='Principal', classes=['Tratores'], capacity=1)], loans=[])


class Preflight(unittest.TestCase):
    def test_a_crew_larger_than_any_compatible_team_is_reported_with_the_limit(self):
        found = preflight([job(crew=5)], resources())
        kind, reason = found['A|1']
        self.assertEqual(kind, 'crew')
        self.assertIn('exige 5 executantes', reason)
        self.assertIn('(M) comporta 2', reason)

    def test_crew_is_limited_by_the_registered_people_not_only_by_capacity(self):
        options = resources()
        options['teams'][1]['capacity'] = 4
        self.assertEqual(preflight([job(sector='Elétrica', crew=2)], options)['A|1'][0], 'crew')
        self.assertEqual(preflight([job(sector='Mecânica', crew=2)], options), {})

    def test_a_sector_spelled_differently_points_to_the_registered_spelling(self):
        kind, reason = preflight([job(sector='Mecanica')], resources())['A|1']
        self.assertEqual(kind, 'team')
        self.assertIn('Sem equipe compatível com o setor Mecanica', reason)
        self.assertIn('mesma grafia', reason)

    def test_an_unknown_sector_suggests_the_closest_one(self):
        reason = preflight([job(sector='Eletrica')], dict(resources(), teams=[
            dict(id='M', skills=['Mecânica'], origin='Oficina', capacity=2)]))['A|1'][1]
        self.assertIn('Você quis dizer Elétrica?', reason)

    def test_box_reasons_separate_missing_box_missing_type_and_class(self):
        missing = preflight([job(resource='Principal', required_box='99')], resources())['A|1'][1]
        self.assertIn('Sem box compatível: 99', missing)
        self.assertIn('não está cadastrado', missing)
        klass = preflight([job(resource='Principal')], resources())['A|1'][1]
        self.assertIn('aceita a classe C', klass)
        kind = preflight([job(resource='Lavagem')], resources())['A|1'][1]
        self.assertIn('Não há box do tipo Lavagem', kind)

    def test_feasible_work_and_finished_work_are_not_reported(self):
        done = job('B')
        self.assertEqual(preflight([job(), done], resources(), finished={done['id']: {}}), {})

    def test_individual_skills_limit_crews_and_unset_skills_inherit_team(self):
        options = resources()
        options['people'][0]['skills'] = ['Mecânica']
        tasks = [job(sector='Lubrificação'), job('B', crew=2)]
        result = schedule(tasks, options, annual_calendar(), START, START + timedelta(days=5))
        crews = {row['fleet']: row['people'] for row in result['rows']}
        self.assertEqual(crews['A'], ['Bia'])
        self.assertEqual(set(crews['B']), {'Ana', 'Bia'})

        lubrication_pair = job(sector='Lubrificação', crew=2)
        kind, reason = preflight([lubrication_pair], options)['A|1']
        self.assertEqual(kind, 'crew')
        self.assertIn('1 executante compatível', reason)
        self.assertIn('especialidade Lubrificação', reason)

        options['people'][0]['skills'].append('Lubrificação')
        options['people'][1]['classes'] = ['Outra']
        self.assertEqual(preflight([lubrication_pair], options)['A|1'][0], 'crew')
        options['people'][1]['secondary_classes'] = ['C']
        self.assertEqual(preflight([lubrication_pair], options), {})

    def test_team_class_restriction_applies_with_the_group_and_specialty(self):
        options = resources()
        options['teams'][0].update(group='G', classes=['C'])
        accepted = job()
        refused = job('B', **{'class': 'Outra'})
        wrong_group = job('D', group='H')
        result = schedule([accepted, refused, wrong_group], options, annual_calendar(),
                          START, START + timedelta(days=5))
        self.assertEqual([(row['fleet'], row['team']) for row in result['rows']], [('A', 'M')])
        findings = preflight([refused, wrong_group], options)
        self.assertIn('classe Outra', findings['B|1'][1])
        self.assertIn('grupo H', findings['D|1'][1])
        options['teams'][0]['classes'] = []
        self.assertEqual(preflight([refused], options), {})

    def test_one_team_serves_multiple_groups_with_the_same_capacity(self):
        options = resources()
        options['teams'][0].update(group='G; Outro', capacity=1)
        result = schedule([job(), job('B', group='Outro'), job('C', group='Fora')], options,
                          annual_calendar(), START, START + timedelta(days=1))
        rows = {row['fleet']: row for row in result['rows']}
        self.assertEqual(set(rows), {'A', 'B'})
        self.assertGreaterEqual(rows['B']['start'], rows['A']['end'])
        self.assertEqual([(item['id'], item['kind']) for item in result['errors']], [('C|1', 'team')])

    def test_validate_only_returns_the_findings_without_scheduling(self):
        found = schedule([job(crew=9)], resources(), annual_calendar(), START, START + timedelta(days=5),
                         validate_only=True)
        self.assertEqual(list(found), ['A|1'])

    def test_unscheduled_work_explains_the_structural_cause_and_how_to_fix_it(self):
        result = schedule([job(crew=9)], resources(), annual_calendar(), START, START + timedelta(days=5))
        error = result['errors'][0]
        self.assertEqual(error['kind'], 'crew')
        self.assertIn('exige 9 executantes', error['reason'])
        self.assertIn('classes atendidas por executante', error['reason'])


class FleetWeeks(unittest.TestCase):
    def test_first_activity_starts_in_chosen_week_and_remaining_work_can_span_weeks(self):
        chosen = date(2026, 12, 7)
        other = job('B')
        first = job('A', duration=2, earliest='2026-12-11')
        second = job('A', '2', duration=8, deps=['A|1'])
        result = schedule([first, second, other], resources(), annual_calendar(), START, chosen+timedelta(days=14),
                          fleet_sequence=['A','B'], fleet_weeks={'A':str(chosen)})
        by_id = {row['id']:row for row in result['rows']}
        self.assertFalse(result['errors'])
        self.assertEqual(by_id['A|1']['start'][:10], '2026-12-11')
        self.assertGreaterEqual(by_id['A|2']['end'][:10], '2026-12-14')
        self.assertLess(by_id['B|1']['start'][:10], str(chosen))

    def test_no_start_in_destination_week_is_reported_even_in_extend_mode(self):
        chosen = date(2026, 12, 7)
        result = schedule([job(earliest='2026-12-14')], resources(), annual_calendar(), START,
                          chosen+timedelta(days=14), fleet_weeks={'A':str(chosen)}, allow_late=True)
        self.assertFalse(result['rows'])
        self.assertIn('semana de 2026-12-07', result['errors'][0]['reason'])


class Graph(unittest.TestCase):
    def chain(self, size):
        return {f'{n}': dict(deps=[f'{n - 1}'] if n else []) for n in range(size)}

    def test_a_long_chain_does_not_exhaust_the_recursion_limit(self):
        check_graph(self.chain(5000), {})

    def test_blockers_of_a_long_unplanned_chain_do_not_exhaust_the_stack(self):
        jobs = [job(f'F{1401 - n}', deps=[f'F{1402 - n}|1'] if n else [], sector='Sem cobertura')
                for n in range(1400)]
        result = schedule(jobs, resources(), annual_calendar(), START, START)
        self.assertEqual(len(result['errors']), len(jobs))
        last = next(row for row in result['errors'] if row['id'] == jobs[-1]['id'])
        self.assertEqual(last['blockers'], [jobs[0]['id']])

    def test_cycles_and_missing_predecessors_are_rejected(self):
        graph = {'a': dict(deps=['b']), 'b': dict(deps=['c']), 'c': dict(deps=['a'])}
        with self.assertRaisesRegex(ValueError, 'circular'):
            check_graph(graph, {})
        with self.assertRaisesRegex(ValueError, 'ausente: z'):
            check_graph({'a': dict(deps=['z'])}, {})

    def test_finished_predecessors_may_be_missing_from_the_scope(self):
        check_graph({'a': dict(deps=['done'])}, {'done': {}})

    def test_obsolete_loans_do_not_supply_an_executor_for_a_team(self):
        options = resources()
        options['people'] = [person for person in options['people'] if person['team'] != 'E']
        options['loans'] = [dict(person='Ana', team='E', start=str(START), end=str(START))]
        findings = preflight([job(sector='Elétrica')], options)
        self.assertEqual(findings['A|1'][0], 'crew')


def random_scenario(rnd):
    calendar = annual_calendar()
    calendar['holidays'] = [str(START + timedelta(days=rnd.randrange(0, 40))) for _ in range(rnd.randrange(0, 4))]
    calendar['step'] = rnd.choice([15, 30, 60])
    calendar['box_move_minutes'] = rnd.choice([0, 0, 30, 120])
    sectors = ['Mecânica', 'Elétrica', 'Pintura', 'Lubrificação']
    teams, people = [], []
    for sector in sectors[:rnd.randrange(2, 5)]:
        teams.append(dict(id='T-' + sector, skills=[sector], origin=sector, capacity=rnd.choice([1, 2, 3])))
        people += [dict(id=f'{sector[:2]}{i}', team='T-' + sector) for i in range(rnd.randrange(1, 4))]
    boxes = [dict(id=f'B{i}', kind='Principal', classes=[], capacity=rnd.choice([1, 1, 2])) for i in range(rnd.randrange(1, 3))]
    boxes.append(dict(id='P1', kind='Pintura', classes=[], capacity=1))
    available = [team['skills'][0] for team in teams]
    tasks = []
    for fleet in range(rnd.randrange(2, 7)):
        for stage in range(1, rnd.randrange(2, 6)):
            deps = [f'F{fleet}|{stage - 1}'] if stage > 1 and rnd.random() < .8 else []
            row = dict(fleet=f'F{fleet}', stage=str(stage), equipment='E', group=f'G{fleet % 2}',
                       sector=rnd.choice(available), resource=rnd.choice(['', 'Principal', 'Principal', 'Pintura']),
                       backlog=rnd.choice([5, 10]), duration=rnd.choice([.5, 1, 2, 4, 6, 9, 12]),
                       crew=rnd.choice([1, 1, 2]), deps=deps, priority=rnd.choice([0, 0, 5]),
                       earliest=str(START + timedelta(days=rnd.choice([0, 0, 3, 7]))))
            if deps and rnd.random() < .2:
                row['dependency_rules'] = {deps[0]: {'type': 'II', 'lag': rnd.choice([0, 30, 90])}}
            tasks.append(task_data(row | {'class': f'C{fleet % 2}'}))
    return tasks, dict(people=people, teams=teams, boxes=boxes, loans=[]), calendar


def present(options, ident, when):
    """Conferência independente: a pessoa está presente? Sem usar as funções do motor."""
    for row in options.get('absences', ()):
        if row['person'] == ident and date.fromisoformat(row['start']) <= when <= date.fromisoformat(row['end']):
            return False
    person = next(item for item in options['people'] if item['id'] == ident)
    if person.get('scale'):
        work, rest = map(int, person['scale'].split('x'))
        return (when - date.fromisoformat(person['cycle_start'])).days % (work + rest) < work
    return True


def violations(tasks, options, calendar, result, allow_late):
    found = []
    rows = {row['id']: row for row in result['rows']}
    by_id = {row['id']: row for row in tasks}
    people, boxes, teams, fleets = (defaultdict(list) for _ in range(4))
    for row in result['rows']:
        task = by_id[row['id']]
        if abs(sum(slot['minutes'] for slot in row['slots']) - task['duration'] * 60) > 1e-6:
            found.append(('duration', row['id']))
        if len(row['people']) != task['crew']:
            found.append(('crew', row['id']))
        if row['start'][:10] < task['earliest']:
            found.append(('window-start', row['id']))
        if not allow_late and task['latest'] and row['end'][:10] > task['latest']:
            found.append(('window-end', row['id']))
        for slot in row['slots']:
            first, last = datetime.fromisoformat(slot['start']), datetime.fromisoformat(slot['end'])
            if first.weekday() not in calendar['weekdays'] or first.date().isoformat() in calendar['holidays']:
                found.append(('calendar', row['id']))
            if not any(time.fromisoformat(a) <= first.time() and last.time() <= time.fromisoformat(b)
                       for a, b in calendar['shifts']):
                found.append(('shift', row['id']))
            for person in row['people']:
                people[person].append((first, last, row['id']))
                if not present(options, person, first.date()):
                    found.append(('person-away', person, str(first.date())))
            if row['box']:
                boxes[row['box']].append((first, last, row['fleet']))
                fleets[row['fleet']].append((first, last, row['box']))
            teams[row['team']].append((first, last, len(row['people'])))
        for dep in task['deps']:
            if dep in rows:
                kind, lag = motor.dependency_rule(task, dep)
                point = rows[dep]['end'] if kind == 'TI' else rows[dep]['start']
                if datetime.fromisoformat(row['start']) < datetime.fromisoformat(point) + timedelta(minutes=lag, seconds=-59):
                    found.append(('dependency', row['id'], dep))
    for name, intervals in people.items():
        intervals.sort()
        found += [('double-booked', name) for earlier, later in zip(intervals, intervals[1:]) if later[0] < earlier[1]]
    for name, intervals in boxes.items():
        capacity = next(box['capacity'] for box in options['boxes'] if box['id'] == name)
        for first, *_ in intervals:
            if len({fleet for a, b, fleet in intervals if a <= first < b}) > capacity:
                found.append(('box-capacity', name))
    for name, intervals in teams.items():
        capacity = next(team['capacity'] for team in options['teams'] if team['id'] == name)
        for first, *_ in intervals:
            if sum(size for a, b, size in intervals if a <= first < b) > capacity:
                found.append(('team-capacity', name))
    for name, intervals in fleets.items():
        for first, *_ in intervals:
            if len({box for a, b, box in intervals if a <= first < b}) > 1:
                found.append(('two-boxes', name))
    return found


class Invariants(unittest.TestCase):
    def test_random_scenarios_never_break_capacity_precedence_or_calendar(self):
        for seed in range(60):
            with self.subTest(seed=seed):
                rnd = random.Random(seed)
                tasks, options, calendar = random_scenario(rnd)
                late = rnd.random() < .5
                result = schedule(copy.deepcopy(tasks), copy.deepcopy(options), calendar, START,
                                  START + timedelta(days=rnd.choice([20, 40, 60])), allow_late=late)
                self.assertEqual(violations(tasks, options, calendar, result, late), [])


def solo(**kwargs):
    """Uma equipe de uma pessoa e um serviço de 20 h (2,5 turnos de 8 h) a partir de terça-feira."""
    options = dict(people=[dict(id='Ana', team='M')], teams=[dict(id='M', skills=['Mecânica'], origin='Oficina', capacity=1)],
                   boxes=[], loans=[])
    options.update(kwargs)
    return options


def run(options, hours=20, **task):
    rows = schedule([job(duration=hours, resource='', **task)], options, annual_calendar(), START,
                    START + timedelta(days=40), allow_late=True)['rows']
    return rows[0]


class Availability(unittest.TestCase):
    def test_absence_and_scale_days(self):
        away = motor.absence_periods([dict(person='1', start='2026-12-02', end='2026-12-03')])
        cycles = motor.work_cycles([dict(id='2', scale='4x2', cycle_start='2026-12-01')])
        self.assertEqual([motor.person_works('1', f'2026-12-0{n}', cycles, away) for n in (1, 2, 3, 4)],
                         [True, False, False, True])
        # Quatro dias de trabalho, dois de folga, a partir de 01/12, inclusive antes do início.
        self.assertEqual([motor.person_works('2', f'2026-12-{n:02d}', cycles, away) for n in range(1, 13)],
                         [True] * 4 + [False] * 2 + [True] * 4 + [False] * 2)
        self.assertEqual([motor.person_works('2', f'2026-11-{n}', cycles, away) for n in (30, 29, 28, 27)],
                         [False, False, True, True])
        self.assertTrue(motor.person_works('3', '2026-12-01', cycles, away))

    def test_without_absences_or_scales_nothing_changes(self):
        plain = run(solo())
        explicit = run(solo(absences=[]))
        self.assertEqual(plain['slots'], explicit['slots'])
        self.assertEqual(plain['end'][:10], '2026-12-03')

    def test_vacation_postpones_the_start(self):
        vacation = [dict(person='Ana', kind='Férias', start='2026-12-01', end='2026-12-03')]
        row = run(solo(absences=vacation))
        self.assertEqual(row['start'][:16], '2026-12-04T07:30')

    def test_vacation_in_the_middle_pauses_and_resumes_the_same_task(self):
        vacation = [dict(person='Ana', kind='Férias', start='2026-12-03', end='2026-12-04')]
        row = run(solo(absences=vacation))
        days = sorted({slot['start'][:10] for slot in row['slots']})
        self.assertEqual(days, ['2026-12-01', '2026-12-02', '2026-12-07'])
        self.assertEqual(row['end'][:16], '2026-12-07T11:30')
        self.assertEqual(sum(slot['minutes'] for slot in row['slots']), 20 * 60)

    def test_scale_4x2_skips_the_rest_days(self):
        options = solo()
        options['people'][0].update(scale='4x2', cycle_start='2026-12-01')
        row = run(options, hours=80)
        days = sorted({slot['start'][:10] for slot in row['slots']})
        # 01-04/12 e 07-10/12 trabalhados, 11/12 é folga da escala e a tarefa termina em 15/12.
        self.assertEqual(days, ['2026-12-01', '2026-12-02', '2026-12-03', '2026-12-04',
                                '2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-14', '2026-12-15'])

    def test_a_pair_waits_until_both_members_are_present(self):
        options = solo(people=[dict(id='Ana', team='M'), dict(id='Bia', team='M')])
        options['teams'][0]['capacity'] = 2
        options['absences'] = [dict(person='Bia', kind='Atestado médico', start='2026-12-01', end='2026-12-02')]
        row = run(options, hours=8, crew=2)
        self.assertEqual(row['start'][:10], '2026-12-03')
        self.assertEqual(sorted(row['people']), ['Ana', 'Bia'])

    def test_overlapping_absences_are_rejected(self):
        with self.assertRaisesRegex(ValueError, 'sobrepostas'):
            motor.check_absences([dict(person='1', start='2026-12-01', end='2026-12-05'),
                                  dict(person='1', start='2026-12-05', end='2026-12-06')])
        with self.assertRaisesRegex(ValueError, 'inválido'):
            motor.check_absences([dict(person='1', start='2026-12-06', end='2026-12-05')])

    def test_absent_people_do_not_count_as_available_hours(self):
        options = solo(absences=[dict(person='Ana', kind='Férias', start='2026-12-01', end='2026-12-02')])
        result = schedule([job(duration=8, resource='')], options, annual_calendar(), START, START + timedelta(days=5),
                          allow_late=True)
        self.assertEqual(result['rows'][0]['start'][:10], '2026-12-03')


class CoverageByPerson(unittest.TestCase):
    def test_specialty_aliases_match_legacy_team_person_and_task_names(self):
        options = resources()
        options['teams'][0].update(origin='Borracharia', skills=['Borracharia'])
        options['people'][0]['skills'] = ['Estrutural/Caldeiraria']
        tasks = [job('A', sector='Rodante / Borracharia'), job('B', sector='Caldeiraria')]
        self.assertEqual(preflight(tasks, options), {})
        rows = {row['fleet']: row for row in schedule(tasks, options, annual_calendar(), START, START)['rows']}
        self.assertEqual(rows['A']['people'], ['Ana'])
        self.assertEqual(rows['B']['people'], ['Ana'])
        self.assertGreaterEqual(rows['B']['start'], rows['A']['end'])
        self.assertEqual(motor.continuity_key(tasks[0]), motor.continuity_key(job('A', sector='Borracharia')))

    def test_named_primary_and_support_can_cover_a_class_outside_the_team_group(self):
        options = resources()
        options['teams'][0].update(group='MOTOBOMBA', capacity=1)
        options['people'][0].update(classes=['Carretel Irrigador'], secondary_classes=['Eletrobomba'])
        tasks = [job('A', group='CARRETEL', **{'class': 'Carretel Irrigador'}),
                 job('B', group='ELETROBOMBA', **{'class': 'Eletrobomba'}),
                 job('C', group='OUTRO', **{'class': 'Outra classe'})]
        self.assertEqual(set(preflight(tasks, options)), {'C|1'})
        result = schedule(tasks, options, annual_calendar(), START, START)
        rows = {row['fleet']: row for row in result['rows']}
        self.assertEqual([rows[fleet]['people'] for fleet in ('A', 'B')], [['Ana'], ['Ana']])
        self.assertGreaterEqual(rows['B']['start'], rows['A']['end'])
        options['teams'][0]['classes'] = ['Carretel Irrigador']
        self.assertEqual(set(preflight(tasks, options)), {'B|1', 'C|1'})

    def test_individual_specialty_extends_team_coverage_without_extending_team_capacity(self):
        options = resources()
        options['teams'][1].update(capacity=1, origin='Elétrica')
        options['people'][2].update(skills=['Ar-condicionado'])
        options['people'].append(dict(id='Davi', team='E'))
        climate = job('A', sector='Ar-condicionado')
        electric = job('B', sector='Elétrica')
        self.assertEqual(preflight([climate, electric], options), {})
        rows = {row['fleet']: row for row in schedule([climate, electric], options, annual_calendar(), START, START)['rows']}
        self.assertEqual(rows['A']['people'], ['Caio'])
        self.assertEqual(rows['B']['people'], ['Davi'])
        self.assertGreaterEqual(rows['B']['start'], rows['A']['end'])
        options['people'].pop()
        self.assertEqual(preflight([climate, electric], options), {})
        options['people'][2]['skills'] = []
        self.assertEqual(preflight([climate], options)['A|1'][0], 'team')

    def test_primary_has_preference_and_support_covers_when_primary_is_absent(self):
        options = resources()
        options['people'][0].update(classes=['Carretel'], secondary_classes=['Motobomba'])
        options['people'][1].update(classes=['Motobomba'])
        task = job(**{'class': 'Motobomba'})
        available = schedule([task], options, annual_calendar(), START, START)['rows'][0]
        self.assertEqual(available['people'], ['Bia'])
        options['absences'] = [dict(person='Bia', start=str(START), end=str(START))]
        supported = schedule([task], options, annual_calendar(), START, START)['rows'][0]
        self.assertEqual(supported['people'], ['Ana'])
        self.assertEqual(available['start'], supported['start'])

    def test_support_accounts_for_intervening_specialty(self):
        first, other, last = [job('R', key, duration=hours) for key, hours in [('1', 1), ('2', 4), ('3', 1)]]
        other.update(sector='Elétrica', deps=[first['id']])
        last['deps'] = [other['id']]
        pending = {row['id']: row for row in (first, other, last)}
        self.assertEqual(motor.support_commitment([first['id'], last['id']], pending, {}), 360)
        other['deps'] = []
        self.assertEqual(motor.support_commitment([first['id'], last['id']], pending, {}), 300)

    def test_named_primary_precedes_team_generalist(self):
        options = resources()
        options['people'][1]['classes'] = ['Transbordos']
        task = job(**{'class': 'Transbordos'})
        plan = schedule([task], options, annual_calendar(), START, START)
        self.assertEqual(plan['rows'][0]['people'], ['Bia'])
        options['absences'] = [dict(person='Bia', start=str(START), end=str(START))]
        plan = schedule([task], options, annual_calendar(), START, START)
        self.assertEqual(plan['rows'][0]['people'], ['Ana'])

    def test_shared_crew_respects_combined_and_individual_class_capacity(self):
        options = resources()
        options['teams'][0].update(capacity=3, class_capacity={'Carretel': 1, 'Eletrobomba': 1})
        options['people'] = [
            dict(id='Railson', team='M', classes=['Motobomba']),
            dict(id='Francisco', team='M', classes=['Carretel'], secondary_classes=['Motobomba']),
            dict(id='Joel', team='M', classes=['Eletrobomba'], secondary_classes=['Carretel', 'Motobomba']),
        ]
        tasks = [job(fleet, duration=2, **{'class': classification}) for fleet, classification in
                 [('A', 'Motobomba'), ('B', 'Carretel'), ('C', 'Eletrobomba'),
                  ('D', 'Carretel'), ('E', 'Eletrobomba')]]
        result = schedule(tasks, options, annual_calendar(), START, START)
        self.assertFalse(result['errors'])
        rows = {row['fleet']: row for row in result['rows']}
        self.assertEqual([rows[fleet]['people'] for fleet in ('A', 'B', 'C')],
                         [['Railson'], ['Francisco'], ['Joel']])
        self.assertEqual(rows['A']['start'], rows['C']['start'])
        self.assertGreaterEqual(rows['D']['start'], rows['B']['end'])
        self.assertGreaterEqual(rows['E']['start'], rows['C']['end'])
        self.assertEqual(rows['E']['people'], ['Joel'])
        self.assertIn('classe Eletrobomba', preflight([job(crew=2, **{'class': 'Eletrobomba'})], options)['A|1'][1])

    def test_legacy_staffing_dates_do_not_override_the_habitual_team(self):
        options = resources()
        options['teams'][0].update(start='2027-01-01', periods=[dict(start='2027-01-01', capacity=2)])
        options['people'][0].update(start='2027-01-01',
                                    assignments=[dict(team='E', start=str(START), end=str(START))])
        result = schedule([job(crew=2)], options, annual_calendar(), START, START)
        self.assertEqual(sorted(result['rows'][0]['people']), ['Ana', 'Bia'])
        self.assertNotIn('periods', result['resources']['teams'][0])
        self.assertNotIn('assignments', result['resources']['people'][0])


class Resequencing(unittest.TestCase):
    def test_resource_comparison_ignores_display_names_and_legacy_loans(self):
        import planning
        approved = dict(people=[dict(id='Ana', team='M')], teams=[dict(id='M', capacity=2)],
                        boxes=[dict(id='01', capacity=3)], loans=[])
        current = dict(people=[dict(id='Ana', team='M', name='Ana Maria', classes=[])],
                       teams=[dict(id='M', capacity=2)], boxes=[dict(id='01', capacity=3, name='Oficina')], absences=[])
        self.assertFalse(planning.resources_changed(dict(resources=approved), current))
        current['people'][0].update(scale='4x2', cycle_start='2026-12-01')
        self.assertTrue(planning.resources_changed(dict(resources=approved), current))


class AvailabilityInvariants(unittest.TestCase):
    def test_nobody_works_while_absent_or_off_scale_in_random_scenarios(self):
        scales = ['5x1', '4x2', '6x2', '3x3', '5x2']
        for seed in range(60):
            with self.subTest(seed=seed):
                rnd = random.Random(1000 + seed)
                tasks, options, calendar = random_scenario(rnd)
                calendar['weekdays'] = rnd.choice([[0, 1, 2, 3, 4], [0, 1, 2, 3, 4, 5], list(range(7))])
                for person in options['people']:
                    if rnd.random() < .5:
                        person.update(scale=rnd.choice(scales), cycle_start=str(START + timedelta(days=rnd.randrange(-9, 9))))
                options['absences'] = []
                for person in options['people']:
                    if rnd.random() < .4:
                        first = START + timedelta(days=rnd.randrange(0, 20))
                        options['absences'].append(dict(person=person['id'], kind='Férias', start=str(first),
                                                        end=str(first + timedelta(days=rnd.randrange(0, 9)))))
                late = rnd.random() < .5
                result = schedule(copy.deepcopy(tasks), copy.deepcopy(options), calendar, START,
                                  START + timedelta(days=rnd.choice([30, 60])), allow_late=late)
                self.assertEqual(violations(tasks, options, calendar, result, late), [])


class WorkshopReleasePriority(unittest.TestCase):
    def test_option_prioritizes_ready_borracharia_that_frees_a_box(self):
        tomorrow=str(START+timedelta(days=1))
        options=solo(
            teams=[dict(id='M',skills=['Mecânica'],capacity=1),
                   dict(id='B',skills=['Borracharia'],capacity=1)],
            people=[dict(id='Ana',team='M'),dict(id='Bia',team='B')],
            boxes=[dict(id='P',kind='Principal',classes=[],capacity=1)])
        tasks=[
            job('900','1',resource='Principal',duration=8),
            job('900','2',resource='Principal',sector='Borracharia',deps=['900|1'],duration=1),
            job('100','1',sector='Borracharia',resource='',earliest=tomorrow,duration=8),
            job('100','2',resource='',deps=['100|1'],duration=1)]
        args=(tasks,options,annual_calendar(),START,START+timedelta(days=5))
        normal={row['id']:row for row in schedule(*args)['rows']}
        release={row['id']:row for row in schedule(*args,prioritize_box_release=True)['rows']}
        self.assertLess(normal['100|1']['start'],normal['900|2']['start'])
        self.assertLess(release['900|2']['start'],release['100|1']['start'])
        self.assertEqual(release['900|2']['people'],normal['900|2']['people'])

    def test_capacity_check_uses_crew_hours_and_absences(self):
        tomorrow=START+timedelta(days=1)
        options=resources()
        options['absences']=[dict(person='Ana',start=str(tomorrow),end=str(tomorrow))]
        tasks=[job(duration=14,crew=2,latest=str(tomorrow))]
        self.assertEqual(motor.team_deadline_shortfalls(tasks,options,annual_calendar(),START,tomorrow),
                         [dict(team='M',deadline=str(tomorrow),required=28,available=24,deficit=4)])


if __name__ == '__main__':
    unittest.main()
