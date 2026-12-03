"""Physical exits validate live work and evidence before changing any history."""
import copy
import unittest

import operational_agenda
import physical_registry
import reform_physical
import storage
from operational_errors import PhysicalDecision
from physical_occupancy import record_reform
from planning import Conflict
import test_agenda_lifecycle as agenda_fixtures
import test_routine_maintenance as routine_fixtures


def snapshot(store):
    with store.db() as db:
        return dict(actual=store.actual(db), config=store.config(db), baseline=store.baselines(db),
                    locations=[tuple(row) for row in db.execute('SELECT * FROM location ORDER BY id')],
                    physical=[tuple(row) for row in db.execute('SELECT * FROM physical_fact ORDER BY id')],
                    audit=[tuple(row) for row in db.execute('SELECT * FROM audit_event ORDER BY id')])


def add_work(store, key='A|outside', **changes):
    task=dict(id=key,fleet='A',stage=key.split('|')[-1],activity='Inspeção independente',
              sector='Mecânica',resource='Principal',group='Máquinas',deps=[],backlog=4,crew=1,
              duration=4,os='1001',**{'class':'Trator'})
    task.update(changes)
    actual=dict(status='Em andamento',pct=25,actual_start='2026-11-30T07:30',people=['P'])
    with store.db(True) as db:
        db.execute('INSERT INTO activity VALUES(?,?,?,?)',(key,'A',task['stage'],storage.encode(task)))
        db.execute('INSERT INTO actual VALUES(?,?,?)',(key,1,storage.encode(actual)))
    return task


class DepartureGates(unittest.TestCase):
    def setUp(self):
        self.f=routine_fixtures.Routine();self.f.setUp();self.addCleanup(self.f.doCleanups)

    def enter(self):
        with self.f.store.db(True) as db:
            return record_reform(db,'A','tester',self.f.clock.isoformat(),'M')

    def guard(self, **options):
        with self.f.store.db() as db:
            return reform_physical.require_departure(self.f.store,db,self.f.config,'A','M',
                observed=self.f.clock,**options)

    def test_generic_resource_without_fixed_box_blocks_physical_exit(self):
        add_work(self.f.store);self.enter();before=snapshot(self.f.store)
        with self.assertRaisesRegex(PhysicalDecision,r'A\|outside'):
            self.guard()
        self.assertEqual(snapshot(self.f.store),before)

    def test_all_parallel_physical_work_must_be_paused(self):
        add_work(self.f.store,'A|1');add_work(self.f.store,'A|2');self.enter()
        before=snapshot(self.f.store);proposed=copy.deepcopy(before['actual'])
        proposed['A|1']['paused']=True
        with self.assertRaisesRegex(PhysicalDecision,r'A\|2'):
            self.guard(reports=proposed)
        proposed['A|2']['paused']=True
        self.assertEqual(self.guard(reports=proposed)['box'],'M')
        self.assertEqual(snapshot(self.f.store),before,'A validação da pausa proposta não grava apontamentos')

    def test_total_impediment_still_requires_an_explicit_pause(self):
        add_work(self.f.store);self.enter()
        reports=snapshot(self.f.store)['actual'];reports['A|outside'].update(block='Peça',block_scope='total')
        with self.assertRaises(PhysicalDecision):self.guard(reports=reports)
        reports['A|outside']['paused']=True
        self.assertEqual(self.guard(reports=reports)['box'],'M')

    def test_future_closure_and_divergent_assignment_cannot_release_vehicle(self):
        task=add_work(self.f.store,required_box='E');self.enter()
        reports=snapshot(self.f.store)['actual']
        reports[task['id']].update(status='Encerrada',pct=100,actual_end='2026-11-30T10:00')
        with self.assertRaises(PhysicalDecision):self.guard(reports=reports)
        reports[task['id']]['actual_end']='2026-11-30T07:45'
        self.assertEqual(self.guard(reports=reports)['box'],'M')

    def test_nonphysical_work_does_not_acquire_a_box_implicitly(self):
        add_work(self.f.store,resource='');self.enter()
        self.assertEqual(self.guard()['box'],'M')

    def test_routine_presence_cannot_be_released_by_reform(self):
        order=self.f.action(self.f.save(self.f.payload()),'start',confirmed_entry=True)
        before=snapshot(self.f.store)
        with self.assertRaisesRegex(ValueError,'corretiva/preventiva'):
            self.guard()
        self.assertEqual(snapshot(self.f.store),before)
        self.assertEqual(order['stages'][0]['status'],'Em andamento')

    def test_reconciliation_blocks_departure_even_when_reform_is_paused(self):
        add_work(self.f.store);self.enter()
        with self.f.store.db(True) as db:
            physical_registry.append_order(db,dict(id='legacy-routine',fleet='A'),'position',
                self.f.clock.isoformat(),'tester',[dict(stage='0',box='E',stamp=self.f.clock.isoformat(),uncertain=False)])
        before=snapshot(self.f.store);reports=copy.deepcopy(before['actual']);reports['A|outside']['paused']=True
        with self.assertRaises(physical_registry.PhysicalConflict):self.guard(reports=reports)
        self.assertEqual(snapshot(self.f.store),before)

    def test_missing_and_stale_position_tokens_are_rejected(self):
        for payload,current in [({},{}),({'previous_id':None},{'id':1}),({'previous_id':1},{'id':2}),
                                ({'previous_id':True},{'id':1}),({'previous_id':'1'},{'id':1})]:
            with self.subTest(payload=payload,current=current):
                with self.assertRaises(Conflict):reform_physical.require_expected_position(payload,current)
        reform_physical.require_expected_position({'previous_id':None},{})
        reform_physical.require_expected_position({'previous_id':1},{'id':1})

    def test_confirmation_distinguishes_entry_exit_and_transfer(self):
        for body,destination,origin in [({},'M',None),({},'','M'),({'confirmed_entry':True},'E','M'),
                                        ({'confirmed_exit':True},'E','M'),({'confirmed_entry':'true'},'M',None)]:
            with self.subTest(body=body,destination=destination,origin=origin):
                with self.assertRaises(PhysicalDecision):reform_physical.require_confirmation(body,destination,origin)
        reform_physical.require_confirmation({'confirmed_entry':True},'M',None)
        reform_physical.require_confirmation({'confirmed_exit':True},'','M')
        reform_physical.require_confirmation({'confirmed_entry':True,'confirmed_exit':True},'E','M')


