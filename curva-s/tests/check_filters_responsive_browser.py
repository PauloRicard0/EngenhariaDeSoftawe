"""Render real filtersForm() with representative long labels and native date controls."""
import os, re
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]/'static'
css='\n'.join((root/f).read_text() for f in re.findall(r'href="/([^" ?]+\.css)(?:\?[^" ]*)?"',(root/'index.html').read_text()))
app=(root/'app.js').read_text()
functions='\n'.join(app[app.index('function '+n+'('):].splitlines()[0] for n in ['btn','hintFor','input','select'])
functions+= '\n'+app[app.index('function filtersForm('):app.index('function kpi(')]
js=functions+'''
let hintCounter=0;const esc=x=>String(x??'');const icon=()=>'';
const scopeRows=()=>[{group:'Equipamentos de irrigação',class:'Motobomba centrífuga de alta vazão',sector:'Manutenção mecânica',fleet:'10234'}];
const unique=x=>[...new Set(x)],fleetOptions=unique;
const filters=()=>({from:'2026-11-21',to:'2027-05-19',group:'Equipamentos de irrigação',class:'Motobomba centrífuga de alta vazão'});
const extra=select('Categoria','financeCategory',['Material','Serviço'],'','Todas')+input('Descrição ou O.S.','financeSearch','','search','maxlength="120"');
document.querySelector('#finance').innerHTML=filtersForm({range:true,extra,financeLayout:true});
document.querySelector('#general').innerHTML=filtersForm({range:true});
'''
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
 for w in [320,360,390,500,680,768,980,1024,1230,1280,1351,1366,1536,1920]:
  for theme,scale in [('light','100%'),('dark','112.5%')]:
   page=b.new_page(viewport={'width':w,'height':900},locale='pt-BR');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.set_content(f'<html data-theme="{theme}" style="--font-scale:{scale}"><head><style>{css}</style></head><body><div id="shell"><div class="workspace" data-page="finance"><main><div id="finance"></div><div id="general"></div></main></div></div><script>{js}</script></body></html>')
   assert not errors,errors
   result=page.evaluate('''()=>[...document.querySelectorAll('.filters')].map(f=>{const outer=f.getBoundingClientRect(),items=[...f.querySelectorAll(':scope>label,:scope>button')],controls=items.map(e=>e.querySelector('input,select')||e);const bounds=controls.map(e=>e.getBoundingClientRect());const overlaps=[];for(let i=0;i<bounds.length;i++)for(let j=i+1;j<bounds.length;j++){const a=bounds[i],b=bounds[j];if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>1&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>1)overlaps.push([i,j]);}return {overflow:bounds.some(r=>r.left<outer.left||r.right>outer.right||r.bottom>outer.bottom),overlaps,dates:controls.filter(e=>e.type==='date').map(e=>e.getBoundingClientRect().width),rows:new Set(bounds.map(r=>Math.round(r.top))).size,columns:getComputedStyle(f).gridTemplateColumns,search:controls.find(e=>e.name==='search').getBoundingClientRect().width,scroll:document.documentElement.scrollWidth}})''')
   assert len(result)==2 and all(not r['overflow'] and not r['overlaps'] and min(r['dates'])>=160 and r['scroll']<=w+1 for r in result),(w,theme,scale,result)
   if w==1351 and theme=='light':
    assert result[0]['rows']==2 and result[0]['search']>=210,result
    if os.environ.get('PCM_FILTER_SCREENSHOT'):
     page.locator('#finance').screenshot(path=os.environ['PCM_FILTER_SCREENSHOT'])
   print(w,theme,scale,result)
   page.close()
 b.close()
