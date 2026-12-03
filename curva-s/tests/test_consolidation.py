import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import consolidation as c, storage, certificate_lifecycle as tls, update_center as u
from fixtures import populate_fixture

class Consolidation(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name); self.db=self.root/'dados'/'oficina.sqlite3'; self.db.parent.mkdir()
        self.store=storage.Store(self.db)
        self.env=patch.dict(os.environ,{'LOCALAPPDATA':str(self.root/'local')}); self.env.start(); self.addCleanup(self.env.stop)
    def test_database_and_migration(self):
        self.store.user('analista','senha-forte-de-teste','gestor')
        populate_fixture(self.store)
        before=c.inspect_database(self.db); self.assertTrue(before['foreign_keys_ok']); self.assertTrue(before['planning_versions'])
        target=self.root/'teste.sqlite3'; report=c.migration_copy(self.db,target)
        self.assertEqual(c.inspect_database(self.db),before); self.assertNotEqual(report['copy']['identity'],before['identity']); self.assertEqual(report['copy']['planning_versions'],before['planning_versions']); self.assertRaises(ValueError,c.migration_copy,self.db,target)
    def test_legacy_schema_migration(self):
        with self.store.db(True) as db: db.execute('PRAGMA user_version=11')
        result=c.migration_copy(self.db,self.root/'migrated.sqlite3'); self.assertEqual(result['source']['schema'],11); self.assertEqual(result['copy']['schema'],storage.SCHEMA_VERSION); self.assertEqual(c.inspect_database(self.db)['schema'],11)
    def test_linear_calendar(self):
        row={'id':'A','backlog':60}; actual={'A':{'pct':50,'stamp':'2026-11-26T12:00:00','actual_start':'2026-11-20'}}
        cal={'weekdays':[0,1,2,3,4],'holidays':['2026-11-23']}
        r=c.linear_physical([row],actual,cal,'2026-11-26'); self.assertEqual(set(r['real']),{'2026-11-20','2026-11-24','2026-11-25','2026-11-26'}); self.assertAlmostEqual(sum(r['real'].values()),30)
        self.assertFalse(c.linear_physical([row],actual,cal,'2026-11-25')['real'])
    def test_report_and_benchmark(self):
        populate_fixture(self.store); before=c.inspect_database(self.db)
        r=c.planning_report(self.db,benchmark=True); self.assertTrue(r['baseline_id']); self.assertGreater(r['benchmark']['tasks'],0); self.assertEqual(c.inspect_database(self.db),before)
    def test_overlap_audit(self):
        slot={'start':'2026-11-26T07:30:00','end':'2026-11-26T08:00:00','weight':1}
        plan={'calendar':{'weekdays':[0,1,2,3,4],'holidays':[]},'rows':[{'id':i,'backlog':1,'slots':[slot],'people':['A']} for i in ['A','B']]}
        r=c.audit_slots(plan); self.assertEqual(r['issue_count'],1); self.assertEqual(r['issues'][0]['type'],'nominal_overlap')
    def test_tls_policy(self):
        self.assertEqual(tls.policy({'tls_days':90,'tls_renew_before':15,'tls_check_seconds':3600})['tls_days'],90)
        self.assertRaises(ValueError,tls.policy,{'tls_days':10,'tls_renew_before':30})
        with patch.object(tls,'certificate_info',return_value={'managed':True,'status':'warning','days_remaining':20}):
            self.assertFalse(tls.needs_renewal({'tls_renew_before':15})); self.assertTrue(tls.needs_renewal({'tls_renew_before':25}))
    def test_signature_policy(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
        self.assertRaises(ValueError,u.verify_signature,'00'*32)
        key=Ed25519PrivateKey.generate(); path=u.base().parent/'config'/'release-signing-public.pem'; path.parent.mkdir(parents=True); path.write_bytes(key.public_key().public_bytes(Encoding.PEM,PublicFormat.SubjectPublicKeyInfo))
        d=hashlib.sha256(b'package').digest(); sig=key.sign(d).hex(); self.assertEqual(u.verify_signature(d.hex(),sig)['mode'],'ed25519'); self.assertRaises(ValueError,u.verify_signature,d.hex()); self.assertRaises(ValueError,u.verify_signature,'00'*32,sig)
    def test_prune_preview_and_protection(self):
        b=u.base(); b.mkdir(parents=True); roots=[]
        for i in range(4):
            folder=b/('pacote-'+f'{i:032x}'); r=folder/'validado'/'curva-s'; r.mkdir(parents=True); (r/'corporate_server.py').touch(); (r/'pcm_install.py').touch(); (folder/'relatorio.json').touch(); roots.append(r)
        u.write(u.pointer(),{'root':str(roots[-1])})
        for i in range(1,4): u.history({'result':'success','old':str(roots[i-1]),'new':str(roots[i])})
        r=u.prune(self.root); self.assertEqual(len(r['packages']),1); self.assertTrue(roots[0].exists()); u.prune(self.root,confirmed=True); self.assertFalse(roots[0].exists()); self.assertTrue(all(x.exists() for x in roots[1:]))
    def test_concurrent_transactions(self):
        from concurrent.futures import ThreadPoolExecutor
        with self.store.db(True) as db: db.execute('CREATE TABLE qa_counter (n INTEGER)'); db.execute('INSERT INTO qa_counter VALUES(0)')
        def worker(_):
            for i in range(10):
                with self.store.db(True) as db: db.execute('UPDATE qa_counter SET n=n+1')
        with ThreadPoolExecutor(max_workers=6) as pool: list(pool.map(worker,range(6)))
        with self.store.db() as db: self.assertEqual(db.execute('SELECT n FROM qa_counter').fetchone()[0],60)
if __name__=='__main__': unittest.main()
