"""Ensaio de integridade com conexões SQLite independentes e comandos reais."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import unittest

import operational_execution
import order_review
import physical_registry
import planning
import routine_maintenance
import storage
import test_routine_maintenance as routine_fixture
import test_v1611_balance as financial_fixture
from app import API


class Consolidation(unittest.TestCase):
    def fixture(self, kind):
        f = kind()
        f.setUp()
        self.addCleanup(f.doCleanups)
        return f

    def compete(self, same_person):
        f = self.fixture(routine_fixture.Routine)
        other_box='M'
        if same_person:
            other_box='M2'
            f.config['resources']['boxes'].append({**f.config['resources']['boxes'][0],'id':other_box})
            with f.store.db(True) as db:
                db.execute('UPDATE settings SET data=?',(storage.encode(f.config),))
        contenders=[f.payload(),f.payload(fleet='B',box=other_box,people=['P' if same_person else 'Q'])]
        barrier=Barrier(2)
        def reserve(command):
            barrier.wait(timeout=10)
            try:
                return 'saved',f.save(command)['id']
            except ValueError as error:
                return 'blocked',str(error)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=dict(pool.map(reserve,contenders))
        self.assertEqual(set(results),{'saved','blocked'})
        self.assertRegex(results['blocked'],'Conflito de agenda' if same_person else 'Capacidade programada')
        with f.store.db() as db:
            self.assertEqual([o['id'] for o in routine_maintenance.listing(db)],[results['saved']])
            self.assertEqual(db.execute("SELECT count(*) FROM audit_event WHERE entity='Ordem de manutenção de rotina'").fetchone()[0],1)
            self.assertFalse(physical_registry.fleet_history(db,'A'))
            self.assertFalse(physical_registry.fleet_history(db,'B'))

    def test_two_writers_last_box(self):
        self.compete(False)

    def test_two_writers_same_technician(self):
        self.compete(True)

    def test_physical_presence_independent_of_productive_time(self):
        f=self.fixture(routine_fixture.Routine)
        order=f.action(f.save(f.payload()),'start')
        order=f.action(order,'progress',pct=50)
        def present_and_busy(present,busy,count):
            with f.store.db() as db:
                pos=physical_registry.projected(db,physical_registry.current_reform(db))
                self.assertEqual(pos.get('A',{}).get('box'),'M' if present else None)
                self.assertEqual(bool(operational_execution.live_claims(f.store,db,None,'2026-11-30T08:00')),busy)
                self.assertEqual(len(physical_registry.fleet_history(db,'A')),count)
        present_and_busy(True,True,1)
        order=f.action(order,'suspend',reason='Material',remove_box=False)
        present_and_busy(True,False,1)
        with self.assertRaisesRegex(ValueError,'resolução'):
            f.action(order,'resume',confirmed_entry=True)
        order=f.action(order,'resume',confirmed_entry=True,resolved=True)
        self.assertEqual(order['stages'][0]['pct'],50)
        present_and_busy(True,True,1)
        order=f.action(order,'finish',keep_box=True)
        self.assertEqual(order['stages'][0]['pct'],100)
        present_and_busy(True,False,1)
        f.action(order,'exit',confirmed_exit=True)
        present_and_busy(False,False,2)

    def test_conflicting_physical_evidence_preserved(self):
        f=self.fixture(routine_fixture.Routine)
        order=f.action(f.save(f.payload()),'start')
        with f.store.db(True) as db:
            db.execute("INSERT INTO location(fleet,author,stamp,box) VALUES('A','Conferente','2026-11-30T08:00','E')")
            pos=physical_registry.projected(db,physical_registry.current_reform(db))
            self.assertEqual(pos['A']['claimed_boxes'],['E','M'])
            self.assertTrue(pos['A']['reconciliation'])
            for fleet,box in [('A','E'),('B','M'),('B','E')]:
                with self.assertRaises(physical_registry.PhysicalConflict):
                    physical_registry.require_consistent(pos,fleet,box)
            self.assertEqual({r['source'] for r in physical_registry.fleet_history(db,'A')},{'routine','reform'})
            self.assertEqual(routine_maintenance.listing(db)[0]['version'],order['version'])

    def test_financial_history_survives_os_correction(self):
        f=self.fixture(financial_fixture.Balances)
        f.rows=[dict(fleet='A',id='A|1',os='10'),dict(fleet='B',id='B|1',os='20')]
        with f.store.db(True) as db:
            for t in f.rows:
                db.execute('INSERT INTO activity VALUES(?,?,?,?)',(t['id'],t['fleet'],'1',storage.encode(t)))
            db.execute('INSERT INTO actual VALUES(?,?,?)',('A|1',1,storage.encode(dict(actual_start='2026-11-30',pct=40,status='Em andamento',os='10'))))
        f.load([('A','10',1000),('B','20',0)],'2026-12-01')
        def correct(token=None):
            with f.store.db(True,actor='Conferente') as db:
                payload=dict(id='A|1',mode='reform',action='correct_os',version=1,os='11',os_before='10',reason='Erro de cadastro')
                if token:payload['impact_token']=token
                ctx=(f.store,'/api/actual','Conferente',None,payload,None,db,{},0,None,['edit','approve'],None,lambda *x:None)
                return API._write_actual(None,ctx)
        def preview(can_cost):
            with f.store.db() as db:
                return order_review.preview(f.store,db,dict(id='A|1',mode='reform',version=1,os='11',os_before='10',reason='Erro de cadastro'),['edit','approve'],None,can_cost)
        token=preview(False)
        self.assertNotIn('last_cents',token)
        self.assertEqual(preview(True)['last_cents'],100000)
        f.load([('A','10',1300)],'2026-12-02')
        with self.assertRaises(planning.Conflict):correct(token['token'])
        f.load([('A','10',1250)],'2026-12-03')
        before=f.build()
        self.assertEqual(before['real_days']['A'],{'2026-12-01':[1000,0],'2026-12-02':[300,0],'2026-12-03':[-50,0]})
        self.assertTrue(next(h for h in before['balance_history'] if h['fleet']=='B')['missing'])
        correct(preview(False)['token'])
        f.rows[0]['os']='11'
        self.assertEqual(f.build(),before)
        with f.store.db() as db:
            self.assertEqual(f.store.actual(db)['A|1']['pct'],40)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM audit_event WHERE entity='Vínculo de O.S.'").fetchone()[0],1)
        f.load([('A','11',50)],'2026-12-04')
        self.assertEqual(f.build('2026-12-03')['balance_history'],before['balance_history'])
        self.assertEqual(sum(row[6] for row in f.build()['lines']),1300)

    def test_cost_center_pause_resume_and_atomic_team_change(self):
        import test_cc_execution as cc_fixture
        from datetime import timedelta
        f=self.fixture(cc_fixture.Execution)
        order=f.order()
        def send(order,action,**extra):
            return f.send(dict(action=action,id=order['id'],stage=0,version=order['version'],
                               database_id=f.f.identity,**extra))['service']
        order=send(order,'cc_start')
        order=send(order,'cc_progress',pct=50)
        order=send(order,'cc_suspend',reason='Aguardar material')
        with f.f.store.db() as db:
            self.assertFalse(operational_execution.live_claims(f.f.store,db,None,'2026-11-30T08:00'))
            self.assertFalse(physical_registry.current_reform(db))
        f.f.clock+=timedelta(minutes=5)
        with self.assertRaises(ValueError):send(order,'cc_resume',resolved=True,people=['R'])
        with f.f.store.db() as db:
            import cost_center
            snapshot=cost_center.services(db)[0]
            self.assertEqual(snapshot['version'],order['version'])
            self.assertEqual(snapshot['stages'][0]['people'],['P'])
        resumed=send(order,'cc_resume',resolved=True,people=['Q'])
        stage=resumed['stages'][0]
        scheduled = order['stages'][0]
        self.assertEqual((stage['pct'],stage['start'],stage['end']),(50,scheduled['start'],scheduled['end']))
        self.assertEqual(stage['actual_start'],scheduled['actual_start'])
        self.assertEqual((stage['crew_history'][0]['previous'],stage['crew_history'][0]['current']),(['P'],['Q']))
        self.assertNotIn('fleet',resumed)
        self.assertNotIn('box',stage)

    def test_crew_options_preview_preserves_entire_order(self):
        import operational_crew
        f=self.fixture(routine_fixture.Routine)
        order=f.save(f.payload())
        data=dict(action='crew_alternatives',operation='start',id=order['id'],version=order['version'],
                  database_id=f.identity,stage=0)
        with f.store.db(True,actor='Teste') as db:
            before=routine_maintenance.listing(db)
            audit=db.execute('SELECT COUNT(*) FROM audit_event').fetchone()[0]
            options=operational_crew.alternatives(f.store,db,data,'Teste',lambda fleet:None,['edit'],f.clock,False)
            self.assertEqual({tuple(v) for v in options['options']},{('P',),('Q',)})
            self.assertEqual(routine_maintenance.listing(db),before)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM audit_event').fetchone()[0],audit)
            self.assertEqual(physical_registry.fleet_history(db,'A'),[])
        new=f.action(order,'start',people=['Q'])
        self.assertEqual(new['stages'][0]['crew_history'][0]['actor'],'tester')
        self.assertEqual(new['stages'][0]['people'],['Q'])

    def test_replay_http_returns_committed_state_once(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from datetime import datetime
        from threading import Thread,Lock
        from http.server import ThreadingHTTPServer
        from test_scope import ScopeFixture
        from test_curva import Quiet
        f=self.fixture(routine_fixture.Routine)
        f.store.user('qa','qa-teste-2026','administrador')
        server=ThreadingHTTPServer(('127.0.0.1',0),Quiet)
        server.store=f.store
        server.planning,server.secure=planning.SimulationWorker(f.store),False
        server.login_lock,server.attempts=Lock(),{}
        thread=Thread(target=server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        api=SimpleNamespace(server=server,with_crew=lambda route,payload:payload,assertEqual=self.assertEqual)
        api.request=lambda *args:ScopeFixture.request(api,*args)
        client=ScopeFixture.login(api,'qa','qa-teste-2026')
        order=f.save(f.payload())
        cmd=dict(action='start',id=order['id'],stage=0,version=order['version'],database_id=f.identity,replay_if_committed=True,confirmed_entry=True)
        class Fixed(datetime):
            @classmethod
            def now(cls,tz=None):return f.clock
        with patch('routine_api.datetime',Fixed):
            self.assertEqual(api.request(client,'routine',cmd)[0],200)
            self.assertEqual(api.request(client,'routine',cmd),(200,{'ok':True,'duplicate':True}))
            self.assertEqual(api.request(client,'routine',{**cmd,'people':['Q']})[0],409)
        with f.store.db() as db:
            self.assertEqual(len(physical_registry.fleet_history(db,'A')),1)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM operational_receipt').fetchone()[0],1)
            self.assertEqual(routine_maintenance.listing(db)[0]['version'],2)

    def test_migrate_legacy_balance_with_later_os_change(self):
        f=self.fixture(financial_fixture.Balances)
        f.rows=[dict(id='A|1',fleet='A',os='10')]
        with f.store.db(True) as db:
            db.execute('INSERT INTO activity VALUES(?,?,?,?)',('A|1','A','1',storage.encode(f.rows[0])))
            planning.add_plan_version(db,{'rows':f.rows},'Gestor','2026-11-30')
        f.load([('A','10',1000)],'2026-12-01')
        with f.store.db(True) as db:
            db.execute("UPDATE activity SET data=json_set(data,'$.os','11') WHERE id='A|1'")
            db.execute('DROP TABLE cost_observation_link')
            db.execute('PRAGMA user_version=18')
        upgraded=storage.Store(f.path)
        with upgraded.db() as db:
            row=db.execute('SELECT stages,origin FROM cost_observation_link').fetchone()
            import json
            self.assertEqual(json.loads(row['stages']),['A|1'])
            self.assertEqual(row['origin'],'reconstruido_na_migracao')
            self.assertEqual(upgraded.tasks(db)[0]['os'],'11')

    def test_shared_order_counts_once_and_zero_is_observed(self):
        import json
        f=self.fixture(financial_fixture.Balances)
        f.rows=[dict(id='A|1',fleet='A',os='10'),dict(id='B|1',fleet='B',os='20'),dict(id='B|2',fleet='B',os='22')]
        with f.store.db(True) as db:
            o=dict(id='o',fleet='A',os='10',stages=[])
            db.execute('INSERT INTO routine_order VALUES(?,?,?,?)',('o','A',1,json.dumps(o)))
        f.load([('A','10',1250),('B','20',0)],'2026-12-01')
        d=f.build()
        self.assertEqual(sum(row[6] for row in d['lines']),1250)
        self.assertEqual(d['stage_unassigned'],{'A':1250})
        self.assertEqual(d['unmatched'],[])
        self.assertEqual(d['real_days']['B'],{'2026-12-01':[0.0,0]})
        self.assertEqual(len(d['balance_history']),2)
        self.assertTrue(next(h for h in d['balance_history'] if h['fleet']=='A')['links'][0]['shared_routine'])

    def test_physical_review_requires_fresh_inspection_and_keeps_progress(self):
        import physical_review
        f=self.fixture(routine_fixture.Routine)
        order=f.action(f.action(f.save(f.payload()),'start'),'progress',pct=40)
        with f.store.db(True) as db:
            db.execute("INSERT INTO location(fleet,author,stamp,box) VALUES('A','Teste','2026-11-30T08:00','E')")
            case=physical_review.cases(db)[0]
            keep=next(c['key'] for c in case['claims'] if c['mode']=='reform')
            payload=dict(fleet='A',token=case['token'],keep=keep,reason='Inspeção no local',confirmed=True)
            physical_review.resolve(db,payload,'Conferente',f.clock)
            pos=physical_registry.projected(db,physical_registry.current_reform(db))
            self.assertEqual(pos['A']['box'],'E')
            current=routine_maintenance.listing(db)[0]
            self.assertEqual(current['version'],order['version']+1)
            self.assertEqual(current['stages'][0]['pct'],40)
            self.assertTrue(current['stages'][0]['paused'])
            self.assertEqual(physical_review.cases(db),[])
            with self.assertRaises(planning.Conflict):physical_review.resolve(db,payload,'Conferente',f.clock)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM audit_event WHERE entity='Conferência de presença física'").fetchone()[0],1)

    def test_routine_stay_visible_to_time_report_during_pause_and_after_exit(self):
        from datetime import timedelta
        import physical_visits
        import box_time
        f=self.fixture(routine_fixture.Routine)
        o=f.action(f.save(f.payload()),'start')
        f.clock+=timedelta(hours=1)
        o=f.action(o,'suspend',remove_box=False,reason='Aguardando material')
        at=f.clock.replace(tzinfo=None)
        with f.store.db() as db:
            reading=physical_visits.read(db,at,{'A'})
            self.assertEqual(reading[1]['A'][0],'M')
            result=box_time.box_times({'A'},None,(),f.config['calendar'],at,detail=True,readings=reading)
            self.assertTrue(result['fleets']['A'][0]['active'])
            self.assertAlmostEqual(result['fleets']['A'][0]['actual_days'],1/8)
        f.clock+=timedelta(hours=1)
        f.action(o,'suspend',remove_box=True,reason='Retirada confirmada')
        at=f.clock.replace(tzinfo=None)
        with f.store.db() as db:
            intervals,active=physical_visits.read(db,at,{'A'})
            self.assertFalse(active)
            [(a,b)]=intervals['A','M']
            self.assertEqual((b-a).total_seconds(),7200)
            self.assertFalse(physical_visits.read(db,at,{'B'})[0])

    def test_active_swap_preserves_start_and_location_without_pause(self):
        f=self.fixture(routine_fixture.Routine)
        order=f.action(f.action(f.save(f.payload()),'start'),'progress',pct=40)
        with self.assertRaises(ValueError):f.action(order,'swap_crew',people=['R'])
        changed=f.action(order,'swap_crew',people=['Q'])
        stage=changed['stages'][0]
        self.assertEqual(stage['pct'],40)
        self.assertFalse(stage.get('paused'))
        self.assertEqual(stage['actual_start'],order['stages'][0]['actual_start'])
        self.assertEqual((stage['start'],stage['end']),(order['stages'][0]['start'],order['stages'][0]['end']))
        self.assertEqual((stage['crew_history'][-1]['previous'],stage['crew_history'][-1]['current']),(['P'],['Q']))
        with f.store.db() as db:
            claims=operational_execution.live_claims(f.store,db,None,'2026-11-30T08:00')
            self.assertEqual([item[0] for item in claims],['Q'])
            self.assertEqual(len(physical_registry.fleet_history(db,'A')),1)

    def test_active_cc_swap_does_not_write_a_fleet_or_a_box(self):
        import test_cc_execution as cc_fixture
        f=self.fixture(cc_fixture.Execution)
        order=f.action(f.order(),'cc_start',0)
        command=dict(action='cc_swap_crew',id=order['id'],stage=0,version=order['version'],database_id=f.f.identity)
        with self.assertRaises(ValueError):f.send(dict(command,people=['R']))
        changed=f.send(dict(command,people=['Q']))['service']
        stage=changed['stages'][0]
        self.assertEqual(stage['actual_start'],order['stages'][0]['actual_start'])
        self.assertEqual(stage['crew_history'][0]['previous'],['P'])
        self.assertEqual(stage['people'],['Q'])
        with f.f.store.db() as db:
            self.assertFalse(db.execute('SELECT 1 FROM physical_fact').fetchone())

    def test_scoped_plan_hides_related_fleet_in_week_dependency_and_diagnostic(self):
        import json
        from test_scope import FleetScope
        case = self.fixture(FleetScope)
        hidden = 'PRIVADA-41'
        with case.store.db(True) as db:
            record = db.execute('SELECT id,data FROM baseline ORDER BY id DESC LIMIT 1').fetchone()
            plan = json.loads(record['data'])
            row = next(r for r in plan['rows'] if r['fleet'] == '10')
            other = {**row, 'id': hidden + '|1', 'fleet': hidden, 'group': 'B'}
            plan['rows'].append(other)
            row.update(deps=[other['id']], dependency_rules={other['id']: {'type':'FS'}})
            plan['fleet_weeks'] = {'10': '2026-12-07', hidden: '2026-12-14'}
            plan['errors'] = [{'id': row['id'], 'fleet':'10', 'reason':'Conflito com '+hidden,
                               'deps':[other['id']], 'blockers':[other['id']]}]
            # Insert a new immutable approved snapshot in the isolated fixture.
            planning.add_plan_version(db,plan,'Preparação','2026-12-01T10:00:00Z')
        admin=case.request(case.admin,'state')[1]['baseline']['plan']
        self.assertIn(hidden,admin['fleet_weeks'])
        scoped=case.state('grupoa')['baseline']['plan']
        self.assertNotIn(hidden,json.dumps(scoped))
        self.assertEqual(scoped['fleet_weeks'],{'10':'2026-12-07'})
        self.assertEqual(scoped['errors'][0]['blockers'],[])
        self.assertTrue(scoped['errors'][0]['reason'])

    def test_block_reasons_have_stable_codes_and_scoped_remediation(self):
        from operational_errors import CrewQualification, WorkingWindow, PhysicalDecision, ImpedimentPending
        f=self.fixture(routine_fixture.Routine)
        original=f.save(f.payload())
        for payload,error,code in [
            (dict(people=['R']),CrewQualification,'CREW_QUALIFICATION'),
            (dict(people=[]),CrewQualification,'CREW_QUALIFICATION')]:
            with self.assertRaises(error) as failure:
                f.action(original,'start',**payload)
            self.assertEqual(failure.exception.code,code)
            self.assertIn('equipe',failure.exception.public_message)
        order=f.action(original,'start')
        with self.assertRaises(PhysicalDecision):
            f.action(order,'suspend',reason='Peça em falta')
        paused=f.action(order,'suspend',reason='Peça em falta',remove_box=False)
        with self.assertRaises(ImpedimentPending):
            f.action(paused,'resume',confirmed_entry=True)
        from datetime import timedelta
        f.clock+=timedelta(days=1)
        with self.assertRaises(WorkingWindow):
            f.action(paused,'resume',confirmed_entry=True,resolved=True)
        with f.store.db() as db:
            self.assertEqual(routine_maintenance.listing(db)[0]['version'],paused['version'])
