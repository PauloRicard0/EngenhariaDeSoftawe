"""Explicit routine presence, post-pause departure and unchanged execution history."""
from copy import deepcopy
from datetime import timedelta
import json
import unittest

import operational_execution
import physical_registry
import physical_review
import routine_maintenance as routine
import storage
import test_routine_maintenance as fixtures


class RoutinePresence(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.Routine();self.f.setUp();self.addCleanup(self.f.doCleanups)

    def send(self,order,action,index=0,**extra):
        return self.f.save(dict(action=action,id=order['id'],version=order['version'],
                                database_id=self.f.identity,stage=index,**extra))

    def snapshot(self):
        with self.f.store.db() as db:
            return {table:[tuple(row) for row in db.execute('SELECT * FROM '+table)]
                    for table in ('routine_order','physical_fact','audit_event','actual','baseline')}

    def parallel(self):
        payload=self.f.payload()
        payload['stages'][0]['predecessors']=[]
        payload['stages'].append({**payload['stages'][0],'name':'Inspeção elétrica','people':['Q'],'predecessors':[]})
        return self.f.save(payload)

    def test_start_requires_actual_boolean_confirmation_atomically(self):
        order=self.f.save(self.f.payload());before=self.snapshot()
        for value in (None,False,1,'true'):
            with self.subTest(confirmed_entry=value),self.assertRaisesRegex(ValueError,'presença física'):
                self.send(order,'start',**({} if value is None else {'confirmed_entry':value}))
            self.assertEqual(self.snapshot(),before)
        started=self.send(order,'start',confirmed_entry=True)
        self.assertEqual(started['stages'][0]['status'],'Em andamento')

    def test_crew_preview_without_confirmation_never_confirms_real_entry(self):
        import operational_crew
        order=self.f.save(self.f.payload());before=self.snapshot()
        payload=dict(action='crew_alternatives',operation='start',id=order['id'],version=order['version'],
                     database_id=self.f.identity,stage=0,confirmed_entry=False)
        with self.f.store.db(True,actor='tester') as db:
            choices=operational_crew.alternatives(self.f.store,db,payload,'tester',lambda fleet:None,
                                                  ['edit'],self.f.clock,False)
        self.assertEqual({tuple(v) for v in choices['options']},{('P',),('Q',)})
        self.assertFalse(payload['confirmed_entry'])
        self.assertEqual(self.snapshot(),before)
        with self.assertRaisesRegex(ValueError,'presença física'):
            self.send(order,'start',people=['Q'],confirmed_entry=False)
        self.assertEqual(self.snapshot(),before)

    def test_enter_does_not_start_work_and_later_start_keeps_arrival(self):
        order=self.send(self.f.save(self.f.payload()),'enter',confirmed_entry=True)
        stage=order['stages'][0]
        self.assertEqual(stage['status'],'Programada');self.assertNotIn('actual_start',stage)
        self.assertEqual(stage['entry_confirmed_at'],'2026-11-30T08:00')
        with self.f.store.db() as db:
            self.assertEqual(routine.physical_positions(db)['A']['box'],'M')
            self.assertEqual(routine.active(db),[])
            self.assertEqual(list(operational_execution.live_claims(self.f.store,db,None,'2026-11-30T08:00')),[])
        self.f.clock+=timedelta(minutes=30)
        with self.f.store.db() as db:
            public=routine.public_orders(db,self.f.config,self.f.clock,{})[0]['stages'][0]
        self.assertEqual(public['actual_working_hours'],0)
        self.assertEqual(public['physical_elapsed_hours'],0.5)
        started=self.send(order,'start',confirmed_entry=True)
        self.assertEqual(started['stages'][0]['physical_start'],'2026-11-30T08:00')
        self.assertEqual(started['stages'][0]['actual_start'],'2026-11-30T08:30')
        with self.f.store.db() as db:
            moves=[row[0] for row in db.execute("SELECT action FROM audit_event WHERE entity='Movimento de box'")]
            self.assertEqual(moves,['Entrou'])

    def test_pause_keep_then_exit_preserves_pause_progress_and_return_history(self):
        order=self.send(self.f.save(self.f.payload()),'start',confirmed_entry=True)
        order=self.send(order,'progress',pct=40)
        self.f.clock+=timedelta(minutes=15)
        order=self.send(order,'suspend',reason='Material',remove_box=False)
        previous=deepcopy(order['stages'][0]);self.f.clock+=timedelta(minutes=30)
        order=self.send(order,'exit',confirmed_exit=True);stage=order['stages'][0]
        for field in ('actual_start','pct','start','end','impediment','impediment_history','paused'):
            self.assertEqual(stage[field],previous[field],field)
        self.assertTrue(stage['removed_from_box']);self.assertEqual(stage['physical_end'],'2026-11-30T08:45')
        self.assertNotIn('actual_end',stage)
        with self.f.store.db() as db:self.assertEqual(routine.physical_positions(db),{})
        order=self.send(order,'ready_return');self.f.clock+=timedelta(minutes=45)
        order=self.send(order,'resume',confirmed_entry=True);stage=order['stages'][0]
        self.assertEqual(stage['pct'],40);self.assertEqual(stage['actual_start'],previous['actual_start'])
        self.assertEqual(stage['physical_start'],'2026-11-30T09:30')
        self.assertEqual(stage['physical_visits_history'],[dict(start='2026-11-30T08:00',end='2026-11-30T08:45',box='M')])

    def test_parallel_departure_blocks_running_peer_and_then_releases_once(self):
        order=self.parallel();order=self.send(order,'start',0,confirmed_entry=True)
        order=self.send(order,'start',1,confirmed_entry=True)
        order=self.send(order,'suspend',0,reason='Material',remove_box=False)
        before=self.snapshot()
        with self.assertRaisesRegex(ValueError,'Inspeção elétrica'):
            self.send(order,'exit',0,confirmed_exit=True)
        self.assertEqual(self.snapshot(),before)
        order=self.send(order,'suspend',1,reason='Material',remove_box=False)
        saved=deepcopy(order['stages']);order=self.send(order,'exit',0,confirmed_exit=True)
        for before,after in zip(saved,order['stages']):
            self.assertTrue(after['paused']);self.assertTrue(after['removed_from_box'])
            self.assertEqual(after['impediment_history'],before['impediment_history'])
        with self.f.store.db() as db:
            self.assertEqual(routine.physical_positions(db),{})
            self.assertEqual([r[0] for r in db.execute("SELECT action FROM audit_event WHERE entity='Movimento de box'")],['Entrou','Saiu'])

    def test_departure_before_start_keeps_booking_and_archives_the_visit(self):
        order=self.f.save(self.f.payload());original=deepcopy(order['stages'][0])
        order=self.send(order,'enter',confirmed_entry=True);self.f.clock+=timedelta(minutes=15)
        order=self.send(order,'exit',confirmed_exit=True);stage=order['stages'][0]
        self.assertEqual(stage['status'],'Programada');self.assertNotIn('entry_confirmed_at',stage)
        for field in ('pct','start','end','planned_slots'):
            self.assertEqual(stage[field],original[field])
        self.assertNotIn('actual_start',stage);self.assertNotIn('paused',stage)
        self.f.clock+=timedelta(minutes=45)
        order=self.send(order,'start',confirmed_entry=True);stage=order['stages'][0]
        self.assertEqual(stage['physical_start'],'2026-11-30T09:00')
        self.assertEqual(stage['actual_start'],'2026-11-30T09:00')
        self.assertEqual(stage['physical_visits_history'],[dict(start='2026-11-30T08:00',end='2026-11-30T08:15',box='M')])

    def test_arrival_requires_confirmation_and_never_enters_before_booking(self):
        order=self.f.save(self.f.payload(start='2026-11-30T09:30',end='2026-11-30T11:30'))
        before=self.snapshot()
        for extra in ({},{'confirmed_entry':False}):
            with self.assertRaisesRegex(ValueError,'Confirme a entrada'):
                self.send(order,'enter',**extra)
            self.assertEqual(self.snapshot(),before)
        with self.assertRaisesRegex(ValueError,'horário programado'):
            self.send(order,'enter',confirmed_entry=True)
        self.assertEqual(self.snapshot(),before)

    def test_edit_after_prestart_exit_keeps_prior_visit_in_its_original_box(self):
        payload=self.f.payload();order=self.send(self.f.save(payload),'enter',confirmed_entry=True)
        self.f.clock+=timedelta(minutes=15);order=self.send(order,'exit',confirmed_exit=True)
        payload.update(version=order['version'],stages=[{**payload['stages'][0],
            'stage_id':order['stages'][0]['stage_id'],'box':'E','sector':'Elétrica','people':['R'],
            'start':'2026-11-30T09:30','end':'2026-11-30T10:30'}])
        order=self.f.save(payload)
        visit=dict(start='2026-11-30T08:00',end='2026-11-30T08:15',box='M')
        self.assertEqual(order['stages'][0]['physical_visits_history'],[visit])
        with self.f.store.db() as db:self.assertEqual(routine.physical_positions(db),{})
        self.f.clock=self.f.clock.replace(hour=9,minute=30)
        order=self.send(order,'start',confirmed_entry=True)
        self.assertEqual(order['stages'][0]['physical_visits_history'],[visit])
        self.assertEqual(order['stages'][0]['physical_start'],'2026-11-30T09:30')
        with self.f.store.db() as db:self.assertEqual(routine.physical_positions(db)['A']['box'],'E')

    def test_physical_arrival_can_wait_for_crew_but_start_revalidates_absence(self):
        order=self.f.save(self.f.payload())
        self.f.config['resources']['absences']=[dict(person='P',kind='Férias',start='2026-11-30',end='2026-11-30')]
        with self.f.store.db(True) as db:db.execute('UPDATE settings SET data=?',(storage.encode(self.f.config),))
        order=self.send(order,'enter',confirmed_entry=True);before=self.snapshot()
        with self.assertRaisesRegex(ValueError,'ausente'):
            self.send(order,'start',confirmed_entry=True)
        self.assertEqual(self.snapshot(),before)
        with self.f.store.db() as db:self.assertEqual(routine.physical_positions(db)['A']['box'],'M')

    def test_arrival_cannot_take_last_slot_from_released_priority_candidate(self):
        ordinary=self.f.save(self.f.payload(end='2026-11-30T08:30'))
        payload=self.f.payload(fleet='B',people=['Q'],start='2026-11-30T08:30',end='2026-11-30T09:30')
        payload['priority']='Emergencial';urgent=self.f.save(payload)
        self.f.clock=self.f.clock.replace(hour=9,minute=30);before=self.snapshot()
        with self.assertRaisesRegex(ValueError,'prioridade já liberada no box M: B'):
            self.send(ordinary,'enter',confirmed_entry=True)
        self.assertEqual(self.snapshot(),before)
        entered=self.send(urgent,'enter',confirmed_entry=True)
        self.assertEqual(entered['stages'][0]['status'],'Programada')
        self.assertNotIn('actual_start',entered['stages'][0])

    def test_arrival_preserves_priority_slots_when_box_has_spare_capacity(self):
        self.f.config['resources']['boxes'][0]['capacity']=2
        with self.f.store.db(True) as db:db.execute('UPDATE settings SET data=?',(storage.encode(self.f.config),))
        ordinary=self.f.save(self.f.payload(end='2026-11-30T08:30'))
        payload=self.f.payload(fleet='B',people=['Q'],start='2026-11-30T08:30',end='2026-11-30T09:30')
        payload['priority']='Emergencial';urgent=self.f.save(payload)
        self.f.clock=self.f.clock.replace(hour=9,minute=30)
        entered=self.send(ordinary,'enter',confirmed_entry=True)
        self.assertEqual(entered['stages'][0]['status'],'Programada')
        self.send(urgent,'enter',confirmed_entry=True)
        with self.f.store.db() as db:self.assertEqual(set(routine.physical_positions(db)),{'A','B'})

    def test_arrival_with_pending_predecessor_still_respects_released_priority(self):
        payload=self.f.payload(end='2026-11-30T08:30')
        payload['stages'].append({**payload['stages'][0],'name':'Conferência',
                                  'start':'2026-11-30T08:30','end':'2026-11-30T09:30'})
        ordinary=self.f.save(payload)
        urgent=self.f.payload(fleet='B',people=['Q'],start='2026-11-30T09:30',end='2026-11-30T10:30')
        urgent['priority']='Emergencial';self.f.save(urgent)
        self.f.clock=self.f.clock.replace(hour=10,minute=30);before=self.snapshot()
        with self.assertRaisesRegex(ValueError,'prioridade já liberada no box M: B'):
            self.send(ordinary,'enter',1,confirmed_entry=True)
        self.assertEqual(self.snapshot(),before)

    def test_actual_box_occupation_prevents_arrival_without_side_effects(self):
        order=self.f.save(self.f.payload())
        with self.f.store.db(True) as db:
            db.execute("INSERT INTO location(fleet,author,stamp,box) VALUES('B','tester','2026-11-30T07:30','M')")
        before=self.snapshot()
        with self.assertRaisesRegex(ValueError,'fisicamente ocupado'):
            self.send(order,'enter',confirmed_entry=True)
        self.assertEqual(self.snapshot(),before)

    def test_conflicting_physical_evidence_prevents_exit(self):
        order=self.send(self.f.save(self.f.payload()),'enter',confirmed_entry=True)
        with self.f.store.db(True) as db:
            db.execute("INSERT INTO location(fleet,author,stamp,box) VALUES('A','tester','2026-11-30T08:00','M')")
        before=self.snapshot()
        with self.assertRaises(physical_registry.PhysicalConflict):self.send(order,'exit',confirmed_exit=True)
        self.assertEqual(self.snapshot(),before)
        with self.f.store.db(True) as db:
            case=physical_review.cases(db)[0]
            physical_review.resolve(db,dict(fleet='A',token=case['token'],keep=[],reason='Inspeção física confirmou ausência',confirmed=True),
                                    'tester',self.f.clock)
            corrected=routine.listing(db)[0]
            self.assertNotIn('entry_confirmed_at',corrected['stages'][0])
            self.assertEqual(routine.physical_positions(db),{})
        self.f.clock+=timedelta(minutes=10)
        returned=self.send(corrected,'enter',confirmed_entry=True)
        self.assertEqual(returned['stages'][0]['entry_confirmed_at'],'2026-11-30T08:10')

    def test_an_entered_vehicle_cannot_be_cancelled_removed_or_moved_by_editing(self):
        payload=self.f.payload();order=self.send(self.f.save(payload),'enter',confirmed_entry=True)
        before=self.snapshot()
        requests=[dict(action='cancel'),dict(action='cancel_stage',reason='Teste'),
                  dict(action='rebook_stage',start='2026-12-02T08:00',cascade=True)]
        for request in requests:
            with self.subTest(request=request),self.assertRaisesRegex(ValueError,'retirada física'):
                self.send(order,**request)
            self.assertEqual(self.snapshot(),before)
        with self.assertRaisesRegex(ValueError,'retirada física'):
            self.f.save({**payload,'version':order['version'],'stages':[{**payload['stages'][0],'box':'E','sector':'Elétrica','people':['R']}]})
        self.assertEqual(self.snapshot(),before)
        edited=self.send(order,'edit_details',name='Conferência',os=order['os'])
        self.assertEqual(edited['stages'][0]['physical_start'],order['stages'][0]['physical_start'])
        self.assertEqual(edited['stages'][0]['entry_confirmed_at'],order['stages'][0]['entry_confirmed_at'])

    def test_entry_is_not_displaced_by_read_projections_or_made_productive(self):
        order=self.send(self.f.save(self.f.payload()),'enter',confirmed_entry=True)
        self.f.clock+=timedelta(hours=4);before=self.snapshot()
        with self.f.store.db() as db:
            projected=routine.effective_orders(db,self.f.config,self.f.clock,reform_plan={})[0]['stages'][0]
            public=routine.public_orders(db,self.f.config,self.f.clock,{})[0]['stages'][0]
            unknown=list(routine.uncertain_visits(db,self.f.clock,self.f.clock.date(),self.f.clock.date()))
        self.assertEqual(projected['start'],order['stages'][0]['start'])
        self.assertTrue(projected['operational_hold']);self.assertNotIn('actual_start',projected)
        self.assertEqual(public['actual_working_hours'],0);self.assertEqual(public['physical_elapsed_hours'],4)
        self.assertEqual(unknown[0]['people'],[])
        self.assertEqual(self.snapshot(),before)

    def test_rebooking_or_cancelling_a_predecessor_cannot_move_an_entered_successor(self):
        payload=self.f.payload(end='2026-11-30T09:00')
        payload['stages'].append({**payload['stages'][0],'name':'Conferência',
                                  'start':'2026-11-30T09:00','end':'2026-11-30T11:30'})
        order=self.f.save(payload);self.f.clock=self.f.clock.replace(hour=9)
        order=self.send(order,'enter',1,confirmed_entry=True);before=self.snapshot()
        for action,extra in [('rebook_stage',dict(start='2026-12-02T08:00',cascade=True)),
                             ('cancel_stage',dict(reason='Revisão'))]:
            with self.subTest(action=action),self.assertRaisesRegex(ValueError,'retirada'):
                self.send(order,action,0,**extra)
            self.assertEqual(self.snapshot(),before)

    def test_one_fleet_cannot_enter_two_boxes_even_before_any_work_starts(self):
        payload=self.f.payload(end='2026-11-30T09:00')
        payload['stages'].append({**payload['stages'][0],'name':'Elétrica','box':'E','sector':'Elétrica','people':['R'],
                                  'start':'2026-11-30T09:00','end':'2026-11-30T11:30'})
        order=self.send(self.f.save(payload),'enter',0,confirmed_entry=True)
        self.f.clock=self.f.clock.replace(hour=9);before=self.snapshot()
        with self.assertRaisesRegex(ValueError,'saída física anterior'):
            self.send(order,'enter',1,confirmed_entry=True)
        self.assertEqual(self.snapshot(),before)

    def test_entry_and_exit_require_current_version_and_edit_permission(self):
        original=self.f.save(self.f.payload());order=self.send(original,'enter',confirmed_entry=True)
        before=self.snapshot()
        with self.assertRaisesRegex(ValueError,'outro usuário'):
            self.send(original,'exit',confirmed_exit=True)
        with self.assertRaises(PermissionError):
            self.f.save(dict(action='exit',id=order['id'],version=order['version'],database_id=self.f.identity,
                             stage=0,confirmed_exit=True),grants=['plan'])
        with self.assertRaisesRegex(ValueError,'Confirme a retirada'):
            self.send(order,'exit',confirmed_exit=False)
        self.assertEqual(self.snapshot(),before)

    def test_parallel_arrivals_share_one_position_and_one_movement(self):
        order=self.parallel();order=self.send(order,'enter',0,confirmed_entry=True)
        order=self.send(order,'enter',1,confirmed_entry=True)
        with self.f.store.db() as db:
            position=routine.physical_positions(db)['A']
            self.assertEqual(position['box'],'M');self.assertTrue(position['parallel'])
            self.assertEqual(len(list(db.execute("SELECT action FROM audit_event WHERE entity='Movimento de box'"))),1)
        order=self.send(order,'start',1,confirmed_entry=True)
        with self.assertRaisesRegex(ValueError,'Inspeção elétrica'):
            self.send(order,'exit',0,confirmed_exit=True)
        order=self.send(order,'suspend',1,reason='Material',remove_box=False)
        order=self.send(order,'exit',0,confirmed_exit=True)
        self.assertEqual(order['stages'][0]['status'],'Programada')
        self.assertEqual(order['stages'][1]['status'],'Em andamento')
        with self.f.store.db() as db:
            self.assertEqual(routine.physical_positions(db),{})
            events=[r[0] for r in db.execute("SELECT after_data FROM audit_event WHERE entity='Movimento de box'")]
            self.assertEqual(json.loads(events[-1])['box'],'')


if __name__=='__main__':unittest.main()
