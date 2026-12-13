import os, sys, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import SRC, TOOL, OUT
# Window dragging in the top bar, on the test bed.
# Spotify (Electron) moves the window when you drag a part of the bar marked -webkit-app-region: drag; boxes marked no-drag
# (buttons, and sometimes empty wrappers) do not move it. The innermost box with a setting wins.
# Situation from a user report: with the window narrow and bell / friends hidden, the empty space left of the profile
# picture did not move the window. Simulated here with a right-side group that keeps a wide no-drag box.
# Checks: every empty point of the bar moves the window, and every visible button / the search box stays clickable.
# Electron applies the settings in page order (a later box wins where boxes overlap). User report (Dec 2026): the Spicetify
# Marketplace icon showed but could not be clicked. Simulated with an empty box late in the page that covers the icons, and an
# extension icon drawn as a plain box with a click handler (not a button).
# Usage: python tests/drag_tb.py [path/to/index.html]
import asyncio
from tbh import open_tb
from playwright.async_api import async_playwright
tool_url = pathlib.Path(sys.argv[1]).resolve().as_uri() if len(sys.argv) > 1 else TOOL
SPOTIFY_LIKE = '.tb-right{-webkit-app-region:no-drag;min-width:260px}.tb-history{-webkit-app-region:no-drag}'
MAP = '''()=>{
 const nav=document.querySelector('#global-nav-bar'),nr=nav.getBoundingClientRect(),all=[...document.querySelectorAll('*')];
 const regions=all.map(e=>[e,getComputedStyle(e).webkitAppRegion]).filter(x=>x[1]==='drag'||x[1]==='no-drag').map(x=>[x[0].getBoundingClientRect(),x[1],x[0]]).filter(x=>x[0].width>0&&x[0].height>0);
 const at=(x,y)=>{let v='none';for(const r of regions)if(x>=r[0].left&&x<r[0].right&&y>=r[0].top&&y<r[0].bottom)v=r[1];return v};
 const ctl=[...nav.querySelectorAll('button,a[href],input,form,[data-test-click]')].map(e=>[e,e.getBoundingClientRect()]).filter(x=>x[1].width>1&&x[1].height>1&&getComputedStyle(x[0]).visibility!=='hidden');
 const inCtl=(x,y)=>ctl.some(c=>x>=c[1].left-2&&x<=c[1].right+2&&y>=c[1].top-2&&y<=c[1].bottom+2);
 const y=nr.top+nr.height/2,stuck=[];let blank=0;
 for(let x=nr.left+2;x<nr.right-150;x+=6){if(inCtl(x,y))continue;blank++;if(at(x,y)!=='drag')stuck.push(Math.round(x))}
 const dead=ctl.filter(c=>at(c[1].left+c[1].width/2,c[1].top+c[1].height/2)!=='no-drag').map(c=>c[0].getAttribute('aria-label')||c[0].getAttribute('data-test-click')||c[0].tagName);
 return {blank,stuck,dead}}'''
ADD = '''()=>{const nav=document.querySelector('#global-nav-bar');if(getComputedStyle(nav).position==='static')nav.style.position='relative';
 const ov=document.createElement('div');ov.style.cssText='position:absolute;left:0;top:0;width:70%;height:100%;pointer-events:none';nav.appendChild(ov);
 const d=document.createElement('div');d.setAttribute('data-test-click','Marketplace (plain box)');d.style.cssText='width:28px;height:28px;flex:none;cursor:pointer;border-radius:50%;background:#555';
 const host=nav.querySelector('.tb-history')||nav.firstElementChild;host.appendChild(d)}'''
async def main():
    fails = []
    async with async_playwright() as p:
        b = await p.chromium.launch(); tool = await b.new_page(viewport={'width': 1360, 'height': 900})
        await tool.add_init_script("try{localStorage.setItem('sm-agreed-2','1')}catch(e){}")
        await tool.goto(tool_url); await tool.wait_for_timeout(700)
        for sbx, app, hide in (('center', 'stay', 1), ('left', 'after', 1), ('center', 'hidden', 0), ('right', 'stay', 1)):
            await tool.evaluate(f"O.sbx='{sbx}';O.app='{app}';O.pfW={hide};O.pfF={hide};setOpts();paint()")
            css = await tool.evaluate('css(0)'); js = await tool.evaluate('tjs()')
            for V in ({'names': 'mapped', 'nav': 'grid', 'apps': 'hist'}, {'names': 'hashed', 'nav': 'innerabs', 'apps': 'own', 'menu': True}):
                for w in (1000, 1360):
                    pg = await open_tb(b, SPOTIFY_LIKE + '\n' + css, js, dict(V, route='/'), width=w); await pg.wait_for_timeout(400)
                    await pg.evaluate(ADD); await pg.wait_for_timeout(500)
                    m = await pg.evaluate(MAP)
                    tag = f"{sbx:6s} apps={app:6s} hide bell/friends={hide} {V['nav']:8s} {w}px"
                    print(f"{tag}  empty points {m['blank']:3d}, not moving the window {len(m['stuck']):3d}, buttons not clickable {m['dead']}")
                    if m['stuck']: fails.append((tag, 'empty space does not move the window', m['stuck'][:8]))
                    if m['dead']: fails.append((tag, 'not clickable', m['dead']))
                    await pg.close()
        await b.close()
    print('FAILS', len(fails))
    for f in fails: print('  ', f)
if __name__ == "__main__": asyncio.run(main())
