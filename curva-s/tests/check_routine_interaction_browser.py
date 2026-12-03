"""Exercise isolated production scroll helpers and routine dialogs in Chromium (no server)."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
source=(ROOT/'static/routine-ui.js').read_text()
helpers=source[source.index('const agendaScrollSelectors='):source.index('export function mountRoutine(')]
dialogs=(ROOT/'static/maintenance-dialog.js').read_text()
render=(ROOT/'static/agenda-render.js').read_text()
with sync_playwright() as playwright:
    browser=playwright.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
    page=browser.new_page(viewport={'width':1100,'height':700})
    page.set_content('<body style="height:3000px"><div style="height:400px"></div><div id="host"><div class="operational-week-grid" style="width:300px;height:200px;overflow:auto"><div style="width:1200px;height:1200px"></div></div></div></body>')
    page.add_script_tag(content=(helpers+'\n'+dialogs+'\n'+render).replace('export ',''))
    result=page.evaluate('''async()=>{const host=document.querySelector('#host');window.scrollTo(0,350);let grid=host.firstElementChild;grid.scrollTop=250;grid.scrollLeft=100;const state=captureAgendaScroll(host);host.innerHTML=host.innerHTML;window.scrollTo(0,0);restoreAgendaScroll(host,state);return [window.scrollY,host.firstElementChild.scrollTop,host.firstElementChild.scrollLeft];}''')
    assert result==[350,250,100],result
    page.evaluate('''async()=>{window.result=null;askProgress({name:'Limpeza dos tanques',pct:20,remaining_hours:1}).then(value=>window.result=value);}''')
    page.locator('input[name=pct]').fill('65');page.locator('input[name=impediment]').fill('Peças')
    page.get_by_role('button',name='Salvar avanço').click()
    page.wait_for_function('window.result !== null');assert page.evaluate('window.result')=={'pct':65,'impediment':'Peças'}
    page.evaluate('''async()=>{window.result=null;askRoutineDetails({name:'Limpeza'},'A DEFINIR').then(value=>window.result=value);}''')
    page.locator('dialog input').nth(1).fill('1234');page.get_by_role('button',name='Salvar',exact=True).click()
    page.wait_for_function('window.result !== null');assert page.evaluate('window.result')=={'name':'Limpeza','os':'1234'}
    page.evaluate('''()=>{window.result=null;askProgress({name:'Revisão',pct:30,notes:'Anterior'},{reform:true,requireOrder:true}).then(value=>window.result=value);}''')
    assert page.locator('input[name=impediment]').count()==0
    assert page.locator('[name=notes], [name=remaining]').count()==0
    page.locator('input[name=os]').fill('A DEFINIR');page.get_by_role('button',name='Salvar avanço').click();assert page.locator('dialog').is_visible()
    page.locator('input[name=os]').fill('221427');page.get_by_role('button',name='Salvar avanço').click()
    page.wait_for_function('window.result !== null');assert page.evaluate('window.result')=={'pct':30,'os':'221427'}
    assert page.evaluate('''()=>{const host=document.querySelector('#host');host.innerHTML='<section class="agenda-workspace"><div class="agenda-main"><section class="agenda-grid-panel">grade</section></div></section>';const grid=host.querySelector('.agenda-grid-panel');updateAgenda(host,'<section class="agenda-workspace"><div class="agenda-main selected"><section class="agenda-grid-panel">grade</section><aside>detalhes</aside></div></section>');return grid===host.querySelector('.agenda-grid-panel')&&host.querySelector('aside').textContent==='detalhes';}''')
    page.evaluate("""()=>{window.result=null;askRoutinePointing({status:'Em andamento',name:'Limpeza',pct:20,people:['P'],box:'B',start:'2026-11-30T07:30',end:'2026-11-30T08:30'},{fleet:'7',type:'Corretiva',os:'123'},{resources:{people:[{id:'P',name:'Francisco'}],boxes:[{id:'B',name:'Motobomba'}]}}).then(v=>window.result=v)}""")
    page.locator('input[name=pct]').fill('65');page.locator('input[name=blocked]').check();page.locator('input[name=impediment]').fill('Peças');page.get_by_role('button',name='Salvar apontamento').click();page.wait_for_function('window.result!==null');assert page.evaluate('window.result')['pct']==65
    page.evaluate("""()=>{window.result=null;askRoutinePointing({status:'Em andamento',name:'Limpeza',pct:20},{fleet:'7',type:'Preventiva',os:'123'},{resources:{}}).then(v=>window.result=v)}""")
    page.locator('dialog select').first.select_option('finish');page.get_by_role('button',name='Salvar apontamento').click();assert page.locator('dialog').is_visible();page.locator('dialog select').nth(1).select_option('keep');page.get_by_role('button',name='Salvar apontamento').click();page.wait_for_function('window.result!==null');assert page.evaluate('window.result')['keep_box'] is True
    browser.close()
print('Chromium: restauração de rolagem vertical/horizontal e formulários de avanço/edição aprovados.')
