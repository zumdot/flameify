import os, sys, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import SRC, TOOL, OUT
import asyncio
from tb3mock import NAVS, page, SPICE
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(); pg=await b.new_page(viewport={'width':1360,'height':900})
        await pg.goto(TOOL); await pg.wait_for_timeout(600)
        nav=NAVS['grid, centred column']; out={}
        async def run(setup,fn,width=1400):
            await pg.evaluate("O.app='arrows';O.hmp='search';O.sbx='center';O.sbwOn=0;O.sbw=420;"+setup+";setOpts();paint()")
            css=await pg.evaluate('css(0)'); code=await pg.evaluate('tjs()')
            p2=await b.new_page(viewport={'width':width,'height':420}); errs=[]; p2.on('pageerror',lambda e:errs.append(str(e)[:120]))
            await p2.set_content(page(nav)); await p2.evaluate(SPICE); await p2.add_style_tag(content=css); await p2.add_script_tag(content=code); await p2.wait_for_timeout(350)
            r=await fn(p2); await p2.close(); return r,errs
        W="Math.round(document.getElementById('sec').getBoundingClientRect().width)"
        L="Math.round(document.getElementById('in').getBoundingClientRect().left)"
        out['defaults: search width / theme touches top bar']=await run("1",lambda p2:p2.evaluate(f"[{W},!!document.querySelector('[data-sm-tb]')]"))
        out['left, no custom width: search width']=await run("O.sbx='left'",lambda p2:p2.evaluate(W))
        out['custom width 300 (centre)']=await run("O.sbwOn=1;O.sbw=300",lambda p2:p2.evaluate(W))
        out['custom width 560 + far left: width, left edge']=await run("O.sbwOn=1;O.sbw=560;O.sbx='farleft'",lambda p2:p2.evaluate(f"[{W},{L}]"))
        async def rer(p2):
            a=await p2.evaluate(L)
            await p2.evaluate("()=>{const f=document.getElementById('sec');const c=f.cloneNode(true);f.replaceWith(c)}")   # Spotify re-creates the search box
            await p2.wait_for_timeout(500); bx=await p2.evaluate(L)
            await p2.set_viewport_size({'width':1100,'height':420}); await p2.wait_for_timeout(300); c=await p2.evaluate(L)
            hm=await p2.evaluate("Math.round(document.getElementById('hm').getBoundingClientRect().right)")
            return {'before':a,'after Spotify re-creates it':bx,'after window resize':c,'home right edge':hm,'offBy':await p2.evaluate('smDebug().topBarOffBy')}
        out['left: survives re-render and resize']=await run("O.sbx='left'",rer)
        async def wheel(p2):
            box=await (await p2.query_selector('#search-dropdown')).bounding_box()
            await p2.mouse.move(box['x']+box['width']/2,box['y']+100)
            for _ in range(30): await p2.mouse.wheel(0,120); await p2.wait_for_timeout(15)
            await p2.wait_for_timeout(200)
            return await p2.evaluate("({library:document.getElementById('lib').scrollTop,dropdown:document.getElementById('ddin').scrollTop,overLibrary:document.getElementById('search-dropdown').getBoundingClientRect().left<328})")
        out['far left: wheel over the dropdown scrolls']=await run("O.sbx='farleft'",wheel)
        out['hidden app icons: Spicetify button, cart']=await run("O.app='hidden'",lambda p2:p2.evaluate("[getComputedStyle(document.getElementById('a1')).display,document.getElementById('a2').getBoundingClientRect().width]"))
        for k,v in out.items(): print(f'{k}: {v[0]}', v[1] or '')
        import tb3mock
        hi=tb3mock.page(nav).replace('z-index:1;','z-index:3;')
        for label,src in (('new version',SRC),):
            q=await b.new_page(); await q.goto(pathlib.Path(src).as_uri()); await q.wait_for_timeout(500)
            await q.evaluate("O.sbx='left';setOpts();paint()"); css=await q.evaluate('css(0)'); code=await q.evaluate('tjs()'); await q.close()
            p2=await b.new_page(viewport={'width':1400,'height':420}); await p2.set_content(hi); await p2.evaluate(SPICE)
            base=await p2.evaluate("(()=>{const d=document.getElementById('search-dropdown'),r=d.getBoundingClientRect();return d.contains(document.elementFromPoint(r.left+r.width/2,r.top+80))})()")
            await p2.add_style_tag(content=css); await p2.add_script_tag(content=code); await p2.wait_for_timeout(350)
            now=await p2.evaluate("(()=>{const d=document.getElementById('search-dropdown'),r=d.getBoundingClientRect(),t=document.elementFromPoint(r.left+r.width/2,r.top+80);return [d.contains(t),t.id]})()")
            print(f'panels on a higher layer, {label}: dropdown on top before theme={base}, with theme={now[0]} (element on top: {now[1]})'); await p2.close()
        await b.close()
asyncio.run(main())
