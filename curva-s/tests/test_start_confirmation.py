import unittest
from support import freeze_module

# Module fixtures are not inherited from the imported integration test.
setUpModule, tearDownModule = freeze_module()
from start_confirmation import confirm
from test_admission_staff import task, config
from motor import STATES

class StartConfirmation(unittest.TestCase):
    def setUp(self):
        self.task=task('A|1',crew=2)
        self.config=config([dict(id='P1',team='EQ'),dict(id='P2',team='EQ'),dict(id='P3',team='EQ',classes=['OTHER'])])
    def apply(self, record, previous=None, payload=None):
        confirm(record,previous or {},payload or {},self.task,['P1','P3'],['P1','P2'],self.config,'Analista','2026-11-25T09:00:00')
        return record
    def record(self,people=('P1','P2')):
        return dict(status=STATES[1],actual_start='2026-11-25T09:00',people=list(people))
    def payload(self,people=('P1','P2')):
        return dict(start_roster_confirmed=True,people=list(people))
    def test_missing_confirmation(self):
        for payload in ({'people':['P1','P2']},{'start_roster_confirmed':True},{'start_roster_confirmed':'true','people':['P1','P2']}):
            with self.subTest(payload=payload),self.assertRaisesRegex(ValueError,'Confirme os executantes'):
                self.apply(self.record(),payload=payload)
    def test_incomplete_and_duplicates(self):
        for people in ([],['P1'],['P1','P1']):
            with self.subTest(people=people),self.assertRaisesRegex(ValueError,'pelo menos 2'):
                self.apply(self.record(people),payload=self.payload(people))
    def test_unqualified(self):
        with self.assertRaisesRegex(ValueError,'sem habilitação'):
            self.apply(self.record(['P1','P3']),payload=self.payload(['P1','P3']))
    def test_confirm_replacement(self):
        result=self.apply(self.record(),payload=self.payload())['start_confirmation']
        self.assertEqual(result['people'],['P1','P2'])
        self.assertEqual(result['planned'],['P1','P3'])
        self.assertEqual(result['reserved'],['P1','P2'])
        self.assertEqual(result['by'],'Analista')
    def test_later_edit_preserves_confirmation(self):
        old=self.apply(self.record(),payload=self.payload())
        new=self.apply(self.record(['P2']),previous=old)
        self.assertEqual(new['start_confirmation'],old['start_confirmation'])
    def test_nonstart_and_legacy(self):
        self.assertNotIn('start_confirmation',self.apply(dict(status=STATES[0],actual_start='')))
        self.assertNotIn('start_confirmation',self.apply(self.record(),previous=self.record()))

from test_box_exit import Integration as Fixture

class Endpoint(Fixture):
    def test_start_requires_confirmation_and_keeps_baseline(self):
        before=self.request(self.admin,'state')[1]['baseline']
        # O auxiliar `report` já confirma a lista por padrão; aqui a confirmação é justamente o que se quer ausente.
        code,result=self.report('A|1',STATES[1],people=['P1'],start_roster_confirmed=False)
        self.assertEqual(code,422,result)
        self.assertIn('Confirme os executantes',result['error'])
        code,result=self.report('A|1',STATES[1],people=['P2'],start_roster_confirmed=True)
        self.assertEqual(code,422,result)
        self.assertIn('entrada física',result['error'])
        self.enter('A','LUB',exceptional=True)
        code,result=self.report('A|1',STATES[1],people=['P2'],start_roster_confirmed=True)
        self.assertEqual(code,200,result)
        state=self.request(self.admin,'state')[1]
        self.assertEqual(state['actual']['A|1']['start_confirmation']['people'],['P2'])
        self.assertEqual(state['baseline'],before)
        self.enter('B','PRI',exceptional=True)
        code,result=self.report('B|1',STATES[1],people=['P2'],start_roster_confirmed=True)
        self.assertEqual(code,422,result)
        self.assertIn('ocupado',result['error'])
        code,result=self.report('B|1',STATES[1],people=['P1'],start_roster_confirmed=True)
        self.assertEqual(code,200,result)

for name in dir(Fixture):
    if name.startswith('test_'):setattr(Endpoint,name,None)
del Fixture

if __name__=='__main__':unittest.main()
