import unittest
from support import freeze_module

# Module fixtures are not inherited from the imported integration test.
setUpModule, tearDownModule = freeze_module()
from executor_exclusivity import conflicts, validate
from motor import STATES
from test_box_exit import Integration as Fixture

START='2026-11-23T07:30'
CLOCK='2026-11-25T10:00'
def running(**kw):
    return dict(status=STATES[1],actual_start=START,people=['P1'],**{}) | kw

class Pure(unittest.TestCase):
    def test_different_or_same_fleet(self):
        for other in ('B|1','A|2'):
            self.assertEqual(conflicts('A|1',running(),{other:running()}, {}, CLOCK),[(other,['P1'])])
        self.assertFalse(conflicts('A|1',running(people=['P2']),{'B|1':running()}, {}, CLOCK))
    def test_total_pause_partial_and_empty_roster(self):
        for record in (running(paused=True),running(block='Material'),running(block='Material',block_scope='partial',people=[])):
            self.assertFalse(conflicts('A|1',running(),{'B|1':record}, {'B|1':{'people':['P1']}},CLOCK))
        self.assertTrue(conflicts('A|1',running(),{'B|1':running(block='Material',block_scope='partial')}, {},CLOCK))
    def test_legacy_fallback_and_future_completion(self):
        legacy=running();del legacy['people']
        self.assertTrue(conflicts('A|1',running(),{'B|1':legacy},{'B|1':{'people':['P1']}},CLOCK))
        self.assertTrue(conflicts('A|1',running(),{'B|1':running(status=STATES[2],actual_end='2026-11-26T08:00')},{},CLOCK))
        self.assertFalse(conflicts('A|1',running(),{'B|1':running(status=STATES[2],actual_end=CLOCK)},{},CLOCK))
    def test_correction_cannot_bypass(self):
        with self.assertRaisesRegex(ValueError,'P1'):
            validate('A|1',running(correction_reason='autorizado'),{'B|1':running()},{},CLOCK)

class Endpoint(Fixture):
    def test_operational_transfer_and_resume(self):
        self.enter('A','LUB',exceptional=True)
        self.enter('B','PRI',exceptional=True)
        self.assertEqual(self.report('A|1',STATES[1],people=['P1'],start_roster_confirmed=True)[0],200)
        code,result=self.report('B|1',STATES[1],people=['P1'],start_roster_confirmed=True)
        self.assertEqual(code,422,result)
        self.assertIn('A|1',result['error'])
        self.assertEqual(self.report('B|1',STATES[1],people=['P2'],start_roster_confirmed=True)[0],200)
        code,result=self.report('A|1',STATES[1],people=['P1'],paused=True)
        self.assertEqual(code,422,result)          # pausar exige motivo
        self.assertIn('motivo da pausa',result['error'])
        self.assertEqual(self.report('A|1',STATES[1],people=['P1'],paused=True,pause_reason='Box ocupado')[0],200)
        self.assertEqual(self.report('B|1',STATES[1],people=['P1'])[0],200)
        self.assertEqual(self.report('A|1',STATES[1],people=['P1'],paused=False)[0],422)
        self.assertEqual(self.report('B|1',STATES[2],people=['P1'])[0],200)
        self.assertEqual(self.report('A|1',STATES[1],people=['P1'],paused=False)[0],200)

for name in dir(Fixture):
    if name.startswith('test_'): setattr(Endpoint,name,None)
del Fixture
