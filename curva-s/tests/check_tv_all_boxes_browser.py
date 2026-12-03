"""Exercise real queue HTML and production pagination across viewports, only boxes with real queue in TV."""
import json,subprocess,os
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
cases=json.loads(subprocess.check_output(['node',str(ROOT/'tests/check_tv_all_boxes.mjs'),'--json'],text=True))
css=['style.css','plant.css','operation.css','completed.css','numeric-standard.css','refinement.css','executive.css','office-digital.css','performance.css','responsive.css','routine.css','interface.css']
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
    total=0
    for case in cases:
        for theme in ['light','dark']:
            page=browser.new_page(viewport={'width':1366,'height':768})
            page.set_content(f'<html data-theme="{theme}"><div id="shell" class="tv-mode tv-compact-header"><div class="workspace"><header class="top">PCM Maity</header><main><div class="tv-deck"><section class="tv-slide tv-scroll-slide" data-title="Fila por box"><div class="curve-tv">{case["html"]}</div></section></div></main></div></div></html>')
            for file in css:page.add_style_tag(content=(ROOT/'static'/file).read_text())
            page.add_script_tag(content=(ROOT/'static'/'tv-layout.js').read_text().replace('export ','')+'\nwindow.framesTest=[];mountTvLayout(document.querySelector(".tv-deck"),f=>window.framesTest=f);')
            for w,h in [(1305,632),(1366,768),(1920,1080),(768,600)]:
                page.set_viewport_size({'width':w,'height':h});page.wait_for_timeout(180)
                result=page.evaluate('''()=>{const d=document.querySelector('.tv-deck'),h=d.clientHeight,ps=[...d.querySelectorAll('.tv-queue-frame')],st=[...d.querySelectorAll('.queue-station')];return {boxes:[...new Set(st.map(x=>x.dataset.box))],quiet:st.filter(x=>x.querySelector('.queue-empty')).map(x=>x.dataset.box),fleets:[...d.querySelectorAll('.queue-ticket[data-fleet]')].map(x=>x.dataset.fleet),max:Math.max(0,...st.map(x=>x.querySelectorAll('.queue-ticket').length)),empty:ps.filter(p=>!p.querySelector('.queue-tickets>li')).length,cuts:ps.flatMap(p=>[...p.querySelectorAll('.queue-tickets>li')].filter(t=>t.getBoundingClientRect().bottom>p.getBoundingClientRect().top+h-1).map(t=>t.dataset.fleet||'empty')),pages:ps.length,frames:window.framesTest.length,first:ps[0]?.querySelector('.queue-station')?.dataset.box??null,clutter:!!d.querySelector('.tv-queue-coverage,.station-occupancy,.station-mini-metrics,.tv-queue-kpis'),message:!!d.querySelector('.empty')}}''')
                assert result['boxes']==case['boxes'] and result['quiet']==case['quiet'] and result['fleets']==case['fleets'] and result['max']<=3 and not result['empty'] and not result['cuts'] and result['frames']==(result['pages'] if case['boxes'] else 1) and result['first']==(case['boxes'][0] if case['boxes'] else None) and not result['clutter'] and result['message']==(not case['boxes']),(w,h,theme,result,case['boxes'])
                total+=1
            page.close()
    browser.close()
print(f'{total} cenários Chromium: somente boxes com fila real; fichas visíveis, sem cortes ou duplicação.')