class AgendaDeparture(unittest.TestCase):
    def setUp(self):
        self.f=agenda_fixtures.Lifecycle();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.store=self.f.store
        with self.store.db(True) as db:
            self.position=record_reform(db,'A','tester',self.f.clock.isoformat(),'M')

    def payload(self):
        with self.store.db() as db:
            _,revision=self.store.config(db)
            return dict(action='agenda_suspend',database_id=self.store.identity(db),revision=revision,
                fleet='A',reason='Aguardando peça',remove_box=True,confirmed_exit=True,previous_id=self.position)

    def send(self, payload):
        with self.store.db(True,actor='tester') as db:
            return operational_agenda.handle(self.store,db,payload,'tester',lambda fleet:None,
                ['plan','edit'],self.f.clock,unrestricted=True)

    def test_omitted_confirmation_or_old_position_rolls_back_everything(self):
        for field,value in [('confirmed_exit',False),('previous_id',None),('revision',-1)]:
            before=snapshot(self.store);payload=self.payload();payload[field]=value
            with self.subTest(field=field):
                with self.assertRaises((ValueError,Conflict)):self.send(payload)
                self.assertEqual(snapshot(self.store),before)
        before=snapshot(self.store);payload=self.payload();payload.pop('previous_id')
        with self.assertRaises(Conflict):self.send(payload)
        self.assertEqual(snapshot(self.store),before)

    def test_suspension_includes_registered_activity_outside_baseline_before_exit(self):
        add_work(self.store)
        with self.store.db() as db:baseline=self.store.baselines(db)[0]
        self.send(self.payload())
        with self.store.db() as db:
            actual=self.store.actual(db)
            self.assertTrue(actual['A|outside']['paused'])
            self.assertTrue(actual['A|0']['paused'])
            self.assertEqual(physical_registry.current_reform(db)['A']['box'],'')
            self.assertEqual(self.store.baselines(db)[0],baseline)

    def test_inconsistent_physical_evidence_cannot_be_bypassed_from_agenda(self):
        with self.store.db(True) as db:
            physical_registry.append_order(db,dict(id='legacy-routine',fleet='A'),'position',
                self.f.clock.isoformat(),'tester',[dict(stage='0',box='E',stamp=self.f.clock.isoformat(),uncertain=False)])
        before=snapshot(self.store)
        with self.assertRaises(physical_registry.PhysicalConflict):self.send(self.payload())
        self.assertEqual(snapshot(self.store),before)

    def test_suspend_then_remove_keeps_original_pause_and_progress(self):
        initial=snapshot(self.store)
        self.f.call('agenda_suspend',fleet='A',reason='Peça',remove_box=False)
        paused=snapshot(self.store)['actual']['A|0']
        self.assertEqual(len(paused['pause_history']),1)
        self.send(self.payload())
        after=snapshot(self.store)
        self.assertEqual(after['actual']['A|0'],paused,'Retirada posterior preserva motivo, início, avanço e versão da pausa')
        self.assertEqual(after['baseline'],initial['baseline'])
        self.assertEqual(len(after['locations']),len(initial['locations'])+1)
        with self.store.db() as db:self.assertEqual(physical_registry.current_reform(db)['A']['box'],'')

    def test_suspension_without_departure_does_not_require_a_position_token(self):
        before=snapshot(self.store);payload=self.payload();payload['remove_box']=False
        payload.pop('previous_id');payload.pop('confirmed_exit')
        self.send(payload);after=snapshot(self.store)
        self.assertTrue(after['actual']['A|0']['paused'])
        self.assertEqual(after['locations'],before['locations'])
        self.assertEqual(after['baseline'],before['baseline'])


if __name__=='__main__':unittest.main()
