import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import storage
import operational_execution as execution
import operational_policy as policy
import physical_occupancy
import test_routine_maintenance
import test_agenda_optimizer


class Core(unittest.TestCase):
    def fixture(self):
        f=test_routine_maintenance.Routine();f.setUp();self.addCleanup(f.doCleanups);return f

    def test_unblock_checks_accumulated_capacity_and_rolls_back(self):
        f=self.fixture()
        f.config['resources']['boxes'][0]['capacity']=2
        with f.store.db(True) as db:db.execute('UPDATE settings SET data=?',(storage.encode(f.config),))
        a=f.action(f.save(f.payload()),'start')
        a=f.action(a,'progress',pct=10,impediment='Peça')
        b=f.action(f.save(f.payload(fleet='B',people=['Q'])),'start')
        f.config['resources']['teams'][0]['capacity']=1
        with f.store.db(True) as db:db.execute('UPDATE settings SET data=?',(storage.encode(f.config),))
        with self.assertRaisesRegex(ValueError,'Capacidade simultânea'):f.action(a,'progress',pct=20,impediment='')
        with f.store.db() as db:
            import routine_maintenance as routine
            persisted=next(o for o in routine.listing(db) if o['id']==a['id'])
            self.assertEqual(persisted['stages'][0]['impediment'],'Peça')
            self.assertEqual(persisted['stages'][0]['pct'],10)
            self.assertEqual(physical_occupancy.combined_positions(f.store,db,f.config,None,f.clock)['B']['box'],'M')
        f.action(b,'finish',confirmed_exit=True)
        a=f.action(a,'progress',pct=20,impediment='')
        self.assertFalse(a['stages'][0]['impediment'])

    def test_hold_expiry_respected_by_shared_gate(self):
        f=self.fixture()
        with f.store.db(True) as db:
            task={'id':'A|1','fleet':'A','stage':'1','class':'Trator'}
            db.execute('INSERT INTO activity VALUES(?,?,?,?)',('A|1','A','1',storage.encode(task)))
            db.execute('INSERT INTO location VALUES(1,?,?,?,?)',('A','Teste','2026-11-30T07:55','M'))
            db.execute('INSERT INTO entry_reservation VALUES(1,?,?)',('A|1',storage.encode(['P'])))
            f.config['operational_policy']={'reservation_minutes':10}
            with self.assertRaisesRegex(ValueError,'ocupado'):execution.require_resources(f.store,db,f.config,None,'2026-11-30T08:00',['P'],'Trator')
            execution.require_resources(f.store,db,f.config,None,'2026-11-30T08:00',['P'],'Trator',exclude=('Reforma','A|1'))
            execution.require_resources(f.store,db,f.config,None,'2026-11-30T08:05',['P'],'Trator')

    def test_concurrent_admission_gate(self):
        f=self.fixture();barrier=Barrier(2)
        with f.store.db(True) as db:
            for fleet in ['A','B']:
                task={'id':fleet+'|1','fleet':fleet,'stage':'1','class':'Trator'}
                db.execute('INSERT INTO activity VALUES(?,?,?,?)',(task['id'],fleet,'1',storage.encode(task)))
        def enter(fleet):
            barrier.wait(timeout=5)
            try:
                with f.store.db(True) as db:
                    execution.require_resources(f.store,db,f.config,None,'2026-11-30T08:00',['P'],'Trator')
                    ident=db.execute('INSERT INTO location(fleet,author,stamp,box) VALUES(?,?,?,?) RETURNING id',(fleet,'Teste','2026-11-30T08:00','M')).fetchone()[0]
                    db.execute('INSERT INTO entry_reservation VALUES(?,?,?)',(ident,fleet+'|1',storage.encode(['P'])))
                return True
            except ValueError:return False
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(enter,['A','B']))
        self.assertEqual(sum(results),1)
        with f.store.db() as db:self.assertEqual(db.execute('SELECT count(*) FROM entry_reservation').fetchone()[0],1)

    def test_calendar_and_priority(self):
        f=self.fixture();self.assertEqual(policy.available_people(f.config,f.clock),{'P','Q','R'})
        self.assertEqual(policy.available_people(f.config,f.clock.replace(day=1,month=12)),set())
        self.assertEqual(policy.available_people(f.config,f.clock.replace(hour=12)),set())

    def test_alternative_impact_is_read_only(self):
        f=test_agenda_optimizer.Optimizer();f.setUp();self.addCleanup(f.doCleanups)
        result=f.call('agenda_alternatives',fleet='A',date='2026-11-30')
        self.assertTrue(result['alternatives'])
        for option in result['alternatives']:
            self.assertEqual(option['impact']['other_reservations_displaced'],0)
            self.assertIsInstance(option['impact']['delivery_delta_minutes'],int)
        with f.store.db() as db:
            self.assertEqual(db.execute('SELECT data FROM baseline ORDER BY id DESC').fetchone()[0],f.original)
            self.assertEqual(f.store.actual(db),{})
