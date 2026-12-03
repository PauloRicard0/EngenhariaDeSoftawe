"""Regression scenarios for shared operational commands, calendars and history."""
import copy
import unittest

import execution_fields
import operational_calendar
import operational_execution
import physical_registry
import routine_maintenance as routine
import standards
import storage
import test_routine_maintenance as fixtures


class Operational(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.Routine();self.f.setUp();self.addCleanup(self.f.doCleanups)

    def send(self,order,action,index=0,**extra):
        if action=='start':extra.setdefault('confirmed_entry',True)
        return self.f.save(dict(id=order['id'],version=order['version'],database_id=self.f.identity,
                                action=action,stage=index,**extra))

    def parallel(self):
        p=self.f.payload()
        p['stages'][0]['predecessors']=[]
        p['stages'].append({**p['stages'][0],'name':'Inspeção independente','people':['Q'],'predecessors':[]})
        return p

    def test_individual_calendar_and_physical_clock_are_distinct(self):
        f=self.f
        f.config['resources']['people'][0]['shifts']='06:00-12:00\n13:00-18:00'
        f.config['resources']=standards.normalize_resources(f.config['resources'])
        with f.store.db(True) as db:db.execute('UPDATE settings SET data=?',(storage.encode(f.config),))
        f.clock=f.clock.replace(hour=6)
        order=self.send(f.save(f.payload(start='2026-11-30T06:00',end='2026-11-30T07:00')),'start')
        f.clock=f.clock.replace(hour=7)
        order=self.send(order,'finish',confirmed_exit=True)
        with f.store.db() as db:
            stage=routine.public_orders(db,f.config,f.clock,{})[0]['stages'][0]
        self.assertEqual((stage['planned_working_hours'],stage['actual_working_hours']),(1,1))
        self.assertEqual(stage['planned_days'],stage['actual_days'])
        self.assertEqual((stage['physical_working_hours'],stage['physical_elapsed_hours']),(0,1))
        changed=copy.deepcopy(f.config);changed['resources']['people'][0]['shifts']=[['10:00','11:00']]
        self.assertEqual(operational_calendar.metrics(order['stages'][0],changed,f.clock)['actual_working_hours'],1)
        legacy=copy.deepcopy(order['stages'][0]);legacy.pop('calendar_basis');legacy.pop('work_calendar_history')
        legacy['calendar']=f.config['calendar']
        self.assertEqual(operational_calendar.metrics(legacy,changed,f.clock)['actual_working_hours'],1)

    def test_parallel_work_one_position_and_one_exit(self):
        order=self.f.save(self.parallel())
        order=self.send(order,'start',0);order=self.send(order,'start',1)
        with self.f.store.db() as db:
            positions=physical_registry.projected(db,{})
            self.assertEqual(list(positions),['A']);self.assertEqual(positions['A']['box'],'M')
            self.assertTrue(positions['A']['parallel']);self.assertFalse(positions['A'].get('reconciliation'))
            self.assertEqual({p for p,*_ in operational_execution.live_claims(self.f.store,db,None,'2026-11-30T08:00')},{'P','Q'})
        with self.assertRaisesRegex(ValueError,'outras etapas'):
            self.send(order,'finish',0,confirmed_exit=True)
        order=self.send(order,'finish',0,keep_box=True)
        with self.f.store.db() as db:
            self.assertEqual({p for p,*_ in operational_execution.live_claims(self.f.store,db,None,'2026-11-30T08:00')},{'Q'})
        self.send(order,'finish',1,confirmed_exit=True)
        with self.f.store.db() as db:
            self.assertEqual(physical_registry.projected(db,{}),{})
            self.assertEqual([r[0] for r in db.execute("SELECT action FROM audit_event WHERE entity='Movimento de box' ORDER BY id")],['Entrou','Saiu'])

    def test_parallel_cannot_share_person_or_two_boxes(self):
        p=self.parallel();p['stages'][1]['people']=['P']
        with self.assertRaisesRegex(ValueError,'executantes distintos'):self.f.save(p)
        p=self.parallel();p['stages'][1]['box']='M2'
        self.f.config['resources']['boxes'].append(dict(id='M2',name='Outro box',kind='Principal',classes=[],capacity=1))
        with self.f.store.db(True) as db:db.execute('UPDATE settings SET data=?',(storage.encode(self.f.config),))
        with self.assertRaisesRegex(ValueError,'dois boxes'):self.f.save(p)

    def test_default_sequence_and_explicit_dependencies(self):
        p=self.parallel();p['stages'][1].pop('predecessors')
        with self.assertRaisesRegex(ValueError,'predecessoras'):self.f.save(p)
        p=self.parallel();p['stages'][1]['predecessors']=[1]
        with self.assertRaisesRegex(ValueError,'anteriores'):self.f.save(p)

    def test_cancel_and_cascade_leave_independent_branch(self):
        p=self.parallel()
        for stage in p['stages']:stage['end']='2026-11-30T09:30'
        p['stages'].append({**p['stages'][0],'name':'Conferência final','start':'2026-11-30T09:30','end':'2026-11-30T11:30','predecessors':[0]})
        order=self.f.save(p)
        order=self.send(order,'rebook_stage',0,start='2026-11-30T12:30',end='2026-11-30T14:30',cascade=True)
        self.assertEqual(order['stages'][1]['start'],'2026-11-30T07:30')
        self.assertEqual(order['stages'][2]['start'],'2026-11-30T14:30')
        order=self.send(order,'cancel_stage',0,reason='Escopo retirado')
        self.assertEqual([s['status'] for s in order['stages']],['Cancelada','Programada','Cancelada'])

    def test_parallel_removal_requires_all_work_paused(self):
        order=self.f.save(self.parallel());order=self.send(order,'start',0);order=self.send(order,'start',1)
        with self.assertRaisesRegex(ValueError,'Pause as outras'):
            self.send(order,'suspend',0,reason='Material',remove_box=True)
        order=self.send(order,'suspend',0,reason='Material',remove_box=False)
        order=self.send(order,'suspend',1,reason='Material',remove_box=True)
        self.assertTrue(all(s['removed_from_box'] for s in order['stages']))
        with self.f.store.db() as db:self.assertEqual(physical_registry.projected(db,{}),{})
        order=self.send(order,'ready_return',0)
        order=self.send(order,'resume',0,confirmed_entry=True)
        order=self.send(order,'ready_return',1)
        order=self.send(order,'resume',1,confirmed_entry=True)
        with self.f.store.db() as db:self.assertFalse(physical_registry.projected(db,{})['A'].get('reconciliation'))

    def test_multishift_suggestion_respects_holiday_and_reports_budget(self):
        p=self.f.payload(start='2026-11-30T07:30',end='2026-12-02T11:30')
        stage={**p['stages'][0],'multi_shift':True}
        with self.f.store.db() as db:
            before=routine.listing(db)
            result=routine.suggest(self.f.store,db,dict(action='suggest',database_id=self.f.identity,fleet='A',stage=stage,crew=1),lambda f:None,self.f.grants,self.f.clock)
            self.assertEqual(routine.listing(db),before)
        self.assertTrue(result['alternatives']);self.assertTrue(result['search']['multi_shift'])
        self.assertFalse(result['search']['global_optimization']);self.assertEqual(result['search']['duration_minutes'],720)
        for candidate in result['alternatives']:
            slots=routine.stage_slots(routine.motor.crew_calendar(self.f.config,candidate['people']),candidate)
            self.assertAlmostEqual(sum((b-a).total_seconds()/60 for a,b in slots),720)
            self.assertNotIn('2026-12-01',{str(a.date()) for a,b in slots})

    def test_causes_have_stable_ids_and_preserve_legacy_text(self):
        catalog=execution_fields.impediment_catalog(self.f.config)
        changed=copy.deepcopy(catalog)
        next(c for c in changed if c['code']=='material')['label']='Materiais pendentes'
        saved=execution_fields.normalize_impediment_catalog(changed,catalog)
        config={**self.f.config,'impediment_causes':saved}
        normalized=execution_fields.cause_data(dict(impediment_code='material',impediment_note='Mangueira'),{},config)
        self.assertEqual(normalized['impediment'],'Materiais pendentes: Mangueira')
        legacy=execution_fields.cause_data({'impediment':'Peças antigas'}, {},config)
        self.assertEqual((legacy['impediment'],legacy['impediment_code'],legacy['impediment_note']),('Peças antigas','other','Peças antigas'))
        order=self.send(self.f.save(self.f.payload()),'start')
        order=self.send(order,'progress',pct=10,impediment_code='material',impediment_note='Mangueira')
        self.assertEqual(order['stages'][0]['impediment_history'][0]['code'],'material')
        order=self.send(order,'progress',pct=15)
        self.assertEqual(order['stages'][0]['impediment_code'],'material')
        original=copy.deepcopy(order['stages'][0]['impediment_history'])
        self.f.config['impediment_causes']=saved
        with self.f.store.db(True) as db:
            db.execute('UPDATE settings SET data=?',(storage.encode(self.f.config),))
        order=self.send(order,'progress',pct=20,impediment_code='material',impediment_note='Mangueira')
        self.assertEqual(order['stages'][0]['impediment_history'],original)
        self.assertEqual(order['stages'][0]['impediment_label'],'Materiais pendentes')


class Historical(unittest.TestCase):
    def setUp(self):
        import test_box_exit
        from support import start_clock
        self.clock=start_clock();self.addCleanup(self.clock.stop)
        self.f=test_box_exit.Integration();self.f.setUp();self.addCleanup(self.f.tearDown)
        self.f.add_fleet(('D','1','Principal'))

    def test_history_is_explicit_and_overlap_requires_review(self):
        from motor import STATES
        f=self.f;f.enter('A','LUB',exceptional=True)
        self.assertEqual(f.report('A|1',STATES[1],people=['P1'])[0],200)
        code,body=f.report('D|1',STATES[2],people=['P1'],history_action='',history_reason='')
        self.assertEqual(code,422,body)
        code,body=f.report('D|1',STATES[2],people=['P1'],history_action='register',history_reason='Registro atrasado conferido')
        self.assertEqual(code,409,body);review=body['historical_review']
        self.assertTrue(review['conflicts']);self.assertTrue(review['requires_approval'])
        code,body=f.report('D|1',STATES[2],people=['P1'],history_action='register',history_reason='Registro atrasado conferido',history_token=review['token'],history_conflicts_confirmed=True)
        self.assertEqual(code,403,body)
        payload=dict(id='D|1',version=0,status=STATES[2],pct=100,actual_start='2026-11-25T08:00',actual_end='2026-11-25T10:00',
                     people=['P1'],start_roster_confirmed=True,confirmed=True,history_action='register',history_reason='Registro atrasado conferido',
                     history_token=review['token'],history_conflicts_confirmed=True)
        code,body=f.request(f.admin,'actual',payload)
        self.assertEqual(code,200,body)
        with f.store.db() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM audit_event WHERE entity='Revisão de execução histórica'").fetchone()[0],1)
            self.assertNotIn('D',physical_registry.current_reform(db))
            self.assertEqual(f.store.actual(db)['D|1']['historical_reviews'][0]['reviewed_conflicts'],1)

    def test_clean_history_is_allowed_without_artificial_physical_entry(self):
        from motor import STATES
        code,body=self.f.report('D|1',STATES[2],people=['P2'],history_action='register',history_reason='Serviço encerrado antes da implantação')
        self.assertEqual(code,200,body)
        with self.f.store.db() as db:self.assertNotIn('D',physical_registry.current_reform(db))


if __name__=='__main__':unittest.main()
