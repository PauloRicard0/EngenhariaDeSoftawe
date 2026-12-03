"""Real IndexedDB: migration, reload, isolated accounts, concurrent transaction writers."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
    context=browser.new_context()
    def route(r):
        path=r.request.url.split('?',1)[0].rsplit('/',1)[-1]
        if path.endswith('.js') and (ROOT/'static'/path).is_file():
            r.fulfill(content_type='application/javascript',body=(ROOT/'static'/path).read_text())
        else:r.fulfill(content_type='text/html',body='<html><body>Offline queue QA</body></html>')
    context.route('https://pcm-qa.test/**',route)
    a=context.new_page();a.goto('https://pcm-qa.test/');a.evaluate('''()=>localStorage.setItem('pcm.outbox',JSON.stringify([{id:'old',user:'a',database:'d',path:'actual',body:{id:'A',version:1}}]))''')
    init='''async()=>{const {openOutboxDatabase}=await import('/outbox-db.js');window.box=await openOutboxDatabase({storage:localStorage});return box.healthy()}'''
    assert a.evaluate(init)
    assert a.evaluate("box.list('a','d').length") == 1
    b=context.new_page();b.goto('https://pcm-qa.test/');assert b.evaluate(init)
    # Each tab starts its own readwrite transaction; both writes must survive.
    a.evaluate("()=>{window.write=box.add({id:'a2',user:'a',database:'d',path:'actual',body:{id:'A',version:1}})}")
    assert b.evaluate("()=>box.add({id:'b2',user:'b',database:'d',path:'actual',body:{id:'B',version:1}})")
    assert a.evaluate('()=>window.write')
    assert a.evaluate('()=>box.refresh()')
    assert a.evaluate("box.list('a','d').length") == 2
    assert a.evaluate("box.list('b','d').length") == 1
    assert a.evaluate("()=>box.reject(box.list('a','d')[0],'conflito')")
    a.reload();assert a.evaluate(init)
    assert a.evaluate("box.list('a','d').length") == 1
    assert a.evaluate("box.rejected('a','d').length") == 1
    assert a.evaluate("()=>box.acknowledge(box.list('a','d')[0])")
    assert a.evaluate("box.list('a','d').length") == 0
    assert a.evaluate("box.list('b','d').length") == 1
    assert a.evaluate("JSON.parse(localStorage.getItem('pcm.outbox'))[0].id") == 'old'
    browser.close()
print('IndexedDB real: migração, duas abas, recarga, escopo e transições — OK')
