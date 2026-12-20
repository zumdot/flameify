import os, sys, json, asyncio, pathlib, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import TOOL, OUT
# Tests the exported theme inside the REAL Spotify app, not a mock page.
#
# Needs Spotify started with its developer port:   Spotify.exe --remote-debugging-port=9222
# The theme is loaded from memory: the installed theme.js is told to stay off (window.__smLoaded), the installed user.css is
# switched off, and the new user.css / theme.js are added to the page. No file is changed. At the end Spotify reloads, which
# brings the installed theme back (so does restarting Spotify).
#
# Usage: python tests/live_spotify.py [settings.json] [--keep]
#   settings.json  start from these settings (for example a flameify-settings.json); default: Flameify's defaults + glass
#   --keep         leave the tested theme loaded at the end (until Spotify reloads or restarts)
# Without the developer port it prints "skipped" and exits 0.
import urllib.request
from playwright.async_api import async_playwright

ARGS = [a for a in sys.argv[1:] if not a.startswith('--')]
KEEP = '--keep' in sys.argv
ART_WITH = '2YRyPiW98bpkARAS4B3OQP'      # an artist with a header picture (used only to open the page)
ART_WITHOUT = '2oZ9kkYG7TCRYuOeyDUm8C'   # an artist without one


def port_open():
    try:
        urllib.request.urlopen('http://127.0.0.1:9222/json/version', timeout=2).read(); return True
    except Exception:
        return False


