import unittest
from datetime import datetime
from motor import STATES
from precedence_exception import change, waived
from box_release import entry_queue, box_pressure, OFFICE_TZ
from test_box_exit import Integration
from support import freeze_module

setUpModule, tearDownModule = freeze_module()

CLOCK='2026-11-18T12:00'
ROW=dict(id='F|2',fleet='F',box='PRI',stage='2',start='2026-11-30T08:00',deps=['F|1'])
PENDING=dict(status=STATES[0],pct=0)
PARENT=dict(status=STATES[1],pct=50,actual_start='2026-11-18T08:00')

class Pure(unittest.TestCase):
    def grant(self, row=ROW):
        return change(row,{'F|1':PARENT},PENDING,'authorize','Trabalho independente','gestor',CLOCK)
    def test_permission_scope_and_time(self):
        record={'precedence_exception':self.grant()}
        self.assertTrue(waived(ROW,'F|1',record,CLOCK))
        self.assertFalse(waived(ROW,'F|1',record,'2026-11-18T11:59'))
        self.assertFalse(waived(ROW,'F|1',record,'2026-11-18'))
        self.assertFalse(waived({**ROW,'dependency_rules':{'F|1':{'type':'II','lag':5}}},'F|1',record,CLOCK))
        self.assertFalse(waived({**ROW,'deps':['F|1','F|0']},'F|0',record,CLOCK))
    def test_revoke(self):
        record={'precedence_exception':self.grant()}
        revoked=change(ROW,{},record,'revoke',None,'gestor',CLOCK)
        self.assertFalse(waived(ROW,'F|1',{'precedence_exception':revoked},CLOCK))
        with self.assertRaises(ValueError): change(ROW,{},dict(record,actual_start=CLOCK),'revoke',None,'gestor',CLOCK)
    def test_reason_and_block_required(self):
        with self.assertRaises(ValueError): change(ROW,{},PENDING,'authorize',' ','gestor',CLOCK)
        with self.assertRaises(ValueError): change({**ROW,'deps':[]},{},PENDING,'authorize','ok','gestor',CLOCK)
    def test_queue_before_planned_start(self):
        tasks=[dict(id='F|1',fleet='F',backlog=10),dict(id='F|2',fleet='F',backlog=10)]
        reports={'F|1':PARENT,'F|2':{'precedence_exception':self.grant()}}
        stamp=datetime.fromisoformat(CLOCK).replace(tzinfo=OFFICE_TZ)
        found=entry_queue({'rows':[ROW]},tasks,reports,{},stamp)['PRI'][0]
        self.assertTrue(found['ready'] and found['early'] and found['exceptional'])
        self.assertEqual(found['released_at'],CLOCK)
        pressure=box_pressure({'rows':[ROW]},tasks,reports,{},[dict(id='PRI',capacity=1)],stamp)
        self.assertTrue(pressure['PRI']['waiting'][0]['exceptional'])

class Endpoint(Integration):
    # Reuse HTTP fixture, but only run the new tests in this subclass (others run in their original module).
    def test_exception_roundtrip(self):
        self.add_fleet(('D','1','Lubrificação'),('D','2','Principal'),chain=True)
        state=self.request(self.admin,'state')[1]
        baseline=state['baseline']
        body=dict(id='D|2',version=0,exception_action='authorize',exception_reason='Serviço independente')
        self.assertEqual(self.request(self.editor,'actual',body)[0],403)
        code,result=self.request(self.admin,'actual',body)
        self.assertEqual(code,200,result)
        state=self.request(self.admin,'state')[1]
        self.assertEqual(state['baseline'],baseline)
        self.assertNotIn('D|2',state['operation_blockers'])
        self.assertEqual(state['actual']['D|2']['pct'],0)
        self.assertEqual(state['actual']['D|2']['precedence_exception']['author'],'admin')
        self.assertEqual(self.request(self.admin,'actual',{**body,'exception_action':'revoke'})[0],409)
        self.assertEqual(self.request(self.admin,'actual',{**body,'version':1,'exception_action':'revoke'})[0],200)
        state=self.request(self.admin,'state')[1]
        self.assertIn('D|2',state['operation_blockers'])
        self.assertEqual(state['baseline'],baseline)
    def test_the_authorization_is_committed_before_the_response_is_sent(self):
        """Antes o 200 saía dentro da transação: um GET logo depois podia ver a liberação ainda ausente (teste intermitente)."""
        import sqlite3
        from contextlib import closing
        from app import API
        self.add_fleet(('D','1','Lubrificação'),('D','2','Principal'),chain=True)
        seen=[]
        original=API.write_body
        def spy(handler,body):
            # Neste instante o cliente ainda não recebeu o corpo: o que outra conexão lê é o que ele leria em seguida.
            with closing(sqlite3.connect(self.path)) as other:
                row=other.execute("SELECT data FROM actual WHERE id='D|2'").fetchone()
            seen.append(bool(row and 'authorized' in row[0]))
            return original(handler,body)
        API.write_body=spy
        self.addCleanup(setattr,API,'write_body',original)
        body=dict(id='D|2',version=0,exception_action='authorize',exception_reason='Serviço independente')
        self.assertEqual(self.request(self.admin,'actual',body)[0],200)
        self.assertIn(True,seen)                 # a gravação já existia quando a resposta foi escrita
        self.assertNotIn(False,seen[-1:])

    def test_exception_requires_physical_entry(self):
        self.add_fleet(('D','1','Lubrificação'),('D','2','Principal'),chain=True)
        code,result=self.request(self.admin,'actual',dict(id='D|2',version=0,exception_action='authorize',exception_reason='Serviço independente'))
        self.assertEqual(code,200,result)
        code,result=self.report('D|2',STATES[1],actual_start='',now='start',people=['P2'])
        self.assertEqual(code,422,result)
        self.assertIn('entrada física',result['error'])

    def test_start_and_update_after_authorization(self):
        self.add_fleet(('D','1','Lubrificação'),('D','2','Principal'),chain=True)
        code,result=self.request(self.admin,'actual',dict(id='D|2',version=0,exception_action='authorize',exception_reason='Serviço independente'))
        self.assertEqual(code,200,result)
        self.enter('D','PRI',exceptional=True)
        code,result=self.report('D|2',STATES[1],actual_start='',now='start',people=['P2'])
        self.assertEqual(code,200,result)
        actual=self.request(self.admin,'state')[1]['actual']['D|2']
        self.assertTrue(actual['precedence_exception']['used_at'])
        code,result=self.report('D|2',STATES[1],actual_start=actual['actual_start'],pct=55)
        self.assertEqual(code,200,result)
        self.assertEqual(self.request(self.admin,'actual',dict(id='D|2',version=3,exception_action='revoke'))[0],422)

# Avoid duplicating inherited tests when this module is discovered.
for name in dir(Integration):
    if name.startswith('test_'):
        setattr(Endpoint,name,None)
# Unittest also discovers imported classes, so delete the alias.
del Integration
