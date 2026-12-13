import os, sys, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import TOOL, OUT
# Now Playing view options on the test bed (user report, Dec 2026):
#  - "Top bar stays in place and fades as you scroll" (O.npvH='fade'): the bar with the playlist name and buttons is found by
#    position, stays where it is, and fades out (then can't be clicked) as the view scrolls. Three layouts: the bar inside the
#    scroll area and sticky (like Spotify), inside and plain, or outside the scroll area.
#  - "Related music videos" removed (O.nrv='hide'), found by its heading.
#  - Glass > Now Playing view at 0%: the grey boxes behind its sections are cleared; at other values nothing is touched.
#  - All of it is found again after Spotify rebuilds the view (song change).
# Usage: python tests/npv_tb.py [path/to/index.html]
import asyncio
from tbh import open_tb
from playwright.async_api import async_playwright
tool_url = pathlib.Path(sys.argv[1]).resolve().as_uri() if len(sys.argv) > 1 else TOOL
STATE = '''()=>{const h=document.querySelector('[data-sm-npv-head]'),sc=document.querySelector('[data-sm-npv-scroll]'),v=document.querySelector('[data-sm-npv-vid]');
 const cs=e=>e?getComputedStyle(e):null;
 return {head:h?h.textContent.trim().slice(0,20):null,mode:h&&h.getAttribute('data-sm-npv-head'),scroll:!!sc,top:h?Math.round(h.getBoundingClientRect().top):null,
   op:h?+cs(h).opacity:null,vis:h?cs(h).visibility:null,vid:v?[v.textContent.includes('Related'),cs(v).display]:null,
   credits:cs(document.querySelector('.tb-credits')).backgroundColor,about:cs(document.querySelector('.tb-about')).backgroundColor,
   follow:cs(document.querySelector('.tb-follow')).backgroundColor,boxes:document.querySelectorAll('[data-sm-npv-box]').length,dbg:smDebug()}}'''
async def main():
    fails = []
    def check(ok, what, *info):
        print(('ok   ' if ok else 'FAIL ') + what, *[str(i)[:160] for i in info])
        if not ok: fails.append((what,) + info)
    async with async_playwright() as p:
        b = await p.chromium.launch(); tool = await b.new_page(viewport={'width': 1360, 'height': 900})
        await tool.add_init_script("try{localStorage.setItem('sm-agreed-2','1')}catch(e){}")
        await tool.goto(tool_url); await tool.wait_for_timeout(700)
        await tool.evaluate("O.gl=1;O.gpn=0;O.npvH='fade';O.nrv='hide';setOpts();paint()")
        css = await tool.evaluate('css(0)'); js = await tool.evaluate('tjs()')
        for bar in ('sticky', 'static', 'outside'):
            for names in ('mapped', 'hashed'):
                tag = f'[{bar:7s} {names:6s}]'
                pg = await open_tb(b, css, js, {'names': names, 'nav': 'grid', 'apps': 'hist', 'route': '/', 'npvBar': bar}, width=1360)
                await pg.wait_for_timeout(1200)
                s0 = await pg.evaluate(STATE)
                check(s0['head'] and 'Night Drive' in s0['head'] and s0['scroll'], tag + ' top bar and scroll area found', s0['head'], s0['mode'], s0['dbg'].get('npvHead'))
                check(s0['op'] is not None and s0['op'] > .95, tag + ' top bar fully visible at the top', s0['op'])
                ok = []
                for y in (40, 300):
                    await pg.evaluate(f"document.querySelector('[data-sm-npv-scroll]').scrollTop={y}"); await pg.wait_for_timeout(150)
                    ok.append(await pg.evaluate(STATE))
                mid, end = ok
                check(mid['op'] is not None and .3 < mid['op'] < .9 and abs(mid['top'] - s0['top']) <= 2, tag + ' scrolled a little: stays in place, half faded', mid['op'], mid['top'], s0['top'])
                check(end['op'] is not None and end['op'] < .02 and end['vis'] == 'hidden' and abs(end['top'] - s0['top']) <= 2, tag + ' scrolled down: gone and not clickable', end['op'], end['vis'], end['top'])
                check(s0['vid'] == [True, 'none'], tag + ' "Related music videos" removed', s0['vid'], s0['dbg'].get('npvVideos'))
                check(s0['credits'] == 'rgba(0, 0, 0, 0)' and s0['about'] == 'rgba(0, 0, 0, 0)' and s0['boxes'] >= 2, tag + ' grey boxes cleared at 0%', s0['credits'], s0['about'], s0['boxes'])
                await pg.evaluate("document.querySelector('[data-sm-npv-scroll]').scrollTop=0;TB.play(TB.ARTISTS&&'t2')"); await pg.wait_for_timeout(1500)
                s2 = await pg.evaluate(STATE)
                check(s2['head'] and s2['op'] > .95 and s2['vid'] == [True, 'none'] and s2['credits'] == 'rgba(0, 0, 0, 0)', tag + ' found again after a song change rebuilds the view', s2['head'], s2['vid'], s2['credits'])
                check(not pg.errs and not s2['dbg'].get('errors'), tag + ' no errors', pg.errs, s2['dbg'].get('errors'))
                await pg.close()
        # options off / glass not at 0: nothing is touched
        await tool.evaluate("O.gpn=30;O.npvH='spotify';O.nrv='show';setOpts();paint()")
        css = await tool.evaluate('css(0)'); js = await tool.evaluate('tjs()')
        pg = await open_tb(b, css, js, {'names': 'mapped', 'nav': 'grid', 'apps': 'hist', 'route': '/', 'npvBar': 'static'}, width=1360); await pg.wait_for_timeout(1200)
        s = await pg.evaluate("[document.querySelectorAll('[data-sm-npv-head],[data-sm-npv-vid],[data-sm-npv-box]').length,getComputedStyle(document.querySelector('.tb-credits')).backgroundColor,getComputedStyle(document.querySelector('.tb-rvid')).display]")
        check(s[0] == 0 and s[1] != 'rgba(0, 0, 0, 0)' and s[2] != 'none', 'options off and Now Playing view above 0%: nothing changed', s)
        await pg.close()
        # the preview shows all three
        await tool.evaluate("O.gl=1;O.gpn=0;O.npvH='fade';O.nrv='hide';setOpts();paint()"); await tool.wait_for_timeout(200)
        st = await tool.evaluate("(()=>{const r=document.querySelector('.pv-right'),h=r.querySelector('.pv-rth');const t0=h.getBoundingClientRect().top;r.scrollTop=200;return new Promise(z=>setTimeout(()=>z([getComputedStyle(document.querySelector('.pv-rvid')).display,getComputedStyle(r.querySelector('.pv-rbox')).backgroundColor,+getComputedStyle(h).opacity,Math.round(h.getBoundingClientRect().top-t0)]),200))})()")
        check(st[0] == 'none' and st[1] == 'rgba(0, 0, 0, 0)' and st[2] < .05 and abs(st[3]) <= 2, 'preview: videos removed, boxes clear, top bar stays and fades', st)
        await tool.evaluate("document.querySelector('.pv-right').scrollTop=0;O.nrv='show';O.gpn=30;setOpts();paint()"); await tool.wait_for_timeout(200)
        await tool.screenshot(path=os.path.join(OUT, 'npv_preview.png'))
        await b.close()
    print('FAILS', len(fails))
    for f in fails: print('  ', f)
if __name__ == "__main__": asyncio.run(main())