async def main():
    if not port_open():
        print('skipped: Spotify is not running with --remote-debugging-port=9222'); return 0
    fails = []

    def check(ok, what, *info):
        print(('ok   ' if ok else 'FAIL ') + what, *[str(i)[:200] for i in info])
        if not ok: fails.append(what)

    async with async_playwright() as p:
        # 1. build the theme in Flameify. Settings with an MP4 video are converted to WebM there, as Flameify does on import;
        #    Playwright's own Chromium can't read MP4, so that case uses Google Chrome.
        mp4 = bool(ARGS) and str(json.load(open(ARGS[0], encoding="utf-8"))).find('data:video/mp4') >= 0
        b = await (p.chromium.launch(channel='chrome') if mp4 else p.chromium.launch())
        tool = await b.new_page(viewport={'width': 1400, 'height': 950})
        await tool.add_init_script("try{localStorage.setItem('sm-agreed-2','1')}catch(e){}")
        await tool.goto(TOOL); await tool.wait_for_timeout(600)
        if ARGS:
            st = (await tool.evaluate("j=>cleanSettings(j)", json.load(open(ARGS[0], encoding="utf-8"))))["st"]
            await tool.evaluate("st=>{applyState(st)}", st)
            if mp4:
                t0 = time.time()
                await tool.evaluate("convertVid(O.vid,'video.mp4')")
                vid = await tool.evaluate("(O.vid||'').slice(0,16)")
                check(vid.startswith('data:video/webm'), 'Flameify converts the MP4 to WebM', vid, await tool.evaluate("$('#vidnote').textContent"), O_INFO := await tool.evaluate("O.vidInfo"), '%.0fs' % (time.time() - t0))
        else:
            await tool.evaluate("O.gl=1;setOpts();paint()")
        extra = os.environ.get('SM_SET', '')
        if extra: await tool.evaluate(extra + ";setOpts();paint()")
        css = await tool.evaluate('css(0)'); js = await tool.evaluate('tjs()')
        opts = await tool.evaluate("({sbx:O.sbx,amv:O.amv,afd:O.afd,pc:O.pc,tls:O.tls,hsh:O.hsh,afit:O.afit,aph:O.aph,ags:O.ags,ablur:O.ablur,gl:O.gl,vid:(O.vid||'').slice(0,20)})")
        await b.close()
        print('settings:', opts)

        # 2. load it into Spotify
        sp = await p.chromium.connect_over_cdp('http://127.0.0.1:9222')
        pg = [x for c in sp.contexts for x in c.pages if 'xpui' in x.url][0]
        await pg.add_init_script("window.__smLoaded = true;")
        await pg.reload(); await pg.wait_for_function("!!document.querySelector('.Root__main-view') && !!window.Spicetify && !!Spicetify.Player", timeout=30000)
        await pg.wait_for_timeout(1500)
        await pg.evaluate("""([css, js]) => {
            document.querySelectorAll('link.userCSS[href*="user.css"]').forEach(l => { l.disabled = true; l.media = 'not all'; });
            const st = document.createElement('style'); st.id = 'sm-live-css'; st.textContent = css; document.head.appendChild(st);
            window.__smLoaded = false;
            const sc = document.createElement('script'); sc.textContent = js; document.head.appendChild(sc);
        }""", [css, js])
        await pg.wait_for_timeout(2500)
        check(await pg.evaluate("typeof smDebug === 'function' && !!document.getElementById('sm-live-css')"), 'tested theme is running in Spotify')

        async def go(path, wait=3000):
            await pg.evaluate("p => Spicetify.Platform.History.push(p)", path); await pg.wait_for_timeout(wait)

        # 3. artist page with a header picture: look applied from the first frame, header and picture the same size
        await go('/')
        log = await pg.evaluate("""async (id) => {
            const log = []; let t0 = performance.now();
            const f = () => { const p = document.querySelector('.before-scroll-node [style*="background-image"]'); const t = Math.round(performance.now() - t0);
              if (p) { let fl = ''; for (let n = p; n && n !== document.body; n = n.parentElement) { const v = getComputedStyle(n).filter; if (v !== 'none') fl += v + ' '; }
                const st = Math.round(p.getBoundingClientRect().height) + '|' + (fl.trim() || 'none'); if (!log.length || log[log.length - 1][1] !== st) log.push([t, st]); }
              if (t < 3500) requestAnimationFrame(f); };
            Spicetify.Platform.History.push('/artist/' + id); t0 = performance.now(); requestAnimationFrame(f);
            await new Promise(r => setTimeout(r, 3700)); return log; }""", ART_WITH)
        want = []
        if opts['ags']: want.append('grayscale')
        if opts['ablur']: want.append('blur')
        check(bool(log) and all(all(w in x[1] for w in want) for x in log), 'artist picture never shows its original look (filter from the first frame)', log[:4])
        sz = await pg.evaluate("""() => { const p = document.querySelector('.before-scroll-node [style*="background-image"]'), h = document.querySelector('.main-entityHeader-withBackgroundImage'),
            m = document.querySelector('.main-view-container'), t = document.querySelector('.main-entityHeader-title'), r = p.getBoundingClientRect(), hr = h.getBoundingClientRect(), tr = t.getBoundingClientRect();
            return {pic: Math.round(r.height), head: Math.round(hr.height), w: Math.round(m.getBoundingClientRect().width), nameBottom: Math.round(tr.bottom - r.top), mask: getComputedStyle(p).maskImage.slice(0, 30), anim: getComputedStyle(p).animationName, page: document.documentElement.getAttribute('data-sm-page'), art: smDebug().artist}; }""")
        if opts['afit'] == 'whole':
            exp = max(200, min(round(sz['w'] * 3 / 7), 0.75 * (await pg.evaluate('innerHeight'))))
            check(abs(sz['pic'] - sz['head']) <= 2 and abs(sz['pic'] - exp) <= 3, 'whole picture: picture and header are the same height, 7:3 of the page width', sz)
        check(sz['nameBottom'] <= sz['pic'], 'the artist name sits on the picture', sz)
        await pg.screenshot(path=os.path.join(OUT, 'live_artist.png'))
        # scrolling: "scrolls away" leaves the picture behind, "stays behind" keeps it in place
        if opts['amv'] in ('away', 'still'):
            mv = await pg.evaluate("""async () => { const vp = document.querySelector('.main-view-container__scroll-node [data-overlayscrollbars-viewport]'),
                p = document.querySelector('.before-scroll-node [style*="background-image"]'), y0 = Math.round(p.getBoundingClientRect().top);
                vp.scrollTop = 300; await new Promise(r => setTimeout(r, 400));
                const out = {y0, y1: Math.round(p.getBoundingClientRect().top), head: Math.round(document.querySelector('.main-entityHeader-container').getBoundingClientRect().top),
                  op: getComputedStyle(p.closest('.before-scroll-node')).opacity, tl: getComputedStyle(p).animationTimeline, an: getComputedStyle(p).animationName};
                vp.scrollTop = 0; await new Promise(r => setTimeout(r, 200)); return out; }""")
            if opts['amv'] == 'away': check(mv['y1'] - mv['y0'] <= -250, 'artist picture scrolls away with the page', mv)
            else: check(abs(mv['y1'] - mv['y0']) <= 2, 'artist picture stays behind while scrolling', mv)

        # 4. discography: not treated as the artist page, no picture added
        await go('/artist/' + ART_WITH + '/discography/all', 3500)
        d = await pg.evaluate("() => ({page: document.documentElement.getAttribute('data-sm-page'), own: document.querySelectorAll('[data-sm-art-own]').length, bar: (document.querySelector('.artist-artistDiscography-topBar') ? getComputedStyle(document.querySelector('.artist-artistDiscography-topBar')).position : null)})")
        check(d['page'] == 'artist-discography' and d['own'] == 0, 'discography page: no artist picture or profile photo added', d)
        if opts['hsh']: check(d['bar'] in ('static', None), 'discography filter bar scrolls away', d)

        # 5. artist without a header picture: the profile photo from the header (never an album cover)
        if opts['aph'] == 'photo':
            await go('/artist/' + ART_WITHOUT, 3600)
            o = await pg.evaluate("""() => { const o = document.querySelector('[data-sm-art-own]'), face = document.querySelector('.main-entityHeader-container img');
                return {own: !!o, inside: !!(o && o.closest('.before-scroll-node')), same: !!(o && face && o.style.backgroundImage.indexOf((face.currentSrc || face.src).split('/').pop().slice(0, 20)) >= 0 || (o && face && o.style.backgroundImage.indexOf('ab6761610000e5eb') >= 0)),
                  h: o ? Math.round(o.getBoundingClientRect().height) : 0, photo: document.documentElement.hasAttribute('data-sm-art-photo')}; }""")
            check(o['own'] and o['inside'] and o['photo'] and o['h'] > 150, 'artist without a header picture: their profile photo is shown', o)
            await pg.screenshot(path=os.path.join(OUT, 'live_artist_photo.png'))

        # 6. player and song rows
        pl = await pg.evaluate("""() => { const b = document.querySelector('[data-testid="control-button-playpause"]'), i = b && b.querySelector('span'), e = document.querySelector('.x-explicit-label'),
            t = document.querySelector('.main-trackList-rowMainContentTitle');
            return {inner: i && getComputedStyle(i).backgroundColor, icon: b && getComputedStyle(b.querySelector('svg')).color, explicit: e && getComputedStyle(e).color, title: t && getComputedStyle(t).fontSize}; }""")
        if opts['pc'] == 'none': check(pl['inner'] == 'rgba(0, 0, 0, 0)' and pl['icon'] != 'rgb(0, 0, 0)', 'play button: no circle, icon visible', pl)
        if opts['gl']: check(pl['explicit'] not in (None, 'rgba(0, 0, 0, 0)'), 'explicit "E" is visible with glass', pl)
        if opts['tls'] != 'spotify': check(pl['title'] in ('17px', '18px'), 'song list text size reaches 1.2.92 titles', pl)

        # 7. top bar: nothing on Spotify's own "..." menu spot (Spotify draws it outside the page, over an empty spacer)
        nv = await pg.evaluate("""() => { const g = document.querySelector('.Root__globalNav'), gr = g.getBoundingClientRect(), d = smDebug();
            const ctl = [...g.querySelectorAll('button, input, a[href]')].map(b => b.getBoundingClientRect()).filter(r => r.width > 2 && r.height > 2);
            return {menu: d.navMenu || null, nav: d.nav, first: Math.round(Math.min.apply(null, ctl.map(r => r.left)) - gr.left)}; }""")
        check(nv['menu'] is None or nv['first'] >= nv['menu']['at'], 'top bar keeps Spotify’s "..." menu spot free', nv)
        # 8. background video
        v = await pg.evaluate("() => { const v = document.querySelector('[data-sm-bg-video]'); return v ? {state: smDebug().studio && smDebug().studio.video, t: v.currentTime, err: v.error && v.error.message} : null }")
        if opts['vid']:
            check(v and str(v['state']).startswith('playing') and v['t'] > 0, 'background video plays in Spotify', v)
        errs = await pg.evaluate("smDebug().errors")
        check(not errs, 'no theme.js errors', errs)

        if not KEEP:
            await pg.reload(); await pg.wait_for_timeout(4000)   # the init script belongs to this connection only
        await sp.close()
    if not KEEP:
        # a fresh connection: the installed theme is back
        async with async_playwright() as p:
            sp = await p.chromium.connect_over_cdp('http://127.0.0.1:9222')
            pg = [x for c in sp.contexts for x in c.pages if 'xpui' in x.url][0]
            await pg.reload(); await pg.wait_for_timeout(5000)
            back = await pg.evaluate("typeof smDebug === 'function' && !document.getElementById('sm-live-css')")
            print('installed theme restored:', back)
    print('FAILS', len(fails))
    return 1 if fails else 0

sys.exit(asyncio.run(main()))
