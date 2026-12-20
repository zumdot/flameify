import os, sys, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import TOOL, OUT
# User requests (Dec 2026), on mock pages:
#  - removed: Player > Sliders "Style" (O.st) and Layout "Library" (O.lc)
#  - title sizes: Spotify sets the size on the h1 inside the title box; ours now reaches it, only when "Set my own size" is on,
#    and the preview shows titles at half size (it is a half-size Spotify)
#  - Glass > Now Playing view at 0%: gradients and ::before/::after tints are cleared too, a scrim on a picture is kept
#  - Layout > Home page: the sticky header with All / Music / Podcasts can scroll away or become smoked / frosted glass
#  - artist picture: "Show the whole picture" (height follows the picture) and, for artists without a header picture,
#    "Use their profile photo"
#  - Background Studio: particle shapes (dots, snowflakes, starlight) and rain with a direction
# Usage: python tests/batch5.py [path/to/index.html]
import asyncio
from tbh import open_tb
from playwright.async_api import async_playwright
tool_url = pathlib.Path(sys.argv[1]).resolve().as_uri() if len(sys.argv) > 1 else TOOL
BASE = {'names': 'mapped', 'nav': 'grid', 'apps': 'hist'}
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
        async def setp(js, wait=250):
            await ev(js + ";setOpts();paint()"); await pg.wait_for_timeout(wait)
        async def tb(cfg, wait=900, colors=None):
            css = await ev('css(0)'); js = await ev('tjs()')
            kw = {'width': 1360}
            if colors: kw['colors'] = colors
            t = await open_tb(b, css, js, dict(BASE, **cfg), **kw); await t.wait_for_timeout(wait); return t

        # ---- removed options
        gone = await ev("[!!document.querySelector('[data-o=\"st\"],[data-o=\"lc\"]'),'st' in O,'lc' in O,[...document.querySelectorAll('#controls .sec')].some(x=>x.textContent.trim()==='Library')]")
        check(gone == [False, False, False, False], 'Sliders "Style" and Layout "Library" are gone', gone)

        # ---- title sizes
        css0 = await ev('css(0)')
        check('entityHeader-title' not in css0.split('/* Artist page')[0] or 'font-size' not in [l for l in css0.split('\n') if 'entityHeader-title' in l and 'artist' not in l][0:1] , 'default: no title size rule (Spotify keeps its own size)')
        pv = await ev("[getComputedStyle(document.querySelector('.pv')).getPropertyValue('--ts'),getComputedStyle(document.querySelector('.pv')).getPropertyValue('--ats')]")
        check(pv == ['48px', '48px'], 'preview: titles at half of Spotify’s ~96px by default', pv)
        await setp("O.tsOn=1;O.ts=60;O.atsOn=1;O.ats=110")
        pv = await ev("[getComputedStyle(document.querySelector('.pv')).getPropertyValue('--ts'),getComputedStyle(document.querySelector('.pv')).getPropertyValue('--ats')]")
        check(pv == ['30px', '55px'], 'preview: own sizes shown at half size', pv)
        t = await tb({'route': '/playlist/p1'})
        fs = await t.evaluate("getComputedStyle(document.querySelector('.main-entityHeader-title h1')).fontSize")
        check(fs == '60px', 'Spotify: playlist title h1 gets the size (it ignored it before)', fs); await t.close()
        t = await tb({'route': '/artist/a1'})
        fs = await t.evaluate("getComputedStyle(document.querySelector('.main-entityHeader-title h1')).fontSize")
        check(60 < float(fs[:-2]) <= 110, 'Spotify: artist name uses the artist setting (110 px at most, smaller in a narrow window), not the playlist one', fs); await t.close()
        await setp("O.tsOn=0;O.ts=96;O.atsOn=0;O.ats=96")

        # ---- Now Playing view at 0%
        await setp("O.gl=1;O.gpn=0")
        t = await tb({'route': '/'}, 1500)
        n = await t.evaluate("""[getComputedStyle(document.querySelector('.tb-npv'),'::before').backgroundImage,getComputedStyle(document.querySelector('.tb-npvGrad')).backgroundImage,
          getComputedStyle(document.querySelector('.tb-aboutPic'),'::after').backgroundImage,getComputedStyle(document.querySelector('.tb-credits')).backgroundColor]""")
        check(n[0] == 'none' and n[1] == 'none', 'Now Playing view at 0%: the tint gradients are cleared (::before and own layer)', n[:2])
        check('gradient' in n[2], 'the shade on the "About the artist" picture stays (text readable)', n[2])
        check(n[3] == 'rgba(0, 0, 0, 0)', 'grey boxes still cleared', n[3]); await t.close()
        await setp("O.gpn=30")
        t = await tb({'route': '/'}, 1500)
        n = await t.evaluate("getComputedStyle(document.querySelector('.tb-npvGrad')).backgroundImage")
        check('gradient' in n, 'Now Playing view above 0%: tint left alone', n); await t.close()
        await setp("O.gl=0;O.gpn=30")

        # ---- Home header
        await ev("openArtist&&openArtist('Kasen')"); await pg.wait_for_timeout(100)
        await ev("const e=document.querySelector('[data-o=\"hmh\"]');e.value='away';e.dispatchEvent(new Event('input',{bubbles:true}))"); await pg.wait_for_timeout(300)
        v = await ev("[document.querySelector('.pv').dataset.view,getComputedStyle(document.querySelector('.pv-hchips')).position]")
        check(v == ['home', 'relative'], 'preview: changing the Home header opens Home; "leave it behind" is not sticky', v)
        for mode, want in (('away', None), ('smoked', 'rgba(0, 0, 0, 0.45)'), ('frosted', 'rgba(255, 255, 255, 0.14)')):
            await setp(f"O.hmh='{mode}'")
            t = await tb({'route': '/'}, 1300)
            h = await t.evaluate("""(()=>{const e=document.querySelector('.tb-homeHead'),c=getComputedStyle(e);return [e.hasAttribute('data-sm-home-head'),c.position,c.backgroundColor,c.backdropFilter,getComputedStyle(document.querySelector('.tb-homeBg')).backgroundColor,smDebug().homeHead]})()""")
            if mode == 'away':
                check(h[0] and h[1] == 'relative' and h[2] == 'rgba(0, 0, 0, 0)' and h[4] == 'rgba(0, 0, 0, 0)', 'Spotify: Home header left behind, its solid colors cleared', h)
            else:
                check(h[0] and h[1] == 'sticky' and h[2] == want and 'blur' in h[3] and h[4] == 'rgba(0, 0, 0, 0)', f'Spotify: Home header {mode} glass, solid colors cleared', h)
            check(not t.errs, f'test bed ({mode}): no page errors', t.errs); await t.close()
        await setp("O.hmh='spotify'")
        t = await tb({'route': '/'}, 1300)
        h = await t.evaluate("[document.querySelectorAll('[data-sm-home-head],[data-sm-home-bg]').length,getComputedStyle(document.querySelector('.tb-homeHead')).backgroundColor]")
        check(h == [0, 'rgb(30, 30, 30)'], 'Spotify’s own: Home header untouched', h); await t.close()

        # ---- artist picture
        t = await tb({'route': '/artist/a1', 'hero': 'noheader'}, 3200)
        a = await t.evaluate("""(()=>{const o=document.querySelector('[data-sm-art-own]'),r=o&&o.getBoundingClientRect(),f=document.querySelector('.tb-ownAvatar img');
          return [!!o,o&&o.style.backgroundImage.indexOf(f.getAttribute('src').slice(0,30))>0,r&&Math.round(r.height),document.documentElement.hasAttribute('data-sm-art-photo'),
            getComputedStyle(document.querySelector('.tb-band')).backgroundColor,o&&!!o.closest('.under-main-view'),smDebug().errors]})()""")
        check(a[0] and a[1] and a[2] and a[2] > 150 and a[3], 'artist without a header picture: their profile photo is shown behind the page', a)
        check(a[4] in ('rgba(0, 0, 0, 0)', 'transparent') or a[4].startswith('rgba(0, 0, 0, 0)'), 'the grey band over it is cleared', a[4])
        check(a[5] and not a[6], 'photo placed in Spotify’s picture layer, no theme.js errors', a[5], a[6])
        await t.evaluate("TB.go&&TB.go('/artist/a2',true)"); await t.wait_for_timeout(600)
        a2 = await t.evaluate("[document.querySelectorAll('[data-sm-art-own]').length,(document.querySelector('[data-sm-art-own]')||{}).getAttribute&&document.querySelector('[data-sm-art-own]').getAttribute('data-sm-art-own')]")
        check(a2[0] <= 1 and (a2[0] == 0 or a2[1] == '/artist/a2'), 'another artist: the old photo is not reused', a2); await t.close()
        t = await tb({'route': '/artist/a1', 'hero': 'late'}, 3200)
        a = await t.evaluate("[document.querySelectorAll('[data-sm-art-own]').length,!!document.querySelector('[data-sm-art-pic]'),document.documentElement.hasAttribute('data-sm-art-photo')]")
        check(a == [0, True, False], 'a header picture that loads late wins (no profile photo added)', a); await t.close()
        t = await tb({'route': '/artist/a1', 'hero': 'classic'}, 2200)
        a = await t.evaluate("""(()=>{const h=getComputedStyle(document.documentElement).getPropertyValue('--sm-art-h'),p=document.querySelector('[data-sm-art-pic]');return [h,p&&Math.round(p.getBoundingClientRect().height),p&&getComputedStyle(p).backgroundSize]})()""")
        check(a[0] and a[1] and abs(int(a[0].strip()[:-2]) - a[1]) <= 2, 'whole picture: the picture gets the height of its own shape', a); await t.close()
        await setp("O.aph='spotify';O.afit='fill'")
        t = await tb({'route': '/artist/a1', 'hero': 'noheader'}, 3200)
        a = await t.evaluate("[document.querySelectorAll('[data-sm-art-own]').length,getComputedStyle(document.documentElement).getPropertyValue('--sm-art-h')]")
        check(a == [0, ''], 'Spotify’s own / fill: no photo added, no measured height', a); await t.close()
        await ev("const e=document.querySelector('[data-o=\"aph\"]');e.value='photo';e.dispatchEvent(new Event('input',{bubbles:true}))"); await pg.wait_for_timeout(300)
        v = await ev("[document.querySelector('.pv').dataset.view,document.querySelector('.pv-aname').textContent,getComputedStyle(document.querySelector('.pv-ahero.nob .pv-aimg')).display,getComputedStyle(document.querySelector('.pv-aface')).display]")
        check(v == ['artist', 'Nova Reyes', 'block', 'none'], 'preview: the option opens an artist without a header picture and shows the photo (small photo hidden, like in Spotify)', v)
        # Header picture > "Small round photo next to the name" (O.ahs 'small', every artist; replaced aph 'beside')
        await ev("const e=document.querySelector('[data-o=\"ahs\"]');e.value='small';e.dispatchEvent(new Event('input',{bubbles:true}))"); await pg.wait_for_timeout(300)
        PF = "[getComputedStyle(document.querySelector('.pv-ahero .pv-aimg')).display,Math.round(document.querySelector('.pv-aface').getBoundingClientRect().width),getComputedStyle(document.querySelector('.pv-aface')).borderRadius]"
        v = await ev(PF)
        c = await ev('css(0)')
        check(v[0] == 'none' and v[1] >= 100 and v[2] == '50%' and 'imageContainerWrapper::before' in c and 'var(--sm-art-face' in c and 'main-entityHeader-imageContainer :is(.main-entityHeader-image, img) { width: 100% !important; height: 100% !important; border-radius: 50%' in c, 'small round photo: preview (no header picture) and user.css', v)
        await ev("openArtist('Juno Vale')"); await pg.wait_for_timeout(300)
        v2 = await ev(PF + ".concat([!!document.querySelector('.pv-ahero.nob')])")
        check(v2[0] == 'none' and v2[1] >= 100 and v2[2] == '50%', 'small round photo: preview, artist WITH a header picture too', v2)
        check('"face":true' in await ev('tjs()'), 'theme.js is told to fetch the photo')
        t = await tb({'route': '/artist/a1', 'hero': 'noheader'}, 2500)
        a = await t.evaluate("[document.querySelectorAll('[data-sm-art-own]').length,document.documentElement.hasAttribute('data-sm-art-photo')]")
        check(a == [0, False] and not t.errs, 'small round photo: no big photo added, no errors', a, t.errs); await t.close()
        st = await ev("cleanSettings({app:'flameify',options:{aph:'beside',ahs:'banner'}}).st.o")
        check(st['ahs'] == 'small' and st['aph'] == 'photo', 'old "beside" settings open as the small round photo', st['ahs'], st['aph'])
        await ev("const e=document.querySelector('[data-o=\"ahs\"]');e.value='banner';e.dispatchEvent(new Event('input',{bubbles:true}))"); await pg.wait_for_timeout(300)
        await setp("O.afit='whole'")

        # ---- snow shapes and rain
        await setp("O.gl=1;O.wall='Aurora';O.bgFs=1;O.bgFsh='flakes'", 400)
        c = await ev('css(0)'); sn = await ev("getComputedStyle(document.querySelector('.pv-bgs>b>i')).backgroundImage")
        check('data:image/svg+xml' in c and 'stroke' in c.split('[data-sm-bg-snow] > b:nth-child(1) > i')[1][:4000] and 'svg' in sn, 'snowflakes: drawn as SVG tiles in user.css and the preview')
        await setp("O.bgFsh='starlight'", 400)
        c = await ev('css(0)')
        check('linearGradient' in c.split('[data-sm-bg-snow] > b:nth-child(1) > i')[1][:6000], 'starlight (took over the old stars): drawn as SVG tiles')
        await setp("O.bgFsh='dots';O.bgNr=1;O.bgNd=20", 400)
        c = await ev('css(0)')
        check('radial-gradient(circle at' in c and '[data-sm-bg-rain]' in c and 'rotate(-20deg)' in c and '@keyframes sm-rain-3' in c, 'rain in user.css: three layers, turned for the direction', [x for x in ('[data-sm-bg-rain]', 'rotate(-20deg)') if x not in c])
        r = await ev("(()=>{const e=document.querySelector('.pv-bgr');return [getComputedStyle(e).display,getComputedStyle(e).transform,getComputedStyle(e.firstElementChild).animationName]})()")
        check(r[0] == 'block' and r[1] != 'none' and r[2] == 'pva-rain-1', 'preview: rain shows, turned, moving', r)
        await setp("O.bgNd=-30", 300)
        r2 = await ev("getComputedStyle(document.querySelector('.pv-bgr')).transform")
        check(r2 != r[1], 'preview: changing the direction turns the rain', r2)
        t = await tb({'route': '/'}, 1200, colors=None)
        rn = await t.evaluate("(()=>{const e=document.querySelector('[data-sm-bg-rain]');return e?[e.children.length,getComputedStyle(e).transform,getComputedStyle(e.firstElementChild).animationName,smDebug().studio]:null})()")
        check(rn and rn[0] == 3 and rn[1] != 'none' and rn[2] == 'sm-rain-1' and rn[3].get('rain'), 'Spotify: theme.js adds the rain layers, they move and are turned', rn)
        check(not t.errs, 'test bed: no page errors', t.errs); await t.close()
        saved = await ev('settingsJson()'); st = await ev(f"cleanSettings({saved})")
        check(not st['skipped'], 'saved settings with the new options import again', st['skipped'])
        await pg.screenshot(path=os.path.join(OUT, 'batch5.png'))
        check(not errs, 'tool: no page errors', errs)
        await b.close()
    print('FAILS', len(fails))
    sys.exit(1 if fails else 0)
asyncio.run(main())
