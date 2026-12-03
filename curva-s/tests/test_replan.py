"""Pedidos de replanejamento: criação, decisão, aplicação e permissões."""
import http.cookiejar
import json
import sqlite3
import tempfile
import threading
import time
import unittest
from copy import deepcopy
from contextlib import closing
from datetime import timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener
from uuid import uuid4

import planning
import replan
import storage
from app import Store, today
from motor import annual_calendar, schedule
from test_curva import Quiet, resources, task


class ReplanRequests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Store(Path(folder.name) / 'replan.sqlite3')
        for name, role in (('admin', 'administrador'), ('editor', 'encarregado'), ('outro', 'encarregado'),
                           ('gestor', 'gestor'), ('plano', 'planejador')):
            self.store.user(name, f'{name}-pass-2026', role)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Quiet)
        self.server.store = self.store
        self.server.planning, self.server.secure = planning.SimulationWorker(self.store), False
        self.server.login_lock, self.server.attempts = threading.Lock(), {}
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        self.start = today() - timedelta(days=today().weekday() + 7)
        jobs = [task(fleet, group=group, duration=2, earliest=str(self.start))
                for fleet, group in [('0', 'A'), ('10', 'A'), ('20', 'A'), ('30', 'B'), ('40', 'B')]]
        res = resources()
        res['teams'][0]['capacity'] = 1
        with self.store.db(True, actor='Preparação') as db:
            config, _ = self.store.config(db)
            config['resources'] = res
            db.execute('UPDATE settings SET data=?', (json.dumps(config),))
            for row in jobs:
                db.execute('INSERT INTO activity VALUES(?,?,?,?)', (row['id'], row['fleet'], row['stage'], json.dumps(row)))
            original = schedule(jobs, res, annual_calendar(), self.start, self.start + timedelta(days=20))
            original['fleet_sequence'] = ['0', '10', '20', '30', '40']
            self.approved = planning.add_plan_version(db, original, 'Preparação', '2026-11-19T10:00:00Z')
        self.admin, self.editor, self.other = self.login('admin'), self.login('editor'), self.login('outro')
        self.viewer, self.planner = self.login('gestor'), self.login('plano')

    def request(self, client, route, payload=None):
        host, port = self.server.server_address
        body = None if payload is None else json.dumps(payload).encode()
        req = Request(f'http://{host}:{port}/api/{route}', data=body, headers={'Content-Type': 'application/json'})
        try:
            with client.open(req, timeout=5) as response:
                return response.status, json.load(response)
        except HTTPError as error:
            with error:
                return error.code, json.load(error)

    def login(self, name):
        client = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.assertEqual(self.request(client, 'login', dict(user=name, password=f'{name}-pass-2026'))[0], 200)
        return client

    def ask(self, client=None, **changes):
        payload = dict(action='create', request_id=str(uuid4()), baseline=self.approved, fleet='0', partner='20',
                       cause='swap', reason='A frota 20 ocupou o box antes da vez.') | changes
        return self.request(client or self.editor, 'replan', payload)

    def requests(self, client=None):
        return self.request(client or self.admin, 'state')[1]['replan_requests']

    def decide(self, ident, **changes):
        return self.request(self.admin, 'replan', dict(action='decide', id=ident, decision='accept') | changes)

    def ready(self, payload):
        code, job = self.request(self.admin, 'simulation', payload)
        self.assertEqual(code, 200, job)
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline:
            _, job = self.request(self.admin, 'simulation', {'action': 'status'})
            if job['state'] not in planning.RUNNING:
                break
            time.sleep(.02)
        self.assertEqual(job['state'], 'ready', job)
        return job

    def test_request_starts_waiting_and_everyone_reads_it(self):
        code, created = self.ask()
        self.assertEqual(code, 200, created)
        for client in (self.admin, self.editor, self.viewer):
            found = self.requests(client)
            self.assertEqual([(item['code'], item['fleet'], item['partner'], item['status'], item['requested_by'])
                              for item in found], [('SR-0001', '0', '20', replan.WAITING, 'editor')])
        data = self.requests()[0]
        self.assertEqual(data['baseline'], self.approved)
        self.assertEqual(data['cause'], 'swap')
        self.assertLess(data['fleet_start'], data['partner_start'] + 'Z')

    def test_reschedule_keeps_order_and_saves_fleet_in_chosen_week(self):
        current = today()
        week = current-timedelta(days=current.weekday())+timedelta(days=14)
        order = ['0','10','20','30','40']
        state = self.request(self.admin,'state')[1]
        job = self.ready(dict(action='resequence',baseline=self.approved,revision=state['revision'],
                              fleet_sequence=order,fleet_weeks={'0':str(week)}))
        first = next(row for row in job['result']['rows'] if row['fleet']=='0')
        self.assertTrue(str(week)<=first['start'][:10]<=str(week+timedelta(days=6)))
        self.assertEqual(job['fleet_sequence'],order)
        self.assertEqual(self.request(self.admin,'state')[1]['baseline']['id'],self.approved)

    def test_recalculation_inherits_approved_week_and_deadline_policy(self):
        week=today()-timedelta(days=today().weekday())+timedelta(weeks=2)
        with self.store.db(True, actor='Preparação') as db:
            base,_=self.store.baselines(db)
            plan=dict(base['plan'],fleet_weeks={'0':str(week)},allow_late=True)
            ident=planning.add_plan_version(db,plan,'Preparação','2026-11-19T10:01:00Z')
        state=self.request(self.admin,'state')[1]
        job=self.ready(dict(action='resequence',baseline=ident,revision=state['revision'],prioritize_box_release=True))
        self.assertEqual(job['result']['fleet_weeks'],{'0':str(week)})
        self.assertTrue(job['allow_late'])
        row=next(r for r in job['result']['rows'] if r['fleet']=='0')
        self.assertTrue(str(week)<=row['start'][:10]<=str(week+timedelta(days=6)))

    def test_recalculates_a_plan_with_legacy_loans_without_reordering(self):
        first, last = str(today()), str(today()+timedelta(days=5))
        loan = dict(person='Ana', team='E', start=first, end=last)
        with self.store.db(True, actor='Preparação') as db:
            baseline,_ = self.store.baselines(db)
            baseline['plan']['resources']['loans'] = [loan]
            self.approved = planning.add_plan_version(db, baseline['plan'], 'Preparação', '2026-11-19T10:01:00Z')
            _, revision = self.store.config(db)
            old = planning.create(db, 'admin', revision, first, last, False, None, None)
            planning.save(db, {**old, 'state': 'ready', 'result': baseline['plan']})
        status, response = self.request(self.admin, 'approve', dict(id=old['id'], action='review'))
        self.assertEqual(status, 409)
        self.assertIn('cessões antigas', response['error'])
        state = self.request(self.admin,'state')[1]
        order = state['baseline']['plan']['fleet_sequence']
        job = self.ready(dict(action='resequence', baseline=self.approved, revision=state['revision'],
                              fleet_sequence=order, replace=old['id']))
        self.assertEqual(job['fleet_sequence'], order)
        self.assertNotIn('loans', job['result']['resources'])
        self.assertTrue(all(row['team']=='M' for row in job['result']['rows']))
        unchanged = self.request(self.admin, 'state')[1]['baseline']
        self.assertEqual(unchanged['id'], self.approved)
        self.assertEqual(unchanged['plan']['resources']['loans'], [loan])
        status, published = self.request(self.admin, 'approve', dict(id=job['id'], baseline=self.approved, confirmed=True))
        self.assertEqual(status, 200, published)
        updated = self.request(self.admin, 'state')[1]['baseline']
        self.assertEqual(updated['id'], published['id'])
        self.assertNotIn('loans', updated['plan']['resources'])

    def test_calendar_only_change_uses_current_shift_for_pending_work(self):
        state = self.request(self.admin, 'state')[1]
        config = deepcopy(state['config'])
        config['calendar']['shifts'] = [['17:00', '20:00']]
        config['calendar']['holidays'] = [str(today())]
        status, response = self.request(self.admin, 'config', dict(revision=state['revision'], config=config))
        self.assertEqual(status, 200, response)
        state = self.request(self.admin, 'state')[1]
        self.assertTrue(state['planning_calendar_changed'])
        job = self.ready(dict(action='resequence', baseline=self.approved, revision=state['revision'],
                              fleet_sequence=state['baseline']['plan']['fleet_sequence'], allow_late=True))
        slots = [slot['start'] for row in job['result']['rows'] for slot in row['slots']]
        self.assertTrue(slots)
        self.assertTrue(all(stamp[:10] > str(today()) and '17:00' <= stamp[11:16] < '20:00' for stamp in slots))
        self.assertEqual(job['result']['calendar'], config['calendar'])
        self.assertEqual(self.request(self.admin, 'state')[1]['baseline'], state['baseline'])

    def test_catalog_changes_only_recalculate_box_capacity_and_mechanic_assignments(self):
        start = today() + timedelta(days=7)
        order = ['10', '20', '30']
        jobs = [task(fleet, resource='Principal', duration=4, earliest=str(start)) for fleet in order]
        res = resources()
        res['boxes'][0]['capacity'] = res['teams'][0]['capacity'] = 3
        res['people'].append(dict(id='Davi', team='M'))
        with self.store.db(True, actor='Preparação') as db:
            config, _ = self.store.config(db)
            config['resources'] = res
            db.execute('UPDATE settings SET data=?', (json.dumps(config),))
            db.execute('DELETE FROM activity')
            for row in jobs:
                db.execute('INSERT INTO activity VALUES(?,?,?,?)', (row['id'], row['fleet'], row['stage'], json.dumps(row)))
            original = schedule(jobs, res, config['calendar'], start, start+timedelta(days=10), fleet_sequence=order)
            original['fleet_sequence'] = order
            self.approved = planning.add_plan_version(db, original, 'Preparação', '2026-11-19T10:01:00Z')
        _, state = self.request(self.admin, 'state')
        self.assertFalse(state['planning_resources_changed'])
        first_start = min(row['start'] for row in original['rows'])
        self.assertEqual(sum(row['start']==first_start for row in original['rows']), 3)

        updated = deepcopy(state['config'])
        updated['resources']['boxes'][0]['capacity'] = 2
        updated['resources']['people'] = [dict(person, team='E') if person['id']=='Davi' else person
                                         for person in updated['resources']['people']]
        updated['resources']['people'].append(dict(id='Eva', team='M'))
        # Reduzir a capacidade cria incompatibilidades futuras: sem confirmação explícita a gravação é recusada.
        status, response = self.request(self.admin, 'config', dict(revision=state['revision'], config=updated))
        self.assertEqual(status, 422, response)
        self.assertIn('REVISÃO DE RECURSOS', response['error'])
        status, response = self.request(self.admin, 'config', dict(revision=state['revision'], config=updated,
                                                                   confirm_resource_review=True))
        self.assertEqual(status, 200, response)
        _, state = self.request(self.admin, 'state')
        self.assertTrue(state['planning_resources_changed'])

        replace = None
        for action in ('start', 'resequence'):
            job = self.ready(dict(action=action, baseline=self.approved, revision=state['revision'],
                                  fleet_sequence=order, replace=replace))
            plan = job['result']
            self.assertEqual(plan['resources']['boxes'][0]['capacity'], 2)
            first_start = min(row['start'] for row in plan['rows'])
            self.assertEqual(sum(row['start']==first_start for row in plan['rows']), 2)
            self.assertEqual({person for row in plan['rows'] for person in row['people']}, {'Ana', 'Bia', 'Eva'})
            replace = job['id']

        _, state = self.request(self.admin, 'state')
        self.assertEqual(state['baseline']['id'], self.approved)
        self.assertEqual(state['baseline']['plan']['resources']['boxes'][0]['capacity'], 3)
        status, response = self.request(self.admin, 'approve', dict(id=job['id'], baseline=self.approved, confirmed=True))
        self.assertEqual(status, 200, response)
        self.assertFalse(self.request(self.admin, 'state')[1]['planning_resources_changed'])

    def test_clear_retires_current_plan_and_drafts_with_confirmation_and_access(self):
        state = self.request(self.admin,'state')[1]
        self.ready(dict(revision=state['revision']))
        confirm = dict(revision=state['revision'],baseline=self.approved,confirmation='EXCLUIR PLANEJAMENTO')
        self.assertEqual(self.request(self.planner,'planning-clear',confirm)[0],403)
        self.assertEqual(self.request(self.admin,'planning-clear',confirm|{'confirmation':''})[0],422)
        self.assertEqual(self.request(self.admin,'planning-clear',confirm|{'revision':-1})[0],409)
        self.assertEqual(self.request(self.admin,'planning-clear',confirm)[0],200)
        after = self.request(self.admin,'state')[1]
        self.assertIsNone(after['baseline'])
        self.assertIsNone(after['draft_id'])
        self.assertIn(self.approved,[row['id'] for row in after['history']])
        self.assertEqual(after['tasks'],state['tasks'])
        scenario = self.ready(dict(revision=after['revision']))
        code, result = self.request(self.admin,'approve',dict(id=scenario['id'],baseline=None,confirmed=True))
        self.assertEqual(code,200,result)
        self.assertGreater(result['id'],self.approved)

    def test_same_form_is_idempotent_and_cannot_be_reused_for_another_request(self):
        key = str(uuid4())
        first = self.ask(request_id=key)
        self.assertEqual(self.ask(request_id=key)[1]['id'], first[1]['id'])
        self.assertEqual(len(self.requests()), 1)
        self.assertEqual(self.ask(request_id=key, reason='Outro texto')[0], 409)

    def test_only_one_open_request_per_fleet(self):
        self.assertEqual(self.ask()[0], 200)
        self.assertEqual(self.ask(fleet='0', partner='10')[0], 409)
        self.assertEqual(self.ask(fleet='10', partner='20')[0], 409)
        self.assertEqual(self.ask(fleet='30', partner='40')[0], 200)

    def test_invalid_pairs_are_refused_without_saving(self):
        for changes in (dict(partner='30'), dict(partner='0'), dict(fleet='20', partner='0'), dict(partner='99'),
                        dict(fleet='99'), dict(partner=''), dict(cause='x'), dict(reason='  '), dict(reason='x' * 501),
                        dict(request_id='nao-e-uuid')):
            self.assertEqual(self.ask(**changes)[0], 422, changes)
        self.assertEqual(self.requests(), [])

    def test_stale_baseline_is_refused(self):
        self.assertEqual(self.ask(baseline=self.approved + 1)[0], 409)

    def test_permissions(self):
        self.assertEqual(self.ask(self.viewer)[0], 403)
        self.assertEqual(self.ask(self.planner)[0], 403)
        self.assertEqual(self.ask()[0], 200)
        ident = self.requests()[0]['id']
        self.assertEqual(self.request(self.editor, 'replan', dict(action='decide', id=ident, decision='accept'))[0], 403)
        self.assertEqual(self.request(self.viewer, 'replan', dict(action='cancel', id=ident))[0], 403)
        self.assertEqual(self.request(self.other, 'replan', dict(action='cancel', id=ident))[0], 403)
        self.assertEqual(self.requests()[0]['status'], replan.WAITING)

    def test_requester_cancels_while_waiting_and_the_fleet_can_ask_again(self):
        self.ask()
        ident = self.requests()[0]['id']
        self.assertEqual(self.request(self.editor, 'replan', dict(action='cancel', id=ident))[0], 200)
        self.assertEqual(self.requests()[0]['status'], replan.CANCELLED)
        self.assertEqual(self.request(self.editor, 'replan', dict(action='cancel', id=ident))[0], 409)
        self.assertEqual(self.decide(ident)[0], 409)
        self.assertEqual(self.ask()[0], 200)

    def test_administrator_can_cancel_a_request_from_someone_else(self):
        self.ask()
        ident = self.requests()[0]['id']
        self.assertEqual(self.request(self.admin, 'replan', dict(action='cancel', id=ident))[0], 200)

    def test_refusal_needs_a_reason_and_keeps_the_plan(self):
        self.ask()
        ident = self.requests()[0]['id']
        self.assertEqual(self.decide(ident, decision='reject')[0], 422)
        self.assertEqual(self.decide(ident, decision='reject', reason='Peças já separadas.')[0], 200)
        found = self.requests()[0]
        self.assertEqual((found['status'], found['decision']['reason'], found['decision']['by']),
                         (replan.REJECTED, 'Peças já separadas.', 'admin'))
        self.assertEqual(self.decide(ident)[0], 409)
        self.assertEqual(self.request(self.editor, 'state')[1]['baseline']['id'], self.approved)

    def test_decision_must_be_a_known_kind(self):
        self.ask()
        ident = self.requests()[0]['id']
        self.assertEqual(self.decide(ident, decision='talvez')[0], 422)
        self.assertEqual(self.decide(99999)[0], 422)

    def test_adjustment_picks_another_partner_with_a_reason(self):
        self.ask(fleet='0', partner='10')
        ident = self.requests()[0]['id']
        self.assertEqual(self.decide(ident, decision='adjust', partner='20')[0], 422)
        self.assertEqual(self.decide(ident, decision='adjust', partner='10', reason='Igual.')[0], 422)
        self.assertEqual(self.decide(ident, decision='adjust', partner='30', reason='Outro grupo.')[0], 422)
        self.assertEqual(self.decide(ident, decision='adjust', partner='20', reason='A 10 não pode sair da semana.')[0], 200)
        found = self.requests()[0]
        self.assertEqual((found['status'], found['partner'], found['decision']['partner']), (replan.ADJUSTED, '10', '20'))
        self.assertEqual((found['decision']['first'], found['decision']['second']), ('20', '0'))
        self.assertEqual(self.ask(fleet='10', partner='20')[0], 409)

    def test_accepted_request_is_applied_only_when_the_approved_sequence_reflects_it(self):
        self.ask()
        ident = self.requests()[0]['id']
        self.assertEqual(self.decide(ident)[0], 200)
        found = self.requests()[0]
        self.assertEqual((found['status'], found['decision']['first'], found['decision']['second']),
                         (replan.ACCEPTED, '20', '0'))
        self.assertEqual(self.request(self.editor, 'state')[1]['baseline']['id'], self.approved)
        state = self.request(self.admin, 'state')[1]
        other = self.ready(dict(action='resequence', baseline=self.approved, revision=state['revision'],
                                fleet_sequence=['10', '0', '20', '30', '40']))
        code, published = self.request(self.admin, 'approve', dict(id=other['id'], baseline=self.approved, confirmed=True))
        self.assertEqual(code, 200, published)
        self.assertEqual(self.requests()[0]['status'], replan.ACCEPTED)
        state = self.request(self.admin, 'state')[1]
        order = ['20', '10', '0', '30', '40']
        draft = self.ready(dict(action='resequence', baseline=published['id'], revision=state['revision'], fleet_sequence=order))
        code, result = self.request(self.admin, 'approve', dict(id=draft['id'], baseline=published['id'], confirmed=True))
        self.assertEqual(code, 200, result)
        found = self.requests()[0]
        self.assertEqual(found['status'], replan.APPLIED)
        self.assertEqual(found['applied']['baseline'], result['id'])
        self.assertEqual(self.request(self.editor, 'state')[1]['baseline']['plan']['fleet_sequence'], order)

    def test_request_after_a_new_approval_uses_the_current_baseline(self):
        state = self.request(self.admin, 'state')[1]
        draft = self.ready(dict(action='resequence', baseline=self.approved, revision=state['revision'],
                                fleet_sequence=['10', '0', '20', '30', '40']))
        code, published = self.request(self.admin, 'approve', dict(id=draft['id'], baseline=self.approved, confirmed=True))
        self.assertEqual(code, 200, published)
        self.assertEqual(self.ask(baseline=self.approved)[0], 409)
        self.assertEqual(self.ask(baseline=published['id'], fleet='0', partner='10')[0], 422)
        self.assertEqual(self.ask(baseline=published['id'], fleet='0', partner='20')[0], 200)

    def test_history_records_request_and_decision(self):
        self.ask()
        ident = self.requests()[0]['id']
        self.decide(ident, decision='reject', reason='Sem folga na equipe.')
        events = self.request(self.admin, 'history?entity=' + 'Pedido%20de%20replanejamento')[1]['events']
        self.assertEqual([(event['action'], event['actor']) for event in events], [('Alterou', 'admin'), ('Criou', 'editor')])
        detail = self.request(self.admin, 'history/detail?id=' + str(events[0]['id']))[1]
        self.assertEqual(detail['before_data']['situacao'], replan.WAITING)
        self.assertEqual(detail['after_data']['situacao'], replan.REJECTED)
        self.assertEqual(detail['after_data']['dados']['decision']['reason'], 'Sem folga na equipe.')

    def test_a_unchanged_schedule_or_wrong_destination_does_not_apply_a_request(self):
        early,later='2030-11-04T07:30', '2030-11-11T07:30'
        plan={'fleet_sequence':['0','10'],'rows':[dict(id='0|1', fleet='0', group='A', start=early),
                                                 dict(id='10|1', fleet='10', group='A', start=later)]}
        stamp='2030-10-24T10:00:00Z'
        with self.store.db(True) as db:
            ident=replan.create(db,'editor',plan,self.approved,
                                dict(request_id=str(uuid4()),fleet='0',partner='10',cause='other',reason='Ajuste'),stamp)
            replan.decide(db,'admin',plan,dict(id=ident,decision='accept'),stamp,actual={})
            revised={**plan,'fleet_sequence':['10','0']}
            self.assertEqual(replan.mark_applied(db,revised,self.approved,stamp),[])
            revised['rows']=[{**plan['rows'][0],'start':'2030-11-18T07:30'},
                             {**plan['rows'][1],'start':early}]
            self.assertEqual(replan.mark_applied(db,revised,self.approved,stamp),[])
            revised['rows'][0]['start']=later
            self.assertEqual(replan.mark_applied(db,revised,self.approved,stamp),[ident])

    def test_swap_helper_keeps_everything_else_in_place(self):
        self.assertEqual(replan.swapped(['0', '10', '20', '30'], '0', '20'), ['20', '10', '0', '30'])

    def test_database_from_the_previous_version_gets_the_new_table(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'old.sqlite3'
            Store(path).user('antigo', 'existing-test-password', 'gestor')
            with closing(sqlite3.connect(path)) as db, db:
                for trigger in [row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE name LIKE 'audit_replan%'")]:
                    db.execute(f'DROP TRIGGER {trigger}')
                db.execute('DROP TABLE replan_request')
                db.execute('PRAGMA user_version=2')
            with Store(path).db() as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM replan_request').fetchone()[0], 0)
                self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], storage.SCHEMA_VERSION)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM sqlite_master WHERE name LIKE 'audit_replan_request%'").fetchone()[0], 3)


if __name__ == '__main__':
    unittest.main()
