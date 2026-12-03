"""Etapa apontada fora do plano aprovado conta no realizado, e a escala de frotas continua valendo."""
import json
import unittest
from support import freeze_module

# Module fixtures are not inherited from the imported integration test.
setUpModule, tearDownModule = freeze_module()
from datetime import timedelta

import planning
from app import today
from test_curva import task
from test_scope import ScopeFixture


class OutsideApprovedPlan(ScopeFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.extra = task('30', group='B', stage='9', backlog=10, duration=2, deps=[], **{'class': 'Reboques'})
        with self.store.db(True, actor='Preparação') as db:
            db.execute('INSERT INTO activity VALUES(?,?,?,?)',
                       (self.extra['id'], '30', '9', json.dumps(self.extra)))
        self.day = today() - timedelta(days=1)
        while self.day.weekday() > 4:
            self.day -= timedelta(days=1)

    def record(self, pct, status='Em andamento', end=''):
        state = self.request(self.admin, 'state')[1]
        payload = dict(id=self.extra['id'], version=state['actual'].get(self.extra['id'], {}).get('version', 0),
                       status=status, pct=pct, actual_start=f'{self.day}T08:00', actual_end=end,
                       block='', note='', confirmed=True, people=['Ana'], start_roster_confirmed=True)
        self.assertEqual(self.request(self.admin, 'actual', payload)[0], 200)

    def progress(self, client, fleet='30'):
        return self.request(client, 'fleet-progress', dict(fleets=[fleet], cut=str(today())))[1]['fleets'][fleet]

    def test_partial_progress_outside_the_plan_counts_hours_and_backlog(self):
        before = self.progress(self.admin)
        self.assertEqual(before['outside_counted'], 0)
        self.record(50)
        after = self.progress(self.admin)
        self.assertEqual(after['outside_activity_count'], 1)
        self.assertEqual(after['outside_counted'], 1)
        self.assertAlmostEqual(after['backlog_hours'], before['backlog_hours'])
        self.assertEqual(after['extra_backlog_hours'], 10)
        self.assertAlmostEqual(after['realized_hours'], before['realized_hours'])
        self.assertEqual(after['extra_realized_hours'], 5)

    def test_the_progress_curve_and_the_unstarted_work(self):
        ids = [row['id'] for row in self.state('admin')['baseline']['plan']['rows']] + [self.extra['id']]
        cut = str(today())
        plain = self.request(self.admin, 'physical', dict(ids=ids, cut=cut))[1]
        self.assertNotIn('outside', plain)
        self.record(0)  # 0% não entra: o backlog aprovado não cresce por etapa sem avanço
        self.assertNotIn('outside', self.request(self.admin, 'physical', dict(ids=ids, cut=cut))[1])
        self.record(40)
        counted = self.request(self.admin, 'physical', dict(ids=ids, cut=cut))[1]
        self.assertEqual(counted['outside']['count'], 1)
        self.assertAlmostEqual(counted['outside']['backlog'], 10)
        self.assertAlmostEqual(counted['outside']['realized'], 4)
        self.assertAlmostEqual(counted['denominator'], plain['denominator'])
        self.assertAlmostEqual(counted['operational_scope']['denominator'], plain['denominator'] + 10)
        self.assertEqual(counted['real'], plain['real'])
        self.assertAlmostEqual(sum(counted['operational_scope']['real'].values()), sum(plain['real'].values()) + 4)
        self.assertEqual(counted['planned'], plain['planned'])
        self.assertEqual(counted['approved_scope'],plain['approved_scope'])

    def test_without_an_approved_plan_the_curve_has_nothing_to_compare(self):
        """Sem baseline, os adicionais exibem o avanço medido e a curva aprovada fica sem comparação."""
        self.record(50)
        with self.store.db(True, actor='Teste') as db:
            config, _ = self.store.config(db)
            planning.clear_current(db, config, planning.current_baseline(db))
        result = self.request(self.admin, 'physical', dict(ids=[self.extra['id']], cut=str(today())))[1]
        self.assertEqual(result['denominator'], 0)
        self.assertEqual(result['real'], {})
        self.assertEqual(result['outside']['count'], 1)
        self.assertEqual(result['operational_scope']['denominator'], 10)

    def test_each_scope_only_sees_its_own_fleets(self):
        self.record(60)
        ids = [self.extra['id']]
        cut = str(today())
        self.assertEqual(self.request(self.login('avulsa'), 'physical', dict(ids=ids, cut=cut))[1]['outside']['count'], 1)
        group_a = self.request(self.login('grupoa'), 'physical', dict(ids=ids, cut=cut))[1]
        self.assertNotIn('outside', group_a)
        self.assertEqual(group_a['denominator'], 0)
