import os, sys, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import SRC, TOOL, OUT
import asyncio, sys
sys.path.insert(0,'.')
from mock import MOCK, SPICE, HOSTILE
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(); pg=await b.new_page()
        await pg.goto(TOOL); await pg.wait_for_timeout(500)
        await pg.evaluate("O.rbT=1;O.rbN=1;O.sbx='left';setOpts();paint()")
        css=await pg.evaluate('css(0)'); code=await pg.evaluate('tjs()')
        p2=await b.new_page(); errs=[]; p2.on('pageerror',lambda e:errs.append(str(e)))
        await p2.set_content(MOCK.replace('HOSTILE',HOSTILE)); await p2.add_style_tag(content=css); await p2.evaluate(SPICE)
        await p2.evaluate("Object.defineProperty(document.querySelector('.Root__globalNav'),'querySelector',{value(){throw new Error('boom')}})")
        await p2.add_script_tag(content=code); await p2.wait_for_timeout(600)
        d=await p2.evaluate('smDebug()')
        an=await p2.evaluate("[getComputedStyle(document.getElementById('t2')).animationName,getComputedStyle(document.getElementById('np')).animationName]")
        print('top bar error caught:', [k for k in d['errors'] if k in ('nav','apps','search','dropdown')], '| rainbow still running:', an, '| uncaught page errors:', errs)
        await b.close()
asyncio.run(main())
