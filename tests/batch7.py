import os, sys, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import TOOL, OUT
# Batch 7 (Dec 2026), on the test bed's "real 1.2.92" mode (hero r192 / r192none, v192), which copies the layout measured
# in the owner's Spotify 1.2.92 with the developer port. The same checks run in the real app with tests/live_spotify.py.
#  - artist picture: grey / blur from the first frame, "whole picture" = 7:3 of the page width (picture and header the
#    same height), the name on the picture, Spotify's zoom and colour shade switched off
#  - artist without a header picture: their photo from the header becomes the big picture, also when the playlist
#    "Banner" layout is on (it used to hide that photo, so nothing was found)
#  - Discography page (/artist/<id>/discography/all): not the artist page, no picture added, filter bar scrolls away
#  - player play button "No background" / "Clear glass": the white inner circle (Encore) is cleared, icon visible
#  - "E" badge stays readable with glass; "Song list text" reaches the 1.2.92 title class
# Usage: python tests/batch7.py [path/to/index.html]
import asyncio
from tbh import open_tb
from playwright.async_api import async_playwright
tool_url = pathlib.Path(sys.argv[1]).resolve().as_uri() if len(sys.argv) > 1 else TOOL
BASE = {'names': 'mapped', 'nav': 'grid', 'apps': 'hist', 'hero': 'r192', 'route': '/'}
USER = "O.gl=1;O.pc='none';O.afit='whole';O.aph='photo';O.ags=100;O.ablur=4;O.hsh=1;O.hl='banner';O.htb=1"

PIC = ".before-scroll-node [style*='background-image']"


