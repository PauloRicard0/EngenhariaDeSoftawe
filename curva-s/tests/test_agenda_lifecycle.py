import unittest
from datetime import datetime
import operational_agenda as agenda, live_agenda, agenda_adherence, routine_maintenance as routine
from box_release import OFFICE_TZ
from test_live_agenda import LiveAgenda

class Lifecycle(unittest.TestCase):
    def setUp(self):
        self.fixture=LiveAgenda(); self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.store=self.fixture.store; self.clock=self.fixture.clock
    def call(self,action,**kw):
        with self.store.db(True,actor='tester') as db:
            _,rev=self.store.config(db)
            if action=='agenda_suspend' and kw.get('remove_box') is True:
                from physical_registry import current_reform
                kw.setdefault('previous_id',current_reform(db).get(kw['fleet'],{}).get('id'))
                kw.setdefault('confirmed_exit',True)
            if action=='agenda_resume':
                from physical_registry import current_reform
                kw.setdefault('previous_id',current_reform(db).get(kw['fleet'],{}).get('id'))
                kw.setdefault('versions',{k:r['version'] for k,r in self.store.actual(db).items() if k.startswith(kw['fleet']+'|') and r.get('paused')})
                kw.setdefault('start_roster_confirmed',True)
            return agenda.handle(self.store,db,dict(action=action,database_id=self.store.identity(db),revision=rev,**kw),'tester',lambda f:None,['plan','edit'],self.clock,unrestricted=True)
    def test_suspend_outside_and_no_resurrection(self):
        with self.store.db(True) as db:
            baseline=self.store.baselines(db)[0]
            db.execute('INSERT INTO location(fleet,author,stamp,box) VALUES(?,?,?,?)',('A','tester','2026-11-30T10:30:00+00:00','M'))
        self.call('agenda_suspend',fleet='A',reason='Peça indisponível',remove_box=True)
        with self.store.db() as db:
            raw,_=self.store.config(db); projected=live_agenda.project(self.store,db,raw,self.clock)
            self.assertEqual(self.store.baselines(db)[0],baseline)
            self.assertEqual(self.store.actual(db)['A|0']['pct'],50)
            self.assertTrue(self.store.actual(db)['A|0']['paused'])
            self.assertNotIn('A',agenda.get(projected)['entries'])
            self.assertFalse(any(x['fleet']=='A' for x in agenda.plan(projected)['stays']))
            actual=self.store.actual(db); pos=routine.current_positions(self.store,db,raw,agenda.execution_plan(raw,baseline['plan']),self.clock)
            effective=agenda.operation_plan(projected,baseline['plan'])
            display=live_agenda.display_queue_plan(raw,baseline['plan'],actual,pos,self.clock,effective)
            self.assertFalse(any(x['fleet']=='A' for x in display['rows']))
            self.assertEqual(pos['A']['box'],'')
        preview=self.call('agenda_residual',fleet='A',date='2026-12-03')
        self.call('agenda_save_residual',fleet='A',date='2026-12-03',preview_token=preview['preview_token'])
        with self.store.db() as db:
            raw,_=self.store.config(db);self.assertTrue(agenda.get(raw)['entries']['A']['resume_booked'])
            self.assertTrue(self.store.actual(db)['A|0']['paused'])
            self.assertEqual(agenda.get(raw)['withdrawn']['A']['kind'],'suspended')
        self.clock=datetime.fromisoformat(preview['entry']['rows'][0]['start']).replace(tzinfo=OFFICE_TZ)
        self.call('agenda_reactivate',fleet='A',confirmed=True)
        self.call('agenda_resume',fleet='A',confirmed_entry=True)
        with self.store.db() as db:
            self.assertFalse(self.store.actual(db)['A|0']['paused'])
            self.assertEqual(self.store.baselines(db)[0],baseline)
    def test_withdraw_dependent_stage_and_original_commitment(self):
        self.call('agenda_withdraw',fleet='B',activity='B|0',reason='Remanejamento')
        with self.store.db() as db:
            cfg,_=self.store.config(db); state=agenda.get(cfg);self.assertNotIn('B',state['entries']);self.assertEqual(set(state['withdrawn']['B']['ids']),{'B|0','B|1'})
            base,_=self.store.baselines(db); history=agenda_adherence.history(db,cfg,self.store.actual(db),base['plan'])
            b=[r for r in history if r['fleet']=='B'];self.assertEqual(len(b),2);self.assertTrue(all(r['cancelled'] for r in b))
            self.assertEqual(len(agenda_adherence.history(db,cfg,self.store.actual(db),base['plan'],lambda f:f=='B')),2)
    def test_keep_physical_box_and_release_people(self):
        with self.store.db(True) as db:
            db.execute('INSERT INTO location(fleet,author,stamp,box) VALUES(?,?,?,?)',('A','tester','2026-11-30T10:30:00+00:00','M'))
        self.call('agenda_suspend',fleet='A',reason='Peça',remove_box=False)
        with self.store.db() as db:
            cfg,_=self.store.config(db);projected=live_agenda.project(self.store,db,cfg,self.clock)
            self.assertTrue(any(h['fleet']=='A' for h in agenda.plan(projected)['stays']))
            self.assertFalse(any(r['fleet']=='A' for r in agenda.plan(projected)['rows']))
