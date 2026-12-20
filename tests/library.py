import os, sys, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import TOOL, OUT
# Theme Library (Dec 2026): saved themes in IndexedDB, a Library page (#library), Save theme in the editor.
#  - save, name, reload (kept), open restores every setting (same user.css / theme.js / color.ini as when saved)
#  - "Saved" / "Unsaved changes", Save changes vs Save as new, Ctrl+S
#  - rename, duplicate, delete (+ Undo), favorites, search, sort, created / edited dates
#  - damaged records: hidden and counted, can be removed; bad values inside a record fall back to defaults
#  - a theme with a large video; the editor keeps working (export unchanged)
# Usage: python tests/library.py [path/to/index.html]
import asyncio, json
from playwright.async_api import async_playwright
tool_url = pathlib.Path(sys.argv[1]).resolve().as_uri() if len(sys.argv) > 1 else TOOL
PNG = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAFklEQVR4nGP4z8DAwMDAxMDAwMDAAAANHQEDasKb6QAAAABJRU5ErkJggg=='


async def main():
    fails = []

    def check(ok, what, *info):
        print(('ok   ' if ok else 'FAIL ') + what, *[str(i)[:180] for i in info])
        if not ok: fails.append((what,) + info)

    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={'width': 1500, 'height': 950})
        await ctx.add_init_script("try{localStorage.setItem('sm-agreed-2','1')}catch(e){}")
        pg = await ctx.new_page()
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
        await pg.goto(tool_url); await pg.wait_for_timeout(900)
        ev = pg.evaluate
        export = "JSON.stringify([css(0), tjs(), snap()])"

        async def dialog(name=None, alt=False):
            await pg.wait_for_selector('#ldlg:not([hidden])')
            if name is not None: await pg.fill('#ldlg-in', name)
            await pg.click('#ldlg-alt' if alt else '#ldlg-ok'); await pg.wait_for_timeout(700)

        async def cards():
            return await ev("[...document.querySelectorAll('#libgrid .lc')].map(c => c.querySelector('.lc-name').textContent)")

        async def card_menu(name, action):
            await pg.evaluate("n => [...document.querySelectorAll('.lc')].find(c => c.querySelector('.lc-name').textContent === n).querySelector('.lc-more').click()", name)
            await pg.wait_for_timeout(200)
            await pg.click('.lc-menu button:has-text("%s")' % action)

        # ---- empty start
        st = await ev("({btn: !!document.querySelector('#libbtn'), save: !!document.querySelector('#libsave'), count: document.querySelector('#libcount').hidden, state: document.querySelector('#savestate').textContent})")
        check(st['btn'] and st['save'] and st['count'] and st['state'] == '', 'Library button and Save theme button, nothing saved yet', st)
        await pg.click('#libbtn'); await pg.wait_for_timeout(500)
        e = await ev("({lib: !document.querySelector('#lib').hidden, work: document.querySelector('.work').hidden, hash: location.hash, empty: document.querySelector('#libempty').textContent})")
        check(e['lib'] and e['work'] and e['hash'] == '#library' and 'empty' in e['empty'], 'Library page opens (empty state)', e)
        await pg.screenshot(path=os.path.join(OUT, 'lib_empty.png'))
        await pg.click('#libback'); await pg.wait_for_timeout(400)
        check(await ev("!document.querySelector('.work').hidden && location.hash === ''"), 'Back to editor')

        # ---- save theme A (glass, a built-in wallpaper)
        await ev("O.gl=1;O.wall='Sunset';S.button='ff5a1f';S.main='140c1c';radius=14;O.pc='none';O.sbx='farleft';setOpts();paint();histCommit()")
        await pg.wait_for_timeout(300)
        A = await ev(export)
        await pg.click('#libsave'); await dialog('Sunset Glass')
        s1 = await ev("({state: document.querySelector('#savestate').textContent, toast: document.querySelector('#ltoast-t').textContent, n: document.querySelector('#libcount').textContent})")
        check(s1['state'] == 'Saved · Sunset Glass' and 'Saved “Sunset Glass”' in s1['toast'] and s1['n'] == '1', 'Save theme: named, saved, shown as saved', s1)

        # ---- changes show as unsaved; "Save as a new theme" with a new name (own picture as background)
        await ev("O.wall='Custom';O.img='%s';S.button='3ad0ff';O.tls='xl';setOpts();paint();histCommit()" % PNG)
        await pg.wait_for_timeout(300)
        check(await ev("document.querySelector('#savestate').textContent") == 'Unsaved changes', '"Unsaved changes" after editing a saved theme')
        B = await ev(export)
        await pg.keyboard.press('Control+s')
        t = await ev("document.querySelector('#ldlg-t').textContent")
        check(t == 'Save changes', 'Ctrl+S opens the save dialog (Save changes for an opened theme)', t)
        await dialog('Neon Night', alt=True)
        s2 = await ev("({state: document.querySelector('#savestate').textContent, n: document.querySelector('#libcount').textContent})")
        check(s2['state'] == 'Saved · Neon Night' and s2['n'] == '2', 'Save as a new theme', s2)

        # ---- a theme with a large video (about 5 MB)
        await ev("""(() => { const n = 5 * 1024 * 1024, a = new Uint8Array(n); for (let i = 0; i < n; i++) a[i] = (i * 7) & 255;
            let s = ''; for (let i = 0; i < n; i += 32768) s += String.fromCharCode.apply(null, a.subarray(i, i + 32768));
            O.vid = 'data:video/webm;base64,' + btoa(s); O.vidInfo = 'big.webm, 5.0 MB'; O.wall = 'Video'; O.gl = 1; setOpts(); paint(); histCommit(); })()""")
        await pg.wait_for_timeout(300)
        V = await ev(export)
        await pg.keyboard.press('Control+s'); await dialog('Big Video', alt=True)
        check(await ev("document.querySelector('#libcount').textContent") == '3', 'a theme with a 5 MB video is saved', await ev("document.querySelector('#ltoast-t').textContent"))

        # ---- reload: everything kept
        await pg.reload(); await pg.wait_for_timeout(1200)
        check(await ev("document.querySelector('#libcount').textContent") == '3', 'themes are kept after a reload')
        await pg.goto(tool_url.split('#')[0] + '#library'); await pg.wait_for_timeout(1200)
        names = await cards()
        check(sorted(names) == ['Big Video', 'Neon Night', 'Sunset Glass'] and names[0] == 'Big Video', 'Library page from the address (#library), newest edit first', names)
        meta = await ev("[...document.querySelectorAll('.lc-meta')].map(m => m.textContent)")
        check(all('Edited' in m and 'Created' in m for m in meta), 'cards show edited and created dates', meta[:2])
        pv = await ev("""(() => { const c = [...document.querySelectorAll('.lc')].find(c => c.querySelector('.lc-name').textContent === 'Neon Night').querySelector('.mp');
            return {a: c.style.getPropertyValue('--a'), bg: getComputedStyle(c.querySelector('.mp-bg')).backgroundImage.slice(0, 30)}; })()""")
        check(pv['a'] == '#3ad0ff' and pv['bg'].startswith('url("data:image/jpeg'), 'card preview uses the theme’s colours and a thumbnail of its picture', pv)
        await pg.screenshot(path=os.path.join(OUT, 'lib_cards.png'))

        # ---- open restores everything (same export as when it was saved)
        for name, want in (('Sunset Glass', A), ('Neon Night', B), ('Big Video', V)):
            if await ev("location.hash") != '#library':
                await pg.click('#libbtn'); await pg.wait_for_timeout(500)
            await pg.evaluate("n => [...document.querySelectorAll('.lc')].find(c => c.querySelector('.lc-name').textContent === n).querySelector('.lc-open').click()", name)
            try: await pg.wait_for_function("n => document.querySelector('#savestate').textContent === 'Saved · ' + n && location.hash === ''", arg=name, timeout=5000)
            except Exception: pass
            await pg.wait_for_timeout(300)
            got = await ev(export)
            ga, wa = json.loads(got), json.loads(want)
            same = ga[0] == wa[0] and ga[1] == wa[1] and ga[2]['o'] == wa[2]['o'] and ga[2]['s'] == wa[2]['s'] and ga[2]['r'] == wa[2]['r']
            check(same and await ev("location.hash") == '' and await ev("document.querySelector('#savestate').textContent") == 'Saved · ' + name,
                  'open “%s”: every setting back, same user.css and theme.js' % name, [(k, str(ga[2]['o'].get(k))[:40], len(str(ga[2]['o'].get(k))), str(wa[2]['o'][k])[:40], len(str(wa[2]['o'][k]))) for k in wa[2]['o'] if ga[2]['o'].get(k) != wa[2]['o'][k]][:5],
                  {'css': ga[0] == wa[0], 'js': ga[1] == wa[1], 'colors': ga[2]['s'] == wa[2]['s'], 'radius': ga[2]['r'] == wa[2]['r'], 'hash': await ev("location.hash"), 'state': await ev("document.querySelector('#savestate').textContent")})
        # Undo goes back to what was there before opening
        await ev("histGo(-1)"); await pg.wait_for_timeout(300)
        check(json.loads(await ev(export))[2]['o']['wall'] == 'Custom', 'Undo after opening brings back the previous theme')

        # ---- rename, duplicate, favorite, search, delete + undo
        await pg.click('#libbtn'); await pg.wait_for_timeout(500)
        await card_menu('Neon Night', 'Rename'); await dialog('Sunset Glass')
        check('already have' in await ev("document.querySelector('#ldlg-err').textContent"), 'rename: two themes can’t share a name')
        await pg.fill('#ldlg-in', 'Neon Nights'); await pg.click('#ldlg-ok'); await pg.wait_for_timeout(500)
        check('Neon Nights' in await cards(), 'rename', await cards())
        await card_menu('Sunset Glass', 'Duplicate'); await pg.wait_for_timeout(500)
        names = await cards()
        check('Sunset Glass copy' in names and len(names) == 4, 'duplicate', names)
        await pg.evaluate("n => [...document.querySelectorAll('.lc')].find(c => c.querySelector('.lc-name').textContent === n).querySelector('.lc-fav').click()", 'Sunset Glass')
        await pg.wait_for_timeout(400)
        names = await cards()
        check(names[0] == 'Sunset Glass' and await ev("document.querySelector('.lc .lc-fav').getAttribute('aria-pressed')") == 'true', 'favorite goes to the top', names)
        await pg.click('.lib-filter button[data-f="fav"]'); await pg.wait_for_timeout(300)
        check(await cards() == ['Sunset Glass'], 'Favorites filter', await cards())
        await pg.click('.lib-filter button[data-f="all"]')
        await pg.fill('#libq', 'neon'); await pg.wait_for_timeout(300)
        check(await cards() == ['Neon Nights'], 'search', await cards())
        await pg.fill('#libq', 'zzz'); await pg.wait_for_timeout(300)
        check(await cards() == [] and 'No themes match' in await ev("document.querySelector('#libempty').textContent"), 'search with no match says so')
        await pg.fill('#libq', ''); await pg.select_option('#libsort', 'name'); await pg.wait_for_timeout(300)
        check(await cards() == ['Sunset Glass', 'Big Video', 'Neon Nights', 'Sunset Glass copy'], 'sort by name (favorites first)', await cards())
        await card_menu('Big Video', 'Delete'); await pg.wait_for_selector('#ldlg:not([hidden])')
        check(await ev("document.querySelector('#ldlg-ok').textContent") == 'Delete', 'delete asks first')
        await pg.click('#ldlg-ok'); await pg.wait_for_timeout(500)
        check('Big Video' not in await cards(), 'delete', await cards())
        await pg.click('#ltoast-b'); await pg.wait_for_timeout(600)
        check('Big Video' in await cards(), 'Undo brings a deleted theme back', await cards())
        await pg.reload(); await pg.wait_for_timeout(1300)
        names = await cards()
        check(sorted(names) == ['Big Video', 'Neon Nights', 'Sunset Glass', 'Sunset Glass copy'], 'rename / duplicate / favorite kept after reload', names)

        # ---- damaged data
        await ev("""new Promise(ok => { const r = indexedDB.open('flameify', 1); r.onsuccess = () => { const t = r.result.transaction('themes', 'readwrite'), s = t.objectStore('themes');
            s.put({id: 'bad-1', name: 'Broken', settings: {app: 'something else'}});
            s.put({id: 'bad-2', name: 'No settings'});
            s.put({id: 'odd-1', name: 123, favorite: 'yes', created_at: 'not a date', preview: {thumb: 'javascript:alert(1)'},
                   settings: {app: 'flameify', options: {gl: 1, pc: 'evil', sbx: '<script>', wall: 'Nope'}, colors: {button: 'zzzzzz'}}});
            t.oncomplete = ok; }; })""")
        await pg.reload(); await pg.wait_for_timeout(1300)
        w = await ev("({warn: document.querySelector('#libwarn').textContent, hidden: document.querySelector('#libwarn').hidden, names: [...document.querySelectorAll('.lc-name')].map(x => x.textContent)})")
        check(not w['hidden'] and w['warn'].startswith('2 saved themes couldn’t be read') and '123' in w['names'], 'damaged records hidden and counted; a record with bad values still opens', w)
        await pg.evaluate("[...document.querySelectorAll('.lc')].find(c => c.querySelector('.lc-name').textContent === '123').querySelector('.lc-open').click()")
        await pg.wait_for_timeout(600)
        o = await ev("({pc: O.pc, sbx: O.sbx, wall: O.wall, gl: O.gl, btn: S.button, toast: document.querySelector('#ltoast-t').textContent})")
        check(o['pc'] != 'evil' and o['sbx'] != '<script>' and o['wall'] != 'Nope' and o['gl'] == 1 and 'kept the default' in o['toast'], 'bad values fall back to defaults when opened', o)
        await pg.click('#libbtn'); await pg.wait_for_timeout(500)
        await pg.click('#libwarn button'); await pg.wait_for_timeout(600)
        check(await ev("document.querySelector('#libwarn').hidden"), 'damaged records can be removed')

        # ---- light mode and phone width look
        await pg.screenshot(path=os.path.join(OUT, 'lib_cards2.png'))
        await pg.set_viewport_size({'width': 390, 'height': 844}); await pg.wait_for_timeout(300)
        ov = await ev("document.documentElement.scrollWidth - innerWidth")
        check(ov <= 0, 'Library fits a phone screen (no sideways scroll)', ov)
        await pg.screenshot(path=os.path.join(OUT, 'lib_phone.png'), full_page=False)
        await pg.set_viewport_size({'width': 1500, 'height': 950})

        # ---- the editor still exports the same files as without the Library
        await pg.click('#libback'); await pg.wait_for_timeout(400)
        plain = await b.new_page(); await plain.add_init_script("try{localStorage.setItem('sm-agreed-2','1')}catch(e){}")
        await plain.goto(tool_url); await plain.wait_for_timeout(800)
        d1 = await plain.evaluate("JSON.stringify([css(0), tjs()])")
        await plain.close()
        await ev("applyState(H.cur=JSON.parse(JSON.stringify(%s)))" % json.dumps({'o': await ev("ODEF"), 's': await ev("(load('Verdant'),{...S})"), 'r': 8, 'n': 'Verdant'}))
        d2 = await ev("JSON.stringify([css(0), tjs()])")
        check(d1 == d2, 'default theme export is unchanged by the Library')
        check(not errs, 'no page errors', errs)
        await b.close()
    print('FAILS', len(fails))
    return 1 if fails else 0

sys.exit(asyncio.run(main()))
