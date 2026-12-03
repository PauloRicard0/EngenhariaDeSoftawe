"""Actual queue renderer plus pager: all waiting units across frames, with at most three per box."""
import json,subprocess,os
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
# Reuse production-rendered fixtures; add a realistic 6/1/1 case in the JS harness.
cases=json.loads(subprocess.check_output(['node',str(ROOT/'tests/check_tv_all_boxes.mjs'),'--adaptive'],text=True))
css=['style.css','plant.css','operation.css','completed.css','numeric-standard.css','refinement.css','executive.css','office-digital.css','performance.css','responsive.css','routine.css']
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
    count=0
    for theme in ['light','dark']:
        page=b.new_page(viewport={'width':1305,'height':632})
        case=cases[0]
        page.set_content(f'<html data-theme="{theme}"><div id="shell" class="tv-mode tv-compact-header"><div class="workspace"><header class="top">PCM Maity</header><main><div class="tv-deck"><section class="tv-slide tv-scroll-slide" data-title="Fila por box"><div class="curve-tv">{case["html"]}</div></section></div></main></div></div></html>')
        for file in css:page.add_style_tag(content=(ROOT/'static'/file).read_text())
        page.add_script_tag(content=(ROOT/'static'/'tv-layout.js').read_text().replace('export ','')+'\nwindow.framesTest=[];mountTvLayout(document.querySelector(".tv-deck"),f=>window.framesTest=f);')
        for w,h in [(1305,632),(1366,768),(1920,1080),(768,600),(1305,632)]:
            page.set_viewport_size({'width':w,'height':h});page.wait_for_timeout(200)
            result=page.evaluate('''()=>{const d=document.querySelector('.tv-deck'),h=d.clientHeight,ps=[...d.querySelectorAll('.tv-queue-frame')];return {height:h,frames:window.framesTest.length,pages:ps.length,boxCounts:ps.flatMap(p=>[...p.querySelectorAll('.queue-station')].map(s=>s.querySelectorAll('[data-fleet]').length)),fleets:[...d.querySelectorAll('[data-fleet]')].map(x=>x.dataset.fleet),cuts:ps.flatMap(p=>[...p.querySelectorAll('[data-fleet]')].filter(t=>t.getBoundingClientRect().bottom>p.getBoundingClientRect().top+h-1).map(t=>t.dataset.fleet)),adaptive:!!d.querySelector('.tv-queue-adaptive')}}''')
            print(w,h,theme,result,flush=True)
            assert result['fleets']==case['fleets'] and not result['cuts'] and result['pages']==result['frames'],result
            assert result['frames']>=2 and max(result['boxCounts'])<=3,result
            count+=1
            if theme=='light' and w==1305 and os.environ.get('PCM_SCREENSHOT'):page.screenshot(path=os.environ['PCM_SCREENSHOT'])
        page.close()
    b.close()
print(f'{count} cenários adaptativos, incluindo fila 6/1/1 com até três frotas por box e quadro nas resoluções testadas.')
