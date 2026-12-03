"""Regression: use actual TV layout, including hydration, paging and resizing."""
from playwright.sync_api import sync_playwright
from pathlib import Path
import os, re
root=Path(__file__).resolve().parents[1]/'static'
css='\n'.join((root/f).read_text() for f in ['style.css','plant.css','operation.css','completed.css','numeric-standard.css','refinement.css','executive.css','office-digital.css'])
source='\n'.join(re.sub(r'^import .*?;\s*$', '', (root/f).read_text(), flags=re.M).replace('export ','') for f in ['util.js','completed.js','executive.js','physical-chart.js','tv-layout.js'])
js=source+'''
const today='2026-11-25', data={today}, tvMode=true;
const entries=Array.from({length:120},(_,i)=>({group:['Reboques','Colhedoras','Irrigação','Tratores','Caminhões','Diversos'][i%6],planned:add('2026-11-01',Math.floor(i*1.5)),actual:i<12?add('2026-11-01',i*2):''}));
const executiveData=()=>({entries,total:120,plannedCoverage:120});
let resizePhysicalChart, testFrames=[];
const deck=document.querySelector('.tv-deck');
window.jump=(name)=>deck.scrollTo({top:testFrames.find(x=>x.title===name).top,behavior:'instant'});
window.deckStatus=()=>{const slide=document.querySelector('.tv-delivery-slide'), r=slide.getBoundingClientRect(), d=deck.getBoundingClientRect(), svg=slide.querySelector('svg.chart'), note=slide.querySelector('.delivery-note');return {testFrames,scroll:deck.scrollTop,offset:slide.offsetTop,prop:deck.style.getPropertyValue("--tv-frame-height"),count:testFrames.filter(f=>f.title===slide.dataset.title).length,slide:r.height,deck:d.height,top:r.top-d.top,bottom:r.bottom-d.bottom,svg:svg.getBoundingClientRect().height,note:note?note.getBoundingClientRect().bottom-d.bottom:0,active:frameAt(testFrames,deck.scrollTop)?.title,viewBox:svg.viewBox.baseVal.height,overflow:deck.scrollWidth-deck.clientWidth}};
mountTvLayout(deck,f=>{testFrames=f;resizePhysicalChart?.();});
'''
# Execute the actual mounting function from app.js, not a substitute sizing implementation.
app=(root/'app.js').read_text(); js+=app[app.index('function mountExecutiveDelivery('):app.index('function executiveList(')]+'\nmountExecutiveDelivery(deck);'
html='''<div id="shell" class="tv-mode"><div class="workspace"><header class="top" style="height:44px;min-height:44px">Resumo Geral</header><main><div id="content" class="tv-deck"><section class="tv-slide" data-title="Anterior"><div class="panel">Resumo</div></section><section class="tv-slide tv-delivery-slide" data-title="Evolução das entregas"><div class="executive-dashboard"><section class="panel exec-panel curve-hero exec-delivery-panel"><div class="curve-heading"><h2>Evolução acumulada das entregas</h2><small>Data de corte · 25/11/2026</small></div><div id="executive-delivery-chart"><p>Carregando gráfico...</p></div></section></div></section><section class="tv-slide" data-title="Seguinte"><div class="panel">Conclusão por grupo</div></section></div></main></div></div>'''
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
 page=b.new_page(viewport={'width':1366,'height':631},reduced_motion='reduce'); errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.set_content(f'<html><head><style>{css}</style></head><body>{html}<script>{js}</script></body></html>')
 for w,h in [(1366,631),(1366,768),(1024,600),(1920,1080),(1280,720),(1366,631)]:
  page.set_viewport_size({'width':w,'height':h});page.wait_for_timeout(900);page.evaluate("jump('Evolução das entregas')");page.wait_for_timeout(120)
  state=page.evaluate('deckStatus()');assert state['count']==1,state;assert abs(state['top'])<=2 and abs(state['bottom'])<=2,state
  assert state['svg']>=160 and state['note']<=0 and state['overflow']<=1,state
  assert abs(state['viewBox']-state['svg'])<=2,state
  assert page.locator('.plot-legend b').all_text_contents()==['17','12']; assert not errors,errors
  page.locator('svg.chart').focus();assert 'Grupos com entregas pendentes' in page.locator('.physical-tip').inner_text();page.keyboard.press('Escape')
  page.evaluate("jump('Seguinte')");page.wait_for_timeout(60);assert page.evaluate('deckStatus().active')=='Seguinte'
  print(f'{w}x{h}: página única, gráfico {state["svg"]:.0f}px, legenda, eixo e navegação OK (sem nota redundante)')
 b.close()
