"""Regression tests for the separation of operational reservations and approved baseline."""
import copy
import unittest
from box_release import entry_queue, next_stages, displayed_positions
from operational_agenda import operation_plan, execution_plan
from admission_staff import Staffing
from test_admission_staff import config, task, row, STAMP

class OperationalFoundation(unittest.TestCase):
    def setUp(self):
        self.cfg=config([dict(id='P1',team='EQ'),dict(id='P2',team='EQ')])
        self.cfg['resources']['boxes']=[dict(id='M',kind='Principal',classes=[],capacity=1),dict(id='E',kind='Principal',classes=[],capacity=1)]
        self.tasks=[dict(task('A|1'),required_box='M',deps=[]),dict(task('B|1'),required_box='M',deps=[])]
        self.approved={'rows':[dict(row(t),box='M',end='2026-11-24T12:00') for t in self.tasks],'stays':[],'calendar':self.cfg['calendar']}
        self.reserve=dict(self.approved['rows'][0],box='E',people=['P2'],start='2026-11-25T08:00',end='2026-11-25T11:30')
        self.cfg['operational_agenda']={'enabled':True,'entries':{'A':{'rows':[self.reserve],'stays':[]}}}
    def test_approved_unchanged_and_queue_uses_only_explicit_reservations(self):
        before=copy.deepcopy(self.approved)
        p=operation_plan(self.cfg,self.approved)
        self.assertEqual([r['fleet'] for r in p['rows']],['A'])
        self.assertEqual(entry_queue(p,self.tasks,{}, {},STAMP)['E'][0]['fleet'],'A')
        self.assertEqual(self.approved,before)
        self.assertNotIn('M',entry_queue(p,self.tasks,{}, {},STAMP))
    def test_future_reservation_not_early_after_previous_stage(self):
        self.reserve['start']='2026-11-26T08:00';self.reserve['end']='2026-11-26T11:30'
        prev=dict(task('A|0'),deps=[],required_box='M')
        actual={'A|0':dict(status='Encerrada',actual_end='2026-11-24T10:00')}
        p=operation_plan(self.cfg,self.approved)
        self.assertEqual(next_stages(self.tasks+[prev],p,actual,{},STAMP),[])
        self.assertFalse(entry_queue(p,self.tasks+[prev],actual,{},STAMP)['E'][0]['early'])
    def test_running_physical_position_uses_operational_box(self):
        p=execution_plan(self.cfg,self.approved)
        actual={'A|1':dict(status='Em andamento',actual_start='2026-11-25T08:00')}
        self.assertEqual(displayed_positions(self.tasks,p,actual,{},self.cfg['resources']['boxes'],STAMP)['A']['box'],'E')
    def test_staff_respects_explicit_crew(self):
        p=operation_plan(self.cfg,self.approved)
        staff=Staffing(self.tasks,p,{},self.cfg,STAMP,{})
        self.assertEqual(staff.candidates('A|1')[0],['P2'])
        staff.busy.add('P2')
        self.assertEqual(staff.candidates('A|1')[0],[])
    def test_legacy_mode_preserved(self):
        self.cfg['operational_agenda']['enabled']=False
        self.assertIs(operation_plan(self.cfg,self.approved),self.approved)
        self.assertIs(execution_plan(self.cfg,self.approved),self.approved)
