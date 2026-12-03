"""A displayed installation must match its database generation and a fresh runtime signal."""
import json
import tempfile
import unittest
import datetime as dt
from pathlib import Path
from unittest.mock import patch

import server_dashboard as dashboard
import storage


class RuntimeVisibility(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.db=self.root/'actual.sqlite3';storage.Store(self.db)
        self.identity=dashboard.database_identity(self.db)
        self.config=dict(db=str(self.db),origin='https://pcm.local:8082',port=8082,mode='direct',replica=str(self.root/'backups'))
        self.state=dict(database=str(self.db),database_id=self.identity,heartbeat=950,status='Online',version='package-running',code_root=str(self.root/'codigo'),origin=self.config['origin'])
        self.backup=dict(database_id=self.identity,file=str(self.root/'backups'/'copy.sqlite3'),last_success='2026-12-02T10:00:00Z',ok=True)
        self.drill=dict(database_id=self.identity,stamp='2026-12-02T10:05:00Z',ok=True)

    def summary(self,**changes):
        args=dict(root=self.root,version='package-panel',running=True,database_id=self.identity,backup=self.backup,drill=self.drill,now=1000)
        args.update(changes)
        return dashboard.runtime_summary(self.config,self.state,**args)

    def test_ready_has_actual_bindings_and_generation_matched_backup(self):
        result=self.summary()
        self.assertTrue(result['ready']);self.assertEqual(result['active_database'],str(self.db.resolve()))
        self.assertEqual(result['running_version'],'package-running');self.assertEqual(result['panel_version'],'package-panel')
        self.assertIn('gravada',result['backup']);self.assertIn('Validado',result['recovery'])
        text=dashboard.runtime_text(result)
        for value in (str(self.db),'package-running','package-panel','8082','https://pcm.local'):
            self.assertIn(value,text)

    def test_stopped_never_claims_the_past_database_as_active(self):
        result=self.summary(running=False)
        self.assertEqual(result['state'],'Parado');self.assertFalse(result['ready'])
        self.assertEqual(result['active_database'],'');self.assertEqual(result['running_version'],'')
        self.assertEqual(result['configured_database'],str(self.db.resolve()))

    def test_uptime_requires_current_binding_and_plausible_start(self):
        self.state['started']=40
        self.assertEqual(self.summary()['uptime'],'00h 16min')
        self.state['heartbeat']=1030
        self.assertEqual(self.summary(now=1060)['uptime'],'00h 17min')
        self.state['heartbeat']=950
        self.assertEqual(self.summary(running=False)['uptime'],'—')
        for invalid in (True,'40',0,1200,float('inf'),float('nan')):
            with self.subTest(invalid=invalid):
                self.state['started']=invalid
                result=self.summary()
                self.assertEqual(result['uptime'],'—')
                self.assertIsNone(result['started_at'])
        self.state.update(started=40,heartbeat=900)
        self.assertEqual(self.summary()['uptime'],'—')

    def test_http_has_web_status_without_requiring_https(self):
        self.config.update(mode='http',origin='http://192.168.0.27:8082')
        result=self.summary()
        self.assertEqual(result['web']['state'],'available')
        self.assertIn('HTTP privado respondeu',result['web']['detail'])
        self.assertIn('Serviço web HTTP – Disponível',dashboard.support_summary(result,[]))
        self.state['status']='Verificar'
        self.assertEqual(self.summary()['web']['state'],'unavailable')
        self.assertEqual(self.summary(running=False)['web']['state'],'stopped')

    def test_iis_and_direct_publish_separate_application_and_web_health(self):
        stamp=dt.datetime.fromtimestamp(975,dt.timezone.utc).isoformat()
        for mode in ('direct','iis'):
            with self.subTest(mode=mode):
                self.config['mode']=mode
                self.state['corporate_https']=dict(state='unavailable',code='tls',checked_at=stamp)
                result=self.summary()
                self.assertEqual(result['application']['state'],'available')
                self.assertEqual(result['web']['state'],'unavailable')
                self.assertEqual(result['web']['code'],'tls')
                self.state['corporate_https']=dict(state='available',checked_at=stamp)
                self.assertEqual(self.summary()['web']['state'],'available')
                self.assertEqual(self.summary(running=False)['web']['state'],'stopped')

    def test_stale_future_or_different_generation_is_not_ready(self):
        for updates in ({'heartbeat':800},{'heartbeat':1001},{'database_id':'old-generation'},{'database':str(self.root/'different.sqlite3')}):
            with self.subTest(updates=updates):
                old=self.state;self.state={**old,**updates}
                result=self.summary();self.state=old
                self.assertFalse(result['ready']);self.assertEqual(result['active_database'],'')
                self.assertIn('teste a comunicação',result['next_action'])

    def test_old_generation_backup_and_drill_are_not_approved(self):
        result=self.summary(backup={**self.backup,'database_id':'old'},drill={**self.drill,'database_id':'old'})
        self.assertEqual(result['backup'],'Base atual · cópia pendente')
        self.assertEqual(result['recovery'],'Base atual ainda não ensaiada')

    def test_legacy_runtime_without_database_path_never_confirms_binding(self):
        del self.state['database']
        result=self.summary()
        self.assertFalse(result['ready']);self.assertEqual(result['active_database'],'')
        self.assertIn('Caminho do banco não publicado',result['next_action'])

    def test_update_summary_does_not_display_private_journal(self):
        raw=dict(active={'version':'active'},pending={'token':'secret-transaction','started_at':'today','phase':'iniciando','old_db':'private'},history=[])
        with patch('update_center.status',return_value=raw):
            summary=dashboard.update_summary(self.root)
        self.assertEqual(summary['state'],'pending')
        self.assertNotIn('secret-transaction',json.dumps(summary));self.assertNotIn('private',json.dumps(summary))
        self.assertEqual(self.summary(update=summary)['state'],'Atualização pendente')
        with patch('update_center.status',return_value={'active':{'version':'active'},'pending':None,'history':['record']}),patch('update_center.read',return_value={'result':'rollback','finished_at':'today','token':'secret'}):
            summary=dashboard.update_summary(self.root)
        self.assertEqual(summary['label'],'Versão anterior recuperada');self.assertNotIn('token',summary)

    def test_missing_corrupt_and_existing_config_can_be_read_without_writes(self):
        path=self.root/'corporate.json'
        with patch.object(dashboard,'update_summary',return_value={}):
            self.assertEqual(dashboard.read_runtime_summary(path,self.root,'panel',False)['state'],'Parado')
            self.assertFalse(path.exists())
            path.write_text('[]',encoding='utf-8')
            self.assertEqual(dashboard.read_runtime_summary(path,self.root,'panel',False)['configured_database'],'')
            path.write_text(json.dumps(self.config),encoding='utf-8')
            before=path.read_bytes();result=dashboard.read_runtime_summary(path,self.root,'panel',False)
            self.assertEqual(before,path.read_bytes());self.assertEqual(result['configured_database'],str(self.db.resolve()))


if __name__=='__main__':unittest.main()
