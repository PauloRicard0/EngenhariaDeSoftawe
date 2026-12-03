import unittest
from datetime import datetime
from resource_review import future_conflicts
from storage import default_config

class ResourceReview(unittest.TestCase):
    def test_future_only_and_scope(self):
        c=default_config();c['resources']={'people':[dict(id='P',team='T',scale='5x2',cycle_start='2026-11-25')],'teams':[dict(id='T',origin='Mecânica',skills=['Mecânica'],capacity=1)],'boxes':[dict(id='B',kind='Principal',classes=[],capacity=1)],'absences':[]}
        row=dict(id='x',fleet='F',group='G',**{'class':'C'},sector='Mecânica',team='T',people=['P'],resource='Principal',box='B',start='2026-11-30T08:00:00',end='2026-11-30T09:00:00')
        plan={'rows':[row]};now=datetime(2026,11,27)
        self.assertIn('folga',str(future_conflicts(c,plan,{},now)))
        self.assertEqual(future_conflicts(c,plan,{'x':{'status':'Encerrada'}},now),[])
        self.assertEqual(future_conflicts(c,plan,{},now,lambda f:False),[])
        self.assertEqual(future_conflicts(c,plan,{},datetime(2026,12,1)),[])
        self.assertEqual(plan['rows'][0],row)
        c['resources']['people'][0].pop('scale');self.assertEqual(future_conflicts(c,plan,{},now),[])

    def test_simultaneous_capacity_and_scope(self):
        c=default_config();c['resources']={'people':[dict(id='P',team='T'),dict(id='Q',team='T')],'teams':[dict(id='T',origin='Mecânica',skills=['Mecânica'],capacity=1)],'boxes':[dict(id='B',kind='Principal',classes=[],capacity=1)],'absences':[]}
        row=dict(id='x',fleet='F',group='G',**{'class':'C'},sector='Mecânica',team='T',people=['P'],resource='Principal',box='B',start='2026-11-30T08:00:00',end='2026-11-30T09:00:00')
        plan={'rows':[row,{**row,'id':'y','fleet':'H','people':['Q']}]};now=datetime(2026,11,27)
        result=future_conflicts(c,plan,{},now,lambda f:f=='F')
        self.assertEqual(len(result),1);self.assertEqual(result[0]['fleet'],'F')
        self.assertTrue(any('simultânea da equipe' in reason for reason in result[0]['reasons']))
        self.assertTrue(any('simultânea do box' in reason for reason in result[0]['reasons']))
        plan['rows'][1].update(start='2026-11-30T09:00:00',end='2026-11-30T10:00:00')
        self.assertEqual(future_conflicts(c,plan,{},now),[])
