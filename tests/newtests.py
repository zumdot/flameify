import os, sys, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import SRC, TOOL, OUT
import asyncio
from playwright.async_api import async_playwright
SPICE='window.Spicetify={Player:{data:{item:{uri:"spotify:track:a",name:"x"}},addEventListener(){},getProgressPercent:()=>0.4,getVolume:()=>0.6},Platform:{}};0'
ITEMS=''.join('<div style="height:40px">item %d</div>'%i for i in range(30))
# dropdown floats over the library; variant "pass" lets the wheel fall through to the library (pointer-events:none wrapper), variant "chain" nests it in a scrollable ancestor
def mock(kind):
    dd='<div id="search-dropdown" style="position:absolute;left:10px;top:60px;width:300px;height:200px;z-index:9;%s"><div id="ddsc" style="height:200px;overflow-y:auto;pointer-events:auto">%s</div></div>'%('pointer-events:none' if kind=='pass' else '',ITEMS[:40*12])
    lib='<div class="Root__nav-bar" id="lib" style="position:absolute;left:0;top:50px;width:320px;height:300px;overflow-y:auto">%s%s</div>'%(dd if kind=='chain' else '',ITEMS)
    return '<style>body{margin:0}</style><div class="Root__top-container"><div class="Root__globalNav" style="height:48px"></div><div class="Root__main-view"></div>'+lib+(dd if kind!='chain' else '')+'<div class="Root__now-playing-bar"></div></div>'
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(); pg=await b.new_page(viewport={'width':1360,'height':900}); await pg.add_init_script("try{localStorage.setItem('sm-agreed-2','1')}catch(e){}")  # skip the first-visit notice
        errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)[:150]))
        await pg.goto(TOOL); await pg.wait_for_timeout(600)
        css=await pg.evaluate('css(0)'); code=await pg.evaluate('tjs()')
        for kind in ('pass','chain'):
            for with_js in (False,True):
                p2=await b.new_page(viewport={'width':900,'height':400}); e2=[]; p2.on('pageerror',lambda e:e2.append(str(e)[:120]))
                await p2.set_content(mock(kind)); await p2.evaluate(SPICE)
                if with_js: await p2.add_style_tag(content=css); await p2.add_script_tag(content=code)
                await p2.wait_for_timeout(400)
                if kind=='pass':
                    # hover the dropdown's own padding area where the wheel falls through
                    await p2.evaluate("document.getElementById('ddsc').style.pointerEvents='none'")
                await p2.mouse.move(150,150)
                for _ in range(40): await p2.mouse.wheel(0,120); await p2.wait_for_timeout(15)
                await p2.wait_for_timeout(200)
                r=await p2.evaluate("[document.getElementById('lib').scrollTop,document.getElementById('ddsc').scrollTop]")
                print(f"dropdown {kind:5s} {'with fix' if with_js else 'before  '}: library scrolled {round(r[0])}px, dropdown scrolled {round(r[1])}px", e2 or '')
                if with_js:
                    await p2.evaluate("document.getElementById('search-dropdown').remove()"); await p2.wait_for_timeout(900); await p2.mouse.move(160,260); await p2.mouse.wheel(0,200); await p2.wait_for_timeout(300)
                    await p2.mouse.move(150,250); await p2.mouse.wheel(0,200); await p2.wait_for_timeout(150)
                    print('   after closing dropdown, library scrolls normally:', await p2.evaluate("document.getElementById('lib').scrollTop")>0, '| guard off:', not await p2.evaluate("smDebug().searchDropdown"))
                await p2.close()
        # ---- preview navigation (opens on Home, so go to the playlist first) ----
        await pg.evaluate('openPlaylist()')
        await pg.click('#pv .pv-row:nth-of-type(5) .pv-al'); await pg.wait_for_timeout(200)
        v1=await pg.evaluate("[document.querySelector('#pv').dataset.view,document.querySelector('.pv-aname').textContent,document.querySelectorAll('.pv-arow').length,document.querySelector('.pv-arow b').textContent]")
        await pg.screenshot(path=os.path.join(OUT, 'artist.png'))
        await pg.click('#pv .pv-arow:nth-of-type(4)'); await pg.click('#pv .pv-fol')
        await pg.click('#pv .pv-nav i:nth-child(1)'); v2=await pg.evaluate("document.querySelector('#pv').dataset.view")
        await pg.click('#pv .pv-nav i:nth-child(2)'); v3=await pg.evaluate("document.querySelector('#pv').dataset.view")
        await pg.click('#pv .pv-lib:nth-of-type(4)'); v4=await pg.evaluate("document.querySelector('#pv').dataset.view")
        await pg.click('#pv .pv-row:nth-of-type(7)'); np=await pg.evaluate("document.querySelector('.pv-np b').textContent")
        await pg.hover('#pv .pv-row:nth-of-type(6)'); hv=await pg.evaluate("getComputedStyle(document.querySelector('#pv .pv-row:nth-of-type(6) > :first-child'),'::after').content")
        # artist option opens the artist page and exports rules
        await pg.evaluate("O.ahs='none';O.ats=56;O.apc=0;O.afol='glass';O.aver=0;setOpts();paint();openArtist('Kasen')"); await pg.wait_for_timeout(200)
        await pg.locator('#pv').screenshot(path=os.path.join(OUT, 'artist2.png'))
        ex=await pg.evaluate("css(0).split('/* Artist page */')[1]")
        ok=await pg.evaluate("(()=>{const sh=new CSSStyleSheet();sh.replaceSync(css(0));return sh.cssRules.length})()")
        print('artist page:',v1,'| back:',v2,'| forward:',v3,'| library click:',v4,'| play still works:',np,'| row hover icon:',hv)
        print('artist export:\n'+ex.strip()[:900]); print('css rules parsed:',ok,'| page errors:',errs)
        await b.close()
if __name__=="__main__": asyncio.run(main())
