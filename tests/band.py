import os, sys, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import SRC, TOOL, OUT
import asyncio,sys,json
from tbh import open_tb
from playwright.async_api import async_playwright
D=OUT+'/'
Q='''()=>{const b=document.querySelector('.tb-band'),c=getComputedStyle(b);const hidden=(c.backgroundColor==='rgba(0, 0, 0, 0)'&&c.backgroundImage==='none')||c.display==='none'||c.opacity==='0'||c.visibility==='hidden';
 const cards=[...document.querySelectorAll('.tb-card, .tb-about, .main-card-card')].filter(e=>e.getBoundingClientRect().width>0).map(e=>getComputedStyle(e).backgroundColor);
 const main=getComputedStyle(document.querySelector('.Root__main-view')).backgroundColor;
 const marked=[...document.querySelectorAll('[data-sm-art-band]')].map(e=>(e.className||'').toString().slice(0,30)+'='+e.getAttribute('data-sm-art-band'));
 return {hidden,marked,main,cards:cards.slice(0,2),errs:Object.keys(smDebug().errors||{})}}'''
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(); tool=await b.new_page()
    await tool.goto(TOOL); await tool.wait_for_timeout(700)
    for name,st in [('glass, picture shown',"O.gl=1;O.ahs='banner'"),('glass, picture removed',"O.gl=1;O.ahs='none'"),('no glass, picture removed',"O.gl=0;O.ahs='none'"),('no glass, picture shown',"O.gl=0;O.ahs='banner'")]:
      await tool.evaluate("load('Verdant');"+st+";setOpts();paint()")
      css=await tool.evaluate('css(0)'); js=await tool.evaluate('tjs()')
      for names in ('mapped','hashed'):
        for hero in ('v92','classic'):
          pg=await open_tb(b,css,js,{'names':names,'route':'/artist/a1','hero':hero},width=1100,height=700); await pg.wait_for_timeout(900)
          await pg.evaluate("document.querySelector('[data-overlayscrollbars-viewport]').scrollTop=420"); await pg.wait_for_timeout(3500)
          r=await pg.evaluate(Q); print(name.ljust(26),names,hero,json.dumps(r))
          if names=='hashed' and hero=='v92': await pg.screenshot(path=D+'band_'+name.replace(' ','_').replace(',','')+'.png')
          await pg.close()
asyncio.run(main())
