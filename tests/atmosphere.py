import os, sys, json, asyncio
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import TOOL, OUT
from tbh import open_tb
from playwright.async_api import async_playwright
# Atmosphere (Background Studio > Atmosphere and Rain): every particle and rain style can be picked, customised, switched
# off and exported; the export only animates transform / opacity, never blocks clicks, pauses for "less motion", and old
# Snow / Rain settings keep their look. Run: python tests/atmosphere.py
FAILS = []
def check(ok, what, *info):
    print('ok  ' if ok else 'FAIL', what, *[str(x)[:300] for x in info])
    if not ok: FAILS.append(what)
CFG = {'names': 'mapped', 'nav': 'grid', 'apps': 'hist', 'route': '/'}
RESET = "Object.assign(O,JSON.parse(JSON.stringify(ODEF)));O.gl=1;O.wall='Aurora';"
# what each style's export must hold, so a style is never just a renamed copy of another
KIND = {'starlight': ['translateX(220px)', '-atm-tw', 'linearGradient', 'feGaussianBlur'], 'firefly': ['-atm-wa', '-atm-tw', 'translate(220px, -220px)'],
        'petals': ['radialGradient', 'scale(', 'feGaussianBlur'], 'leaves': ['rotate('], 'embers': ['translateY(-220px)', '-atm-tw', 'ellipse'],
        'fog': ['translateX(220px)', '-atm-tw', 'ellipse', 'feGaussianBlur'], 'dots': ['radial-gradient(circle at'], 'flakes': ['stroke-linecap', 'stroke-linejoin']}
