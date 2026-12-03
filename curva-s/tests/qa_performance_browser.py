"""Optional real browser test, requires Playwright and Chromium. Uses an isolated empty database."""
import os
import sys
import tempfile
from pathlib import Path
import threading
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import API, BoundedServer
from storage import Store
import planning

with tempfile.TemporaryDirectory() as temp:
    store=Store(Path(temp)/'test.sqlite3')
    store.user('admin','admin-test-2026','administrador')
    store.user('editor','editor-test-2026','encarregado')
    server=BoundedServer(('127.0.0.1',0),API)
    server.store=store;server.secure=False;server.public_origin=None
    server.planning=planning.SimulationWorker(store);server.login_lock=threading.Lock();server.attempts={}
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
            url=f'http://127.0.0.1:{server.server_port}'
            for role in ('admin','editor'):
                page=browser.new_page(viewport={'width':1366,'height':768});errors=[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto(url+'/#performance',timeout=7000);page.locator('#login-user').fill(role);page.locator('#login-password').fill(role+'-test-2026');page.locator('.login-submit').click();page.wait_for_selector('#shell',timeout=10000)
                if role=='admin':
                    page.evaluate('location.hash="performance"');page.wait_for_selector('.perf-security',timeout=10000)
                    for w,h in ((1920,1080),(1366,768),(1024,768),(390,844)):
                        page.set_viewport_size({'width':w,'height':h});page.wait_for_timeout(100)
                        assert page.evaluate('document.documentElement.scrollWidth<=document.documentElement.clientWidth'), f'overflow {w}'
                        print('OK browser',w,h,flush=True)
                else:
                    page.evaluate('location.hash="performance"');page.wait_for_timeout(300)
                    assert page.locator('a[href="#performance"]').count()==0 and page.evaluate('location.hash')!='#performance'
                    print('OK restricted browser',flush=True)
                assert not errors,errors
                page.close()
            browser.close()
    finally:
        server.shutdown();server.server_close();thread.join()
