"""Optional Chromium smoke audit against the fictional QA server (requires playwright)."""
import sys,json
from playwright.sync_api import sync_playwright
url=sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1:21718'
chrome=sys.argv[2] if len(sys.argv)>2 else '/usr/bin/chromium'
results=[]; errors=[]
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=chrome,args=['--no-sandbox','--disable-dev-shm-usage','--enable-unsafe-swiftshader'])
    page=browser.new_page(viewport={'width':1920,'height':1080}); page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(url+'/#curve'); page.locator('#login-user').fill('admin'); page.locator('#login-password').fill('admin-pass-2026'); page.locator('.login-submit').click(); page.wait_for_selector('#shell',timeout=15000)
    for route in ['curve','actions','office','gantt','week','resources','planning','summary','plano-aprovado','completed','costs','settings','history','layout','plant','finance']:
        try:
            page.evaluate('(r)=>location.hash=r',route); page.wait_for_timeout(180)
            page.wait_for_selector('#content',timeout=5000)
            failure=page.locator('.page-error').count(); results.append({'route':route,'actual':page.evaluate('location.hash'),'page_error':bool(failure)})
        except Exception as e: results.append({'route':route,'error':str(e)[:200]})
    page.evaluate('location.hash="office"'); page.wait_for_timeout(300); page.locator('[data-action=tv-start]').click(); page.wait_for_selector('.tv-deck'); page.locator('[data-action=tv-pause]').click();
    for width,height in [(1920,1080),(1366,768)]:
        page.set_viewport_size({'width':width,'height':height}); page.wait_for_timeout(350)
        for i in range(14):
            try:
                state=page.evaluate('''()=>{const deck=document.querySelector('.tv-deck');const bounds=deck.getBoundingClientRect();return {title:document.querySelector('#tv-position')?.textContent,route:location.hash,overflow:deck.scrollWidth-deck.clientWidth,deckHeight:deck.clientHeight,cutCards:[...deck.querySelectorAll('.queue-station')].filter(n=>{let r=n.getBoundingClientRect();return r.top<bounds.bottom-8&&r.bottom>bounds.top+8&&(r.top<bounds.top-3||r.bottom>bounds.bottom+3)}).length}}'''); results.append({'tv':f'{width}x{height}',**state}); page.locator('[data-action=tv-next]').click(); page.wait_for_timeout(160)
            except Exception as e: results.append({'tv':f'{width}x{height}','error':str(e)[:200]}); break
    browser.close()
print(json.dumps({'results':results,'page_errors':errors},ensure_ascii=False,indent=2))
