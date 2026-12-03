import unittest, tempfile, sqlite3, json
from pathlib import Path
import costs, finance_integrity as fin, storage, recovery_check, os_policy

class Financial(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'db.sqlite3';self.store=storage.Store(self.path)
        self.rows=[dict(id='A|1',fleet='A',os='10',slots=[dict(start='2026-11-01T08:00',weight=1)]),dict(id='A|2',fleet='A',os='10',slots=[dict(start='2026-11-02T08:00',weight=3)]),dict(id='B|1',fleet='B',os='20',slots=[dict(start='2026-11-02T08:00',weight=1)])]
        self.base=dict(id=1,plan={'rows':self.rows});self.tasks=[dict(r) for r in self.rows]
        with self.store.db(True) as db:
            db.execute('INSERT INTO baseline VALUES(1,?,?,?)',('2026-10-01','test',json.dumps(self.base['plan'])))
            costs.save_plans(db,{'A':100.01,'B':50},{'A','B'},'test','2026-10-01')
    def line(self,id,day='2026-11-08',fleet='A',os='10',total=30):
        return dict(code=fleet,os=os,item_code='P',item='Peça',system='MOTOR',qty=1,total=total,posting_day=day,external_id=id)
    def load(self,db,lines,mode='incremental'):
        data=dict(lines=lines,mode=mode,sheet='Test',skipped=0,issues=[])
        summary=costs.review(db,data,{'A','B'},self.tasks,self.rows)
        costs.import_lines(db,data,'test','2026-11-10','digest',summary)
        return summary
    def build(self,db,allowed=None):
        return costs.build(db,fleets={'A','B'},tasks=self.tasks,plan_rows=self.rows,today='2026-11-10',physical_id=1,allowed=allowed,everyone=allowed is None)
    def test_baseline_immutable_and_cents(self):
        with self.store.db(True) as db:
            v=fin.approve(db,self.base,'test','2026-11-01')
            ref=fin.latest(db,1)
            self.assertEqual(sum(s['cents'] for s in ref['stages'].values()),15001)
            self.assertEqual(sum(ref['days']['A'].values()),10001)
            costs.save_plans(db,{'A':300},{'A','B'},'test','2026-11-10')
            self.assertEqual(self.build(db)['plan']['A'],100.01)
            with self.assertRaises(sqlite3.IntegrityError):db.execute('UPDATE financial_baseline SET author="x" WHERE id=?',(v,))
            with self.assertRaises(ValueError):fin.approve(db,self.base,'test','2026-11-01')
            fin.approve(db,self.base,'test','2026-11-10',expected=v,stage_values={'A|1':100,'A|2':200,'B|1':50})
            self.assertEqual(fin.latest(db,1)['stages']['A|2']['cents'],20000)
    def test_dates_scope_and_shared_order(self):
        with self.store.db(True) as db:
            fin.approve(db,self.base,'test','2026-11-01')
            self.load(db,[self.line('1'),self.line('2','',total=10),self.line('3',os='999',total=99),self.line('4',fleet='B',os='20',total=40),self.line('5','2026-11-15',total=70)])
            result=self.build(db)
            self.assertEqual(result['real_days']['A'],{'2026-11-08':[30,0]})
            self.assertEqual(sum(l[6] for l in result['lines']),80)
            self.assertEqual(result['stage_unassigned']['A'],40)
            self.assertEqual(result['unmatched'][0]['total'],99)
            self.assertEqual(sum(l[6] for l in self.build(db,lambda f:f=='B')['lines']),40)
    def test_incremental_and_reimport(self):
        with self.store.db(True) as db:
            self.load(db,[self.line('1'),self.line('2',total=20)])
            self.load(db,[self.line('1')]); self.assertEqual(sum(l[6] for l in self.build(db)['lines']),50)
            self.load(db,[self.line('1',total=-5)]); self.assertEqual(sum(l[6] for l in self.build(db)['lines']),15)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM cost_line_history').fetchone()[0],2)
            with self.assertRaises(ValueError): self.load(db,[self.line('1',fleet='B',os='20')])
    def test_snapshot_preserves_history_and_rejects_mixed_mode(self):
        with self.store.db(True) as db:
            self.load(db,[self.line('',total=20)],'snapshot');self.load(db,[self.line('',total=25)],'snapshot')
            self.assertEqual(sum(l[6] for l in self.build(db)['lines']),25)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM cost_line_history').fetchone()[0],1)
            with self.assertRaises(ValueError):self.load(db,[self.line('1')])
            self.load(db,[self.line('1',total=30)],'snapshot')
            self.load(db,[self.line('2',total=20)])
            self.assertEqual(sum(l[6] for l in self.build(db)['lines']),50)
    def test_recovery_of_financial_tables(self):
        with self.store.db(True) as db:
            fin.approve(db,self.base,'test','2026-11-01');self.load(db,[self.line('1')])
        backup=Path(self.tmp.name)/'backup.sqlite3';self.store.backup(backup)
        report=recovery_check.check(backup)
        self.assertEqual(report['target_schema'],storage.SCHEMA_VERSION)
        self.assertEqual(report['foreign_key_violations'],0)
    def test_os_validation(self):
        for value in ('',None,'000','A DEFINIR','SEM O.S.','PENDENTE'):
            with self.assertRaises(ValueError):os_policy.require_order(value)
        self.assertEqual(os_policy.require_order('00081'),'00081')
    def test_dates_and_ambiguous_fleets(self):
        self.assertEqual(fin.posting_day('08/11/2026'),'2026-11-08')
        self.assertEqual(costs.match_fleet('AB1',costs.fleet_index({'AB-1','AB1'})),('',False))
        with self.assertRaises(ValueError):fin.posting_day('31/02/2026')

class Migration(unittest.TestCase):
    def test_16_to_17(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'old.sqlite3';store=storage.Store(path)
            with store.db(True) as db:
                db.execute('DROP TABLE financial_baseline');db.execute('DROP TABLE cost_line_meta');db.execute('DROP TABLE cost_line_history')
                db.execute('PRAGMA user_version=16')
                db.execute('INSERT INTO cost_plan VALUES(?,?,?,?)',('A',42,'test','2026-11-01'))
            old=storage.Store(path)
            with old.db() as db:
                self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],storage.SCHEMA_VERSION)
                self.assertEqual(db.execute('SELECT amount FROM cost_plan').fetchone()[0],42)
                self.assertEqual(db.execute('SELECT COUNT(*) FROM financial_baseline').fetchone()[0],0)

