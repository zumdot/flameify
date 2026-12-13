import os, sys, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import SRC, TOOL, OUT
import asyncio,sys,json
from tbh import open_tb
from playwright.async_api import async_playwright
M='''()=>{const p=document.querySelector('.tb-heroImg');const r=p.getBoundingClientRect();return {top:Math.round(r.top),h:Math.round(r.height),w:Math.round(r.width),op:(()=>{let o=1;for(let n=p;n;n=n.parentElement)o*=parseFloat(getComputedStyle(n).opacity);return o.toFixed(2)})()}}'''
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(); tool=await b.new_page()
    await tool.goto(TOOL); await tool.wait_for_timeout(700)
    for st in ["O.amv='away'","O.amv='still'","O.amv='spotify'","O.amv='away';O.afd=1","O.amv='away';O.gl=0"]:
      await tool.evaluate("load('Verdant');O.afd=0;O.gl=1;"+st+";setOpts();paint()")
      css=await tool.evaluate('css(0)'); js=await tool.evaluate('tjs()')
      import os
      if os.environ.get('FALLBACK'):
        css=css.replace('@supports not (animation-timeline: --sm-a)','@supports not (zz-fake: 1)').replace('@supports (animation-timeline: --sm-a)','@supports (zz-fake: 1)')
        js=js.replace('CSS.supports("animation-timeline: --sm-a")','false')
      for names,hero in [('hashed','v92'),('mapped','classic'),('hashed','img'),('mapped','inline')]:
        pg=await open_tb(b,css,js,{'names':names,'route':'/artist/a1','hero':hero},width=1200,height=760); await pg.wait_for_timeout(800)
        a=await pg.evaluate(M)
        await pg.evaluate("document.querySelector('.Root__main-view [data-overlayscrollbars-viewport]').scrollTop=200"); await pg.wait_for_timeout(400)
        c=await pg.evaluate(M)
        st2=await pg.evaluate("document.querySelector('.Root__main-view [data-overlayscrollbars-viewport]').scrollTop")
        print(st.ljust(26),names,hero.ljust(8),'scrolled',st2,'| moved',c['top']-a['top'],'| size change',c['w']-a['w'],'| opacity',a['op'],'->',c['op'],pg.errs)
        await pg.close()
asyncio.run(main())
