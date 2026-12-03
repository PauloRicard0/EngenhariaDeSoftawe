"""Physical movement contracts through authenticated HTTP, including atomic refusal."""
from copy import deepcopy
from http.server import ThreadingHTTPServer
import threading
import unittest

import planning
import routine_maintenance
from recovery_check import content_hashes
from storage import encode
from support import freeze_module
from test_curva import Quiet
import test_routine_maintenance as routine_fixtures
from test_scope import ScopeFixture


setUpModule, tearDownModule = freeze_module('2026-11-30 11:00:00')


class RoutineMovementsHTTP(ScopeFixture, unittest.TestCase):
    def setUp(self):
        self.fixture=routine_fixtures.Routine()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.store,self.path=self.fixture.store,self.fixture.path
        self.store.user('admin','admin-pass-2026','administrador')
        self.store.user('operator','operator-pass-2026','encarregado',permissions=['edit'])
        self.store.user('planner','planner-pass-2026','planejador',permissions=['plan'])
        self.server=ThreadingHTTPServer(('127.0.0.1',0),Quiet)
        self.server.store=self.store
        self.server.planning,self.server.secure=planning.SimulationWorker(self.store),False
        self.server.login_lock,self.server.attempts=threading.Lock(),{}
        thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        self.admin=self.login('admin')

    def create(self,parallel=False):
        payload=self.fixture.payload()
        if parallel:
            payload['stages'][0]['predecessors']=[]
            payload['stages'].append({**payload['stages'][0],
                                      'name':'Inspeção independente','people':['Q'],'predecessors':[]})
        code,response=self.request(self.admin,'routine',payload)
        self.assertEqual(code,200,response)
        return response['order']

    def command(self,order,action,stage=0,client=None,**extra):
        return self.request(client or self.admin,'routine',dict(
            database_id=self.fixture.identity,id=order['id'],version=order['version'],
            action=action,stage=stage,**extra))

    def accepted(self,order,action,stage=0,**extra):
        code,response=self.command(order,action,stage,**extra)
        self.assertEqual(code,200,response)
        return response['order']

    def stored(self,ident):
        with self.store.db() as db:
            return next(row for row in routine_maintenance.listing(db) if row['id']==ident)

    def business_state(self):
        hashes=content_hashes(self.path)
        return {name:hashes[name] for name in ('routine_order','actual','baseline','location','physical_fact','audit_event')}

    def test_entry_is_visible_before_start_without_productive_hours_and_can_leave(self):
        order=self.create()
        entered=self.accepted(order,'enter',confirmed_entry=True)
        stage=entered['stages'][0]
        self.assertEqual(stage['status'],'Programada')
        self.assertFalse(stage.get('actual_start'))
        self.assertTrue(stage['entry_confirmed_at'])
        code,state=self.request(self.admin,'state')
        self.assertEqual(code,200,state)
        self.assertEqual(state['box_positions']['A']['box'],'M')
        public=next(row for row in state['routine_orders'] if row['id']==order['id'])['stages'][0]
        self.assertFalse(public.get('actual_start'))
        self.assertEqual(public.get('actual_working_hours',0),0)
        left=self.accepted(entered,'exit',confirmed_exit=True)
        self.assertEqual(left['stages'][0]['status'],'Programada')
        self.assertFalse(left['stages'][0].get('actual_start'))
        self.assertFalse(left['stages'][0].get('entry_confirmed_at'))
        self.assertNotIn('A',self.request(self.admin,'state')[1]['box_positions'])

    def test_start_requires_explicit_confirmation_and_preserves_an_existing_arrival(self):
        order=self.create()
        for confirmation in ({},{'confirmed_entry':False}):
            before=self.business_state()
            code,error=self.command(order,'start',**confirmation)
            self.assertEqual(code,422,error)
            self.assertEqual(self.business_state(),before)
        entered=self.accepted(order,'enter',confirmed_entry=True)
        arrival=entered['stages'][0]['physical_start']
        started=self.accepted(entered,'start',confirmed_entry=True)
        self.assertEqual(started['stages'][0]['physical_start'],arrival)
        self.assertTrue(started['stages'][0]['actual_start'])
        with self.store.db() as db:
            movements=[row[0] for row in db.execute("SELECT action FROM audit_event WHERE entity='Movimento de box' ORDER BY id")]
        self.assertEqual(movements,['Entrou'])

    def test_paused_equipment_can_leave_later_without_reopening_pause_or_changing_progress(self):
        order=self.accepted(self.create(),'start',confirmed_entry=True)
        order=self.accepted(order,'progress',pct=45)
        paused=self.accepted(order,'suspend',reason='Aguardando material',remove_box=False)
        original=deepcopy(paused['stages'][0])
        before=self.business_state()
        code,error=self.command(paused,'exit')
        self.assertEqual(code,422,error)
        self.assertEqual(self.business_state(),before)
        left=self.accepted(paused,'exit',confirmed_exit=True)
        stage=left['stages'][0]
        for field in ('actual_start','pct','impediment','impediment_history','paused'):
            self.assertEqual(stage.get(field),original.get(field),field)
        self.assertTrue(stage['removed_from_box'])
        self.assertNotIn('A',self.request(self.admin,'state')[1]['box_positions'])
        ready=self.accepted(left,'ready_return')
        resumed=self.accepted(ready,'resume',confirmed_entry=True)
        self.assertFalse(resumed['stages'][0]['paused'])
        self.assertEqual(resumed['stages'][0]['pct'],45)
        self.assertEqual(resumed['stages'][0]['actual_start'],original['actual_start'])
        self.assertEqual(self.request(self.admin,'state')[1]['box_positions']['A']['box'],'M')

    def test_parallel_departure_is_refused_atomically_until_other_stage_is_paused(self):
        order=self.create(parallel=True)
        order=self.accepted(order,'start',0,confirmed_entry=True)
        order=self.accepted(order,'start',1,confirmed_entry=True)
        order=self.accepted(order,'suspend',0,reason='Material',remove_box=False)
        before=self.business_state()
        code,error=self.command(order,'exit',0,confirmed_exit=True)
        self.assertEqual(code,422,error)
        self.assertEqual(self.business_state(),before)
        order=self.accepted(order,'suspend',1,reason='Material',remove_box=False)
        left=self.accepted(order,'exit',0,confirmed_exit=True)
        self.assertTrue(all(stage['paused'] and stage['removed_from_box'] for stage in left['stages']))
        with self.store.db() as db:
            self.assertEqual(routine_maintenance.physical_positions(db),{})
            exits=db.execute("SELECT COUNT(*) FROM audit_event WHERE entity='Movimento de box' AND action='Saiu'").fetchone()[0]
        self.assertEqual(exits,1)

    def test_entry_replay_is_idempotent_and_stale_exit_does_not_move_the_fleet(self):
        order=self.create()
        payload=dict(id=order['id'],version=order['version'],stage=0,action='enter',
                     database_id=self.fixture.identity,confirmed_entry=True,replay_if_committed=True)
        code,result=self.request(self.admin,'routine',payload)
        self.assertEqual(code,200,result)
        before=self.business_state()
        self.assertEqual(self.request(self.admin,'routine',payload)[0],200)
        self.assertEqual(self.business_state(),before)
        code,error=self.command(order,'exit',confirmed_exit=True)
        self.assertEqual(code,409,error)
        self.assertEqual(self.business_state(),before)

    def test_entry_permission_and_fleet_scope_are_rechecked_by_the_server(self):
        order=self.create()
        planner=self.login('planner')
        operator=self.login('operator')
        with self.store.db(True) as db:
            db.execute('UPDATE users SET scope=? WHERE name=?',
                       (encode(dict(fleets=['B'],groups=[],classes=[])),'operator'))
        before=self.business_state()
        code,error=self.command(order,'enter',client=planner,confirmed_entry=True)
        self.assertEqual(code,403,error)
        code,error=self.command(order,'enter',client=operator,confirmed_entry=True)
        self.assertEqual(code,403,error)
        self.assertEqual(self.business_state(),before)


