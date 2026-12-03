"""Manual smoke on real HTTP server and isolated SQLite fixture; needs Playwright/Chromium."""
import os,sys,threading
from pathlib import Path
from datetime import datetime,timedelta
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import BoundedServer,API
from test_operational_agenda import Agenda
from box_release import OFFICE_TZ
import planning
from playwright.sync_api import sync_playwright
class Quiet(API):
    def log_message(self,*args): pass

def main():
    f=Agenda(); f.setUp();server=None
    try:
        f.call('agenda_enable',confirmed=True)
        f.clock=datetime.now(OFFICE_TZ)
        target=f.clock.date()+timedelta(days=1)
        while target.weekday() not in f.config['calendar']['weekdays'] or str(target) in f.config['calendar']['holidays']:target+=timedelta(days=1)
        f.call('agenda_save',fleet='A',date=str(target))
        f.store.user('admin','homologacao-test-2026','administrador')
        server=BoundedServer(('127.0.0.1',0),Quiet);server.store=f.store;server.secure=False;server.planning=planning.SimulationWorker(f.store);server.login_lock=threading.Lock();server.attempts={}
        threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}'
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
            page=browser.new_page(viewport={'width':1440,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            response=page.request.post(url+'/api/login',data={'user':'admin','password':'homologacao-test-2026'},headers={'Origin':url});assert response.ok,response.text()
            page.goto(url+'/#week');page.locator('.agenda-kpis-new').wait_for(timeout=15000)
            if target.weekday()<f.clock.date().weekday():page.locator('[data-routine=next]').click()
            page.locator('.agenda-grid-panel .week-entry').first.wait_for(timeout=5000);page.locator('.agenda-grid-panel .week-entry').first.click();page.locator('.agenda-selection [data-routine=close-drawer]').click()
            page.locator('[data-routine=mode][data-mode=board]').click();page.locator('.weekly-group-grid').wait_for();assert page.locator('.weekly-group-cell[data-routine-day]').count()>=5
            page.locator('[data-routine=mode][data-mode=days]').click();page.locator('[name=agendaDay]').fill(str(target));page.locator('.agenda-timeline.daily').wait_for()
            assert page.locator('.agenda-timeline.daily .agenda-bar').count()>0
            for width in (1440,768,390):
                page.set_viewport_size({'width':width,'height':900});page.wait_for_timeout(100)
                overflow=page.evaluate('document.documentElement.scrollWidth-document.documentElement.clientWidth');print('Agenda PDF largura',width,'overflow',overflow,flush=True);assert overflow<=2,overflow
            assert not errors,errors
            browser.close(); print('OK: login, HTTP, SQLite, seleção em contexto, três modos e responsividade.')
    finally:
        if server:server.shutdown();server.server_close()
        f.doCleanups()
if __name__=='__main__':main()
