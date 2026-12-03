"""Synthetic rendering of new decision components, not a connected browser workflow."""
import os
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
static=root/'static'
css='\n'.join((static/f).read_text() for f in ['style.css','design-system.css','print.css'])
html=subprocess.check_output(['node',str(root/'tests/check_v143_quality.mjs')],env={**os.environ,'PCM_143_FIXTURE':'1'},text=True)
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    for w,h in [(390,844),(768,900),(1366,768),(1920,1080)]:
        page=b.new_page(viewport={'width':w,'height':h})
        page.set_content(f'<html><head><meta name="viewport" content="width=device-width,initial-scale=1"><style>{css}</style></head><body><main style="padding:12px;max-width:100%;box-sizing:border-box">{html}</main></body></html>')
        state=page.evaluate('''()=>({viewport:innerWidth,width:document.documentElement.scrollWidth,sections:[...document.querySelectorAll('main>section')].map(e=>Math.round(e.getBoundingClientRect().width)),matrixScroll:document.querySelector('.story-matrix-scroll').scrollWidth})''')
        print(w,h,state,flush=True)
        assert state['width']<=w+1,state
        assert len(state['sections'])==3 and max(state['sections'])<=w,state
        page.close()
    b.close()
