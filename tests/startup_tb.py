import os, sys, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import SRC, TOOL, OUT
# Search bar that starts as a round button (Spotify starting up / cramped bar), on the test bed.
#  1. squeezed at startup, then it gets its room back: the search must open again and the chosen layout apply
#     (before the fix the layout locked the search group at the round button's size, so it stayed a circle).
#  2. "Keep the search bar open" (sbOpen): with the bar squeezed the whole time, the search stays a full bar.
# Usage: python tests/startup_tb.py [path/to/index.html]
import asyncio
from tbh import open_tb
from playwright.async_api import async_playwright
tool_url = pathlib.Path(sys.argv[1]).resolve().as_uri() if len(sys.argv) > 1 else TOOL
# A style that squeezes the search section like Spotify's startup layout. "temp" removes it after 600 ms.
SQUEEZE = '''(()=>{const s=document.createElement('style');s.id='squeeze';s.textContent='.tb-searchInputSection{width:120px}';document.head.appendChild(s);})()'''
M = '''()=>{const R=e=>{if(!e)return null;const r=e.getBoundingClientRect();return r.width>1?{l:r.left,r:r.right,w:r.width}:null};const q=s=>document.querySelector(s);
 return {input:R(q('[data-testid=search-input]')),back:R(q('[data-tb=back]')),apps:[...document.querySelectorAll('[data-tb=app]')].map(R),right:R(q('[data-tb=rightbtn]')),collapsed:TB.collapsed,nav:(window.smDebug&&smDebug().nav)||{}}}'''
async def main():
    fails = []
    async with async_playwright() as p:
        b = await p.chromium.launch(); tool = await b.new_page(viewport={'width': 1360, 'height': 900})
        await tool.add_init_script("try{localStorage.setItem('sm-agreed-2','1')}catch(e){}")
        await tool.goto(tool_url); await tool.wait_for_timeout(700)
        cases = [('startup squeeze, layout left + apps after search', 'left', 'after', 0, 'temp'),
                 ('startup squeeze, search in the middle', 'center', 'stay', 0, 'temp'),
                 ('startup squeeze, keep open on', 'left', 'after', 1, 'temp'),
                 ('squeezed all the time, keep open on', 'left', 'after', 1, 'always'),
                 ('squeezed all the time, keep open on, search in the middle', 'center', 'stay', 1, 'always')]
        for V in ({'names': 'mapped', 'nav': 'grid', 'apps': 'own'}, {'names': 'hashed', 'nav': 'grid', 'apps': 'hist', 'menu': True}, {'names': 'mapped', 'nav': 'innerabs', 'apps': 'own'}):
            for name, sbx, app, keep, sq in cases:
                await tool.evaluate(f"O.sbx='{sbx}';O.app='{app}';O.sbOpen={keep};O.sbwOn=0;setOpts();paint()")
                css = await tool.evaluate('css(0)'); js = await tool.evaluate('tjs()')
                # the squeeze is in place before theme.js runs its first pass
                pg = await open_tb(b, css.replace('/* Top bar arrangement', '.tb-searchInputSection{width:120px}\n/* Top bar arrangement') if sq else css, js, dict(V, route='/'), width=1200)
                if sq == 'temp':
                    await pg.wait_for_timeout(150)
                    await pg.evaluate("[...document.querySelectorAll('style')].forEach(s=>{s.textContent=s.textContent.replace('.tb-searchInputSection{width:120px}','')})")
                await pg.wait_for_timeout(2500)
                m = await pg.evaluate(M); n = m['nav']
                tag = (V['nav'] + '/' + V['apps'], name)
                # Without the option, Spotify itself can stay round after a squeezed start (the test bed does the same with no theme),
                # so "still round" is only a failure when "Keep the search bar open" is on.
                if keep and (m['collapsed'] or not m['input'] or m['input']['w'] < 200): fails.append((tag, 'search still round or small', m['input'] and round(m['input']['w']), m['collapsed']))
                if sbx != 'center' and not n.get('on'): fails.append((tag, 'layout not applied', n.get('reason')))
                if n.get('on') and sbx == 'left' and m['input'] and m['back'] and m['input']['l'] < m['back']['r']: fails.append((tag, 'search not after the buttons'))
                if n.get('on') and app == 'after' and m['apps'] and m['input'] and min(a['l'] for a in m['apps'] if a) < m['input']['r']: fails.append((tag, 'app icons not after the search'))
                if n.get('on') and m['right'] and m['input'] and m['right']['l'] < m['input']['r']: fails.append((tag, 'right-side buttons moved left of the search'))
                errs = pg.errs + list((((await pg.evaluate('window.smDebug?smDebug():{}')) or {}).get('errors') or {}).keys())
                if errs: fails.append((tag, 'errors', errs))
                print(f"{tag[0]:14s} {name:58s} search {round(m['input']['w']) if m['input'] else 0:4d}px  round={m['collapsed']}  layout={'on' if n.get('on') else 'off ' + str(n.get('reason') or '')}")
                await pg.close()
        await b.close()
    print('FAILS', len(fails))
    for f in fails: print('  ', f)
if __name__ == "__main__": asyncio.run(main())
