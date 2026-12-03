"""Browser exercise on real non-loopback private IPv4 with full HTTP server."""
import os,sys,socket,subprocess,tempfile,time,json
from pathlib import Path
from urllib.request import build_opener, ProxyHandler, Request, HTTPCookieProcessor
from http.cookiejar import CookieJar
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
import storage, corporate_setup
from hosting_manager import private_ipv4

def main():
    addresses=[]
    for candidate in corporate_setup.detect_ips():
        try: addresses.append(private_ipv4(candidate))
        except ValueError: pass
    local_only=os.environ.get("PCM_BROWSER_LOCAL_ONLY")=="1"
    # PCM_BROWSER_LOCAL_ONLY=1 roda o mesmo roteiro em 127.0.0.1 (sem a parte de LAN HTTP) onde não há IPv4 privado.
    if not addresses and not local_only: raise RuntimeError('Ambiente sem IPv4 privado para homologação HTTP (use PCM_BROWSER_LOCAL_ONLY=1).')
    ip="127.0.0.1" if local_only else addresses[0]
    with socket.socket() as s:
        s.bind((ip,0)); port=s.getsockname()[1]
    url=f'http://{ip}:{port}'
    with tempfile.TemporaryDirectory() as td:
        db=Path(td)/'db.sqlite3'; store=storage.Store(db);store.user('admin','admin-pass-2026','administrador');store.user('tv','tv-pass-2026','tv')
        proc=subprocess.Popen([sys.executable,str(ROOT/'app.py'),'serve','--db',str(db),'--bind',ip,'--port',str(port)]+([] if local_only else ['--lan-http','--environment','teste']),stdout=subprocess.DEVNULL,stderr=subprocess.STDOUT)
        try:
            op=build_opener(ProxyHandler({}),HTTPCookieProcessor(CookieJar()))
            for i in range(60):
                try:
                    with op.open(url+'/healthz',timeout=1) as r: assert json.load(r)['ok'];break
                except Exception:
                    if proc.poll() is not None: raise RuntimeError(f'HTTP falhou: {proc.returncode}')
                    time.sleep(.1)
            else: raise RuntimeError('HTTP não iniciou')
            payload=json.dumps({'user':'admin','password':'admin-pass-2026'}).encode()
            with op.open(Request(url+'/api/login',data=payload,headers={'Content-Type':'application/json','Origin':url}),timeout=5) as r: assert r.status==200 and 'Secure' not in r.headers['Set-Cookie']
            with op.open(url+'/api/state',timeout=5) as r: state=json.load(r); assert state['role']=='administrador'
            if os.environ.get('PCM_HTTP_API_ONLY')=='1':
                state['layout']['tv']['profiles']={'tv':{'playlist':['overview'],'durations':{'overview':45},'refreshSeconds':10,'autoplay':False,'compactHeader':True,'contrast':False}}
                state['layout']['tv']['cards']['limits']['webQueue']=4
                state['layout']['tv']['cards']['limits']['tvQueue']=9
                state['layout']['tv']['cards']['fields']['permanence']['technicians']=False
                body=json.dumps({'revision':state['revision'],'layout':state['layout']}).encode()
                with op.open(Request(url+'/api/layout',data=body,headers={'Content-Type':'application/json','Origin':url}),timeout=5) as r: assert r.status==200
                tvop=build_opener(ProxyHandler({}),HTTPCookieProcessor(CookieJar()))
                with tvop.open(Request(url+'/api/login',data=json.dumps({'user':'tv','password':'tv-pass-2026'}).encode(),headers={'Content-Type':'application/json','Origin':url}),timeout=5) as r: assert r.status==200
                with tvop.open(url+'/api/state',timeout=5) as r: tvstate=json.load(r); assert tvstate['layout']['tv']['profiles']['tv']['durations']['overview']==45; assert tvstate['layout']['tv']['cards']['limits']['webQueue']==4 and tvstate['layout']['tv']['cards']['limits']['tvQueue']==9 and tvstate['layout']['tv']['cards']['fields']['permanence']['technicians'] is False
                from urllib.error import HTTPError
                try: tvop.open(Request(url+'/api/layout',data=body,headers={'Content-Type':'application/json','Origin':url}),timeout=5)
                except HTTPError as e: assert e.code==403
                else: raise AssertionError('TV pôde alterar layout')
                print('Configuração central salva e lida pela TV; alteração sem permissão recusada: OK',flush=True)
            print('HTTP: login e consulta autenticada em '+ip+' OK',flush=True)
            if os.environ.get('PCM_HTTP_API_ONLY')=='1': return
            with sync_playwright() as p:
                b=p.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--no-proxy-server'])
                def login(user):
                    page=b.new_page(viewport={'width':1366,'height':768});page.set_default_timeout(10000);page.goto(url);page.locator('#login-user').fill(user);page.locator('#login-password').fill(user+'-pass-2026');page.locator('.login-submit').click();page.locator('[data-action=tv-start]').wait_for();return page
                admin=login('admin');admin.goto(url+'/#layout');admin.locator('#layout-form').wait_for()
                admin.locator('[data-tv-scope]').select_option('tv')
                profile=admin.locator('[data-tv-scope-panel=tv]')
                profile.locator('[name=profile_tv]').check()
                profile.get_by_text('Exibição e atualização',exact=True).click()
                profile.locator('input[name^=show_tv_]').evaluate_all('(nodes)=>nodes.forEach(n=>n.checked=false)'); profile.locator('[name=show_tv_overview]').evaluate('(n)=>{n.checked=true}'); profile.locator('[name=time_tv_overview]').evaluate('(n)=>{n.value=45}'); profile.locator('[name=refresh_tv]').evaluate('(e)=>{e.value=10;e.dispatchEvent(new Event("input",{bubbles:true}))}'); profile.locator('[name=autoplay_tv]').uncheck();
                admin.locator('[data-action=layout-save]').click();admin.wait_for_function("() => document.querySelector('#layout-status')?.textContent.includes('Layout salvo')")
                tv=login('tv'); errors=[];tv.on('pageerror',lambda e:errors.append(str(e)));tv.locator('[data-action=tv-start]').click();tv.locator('#shell.tv-compact-header').wait_for();tv.wait_for_function("() => document.querySelector('#tv-position')?.textContent.includes('Evolução física')");
                assert not tv.locator('[data-action=tv-customize], [data-action=tv-refresh-toggle]').count()
                assert tv.locator('.tv-deck>.tv-slide').count()==1
                pause=tv.locator('[data-action=tv-pause]'); assert pause.get_attribute('aria-pressed')=='true'; pause.click(); assert pause.get_attribute('aria-pressed')=='false'; pause.click(); assert pause.get_attribute('aria-pressed')=='true'
                assert not errors,errors
                print('HTTP privado + login + configuração por perfil via administrador + apresentação sem edição: OK',flush=True)
                b.close()
        finally: proc.terminate();proc.wait(timeout=10)
if __name__=='__main__':main()
