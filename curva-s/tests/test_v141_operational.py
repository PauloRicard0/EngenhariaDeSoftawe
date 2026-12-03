import copy
import unittest
from datetime import datetime
from box_release import OFFICE_TZ, is_released
from precedence_exception import change, blockers, waived
from operational_execution import claims, require_free
from operational_insights import diagnostics

CLOCK='2026-11-30T08:00'
NOW=datetime(2026,11,30,8,tzinfo=OFFICE_TZ)
TASK=dict(id='A|3',fleet='A',deps=['A|1','A|2'],dependency_rules={'A|2':{'type':'II','lag':30}})
PENDING={'status':'Não iniciada','pct':0}

class Operational(unittest.TestCase):
    def test_protected_dependency_is_not_waived_by_legacy_authorize(self):
        g=change(TASK,{},PENDING,'protect','Segurança','admin',CLOCK,['A|1'])
        r={**PENDING,'precedence_exception':g}
        g=change(TASK,{},r,'authorize','Atividade independente','admin',CLOCK)
        r['precedence_exception']=g
        self.assertFalse(waived(TASK,'A|1',r,CLOCK));self.assertTrue(waived(TASK,'A|2',r,CLOCK))
        self.assertFalse(is_released(TASK,{'A|3':r},CLOCK))
        self.assertEqual(set(blockers(TASK,{'A|3':r},CLOCK,CLOCK)),{'A|1'})
    def test_independent_scope_and_rule_drift(self):
        g=change(TASK,{},PENDING,'independent','Sem interferência','admin',CLOCK,['A|2'])
        r={'precedence_exception':g}
        self.assertEqual(g['mode'],'independent')
        self.assertFalse(waived(TASK,'A|1',r,CLOCK));self.assertTrue(waived(TASK,'A|2',r,CLOCK))
        self.assertFalse(waived(TASK,'A|2',r,'2026-11-30T07:59'))
        self.assertFalse(waived({**TASK,'dependency_rules':{}},'A|2',r,CLOCK))
        self.assertFalse(waived(TASK,'A|2',{'precedence_exception':change(TASK,{},r,'revoke','', 'admin',CLOCK)},CLOCK))
    def test_protection_requires_explicit_change(self):
        g=change(TASK,{},PENDING,'protect','Risco','admin',CLOCK,['A|2']);r={'precedence_exception':g}
        with self.assertRaises(ValueError):change(TASK,{},r,'independent','Paralelo','admin',CLOCK,['A|2'])
        with self.assertRaises(ValueError):change(TASK,{},r,'authorize','Paralelo','admin',CLOCK,['X'])
        with self.assertRaises(ValueError):change(TASK,{},dict(r,actual_start=CLOCK),'unprotect','Revisão','admin',CLOCK,['A|2'])
    def test_condition_uses_real_start_and_lag(self):
        reports={'A|1':dict(status='Encerrada',pct=100,actual_end='2026-11-30T07:30'),'A|2':dict(status='Em andamento',actual_start='2026-11-30T07:45')}
        self.assertFalse(is_released(TASK,reports,CLOCK));self.assertTrue(is_released(TASK,reports,'2026-11-30T08:15'))
    def test_claims_across_modalities_and_release(self):
        actual={'A|1':dict(status='Em andamento',actual_start=CLOCK,people=['P'])};planned={'A|1':dict(fleet='A')}
        routine=[dict(id='R',fleet='B',stages=[dict(stage_id='S',status='Em andamento',people=['Q'])])]
        cc=[dict(id='C',cost_center='01',stages=[dict(stage_id='S',status='Em andamento',people=['R'])])]
        rows=list(claims(actual,planned,routine,cc,CLOCK));self.assertEqual({r[0] for r in rows},{'P','Q','R'})
        for person in ('P','Q','R'):
            with self.assertRaises(ValueError):require_free(rows,[person])
        require_free(rows,['P'],exclude=('Reforma','A|1'))
        routine[0]['stages'][0]['paused']=True;require_free(list(claims(actual,planned,routine,cc,CLOCK)),['Q'])
    def test_diagnostic_readonly_cc_and_closure(self):
        state={'config':{},'tasks':[dict(id='A|1',fleet='A',box='M')], 'actual':{'A|1':dict(status='Em andamento',actual_start=CLOCK,people=['P'])},'positions':{'A':{'box':'E'}},'cc_services':[dict(id='C',cost_center='01',stages=[dict(name='Serviço',status='Em andamento',actual_start=CLOCK,people=['P']),dict(name='Outro',status='Encerrada',pct=100,actual_start=CLOCK,actual_end=CLOCK,remaining_hours=1,impediment='Peça')])]}
        before=copy.deepcopy(state);issues=diagnostics(state,NOW);self.assertEqual(state,before)
        kinds={r['kind'] for r in issues};self.assertTrue({'Possível conflito de executante','Encerramento com saldo técnico','Impedimento aberto após encerramento','Possível divergência de posição física'}<=kinds)
    def test_diagnosis_flags_absence(self):
        state={'config':{'calendar':{'weekdays':[0,1,2,3,4],'holidays':[]},'resources':{'people':[dict(id='P')],'absences':[dict(person='P',start='2026-11-30',end='2026-11-30')]}},'operational_agenda':{'entries':{'A':{'rows':[dict(id='A|1',people=['P'],slots=[dict(start=CLOCK,end='2026-11-30T09:00')])]}}}}
        self.assertTrue(any(r['kind']=='Reserva fora da escala ou ausência' for r in diagnostics(state,NOW)))
