import unittest
import operational_agenda as agenda
import routine_maintenance as routine
import routine_preview
from test_agenda_optimizer import Optimizer
from test_routine_maintenance import Routine

class ExactDragDate(unittest.TestCase):
    def test_reform_thursday_to_wednesday_not_previous_sunday(self):
        f=Optimizer();f.setUp();self.addCleanup(f.doCleanups)
        p=f.call('agenda_optimize',fleet='A',date='2026-11-30')
        f.call('agenda_save_optimized',fleet='A',date='2026-11-30',preview_token=p['preview_token'])
        p=f.call('agenda_stage_preview',fleet='A',activity='A|1',date='2026-12-03')
        f.call('agenda_stage_save',fleet='A',activity='A|1',date='2026-12-03',preview_token=p['preview_token'])
        with f.store.db() as db: baseline=f.store.baselines(db)[0]
        with self.assertRaises(ValueError):f.call('agenda_stage_preview',fleet='A',activity='A|1',date='2026-11-29')
        p=f.call('agenda_stage_preview',fleet='A',activity='A|1',date='2026-12-02')
        self.assertEqual(p['entry']['rows'][1]['start'][:10],'2026-12-02')
        self.assertEqual(p['entry']['rows'][0]['start'][:10],'2026-11-30')
        f.call('agenda_stage_save',fleet='A',activity='A|1',date='2026-12-02',preview_token=p['preview_token'])
        with f.store.db() as db:
            self.assertEqual(f.store.baselines(db)[0],baseline)
            self.assertEqual(agenda.get(f.store.config(db)[0])['entries']['A']['rows'][1]['start'][:10],'2026-12-02')
    def test_routine_thursday_to_wednesday_preserves_prior_stage(self):
        f=Routine();f.setUp();self.addCleanup(f.doCleanups)
        payload=f.payload();payload['stages'].append(dict(payload['stages'][0],name='Etapa 2',start='2026-12-03T07:30',end='2026-12-03T11:30'))
        o=f.save(payload)
        req=dict(id=o['id'],version=o['version'],database_id=f.identity,stage=1,operation='rebook_stage',start='2026-12-02T07:30',cascade=True)
        with f.store.db(True) as db:
            p=routine_preview.rebook(f.store,db,req,'admin',lambda *x:None,['plan'],f.clock)
            self.assertEqual(p['changes'][0]['stage'],1)
            self.assertEqual(p['changes'][0]['start'],'2026-12-02T07:30')
            self.assertEqual(routine.listing(db)[0]['stages'][1]['start'],'2026-12-03T07:30')
        o=f.save({**req,'action':'rebook_stage'})
        self.assertEqual(o['stages'][0]['start'],'2026-11-30T07:30')
        self.assertEqual(o['stages'][1]['start'],'2026-12-02T07:30')
