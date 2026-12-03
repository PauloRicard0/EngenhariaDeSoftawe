import tempfile, unittest, sqlite3
from pathlib import Path
from contextlib import closing
import storage, fleet_readiness as f, project_migration as m
from visit_cache import VisitCache
from access import authorize
from motor import STATES

class TestReadiness(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name); self.db=self.base/'source.sqlite3'; self.store=storage.Store(self.db)
        self.tasks=[{'fleet':'A','id':'A|1','stage':'1'}]; self.actual={'A|1':{'version':1,'status':STATES[2],'pct':100,'actual_start':'2026-11-19T10:00','actual_end':'2026-11-20T10:00'}}
        self.clock='2026-11-27T10:00'; self.checks=dict.fromkeys(f.FIELDS,'ready')
    def save(self, action, version, admin=True, **extra):
        with self.store.db(True,actor='admin') as db:
            return f.save(db,{'fleet':'A','version':version,'action':action,'note':'Verificado',**extra},self.tasks,self.actual,self.clock,'admin','2026-11-27',can_release=admin)
    def test_release_and_invalidate(self):
        self.save('checklist',0,checks=self.checks,admin=False)
        with self.assertRaises(PermissionError): self.save('release',1,admin=False)
        self.save('release',1)
        with self.store.db() as db:
            self.assertEqual(f.listing(db,self.tasks,self.actual,self.clock)['A']['release_status'],'released')
            self.actual['A|1']['version']=2
            self.assertEqual(f.listing(db,self.tasks,self.actual,self.clock)['A']['release_status'],'review')
            self.assertEqual(db.execute("SELECT count(*) FROM audit_event WHERE entity='Prontidão e liberação técnica'").fetchone()[0],2)
        self.save('revoke',2)
    def test_refuses_stale_incomplete_and_missing_inspection(self):
        self.save('checklist',0,checks={**self.checks,'inspection':'pending'})
        with self.assertRaises(ValueError): self.save('checklist',0,checks=self.checks)
        with self.assertRaises(ValueError): self.save('release',1)
        self.save('checklist',1,checks=self.checks)
        self.actual['A|1']['pct']=80
        with self.assertRaises(ValueError): self.save('release',2)
    def test_migration_preserves_source(self):
        with closing(sqlite3.connect(self.db)) as db:
            db.execute('DROP TABLE fleet_readiness');db.execute('PRAGMA user_version=12');db.commit();db.execute('PRAGMA journal_mode=DELETE')
        legacy=self.db.read_bytes(); target=self.base/'backup-qualquer.db'
        m.snapshot(self.db,target);m.migrate_staged(target)
        self.assertEqual(self.db.read_bytes(),legacy)
        self.assertEqual(m.inspect(target)['schema'],storage.SCHEMA_VERSION)
        with self.store.db() as db: self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],12)
    def test_visit_cache(self):
        c=VisitCache(); calls=[]
        def build(): calls.append(1);return {'box':[1]}
        c.get(('db',1,1),build)['box'].append(2)
        self.assertEqual(c.get(('db',1,1),build),{'box':[1]})
        self.assertEqual(len(calls),1);c.get(('db',1,2),build);self.assertEqual(len(calls),2)
    def test_permissions(self):
        user={'role':'encarregado','permissions':'["edit"]','access':''}
        self.assertEqual(authorize('POST','/api/fleet-readiness',user,{}),['edit'])
        user['role']='tv';user['permissions']='[]'
        with self.assertRaises(PermissionError): authorize('POST','/api/fleet-readiness',user,{})
