"""Real browser + real HTTP API + disposable SQLite: cancel and confirm an exact routine drag."""
import os
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import threading
from datetime import datetime,timedelta
from playwright.sync_api import sync_playwright
from app import API,BoundedServer
from box_release import OFFICE_TZ
from planning import SimulationWorker
import routine_maintenance as routine
from test_routine_maintenance import Routine

f=Routine();f.setUp();server=None;worker=None
try:
    f.clock=datetime.now(OFFICE_TZ)
    monday=f.clock.date()+timedelta(days=7-f.clock.weekday())
    source=str(monday+timedelta(days=3));target=str(monday+timedelta(days=2))
    if os.environ.get('PCM_DRAG_REFORM_ACTIVE')=='1':
        import storage
        with f.store.db(True) as db:
            f.config['operational_agenda']={'enabled':True,'entries':{},'weeks':{}}
            db.execute('UPDATE settings SET data=?',(storage.encode(f.config),))
    order=f.save(f.payload(start=source+'T07:30',end=source+'T11:30') | {'type':os.environ.get('PCM_DRAG_TYPE','Corretiva')})
    f.store.user('admin','qa-drag-password-2026','administrador')
    server=BoundedServer(('127.0.0.1',0),API);server.store=f.store;server.secure=False;server.planning=SimulationWorker(f.store);server.login_lock=threading.Lock();server.attempts={}
    worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
    url=f'http://127.0.0.1:{server.server_port}'
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1500,'height':900});page.set_default_timeout(6000)
        response=page.request.post(url+'/api/login',data={'user':'admin','password':'qa-drag-password-2026'},headers={'Origin':url});assert response.ok,response.text()
        page.goto(url+'/#week');page.locator('[data-routine=next]').click();page.locator('[data-routine=mode][data-mode=board]').click()
        def drag():
            cell=page.locator(f'[data-board-group="Máquinas"] [data-board-day="{source}"]')
            fold=cell.locator('details.weekly-fleet-fold');
            if fold.get_attribute('open') is None:fold.locator('summary').click()
            card=cell.locator('[data-drag-order]');destination=page.locator(f'[data-board-group="Máquinas"] [data-routine-day="{target}"]')
            card.drag_to(destination)
            page.locator('dialog[open]').wait_for()
        drag();page.locator('dialog[open]').get_by_text('Voltar',exact=True).click()
        with f.store.db() as db:assert routine.listing(db)[0]['stages'][0]['start']==source+'T07:30'
        drag();page.locator('dialog[open]').get_by_text('Confirmar',exact=True).click()
        page.wait_for_function('(d)=>!!document.querySelector(`[data-board-day="${d}"] [data-board-fleet="A"]`)',arg=target)
        with f.store.db() as db:
            saved=routine.listing(db)[0];assert saved['stages'][0]['start']==target+'T07:30';assert saved['version']==order['version']+1
        selected=page.locator(f'[data-board-day="{target}"] [data-board-fleet="A"]')
        selected.locator('summary').click()
        selected.locator('[data-drag-order]').click()
        page.locator('[data-routine=move-by-date]').click()
        page.locator('dialog[open] input').fill(source)
        page.get_by_role('dialog').get_by_text('Confirmar',exact=True).click()
        confirm=page.get_by_role('dialog')
        assert target+' 11:30' in confirm.inner_text()
        confirm.get_by_text('Confirmar',exact=True).click()
        page.wait_for_selector(f'[data-board-day="{source}"] [data-board-fleet="A"]')
        with f.store.db() as db:assert routine.listing(db)[0]['stages'][0]['start']==source+'T07:30'
        browser.close()
    print('Chromium integrado: arraste de rotina, cancelamento sem escrita e confirmação persistida na data exata — OK')
finally:
    if server:server.shutdown();server.server_close()
    if worker:worker.join()
    f.doCleanups()
