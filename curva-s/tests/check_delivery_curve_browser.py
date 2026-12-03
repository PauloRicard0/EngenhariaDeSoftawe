from playwright.sync_api import sync_playwright
from pathlib import Path
import os, re
root=Path(__file__).resolve().parents[1]/'static'
css='\n'.join((root/f).read_text() for f in ['style.css','operation.css','numeric-standard.css','executive.css'])
source='\n'.join(re.sub(r'^import .*?;\s*$', '', (root/f).read_text(), flags=re.M).replace('export ','') for f in ['util.js','completed.js','executive.js','physical-chart.js'])
js=source+'''
const today='2026-11-25';
const entries=Array.from({length:120},(_,i)=>({group:['Reboques','Colhedoras','Irrigação','Tratores','Caminhões','Diversos'][i%6],planned:add('2026-11-01',Math.floor(i*1.5)),actual:i<12?add('2026-11-01',i*2):''}));
const report=deliverySeries(entries,today);
const host=document.querySelector('#executive-delivery-chart');
mountPhysicalChart(host,report,{today,count:true,completePlan:true,television:document.body.dataset.tv==='1',chartHeight:document.body.dataset.tv==='1'?Math.max(200,window.innerHeight-245):undefined,groupDetails:d=>deliveryGroupsAt(entries,d,today),onDate:d=>document.querySelector('#selected').textContent=d});
'''
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
 for w,h,tv in [(1920,1080,0),(1366,768,0),(1024,768,0),(1366,768,1),(390,844,0)]:
  page=b.new_page(viewport={'width':w,'height':h}); errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.set_content(f'<html><head><style>{css}\nbody{{margin:0;padding:16px}} #shell{{display:block;min-height:0}} .exec-delivery-panel{{width:auto}}</style></head><body data-tv="{tv}"><main id="shell" class="{"tv-mode" if tv else ""}"><section class="panel curve-hero exec-delivery-panel"><h2>Evolução acumulada das entregas</h2><div id="executive-delivery-chart"></div><p>Quantidade de frotas completas</p><div id="selected"></div></section></main><script>{js}</script></body></html>')
  svg=page.locator('#executive-delivery-chart svg'); svg.wait_for(); assert not errors,errors
  assert page.locator('.plot-legend b').all_text_contents()==['17','12']
  assert page.locator('.plot-deviation strong').inner_text()=='-5'
  svg.focus(); assert 'Grupos com entregas pendentes' in page.locator('.physical-tip').inner_text()
  assert 'Reboques' in page.locator('.physical-tip').inner_text() or 'Colhedoras' in page.locator('.physical-tip').inner_text()
  page.keyboard.press('End'); assert 'Data futura' in page.locator('.physical-tip').inner_text(); assert page.locator('.plot-focus-marker.plot-real').evaluate('(el)=>el.style.display')=='none'
  page.keyboard.press('Home'); assert 'Nenhuma entrega' in page.locator('.physical-tip').inner_text()
  page.keyboard.press('Escape'); assert not page.locator('.physical-tip').is_visible()
  assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(w,h,tv)
  if w==1366 and tv==0:
   svg.blur() if hasattr(svg,'blur') else svg.evaluate('(el)=>el.blur()'); point=page.locator('.plot-today').evaluate('(el)=>{const p=new DOMPoint(+el.getAttribute("x1"),+el.getAttribute("y1")+70).matrixTransform(el.getScreenCTM());return {x:p.x,y:p.y}}');page.mouse.move(point['x'],point['y']);assert 'Grupos com entregas pendentes' in page.locator('.physical-tip').inner_text();assert page.locator('.plot-difference').bounding_box()['height']<40
  print(f'{w}x{h} TV={tv}: quantidades, tooltip por grupo, futuro, teclado e largura OK')
  page.close()
 b.close()
