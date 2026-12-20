import os, sys, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import TOOL, OUT
# Ideas taken from an old community theme (Dec 2026), rewritten for Spotify 1.2.92:
#  - Layout > Type: "Download the font" (O.ffw) for Rounded / Geometric, "Song list text" (O.tls)
#  - Layout > Panels: "Scrollbar color" (O.scc)      - Layout > Playing song: grey "now playing" icon (O.eqg)
#  - Player > Time and volume: time numbers size (O.ttz), volume bar width (O.vbw)
#  - Player > Play: fill "No background (icon only)" (O.pc='none')
# Checks: off by default (no CSS), controls exist, the preview follows each option, the exported user.css works on the
# test bed (mock Spotify page), and the font @import is the first statement of user.css.
# Usage: python tests/extras.py [path/to/index.html]
import asyncio
from tbh import open_tb, DEFAULT_COLORS
# Spicetify also defines --spice-rgb-<name> ("r,g,b") for every color.ini colour; the plain test bed colours don't.
RGB_COLORS = DEFAULT_COLORS[:-1] + ';--spice-rgb-button:29,185,84;--spice-rgb-text:255,255,255}'
from playwright.async_api import async_playwright
tool_url = pathlib.Path(sys.argv[1]).resolve().as_uri() if len(sys.argv) > 1 else TOOL
MARKS = ['Song list text', 'Scrollbar color', 'now playing" icon', 'Time numbers', 'Volume bar width', '@import', 'fonts.googleapis']
PV = '''()=>{const pv=document.querySelector('.pv'),cs=e=>getComputedStyle(e),row=pv.querySelector('.pv-row:not(.h)'),bar=pv.querySelector('.pv-ctl .pp');
 return {row:parseFloat(cs(row).fontSize),base:parseFloat(cs(row.parentElement).fontSize),eq:cs(pv.querySelector('.eq')).filter,tm:cs(pv.querySelector('.pv-ctl .tm')).fontSize,
   vol:Math.round(pv.querySelector('.sl.vl').getBoundingClientRect().width),ppbg:cs(bar).backgroundColor,ppsvg:Math.round(bar.querySelector('svg').getBoundingClientRect().width),
   sc:cs(pv.querySelector('.pv-main')).scrollbarColor,ff:cs(pv).getPropertyValue('--ff'),link:(document.getElementById('webf')||{}).href||'',view:pv.dataset.view}}'''
TB = '''()=>{const cs=e=>e?getComputedStyle(e):null,q=s=>document.querySelector(s);
 const h=document.createElement('div');h.className='os-scrollbar-handle';h.style.cssText='width:8px;height:40px';document.body.appendChild(h);
 const sheet=q('#user-css').sheet,pp=q('[data-testid="control-button-playpause"]');
 return {title:cs(q('.main-trackList-rowTitle')).fontSize,sub:cs(q('.main-trackList-rowSubTitle a')).fontSize,col:cs(q('.main-trackList-rowSectionVariable span, .main-trackList-rowSectionVariable div')).fontSize,
   icon:cs(q('.main-trackList-playingIcon')).filter,time:cs(q('.playback-bar__progress-time-elapsed')).fontSize,vol:Math.round(q('.volume-bar').getBoundingClientRect().width),
   ppbg:cs(pp).backgroundColor,handle:cs(h).backgroundColor,radius:cs(h).borderRadius,first:sheet.cssRules[0]&&sheet.cssRules[0].constructor.name,
   firstHref:sheet.cssRules[0]&&sheet.cssRules[0].href}}'''
