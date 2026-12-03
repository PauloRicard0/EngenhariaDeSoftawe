"""Regression tests for the relational read model and scoped fleet dossier."""
import json
import sqlite3
import unittest
from pathlib import Path
import fleet_passport
import relational_model
import storage
import test_routine_maintenance

class Extensions(unittest.TestCase):
    def setUp(self):
        self.f=test_routine_maintenance.Routine();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.store=self.f.store

    def test_projections_sync_and_rollback(self):
        with self.store.db() as db:
            self.assertEqual(relational_model.verify(db),len(relational_model.MODELS))
            self.assertEqual(db.execute('SELECT count(*) FROM rel_equipment').fetchone()[0],3)
        with self.assertRaises(RuntimeError):
            with self.store.db(True) as db:
                cfg,_=self.store.config(db);cfg['equipment'].pop()
                db.execute('UPDATE settings SET data=?',(storage.encode(cfg),))
                self.assertEqual(db.execute('SELECT count(*) FROM rel_equipment').fetchone()[0],2)
                raise RuntimeError('rollback')
        with self.store.db() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM rel_equipment').fetchone()[0],3)
            self.assertFalse(list(db.execute('PRAGMA foreign_key_check')))
        self.f.save(self.f.payload())
        with self.store.db() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM rel_routine_stage').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT count(*) FROM rel_routine_executor').fetchone()[0],1)
            relational_model.verify(db)

    def test_migration_from_15(self):
        path=Path(self.f.tmp.name)/'v15.sqlite3';self.store.backup(path)
        with sqlite3.connect(path) as db:
            db.execute('DROP VIEW rel_baseline_activity')
            for p in relational_model.MODELS:
                for event in ('insert','update','delete'):
                    db.execute(f'DROP TRIGGER {p.name}_{event}')
                db.execute(f'DROP TABLE {p.name}')
            db.execute('PRAGMA user_version=15')
            original=db.execute('SELECT data FROM settings').fetchone()[0]
        migrated=storage.Store(path)
        with migrated.db() as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],storage.SCHEMA_VERSION)
            self.assertEqual(db.execute('SELECT data FROM settings').fetchone()[0],original)
            self.assertEqual(relational_model.verify(db),len(relational_model.MODELS))

    def test_passport_scope_and_read_only(self):
        self.f.save(self.f.payload())
        user={'role':'encarregado','permissions':'["edit"]','access':'','scope':json.dumps({'fleets':['A']})}
        with self.store.db() as db: before=db.execute('SELECT count(*) FROM audit_event').fetchone()[0]
        dossier=fleet_passport.read(self.store,user,{'fleet':'A'},self.f.clock)
        self.assertEqual(dossier['fleet'],'A');self.assertEqual(len(dossier['routine']),1)
        self.assertIsNone(dossier['cost']);self.assertIsNone(dossier['routine_cost'])
        with self.assertRaises(PermissionError):fleet_passport.read(self.store,user,{'fleet':'B'},self.f.clock)
        with self.assertRaises(PermissionError):fleet_passport.read(self.store,{**user,'role':'tv'},{'fleet':'A'},self.f.clock)
        with self.store.db() as db:self.assertEqual(db.execute('SELECT count(*) FROM audit_event').fetchone()[0],before)

    def test_passport_routine_productive_stages_at_observation_time(self):
        from datetime import timedelta
        user={'role':'encarregado','permissions':'["edit"]','access':'','scope':json.dumps({'fleets':['A','B']})}

        def dossier(fleet, at=None):
            return fleet_passport.read(self.store, user, {'fleet':fleet}, at or self.f.clock)

        order=self.f.action(self.f.save(self.f.payload()),'start')
        order=self.f.action(order,'progress',pct=40)
        model=dossier('A')
        self.assertEqual(model['activities'],[])
        self.assertEqual(model['equipment']['equipment'],'Trator A')
        stage=model['routine'][0]['stages'][0]
        self.assertEqual((stage['execution'],stage['productive'],stage['pct']),('running',True,40))
        self.assertFalse(dossier('A',self.f.clock-timedelta(minutes=1))['routine'][0]['stages'][0]['productive'])
        order=self.f.action(order,'suspend',reason='Aguardando peça',remove_box=False)
        paused=dossier('A')['routine'][0]['stages'][0]
        self.assertEqual((paused['paused'],paused['productive'],paused['pct']),(True,False,40))

        payload=self.f.payload(fleet='B',box='E',people=['R'])
        payload['type']='Preventiva'
        preventive=self.f.action(self.f.save(payload),'start')
        self.assertTrue(dossier('B')['routine'][0]['stages'][0]['productive'])
        self.f.action(preventive,'finish',confirmed_exit=True)
        closed=dossier('B')['routine'][0]['stages'][0]
        self.assertEqual((closed['execution'],closed['productive'],closed['pct']),('closed',False,100))

    def test_passport_equipment_prefers_current_nonempty_catalogue(self):
        user={'role':'encarregado','permissions':'["edit"]','access':'','scope':json.dumps({'fleets':['A']})}
        with self.store.db(True) as db:
            for stage,name in [('1',''),('2','Nome legado da atividade')]:
                row=dict(id='A|'+stage, fleet='A', stage=stage, equipment=name, group='Máquinas', sector='Mecânica', **{'class':'Trator'})
                db.execute('INSERT INTO activity VALUES(?,?,?,?)',(row['id'],'A',stage,storage.encode(row)))
        def name():
            return fleet_passport.read(self.store,user,{'fleet':'A'},self.f.clock)['equipment']['equipment']
        self.assertEqual(name(),'Trator A')
        with self.store.db(True) as db:
            config,_=self.store.config(db)
            config['equipment'][0]['equipment']=' '
            db.execute('UPDATE settings SET data=?',(storage.encode(config),))
        self.assertEqual(name(),'Nome legado da atividade')
