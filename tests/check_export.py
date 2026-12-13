import os, sys, pathlib, subprocess, asyncio
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import SRC, TOOL, OUT
from playwright.async_api import async_playwright

# Quick check before shipping: the tool loads with no errors at desktop and phone width,
# nothing overflows sideways, and the exported theme.js (default settings) is valid JavaScript.
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ok = True
        for vw in (1440, 390):
            pg = await b.new_page(viewport={'width': vw, 'height': 900}); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.goto(TOOL); await pg.wait_for_timeout(800)
            over = await pg.evaluate('document.documentElement.scrollWidth-innerWidth')
            js = await pg.evaluate('tjs()')
            out = os.path.join(OUT, 'theme.js'); open(out, 'w', encoding='utf-8').write(js)
            r = subprocess.run(['node', '--check', out], capture_output=True, text=True)
            print(f'width {vw}: page errors {errs}, sideways overflow {over}px, theme.js syntax', 'OK' if r.returncode == 0 else r.stderr)
            ok = ok and not errs and over <= 0 and r.returncode == 0
        await b.close()
        print('ALL OK' if ok else 'PROBLEMS FOUND'); sys.exit(0 if ok else 1)
asyncio.run(main())