async def main():
    fails = []
    def check(ok, what, *info):
        print(('ok   ' if ok else 'FAIL ') + what, *[str(i)[:170] for i in info])
        if not ok: fails.append((what,) + info)
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={'width': 1440, 'height': 1000})
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
        await pg.add_init_script("try{localStorage.setItem('sm-agreed-2','1')}catch(e){}")
        await pg.goto(tool_url); await pg.wait_for_timeout(700)
        ev = pg.evaluate
        css0 = await ev('css(0)')
        check(not [m for m in MARKS if m in css0] and not await ev("!!document.getElementById('webf')"), 'all new options are off by default (no CSS, no font download)', [m for m in MARKS if m in css0])
        check(await ev("['ffw','tls','scc','eqg','ttz','vbw'].every(k=>document.querySelector('[data-o=\"'+k+'\"]'))&&!!document.querySelector('#o_pc option[value=\"none\"]')"), 'every new control is in the page')
        base = await ev(PV)
        # changing "Song list text" through its control switches the preview to a playlist (rows only show there)
        await ev("openHome&&openHome()"); await pg.wait_for_timeout(100)
        await ev("const e=document.querySelector('[data-o=\"tls\"]');e.value='xl';e.dispatchEvent(new Event('input',{bubbles:true}))"); await pg.wait_for_timeout(300)
        v = await ev(PV)
        check(v['view'] == 'playlist', 'Song list text opens the playlist page in the preview', v['view'])
        check(abs(v['row'] / v['base'] - 1.125) < 0.01, 'preview: song list text is larger', v['row'], v['base'])
        await ev("O.eqg=1;O.ttz=14;O.vbw=180;O.pc='none';O.scc='button';O.ff='geo';O.ffw=1;setOpts();paint()"); await pg.wait_for_timeout(300)
        v = await ev(PV)
        check('grayscale(1)' in v['eq'], 'preview: grey playing icon', v['eq'])
        check(v['tm'] == '14px', 'preview: time numbers size', v['tm'])
        check(v['vol'] == round(180 * .72) and v['vol'] > base['vol'], 'preview: wider volume bar', v['vol'], base['vol'])
        check(v['ppbg'] == 'rgba(0, 0, 0, 0)' and v['ppsvg'] > base['ppsvg'], 'preview: play button without its circle, bigger icon', v['ppbg'], v['ppsvg'], base['ppsvg'])
        btn = await ev("getComputedStyle(document.querySelector('.pv')).getPropertyValue('--spice-button').trim()")
        check(v['sc'] != base['sc'], 'preview: scrollbar color follows the choice', v['sc'], base['sc'], btn)
        check('Montserrat' in v['link'] and 'Montserrat' in v['ff'], 'preview: the downloaded font is loaded and used', v['link'], v['ff'])
        css = await ev('css(0)'); js = await ev('tjs()')
        lines = [l for l in css.split('\n') if l.strip()]
        first_rule = next(i for i, l in enumerate(lines) if not l.lstrip().startswith('/*'))
        check(lines[first_rule].startswith('@import url("https://fonts.googleapis.com/css2?family=Montserrat'), 'user.css: the font @import is the first statement', lines[first_rule][:90])
        check(all(m in css for m in MARKS), 'user.css has every new section', [m for m in MARKS if m not in css])
        # settings survive a save + import, including the new "No background" choice
        saved = await ev('settingsJson()'); st = await ev(f"cleanSettings({saved})")
        check(not st['skipped'] and st['st']['o']['pc'] == 'none' and st['st']['o']['tls'] == 'xl', 'saved settings import again with the new options', st['skipped'])
        # on the test bed (mock Spotify page)
        tb = await open_tb(b, css, js, {'names': 'mapped', 'nav': 'grid', 'apps': 'hist', 'route': '/playlist/p1'}, width=1360, colors=RGB_COLORS)
        await tb.wait_for_timeout(900)
        t = await tb.evaluate(TB)
        check(t['title'] == '18px' and t['sub'] == '16px' and t['col'] == '16px', 'Spotify: song titles 18px, artists and columns 16px', t['title'], t['sub'], t['col'])
        check('grayscale(1)' in t['icon'], 'Spotify: playing icon is grey', t['icon'])
        check(t['time'] == '14px', 'Spotify: time numbers 14px', t['time'])
        check(abs(t['vol'] - 180) <= 1, 'Spotify: volume bar 180px wide', t['vol'])
        check(t['ppbg'] == 'rgba(0, 0, 0, 0)', 'Spotify: play button has no background', t['ppbg'])
        check(t['handle'].startswith('rgba(29, 185, 84, 0.7') and t['radius'] == '8px', 'Spotify: scrollbar handle in the button color, rounded', t['handle'], t['radius'])
        check(t['first'] == 'CSSImportRule' and 'Montserrat' in (t['firstHref'] or ''), 'Spotify: the browser reads the font @import (it is first)', t['first'], t['firstHref'])
        check(not tb.errs, 'test bed: no page errors', tb.errs)
        await tb.close()
        # turning the font download off removes the extra stylesheet again
        await ev("O.ffw=0;setOpts();paint()"); await pg.wait_for_timeout(200)
        check(not await ev("!!document.getElementById('webf')") and '@import' not in await ev('css(0)'), 'font download off: no stylesheet link, no @import')
        await pg.screenshot(path=os.path.join(OUT, 'extras.png'))
        check(not errs, 'tool: no page errors', errs)
        await b.close()
    print('FAILS', len(fails))
    sys.exit(1 if fails else 0)
asyncio.run(main())