RKIND = {'neon': ['-rain-glow', 'feGaussianBlur'], 'storm': ['rotate(-37deg)'], 'classic': []}
# styles merged away in Dec 2026, and the style an old settings file with them now opens with
ALIAS = {'soft': 'dots', 'dust': 'dots', 'bubbles': 'dots', 'ice': 'flakes', 'sparkle': 'starlight', 'starfield': 'starlight', 'stars': 'starlight', 'float': 'firefly'}
RALIAS = {'fine': 'classic', 'drizzle': 'classic', 'heavy': 'storm', 'diagonal': 'storm', 'drops': 'classic', 'glass': 'classic'}
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={'width': 1600, 'height': 1000}); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
        await pg.add_init_script("try{localStorage.setItem('sm-agreed-2','1')}catch(e){}")
        await pg.goto(TOOL); await pg.wait_for_timeout(800)
        ev = pg.evaluate
        keys = await ev("Object.keys(ATM)"); rkeys = await ev("Object.keys(RAIN)")
        check(keys == ['dots', 'flakes', 'starlight', 'firefly', 'petals', 'leaves', 'embers', 'fog'] and rkeys == ['classic', 'storm', 'neon'], 'styles: 8 particle styles, 3 rain styles (look-alikes merged, Rain on glass removed)', keys, rkeys)
        await ev("document.querySelectorAll('#seg button').forEach(b=>{if(/Background/.test(b.textContent))b.click()})")
        subs = await ev("[...document.querySelectorAll('#subseg [data-sub]')].map(b=>b.textContent)")
        check('Atmosphere' in subs and 'Rain' in subs and 'Snow' not in subs, 'Background Studio: Snow is now Atmosphere, Rain stays', subs)
        await ev("[...document.querySelectorAll('#subseg [data-sub]')].find(b=>b.textContent==='Atmosphere').click()")
        icons = await ev("[...document.querySelectorAll('[data-atm]>span,[data-rain]>span')].filter(s=>/svg/.test(getComputedStyle(s).backgroundImage)).length")
        check(icons == 11, 'every style button has its picture', icons)

        # ---- particles: pick each style by its button, check preview + export + test bed
        seen = set()
        for k in keys:
            await ev(RESET + "O.bgFs=0;setOpts();paint()")
            await ev("k=>{[...document.querySelectorAll('#subseg [data-sub]')].find(b=>b.textContent==='Atmosphere').click()}", k)
            await pg.click('[data-atm="%s"]' % k); await pg.wait_for_timeout(250)
            st = await ev("[O.bgFs,O.bgFsh,O.bgFsc,document.querySelector('#pv').dataset.bgs,document.querySelector('[data-atm=\"'+O.bgFsh+'\"]').getAttribute('aria-pressed'),document.querySelector('#o_bgFsh').value]")
            ok = st[0] == 1 and st[1] == k and 'snow' in st[3] and st[4] == 'true' and st[5] == k
            css = await ev('css(0)')
            part = '\n'.join(l for l in css.split('\n') if 'sm-bg-snow' in l or '@keyframes sm-snow' in l or 'sm-sway' in l or 'sm-atm' in l)
            ok = ok and all(x in part for x in KIND.get(k, []))
            sig = ''.join(sorted(set(x for x in ['radial', 'polygon', 'ellipse', 'stroke', 'blur', 'tw', 'wa', 'up', 'glide'] if {'radial': 'radial-gradient' in part, 'polygon': 'polygon' in part, 'ellipse': 'ellipse' in part, 'stroke': 'stroke%3D' in part or "stroke='" in part, 'blur': 'feGaussianBlur' in part, 'tw': 'atm-tw' in part, 'wa': 'atm-wa' in part, 'up': 'translateY(-' in part, 'glide': 'translateX(220px)' in part}[x])))
            seen.add(part)
            # preview only animates transform / opacity, and the preview CSS is the export's, scoped
            an = await ev("[...document.querySelectorAll('.pv-bgs *')].flatMap(e=>e.getAnimations().flatMap(a=>Object.keys(a.effect.getKeyframes().reduce((m,f)=>Object.assign(m,f),{})).filter(x=>!['offset','easing','composite','computedOffset'].includes(x))))")
            ok = ok and an and set(an) <= {'transform', 'opacity'}
            kf = [x.split(' ')[0] for x in css.split('@keyframes ')[1:] if 'snow' in x or 'sway' in x or 'atm' in x]
            ok = ok and len(kf) == len(set(kf)) and all(n.startswith('sm-') for n in kf)
            check(ok, 'particles "%s": button turns it on, preview + export, only transform/opacity, unique sm- keyframes' % k, st[:3], an and sorted(set(an)), [x for x in KIND.get(k, []) if x not in part], kf)
        check(len(seen) == len(keys), 'every particle style exports different CSS', len(seen))

        # ---- customise: every control reaches the export
        await ev(RESET + "O.bgFs=1;O.bgFsh='embers';setOpts();paint()"); base = await ev('css(0)')
        for js, what, want in [("O.bgFsa=100", 'amount', None), ("O.bgFss=100", 'speed', None), ("O.bgFsz=8", 'size', None), ("O.bgFso=40", 'opacity', 'opacity: 0.4'),
                               ("O.bgFsb=3", 'blur', "stdDeviation%3D'3'"), ("O.bgFsc='#00ff00'", 'color', '00ff00'), ("O.bgFd=20", 'direction', 'rotate(-20deg)')]:
            await ev(RESET + "O.bgFs=1;O.bgFsh='embers';" + js + ";setOpts();paint()"); c = await ev('css(0)')
            check(c != base and (want is None or want in c), 'particles: %s changes the export' % what, want)
        await ev(RESET + "O.bgFs=1;O.bgFsh='firefly';O.bgFd=25;setOpts();paint()"); c = await ev('css(0)')
        hid = await ev("[document.querySelector('#o_bgFd').closest('.field').hidden]")
        check(hid == [True] and 'rotate(-25deg)' not in c, 'styles that wander (fireflies, starlight, fog) hide Direction and ignore it', hid)
        # suggested color: taken with the style, unless you picked your own
        await ev(RESET + "O.bgFs=1;O.bgFsh='dots';setOpts();paint()"); await pg.click('[data-atm="embers"]'); c1 = await ev("O.bgFsc")
        await ev("O.bgFsc='#123456';setOpts();paint()"); await pg.click('[data-atm="petals"]'); c2 = await ev("O.bgFsc")
        check(c1 == '#ff7a2f' and c2 == '#123456', 'picking a style takes its color, but keeps a color you chose', c1, c2)
        # off: nothing in the export
        await ev("O.bgFs=0;setOpts();paint()"); c = await ev('css(0)')
        check('sm-bg-snow' not in c and 'snow' not in await ev("document.querySelector('#pv').dataset.bgs"), 'particles off: gone from the export and the preview')

        # ---- rain styles
        rseen = set()
        for k in rkeys:
            await ev(RESET + "O.bgNr=0;setOpts();paint()")
            await ev("[...document.querySelectorAll('#subseg [data-sub]')].find(b=>b.textContent==='Rain').click()")
            await pg.click('[data-rain="%s"]' % k); await pg.wait_for_timeout(250)
            st = await ev("[O.bgNr,O.bgNk,document.querySelector('#pv').dataset.bgs,document.querySelector('#o_bgNd').closest('.field').hidden]")
            css = await ev('css(0)'); part = '\n'.join(l for l in css.split('\n') if 'rain' in l)
            rseen.add(part)
            an = await ev("[...document.querySelectorAll('.pv-bgr *')].flatMap(e=>e.getAnimations().flatMap(a=>Object.keys(a.effect.getKeyframes().reduce((m,f)=>Object.assign(m,f),{})).filter(x=>!['offset','easing','composite','computedOffset'].includes(x))))")
            ok = st[0] == 1 and st[1] == k and 'rain' in st[2] and st[3] == False and all(x in part for x in RKIND[k]) and an and set(an) <= {'transform', 'opacity'}
            check(ok, 'rain "%s": button turns it on, preview + export' % k, st, [x for x in RKIND[k] if x not in part], sorted(set(an or [])))
        check(len(rseen) == len(rkeys), 'every rain style exports different CSS', len(rseen))
        for js, what, want in [("O.bgNz=200", 'size', "width%3D'3.2'"), ("O.bgNo=50", 'opacity', 'opacity: 0.5'), ("O.bgNb=2", 'blur', "stdDeviation%3D'2'")]:
            await ev(RESET + "O.bgNr=1;" + js + ";setOpts();paint()"); c = await ev('css(0)')
            check(want in c, 'rain: %s reaches the export' % what, want)

        # ---- old settings: a file from before (no new keys) keeps its look
        old = {'app': 'flameify', 'version': 1, 'options': {'gl': 1, 'wall': 'Aurora', 'bgFs': 1, 'bgFsh': 'flakes', 'bgFsc': '#ffffff', 'bgFsa': 60, 'bgNr': 1, 'bgNd': 20}}
        r = await ev("j=>{const r=cleanSettings(j);return [r.skipped,r.st.o.bgFso,r.st.o.bgFsb,r.st.o.bgNk,r.st.o.bgNz,r.st.o.bgNo,r.st.o.bgNb]}", old)
        check(r == [[], 100, 0, 'classic', 100, 100, 0], 'old settings: no warnings, new options at their defaults', r)
        # settings with a style that was merged: opens with the closest style left, no warning, and exports it
        for a, want in list(ALIAS.items()) + [('rain:' + k, v) for k, v in RALIAS.items()]:
            rain = a.startswith('rain:'); key = a[5:] if rain else a
            j = {'app': 'flameify', 'version': 1, 'options': {'gl': 1, 'bgFs': 1, 'bgNr': 1, ('bgNk' if rain else 'bgFsh'): key}}
            r = await ev("j=>{const r=cleanSettings(j);return [r.skipped,r.st.o.bgFsh,r.st.o.bgNk]}", j)
            check(r[0] == [] and r[2 if rain else 1] == want, 'old style "%s" opens as "%s"' % (key, want), r)
        await ev(RESET + "O.bgNr=1;O.bgNk='neon';O.bgNz=150;O.bgFs=1;O.bgFsh='leaves';O.bgFso=70;setOpts();paint()")
        saved = await ev('settingsJson()'); back = await ev("s=>{const r=cleanSettings(JSON.parse(s));return [r.skipped,r.st.o.bgNk,r.st.o.bgNz,r.st.o.bgFsh,r.st.o.bgFso]}", saved)
        check(back == [[], 'neon', 150, 'leaves', 70], 'save + import keeps the new settings', back)

        # ---- in the Spotify test bed: runs, moves, never blocks clicks, pauses for "less motion"
        for sty, rk in (('firefly', 'neon'), ('embers', 'classic'), ('starlight', 'storm'), ('fog', 'classic'), ('petals', 'neon')):
            await ev(RESET + "O.bgFs=1;O.bgFsh='%s';O.bgNr=1;O.bgNk='%s';setOpts();paint()" % (sty, rk))
            css = await ev('css(0)'); js = await ev('tjs()')
            n = await ev("(c=>{const s=new CSSStyleSheet();s.replaceSync(c);return s.cssRules.length})", css)
            t = await open_tb(b, css, js, CFG, width=1200); await t.wait_for_timeout(800)
            r = await t.evaluate("""() => { const s = document.querySelector('[data-sm-bg-snow]'), rn = document.querySelector('[data-sm-bg-rain]');
                const run = [...document.querySelectorAll('[data-sm-bg] *')].flatMap(e => e.getAnimations()).filter(a => a.playState === 'running').length;
                const hit = document.elementFromPoint(innerWidth / 2, innerHeight / 2); const btn = document.querySelector('[data-testid="control-button-playpause"], .main-playPauseButton-button, button');
                const br = btn.getBoundingClientRect(), top = document.elementFromPoint(br.left + br.width / 2, br.top + br.height / 2);
                return {snow: !!s && s.querySelectorAll('b > i').length, rain: !!rn && rn.children.length, run, blocks: !!(hit && hit.closest('[data-sm-bg]')), btn: !!top && (btn === top || btn.contains(top)), pe: getComputedStyle(s.closest('[data-sm-bg]')).pointerEvents, errs: smDebug().errors}; }""")
            check(r['snow'] == 3 and r['rain'] == 3 and r['run'] >= 6 and not r['blocks'] and r['btn'] and r['pe'] == 'none' and not r['errs'] and not t.errs and n > 20,
                  'test bed (%s + %s rain): layers run, clicks go through to Spotify, no errors' % (sty, rk), r, t.errs)
            await t.close()
        ctx = await b.new_context(reduced_motion='reduce'); t = await ctx.new_page()
        from tbh import build
        await ev(RESET + "O.bgFs=1;O.bgFsh='starlight';O.bgNr=1;O.bgNk='storm';setOpts();paint()")
        await t.set_content(build(await ev('css(0)'), await ev('tjs()'), CFG)); await t.wait_for_timeout(700)
        ps = await t.evaluate("[...document.querySelectorAll('[data-sm-bg-snow] *, [data-sm-bg-rain] *')].flatMap(e=>e.getAnimations().map(a=>a.playState))")
        check(ps and set(ps) == {'paused'}, 'less motion (Windows animation effects off): every particle and rain animation is paused', set(ps))
        await ctx.close()
        await ev("O.bgRm=1;setOpts();paint()"); c = await ev('css(0)')
        check('prefers-reduced-motion' not in c, '"play anyway" setting still removes the pause rule')

        # ---- the controls fit a maximized 1080p window (Background Studio card, no scrolling)
        await pg.set_viewport_size({'width': 1920, 'height': 945})
        for name in ('Atmosphere', 'Rain'):
            await ev("n=>[...document.querySelectorAll('#subseg [data-sub]')].find(b=>b.textContent===n).click()", name); await pg.wait_for_timeout(200)
            bot = await ev("Math.max(...[...document.querySelectorAll('#opts .grp:not([hidden]) *')].filter(e=>e.getClientRects().length).map(e=>e.getBoundingClientRect().bottom))")
            check(bot <= 945, '%s fits the window (bottom %d of 945 px)' % (name, bot))
        await ev("[...document.querySelectorAll('#subseg [data-sub]')].find(b=>b.textContent==='Atmosphere').click()")
        await pg.screenshot(path=os.path.join(OUT, 'atmosphere.png'))
        check(not errs, 'no page errors in Flameify', errs)
        await b.close()
    print('FAILS', len(FAILS)); sys.exit(1 if FAILS else 0)
asyncio.run(main())
