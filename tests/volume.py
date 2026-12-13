import os, sys, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import SRC, TOOL, OUT
import asyncio
from playwright.async_api import async_playwright
SRC=SRC
MOCK='''<style>body{margin:0;background:#111}</style><div class="Root__top-container"><div class="Root__main-view" style="height:100px"></div>
<div class="Root__now-playing-bar" style="position:relative;height:90px">
  <div class="playback-bar" style="position:absolute;left:300px;top:50px"><div class="progress-bar" style="width:500px;height:12px"></div></div>
  <div class="volume-bar" style="position:absolute;left:1000px;top:40px;width:120px;height:20px">
    <div class="progress-bar" id="vb" style="width:120px;height:12px;margin-top:4px"></div>
    <div id="area" style="position:absolute;inset:-6px 0;z-index:5"></div></div></div></div>'''
SPICE='''window.__vol=0.2;window.Spicetify={Player:{data:{item:{uri:"spotify:track:a",name:"x"}},addEventListener(){},getProgressPercent:()=>0.4,getVolume:()=>window.__vol},Platform:{}};
// Spotify-like: its own handler on a sibling area (outside .progress-bar) changes the volume
const a=document.getElementById('area');let d=false;const set=e=>{const r=a.getBoundingClientRect();window.__vol=Math.max(0,Math.min(1,(e.clientX-r.left)/r.width))};
a.addEventListener('pointerdown',e=>{d=true;a.setPointerCapture(e.pointerId);set(e)});a.addEventListener('pointermove',e=>{if(d)set(e)});a.addEventListener('pointerup',()=>d=false);
a.addEventListener('wheel',e=>{window.__vol=Math.max(0,Math.min(1,window.__vol+(e.deltaY<0?0.05:-0.05)))},{passive:true});0'''
VAL="parseFloat(document.querySelector('#vb .sm-layers').style.getPropertyValue('--sm-value'))"
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(); pg=await b.new_page(viewport={'width':1360,'height':900})
        await pg.goto('file://'+SRC); await pg.wait_for_timeout(500)
        await pg.evaluate("O.rbS='both';setOpts();paint()")
        css=await pg.evaluate('css(0)'); code=await pg.evaluate('tjs()')
        p2=await b.new_page(viewport={'width':1300,'height':300}); errs=[]; p2.on('pageerror',lambda e:errs.append(str(e)))
        await p2.set_content(MOCK); await p2.add_style_tag(content=css); await p2.evaluate(SPICE); await p2.add_script_tag(content=code); await p2.wait_for_timeout(500)
        res={}
        res['start value']=await p2.evaluate(VAL)
        # 1. drag on Spotify's sibling area: drawn value must follow the pointer on every move
        box=await (await p2.query_selector('#vb')).bounding_box(); y=box['y']+6
        await p2.mouse.move(box['x']+box['width']*0.2,y); await p2.mouse.down()
        lag=[]
        for i in range(1,13):
            f=0.2+i*0.05; await p2.mouse.move(box['x']+box['width']*f,y)
            lag.append(abs(await p2.evaluate(VAL)-f))
        await p2.mouse.up()
        res['drag: worst gap between pointer and bar']=round(max(lag),3)
        # 2. wheel: bar must reach the new volume within one frame per notch
        await p2.wait_for_timeout(600); gaps=[]
        for i in range(6):
            await p2.mouse.wheel(0,100); await p2.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
            gaps.append(abs(await p2.evaluate(VAL)-await p2.evaluate('window.__vol')))
        res['wheel: worst gap after 2 frames']=round(max(gaps),3)
        # 3. external change (another device): no input at all
        await p2.wait_for_timeout(1200); await p2.evaluate('window.__vol=0.9'); await p2.wait_for_timeout(260)
        res['external change picked up within 260ms']=abs(await p2.evaluate(VAL)-0.9)<0.001
        # 4. hover over Spotify's sibling area: knob shows, hover preview position follows
        await p2.mouse.move(box['x']+box['width']*0.5,y); await p2.wait_for_timeout(50)
        res['hover: bar marked hot']=await p2.evaluate("document.getElementById('vb').hasAttribute('data-sm-hot')")
        res['hover: preview at 50%']=round(await p2.evaluate("parseFloat(document.querySelector('#vb .sm-layers').style.getPropertyValue('--sm-hover'))"),2)
        res['hover: knob visible']=await p2.evaluate("getComputedStyle(document.querySelector('#vb .sm-knob')).opacity")
        await p2.mouse.move(10,10); await p2.wait_for_timeout(50)
        res['leave: hot cleared']=not await p2.evaluate("document.getElementById('vb').hasAttribute('data-sm-hot')")
        # 5. volume draws without a CSS glide; playback still glides
        res['volume transition']=await p2.evaluate("getComputedStyle(document.querySelector('#vb .sm-fill')).transitionDuration")
        res['playback transition']=await p2.evaluate("getComputedStyle(document.querySelector('.playback-bar .sm-fill')).transitionDuration")
        # 6. idle cost: no per-frame loop running when nothing changes
        await p2.wait_for_timeout(1500)
        res['frames spent updating while idle (1s)']=await p2.evaluate('''new Promise(r=>{let n=0;const o=CSSStyleDeclaration.prototype.setProperty;CSSStyleDeclaration.prototype.setProperty=function(k,...a){if(k==='--sm-value')n++;return o.call(this,k,...a)};setTimeout(()=>{CSSStyleDeclaration.prototype.setProperty=o;r(n)},1000)})''')
        res['errors']=errs+[str(x) for x in (await p2.evaluate('Object.keys(smDebug().errors)'))]
        for k,v in res.items(): print(f'{k}: {v}')
        await b.close()
asyncio.run(main())
