import unittest
from datetime import datetime
from box_release import OFFICE_TZ
import operational_insights as i
from execution_policy import actual_state
import routine_preview
from test_routine_maintenance import Routine
import routine_maintenance as routine

NOW=datetime(2026,11,30,8,tzinfo=OFFICE_TZ)
class Insights(unittest.TestCase):
    def base(self):
        r=dict(id='A|1',fleet='A',group='Tratores',end='2026-12-02T16:30',box='M',people=['P'])
        return dict(config={'equipment':[{'fleet':'A','group':'Tratores'}]},baseline={'plan':{'rows':[r]}},tasks=[r],actual={},positions={},box_positions={},operational_agenda={'enabled':True,'entries':{'A':{'rows':[{**r,'end':'2026-12-03T16:30','slots':[{'start':'2026-12-03T12:30','end':'2026-12-03T16:30'}]}]}}})
    def test_projection_uses_operational_end(self):
        s=self.base();p=i.delivery(s,NOW);self.assertEqual(p['fleets'][0]['delta_days'],1);self.assertEqual(p['groups'][0]['late'],1)
    def test_extra_task_does_not_change_approved_deadline(self):
        s=self.base();extra=dict(s['tasks'][0],id='A|2',end='2026-12-20T16:30');s['tasks'].append(extra)
        result=i.delivery(s,NOW)['fleets'][0]
        self.assertEqual(result['approved'][:10],'2026-12-02');self.assertIsNone(result['projected'])
    def test_no_fake_projection_when_unreserved(self):
        s=self.base();s['operational_agenda']['entries'].clear();p=i.delivery(s,NOW);self.assertIsNone(p['projected']);self.assertEqual(p['unknown'],1)
    def test_blocked_fleet(self):
        s=self.base();s['actual']['A|1']={'status':'Em andamento','block':'Peça'};self.assertIsNone(i.delivery(s,NOW)['projected'])
    def test_scope_no_queue_forecast(self):
        s=self.base();s['scope']={'fleets':['A']};self.assertEqual(i.queue(s,NOW),{})
    def test_vacancy_requires_known_occupancy(self):
        s=self.base();s['box_positions']={'A':{'box':'M'}};s['box_admission']={'M':{'used':1,'free':0,'capacity':1}};s['operational_agenda']['entries']['A']['stays']=[dict(box='M',start='2026-11-30T07:30',end='2026-11-30T11:30')];self.assertTrue(i.queue(s,NOW)['M']['first_vacancy']);s['box_positions']['A']['inferred']=True;self.assertIsNone(i.queue(s,NOW)['M']['first_vacancy'])
    def test_diagnostics_cross_mode(self):
        s=self.base();s['actual']['A|1']=dict(status='Em andamento',actual_start='2026-11-30T07:30',people=['P'],pct=10);s['routine_orders']=[dict(id='O',fleet='B',stages=[dict(name='Rotina',status='Em andamento',people=['P'])])];r=i.diagnostics(s,NOW);self.assertEqual(sum(x['kind']=='Possível conflito de executante' for x in r),2);self.assertTrue(any(x['kind']=='Entrada física a conferir' for x in r))
    def test_shared_policy(self):
        actual_state('Encerrada',100,'2026-11-30T07:30','2026-11-30T08:00');
        for pct in (100,-1,float('nan')):
            with self.assertRaises(ValueError):actual_state('Em andamento',pct,'2026-11-30T07:30',None)
    def test_rebook_search_rollback_and_confirm(self):
        f=Routine();f.setUp();self.addCleanup(f.doCleanups);o=f.save(f.payload());p=dict(id=o['id'],version=o['version'],database_id=f.identity,stage=0,operation='rebook_stage',start='2026-12-01T07:30')
        with f.store.db(True,actor='tester') as db:
            before=routine.listing(db);audit=db.execute('SELECT count(*) FROM audit_event').fetchone()[0];options=routine_preview.alternatives(f.store,db,p,'tester',lambda _:None,f.grants,f.clock)['alternatives'];self.assertTrue(options);self.assertTrue(all(x['start'][:10]>='2026-12-02' for x in options));self.assertEqual(before,routine.listing(db));self.assertEqual(audit,db.execute('SELECT count(*) FROM audit_event').fetchone()[0]);chosen=options[0];again=routine_preview.rebook(f.store,db,{**p,'start':chosen['start']},'tester',lambda _:None,f.grants,f.clock);self.assertEqual(again['preview_token'],chosen['preview_token'])

    def test_reform_alternatives_do_not_write(self):
        from test_agenda_optimizer import Optimizer
        f=Optimizer();f.setUp();self.addCleanup(f.doCleanups)
        proposal=f.call('agenda_optimize',fleet='A',date='2026-11-30');f.call('agenda_save_optimized',fleet='A',date='2026-11-30',preview_token=proposal['preview_token'])
        with f.store.db() as db:before=f.store.config(db);base=f.store.baselines(db)[0]
        found=f.call('agenda_stage_alternatives',fleet='A',activity='A|1',date='2026-12-02')['alternatives'];self.assertTrue(found)
        with f.store.db() as db:self.assertEqual(f.store.config(db),before);self.assertEqual(f.store.baselines(db)[0],base)
        chosen=found[0];f.call('agenda_stage_save',fleet='A',activity='A|1',date=chosen['date'],preview_token=chosen['preview_token'])
        with f.store.db() as db:self.assertEqual(f.store.baselines(db)[0],base)
