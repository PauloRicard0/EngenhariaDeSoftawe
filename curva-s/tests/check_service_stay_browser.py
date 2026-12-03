"""Real permanence renderer (controlled data), actual CSS and pagination."""
from pathlib import Path
import os
import subprocess
import tempfile
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
CSS=['style.css','plant.css','operation.css','completed.css','numeric-standard.css','refinement.css','executive.css','office-digital.css','performance.css','responsive.css','routine.css']
with tempfile.TemporaryDirectory() as temp:
    html=Path(temp)/'stay.html'
    subprocess.run(['node',str(ROOT/'tests/check_service_stay.mjs'),str(html)],check=True)
    body=html.read_text()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
        cases=0
        for theme in ['light','dark']:
            for limit in [1,6]:
                page=browser.new_page(viewport={'width':1305,'height':632})
                page.set_content(f'<html data-theme="{theme}"><div id="shell" class="tv-mode tv-compact-header"><div class="workspace"><header class="top"><span>PCM Maity</span></header><main><div class="tv-deck"><section class="tv-slide tv-scroll-slide" data-title="Permanência nos boxes"><div class="office-board stack">{body.replace(chr(34)+"6"+chr(34),chr(34)+str(limit)+chr(34))}</div></section></div></main></div></div></html>')
                for f in CSS:page.add_style_tag(content=(ROOT/'static'/f).read_text())
                page.add_script_tag(content=(ROOT/'static/tv-layout.js').read_text().replace('export ','')+'\nwindow.framesTest=[];mountTvLayout(document.querySelector(".tv-deck"),f=>window.framesTest=f);')
                for w,h in [(1305,632),(1366,768),(1920,1080),(768,600)]:
                    page.set_viewport_size({'width':w,'height':h});page.wait_for_timeout(220)
                    result=page.evaluate('''()=>{const deck=document.querySelector('.tv-deck'),pages=[...deck.querySelectorAll('.tv-queue-frame')];return {ids:pages.flatMap(p=>[...p.querySelectorAll('[data-stay-kind]')].map(t=>[t.closest('[data-box]').dataset.box,t.dataset.fleet,t.dataset.stayKind].join('|'))).sort(),empty:pages.filter(p=>!p.querySelector('[data-stay-kind]')).length,cut:pages.flatMap(p=>[...p.querySelectorAll('[data-stay-kind]')].filter(t=>t.getBoundingClientRect().bottom>p.getBoundingClientRect().top+deck.clientHeight-1||t.scrollWidth>t.clientWidth+1).map(t=>t.dataset.fleet)),max:Math.max(...pages.flatMap(p=>[...p.querySelectorAll('.queue-station')].map(s=>s.querySelectorAll('[data-stay-kind]').length))),pages:pages.length}}''')
                    assert result['ids']==sorted(['Principal|1|physical','Caldeiraria|2|physical','Caldeiraria|4|service','Elétrica|1|service','Pintura|3|service']) and not result['empty'] and not result['cut'] and result['max']<=limit,(theme,limit,w,h,result)
                    cases+=1
                page.close()
        browser.close()
        print(f'{cases} cenários reais do renderizador de permanência e serviços aprovados, sem perda ou corte.')