async def main():
    fails = []

    def check(ok, what, *info):
        print(('ok   ' if ok else 'FAIL ') + what, *[str(i)[:190] for i in info])
        if not ok: fails.append((what,) + info)

    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={'width': 1440, 'height': 1000})
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
        await pg.add_init_script("try{localStorage.setItem('sm-agreed-2','1')}catch(e){}")
        await pg.goto(tool_url); await pg.wait_for_timeout(700)
        ev = pg.evaluate

        async def setp(js):
            await ev(js + ";setOpts();paint()"); await pg.wait_for_timeout(200)

        async def tb(cfg=None, width=1360, height=900):
            css = await ev('css(0)'); js = await ev('tjs()')
            t = await open_tb(b, css, js, dict(BASE, **(cfg or {})), width=width, height=height); await t.wait_for_timeout(700); return t

        async def go(t, path, wait=900):
            await t.evaluate("p => TB.go(p)", path); await t.wait_for_timeout(wait)

        # ---- the mock itself matches what was measured in Spotify 1.2.92
        t = await open_tb(b, '', '', dict(BASE, route='/artist/a1'), width=1360, height=900); await t.wait_for_timeout(500)
        m = await t.evaluate("""() => { const p = document.querySelector('.main-view-container > .before-scroll-node > div > div[style*="background-image"]'),
            h = document.querySelector('.main-entityHeader-container.main-entityHeader-containerFlex.main-entityHeader-withBackgroundImage'),
            cs = getComputedStyle(p);
            return {pic: !!p, head: !!h, ph: p.offsetHeight, hh: Math.round(h.getBoundingClientRect().height), vh: innerHeight,
              tf: cs.transform, pos: cs.backgroundPosition, name: !!document.querySelector('.main-entityHeader-title [data-encore-id="adaptiveTitle"]'),
              badge: !!document.querySelector('button[aria-label="Verified by Spotify"] [data-encore-id="verifiedBadge"]'),
              vp: !!document.querySelector('.main-view-container__scroll-node > [data-overlayscrollbars-viewport]'),
              inner: getComputedStyle(document.querySelector('[data-testid="control-button-playpause"] > span')).backgroundColor}; }""")
        check(m['pic'] and m['head'] and m['name'] and m['badge'] and m['vp'] and abs(m['ph'] - 0.4 * m['vh']) <= 1 and abs(m['hh'] - 0.4 * m['vh']) <= 1
              and m['tf'].startswith('matrix(1.1') and m['pos'] == '50% 15%' and m['inner'] == 'rgb(255, 255, 255)',
              'test bed: 1.2.92 layout as measured (40vh picture zoomed 1.1, adaptiveTitle, badge button, white inner circle)', m)
        await t.close()

        # ---- the owner's settings
        await setp(USER)
        t = await tb()
        log = await t.evaluate("""async () => {
            const log = []; let t0 = performance.now();
            const f = () => { const p = document.querySelector("%s"); const tt = Math.round(performance.now() - t0);
              if (p) { let fl = ''; for (let n = p; n && n !== document.body; n = n.parentElement) { const v = getComputedStyle(n).filter; if (v !== 'none') fl += v + ' '; }
                const st = fl.trim() || 'none'; if (!log.length || log[log.length - 1][1] !== st) log.push([tt, st]); }
              if (tt < 1500) requestAnimationFrame(f); };
            TB.go('/artist/a1'); t0 = performance.now(); requestAnimationFrame(f);
            await new Promise(r => setTimeout(r, 1600)); return log; }""" % PIC)
        check(bool(log) and all('grayscale' in x[1] and 'blur' in x[1] for x in log), 'artist picture is grey and blurred from its first frame', log[:3])
        sz = await t.evaluate("""() => { const p = document.querySelector("%s"), h = document.querySelector('.main-entityHeader-withBackgroundImage'),
            mv = document.querySelector('.main-view-container'), ti = document.querySelector('.main-entityHeader-title'), r = p.getBoundingClientRect(), cs = getComputedStyle(p);
            const sh = document.querySelector('.before-scroll-node .bHqdRdxo4vtOizQq');
            return {pic: Math.round(r.height), head: Math.round(h.getBoundingClientRect().height), w: Math.round(mv.getBoundingClientRect().width), ih: innerHeight,
              nameBottom: Math.round(ti.getBoundingClientRect().bottom - r.top), anim: cs.animationName, tf: cs.transform, size: cs.backgroundSize,
              shade: sh ? getComputedStyle(sh, '::after').display + '|' + getComputedStyle(sh, '::after').opacity : 'none', page: document.documentElement.getAttribute('data-sm-page')}; }""" % PIC)
        exp = max(200, min(round(sz['w'] * 3 / 7), 0.75 * sz['ih']))
        check(abs(sz['pic'] - sz['head']) <= 2 and abs(sz['pic'] - exp) <= 3, 'whole picture: picture and header the same height, 7:3 of the page width', sz)
        check(sz['nameBottom'] <= sz['pic'] and sz['size'] == 'cover', 'the name sits on the picture, picture covers its box', sz)
        check(sz['anim'] in ('none', 'sm-pic192') and 'matrix(1.1' not in sz['tf'], 'Spotify’s 1.1 zoom is off (the picture is not cut off)', sz)
        check(sz['shade'].startswith('none') or sz['shade'].endswith('|0'), 'Spotify’s colour shade over the picture is off with glass', sz)
        for wd in (900, 1920):
            t2 = await tb({'route': '/artist/a1'}, width=wd, height=1040)
            s2 = await t2.evaluate("""() => { const p = document.querySelector("%s"), h = document.querySelector('.main-entityHeader-withBackgroundImage');
                return {pic: Math.round(p.getBoundingClientRect().height), head: Math.round(h.getBoundingClientRect().height), w: Math.round(document.querySelector('.main-view-container').getBoundingClientRect().width), ih: innerHeight}; }""" % PIC)
            exp = max(200, min(round(s2['w'] * 3 / 7), 0.75 * s2['ih']))
            check(abs(s2['pic'] - s2['head']) <= 2 and abs(s2['pic'] - exp) <= 3, 'whole picture fits at window width %d' % wd, s2)
            await t2.close()
        # scrolling: the picture leaves with the page ("scrolls away")
        await t.evaluate("document.querySelector('.tb-vp').scrollTop = 300"); await t.wait_for_timeout(300)
        y = await t.evaluate("""() => { const p = document.querySelector("%s"), h = document.querySelector('.main-entityHeader-withBackgroundImage');
            return [Math.round(p.getBoundingClientRect().top), Math.round(h.getBoundingClientRect().top)]; }""" % PIC)
        check(y[0] <= y[1] + 40 and y[0] < 0, 'picture scrolls away with the page', y)
        await t.screenshot(path=os.path.join(OUT, 'b7_artist_scrolled.png'))
        await t.evaluate("document.querySelector('.tb-vp').scrollTop = 0"); await t.wait_for_timeout(200)
        await t.screenshot(path=os.path.join(OUT, 'b7_artist.png'))

        # play button, explicit badge
        pl = await t.evaluate("""() => { const b = document.querySelector('[data-testid="control-button-playpause"]'), i = b.querySelector('span'), e = document.querySelector('.x-explicit-label');
            return {btn: getComputedStyle(b).backgroundColor, inner: getComputedStyle(i).backgroundColor, icon: getComputedStyle(b.querySelector('svg')).color,
              ex: getComputedStyle(e).color, exbg: getComputedStyle(e).backgroundColor}; }""")
        check(pl['btn'] == 'rgba(0, 0, 0, 0)' and pl['inner'] == 'rgba(0, 0, 0, 0)' and pl['icon'] == 'rgb(255, 255, 255)', 'play button "No background": no circle, white icon', pl)
        check(pl['ex'] not in ('rgba(0, 0, 0, 0)', pl['exbg']), '"E" badge letter is readable with glass', pl)

        # discography
        await go(t, '/artist/a1/discography/all')
        d = await t.evaluate("""() => ({page: document.documentElement.getAttribute('data-sm-page'), own: document.querySelectorAll('[data-sm-art-own]').length,
            bar: getComputedStyle(document.querySelector('.artist-artistDiscography-topBar')).position, photo: document.documentElement.hasAttribute('data-sm-art-photo'),
            fl: getComputedStyle(document.querySelector('.before-scroll-node')).filter})""")
        check(d['page'] == 'artist-discography' and d['own'] == 0 and not d['photo'], 'Discography page: not the artist page, no picture added', d)
        check(d['bar'] == 'static', 'Discography filter bar scrolls away ("Let the column header … scroll away")', d)
        await t.close()

        # artist without a header picture, with the playlist "Banner" layout on
        t = await tb({'hero': 'r192none'})
        await go(t, '/artist/a2', 2900)
        o = await t.evaluate("""() => { const o = document.querySelector('[data-sm-art-own]'), h = document.querySelector('.main-entityHeader-container'), f = h.querySelector('img');
            return {own: !!o, inside: !!(o && o.closest('.before-scroll-node')), same: !!(o && f && o.style.backgroundImage.indexOf(f.src.slice(0, 200)) >= 0),
              h: o ? Math.round(o.getBoundingClientRect().height) : 0, head: Math.round(h.getBoundingClientRect().height), photo: document.documentElement.hasAttribute('data-sm-art-photo'),
              ic: getComputedStyle(h.querySelector('.main-entityHeader-imageContainer')).display, gs: getComputedStyle(document.querySelector('.before-scroll-node')).filter}; }""")
        check(o['own'] and o['inside'] and o['same'] and o['photo'], 'no header picture: their photo becomes the big picture (also with the Banner layout)', o)
        check(abs(o['h'] - o['head']) <= 2 and o['h'] >= 200 and o['ic'] == 'none', 'the photo fills the header; the small photo is hidden', o)
        check('grayscale' in o['gs'], 'the photo gets the same grey / blur', o)
        await t.screenshot(path=os.path.join(OUT, 'b7_noheader.png'))
        await t.close()
        # with Spotify's own picture setting, the Banner layout no longer hides the artist's photo
        await setp("O.aph='spotify'")
        t = await tb({'hero': 'r192none', 'route': '/artist/a2'})
        ic = await t.evaluate("getComputedStyle(document.querySelector('.main-entityHeader-imageContainer')).display")
        check(ic != 'none', 'playlist "Banner" layout leaves the artist’s photo alone', ic)
        await t.close()

        # ---- other play fills on the 1.2.92 button
        for pc, want in (('text', 'circle'), ('clear', 'glass'), ('none', 'none')):
            await setp("O.aph='photo';O.pc='%s'" % pc)
            t = await tb({'route': '/'})
            r = await t.evaluate("""() => { const b = document.querySelector('[data-testid="control-button-playpause"]'), i = b.querySelector('span');
                return {btn: getComputedStyle(b).backgroundColor, inner: getComputedStyle(i).backgroundColor, w: Math.round(i.getBoundingClientRect().width), bw: Math.round(b.getBoundingClientRect().width),
                  icon: getComputedStyle(b.querySelector('svg')).color}; }""")
            ok = r['inner'] == 'rgba(0, 0, 0, 0)' and abs(r['w'] - r['bw']) <= 2 and r['icon'] != r['btn']
            if want == 'none': ok = ok and r['btn'] == 'rgba(0, 0, 0, 0)'
            else: ok = ok and r['btn'] != 'rgba(0, 0, 0, 0)'
            check(ok, 'play fill "%s": only our circle, icon in contrast' % pc, r)
            await t.close()

        # ---- song list text on the 1.2.92 title class
        await setp("O.tls='xl'")
        t = await tb({'route': '/artist/a1'})
        fs = await t.evaluate("getComputedStyle(document.querySelector('.main-trackList-rowMainContentTitle')).fontSize")
        check(fs == '18px', '"Song list text" reaches the 1.2.92 title class', fs)
        await t.close()

        # ---- older layouts keep working (classic test bed hero)
        await setp("O.tls='spotify'")
        t = await tb({'hero': 'classic', 'v192': False, 'route': '/artist/a1'})
        c = await t.evaluate("({page: document.documentElement.getAttribute('data-sm-page'), errs: (TB.errors || []).length})")
        check(c['page'] == 'artist' and c['errs'] == 0, 'classic layout still works', c)
        await t.close()

        # ---- top bar "Far left": Spotify's own "..." menu spot (an empty spacer it draws over) stays free
        for pos in ('farleft', 'left', 'center'):
            await setp("O.sbx='%s'" % pos)
            t = await tb({'route': '/'}, width=1360)
            await t.wait_for_timeout(600)
            nv = await t.evaluate("""() => { const g = document.querySelector('#global-nav-bar, .Root__globalNav') || document.querySelector('[data-sm-bar]'), gr = g.getBoundingClientRect(), d = smDebug();
                const sp = document.querySelector('.main-globalNav-historyButtonsSpacer');
                const ctl = [...g.querySelectorAll('button, input')].map(b => b.getBoundingClientRect()).filter(r => r.width > 2 && r.height > 2);
                return {menu: d.navMenu || null, nav: d.nav && d.nav.on, first: Math.round(Math.min.apply(null, ctl.map(r => r.left)) - gr.left), spacer: sp ? getComputedStyle(sp).display : null}; }""")
            ok = nv['nav'] and nv['menu'] and nv['first'] >= nv['menu']['at']
            if pos == 'center': ok = not nv['nav'] and nv['spacer'] != 'none'   # Spotify's own layout, left alone
            elif pos == 'farleft': ok = ok and nv['menu']['moved'] and nv['spacer'] == 'none'
            else: ok = ok and not nv['menu']['moved'] and nv['spacer'] != 'none'
            check(ok, 'top bar "%s": Spotify’s "..." menu spot stays free' % pos, nv)
            if pos == 'farleft': await t.screenshot(path=os.path.join(OUT, 'b7_topbar_farleft.png'))
            await t.close()
        await setp("O.sbx='center'")

        # ---- preview video: autoplay blocked by the browser, and a link that is not a video
        p2 = await b.new_page(viewport={'width': 1440, 'height': 1000})
        await p2.add_init_script("""try{localStorage.setItem('sm-agreed-2','1')}catch(e){}
            const realPlay = HTMLMediaElement.prototype.play; window.__blocked = 1;
            HTMLMediaElement.prototype.play = function () { if (window.__blocked) return Promise.reject(new DOMException('blocked', 'NotAllowedError')); return realPlay.call(this); };
            document.addEventListener('pointerdown', () => { window.__blocked = 0; }, true);""")
        await p2.goto(tool_url); await p2.wait_for_timeout(700)
        await p2.evaluate("O.gl=1;O.wall='Video';O.bgVu='data:video/webm;base64,AAAA';setOpts();paint()"); await p2.wait_for_timeout(600)
        n1 = await p2.evaluate("document.querySelector('#vidnote').textContent")
        check('blocked' in n1 or 'can’t play' in n1, 'preview: says why the video does not play', n1)
        await p2.evaluate("O.bgVu='';O.vid='';setOpts();paint()")
        await p2.evaluate("""async () => { const c = document.createElement('canvas'); c.width = 64; c.height = 36; const x = c.getContext('2d'); const r = new MediaRecorder(c.captureStream(20), {mimeType: 'video/webm'}); const ch = [];
            r.ondataavailable = e => ch.push(e.data); r.start(); for (let i = 0; i < 20; i++) { x.fillStyle = 'hsl(' + i * 18 + ',80%,50%)'; x.fillRect(0, 0, 64, 36); await new Promise(q => setTimeout(q, 50)); }
            r.stop(); await new Promise(q => r.onstop = q); const u = await new Promise(q => { const f = new FileReader(); f.onload = () => q(f.result); f.readAsDataURL(new Blob(ch, {type: 'video/webm'})); });
            window.__blocked = 1; O.vid = u; O.vidInfo = 'test.webm, 0.0 MB'; setOpts(); paint(); }""")
        await p2.wait_for_timeout(500)
        before = await p2.evaluate("[document.querySelector('.pv-bgv').paused, document.querySelector('#vidnote').textContent]")
        await p2.mouse.click(30, 30); await p2.wait_for_timeout(700)
        after = await p2.evaluate("[document.querySelector('.pv-bgv').paused, document.querySelector('.pv-bgv').currentTime]")
        check(before[0] and 'Click anywhere' in before[1] and not after[0] and after[1] > 0, 'preview: autoplay blocked, starts on the first click', before, after)
        await p2.close()

        check(not errs, 'no page errors in Flameify', errs)
        await b.close()
    print('FAILS', len(fails))
    return 1 if fails else 0

sys.exit(asyncio.run(main()))
