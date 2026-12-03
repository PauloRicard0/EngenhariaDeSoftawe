"""Use the real executive renderer and TV layout at representative resolutions."""
from pathlib import Path
import os, subprocess, tempfile
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
static=root/'static'
with tempfile.TemporaryDirectory() as tmp:
    subprocess.run(['node',str(root/'tests/check_executive_view.mjs')],env={**os.environ,'QA_HTML_DIR':tmp},check=True)
    content=(Path(tmp)/'tv.html').read_text()
css='\n'.join((static/f).read_text() for f in ['style.css','plant.css','operation.css','completed.css','numeric-standard.css','refinement.css','executive.css','office-digital.css','performance.css','responsive.css'])
js=(static/'tv-layout.js').read_text().replace('export ','')+'''
const deck=document.querySelector('.tv-deck');let frames=[];
mountTvLayout(deck,f=>frames=f);
window.execStatus=()=>[...deck.querySelectorAll('.tv-exec-overview,.tv-exec-performance,.tv-group-performance')].map(slide=>{
    const bounds=slide.getBoundingClientRect();
    return {title:slide.dataset.title,section:slide.dataset.tvSection,
        frames:frames.filter(frame=>frame.title===slide.dataset.title).length,height:bounds.height,
        deck:deck.getBoundingClientRect().height,groups:slide.querySelectorAll('.exec-group').length,
        visuals:slide.querySelectorAll('.exec-ring svg,#executive-physical,.exec-punctuality progress').length,
        overflow:slide.scrollWidth-slide.clientWidth,
        clipped:[...slide.querySelectorAll('.exec-kpi,.exec-panel,.exec-group,.exec-ring svg,.exec-meter')].some(card=>{
            const rect=card.getBoundingClientRect();
            return rect.bottom>bounds.bottom+1||rect.right>bounds.right+1||card.scrollWidth>card.clientWidth+1;
        })};
});
window.execJump=title=>{
    deck.scrollTo({top:frames.find(frame=>frame.title===title).top,behavior:'instant'});
    return frameAt(frames,deck.scrollTop).title;
};
'''
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.environ.get('CHROME_PATH','/usr/bin/chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    page=b.new_page(viewport={'width':1366,'height':768},reduced_motion='reduce');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.set_content(f'<html><head><style>{css}</style></head><body><div id="shell" class="tv-mode"><div class="workspace"><header class="top" style="height:44px;min-height:44px">Resumo Geral</header><main><div id="content" class="tv-deck">{content}</div></main></div></div><script>{js}</script></body></html>')
    for w,h in [(1366,631),(897,624),(1366,768),(1024,600),(1920,1080),(1280,720),(897,624)]:
        page.set_viewport_size({'width':w,'height':h});page.wait_for_timeout(250)
        state=page.evaluate('window.execStatus()');print(w,h,state,flush=True)
        assert not errors,errors
        assert [s['section'] for s in state]==['executive']*3+['executive_performance']*2+['executive_groups'],state
        assert [s['visuals'] for s in state[:5]]==[1,0,0,1,1],state
        assert all(s['frames']==1 and abs(s['height']-s['deck'])<=2 and s['overflow']<=1 and not s['clipped'] for s in state[:5]),state
        assert state[-1]['groups']==17 and state[-1]['frames']>=1 and state[-1]['overflow']<=1 and not state[-1]['clipped'],state
        for slide in state[:5]:
            assert page.evaluate('window.execJump',slide['title'])==slide['title']
    b.close()
