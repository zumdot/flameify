import os, sys, pathlib, json, base64
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import TOOL, OUT
# Editor features (Dec 2026 batch):
#  - Breathe motion visibly pulses in the preview; snow effect (preview, export, test bed, pause rules)
#  - Undo / Redo (buttons and Ctrl+Z / Ctrl+Y, one step per pause, text fields keep their own undo)
#  - Save / Import settings (settings file, theme .zip, unsafe values refused, undo takes an import back)
#  - How-to pop-up (book button), title fades after a minute, picture/video warnings, preview waits for a pause in input
# Usage: python tests/editor.py [path/to/index.html]
import asyncio
from tbh import open_tb
from playwright.async_api import async_playwright
tool_url = pathlib.Path(sys.argv[1]).resolve().as_uri() if len(sys.argv) > 1 else TOOL

async def main():
    fails = []
    def check(ok, what, *info):
        print(('ok   ' if ok else 'FAIL ') + what, *info)
        if not ok: fails.append((what,) + info)
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={'width': 1440, 'height': 1000}); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.add_init_script("try{localStorage.setItem('sm-agreed-2','1')}catch(e){}")
        await pg.goto(tool_url); await pg.wait_for_timeout(800)
        ev = pg.evaluate
        async def wait(ms): await pg.wait_for_timeout(ms)
        async def sub(tab, name):
            await pg.click(f'[data-tab="{tab}"]')
            i = await ev(f"[...document.querySelectorAll('#subseg [data-sub]')].findIndex(b=>b.textContent==='{name}')")
            await pg.click(f'#subseg [data-sub="{i}"]')
        async def slide(k, v):
            await ev(f"(()=>{{const e=document.querySelector('[data-o={k}]');e.value={v};e.dispatchEvent(new Event('input',{{bubbles:true}}))}})()")

        # ---- header: how-to button, intro text moved, title fades after a minute
        check(await ev("!document.querySelector('.top .sub')&&document.querySelector('#help').textContent.includes('Pick a tab, change what you like')"), 'intro sentence moved into the how-to pop-up')
        o = await ev("[...document.querySelectorAll('.acts > button:not(#libbtn)')].map(b=>b.id+':'+Math.round(b.getBoundingClientRect().width))")
        check(o == ['howto:38', 'renotice:38', 'mode:38'], 'book, alert and sun/moon buttons side by side, same size', o)
        await pg.click('#howto'); await wait(500)
        st = await ev("[!document.querySelector('#help').hidden,document.querySelector('#app').inert,getComputedStyle(document.querySelector('#help')).backdropFilter,document.activeElement.id]")
        check(st[0] and st[1] and 'blur' in st[2] and st[3] == 'helpok', 'how-to opens like the notice (blurred page, focus on the button)', st)
        await pg.screenshot(path=os.path.join(OUT, 'help.png'))
        await pg.keyboard.press('Escape'); await wait(400)
        check(await ev("document.querySelector('#help').hidden&&!document.querySelector('#app').inert"), 'Esc closes it')
        await pg.click('#howto'); await wait(500); await pg.mouse.click(8, 990); await wait(400)
        check(await ev("document.querySelector('#help').hidden"), 'a click outside the box closes it')
        await pg.click('#howto'); await wait(500); await pg.click('#helpok'); await wait(400)
        check(await ev("document.querySelector('#help').hidden"), '"Got it" closes it')
        # the title: a separate page whose clock the test controls
        tp = await b.new_page(viewport={'width': 1440, 'height': 1000})
        await tp.add_init_script("try{localStorage.setItem('sm-agreed-2','1')}catch(e){}")
        await tp.clock.install(); await tp.goto(tool_url); await tp.clock.run_for(1000)
        I = "[document.querySelector('#intro').classList.contains('gone'),getComputedStyle(document.querySelector('#intro')).visibility,Math.round(document.querySelector('.pvcard').getBoundingClientRect().top),document.querySelector('#intro').style.filter,+document.querySelector('#dissolve feFuncA').getAttribute('intercept')]"
        a = await tp.evaluate(I); await tp.clock.run_for(55000)
        check(not (await tp.evaluate(I))[0], 'slogan still there after 56 s', a)
        check(not await tp.evaluate("document.querySelector('.top .brand')") and await tp.evaluate("document.title") == 'Flameify' and await tp.evaluate("document.querySelector('#intro').textContent.trim()") == 'Flameify' and 'Spicetify CSS' not in await tp.evaluate("document.querySelector('.top').textContent+document.title+document.querySelector('#help').textContent+document.querySelector('#gate').textContent"), 'the project name is gone from the page')
        await tp.clock.run_for(5100)
        m = await tp.evaluate(I)
        check('dissolve' in m[3] and -9 < m[4] < 0.5, 'partway: the slogan is being dissolved (noise mask)', m)
        await tp.clock.run_for(2500)
        c = await tp.evaluate(I)
        check(c[0] and c[1] == 'hidden' and c[3] == '' and c[2] == a[2], 'after the dissolve: slogan gone, filter removed, nothing on the page moved', a, c)
        await tp.close()

        # ---- preview waits for a pause in input
        await ev("window.__n=0;const p0=paint;paint=function(){__n++;return p0.apply(this,arguments)};0")
        await ev("(()=>{const e=document.querySelector('[data-o=blur]');for(let i=0;i<12;i++){e.value=10+i;e.dispatchEvent(new Event('input',{bubbles:true}))}})()")
        n0 = await ev('__n'); await wait(150); n1 = await ev('__n')
        check(n0 == 0 and n1 == 1 and await ev('O.blur') == 21, 'twelve quick changes: value at once, preview redrawn once after the pause', n0, n1)

        # ---- undo / redo
        await wait(600)
        await ev("H.past=[];H.future=[];H.cur=snap();histUi()")
        check(await ev("document.querySelector('#undo').disabled&&document.querySelector('#redo').disabled"), 'undo/redo start disabled')
        before = await ev('O.blur')
        for v in (3, 6, 9): await slide('blur', v); await wait(50)
        await wait(500)
        st = await ev("[H.past.length,document.querySelector('#undo').disabled]")
        check(st == [1, False], 'a quick run of changes is one undo step', st)
        await ev("(()=>{const e=document.querySelector('#controls [type=color][data-k=button]');e.value='#ff0000';e.dispatchEvent(new Event('input',{bubbles:true}))})()"); await wait(500)
        await pg.click('#undo'); await wait(200)
        st = await ev("[S.button,document.querySelector('#controls [type=color][data-k=button]').value,getComputedStyle(document.querySelector('#pv')).getPropertyValue('--spice-button').trim()]")
        check(st[0] != 'ff0000' and st[1] != '#ff0000' and st[2] != '#ff0000', 'undo brings back the color (field and preview)', st)
        await pg.click('#undo'); await wait(200)
        st = await ev("[O.blur,document.querySelector('[data-o=blur]').value,document.querySelector('#v_blur')?document.querySelector('#v_blur').textContent:null]")
        check(st[0] == before and st[1] == str(before), 'second undo brings back the slider', st, before)
        await pg.click('#redo'); await wait(200)
        check(await ev('O.blur') == 9, 'redo', await ev('O.blur'))
        await pg.click('body', position={'x': 700, 'y': 20}); await pg.keyboard.press('Control+z'); await wait(200)
        check(await ev('O.blur') == before, 'Ctrl+Z undoes', await ev('O.blur'))
        await pg.keyboard.press('Control+y'); await wait(200)
        check(await ev('O.blur') == 9, 'Ctrl+Y redoes', await ev('O.blur'))
        await pg.click('#nm'); await pg.keyboard.type('X'); await pg.keyboard.press('Control+z'); await wait(200)
        check(await ev('O.blur') == 9, 'Ctrl+Z inside a text field is left to the field')

        # ---- Breathe: the shapes visibly grow/shrink and fade
        await sub('bgs', 'Animated gradient')
        await pg.select_option('[data-o=bgAp]', 'aurora'); await pg.select_option('[data-o=bgAm]', 'breathe'); await wait(300)
        SZ = "[...document.querySelectorAll('.pv-bga>i')].map(i=>[i.getBoundingClientRect().width,+getComputedStyle(i).opacity])"
        a = await ev(SZ); await wait(2000); c = await ev(SZ)
        g = [round(abs(y[0] / x[0] - 1) * 100, 1) for x, y in zip(a, c)]
        check(min(g) >= 3 and any(abs(x[1] - y[1]) > .02 for x, y in zip(a, c)), 'Breathe: every shape changes size (and fades) within 2 s', g, [round(x[1], 2) for x in c])

        # ---- snow
        await sub('bgs', 'Atmosphere')
        await pg.check('[data-o=bgFs]'); await wait(300)
        st = await ev("[document.querySelector('#pv').dataset.bgs,getComputedStyle(document.querySelector('.pv-bgs')).display,document.querySelectorAll('.pv-bgs>b>i').length]")
        check('snow' in st[0] and st[1] == 'block' and st[2] == 3, 'snow shows in the preview (3 layers)', st)
        an = await ev("[...document.querySelectorAll('.pv-bgs *')].flatMap(e=>e.getAnimations().map(a=>Object.keys(a.effect.getKeyframes()[1]||a.effect.getKeyframes()[0]).filter(k=>!['offset','easing','composite','computedOffset'].includes(k)).join()))")
        check(len(an) == 6 and set(an) == {'transform'}, 'snow animates only transform', an)
        Y = "[...document.querySelectorAll('.pv-bgs>b>i')].map(i=>i.getBoundingClientRect().top)"
        a = await ev(Y); await wait(1000); c = await ev(Y)
        check(all(y - x > 3 for x, y in zip(a, c)), 'snow falls in the preview', [round(y - x) for x, y in zip(a, c)])
        await ev("(()=>{const e=document.querySelector('[data-o=bgFsc]');e.value='#ff0000';e.dispatchEvent(new Event('input',{bubbles:true}))})()"); await wait(200)
        check('rgba(255, 0, 0' in await ev("getComputedStyle(document.querySelector('.pv-bgs>b>i')).backgroundImage"), 'snow color reaches the preview')
        await pg.screenshot(path=os.path.join(OUT, 'snow.png'))
        css = await ev('css(0)'); js = await ev('tjs()')
        kf = [k.split('}\n')[0] for k in css.split('@keyframes sm-snow-')[1:]]
        check(len(kf) == 3 and all('transform' in k and 'opacity' not in k for k in kf) and 'rgba(255, 0, 0' in css, 'export: 3 snow keyframes (transform), red flakes', len(kf))
        tb = await open_tb(b, css, js, {'names': 'mapped', 'nav': 'grid', 'apps': 'hist', 'route': '/'}, width=1200); await tb.wait_for_timeout(600)
        r = await tb.evaluate("(()=>{const s=document.querySelector('[data-sm-bg-snow]');if(!s)return null;const is=[...s.querySelectorAll('b>i')];return {n:is.length,st:is.map(i=>i.getAnimations()[0]&&i.getAnimations()[0].playState),top:is.map(i=>i.getBoundingClientRect().top),dbg:smDebug().studio}})()")
        await tb.wait_for_timeout(800)
        r2 = await tb.evaluate("[...document.querySelectorAll('[data-sm-bg-snow] b>i')].map(i=>i.getBoundingClientRect().top)")
        check(bool(r) and r['n'] == 3 and r['st'] == ['running'] * 3 and all(y > x for x, y in zip(r['top'], r2)) and r['dbg'].get('snow'), 'test bed: snow layers fall', r)
        await tb.evaluate("document.hasFocus=()=>false;window.dispatchEvent(new Event('blur'))"); await tb.wait_for_timeout(100)
        check(await tb.evaluate("getComputedStyle(document.querySelector('[data-sm-bg-snow] b>i')).animationPlayState") == 'paused', 'test bed: snow pauses when Spotify is not active')
        check(not tb.errs and not await tb.evaluate('smDebug().errors'), 'no theme.js errors (snow)', tb.errs)
        await tb.close()

        # ---- warnings
        st = await ev("[...document.querySelectorAll('[data-pane=studio] .warn:not(#vidwarn):not(.litenote)')].map(w=>w.textContent.slice(0,40))")
        check(len(st) == 2 and 'picture' in st[0] and 'video' in st[1], 'performance warnings in Image and Video', st)
        big = await ev("new Promise(r=>{const c=document.createElement('canvas');c.width=3200;c.height=2000;const g=c.getContext('2d');g.fillStyle='#345';g.fillRect(0,0,3200,2000);c.toBlob(b=>{const f=new FileReader();f.onload=()=>r(f.result);f.readAsDataURL(b)},'image/png')})")
        bp = os.path.join(OUT, 'big.png'); open(bp, 'wb').write(base64.b64decode(big.split(',', 1)[1]))
        await pg.set_input_files('#file', bp); await wait(800)
        check('bigger than most screens' in await ev("document.querySelector('#imgnote').textContent"), 'a very large picture gets a warning')

        # ---- save / import settings
        saved = await ev('settingsJson()')
        sp = os.path.join(OUT, 'my-settings.json'); open(sp, 'w', encoding='utf-8').write(saved)
        zb = await ev("zip('Shared').arrayBuffer().then(b=>{let s='';const u=new Uint8Array(b);for(let i=0;i<u.length;i+=8192)s+=String.fromCharCode.apply(null,u.subarray(i,i+8192));return btoa(s)})")
        zp = os.path.join(OUT, 'Shared.zip'); open(zp, 'wb').write(base64.b64decode(zb))
        import zipfile
        names = zipfile.ZipFile(zp).namelist()
        check('Shared/flameify-settings.json' in names, 'the theme .zip contains the settings file', names)
        want = await ev("[O.bgFs,O.bgFsc,O.blur,S.button,O.wall,O.img.length]")
        await ev("O.bgFs=0;O.blur=2;S.button='00ff00';O.wall='Art';O.img='';setOpts();paint()"); await wait(500)
        await pg.set_input_files('#impf', sp); await wait(600)
        got = await ev("[O.bgFs,O.bgFsc,O.blur,S.button,O.wall,O.img.length]")
        old = saved.replace('"app":"flameify"', '"app":"spicetify-css"'); assert old != saved
        op = os.path.join(OUT, 'spicetify-css-settings.json'); open(op, 'w', encoding='utf-8').write(old)
        await ev("O.blur=2;setOpts();paint()"); await wait(300)
        await pg.set_input_files('#impf', op); await wait(600)
        check(await ev('O.blur') == want[2], 'a settings file from before the rename still imports', await ev("document.querySelector('#shmsg').textContent"))
        await ev("O.bgFs=0;O.blur=2;S.button='00ff00';O.wall='Art';O.img='';setOpts();paint()"); await wait(500)
        await pg.set_input_files('#impf', sp); await wait(600)
        got = await ev("[O.bgFs,O.bgFsc,O.blur,S.button,O.wall,O.img.length]")
        check(got == want and 'Imported' in await ev("document.querySelector('#shmsg').textContent"), 'importing a settings file brings every value back', got, want)
        check(await ev("document.querySelector('[data-o=bgFs]').checked&&document.querySelector('#pv').dataset.bgs.includes('snow')"), 'imported settings show in the controls and preview')
        await pg.click('#undo'); await wait(300)
        check(await ev("O.blur===2&&S.button==='00ff00'"), 'undo takes the import back', await ev("[O.blur,S.button]"))
        await pg.set_input_files('#impf', zp); await wait(600)
        check(await ev("O.blur") == want[2] and await ev("S.button") == want[3], 'importing the theme .zip works too')
        bad = json.loads(saved); bad['options'].update({'bgC1': '#fff;}body{', 'sph': '<img src=x onerror=alert(1)>', 'wall': 'Nope', 'bgVu': 'javascript:alert(1)', 'img': 'data:text/html,hi', 'blur': 9999, 'gl': 'yes'}); bad['colors']['button'] = 'red;}'
        bp2 = os.path.join(OUT, 'bad-settings.json'); open(bp2, 'w', encoding='utf-8').write(json.dumps(bad))
        await pg.set_input_files('#impf', bp2); await wait(600)
        st = await ev("[O.bgC1,O.sph,O.wall,O.bgVu,O.img,O.blur,O.gl,S.button,document.querySelector('#shmsg').textContent]")
        check(st[0] == '#7cf2c7' and st[1] == '' and st[2] == 'Art' and st[3] == '' and st[4] == '' and st[5] == 50 and st[6] == 0 and st[7] != 'red;}' and "didn’t fit" in st[8], 'unsafe or wrong values are refused (defaults kept, range clamped)', st)
        np = os.path.join(OUT, 'not-settings.json'); open(np, 'w').write('{"hello":1}')
        await pg.set_input_files('#impf', np); await wait(300)
        check('isn’t a settings file from this tool' in await ev("document.querySelector('#shmsg').textContent"), 'a random JSON file is explained, nothing changes')
        check(not errs, 'no page errors', errs)
        await b.close()
    print('FAILS', len(fails))
    for f in fails: print('  ', f)
if __name__ == "__main__": asyncio.run(main())
