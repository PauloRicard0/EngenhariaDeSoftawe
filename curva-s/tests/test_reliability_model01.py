"""Regressões do painel executivo: universo fechado ao cadastro, cobertura, ranking global e distribuição."""
import unittest
from datetime import datetime
import reliability

NOW = datetime(2026, 3, 10)
START, END = datetime(2026,3,1), datetime(2026,3,3)
def order(os, fleet, motive='Corretiva não planejada', entered='2026-03-01T08:00', closed='2026-03-01T18:00'):
    return dict(os=os,equipment=fleet,motive=motive,entered=entered,closed=closed,communicated=None,
                workshop='Oficina',agent='Agente',system='Motor',backlog_hours=0)

def report(rows, meta, filters=None):
    return reliability.compute(rows, reliability.DEFAULT_SETTINGS, NOW,start=START,end=END,equipment_meta=meta,filters=filters)

class Model01(unittest.TestCase):
    def test_registered_only_and_no_artificial_availability(self):
        meta={'01':{'group':'Tratores'},'02':{'group':'Tratores'},'03':{'group':'Colhedoras'}}
        rows=[order('a','01'),order('b','X'),order('c','02',entered='2026-02-01T08:00',closed='2026-02-01T18:00')]
        r=report(rows,meta)
        self.assertEqual((r['equipment'],r['registered'],r['calendar_hours'],r['stopped_hours'],r['failures']),(1,3,48,10,1))
        self.assertEqual(r['availability'],79.17)
        self.assertEqual(r['quality']['excluded_orders'],1)
        self.assertEqual(r['groups'][0]['availability'],79.17)
        self.assertIsNone(r['groups'][1]['availability'])
        self.assertEqual(r['groups'][0]['registered'],2)
        self.assertEqual(r['total_orders'],1)
        self.assertEqual(report(rows,{})['equipment'],0)
        self.assertIsNone(report(rows,{})['availability'])
        self.assertEqual(report(rows,meta,{'equipment':'X'})['equipment'],0)
    def test_distributions_and_ranks_from_all_eligible_fleets(self):
        meta={str(i):{'group':'Tratores'} for i in range(25)}
        rows=[order(str(i),str(i),closed='2026-03-01T09:00') for i in range(25)]
        # Frota 24 tem a maior duração de reparo; ranking independente de disponibilidade.
        rows[-1]=order('24','24',closed='2026-03-01T20:00')
        rows += [order('p','0','Preventiva',closed='2026-03-01T16:00'),order('r','0','Reforma'),order('x','999')]
        r=report(rows,meta)
        self.assertEqual(r['total_orders'],27)
        self.assertEqual(sum(x['count'] for x in r['distribution']),27)
        self.assertEqual(r['rankings']['mttr'][0]['equipment'],'24')
        self.assertEqual(len(r['rankings']['mtbf']),10)
        self.assertEqual(r['stopped_hours'],43) # 24*1 + 12 + 7 overlap-adjusted preventive
        h=report(rows,meta,{'equipment':'24'})
        self.assertEqual(h['history_total'],1)
        self.assertEqual(h['history'][0]['os'],'24')
    def test_missing_failure_values_not_ranked(self):
        r=report([order('p','01','Preventiva')],{'01':{'group':'Tratores'}})
        self.assertEqual(r['rankings']['mtbf'],[])
        self.assertEqual(r['rankings']['mttr'],[])
        self.assertEqual(len(r['rankings']['availability']),1)
    def test_exclude_groups_recalculates_all_and_periods(self):
        meta={'01':{'group':'Tratores'},'02':{'group':'Colhedoras'},'03':{'group':'Tratores'}}
        rows=[order('a','01'),order('b','02'),order('p','01','Preventiva',closed='2026-03-01T12:00'),order('x','X')]
        r=report(rows,meta,{'exclude_groups':['Colhedoras']})
        self.assertEqual((r['registered'],r['equipment'],r['failures'],r['total_orders']),(2,1,1,2))
        self.assertEqual(r['distribution_hours'],14)
        self.assertEqual(r['stopped_hours'],10)
        self.assertEqual([g['name'] for g in r['groups']],['Tratores'])
        self.assertEqual([x['equipment'] for x in r['rankings']['availability']],['01'])
        self.assertAlmostEqual(sum(x['hour_share'] for x in r['distribution']),100,places=1)
        empty=report(rows,meta,{'exclude_groups':['Colhedoras','Tratores']})
        self.assertIsNone(empty['availability'])
        self.assertEqual(empty['distribution_hours'],0)
        for days in (7,15):
            a,b=reliability.period({'preset':str(days)},NOW)
            self.assertEqual((b-a).days,days)
    def test_confirmed_calendar_without_orders_and_carryover(self):
        options=dict(reliability.DEFAULT_SETTINGS,coverage_start='2026-03-01',coverage_end='2026-03-02',coverage_fleets=['01','02'],
                     fleet_periods='02;2026-03-02;')
        meta={'01':{},'02':{},'03':{'archived':True}}
        rows=[order('a','01',entered='2026-02-28T15:00',closed='2026-03-01T12:00')]
        r=reliability.compute(rows,options,NOW,start=START,end=END,equipment_meta=meta)
        self.assertEqual((r['equipment'],r['calendar_hours'],r['stopped_hours'],r['no_stop']), (2,72,12,1))
        self.assertEqual(r['availability'],83.33)
        self.assertIsNone(r['mtbf'])
        self.assertEqual(r['mttr'],21)  # Fechada no período, embora iniciada no dia anterior.
        self.assertEqual(r['months'][0]['calendar'],72)
        self.assertEqual(r['groups'][0]['availability'],83.33)
        r=reliability.compute([],options,NOW,start=START,end=END,equipment_meta=meta)
        self.assertEqual(r['availability'],100)
        r=reliability.compute([],dict(options,coverage_end='2026-03-01'),NOW,start=START,end=END,equipment_meta=meta)
        self.assertIsNone(r['availability'])

    def test_old_settings_cannot_expand_scope(self):
        s=reliability.normalize_settings(dict(failure=['falha'],downtime=['falha'],target_availability=80,universe='pcm'))
        self.assertEqual(s['universe'],'registered')

if __name__=='__main__': unittest.main()