class ReformMovementsHTTP(ScopeFixture, unittest.TestCase):
    def current(self):
        code,state=self.request(self.admin,'state')
        self.assertEqual(code,200,state)
        return state

    def physical_state(self):
        hashes=content_hashes(self.path)
        return {name:hashes[name] for name in ('actual','baseline','location','physical_fact','audit_event','settings')}

    def test_physical_exit_after_pause_preserves_execution_and_the_approved_plan(self):
        self.register_arrivals('0')
        code,result=self.request(self.admin,'actual',dict(id='0|1',version=0,status='Em andamento',pct=45,now='start'))
        self.assertEqual(code,200,result)
        current=self.current()
        record=current['actual']['0|1']
        pause=dict(id='0|1',version=record['version'],status='Em andamento',pct=45,
                   actual_start=record['actual_start'],paused=True,pause_reason='Aguardando peça ou material')
        code,result=self.request(self.admin,'actual',pause)
        self.assertEqual(code,200,result)
        paused=self.current()
        before_record=deepcopy(paused['actual']['0|1'])
        before_plan=deepcopy(paused['baseline'])
        code,result=self.request(self.admin,'location',dict(fleet='0',box='',
            previous_id=paused['positions']['0']['id'],confirmed_exit=True))
        self.assertEqual(code,200,result)
        after=self.current()
        self.assertEqual(after['positions']['0']['box'],'')
        self.assertEqual(after['actual']['0|1'],before_record)
        self.assertEqual(after['baseline'],before_plan)

    def test_location_requires_confirmation_and_position_version_without_partial_writes(self):
        self.register_arrivals('0')
        position=self.current()['positions']['0']
        for extra in ({'previous_id':position['id']},{'confirmed_exit':True},
                      {'previous_id':position['id'],'confirmed_exit':False}):
            before=self.physical_state()
            code,error=self.request(self.admin,'location',dict(fleet='0',box='',**extra))
            self.assertIn(code,(409,422),error)
            self.assertEqual(self.physical_state(),before)
        code,result=self.request(self.admin,'location',dict(fleet='0',box='',previous_id=position['id'],confirmed_exit=True))
        self.assertEqual(code,200,result)
        before=self.physical_state()
        code,error=self.request(self.admin,'location',dict(fleet='0',box='01',previous_id=position['id'],confirmed_entry=True))
        self.assertEqual(code,409,error)
        self.assertEqual(self.physical_state(),before)


if __name__=='__main__':
    unittest.main()
