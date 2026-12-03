"""Geometria das 19 páginas reais em memória, com base fictícia e respostas capturadas.
Não equivale à navegação integrada, nem testa WebGL, diálogos ou todas as subabas.
"""
import json,re,os,sys,socket,subprocess,atexit,urllib.request,http.cookiejar
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]/'static'
# Servidor efêmero de dados fictícios. Chromium só recebe HTML/CSS/JS em memória,
# sem navegação à rede; as respostas abaixo são capturadas pela biblioteca HTTP Python.
with socket.socket() as sock:
 sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
server=subprocess.Popen([sys.executable,str(root.parent/'tests/qa_replan_server.py'),str(port),'dashboard'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
atexit.register(server.terminate)
assert server.stdout.readline().strip()=='READY','Servidor fictício não iniciou'
origin=f'http://127.0.0.1:{port}'
client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def request(name,payload=None):
 body=None if payload is None else json.dumps(payload).encode()
 req=urllib.request.Request(origin+'/api/'+name,data=body,headers={'Content-Type':'application/json','Origin':origin})
 with client.open(req,timeout=10) as response:return json.load(response)
request('login',{'user':'admin','password':'admin-pass-2026'})
state=request('state')
if os.environ.get('PCM_TEST_ACTIVE_ROUTINE'):
 fleet='QA-ROTINA'; state['config']['equipment'].append({'fleet':fleet,'equipment':'Trator teste','group':'REBOQUES','class':'REBOQUES'})
 state['routine_orders']=[dict(id='qa-routine',fleet=fleet,type='Corretiva',os='QA',priority='Normal',description='Reparo teste',version=1,stages=[dict(name='Reparo',sector='Mecânica',box='PRINCIPAL 1',people=['370001'],start=state['today']+'T07:30',end=state['today']+'T11:30',actual_start=state['today']+'T07:30',status='Em andamento',pct=20,impediment='')])]
if os.environ.get('PCM_TEST_AGENDA'):
 from datetime import date as dtdate,timedelta
 day=dtdate.fromisoformat(state['today']);day=day-timedelta(days=day.weekday()); mon=str(day);tue=str(day+timedelta(days=1));wed=str(day+timedelta(days=2))
 fleet='QA-AGENDA';routine_fleet='QA-ROTINA'; state['config']['equipment'].extend([{'fleet':fleet,'equipment':'Reboque demonstração','group':'REBOQUES','class':'REBOQUES'},{'fleet':routine_fleet,'equipment':'Trator demonstração','group':'REBOQUES','class':'REBOQUES'}]);r=state['config']['resources'];box=r['boxes'][0]['id'];person=r['people'][0]['id'];
 def stage(d):return dict(id=fleet+'|'+d,fleet=fleet,stage='MEC',activity='Revisão mecânica',sector='Mecânica',box=box,people=[person],start=d+'T07:30:00',end=d+'T16:30:00',slots=[dict(start=d+'T07:30:00',end=d+'T11:30:00',minutes=240),dict(start=d+'T12:30:00',end=d+'T16:30:00',minutes=240)])
 rows=[stage(tue),stage(wed)];state['operational_agenda']={'enabled':True,'entries':{fleet:dict(fleet=fleet,rows=rows,stays=[dict(fleet=fleet,box=box,start=tue+'T07:30:00',end=wed+'T16:30:00')],start=tue+'T07:30:00',end=wed+'T16:30:00')},'weeks':{}};state['routine_orders']=[dict(id='qa-agenda-order',fleet=routine_fleet,type='Corretiva',os='QA',priority='Normal',description='Reparo de teste',version=1,stages=[dict(name='Reparo hidráulico',sector='Mecânica',box=box,people=[person],start=mon+'T07:30',end=mon+'T11:30',status='Programada',pct=0,impediment='')])]
responses={'physical':request('physical',{'cut':state['today'],'ids':[x['id'] for x in state['tasks']],'snapshot':state['snapshot'],'by_sector':True,'by_group':True,'by_team':True}),'costs':request('costs'),'history':request('history'),'box-time':request('box-time',{'fleets':sorted({x['fleet'] for x in state['tasks']}),'detail':True})}
server.terminate();server.wait(timeout=10)

css='\n'.join((root/f).read_text() for f in re.findall(r'href="/([^" ?]+\.css)(?:\?[^" ]*)?"',(root/'index.html').read_text()))
mods={}
for f in root.glob('*.js'):
 if f.name in ('boot.js','mobile-check.js','mobile-module.js','three.js','office.js'):continue
 code=f.read_text();exports=[]
 def imp(m):
  spec=m.group(1).strip();name=m.group(2)
  if spec.startswith('{'):return 'const '+re.sub(r'\s+as\s+',': ',spec)+'=require('+json.dumps(name)+');'
  if spec.startswith('* as '):return 'const '+spec[5:]+'=require('+json.dumps(name)+');'
  raise ValueError(spec)
 code=re.sub(r"^import\s+(.+?)\s+from\s+['\"]\.?/([^'\"]+)['\"];",imp,code,flags=re.M)
 def reexp(m):
  target=m.group(2);return 'Object.assign(exports,require('+json.dumps(target)+'));'
 code=re.sub(r"^export\s*\{([^}]+)\}\s*from\s*['\"]\.?/([^'\"]+)['\"];",reexp,code,flags=re.M)
 def decl(m):
  exports.append(m.group(2));return m.group(1)+m.group(2)
 code=re.sub(r'(?m)^export (const |let |var |(?:async )?function |class )([A-Za-z_$][\w$]*)',decl,code)
 def named(m):
  for v in m.group(1).split(','):
   v=v.strip();
   if v:exports.append(v)
  return ''
 code=re.sub(r'(?m)^export\s*\{([^}]+)\};',named,code)
 if f.name=='app.js':code=code.replace('\nboot();','\nwindow.qa={init(s){data=sortState(s);setClassLooks(data.config?.office_looks?.classes);applyLayout(effectiveLayout());officeMode="2d";render();},route(p){location.hash=p;render();},tv(id){tvRun(id);},routineModel(){const m=buildOfficeModel(data.tasks);return {physical:m.positions["QA-ROTINA"]?.box,rows:m.boxes.flatMap(b=>b.rows).filter(r=>r.fleet==="QA-ROTINA").length,routine:m.activeRoutine.get("QA-ROTINA")?.type};}};')
 for n in ['BY_WINDOW','OVER_AT']:
  if re.search(r',\s*'+n+r'=',code):exports.append(n)
 mods[f.name]='function(require,exports){'+code+'\nObject.assign(exports,{'+','.join(dict.fromkeys(exports))+'});}'
js='const modules={'+','.join(json.dumps(k)+':'+v for k,v in mods.items())+'};const cached={};function require(k){k=k.split("?")[0];if(cached[k])return cached[k];const e=cached[k]={};if(!modules[k])throw new Error("Missing module "+k);modules[k](require,e);return e;}require("app.js");'
html='<html><head><style>'+css+'</style></head><body><div id="root"></div><dialog id="dialog"></dialog><div id="toast"></div><script>const fixture='+json.dumps(responses,ensure_ascii=True).replace('</','<\\/')+';window.fetch=async(url)=>new Response(JSON.stringify(fixture[String(url).split("/api/").at(-1).split("?")[0]]||{}),{status:200});</script></body></html>'
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
 page=b.new_page(viewport={'width':1351,'height':900});errors=[];page.on('pageerror',lambda e:(errors.append(str(e)),print('PAGEERROR',str(e)[:400],flush=True)));page.set_content(html,wait_until='domcontentloaded');page.add_script_tag(content=js);page.wait_for_function('window.qa!==undefined',timeout=3000);page.evaluate('(s)=>qa.init(s)',state)
 if os.environ.get('PCM_TEST_DIGITAL_TWIN'):
  page.evaluate("qa.route('office')");page.wait_for_timeout(200)
  page.evaluate("(()=>{const m=new Map();Object.defineProperty(window,'localStorage',{value:{getItem:k=>m.get(k)||null,setItem:(k,v)=>m.set(k,v),removeItem:(k)=>m.delete(k)},configurable:true})})()")
  page.locator('[data-action=office-section][data-id=liberacao]').click()
  assert page.locator('#office-legend').inner_text().find('Saída estimada')>=0
  zone=page.locator('[data-action=office-zone]').first
  if zone.count():zone.click();page.wait_for_timeout(100)
  for w in [1351,768,390,320]:
   page.set_viewport_size({'width':w,'height':850});page.wait_for_timeout(70);overflow=page.evaluate('document.documentElement.scrollWidth-document.documentElement.clientWidth');print('TWIN width',w,overflow,flush=True);
   if overflow>2: print(page.evaluate("[...document.querySelectorAll('*')].filter(e=>e.getBoundingClientRect().right>innerWidth+2).map(e=>[e.tagName,e.className?.baseVal||e.className,Math.round(e.getBoundingClientRect().right),e.parentElement?.className,e.textContent.slice(0,50)]).slice(0,30)"),flush=True);
   assert overflow<=2
  assert not errors,errors;print('GEMEO DIGITAL: camada de liberação e geometria em 4 resoluções aprovadas',flush=True);b.close();sys.exit(0)
 if os.environ.get('PCM_TEST_INTEGRATED_OFFICE'):
  page.evaluate("qa.route('office')");page.wait_for_timeout(200)
  assert page.locator('.integration-table tbody tr').count()>0
  page.locator('[data-action=agenda-box-focus]').first.click();page.wait_for_timeout(200)
  assert page.locator('.agenda-timeline').count()==1
  assert page.locator('[data-routine=mode][data-mode=box]').get_attribute('aria-pressed')=='true'
  page.locator('.agenda-filter summary').click();assert page.locator('[name=filterBox]').input_value()
  page.evaluate("(()=>{const m=new Map();Object.defineProperty(window,'localStorage',{value:{getItem:k=>m.get(k)||null,setItem:(k,v)=>m.set(k,v),removeItem:k=>m.delete(k)},configurable:true})})()")
  page.locator('[data-routine=save-filters]').click();assert 'Visão salva' in page.locator('.routine-message').inner_text()
  page.locator('[data-action=personal-settings]').click();page.locator('[name=personal-density]').select_option('compact');page.locator('[name=favorite][value=office]').check();page.locator('[data-action=personal-save]').click()
  assert page.locator('.personal-shortcuts a[href="#office"]').count()==1
  assert page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--pad').trim()")=='12px'
  page.locator('.routine-review').filter(has_text='Integração com os boxes').locator('summary').first.click()
  page.locator('[data-action=agenda-office-focus]').first.click();page.wait_for_timeout(200);assert page.locator('.workspace').get_attribute('data-page')=='office'
  for w in [1351,768,390,320]:
   page.set_viewport_size({'width':w,'height':850});page.wait_for_timeout(70);assert page.evaluate('document.documentElement.scrollWidth-document.documentElement.clientWidth')<=2
  assert not errors,errors;print('INTEGRACAO: links oficina-agenda, preferências, favoritos, 4 resoluções aprovados',flush=True);b.close();sys.exit(0)
 if os.environ.get('PCM_TEST_AGENDA'):
  page.evaluate('qa.route("week")');page.wait_for_timeout(200)
  assert page.locator('.agenda-bar').count()==5,page.locator('.agenda-bar').count()
  assert page.locator('.agenda-line').count()==3
  page.locator('[data-routine=mode][data-mode=box]').click();assert page.locator('.agenda-peak').count()>0
  page.locator('[data-routine=mode][data-mode=people]').click();assert page.locator('.agenda-bar').count()==5
  page.locator('[data-routine=mode][data-mode=fleet]').click();page.locator('[data-routine=range][data-mode=day]').click();assert page.locator('.agenda-hours').count()==1
  page.locator('[data-routine=range][data-mode=week]').click();page.locator('.agenda-bar').first.click();assert page.locator('.agenda-drawer').is_visible();page.keyboard.press('Escape');assert page.locator('.agenda-drawer').count()==0
  page.locator('[data-routine=new].primary').click();page.locator('[name=pickType]').select_option('Corretiva');page.locator('[name=pickFleet]').select_option(routine_fleet);page.locator('[data-routine=create-picked]').click();assert page.locator('#routine-form').is_visible();assert page.locator('.agenda-crew input').count()>0;page.locator('[data-routine=close-drawer]').click()
  page.locator('[data-routine=batch]').click();assert page.locator('[name=batchFleets]').is_visible();page.locator('[name=batchFleets]').fill('QA-AGENDA');page.keyboard.press('Escape');assert page.locator('.agenda-drawer').count()==0
  page.locator('[data-routine=range][data-mode=month]').click();assert page.locator('.agenda-month-day').count() in (28,29,30,31)
  for w in [1351,768,390,320]:
   page.set_viewport_size({'width':w,'height':850});page.wait_for_timeout(70);assert page.evaluate('document.documentElement.scrollWidth-document.documentElement.clientWidth')<=2
  page.locator('[data-routine=month-day]').first.click();assert page.locator('.agenda-hours').count()==1;page.locator('[data-routine=range][data-mode=week]').click();page.locator('[data-routine=today]').click()
  for w in [1351,768,390,320]:
   page.set_viewport_size({'width':w,'height':850});page.wait_for_timeout(70);assert page.evaluate('document.documentElement.scrollWidth-document.documentElement.clientWidth')<=2
  page.set_viewport_size({'width':1351,'height':850});page.wait_for_timeout(80)
  if os.environ.get('PCM_LAYOUT_SCREENSHOT_DIR'):page.screenshot(path=str(Path(os.environ['PCM_LAYOUT_SCREENSHOT_DIR'])/'PCM-Agenda.png'))
  assert not errors,errors;print('AGENDA: 3 visões, eixo diário, painel lateral, cadastro, Escape, 4 resoluções aprovados',flush=True);b.close();sys.exit(0)
 if os.environ.get('PCM_TEST_ACTIVE_ROUTINE'):
  page.evaluate('qa.route("office")');page.wait_for_timeout(200)
  model=page.evaluate('qa.routineModel()');assert model=={'physical':'PRINCIPAL 1','rows':1,'routine':'Corretiva'},model
  assert not errors,errors;print('ROTINA ATIVA',model,flush=True)
 for w in ([1351] if os.environ.get('PCM_TEST_ACTIVE_ROUTINE') else [1351,768,390,320]):
  page.set_viewport_size({'width':w,'height':850})
  for route in ['executive','curve','costs','actions','office','completed','planning','week','gantt','summary','plano-aprovado','resources','finance','settings','layout','plant','history','performance','security','settings/usuarios','settings/boxes','settings/perigo']:
   page.evaluate('(r)=>qa.route(r)',route);page.wait_for_timeout(100)
   d=page.evaluate('''()=>{const main=document.querySelector('main'),width=document.documentElement.clientWidth;const bad=[...document.querySelectorAll('#content input:not([type=hidden]),#content select,#content button,#content .panel,#content .kpi,#content .exec-kpi')].filter(e=>{if(!e.getClientRects().length||e.closest('.table-wrap,.gantt-scroll,.week-scroll,.office-map,.pe-canvas,.visual-board,.fleet-board,.pcm-content-scroll,.perf-table-wrap,.agenda-timeline-scroll'))return false;const r=e.getBoundingClientRect();return r.right>width+2||r.left< -2}).slice(0,6).map(e=>[e.tagName,e.className.toString().slice(0,60),e.textContent.slice(0,35)]);return {route:document.querySelector('.workspace')?.dataset.page,error:!!document.querySelector('.page-error'),scroll:document.documentElement.scrollWidth-width,bad}}''')
   print(w,route,d,flush=True)
   assert d['route']=={'security':'performance'}.get(route,route.split('/')[0]) and not d['error'] and d['scroll']<=2 and not d['bad'],(w,route,d)
   if os.environ.get('PCM_LAYOUT_SCREENSHOT_DIR') and (w,route) in [(1351,'executive'),(1351,'finance'),(390,'office')]:
    page.screenshot(path=str(Path(os.environ['PCM_LAYOUT_SCREENSHOT_DIR'])/f'{route}-{w}.png'))
 print('ERRORS',errors[:20]);assert not errors,errors;b.close()
