"""Opt-in operational authority through HTTP, with scope and review tokens intact."""
from copy import deepcopy
import json
import unittest

import command_receipt
import historical_execution
import operational_permissions
import storage
from support import freeze_module
import test_entry_workflow_http as fixture

setUpModule,tearDownModule=freeze_module('2026-11-30 11:00:00')


class Delegations(unittest.TestCase):
    def setUp(self):
        self.f=fixture.EntryWorkflowHTTP();self.f.setUp();self.addCleanup(self.f.doCleanups)

    def grant(self,*grants):
        with self.f.store.db(True) as db:
            db.execute('UPDATE users SET permissions=? WHERE name=?',(storage.encode(['edit',*grants]),'manager'))
        return self.f.login('manager')

    def test_specific_grants_are_optional_and_only_operational_managers_can_receive_them(self):
        dedicated=set(operational_permissions.LABELS)
        self.assertTrue(dedicated<=set(storage.GRANTS))
        for defaults in storage.PERMISSIONS.values():self.assertFalse(dedicated.intersection(defaults))
        for grant in dedicated:
            with self.subTest(grant=grant):
                for role in ('administrador','gestor'):
                    value=storage.account_data('test','',role,['edit',grant],keep_password=True)
                    self.assertEqual(json.loads(value[3]),['edit',grant])
                for role in ('encarregado','planejador','tv'):
                    with self.assertRaises(ValueError):storage.account_data('test','',role,['edit',grant],keep_password=True)
                with self.assertRaises(ValueError):storage.account_data('test','','gestor',[grant],keep_password=True)

    def test_technical_grant_is_scoped_and_does_not_approve_plans_or_other_operations(self):
        self.f.seed([self.f.task('0',resource=''),self.f.task('1',deps=['A|0']),self.f.task('1',fleet='B',deps=['A|0'])])
        client=self.grant('technical_approve')
        command=dict(id='A|1',version=0,exception_action='authorize',exception_dependencies=['A|0'],exception_reason='Independência técnica verificada')
        self.f.accepted(self.f.request(client,'actual',command))
        with self.f.store.db() as db:
            self.assertEqual(self.f.store.actual(db)['A|1']['precedence_exception']['state'],'authorized')
        self.assertEqual(self.f.request(client,'actual',{**command,'id':'B|1'})[0],403)
        self.assertEqual(self.f.request(client,'approve',dict(confirmed=True))[0],403)
        self.assertEqual(self.f.request(client,'user',dict(name='new',role='gestor'))[0],403)
        self.assertFalse(operational_permissions.allows(['edit','technical_approve'],'order_correct'))
        self.assertFalse(operational_permissions.allows(['edit','technical_approve'],'history_review'))

    def test_order_correction_has_its_own_permission_and_fresh_impact_preview(self):
        report=dict(status='Encerrada',pct=100,actual_start='2026-11-27T07:30',actual_end='2026-11-27T09:30',people=['P'],os='1001')
        self.f.seed([self.f.task(),self.f.task(fleet='B')],{'A|1':report,'B|1':deepcopy(report)})
        client=self.grant('order_correct')
        payload=dict(action='preview',mode='reform',id='A|1',version=1,os_before='1001',os='1002',reason='Correção de digitação conferida')
        before=self.f.business_state()['baseline']
        preview=self.f.accepted(self.f.request(client,'order-review',payload))
        self.assertEqual(self.f.request(client,'actual',{**payload,'action':'correct_os','impact_token':'stale'})[0],409)
        self.f.accepted(self.f.request(client,'actual',{**payload,'action':'correct_os','impact_token':preview['token']}))
        with self.f.store.db() as db:
            actual=self.f.store.actual(db)
            self.assertEqual(actual['A|1']['os'],'1002')
            self.assertEqual(actual['A|1']['os_history'][0]['previous'],'1001')
            self.assertEqual(actual['B|1']['os'],'1001')
        self.assertEqual(self.f.request(client,'order-review',{**payload,'id':'B|1'})[0],403)
        self.assertEqual(self.f.business_state()['baseline'],before)
        self.grant('technical_approve')
        self.assertEqual(self.f.request(client,'order-review',{**payload,'version':2,'os_before':'1002','os':'1003'})[0],403)

    def test_history_review_delegation_keeps_token_scope_and_reason(self):
        self.f.seed([self.f.task(),self.f.task(fleet='B')],{'B|1':dict(status='Encerrada',pct=100,actual_start='2026-11-27T07:30',actual_end='2026-11-27T09:30',people=['P'])})
        proposed=dict(status='Encerrada',pct=100,actual_start='2026-11-27T08:00',actual_end='2026-11-27T09:00',people=['P'])
        payload=dict(history_action='register',history_reason='Histórico legado revisado por responsável')
        from datetime import datetime
        observed=datetime.fromisoformat('2026-11-30T08:00')
        with self.f.store.db() as db:
            with self.assertRaises(historical_execution.HistoricalReview) as caught:
                historical_execution.evaluate(self.f.store,db,'reform','A|1',None,proposed,payload,['edit','history_review'],'manager',observed,allows=lambda fleet:fleet=='A')
            review=caught.exception.review
            self.assertNotIn('B|1',json.dumps(review))
            self.assertEqual(review['conflicts'][0]['label'],'Atividade fora do seu grupo de acesso')
            confirmed={**payload,'history_token':review['token'],'history_conflicts_confirmed':True}
            with self.assertRaises(PermissionError):
                historical_execution.evaluate(self.f.store,db,'reform','A|1',None,proposed,confirmed,['edit','order_correct'],'manager',observed)
            event=historical_execution.evaluate(self.f.store,db,'reform','A|1',None,proposed,confirmed,['edit','history_review'],'manager',observed)
            self.assertEqual(len(event['reviewed_conflicts']),1)
            with self.assertRaises(historical_execution.HistoricalReview):
                historical_execution.evaluate(self.f.store,db,'reform','A|1',None,{**proposed,'actual_end':'2026-11-27T09:15'},confirmed,['edit','history_review'],'manager',observed)

    def test_resume_and_attendance_retries_require_the_specific_current_permission(self):
        with self.f.store.db(True) as db:
            identity=self.f.store.identity(db)
            for action,grants in (('agenda_resume',['edit']),('agenda_reactivate',['edit']),
                                  ('agenda_suspend',['edit','attendance_manage']),('agenda_withdraw',['plan'])):
                with self.subTest(action=action):
                    payload=dict(action=action,fleet='A',database_id=identity,revision=1,replay_if_committed=True)
                    receipt,duplicate=command_receipt.inspect(self.f.store,db,payload,'manager',grants,None)
                    self.assertFalse(duplicate);command_receipt.remember(db,receipt)
                    self.assertTrue(command_receipt.inspect(self.f.store,db,payload,'manager',grants,None)[1])
                    with self.assertRaises(PermissionError):command_receipt.inspect(self.f.store,db,payload,'manager',[],None)

    def test_selected_box_without_baseline_or_weekly_reservation_is_live_and_compatible(self):
        task=self.f.task();task['required_box']=''
        with self.f.store.db(True) as db:
            db.execute('INSERT INTO activity VALUES(?,?,?,?)',(task['id'],task['fleet'],task['stage'],storage.encode(task)))
        client=self.grant()
        before=self.f.business_state()
        code,body=self.f.start(client=client,entry_box='missing',confirmed_physical_entry=True,entry_previous_id=None)
        self.assertEqual(code,422,body);self.assertEqual(self.f.business_state(),before)
        self.f.accepted(self.f.start(client=client,entry_box='M',confirmed_physical_entry=True,entry_previous_id=None))
        with self.f.store.db() as db:
            self.assertIsNone(self.f.store.baselines(db)[0])
            self.assertEqual(self.f.store.actual(db)['A|1']['execution_box'],'M')
            self.assertEqual(self.f.store.config(db)[0]['operational_agenda']['entries'],{})

    def test_free_selected_box_is_not_blocked_by_an_occupied_forecast_box(self):
        task=self.f.task();task['required_box']=''
        other=self.f.task(fleet='B');other['required_box']='M2'
        self.f.seed([task,other],{'B|1':dict(status='Em andamento',pct=10,actual_start='2026-11-30T07:30',people=['P'])})
        with self.f.store.db(True) as db:
            config,_=self.f.store.config(db)
            config['resources']['boxes'].append(dict(id='M2',kind='Principal',classes=[],capacity=1))
            db.execute('UPDATE settings SET data=?',(storage.encode(config),))
            saved=db.execute('SELECT id,data FROM baseline').fetchone();baseline=json.loads(saved['data'])
            for row in baseline['rows']:row['box']='M2'
            from planning import add_plan_version
            baseline['resources']=config['resources']
            add_plan_version(db,baseline,'Fixture','2026-11-27T13:00:00Z')
            from physical_occupancy import record_reform
            record_reform(db,'B','Fixture','2026-11-30T07:30:00-03:00','M2')
        before=self.f.business_state()['baseline']
        self.f.accepted(self.f.start(client=self.grant(),entry_box='M',confirmed_physical_entry=True,entry_previous_id=None))
        with self.f.store.db() as db:
            self.assertEqual(self.f.store.actual(db)['A|1']['execution_box'],'M')
            self.assertEqual(self.f.store.actual(db)['B|1']['people'],['P'])
        self.assertEqual(self.f.business_state()['baseline'],before)

    def test_technical_authorization_and_combined_entry_share_live_physical_checks(self):
        self.f.seed([self.f.task('0',resource=''),self.f.task(deps=['A|0'])])
        client=self.grant('technical_approve')
        self.f.accepted(self.f.request(client,'actual',dict(id='A|1',version=0,exception_action='authorize',
            exception_dependencies=['A|0'],exception_reason='Independência técnica verificada')))
        self.f.accepted(self.f.request(client,'actual',dict(id='A|1',version=1,status='Em andamento',pct=0,now='start',
            people=['Q'],start_roster_confirmed=True,entry_box='M',confirmed_physical_entry=True,entry_previous_id=None)))
        with self.f.store.db() as db:
            record=self.f.store.actual(db)['A|1']
            self.assertEqual(record['status'],'Em andamento')
            self.assertTrue(record['precedence_exception']['used_at'])
            self.assertEqual(db.execute('SELECT COUNT(*) FROM location').fetchone()[0],1)

    def resume_request(self,client,**changes):
        with self.f.store.db() as db:
            _,revision=self.f.store.config(db)
            payload=dict(action='agenda_resume',activity='A|1',fleet='A',database_id=self.f.store.identity(db),
                revision=revision,versions={'A|1':1},people=['Q'],start_roster_confirmed=True,
                confirmed_entry=True,previous_id=None)
        return self.f.request(client,'routine',{**payload,**changes})

    def test_resuming_can_regularize_missing_order_with_reason_and_audit_without_rebooking(self):
        task=self.f.task();task['os']='A DEFINIR'
        report=dict(status='Em andamento',pct=35,actual_start='2026-11-27T07:30',people=['Q'],paused=True,os='A DEFINIR')
        self.f.seed([task],{'A|1':report});client=self.grant()
        before=self.f.business_state()
        code,body=self.resume_request(client,os='1002',os_before='A DEFINIR')
        self.assertEqual(code,422,body);self.assertEqual(self.f.business_state(),before)
        self.f.accepted(self.resume_request(client,os='1002',os_before='A DEFINIR',os_reason='Identificação do legado conferida'))
        with self.f.store.db() as db:
            report=self.f.store.actual(db)['A|1']
            self.assertFalse(report['paused']);self.assertEqual(report['pct'],35)
            self.assertEqual(report['os'],'1002');self.assertEqual(report['os_history'][0]['previous'],'A DEFINIR')
            self.assertEqual(self.f.store.tasks(db)[0]['os'],'1002')
            self.assertEqual(self.f.store.config(db)[0]['operational_agenda']['entries'],{})
        self.assertEqual(self.f.business_state()['baseline'],before['baseline'])

    def test_resume_cannot_replace_valid_executed_order_even_with_specific_grant(self):
        report=dict(status='Em andamento',pct=35,actual_start='2026-11-27T07:30',people=['Q'],paused=True,os='1001')
        self.f.seed([self.f.task()],{'A|1':report});client=self.grant('order_correct')
        before=self.f.business_state()
        code,body=self.resume_request(client,os='1002',os_before='1001',os_reason='Trocar identificador')
        self.assertEqual(code,422,body)
        self.assertEqual(self.f.business_state(),before)

    def test_resume_uses_actual_versions_and_live_resources_not_schedule_revision(self):
        report=dict(status='Em andamento',pct=35,actual_start='2026-11-27T07:30',people=['Q'],paused=True,os='1001')
        self.f.seed([self.f.task()],{'A|1':report});client=self.grant()
        before=self.f.business_state()
        code,body=self.resume_request(client,revision=-1,versions={'A|1':0})
        self.assertEqual(code,409,body);self.assertEqual(self.f.business_state(),before)
        self.f.accepted(self.resume_request(client,revision=-1))
        with self.f.store.db() as db:self.assertFalse(self.f.store.actual(db)['A|1']['paused'])
        self.assertEqual(self.f.business_state()['baseline'],before['baseline'])
        self.assertEqual(self.f.business_state()['settings'],before['settings'])


if __name__=='__main__':unittest.main()
