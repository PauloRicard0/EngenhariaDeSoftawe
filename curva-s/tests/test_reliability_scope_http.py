"""Analytical details must obey the same fleet scope as workshop operations."""
import json
import unittest
from datetime import timedelta

import reliability
from app import today
from costs import order_key
from support import freeze_module
from test_scope import ScopeFixture,FLEETS

setUpModule,tearDownModule=freeze_module()


class ReliabilityScope(ScopeFixture,unittest.TestCase):
    def setUp(self):
        super().setUp()
        start=str(today()-timedelta(days=2))
        rows=[]
        for fleet in ('0','30','40'):
            external=fleet=='0'
            rows.append(dict(os='OS-EXTERNA-SECRETA' if external else 'OS-'+fleet,equipment=fleet,
                             workshop='OFICINA-EXTERNA-SECRETA' if external else 'Reboques',
                             motive='MOTIVO-EXTERNO-SECRETO' if external else 'Corretiva não planejada',
                             agent='Agente',entered=start+'T08:00',communicated=None,forecast=None,closed=start+'T12:00',
                             system='Motor',cause='',backlog_hours=0,notes=''))
        with self.store.db(True) as db:
            config,_=self.store.config(db)
            config['equipment']=[dict(fleet=f,group=g,**{'class':c},equipment='Equipamento '+f) for f,g,c in FLEETS]
            db.execute('UPDATE settings SET data=?',(json.dumps(config),))
            settings={**reliability.DEFAULT_SETTINGS,'coverage_start':start,'coverage_end':str(today()),
                      'coverage_fleets':['0','30','40'],
                      'fleet_periods':'0;'+start+';\n30;'+start+';\n40;'+start+';',
                      'motive_categories':{'MOTIVO-EXTERNO-SECRETO':'falha'}}
            reliability.save_settings(db,settings)
            data=dict(orders=rows,sheet='FONTE-EXTERNA-SECRETA',issues=[],skipped=0)
            reliability.import_orders(db,data,'AUTOR-EXTERNO-SECRETO',start+'T13:00','digest',reliability.review(db,data))

    def test_scoped_manager_receives_only_own_population_source_and_settings(self):
        code,result=self.request(self.login('classe'),'reliability',{'preset':'7'})
        self.assertEqual(code,200,result)
        text=json.dumps(result,ensure_ascii=False)
        for secret in ('OS-EXTERNA-SECRETA','OFICINA-EXTERNA-SECRETA','MOTIVO-EXTERNO-SECRETO','FONTE-EXTERNA-SECRETA','AUTOR-EXTERNO-SECRETO'):
            self.assertNotIn(secret,text)
        self.assertEqual(set(result['filters']['equipment']),{'30','40'})
        self.assertEqual(result['total'],2)
        self.assertEqual(result['report']['audit']['source_orders'],2)
        self.assertEqual({r['equipment'] for r in result['report']['equipment_metrics']},{'30','40'})
        self.assertTrue(all(not line.startswith('0;') for line in result['settings']['fleet_periods'].splitlines()))

    def test_external_fleet_filter_cannot_reveal_its_history(self):
        code,result=self.request(self.login('classe'),'reliability',{'preset':'7','filters':{'equipment':'0','history_page':'1'}})
        self.assertEqual(code,200,result)
        self.assertEqual(result['report']['history'],[])
        self.assertNotIn('OS-EXTERNA-SECRETA',json.dumps(result))

    def test_reconciliation_paginates_authorized_orders_and_filters_status(self):
        with self.store.db(True) as db:
            tasks={row['fleet']:row for row in self.store.tasks(db)}
            for fleet, orders in [('30', [f'QA-{i:03}' for i in range(149)]+['OS-30']),
                                  ('0', ['REFERENCIA-EXTERNA'])]:
                for index, order in enumerate(orders, 1):
                    stage=str(1000+index)
                    key=f'{fleet}|{stage}'
                    task={**tasks[fleet], 'id':key, 'stage':stage, 'os':order}
                    db.execute('INSERT INTO activity VALUES(?,?,?,?)', (key,fleet,stage,json.dumps(task)))
                    end=str(today()-timedelta(days=1))+'T11:00'
                    db.execute('INSERT INTO actual VALUES(?,?,?)', (key,1,json.dumps(dict(status='Encerrada',actual_end=end))))
        client=self.login('classe')

        def request(page, disposition=''):
            code,result=self.request(client,'reliability',{'reconciliation':{'page':page,'disposition':disposition}})
            self.assertEqual(code,200,result)
            self.assertNotIn('REFERENCIA-EXTERNA',json.dumps(result))
            return result['source_info']['reconciliation']

        first,second=request(0),request(1)
        rows=first['items']+second['items']
        self.assertEqual((first['pages'],first['total'],len(rows)),(2,150,150))
        self.assertEqual(first['snapshot'],second['snapshot'])
        self.assertEqual(len({(row['fleet'],row['os']) for row in rows}),150)
        closed=request(0,'source_closed')
        self.assertEqual((closed['total'],closed['matched'],closed['items'][0]['os']),(150,1,order_key('OS-30')))

    def test_scoped_manager_cannot_enter_global_source_maintenance(self):
        code,result=self.request(self.login('classe'),'reliability',{'maintenance':True})
        self.assertEqual(code,403,result)

    def test_unrestricted_administrator_keeps_complete_source(self):
        code,result=self.request(self.admin,'reliability',{'preset':'7'})
        self.assertEqual(code,200,result)
        self.assertEqual(result['total'],3)
        self.assertEqual(result['report']['audit']['source_orders'],3)
        self.assertIn('MOTIVO-EXTERNO-SECRETO',json.dumps(result,ensure_ascii=False))

    def test_criteria_suggestions_and_preview_validate_without_saving(self):
        proposal={'preset':'7','criteria_preview':{'target_availability':60.5}}
        lookup={'criteria_orders':'OS-30'}
        status, _ = self.request(self.login('classe'), 'reliability', proposal)
        self.assertEqual(status, 403)
        status, _ = self.request(self.login('classe'), 'reliability', lookup)
        self.assertEqual(status, 403)
        self.assertEqual(self.request(self.admin, 'reliability', lookup),
                         (200, {'orders':[{'os':'OS-30','equipment':'30'}]}))
        status, comparison = self.request(self.admin, 'reliability', proposal)
        self.assertEqual(status, 200, comparison)
        self.assertNotEqual(comparison['before']['target'], comparison['after']['target'])
        self.assertEqual(comparison['after']['target'], 60.5)
        original = self.request(self.admin, 'reliability', {'preset':'7'})[1]['report']['target']
        self.assertEqual(original, comparison['before']['target'])
        status, result = self.request(self.admin, 'reliability', {
            'criteria_preview': {'failure_events': {'OS-30':'mesmo-evento','OS-40':'mesmo-evento'}}})
        self.assertEqual(status, 422, result)


if __name__=='__main__':unittest.main()
