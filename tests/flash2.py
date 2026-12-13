import os, sys, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import SRC, TOOL, OUT
# Does the picture ever show without its grayscale while entering an artist page and scrolling right away?
import asyncio,sys,json
from tbh import open_tb
from playwright.async_api import async_playwright
TOOL=sys.argv[1] if len(sys.argv)>1 else TOOL
SAMPLER='''()=>{window.__s=[];const t0=performance.now();const tick=()=>{const p=document.querySelector('.tb-heroImg');let g=false;
  for(let n=p;n&&n!==document.body;n=n.parentElement){if(getComputedStyle(n).filter.indexOf('grayscale')!==-1){g=true;break}}
  __s.push([Math.round(performance.now()-t0),!!p,g]);if(performance.now()-t0<2500)requestAnimationFrame(tick)};requestAnimationFrame(tick)}'''
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(); tool=await b.new_page()
    await tool.goto(TOOL); await tool.wait_for_timeout(700)
    for st in ["O.amv='still';O.afd=1","O.amv='away';O.afd=0","O.amv='spotify';O.afd=1","O.amv='away';O.afd=1;O.ablur=6"]:
      await tool.evaluate("load('Verdant');O.ags=100;O.ablur=0;"+st+";setOpts();paint()")
      css=await tool.evaluate('css(0)'); js=await tool.evaluate('tjs()')
      for names in ('mapped','hashed'):
        pg=await open_tb(b,css,js,{'names':names,'route':'/playlist/p1','hero':'v92'},width=1200,height=760); await pg.wait_for_timeout(1500)
        await pg.evaluate(SAMPLER)
        await pg.evaluate("TB.go('/artist/a1')")
        box=await pg.evaluate("(()=>{const r=document.querySelector('.Root__main-view').getBoundingClientRect();return [r.left+r.width/2,r.top+300]})()")
        await pg.mouse.move(*box)
        for i in range(60): await pg.mouse.wheel(0, 25); await pg.wait_for_timeout(16)
        await pg.wait_for_timeout(1200)
        s=await pg.evaluate("__s")
        bad=[x for x in s if x[1] and not x[2]]
        print(st.ljust(34),names,'frames sampled',len(s),'| frames with the original colours:',len(bad),'| at ms',[x[0] for x in bad][:12])
        await pg.close()
asyncio.run(main())
