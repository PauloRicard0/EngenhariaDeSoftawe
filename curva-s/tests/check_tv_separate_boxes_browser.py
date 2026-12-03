"""Real card renderers and production TV layout; no HTTP server required."""
import json,subprocess,os
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
def rendered(name):return json.loads(subprocess.check_output(['node',str(ROOT/'tests'/name),'--json'],text=True))
queue=rendered('check_tv_all_boxes.mjs')[2];stay=rendered('check_box_permanence.mjs')
source=(ROOT/'static/app.js').read_text();assert "queue:()=>tvBoxScreen('queue')" in source and "permanence:()=>tvBoxScreen('permanence',model)" in source
assert "list.filter(id=>id!=='permanence')" not in source
css=['style.css','plant.css','operation.css','completed.css','numeric-standard.css','refinement.css','executive.css','office-digital.css','performance.css','responsive.css','routine.css','interface.css']
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
    count=0
    for theme in ('light','dark'):
        page=browser.new_page(viewport={'width':1366,'height':768})
        slides=''.join(f'<section class="tv-slide tv-box-single" data-title="{title}"><div class="curve-tv"><div class="tv-box-screen"><div class="tv-box-column" data-tv-box-column="{kind}">{html}</div></div></div></section>' for title,kind,html in [('Fila por box','queue',queue['html']),('Permanência por box','permanence',stay['html'])])
        page.set_content(f'<html data-theme="{theme}"><div id="shell" class="tv-mode tv-compact-header"><div class="workspace"><header class="top">PCM Maity</header><main><div class="tv-deck">{slides}</div></main></div></div></html>')
        for file in css:page.add_style_tag(content=(ROOT/'static'/file).read_text())
        page.add_script_tag(content=(ROOT/'static/tv-layout.js').read_text().replace('export ','')+'\nwindow.framesTest=[];mountTvLayout(document.querySelector(".tv-deck"),f=>window.framesTest=f);')
        for w,h in ((1366,768),(1920,1080),(768,600),(640,480)):
            page.set_viewport_size({'width':w,'height':h});page.wait_for_timeout(250)
            result=page.evaluate('''()=>{const cols=[...document.querySelectorAll('.tv-box-column')];return {frames:window.framesTest.length,generated:document.querySelectorAll('.tv-queue-frame').length,columns:cols.map(c=>{const b=c.getBoundingClientRect(),all=[...c.querySelectorAll('.queue-ticket[data-fleet]')];c.scrollTop=c.scrollHeight;return {w:b.width,h:b.height,all:all.map(x=>x.dataset.fleet),scroll:c.scrollHeight-c.clientHeight,top:c.scrollTop,last:all.at(-1)?.getBoundingClientRect().bottom<=b.bottom+2}})}}''')
            assert result['frames']==2 and result['generated']==0,(w,h,theme,result)
            assert result['columns'][0]['all']==queue['fleets'] and sorted(result['columns'][1]['all'])==sorted(stay['fleets']),(w,h,theme,result)
            assert all(c['h']>40 and c['w']>100 and c['last'] and c['w']>w*.75 for c in result['columns']),(w,h,theme,result)
            count+=1
        page.close()
    browser.close()
print(f'{count} cenários Chromium: fila e permanência em duas telas independentes, todos os cartões acessíveis sem paginação.')
