import os, sys, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import SRC, TOOL, OUT
import asyncio,sys,json
from tbh import open_tb
from playwright.async_api import async_playwright
D=OUT+'/'
Q='''()=>{const pic=document.querySelector('.tb-aboutPic'),cover=document.querySelector('.tb-npvCover'),head=document.querySelector('.tb-aboutHead'),name=document.querySelector('.tb-aboutName');
 const cs=e=>getComputedStyle(e),R=e=>e.getBoundingClientRect();const hr=R(head),nr=R(name),pr=R(pic);
 return {picFilter:cs(pic).filter,picBg:cs(pic).backgroundImage.slice(0,12),picH:Math.round(pr.height),picShown:cs(pic).display!=='none',
   headShown:hr.height>0&&cs(head).display!=='none',headOverName:hr.bottom>nr.top+1&&hr.top<nr.bottom,
   coverFilter:cs(cover).filter,coverShown:R(cover).height>0,credits:document.querySelectorAll('.tb-credits .tb-follow').length,
   marks:[...document.querySelectorAll('[data-sm-npv-art],[data-sm-npv-artbox]')].map(e=>(e.className+'').slice(0,20)),dbg:smDebug().npvArtist,errs:Object.keys(smDebug().errors||{})}}'''
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(); tool=await b.new_page()
    await tool.goto(TOOL); await tool.wait_for_timeout(700)
    for mode in ('show','gray','none'):
      await tool.evaluate("load('Verdant');O.nab=%r;setOpts();paint()"%mode)
      css=await tool.evaluate('css(0)'); js=await tool.evaluate('tjs()')
      for names in ('mapped','hashed'):
        for lang in ('en','es'):
          pg=await open_tb(b,css,js,{'names':names,'route':'/artist/a1','lang':lang},width=1360,height=860); await pg.wait_for_timeout(700)
          r1=await pg.evaluate(Q)
          # next song: Spotify rebuilds the card; check every frame that the look never drops
          await pg.evaluate('''()=>{window.__f=[];const t0=performance.now();const t=()=>{const p=document.querySelector('.tb-aboutPic');if(p)__f.push([getComputedStyle(p).filter,getComputedStyle(p).backgroundImage!=='none'||getComputedStyle(p).display==='none']);if(performance.now()-t0<1500)requestAnimationFrame(t)};requestAnimationFrame(t)}''')
          await pg.evaluate("Spicetify.Player.next()"); await pg.wait_for_timeout(1600)
          fr=await pg.evaluate("__f")
          drops=sum(1 for f in fr if (mode=='gray' and 'grayscale' not in f[0]) or (mode=='none' and f[1] and False))
          r2=await pg.evaluate(Q)
          print(mode,names,lang,json.dumps(r1)[:330],'| after next song: frames without the look',drops,'of',len(fr),'| marks',r2['marks'],pg.errs)
          if names=='hashed' and lang=='en': await pg.locator('.Root__right-sidebar').screenshot(path=D+'npv_'+mode+'.png')
          await pg.close()
asyncio.run(main())
