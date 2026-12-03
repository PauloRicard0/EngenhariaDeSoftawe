"""Browser fixture without local HTTP, for environments restricting localhost navigation.
Requires Python playwright and Chromium (CHROME_PATH optional). All assets from this package.
"""
from pathlib import Path
import json, os
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
static=root/'static'
layout=json.loads((root/'oficina-planta.json').read_text())
# Representative registered zones; no changes to the plant file.
zones=[z for z in layout['zones'] if z.get('kind')=='box']
if not zones: zones=[z for z in layout['zones'] if z.get('box') and z.get('fixture') not in ('pcm','blocked')]
if not zones: zones=[z for z in layout['zones'] if z.get('fixture') not in ('pcm','blocked')]
classes=['Reboque canavieiro','Trator','Colhedora de cana','Caminhão','Motobomba','Carretel','Transbordo']
boxes=[]
for i,zone in enumerate(zones[:12]):
    name=zone.get('name',zone['id']);fleet=str(1980+i)
    row=dict(box=zone['id'],fleet=fleet,equipment=classes[i%len(classes)],**{'class':classes[i%len(classes)]},technicians=[f'{i+1} - '+['CARLOS SOUZA','RICARDO LIMA','LEONARDO SILVA','WILLIAN COSTA','VILA ALMEIDA','DANIEL OLIVEIRA','ANA REIS','JOÃO PEREIRA','MARCOS LOPES','BRUNO GOMES','RAFAEL DIAS','PEDRO SANTOS'][i]],status='Em andamento',activityDone=2,activityTotal=8,positionSuggested=i==2,impediment='Material' if i in (0,1) else '',impedimentPartial=i==1)
    boxes.append(dict(id=zone['id'],name=name,positionIds=[zone['id']],state='ocupado',rows=[row],queueCount=i%3))
css='\n'.join((static/name).read_text() for name in ['style.css','plant.css','operation.css','numeric-standard.css','refinement.css','office-digital.css'])
modules={name:(static/name).read_text() for name in ['three.js','fonts.js','office-shapes.js','office.js']}
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROME_PATH','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu'],headless=True)
    for width,height,tv in [(1600,900,False),(1920,1080,True),(1366,768,True),(1024,768,True)]:
        page=browser.new_page(viewport={'width':width,'height':height});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.set_content('<html><head><style>'+css+'</style></head><body class="'+('tv-mode' if tv else '')+'"><section class="office-shell '+('tv-plant-slide' if tv else '')+'" style="--tv-frame-height:'+str(height-40)+'px"><div class="office-plant-panel"><section class="panel"><div class="digital-map-layout"><div class="digital-map-main"><div id="office-scene-box"><div class="office-scene-scroll"><div id="office-scene" class="office" style="height:'+str(height-180)+'px;flex:none"></div></div></div></div></div></section></div></section></body></html>')
        # Explicit canvas fallback, avoiding hardware/browser policy-dependent WebGL.
        page.evaluate(r'''async ({modules,layout,boxes})=>{
          const native=HTMLCanvasElement.prototype.getContext;
          HTMLCanvasElement.prototype.getContext=function(type,...args){return type==='webgl2'?null:native.call(this,type,...args)};
          const urls={};for(const name of ['three.js','fonts.js','office-shapes.js','office.js']){
            const source=modules[name].replace(/from '\/([^']+)'/g,(_,file)=>"from '"+urls[file]+"'");
            urls[name]=URL.createObjectURL(new Blob([source],{type:'text/javascript'}));
          }
          const {makeOffice}=await import(urls['office.js']);
          const selected=[];
          const map=makeOffice(document.querySelector('#office-scene'),boxes,layout,(...args)=>selected.push(args),'light',null,null);
          window.fixture={map,selected};
          map.setProgress(new Map(boxes.map((b,i)=>[b.rows[0].fleet,{realized_pct:37.5,deviation_pp:-3}])));
          for(const el of document.querySelectorAll('[data-fleet-progress]'))el.textContent='37,5%';
        }''',{'modules':modules,'layout':layout,'boxes':boxes})
        page.wait_for_timeout(350)
        def geometry():
            return page.evaluate('''()=>{const root=document.querySelector('#office-scene').getBoundingClientRect();const visible=[...document.querySelectorAll('.digital-fleet-plate,.office-tech-name')].filter(e=>getComputedStyle(e).visibility==='visible'&&e.getBoundingClientRect().width);const r=visible.map(e=>e.getBoundingClientRect());const overlaps=r.reduce((n,a,i)=>n+r.slice(i+1).filter(b=>a.left<b.right&&a.right>b.left&&a.top<b.bottom&&a.bottom>b.top).length,0);return {visible:visible.length,plates:visible.filter(e=>e.classList.contains('digital-fleet-plate')).length,names:visible.filter(e=>e.classList.contains('office-tech-name')).length,overlaps,out:r.filter(a=>a.left<root.left-1||a.right>root.right+1||a.top<root.top-1||a.bottom>root.bottom+1).length,total:document.querySelectorAll('.digital-fleet-plate').length,backend:fixture.map.stats().backend}}''')
        result=geometry();print(width,height,'TV' if tv else 'desktop',result,flush=True)
        assert result['plates']==len(boxes),result
        assert result['overlaps']==result['out']==0,result
        assert result['names']>=len(boxes)-2,result
        assert page.locator('.digital-activity-tally').first.inner_text()=='2/8'
        assert page.locator('.digital-physical-track i').first.evaluate('(e)=>e.style.width')=='37.5%'
        assert page.locator('.imp-alert').count()==2
        assert page.locator('.digital-fleet-plate.is-suggested').count()==1
        page.locator('[data-camera-preset=isometric]').click();page.wait_for_timeout(150)
        assert page.evaluate('fixture.map.getView().mode')=='isometric'
        page.locator('[data-camera-preset=top]').click();page.wait_for_timeout(150)
        assert page.evaluate('fixture.map.getView().mode')=='top'
        page.locator('[data-camera-preset=operation]').click();page.wait_for_timeout(150)
        page.locator('.digital-fleet-plate:not(.outside)').first.click();assert page.evaluate('fixture.selected.length')==1
        if os.getenv('OFFICE_CAPTURE') and width==1920:page.screenshot(path=os.environ['OFFICE_CAPTURE'])
        page.evaluate('fixture.map()');assert page.locator('#office-scene canvas').count()==0
        assert not errors,errors
        page.close()
    browser.close()
