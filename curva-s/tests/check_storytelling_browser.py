"""Render desktop and mobile reliability and group summary using real renderer and CSS."""
import os, subprocess, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
static=root/'static'
css='\n'.join((static/f).read_text() for f in ['style.css','plant.css','operation.css','completed.css','numeric-standard.css','refinement.css','executive.css','office-digital.css','performance.css','routine.css','interface.css','access.css','components.css','responsive.css','design-system.css','reliability-stories.css'])
rel=subprocess.check_output(['node',str(root/'tests/check_storytelling.mjs')],env={**os.environ,'PCM_STORY_FIXTURE':'1'},text=True)
with tempfile.TemporaryDirectory() as tmp:
    subprocess.run(['node',str(root/'tests/check_executive_view.mjs')],env={**os.environ,'QA_HTML_DIR':tmp},check=True,capture_output=True)
    groups=(Path(tmp)/'desktop.html').read_text()
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    page=b.new_page(); errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    for w,h in [(390,844),(768,900),(1366,768),(1920,1080)]:
        page.set_viewport_size({'width':w,'height':h})
        for kind,content,selector,panel,expected in [('reliability',rel,'.rel-model-ranking .rel-col','.rel-model-ranking',10),('executive',groups,'.group-performance-card','.story-group-compare',17)]:
            page.set_content(f'<html><head><meta name="viewport" content="width=device-width,initial-scale=1"><style>{css}</style></head><body><div id="shell"><div class="workspace" data-page="{kind}"><main id="content">{content}</main></div></div></body></html>')
            page.locator(panel).evaluate('element=>{for(let p=element.parentElement;p;p=p.parentElement)if(p.tagName==="DETAILS")p.open=true}')
            if kind=='executive' and page.locator('[data-exec-analysis="deviation"]').count():
                page.locator('[data-exec-analysis="deviation"]').evaluate('element=>{element.hidden=false}')
            state=page.evaluate('''([selector,panelSelector])=>{const c=document.querySelector('#content');const panel=c.querySelector(panelSelector);return {count:c.querySelectorAll(selector).length,overflow:panel.scrollWidth-panel.clientWidth,content:panel.getBoundingClientRect().width,viewport:innerWidth}}''',[selector,panel])
            print(w,h,kind,state,flush=True)
            assert state['count']==expected and state['overflow']<=1 and 0<state['content']<=w+1,state
            assert not errors,errors
    b.close()
