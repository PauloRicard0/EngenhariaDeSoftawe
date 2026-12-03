"""Smoke test in a real Chromium session with a temporary SQLite database (no production data)."""
import sys, threading, os
from pathlib import Path
from datetime import datetime, timedelta
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_routine_maintenance import Routine
from app import BoundedServer, API
import planning,storage
from box_release import OFFICE_TZ
from playwright.sync_api import sync_playwright

class Quiet(API):
    def log_message(self,*args):pass

def main():
    f=Routine(); f.setUp()
    server=None
    try:
        f.clock=datetime(2026,11,26,8,tzinfo=OFFICE_TZ)
        o=f.save(f.payload(start='2026-11-26T07:30',end='2026-11-26T11:30'))
        o=f.action(o,'start');o=f.action(o,'progress',pct=50);f.action(o,'suspend',reason='Falta de peças',remove_box=True)
        day=datetime.now(OFFICE_TZ).date()+timedelta(days=1)
        while day.weekday() not in f.config['calendar']['weekdays'] or str(day) in f.config['calendar']['holidays']:day+=timedelta(days=1)
        f.save(f.payload(fleet='B',start=str(day)+'T07:30',end=str(day)+'T11:30'))
        with f.store.db(True) as db:
            conf,_=f.store.config(db);conf['operational_agenda']={'enabled':True,'entries':{},'weeks':{}};db.execute('UPDATE settings SET data=?',(storage.encode(conf),))
        f.store.user('admin','homologacao-test-2026','administrador')
        server=BoundedServer(('127.0.0.1',0),Quiet);server.store=f.store;server.secure=False;server.planning=planning.SimulationWorker(f.store);server.login_lock=threading.Lock();server.attempts={}
        worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start();url=f'http://127.0.0.1:{server.server_port}'
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
            page=browser.new_page(viewport={'width':1440,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            response=page.request.post(url+'/api/login',data={'user':'admin','password':'homologacao-test-2026'},headers={'Origin':url});assert response.ok,response.text()
            page.goto(url+'/#week');page.locator('.agenda-suspended summary').wait_for(timeout=15000)
            assert 'Suspensos' in page.locator('.agenda-suspended summary').inner_text()
            page.locator('.agenda-suspended summary').click()
            page.locator('.agenda-suspended [data-action=maintenance-manage]').first.click()
            command=page.locator('dialog.maintenance-command[open]')
            command.locator('option[value=reservation]').wait_for(state='attached',timeout=5000)
            assert command.locator('option[value=progress]').count()==0
            page.keyboard.press('Escape')
            adherence=page.locator('.agenda-analysis')
            adherence.locator(':scope > summary').click()
            adherence.locator('.agenda-adherence').first.wait_for()
            adherence.locator('[name=adherenceDimension]').select_option('sector')
            adherence.locator(':scope > summary').click()
            for width in (1440,768,390):
                page.set_viewport_size({'width':width,'height':900});page.wait_for_timeout(120)
                assert page.locator('.agenda-workspace').is_visible()
                overflow=page.evaluate('document.documentElement.scrollWidth-document.documentElement.clientWidth')
                print('Agenda largura',width,'overflow documento',overflow,flush=True)
                assert overflow<=2,overflow
            assert not errors,errors
            browser.close()
            print('OK: login, servidor HTTP, SQLite, suspensos, ações de saldo, aderência e três resoluções.')
    finally:
        if server:server.shutdown();server.server_close()
        f.doCleanups()
if __name__=='__main__':main()
