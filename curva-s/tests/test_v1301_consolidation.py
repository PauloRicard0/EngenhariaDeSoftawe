import unittest
from test_routine_maintenance import Routine
import routine_preview, routine_maintenance as routine, layout

class Consolidation(unittest.TestCase):
    def setUp(self):
        self.f=Routine();self.f.setUp();self.addCleanup(self.f.doCleanups)
    def test_rebooking_preview_rolls_back(self):
        f=self.f;p=f.payload();p['stages'].append(dict(p['stages'][0],name='Etapa 2',start='2026-12-02T07:30',end='2026-12-02T11:30'));o=f.save(p)
        with f.store.db(True,actor='tester') as db:
            before=routine.listing(db);audit=db.execute('SELECT count(*) FROM audit_event').fetchone()[0]
            result=routine_preview.rebook(f.store,db,dict(id=o['id'],version=o['version'],database_id=f.identity,stage=0,operation='rebook_stage',start='2026-12-02T09:30'),'tester',lambda _:None,f.grants,f.clock)
            self.assertEqual(len(result['changes']),2);self.assertEqual(result['changes'][0]['old_start'],'2026-11-30T07:30');self.assertEqual(result['changes'][1]['start'],'2026-12-02T14:30');self.assertTrue(result['preview_token']);self.assertEqual(routine.listing(db),before);self.assertEqual(db.execute('SELECT count(*) FROM audit_event').fetchone()[0],audit)
    def test_progress_notes(self):
        f=self.f;o=f.action(f.save(f.payload()),'start');o=f.action(o,'progress',pct=30,notes='Inspeção realizada');self.assertEqual(o['stages'][0]['notes'],'Inspeção realizada')
    def test_optional_modules(self):
        self.assertEqual(layout.normalize_layout({'optional_modules':{'costs':False,'finance':True}})['optional_modules'],{'costs':False})
        with self.assertRaises(ValueError):layout.normalize_layout({'optional_modules':{'unknown':False}})
    def test_simultaneous_resume_requires_distinct_crews(self):
        from test_agenda_lifecycle import Lifecycle
        from datetime import datetime
        from box_release import OFFICE_TZ
        import storage
        f=Lifecycle();f.setUp();self.addCleanup(f.doCleanups)
        f.call('agenda_suspend',fleet='A',reason='Peça',remove_box=True)
        f.clock=datetime(2026,12,3,8,tzinfo=OFFICE_TZ)
        with f.store.db(True) as db:
            base,_=f.store.baselines(db)
            self.assertTrue(any(r['id']=='A|1' for r in base['plan']['rows']))
            db.execute('INSERT INTO actual(id,version,data) VALUES(?,?,?)',('A|1',1,storage.encode(dict(status='Em andamento',pct=50,actual_start='2026-11-30T07:30',people=['P'],paused=True))))
        f.call('agenda_reactivate',fleet='A',confirmed=True)
        with f.store.db() as db:before=f.store.actual(db)
        with self.assertRaisesRegex(ValueError,'compartilham executantes'):f.call('agenda_resume',fleet='A',confirmed_entry=True)
        with f.store.db() as db:self.assertEqual(f.store.actual(db),before)
