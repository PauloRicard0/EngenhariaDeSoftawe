"""Known manual reconciliation of calendar exposure, overlapping stops and cutoff cohorts."""
import unittest
from datetime import datetime

import reliability


def order(ident, fleet, entered, closed=None, **changes):
    return dict(os=ident,equipment=fleet,entered=entered,closed=closed,communicated=None,
                motive='Corretiva não planejada',workshop='Mecânica',agent='Oficina',system='Motor',backlog_hours=0,**changes)


class IndicatorTraceability(unittest.TestCase):
    def setUp(self):
        self.start=datetime(2026,3,1);self.end=datetime(2026,3,3);self.now=datetime(2026,3,10)
        self.meta={'A':{'group':'Tratores'},'B':{'group':'Tratores'},'C':{'group':'Colhedoras'},'D':{'group':'Colhedoras','archived':True}}
        self.options={**reliability.DEFAULT_SETTINGS,'coverage_start':'2026-03-01','coverage_end':'2026-03-02',
                      'coverage_fleets':['A','B','C'],'fleet_periods':'B;2026-03-02;'}
        self.rows=[order('1','A','2026-03-01T08:00','2026-03-01T18:00'),
                   order('2','A','2026-03-01T12:00','2026-03-02T04:00'),
                   order('3','A','2026-03-02T20:00','2026-03-03T08:00'),
                   order('4','B','2026-02-28T12:00','2026-03-02T06:00'),
                   order('5','X','2026-03-01T00:00','2026-03-02T00:00'),
                   order('6','A',None),order('7','D','2026-03-01T08:00','2026-03-01T18:00'),
                   order('8','A','2026-02-01T08:00','2026-02-01T18:00')]

    def report(self, filters=None,options=None):
        return reliability.compute(self.rows,options or self.options,self.now,start=self.start,end=self.end,equipment_meta=self.meta,filters=filters)

    def test_denominators_reconcile_overlaps_open_cut_and_groups(self):
        result=self.report();audit=result['audit']
        self.assertEqual(audit['denominators'],dict(exposure_hours=120,stopped_hours=30,operating_hours=90,failures=3,closed_failures=3,repair_hours=68))
        self.assertEqual((result['availability'],result['mtbf'],result['mttr']),(75,30,22.67))
        self.assertEqual((result['quality']['overlap_hours'],result['open_failures'],result['backlog']['open']),(6,1,0))
        tractor=next(g for g in result['groups'] if g['name']=='Tratores')
        self.assertEqual((tractor['exposure_hours'],tractor['stopped_hours'],tractor['failures'],tractor['availability'],tractor['mtbf'],tractor['mttr']),(72,30,3,58.33,14,22.67))
        self.assertEqual(sum(g['exposure_hours'] for g in result['groups']),audit['denominators']['exposure_hours'])
        self.assertEqual(sum(g['stopped_hours'] for g in result['groups']),audit['denominators']['stopped_hours'])
        self.assertEqual(audit['population'],dict(registered=4,eligible=3,confirmed=3,evidence_only=0,inactive=1,insufficient=0))
        self.assertEqual(sum(audit['order_disposition'].values()),8)
        self.assertEqual(audit['order_disposition'],dict(included=4,outside_catalog=1,filtered_out=0,without_entry=1,without_exposure=1,outside_period=1))
        self.assertEqual(audit['cutoff'],'2026-03-03T00:00')
        legacy=self.report(options={**self.options,'mttr_cohort':'entered_period'})
        self.assertEqual((legacy['audit']['denominators']['closed_failures'],legacy['audit']['denominators']['repair_hours'],legacy['mttr']),
                         (2,26,13))

    def test_history_explains_each_failure_and_clips_open_at_cut(self):
        result=self.report({'equipment':'A'})
        history={r['os']:r for r in result['history']}
        self.assertEqual(set(history),{'1','2','3'})
        self.assertTrue(history['3']['failure_counted']);self.assertTrue(history['3']['open_at_cut'])
        self.assertFalse(history['3']['repair_counted']);self.assertIsNone(history['3']['repair_hours'])
        self.assertEqual(history['3']['stopped_hours'],4)
        self.assertEqual(sum(r['stopped_hours'] for r in history.values())-result['quality']['overlap_hours'],result['stopped_hours'])
        self.assertEqual(sum(r['repair_hours'] or 0 for r in history.values()),result['audit']['denominators']['repair_hours'])

    def test_incomplete_coverage_is_not_assumed_available(self):
        result=self.report(options={**self.options,'coverage_start':'','coverage_end':''})
        self.assertEqual(result['equipment'],2)
        self.assertEqual(result['calendar_hours'],72)
        self.assertEqual(result['audit']['population']['insufficient'],1)
        self.assertEqual(result['audit']['population']['evidence_only'],2)
        self.assertEqual(result['audit']['population']['confirmed'],0)

    def test_group_filter_recomputes_denominators_not_average_of_percentages(self):
        result=self.report({'group':'Tratores'})
        self.assertEqual(result['availability'],58.33)
        self.assertEqual(result['audit']['denominators']['operating_hours'],42)
        self.assertEqual({r['equipment'] for r in result['equipment_metrics']},{'A','B'})
        self.assertEqual(result['audit']['filters'],{'group':'Tratores'})

    def test_history_is_paged_without_silent_top_200_loss(self):
        self.rows=[order(str(i),'A','2026-03-01T08:00','2026-03-01T09:00') for i in range(201)]
        first=self.report({'equipment':'A'});second=self.report({'equipment':'A','history_page':'1'})
        self.assertEqual((len(first['history']),len(second['history']),first['history_total'],second['history_pages']),(200,1,201,2))
        self.assertEqual(len({r['os'] for r in first['history']+second['history']}),201)
        self.assertEqual(first['availability'],second['availability'])
        self.assertEqual(self.report({'equipment':'A','history_page':'9999'})['history_page'],1)
        with self.assertRaisesRegex(ValueError,'histórico inválida'):self.report({'equipment':'A','history_page':'bad'})

    def test_empty_source_never_fabricates_ratios_without_coverage(self):
        self.rows=[]
        result=self.report(options={**self.options,'coverage_start':'','coverage_end':''})
        self.assertIsNone(result['availability']);self.assertIsNone(result['mtbf']);self.assertIsNone(result['mttr'])
        self.assertEqual(result['audit']['source_orders'],0)
        self.assertEqual(result['audit']['denominators']['exposure_hours'],0)


if __name__=='__main__':unittest.main()
