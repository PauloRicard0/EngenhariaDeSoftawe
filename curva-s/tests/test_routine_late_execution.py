"""Late-start regressions: planning timestamps remain immutable; live gates stay authoritative."""
import unittest
from datetime import datetime
from test_routine_maintenance import Routine
import routine_maintenance as r
import unified_admission
from box_release import OFFICE_TZ

class LateExecution(unittest.TestCase):
    def setUp(self):
        self.f=Routine();self.f.setUp();self.addCleanup(self.f.doCleanups)

    def test_late_start_and_progress_without_rebooking(self):
        f=self.f
        order=f.save(f.payload(start='2026-11-30T07:30',end='2026-11-30T08:30'))
        f.clock=datetime(2026,11,30,10,0,tzinfo=OFFICE_TZ)
        with f.store.db() as db:
            s=r.public_orders(db,f.config,f.clock,{})[0]['stages'][0]
            self.assertTrue(s['missed_window'])
            admission,_=unified_admission.build(db,[],{}, {},{}, {},f.config,f.clock)
            self.assertTrue(admission['M']['operational'][0]['can_enter'])
        order=f.action(order,'start');s=order['stages'][0]
        self.assertEqual((s['start'],s['end'],s['actual_start']),('2026-11-30T07:30','2026-11-30T08:30','2026-11-30T10:00'))
        with f.store.db() as db:
            projected=r.effective_orders(db,f.config,f.clock)[0]['stages'][0]
            self.assertEqual(projected['operational_end'],'2026-11-30T11:00')
        with self.assertRaisesRegex(ValueError,'O.S. vinculada'):f.action(order,'edit_details',name='Limpeza dos tanques',os='1234')
        order=f.action(order,'edit_details',name='Limpeza dos tanques',os=order['os'])
        self.assertEqual(order['os'],'1001');self.assertEqual(order['stages'][0]['actual_start'],'2026-11-30T10:00')
        order=f.action(order,'progress',pct=50)
        self.assertEqual(order['stages'][0]['pct'],50)
        order=f.action(order,'finish',keep_box=True)
        with f.store.db() as db:self.assertEqual(r.physical_positions(db)['A']['box'],'M')
        order=f.action(order,'exit',confirmed_exit=True)
        with f.store.db() as db:self.assertEqual(r.physical_positions(db),{})

    def test_pointing_fields_are_atomic_and_baseline_isolated(self):
        f=self.f
        o=f.save(f.payload())
        o=f.action(o,'start',name='Limpeza',os='456',notes='Início',confirmed_entry=True)
        self.assertEqual((o['os'],o['stages'][0]['name'],o['stages'][0]['notes']),('456','Limpeza','Início'))
        o=f.action(o,'progress',pct=45,name='Limpeza dos tanques',notes='Parcial',remaining_hours=2)
        self.assertEqual(o['stages'][0]['pct'],45)
        with self.assertRaises(ValueError):f.action(o,'finish',name='Não gravar',notes='Não gravar')
        with f.store.db() as db:
            self.assertEqual(r.listing(db)[0]['stages'][0]['name'],'Limpeza dos tanques')
        o=f.action(o,'finish',keep_box=True,notes='Concluído no box')
        self.assertEqual((o['stages'][0]['pct'],o['stages'][0]['notes'],o['stages'][0]['exit_pending']),(100,'Concluído no box',True))
        with f.store.db() as db:self.assertEqual(f.store.actual(db),{})

    def test_late_start_still_blocks_occupied_box(self):
        f=self.f
        a=f.save(f.payload(end='2026-11-30T08:30'))
        a=f.action(a,'start');b=f.save(f.payload(fleet='B',people=['Q'],start='2026-11-30T09:30',end='2026-11-30T10:30'))
        f.clock=datetime(2026,11,30,11,0,tzinfo=OFFICE_TZ)
        with self.assertRaises(ValueError):f.action(b,'start')
        a=f.action(a,'finish',confirmed_exit=True)
        b=f.action(b,'start');self.assertEqual(b['stages'][0]['status'],'Em andamento')

    def test_late_start_blocks_current_commitment_other_box(self):
        f=self.f
        f.config['resources']['boxes'].append(dict(id='M2',name='M2',kind='Principal',classes=[],capacity=1))
        import storage
        with f.store.db(True) as db:db.execute('UPDATE settings SET data=?',(storage.encode(f.config),))
        a=f.save(f.payload(end='2026-11-30T08:30'))
        f.save(f.payload(fleet='B',box='M2',start='2026-11-30T09:30',end='2026-11-30T11:30'))
        f.clock=datetime(2026,11,30,10,0,tzinfo=OFFICE_TZ)
        with self.assertRaisesRegex(ValueError,'Conflito de agenda'):f.action(a,'start')

    def test_no_start_in_lunch_or_before_commitment(self):
        f=self.f;a=f.save(f.payload(start='2026-11-30T09:00',end='2026-11-30T10:00'))
        with self.assertRaisesRegex(ValueError,'ainda não liberada'):f.action(a,'start')
        f.clock=datetime(2026,11,30,12,0,tzinfo=OFFICE_TZ)
        with self.assertRaises(ValueError):f.action(a,'start')
