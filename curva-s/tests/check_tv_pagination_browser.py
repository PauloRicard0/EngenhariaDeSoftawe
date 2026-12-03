"""Chromium: long queue and occupancy remain reachable via external TV frames."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
    for w,h in [(1285,632),(1366,768),(1920,1080),(768,600)]:
        page=b.new_page(viewport={'width':w,'height':h})
        station=lambda i: f'<li class="box-queue-row queue-station"><header><strong>BOX {i}</strong><b>7 em fila</b></header><ul class="queue-tickets">'+''.join(f'<li class="queue-ticket"><span>{j}º</span><span></span><div class="ticket-name"><strong>200{j}</strong><small>Reboque</small></div><span>25%</span><b>2 d</b></li>' for j in range(7))+'</ul></li>'
        cards=''.join(f'<article class="stage-card"><header><small>BOX {i//5}</small><h4>Frota {i} · Reboque</h4></header><small>Mecânica · 20%</small><span>20%</span></article>' for i in range(28))
        page.set_content('<div id="shell" class="tv-mode tv-compact-header"><div class="workspace"><header class="top"><div class="top-left"><span class="tv-company">PCM</span><span class="crumb">Curva S</span></div><div class="tv-controls"><div class="tv-center"><span class="tv-position">Fila por box</span><span class="tv-timer">Avança 0:12</span></div><span class="tv-updated">Dados 20:54 · 0:10</span><button data-action="tv-pause"><span>Pausar</span></button><button>←</button><button>→</button><button data-action="tv-exit"><span>Sair do modo TV</span></button></div></header><main><div class="tv-deck"><section class="tv-slide tv-scroll-slide" data-title="Fila"><div class="curve-tv"><section class="panel"><div class="panel-head"><h2>Fila por box</h2></div><dl class="tv-queue-kpis"><div>7</div><div>1 d 15 h</div><div>3 d 8 h</div></dl><div class="wait-legend">Legenda</div><ul class="box-queue compact-queue-grid tv-queue-grid">'+''.join(station(i) for i in range(8))+'</ul></section></div></section><section class="tv-slide tv-scroll-slide" data-title="Ocupação"><div class="curve-tv"><section class="panel"><h2>Ocupação</h2><div class="stage-grid tv-occupancy-grid">'+cards+'</div></section></div></section></div></main></div></div>')
        for f in ['style.css','plant.css','operation.css','completed.css','numeric-standard.css','refinement.css','executive.css','office-digital.css','performance.css','responsive.css','routine.css']:page.add_style_tag(content=(root/'static'/f).read_text())
        page.add_script_tag(content=(root/'static'/'tv-layout.js').read_text().replace('export ','')+'\nwindow.framesTest=[];mountTvLayout(document.querySelector(".tv-deck"),f=>window.framesTest=f);')
        page.wait_for_timeout(150)
        result=page.evaluate('''()=>{let d=document.querySelector('.tv-deck'),g=document.querySelector('.tv-queue-grid'),c=g.firstElementChild,o=document.querySelector('.tv-occupancy-grid'),t=document.querySelector('.top');return {frames:window.framesTest.length,spacers:d.querySelectorAll('.tv-card-spacer').length,queueVisible:c.getBoundingClientRect().top<d.getBoundingClientRect().bottom&&g.clientHeight>30,queueScroll:g.scrollHeight>g.clientHeight,occScroll:o.scrollHeight>o.clientHeight,cards:o.querySelectorAll('.stage-card').length,lastVisible:o.lastElementChild.getBoundingClientRect().bottom<=o.closest('.tv-slide').getBoundingClientRect().bottom+2,occFrames:window.framesTest.filter(f=>f.title==='Ocupação').length,overflow:t.scrollWidth-t.clientWidth,deck:d.clientHeight}}''')
        print(w,h,result,flush=True)
        assert result['frames']>=2 and result['queueVisible'] and not result['queueScroll'] and not result['occScroll'] and result['cards']==28 and result['lastVisible'] and result['occFrames']>=1 and result['overflow']<=2,result
        page.close()
    page=b.new_page(viewport={'width':897,'height':624})
    page.set_content('''<div class="tv-deck" style="position:relative;height:560px;overflow:auto;overflow-anchor:none">
      <section class="tv-slide" data-tv-section="rel_groups" data-tv-page="groups-now" data-title="Disponibilidade por grupo">Atual</section>
      <section class="tv-slide" data-tv-section="rel_groups" data-tv-page="groups-month" data-title="Disponibilidade mensal por grupo">Mensal</section>
      <section class="tv-slide" data-tv-section="schedule" data-tv-page="schedule" data-title="Quadro semanal">Segunda</section>
      <section class="tv-slide" data-tv-section="schedule" data-tv-page="schedule" data-title="Quadro semanal">Terça</section>
    </div>''')
    page.add_script_tag(content=(root/'static'/'tv-layout.js').read_text().replace('export ','')+'''
    window.framesTest=[];
    const deck=document.querySelector('.tv-deck');
    mountTvLayout(deck,frames=>window.framesTest=frames,{section:'rel_groups',part:Infinity});
    window.visiblePage=()=>frameAt(window.framesTest,deck.scrollTop).page;
    ''')
    page.wait_for_function('window.framesTest.length===4')
    assert page.evaluate('window.visiblePage()')=='groups-month'
    assert page.evaluate('window.framesTest.map(({page,part,count})=>[page,part,count])')==[
        ['groups-now',0,1],['groups-month',0,1],['schedule',0,2],['schedule',1,2],
    ]
    page.evaluate("document.querySelector('.tv-deck').style.height='490px'")
    page.wait_for_function('window.framesTest[1].top===490')
    assert page.evaluate('window.visiblePage()')=='groups-month'
    b.close()