class ProductiveOS(unittest.TestCase):
    def test_routine_requires_order_only_for_execution_and_rolls_back(self):
        from test_routine_maintenance import Routine
        f=Routine();f.setUp();self.addCleanup(f.doCleanups)
        o=f.save({**f.payload(),'os':'A DEFINIR'})
        with self.assertRaisesRegex(ValueError,'O.S. válida'):f.action(o,'start')
        with f.store.db() as db:
            import routine_maintenance as routine
            self.assertEqual(routine.listing(db)[0]['stages'][0]['status'],'Programada')
        o=f.action(o,'start',os='00321')
        self.assertEqual(o['os'],'00321')
        o=f.action(o,'progress',pct=20)
        self.assertEqual(o['stages'][0]['os'],'00321')
        with self.assertRaisesRegex(ValueError,'O.S. vinculada'):f.action(o,'progress',pct=21,os='99')
        self.assertEqual(f.action(o,'finish',confirmed_exit=True)['stages'][0]['status'],'Encerrada')
    def test_cc_requires_os_and_reuses(self):
        from test_cc_execution import Execution
        f=Execution();f.setUp();self.addCleanup(f.doCleanups)
        o=f.order()
        import json
        with f.f.store.db(True) as db:
            o['os']='A DEFINIR';db.execute('UPDATE cc_service SET data=? WHERE id=?',(json.dumps(o),o['id']))
        with self.assertRaisesRegex(ValueError,'O.S. válida'):f.action(o,'cc_start',0)
        o=f.send(dict(action='cc_start',id=o['id'],database_id=f.f.identity,version=o['version'],stage=0,os='41002'))['service']
        self.assertEqual(o['stages'][0]['os'],'41002')
        self.assertEqual(f.action(o,'cc_finish',0)['stages'][0]['status'],'Encerrada')
