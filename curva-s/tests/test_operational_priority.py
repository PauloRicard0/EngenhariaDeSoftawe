import unittest
from operational_policy import priority_key
from test_admission_staff import Staff, queue, config, task

class Priority(unittest.TestCase):
    def entry(self, **kwargs):
        return dict(fleet='A', planned_start='2026-11-25T08:00', **kwargs)

    def test_lexicographic_order(self):
        key=priority_key
        lower=self.entry(continuity=True,group_priority=100,weekly_commitment=True,released_at='2026-11-01T08:00')
        self.assertLess(key(self.entry(emergency=True),[2]),key(lower,[0]))
        self.assertLess(key(self.entry(continuity=True),[2]),key(self.entry(group_priority=100,weekly_commitment=True),[0]))
        self.assertLess(key(self.entry(group_priority=1),[2]),key(self.entry(weekly_commitment=True),[0]))
        self.assertLess(key(self.entry(weekly_commitment=True),[2]),key(self.entry(),[0]))
        self.assertLess(key(self.entry(),[0]),key(self.entry(released_at='2026-11-01T08:00'),[1]))
        self.assertLess(key(self.entry(released_at='2026-11-01T08:00'),[2]),key(self.entry(),[1]))
        self.assertLess(key(self.entry(),[1]),key(self.entry(),[2]))

    def test_admission_continuity_then_group_then_week(self):
        for flag,value in [('continuity',True),('group_priority',20),('weekly_commitment',True)]:
            q=queue();q['B2']['operational'][0][flag]=value
            q=Staff().setup_staff().decorate(q)
            self.assertTrue(q['B2']['operational'][0]['can_enter'],flag)
            self.assertFalse(q['B1']['operational'][0]['can_enter'],flag)

    def test_principal_before_older_support_but_emergency_first(self):
        cfg=config([dict(id='P1',team='EQ',classes=['D'],secondary_classes=['C'])])
        for emergency,expected in [(False,'B2'),(True,'B1')]:
            q=queue();q['B1']['operational'][0]['emergency']=emergency
            q=Staff().setup_staff(cfg=cfg,tasks=[task('A|1','C'),task('B|1','D')]).decorate(q)
            self.assertTrue(q[expected]['operational'][0]['can_enter'])

    def test_emergency_does_not_displace_held_crew(self):
        q=queue();q['B2']['operational'][0]['emergency']=True
        q=Staff().setup_staff(holds={'A|1':{'people':['P1']}}).decorate(q)
        self.assertFalse(q['B2']['operational'][0]['can_enter'])
        self.assertTrue(q['B1']['operational'][0]['can_enter'])
