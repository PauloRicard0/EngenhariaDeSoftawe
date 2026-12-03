"""Regression: no header-only frames, no missing/duplicated tickets after pagination/resize."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
CSS=['style.css','plant.css','operation.css','completed.css','numeric-standard.css','refinement.css','executive.css','office-digital.css','performance.css','responsive.css']
def ticket(i,stay):
    if not stay:
        return f'<li class="queue-ticket" data-fleet="{i}"><span>{i}º</span><span class="ticket-fleet-art"></span><div class="ticket-name"><strong>{i}</strong><small>Reboque Truck Galego GR</small><small>Fora do expediente da oficina</small></div><span class="ticket-progress">29,6%<small>2/11 ativ.</small></span><b class="ticket-time">3 d 13 h</b></li>'
    return f'''<li class="queue-ticket stay-ticket stay-watch" data-fleet="{i}"><div class="stay-ticket-head"><span class="ticket-fleet-art"></span><div class="ticket-name"><strong>{i}</strong><small>Reboque Rodolinea</small></div><div class="stay-ticket-person"><small>Técnico(s)</small><b>Fabio</b></div><div class="stay-ticket-progress"><span class="ticket-physical">29,6%</span><small>2/11 ativ.</small></div></div><div class="stay-ticket-status"><span class="stay-status">Atenção ao tempo</span></div><div class="stay-meter"><small>Dias prev.</small><span class="stay-track"><i class="stay-plan" style="width:100%"></i></span><b>1,94 d</b></div><div class="stay-meter"><small>Dias atuais</small><span class="stay-track"><i class="stay-watch-bar" style="width:100%"></i></span><b>1,94 d</b></div><div class="stay-gap">Desvio de permanência: 0 d úteis</div><footer><small>Entrada: 25/11/2026, 08:00</small><small>Saída na baseline: 16/03/2027, 10:30</small></footer></li>'''
def section(title,counts,stay):
    cards=[]; ids=[]
    for b,n in enumerate(counts):
        row=[1991+b*100+j for j in range(n)]; ids+=row
        cards.append(f'<li class="box-queue-row queue-station {"stay-station" if stay else "tv-queue-box"}" data-box="{b}"><header><strong>{["Reboques","Transbordo","Ar-condicionado"][b%3]}</strong><b>{n} {"ocupadas" if stay else "em fila"}</b></header><div class="station-mini-metrics"><span>Média <b>1,94 d úteis</b></span><span>Em fila <b>6</b></span></div><ul class="queue-tickets {"stay-cards" if stay else ""}">'+(''.join(ticket(i,stay) for i in row) or '<li class="queue-empty">Sem frota em fila</li>')+'</ul></li>')
    summary='<div class="stay-summary"><span><b>2</b> em box</span><span><b>2</b> com tempo medido</span><span><b>3</b> aguardando confirmação de posição</span></div>' if stay else '<dl class="tv-queue-kpis"><div><dt>Equipamentos em fila</dt><dd>7</dd></div><div><dt>Espera média atual</dt><dd>1 d 19 h</dd></div><div><dt>Maior espera atual</dt><dd>3 d 13 h</dd></div></dl><div class="wait-legend">Recente · Atenção · Prolongada</div>'
    return f'<section class="tv-slide tv-scroll-slide" data-title="{title}"><div class="{"office-board stack" if stay else "curve-tv"}"><section class="panel"><div class="panel-head"><h2>{title}</h2></div>{summary}<ul class="box-queue compact-queue-grid {"permanence-grid" if stay else "tv-queue-grid"}">{"".join(cards)}</ul></section></div></section>',ids
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
    cases=0
    for counts_q,counts_s in [([6,1,0],[2]),([15,1,0,7,0,12],[6,5,4]),([1],[15])]:
        for theme in ['light','dark']:
            page=browser.new_page(viewport={'width':1305,'height':632})
            q,qi=section('Fila por box',counts_q,False);s,si=section('Permanência nos boxes',counts_s,True)
            page.set_content(f'<html data-theme="{theme}"><div id="shell" class="tv-mode tv-compact-header"><div class="workspace"><header class="top"><span>PCM Maity</span></header><main><div class="tv-deck">{q}{s}</div></main></div></div></html>')
            for file in CSS:page.add_style_tag(content=(ROOT/'static'/file).read_text())
            page.add_script_tag(content=(ROOT/'static'/'tv-layout.js').read_text().replace('export ','')+'\nwindow.framesTest=[];mountTvLayout(document.querySelector(".tv-deck"),f=>window.framesTest=f);')
            for w,h in [(1305,632),(1366,768),(1920,1080),(768,600)]:
                page.set_viewport_size({'width':w,'height':h});page.wait_for_timeout(180)
                result=page.evaluate('''()=>{const d=document.querySelector('.tv-deck'),h=d.clientHeight;return [...d.querySelectorAll('.tv-slide')].map(s=>{const pages=[...s.querySelectorAll(':scope>.tv-queue-frame')];return {title:s.dataset.title,ids:[...s.querySelectorAll('[data-fleet]')].map(x=>+x.dataset.fleet),pages:pages.length,frames:window.framesTest.filter(f=>f.title===s.dataset.title).length,empty:pages.filter(p=>!p.querySelector('.queue-tickets>li')).length,cuts:pages.flatMap(p=>[...p.querySelectorAll('.queue-tickets>li')].filter(t=>t.getBoundingClientRect().bottom>p.getBoundingClientRect().top+h-1).map(t=>t.dataset.fleet||'empty')),spacers:s.querySelectorAll('.tv-card-spacer').length,firstVisible:pages[0].querySelector('.queue-tickets>li').getBoundingClientRect().top-pages[0].getBoundingClientRect().top<h}})}''')
                for r,expected in zip(result,[qi,si]):
                    assert r['ids']==expected and r['empty']==0 and not r['cuts'] and r['spacers']==0 and r['pages']==r['frames'] and r['firstVisible'],(w,h,theme,counts_q,counts_s,r)
                cases+=1
                if counts_q==[6,1,0] and theme=='light' and w==1305:
                    page.screenshot(path='/mnt/data/PCM-V10.5.5-Fila-TV.png')
                    page.evaluate('''()=>{const d=document.querySelector('.tv-deck');d.scrollTop=window.framesTest.find(f=>f.title==='Permanência nos boxes').top}''');page.wait_for_timeout(100)
                    page.screenshot(path='/mnt/data/PCM-V10.5.5-Permanencia-TV.png')
            page.close()
    browser.close()
    print(f'{cases} cenários de fila/permanência sem quadros vazios, cortes ou duplicidades, incluindo redimensionamento.')
