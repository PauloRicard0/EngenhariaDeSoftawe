import unittest
from datetime import datetime
from execution_log import update, summarize
from activity_hours import activity_execution_hours
from motor import STATES, annual_calendar

class ExecutionLog(unittest.TestCase):
    def setUp(self):
        self.config={'calendar':annual_calendar(),'resources':{'people':[{'id':'A'},{'id':'B'}],'absences':[]}}
    def save(self, previous, time, **changes):
        record=dict(status=STATES[1],actual_start='2026-11-23T07:30',people=['A'],block='',block_kind='',block_note='')|changes
        return update(record,previous,{'people':record['people'],'block_scope':record.get('block_scope','total')},datetime.fromisoformat('2026-11-23T'+time),'u')
    def test_substitution_and_total_stop(self):
        a=self.save({},'07:30')
        a=self.save(a,'09:30',people=['B'])
        a=self.save(a,'10:30',people=['B'],block='Material',block_kind='Material')
        a=self.save(a,'13:30',people=['B'])
        a=self.save(a,'15:30',people=['B'],status=STATES[2],actual_end='2026-11-23T15:30')
        s=summarize(a,self.config,datetime(2026,11,23,15,30))
        self.assertEqual(s['tracked_hh'],5)
        self.assertEqual(s['loss_by_reason'],{'Material':2})
        self.assertTrue(s['tracking_complete'])
        self.assertEqual(len(s['executor_history']),3)
    def test_partial_does_not_stop_others(self):
        a=self.save({},'07:30',people=['A','B'])
        a=self.save(a,'08:30',people=['A'],block='Material',block_kind='Material',block_scope='partial')
        a=self.save(a,'09:30',people=['A'])
        s=summarize(a,self.config,datetime(2026,11,23,10,30))
        self.assertEqual(s['tracked_hh'],4)
        self.assertEqual(activity_execution_hours(a,self.config['calendar'],self.config['resources'],datetime(2026,11,23,10,30)),3)
        self.assertEqual(s['partial_loss_by_reason'],{'Material':1})
        self.assertEqual(s['loss_by_reason'],{})
    def test_existing_stop_not_reconstructed(self):
        a=self.save({'block':'Material','actual_start':'2026-11-23T07:30','reported_loss_h':4},'10:30',block='Material',block_kind='Material')
        s=summarize(a,self.config,datetime(2026,11,23,11,30))
        self.assertEqual(s['loss_by_reason'],{'Material':1})
        self.assertTrue(s['impediment_history'][0]['legacy_start_unknown'])
        self.assertFalse(s['tracking_complete'])
    def test_same_reason_does_not_duplicate_and_completion_closes(self):
        a=self.save({},'07:30')
        a=self.save(a,'08:30',block='Material',block_kind='Material')
        a=self.save(a,'09:30',block='Material',block_kind='Material')
        a=self.save(a,'10:30',block='Material',block_kind='Material',status=STATES[2],actual_end='2026-11-23T10:30')
        self.assertEqual(len(a['impediment_events']),1)
        self.assertEqual(a['block'],'')
        self.assertEqual(summarize(a,self.config,datetime(2026,11,23,10,30))['loss_by_reason'],{'Material':2})

    def test_change_reason_closes_previous_and_opens_next(self):
        a=self.save({},'07:30')
        a=self.save(a,'08:00',block='Material',block_kind='Material')
        a=self.save(a,'10:00',block='Ferramenta',block_kind='Ferramenta')
        a=self.save(a,'11:30')
        summary=summarize(a,self.config,datetime(2026,11,23,11,30))
        self.assertEqual(summary['loss_by_reason'],{'Material':2,'Ferramenta':1.5})
        self.assertEqual(len(summary['impediment_history']),2)
        self.assertEqual(a['impediment_events'][0]['end'],a['impediment_events'][1]['start'])
        self.assertTrue(all(e['end'] for e in a['impediment_events']))

    def test_catalogue_rename_preserves_event_and_aggregates_by_immutable_code(self):
        a=self.save({},'07:30')
        a=self.save(a,'08:00',block='Material',block_kind='Material',
                    impediment_code='material',impediment_label='Material')
        original=dict(a['impediment_events'][0])
        a=self.save(a,'09:00',block='Peças e materiais',block_kind='Peças e materiais',
                    impediment_code='material',impediment_label='Peças e materiais')
        self.assertEqual(a['impediment_events'],[original])
        self.config['impediment_causes']=[dict(code='material',label='Peças e materiais')]
        summary=summarize(a,self.config,datetime(2026,11,23,10))
        self.assertEqual(summary['loss_by_code'],{'material':2})
        self.assertEqual(summary['loss_by_reason'],{'Peças e materiais':2})
        self.assertEqual(summary['impediment_history'][0]['label'],'Material')
        a=self.save(a,'10:00',status=STATES[2],actual_end='2026-11-23T10:00',
                    impediment_code='material',impediment_label='Peças e materiais')
        self.assertEqual(a['impediment_code'],'')
        self.assertEqual(a['impediment_events'][0]['end'],'2026-11-23T10:00:00')

    def test_legacy_cause_is_not_rewritten_when_summarized(self):
        event=dict(reason='Motivo antigo livre',note='Detalhe antigo',scope='total',
                   start='2026-11-23T08:00',end='2026-11-23T09:00')
        record=dict(impediment_events=[event])
        summary=summarize(record,self.config,datetime(2026,11,23,10))
        self.assertNotIn('code',event)
        self.assertEqual(summary['loss_by_reason'],{'Motivo antigo livre':1})
        self.assertEqual(summary['loss_by_code'],{'legacy:Motivo antigo livre':1})
