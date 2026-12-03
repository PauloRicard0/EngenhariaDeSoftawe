import unittest
import test_routine_maintenance as fixture
from precedence_exception import change, waived

class Corrections(unittest.TestCase):
    def setUp(self):
        self.f=fixture.Routine();self.f.setUp();self.addCleanup(self.f.doCleanups)
    def test_closed_metadata_correction_preserves_actual(self):
        f=self.f;o=f.save(f.payload());o=f.action(o,'start');o=f.action(o,'finish',confirmed_exit=True)
        before=dict(o['stages'][0])
        with self.assertRaisesRegex(ValueError,'corrigir O.S.'):
            f.action(o,'edit_details',name='Atividade corrigida',os='456')
        o=f.action(o,'edit_details',name='Atividade corrigida',os='1001')
        self.assertEqual(o['os'],'1001');self.assertEqual(o['stages'][0],{**before,'name':'Atividade corrigida'})
        with f.store.db() as db:
            self.assertTrue(db.execute("SELECT 1 FROM audit_event WHERE entity='Ordem de manutenção de rotina'").fetchone())
        with self.assertRaises(PermissionError):f.save(dict(id=o['id'],version=o['version'],database_id=f.identity,action='edit_details',stage=0,name='Sem autorização',os='456'),grants=['plan'])
    def test_pending_and_active_metadata_correction(self):
        f=self.f;o=f.save(f.payload());o=f.action(o,'edit_details',name='Limpeza',os='123')
        self.assertEqual(o['stages'][0]['status'],'Programada');o=f.action(o,'start');before=o['stages'][0]['actual_start']
        with self.assertRaisesRegex(ValueError,'corrigir O.S.'):
            f.action(o,'edit_details',name='Lavagem',os='456')
        o=f.action(o,'edit_details',name='Lavagem',os='123');self.assertEqual(o['stages'][0]['actual_start'],before)
    def test_exception_scoped_to_blocking_dependency(self):
        task={'id':'A|2','deps':['A|1']};clock='2026-11-30T08:00';grant=change(task,{}, {},'authorize','Serviço independente','gestor',clock)
        record={'precedence_exception':grant};self.assertTrue(waived(task,'A|1',record,clock));self.assertFalse(waived(task,'A|0',record,clock));self.assertFalse(waived(task,'A|1',record,'2026-11-30T07:59'))
# Do not duplicate imported fixture tests.
