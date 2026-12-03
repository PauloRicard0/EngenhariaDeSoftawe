import unittest
from operational_metrics import measurements
from motor import STATES
import layout


class OperationalMeasurements(unittest.TestCase):
    def test_absence_zero_and_quick_update(self):
        self.assertEqual(measurements({}, {}, ['Material']), {})
        previous=measurements({'reported_hh':'7.5','reported_loss_h':'2','reported_loss_reason':'Material'}, {}, ['Material'])
        self.assertEqual(previous, {'reported_hh':7.5,'reported_loss_h':2.,'reported_loss_reason':'Material'})
        self.assertEqual(measurements({},previous,[]),previous)
        self.assertEqual(measurements({'reported_hh':'0','reported_loss_h':''},previous,['Material']),{'reported_hh':0.})
    def test_invalid_hours_and_reason(self):
        for p in ({'reported_hh':-1},{'reported_hh':'NaN'},{'reported_hh':True},{'reported_loss_h':1},{'reported_loss_h':1,'reported_loss_reason':'Inventado'}):
            with self.subTest(p=p),self.assertRaises(ValueError):
                measurements(p,{},['Material'])
    def test_tv_migration(self):
        old={'tv':{'playlist':['plant','overview','assets','flow'],'playlist_version':2}}
        new=layout.current({'layout':old})
        self.assertEqual(new['tv']['playlist'],['plant','overview','labor','losses','assets','permanence','flow'])
        self.assertEqual(layout.current({'layout':new}),new)
        self.assertEqual(layout.current({'layout':{'tv':{'playlist':['plant','flow'],'playlist_version':2}}})['tv']['playlist'],['plant','flow'])

# Reuse existing HTTP fixture without importing its TestCase into discovery.
from test_scope import ScopeFixture
from support import freeze_module

setUpModule, tearDownModule = freeze_module()
class OperationalAPI(ScopeFixture, unittest.TestCase):
    def test_save_quick_update_and_clear(self):
        self.register_arrivals('0')
        key='0|1'
        def save(**changes):
            state=self.request(self.admin,'state')[1]
            body=dict(id=key,version=state['actual'].get(key,{}).get('version',0),status=STATES[1],pct=30,actual_start=state['today'])|changes
            return self.request(self.admin,'actual',body)
        self.assertEqual(save(reported_hh='7.5',reported_loss_h='2',reported_loss_reason='Box ocupado')[0],200)
        self.assertEqual(save(pct=40)[0],200)
        record=self.request(self.admin,'state')[1]['actual'][key]
        self.assertEqual((record['reported_hh'],record['reported_loss_h'],record['reported_loss_reason']),(7.5,2.,'Box ocupado'))
        self.assertEqual(save(reported_hh=-2)[0],422)
        self.assertEqual(save(reported_hh='',reported_loss_h='')[0],200)
        record=self.request(self.admin,'state')[1]['actual'][key]
        self.assertNotIn('reported_hh',record)
        self.assertNotIn('reported_loss_h',record)
