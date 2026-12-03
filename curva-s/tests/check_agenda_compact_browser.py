"""Geometry of real agenda card/table renderers with representative fixtures, no HTTP."""
import os
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
script='''import {operationalWeek,scheduleRows} from './static/routine-ui.js';
import {weeklyBoard} from './static/agenda-workspace.js';
import {weekCard} from './static/week-grid.js';
const week='2026-11-30', days=['2026-11-30','2026-12-01','2026-12-02','2026-12-03','2026-12-04'];
const data={today:week,grants:['plan'],config:{equipment:[{fleet:'2060',equipment:'Reboque',group:'Reboques',class:'Reboque'}],calendar:{weekdays:[0,1,2,3,4],holidays:[],shifts:[['07:30','11:30'],['12:30','16:30']]},resources:{people:[{id:'P',name:'MATHEUS',team:'T'}],teams:[{id:'T',origin:'Borracharia',skills:['Borracharia'],capacity:1}],boxes:[{id:'B'}]}},operational_agenda:{enabled:true,entries:{'2060':{rows:[{id:'R1',fleet:'2060',activity:'Avaliação dos pneus / medição dos sulcos / calibração dos pneus',sector:'Borracharia',box:'B',people:['P'],start:days[3]+'T07:30',end:days[3]+'T16:30',slots:[{start:days[3]+'T07:30',end:days[3]+'T11:30',minutes:240},{start:days[3]+'T12:30',end:days[3]+'T16:30',minutes:240}]}],stays:[],rolling:true}}},actual:{R1:{status:'Em andamento'}},routine_orders:[]};
const rows=scheduleRows(data,week,false);const r=rows[0];
const card=weekCard({attrs:'data-agenda-category="saldo"',tone:'red',fleet:'2060',label:'Saldo',time:'07:30–11:30 / 12:30–16:30',title:r.name,caption:'Reforma · 8 h',technicians:'MATHEUS'});
console.log(JSON.stringify([operationalWeek(rows,data,days),weeklyBoard(data,days,rows,[],rows,()=>true,()=>card)]));'''
import json
week,board=json.loads(subprocess.check_output(['node','--input-type=module','-e',script],cwd=ROOT,text=True))
css=['style.css','plant.css','operation.css','completed.css','numeric-standard.css','refinement.css','executive.css','office-digital.css','performance.css','responsive.css','routine.css','interface.css']
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
    count=0
    for mode,html in [('week',week),('board',board)]:
        for theme in ('light','dark'):
            page=browser.new_page(viewport={'width':1366,'height':768})
            page.set_content(f'<html data-theme="{theme}"><body><div id="shell"><main style="width:calc(100vw - 30px);min-width:0"><section class="panel agenda-workspace"><section class="agenda-grid-panel">{html}</section></section></main></div></body></html>')
            for f in css:page.add_style_tag(content=(ROOT/'static'/f).read_text())
            if mode=='board':
                assert page.locator('.weekly-fleet-fold[open]').count()==0
                page.locator('.weekly-fleet-fold summary').first.click()
                assert page.locator('.weekly-fleet-fold[open]').count()==1
            for width in (1366,1024,768,390):
                page.set_viewport_size({'width':width,'height':768})
                result=page.evaluate('''()=>{const c=document.querySelector('.week-entry'),b=c.getBoundingClientRect();return {cardWidth:b.width,overflow:c.scrollWidth-c.clientWidth,headings:[...c.children].map(e=>{const r=e.getBoundingClientRect();return {inside:r.left>=b.left-1&&r.right<=b.right+1,top:r.top,bottom:r.bottom}}),columns:document.querySelectorAll('.operational-week-grid thead th').length,table:document.querySelector('.operational-week-grid table')?getComputedStyle(document.querySelector('.operational-week-grid table')).display:null,lanes:document.querySelectorAll('.weekly-group-header .weekly-group-date').length, cells:document.querySelectorAll('.weekly-group-body .weekly-group-cell').length}}''')
                assert result['cardWidth']>90 and result['overflow']<=1 and all(x['inside'] for x in result['headings']), (mode,width,result)
                assert all(b['top']>=a['bottom']-1 for a,b in zip(result['headings'],result['headings'][1:])),(mode,width,result)
                assert (result['columns']==7 and result['table']=='table') if mode=='week' else result['lanes']==5 and result['cells']==5,(mode,width,result)
                count+=1
            page.close()
    browser.close()
print(f'{count} cenários estáticos Chromium: cartões sem sobreposição, grade e colunas fixas.')
