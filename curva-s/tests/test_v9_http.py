"""Integration: real server, cookies, delta, profile layout and remote TV authorization."""
import unittest,json,tempfile,threading,http.cookiejar
from pathlib import Path
from urllib.request import build_opener,ProxyHandler,HTTPCookieProcessor,Request
from urllib.error import HTTPError
from app import BoundedServer,API,Store
import planning

class Quiet(API):
    def log_message(self,*args):pass

class Integration(unittest.TestCase):
    def test_v9_http(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/'test.sqlite3')
            for name,role in [('admin','administrador'),('viewer','tv')]:store.user(name,'password-test-2026',role)
            server=BoundedServer(('127.0.0.1',0),Quiet);server.store=store;server.secure=False;server.planning=planning.SimulationWorker(store);server.login_lock=threading.Lock();server.attempts={}
            worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
            url=f'http://127.0.0.1:{server.server_port}'
            def req(client,route,payload=None,headers=None):
                body=None if payload is None else json.dumps(payload).encode()
                request=Request(url+'/api/'+route,data=body,headers={'Content-Type':'application/json','Origin':url,**(headers or {})})
                try:
                    with client.open(request,timeout=8) as r:return r.status,json.load(r)
                except HTTPError as e:return e.code,json.load(e)
            def login(name):
                c=build_opener(ProxyHandler({}),HTTPCookieProcessor(http.cookiejar.CookieJar()));self.assertEqual(req(c,'login',{'user':name,'password':'password-test-2026'})[0],200);return c
            try:
                admin,viewer=login('admin'),login('viewer');delta={'X-PCM-Delta':'1'}
                code,initial=req(viewer,'state',headers=delta);self.assertEqual(code,200);self.assertEqual(initial['state']['role'],'tv')
                code,a=req(admin,'state');self.assertEqual(code,200)
                a['layout']['page_content']={'geral':{'curve':{'queue':False}},'tv':{'curve':{'queue':True}}}
                body={'layout':a['layout'],'revision':a['revision']}
                self.assertEqual(req(viewer,'layout',body)[0],403);self.assertEqual(req(admin,'layout',body)[0],200)
                code,update=req(viewer,'state',headers={**delta,'X-PCM-State-Base':initial['tag']});self.assertEqual(code,200);self.assertEqual(update['base'],initial['tag']);self.assertEqual(update['changes']['layout']['page_content'],a['layout']['page_content'])
                self.assertEqual(req(viewer,'tv-status')[0],403)
                payload={'tab':'1'*32,'section':'overview'}
                self.assertEqual(req(viewer,'tv-heartbeat',payload),(200,{'command':''}))
                code,list_=req(admin,'tv-status');self.assertEqual(code,200);device=list_['devices'][0]['id']
                self.assertEqual(req(viewer,'tv-refresh',{'id':device})[0],403);self.assertEqual(req(admin,'tv-refresh',{'id':device})[0],200)
                code,cmd=req(viewer,'tv-heartbeat',payload);self.assertEqual(code,200);self.assertTrue(cmd['command']);self.assertEqual(req(viewer,'tv-heartbeat',{**payload,'ack':cmd['command']}),(200,{'command':''}))
            finally:server.shutdown();worker.join();server.server_close()
if __name__=='__main__':unittest.main()
