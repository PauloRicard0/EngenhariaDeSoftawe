"""Isolated Chromium geometry: no navigation or operational data required."""
import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parent.parent
chrome=sys.argv[1] if len(sys.argv)>1 else '/usr/bin/chromium'
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=chrome,args=['--no-sandbox','--disable-dev-shm-usage'])
    for width,height in [(1920,1080),(1366,768),(1024,768)]:
        page=b.new_page(viewport={'width':width,'height':height})
        deck_height=height-178
        cards=''.join(f'<li class="box-queue-row queue-station" style="height:{140+i%3*18}px"><header><strong>Caldeiraria {i+1}</strong><b>2 em fila</b></header><ul class="queue-tickets"><li class="queue-ticket"><span>1º</span><img class="ticket-fleet-art" alt=""><div class="ticket-name"><b>2049</b><small>Reboque de manutenção com descrição longa</small></div><span>24,0%</span><span>2 d 5 h</span></li></ul></li>' for i in range(17))
        page.set_content(f'<div id="shell" class="tv-mode"><div class="tv-deck" style="height:{deck_height}px;flex:none"><section class="tv-slide" data-title="Fila"><ul class="box-queue compact-queue-grid" style="display:grid">{cards}</ul></section></div></div>')
        for file in ['style.css','plant.css','operation.css','completed.css','numeric-standard.css','refinement.css']:
            page.add_style_tag(content=(root/'static'/file).read_text())
        page.add_script_tag(content=(root/'static'/'tv-layout.js').read_text().replace('export ','')+'\nwindow.testFrames=[];mountTvLayout(document.querySelector(".tv-deck"),f=>window.testFrames=f);')
        page.wait_for_timeout(100)
        result=page.evaluate('''()=>{const d=document.querySelector('.tv-deck');const dr=d.getBoundingClientRect(); const cuts=[...d.querySelectorAll('.queue-station')].filter(c=>{let r=c.getBoundingClientRect();let a=r.top-dr.top+d.scrollTop,b=r.bottom-dr.top+d.scrollTop;return window.testFrames.slice(1).some(f=>a<f.top-2&&b>f.top+2)}).length;return {width:innerWidth,height:innerHeight,pages:window.testFrames.length,overflow:d.scrollWidth-d.clientWidth,cuts,cards:d.querySelectorAll('.queue-station').length}}''')
        print(json.dumps(result)); assert result['cards']==17 and result['pages']>1 and result['overflow']<=2 and result['cuts']==0, result
        page.close()
    b.close()
