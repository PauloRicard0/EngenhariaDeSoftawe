import json
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import Request, build_opener, HTTPCookieProcessor
from urllib.error import HTTPError
from http.cookiejar import CookieJar
from concurrent.futures import ThreadPoolExecutor
from app import API, BoundedServer
from storage import Store
from performance import Monitor, latest_backup, is_busy
import planning

class Metrics(unittest.TestCase):
    def test_counts_and_expiration(self):
        t=[1000.]; m=Monitor(clock=lambda:t[0],cpu=lambda:1.)
        a=m.begin();t[0]+=.1;m.finish(a,'/api/actual',200,'ana','POST')
        a=m.begin();t[0]+=.2;m.finish(a,'/api/actual',409,'ana','POST')
        a=m.begin();t[0]+=.3;m.finish(a,'/api/state',503,'bia',busy=True)
        a=m.begin();t[0]+=.4;m.finish(a,'/api/state',None,'bia')
        m.reject();s=m.snapshot(); self.assertEqual((s['users_recent'],s['editors_recent'],s['conflicts'],s['database_busy'],s['errors_5xx'],s['disconnects'],s['rejected_total']),(2,1,1,1,1,1,1))
        self.assertEqual(s['p95_ms'],300.0); self.assertEqual(s['mean_ms'],200.0);self.assertEqual(s['active_requests'],0)
        t[0]+=301; s=m.snapshot(); self.assertEqual(s['requests'],0);self.assertIsNone(s['p95_ms']);self.assertEqual(s['users_recent'],0);self.assertEqual(s['requests_total'],4)
    def test_poll_excluded(self):
        m=Monitor();m.finish(m.begin(),'/api/performance',200,'admin');s=m.snapshot();self.assertEqual(s['requests'],0);self.assertEqual(s['users_recent'],1)
    def test_threads(self):
        m=Monitor()
        def work(i): m.finish(m.begin(),'/api/actual',200,str(i%8),'POST')
        with ThreadPoolExecutor(max_workers=16) as pool: list(pool.map(work,range(1000)))
        s=m.snapshot();self.assertEqual((s['requests'],s['active_requests'],s['editors_recent']),(1000,0,8))
    def test_busy_and_backup(self):
        self.assertTrue(is_busy(sqlite3.OperationalError('database is locked')));self.assertFalse(is_busy(sqlite3.OperationalError('no such table')))
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'oficina.sqlite3';self.assertIsNone(latest_backup(p));b=p.parent/'backups';b.mkdir();(b/'oficina-automatico-2026-11-25.sqlite3').touch();(b/'oficina-automatico-2026-11-26.tmp').touch();self.assertEqual(latest_backup(p),'2026-11-25')

class HTTP(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.store=Store(Path(self.tmp.name)/'test.sqlite3')
        self.store.user('admin','admin-pass-2026','administrador');self.store.user('editor','editor-pass-2026','encarregado')
        self.store.user('planner','planner-pass-2026','planejador')
        self.server=BoundedServer(('127.0.0.1',0),API);self.server.store=self.store;self.server.secure=False;self.server.public_origin=None
        self.server.planning=planning.SimulationWorker(self.store);self.server.login_lock=threading.Lock();self.server.attempts={}
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.tmp.cleanup()
    def call(self,client,path,body=None):
        req=Request(f'http://127.0.0.1:{self.server.server_port}{path}',data=None if body is None else json.dumps(body).encode(),headers={'Content-Type':'application/json'})
        try: response=client.open(req,timeout=10)
        except HTTPError as e: response=e
        with response: return response.code,json.load(response),response.headers
    def login(self,name):
        c=build_opener(HTTPCookieProcessor(CookieJar()));self.assertEqual(self.call(c,'/api/login',dict(user=name,password=f'{name}-pass-2026'))[0],200);return c
    def test_admin_and_headers(self):
        self.assertEqual(self.call(build_opener(),'/api/performance')[0],401)
        for role in ('editor','planner'):
            c=self.login(role);self.assertEqual(self.call(c,'/api/performance')[0],403)
        c=self.login('admin'); self.assertEqual(self.call(c,'/api/state')[0],200)
        code,body,headers=self.call(c,'/api/performance');self.assertEqual(code,200);self.assertEqual(body['worker_limit'],24);self.assertEqual(body['security']['database_encryption'],'not_verified');self.assertEqual(headers['Referrer-Policy'],'no-referrer');self.assertEqual(headers['X-Frame-Options'],'DENY');self.assertEqual(headers['Cache-Control'],'no-store');self.assertNotIn('admin-pass',str(body));self.assertNotIn('token',str(body))
    def test_admin_without_grant(self):
        self.store.user('limited','limited-pass-2026','administrador',['config']);c=self.login('limited');self.assertEqual(self.call(c,'/api/performance')[0],403)

if __name__=='__main__': unittest.main()
