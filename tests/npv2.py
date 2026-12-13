import os, sys, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import SRC, TOOL, OUT
import asyncio,sys,json
import tbh
from playwright.async_api import async_playwright
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(); tool=await b.new_page()
    await tool.goto(TOOL); await tool.wait_for_timeout(700)
    await tool.evaluate("load('Verdant');O.nab='gray';setOpts();paint()")
    css=await tool.evaluate('css(0)'); js=await tool.evaluate('tjs()')
    # a Spotify language the heading list doesn't know: the heading is renamed before theme.js sees it
    html=tbh.build(css,js,{'names':'hashed','route':'/artist/a1'}).replace('<body>','<body><script>new MutationObserver(()=>document.querySelectorAll(".tb-aboutHead").forEach(h=>{if(h.textContent!=="Über diese Band")h.textContent="Über diese Band"})).observe(document.documentElement,{childList:true,subtree:true})</script>',1)
    pg=await b.new_page(viewport={'width':1360,'height':860}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.set_content(html); await pg.wait_for_timeout(1200)
    print(await pg.evaluate("({head:document.querySelector('.tb-aboutHead').textContent,picFilter:getComputedStyle(document.querySelector('.tb-aboutPic')).filter,cover:getComputedStyle(document.querySelector('.tb-npvCover')).filter,dbg:smDebug().npvArtist})"),errs)
    # no About card at all: nothing may be marked (the Credits Follow buttons must not pick the song cover)
    html2=tbh.build(css,js,{'names':'hashed','route':'/artist/a1'}).replace('<body>','<body><script>new MutationObserver(()=>document.querySelectorAll(".tb-about").forEach(h=>h.remove())).observe(document.documentElement,{childList:true,subtree:true})</script>',1)
    await pg.set_content(html2); await pg.wait_for_timeout(1200)
    print(await pg.evaluate("({marks:document.querySelectorAll('[data-sm-npv-art]').length,cover:getComputedStyle(document.querySelector('.tb-npvCover')).filter,dbg:smDebug().npvArtist})"),errs)
asyncio.run(main())
