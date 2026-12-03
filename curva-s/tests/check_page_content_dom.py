"""Local isolated DOM check, no network or application login required."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import os
ROOT=Path(__file__).resolve().parents[1]
source=(ROOT/'static/page-content.js').read_text().replace('export ','')
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    page=browser.new_page();page.set_content('<style>.pcm-content-hidden{display:none!important}</style><main id="content"><section class="panel curve-hero"><h2>Gráfico</h2></section><section class="panel"><h2>Fila por box</h2></section><div id="async"></div></main>')
    page.evaluate('''(source)=>{(new Function(source+`\nwindow.bindPageContent=bindPageContent;`))();}''',source)
    page.evaluate('''()=>{window.stop=bindPageContent(document.querySelector('#content'),{geral:{curve:{queue:false,impediments:false}},gestor:{curve:{queue:true}}},'tv','curve');}''')
    assert not page.locator('section').nth(1).is_visible();assert page.locator('.curve-hero').is_visible()
    page.locator('#async').evaluate('el=>el.innerHTML=`<section class="panel"><h2>Impedimentos operacionais</h2></section>`')
    page.locator('#async section.pcm-content-hidden').wait_for(state='attached');assert not page.locator('#async section').is_visible()
    page.evaluate('''()=>{stop();stop=bindPageContent(document.querySelector('#content'),{geral:{curve:{queue:false}},gestor:{curve:{queue:true}}},'gestor','curve');}''')
    assert page.locator('section').nth(1).is_visible()
    page.evaluate('''()=>{document.querySelector('#content').style.display='grid';stop();stop=bindPageContent(document.querySelector('#content'),{},'gestor','curve',{geral:{curve:{queue:{title:'Fila operacional',size:'full',order:2}}}});}''')
    assert page.locator('section').nth(1).locator('h2').inner_text()=='Fila operacional'
    assert page.locator('section').nth(1).evaluate('el=>el.classList.contains("pcm-block-full") && el.style.order==="2"')
    page.evaluate('''()=>{stop();bindPageContent(document.querySelector('#content'),{geral:{curve:{queue:false}}},'gestor','curve',{});}''')
    assert not page.locator('section').nth(1).is_visible()
    assert page.locator('section').nth(1).locator('h2').inner_text()=='Fila por box'
    browser.close()
print('DOM: visibilidade, herança por perfil e conteúdo assíncrono — OK')
