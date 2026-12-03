import unittest
from datetime import timedelta

import planning
import routine_maintenance as routine
from storage import encode
import test_routine_maintenance as fixtures


class WeeklyRevision(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.Routine()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)

    def test_ready_waits_for_physical_entry(self):
        f = self.f
        order = f.action(f.save(f.payload()), 'start')
        order = f.action(order, 'suspend', remove_box=True, reason='Rolamento')
        f.clock += timedelta(minutes=20)
        order = f.action(order, 'ready_return')
        stage = order['stages'][0]
        self.assertLess(stage['queue_since'], stage['ready_at'])
        self.assertEqual(stage['impediment_history'][-1]['end'], stage['ready_at'])
        with f.store.db() as db:
            self.assertFalse(routine.physical_positions(db))
        order = f.action(order, 'resume', confirmed_entry=True)
        self.assertFalse(order['stages'][0]['paused'])

    def test_correct_finish_then_reopen_with_box_occupied(self):
        f = self.f
        order = f.action(f.save(f.payload()), 'start')
        f.clock += timedelta(hours=1)
        order = f.action(order, 'finish', confirmed_exit=True)
        f.action(f.save(f.payload(fleet='B',people=['Q'])), 'start')
        order = f.action(order,'edit_details',actual_end='2026-11-30T08:50',name='Reparo',os=order['os'],
                         history_action='correct',history_reason='Retificação do horário de conclusão')
        self.assertEqual(order['stages'][0]['status'],'Encerrada')
        order = f.action(order,'reopen',reason='Baixa indevida')
        with self.assertRaises(ValueError):
            f.action(order,'resume',confirmed_entry=True)
        with f.store.db() as db:
            self.assertEqual(set(routine.physical_positions(db)),{'B'})

    def test_publish_preserves_mixed_work(self):
        f = self.f
        f.action(f.save(f.payload()),'start')
        f.save({**f.payload(fleet='B',start='2026-12-02T07:30',end='2026-12-02T11:30'),'type':'Preventiva'})
        row=dict(id='C|1',group='Máquinas',fleet='C',box='E',people=['R'],backlog=1,start='2026-12-03T07:30',end='2026-12-03T08:30',slots=[])
        plan=dict(rows=[row],start=row['start'],end=row['end'],calendar=f.config['calendar'])
        with f.store.db(True,actor='tester') as db:
            db.execute('INSERT INTO activity VALUES(?,?,?,?)',(row['id'],'C','1',encode(row)))
            db.execute('INSERT INTO actual VALUES(?,1,?)',(row['id'],encode(dict(status='Em andamento',pct=50,paused=True,actual_start='2026-11-30T07:30'))))
            f.store.user("tester","Fixture-password-23","administrador",db=db)
            previous=planning.add_plan_version(db,plan,'tester',f.clock.isoformat())
            base,_=f.store.baselines(db)
            actual=f.store.actual(db)
            orders=routine.listing(db)
            _,revision=f.store.config(db)
            job=dict(id='sim23',owner='tester',state='ready',parent=previous,revision=revision,result=plan)
            impact=planning.review(job,revision,base,actual)
            self.assertEqual(impact['execution_count'],1)
            routine.require_forecastable(db,f.clock)
            routine.check_plan(db,f.config,plan)
            planning.publish(db,job,'tester',f.clock.isoformat())
            self.assertEqual(f.store.actual(db),actual)
            self.assertEqual(routine.listing(db),orders)
