import os, sys, pathlib, base64
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import SRC, TOOL, OUT
# Background Studio: the tab, its sections, the preview, and the exported theme on the test bed.
#  - animated gradient: only transform is animated, paused with reduced motion and when Spotify is not the active window
#  - picture position / fit, effects (vignette, grain, tint)
#  - video: a small WebM made in the browser, uploaded through the real file input, embedded in theme.js and played on the
#    test bed; a too-large file is refused; a link works; the code view does not show the whole video
# Usage: python tests/studio.py [path/to/index.html]
import asyncio, threading, functools, http.server
from tbh import open_tb
from playwright.async_api import async_playwright
tool_url = pathlib.Path(sys.argv[1]).resolve().as_uri() if len(sys.argv) > 1 else TOOL
MAKE_WEBM = '''async()=>{const c=document.createElement('canvas');c.width=160;c.height=90;const g=c.getContext('2d');
 const rec=new MediaRecorder(c.captureStream(15),{mimeType:'video/webm'}),parts=[];rec.ondataavailable=e=>parts.push(e.data);
 rec.start();for(let i=0;i<20;i++){g.fillStyle='hsl('+(i*18)+',80%,50%)';g.fillRect(0,0,160,90);await new Promise(r=>setTimeout(r,60))}
 rec.stop();await new Promise(r=>rec.onstop=r);const b=new Blob(parts,{type:'video/webm'});
 const fr=new FileReader();return await new Promise(r=>{fr.onload=()=>r(fr.result);fr.readAsDataURL(b)})}'''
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
        # ---- tab and sections
        await pg.click('[data-tab="bgs"]')
        subs = await ev("[...document.querySelectorAll('#subseg [data-sub]')].map(b=>b.textContent)")
        check(subs == ['Background', 'Adjustments', 'Animated gradient', 'Image', 'Video', 'Effects', 'Atmosphere', 'Rain'], 'Background Studio sections', subs)
        w = await ev("(()=>{const t=document.querySelector('[data-tab=bgs]').getBoundingClientRect(),s=document.querySelector('#seg').getBoundingClientRect();return t.width/s.width})()")
        check(w > 0.9, 'Background Studio tab is full width', round(w, 2))
        check(await ev("!document.querySelector('[data-pane=glass] [data-w]')") and await ev("!!document.querySelector('[data-pane=glass] [data-o=gl]')"), 'Glass tab keeps Glass mode, the background chips moved out')
        check(await ev("O.gl===0&&document.querySelector('#pv').dataset.bgs===''"), 'default: plain look, no studio layers')
        # ---- animated gradient
        async def sub(name):
            i = await ev(f"[...document.querySelectorAll('#subseg [data-sub]')].findIndex(b=>b.textContent==='{name}')")
            await pg.click(f'#subseg [data-sub="{i}"]')
        await sub('Animated gradient')
        await pg.select_option('[data-o=bgAp]', 'lava'); await pg.wait_for_timeout(200)
        st = await ev("[O.wall,O.gl,O.bgC1,O.bgAm,document.querySelector('#pv').dataset.bgs,document.querySelector('[data-o=bgC1]').value]")
        check(st[:2] == ['Anim', 1] and st[2] == '#ff5a1f' and st[3] == 'breathe' and st[4] == 'anim' and st[5] == '#ff5a1f', 'picking a look switches to Animated and fills the colors', st)
        an = await ev("[...document.querySelectorAll('.pv-bga>i')].map(i=>i.getAnimations().map(x=>Object.keys(x.effect.getKeyframes()[0]).filter(k=>!['offset','easing','composite','computedOffset'].includes(k)).join()).join('|'))")
        check(len(an) == 3 and all(x in ('transform', 'transform,opacity') for x in an), 'preview: three color shapes, only transform (and opacity for Breathe)', an)
        # the user saw a still picture: measure how far each shape really moves in one second, for every motion
        POS = "[...document.querySelectorAll('.pv-bga>i')].map(i=>{const r=i.getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2,r.width]})"
        for mo in ('swirl', 'drift', 'rise', 'breathe'):
            await pg.select_option('[data-o=bgAm]', mo); await pg.wait_for_timeout(300)
            a = await ev(POS); await pg.wait_for_timeout(1000); b2 = await ev(POS)
            mv = [round(max(abs(x[0]-y[0]), abs(x[1]-y[1]), abs(x[2]-y[2]))) for x, y in zip(a, b2)]
            check(min(mv) >= 6, 'preview: every shape visibly moves in 1 s (' + mo + ', ' + str(await ev('O.bgAs')) + ' s loop)', mv)
        await pg.select_option('[data-o=bgAm]', 'breathe')
        await ev("(()=>{const e=document.querySelector('[data-o=bgC2]');e.value='#00ff00';e.dispatchEvent(new Event('input',{bubbles:true}))})()")
        check(await ev("O.bgAp==='custom'&&O.bgC2==='#00ff00'"), 'editing a color switches the look to My colors')
        css = await ev('css(0)')
        kfs = [k.split('}\n')[0] for k in css.split('@keyframes sm-bg-')[1:]]
        check(len(kfs) == 3 and all('transform' in k and 'filter' not in k and 'background' not in k for k in kfs), 'export: three keyframes, only transform', len(kfs))
        check('#00ff00' in css and 'html[data-sm-paused] [data-sm-bg] *' in css and 'prefers-reduced-motion' in css, 'export has the colors and both pause rules')
        base = css.split('.Root__top-container::before {')[1].split('}')[0]
        check('filter: none' in base, 'no live blur behind the animated gradient', base[base.find('filter'):base.find('filter') + 30])
        js = await ev('tjs()')
        # ---- exported theme on the test bed
        for reduce in (False, True):
            tb = await open_tb(b, css, js, {'names': 'mapped', 'nav': 'grid', 'apps': 'hist', 'route': '/'}, width=1200)
            if reduce: await tb.emulate_media(reduced_motion='reduce')
            await tb.wait_for_timeout(500)
            r = await tb.evaluate('''(()=>{const box=document.querySelector('[data-sm-bg]'),host=document.querySelector('.Root__top-container');if(!box)return null;
              const is=[...box.querySelectorAll('[data-sm-bg-anim]>i')],a=is.flatMap(i=>i.getAnimations());
              const panel=document.querySelector('.Root__main-view');const pr=panel.getBoundingClientRect();const top=document.elementFromPoint(pr.left+pr.width/2,pr.top+pr.height/2);
              return {first:host.firstElementChild===box,anims:a.length,state:a[0]&&a[0].playState,n:is.length,props:a.map(x=>Object.keys(x.effect.getKeyframes()[0]).filter(k=>!['offset','easing','composite','computedOffset'].includes(k))),
                behind:!box.contains(top),z:getComputedStyle(box).zIndex,pos:getComputedStyle(box).position,dbg:smDebug().studio}})()''')
            if not reduce:
                check(bool(r) and r['first'] and r['pos'] == 'fixed' and r['behind'], 'theme.js adds the layer first in the app, behind the panels', r)
                check(bool(r) and r['n'] == 3 and all(set(x) <= {'transform', 'opacity'} and 'transform' in x for x in r['props']) and r['state'] == 'running', 'three shapes run, only transform (and opacity for Breathe)', r and r['props'], r and r['state'])
                P = "[...document.querySelectorAll('[data-sm-bg-anim]>i')].map(i=>{const r=i.getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2,r.width]})"
                a = await tb.evaluate(P); await tb.wait_for_timeout(1000); b2 = await tb.evaluate(P)
                mv = [round(max(abs(x[0]-y[0]), abs(x[1]-y[1]), abs(x[2]-y[2]))) for x, y in zip(a, b2)]
                check(min(mv) >= 6, 'test bed: every shape visibly moves in 1 s', mv)
                await tb.evaluate("document.hasFocus=()=>false;window.dispatchEvent(new Event('blur'))"); await tb.wait_for_timeout(100)
                ps = await tb.evaluate("getComputedStyle(document.querySelector('[data-sm-bg-anim]>i')).animationPlayState")
                check(ps == 'paused', 'paused when Spotify is not the active window', ps)
            else:
                ps = await tb.evaluate("getComputedStyle(document.querySelector('[data-sm-bg-anim]>i')).animationPlayState")
                check(ps == 'paused', 'paused when Windows asks for less motion', ps)
            check(not tb.errs and not (await tb.evaluate('smDebug().errors')), 'no theme.js errors', tb.errs, await tb.evaluate('smDebug().errors'))
            await tb.close()
        # ---- less motion: the note shows, the switch keeps it moving (preview and export)
        await pg.emulate_media(reduced_motion='reduce'); await pg.wait_for_timeout(200)
        st = await ev("[!document.querySelector('#rmnote').hidden,getComputedStyle(document.querySelector('.pv-bga>i')).animationPlayState]")
        check(st == [True, 'paused'], 'less motion: preview pauses and explains why', st)
        await pg.check('[data-o=bgRm]'); await pg.wait_for_timeout(200)
        st = await ev("getComputedStyle(document.querySelector('.pv-bga>i')).animationPlayState")
        check(st == 'running', 'less motion + "keep moving": preview moves', st)
        css2 = await ev('css(0)'); js2 = await ev('tjs()')
        check('prefers-reduced-motion' not in css2.split('Background Studio')[1].split('/*')[0] if 'Background Studio' in css2 else False, 'keep moving: export has no less-motion pause')
        tb = await open_tb(b, css2, js2, {'names': 'mapped', 'nav': 'grid', 'apps': 'hist', 'route': '/'}, width=1200)
        await tb.emulate_media(reduced_motion='reduce'); await tb.wait_for_timeout(500)
        ps = await tb.evaluate("getComputedStyle(document.querySelector('[data-sm-bg-anim]>i')).animationPlayState")
        check(ps == 'running', 'keep moving: test bed moves under less motion', ps)
        await tb.close()
        await pg.uncheck('[data-o=bgRm]'); await pg.emulate_media(reduced_motion='no-preference'); await pg.wait_for_timeout(100)
        check(await ev("document.querySelector('#rmnote').hidden"), 'note hidden again when the computer allows motion')
        # ---- image position / fit
        await ev("O.img='data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=';O.imgInfo='1×1';O.wall='Custom';O.gl=1;setOpts();paint()")
        await sub('Image'); await pg.select_option('[data-o=bgIp]', 'top'); await pg.select_option('[data-o=bgIf]', 'contain'); await pg.wait_for_timeout(150)
        css = await ev('css(0)'); base = css.split('.Root__top-container::before {')[1].split('}')[0]
        check('background-size: contain' in base and 'background-position: top' in base, 'picture position and fit reach user.css')
        check(await ev("getComputedStyle(document.querySelector('#pv'),'::before').backgroundPosition.startsWith('50% 0%')"), 'preview shows the picture position', await ev("getComputedStyle(document.querySelector('#pv'),'::before').backgroundPosition"))
        # ---- effects
        await sub('Effects')
        for k, v in (('bgFv', 60), ('bgFg', 50), ('bgFo', 30)):
            await ev(f"(()=>{{const e=document.querySelector('[data-o={k}]');e.value={v};e.dispatchEvent(new Event('input',{{bubbles:true}}))}})()")
        await pg.wait_for_timeout(200)   # the preview redraws 80 ms after the last change
        st = await ev("[document.querySelector('#pv').dataset.bgs,getComputedStyle(document.querySelector('.pv-bgf')).backgroundImage.slice(0,15),getComputedStyle(document.querySelector('.pv-bgg')).opacity]")
        check('fx' in st[0] and st[1].startswith('radial') and float(st[2]) > 0, 'effects show in the preview', st)
        css = await ev('css(0)')
        check('[data-sm-bg-fx]' in css and '[data-sm-bg-grain]' in css and '@keyframes sm-bg' not in css, 'effects export without any animation (picture mode)')
        # ---- video: too large, real file, link
        await sub('Video')
        big = os.path.join(OUT, 'big.webm'); open(big, 'wb').write(b'\0' * (9 * 1048576))
        await pg.set_input_files('#vfile', big); await pg.wait_for_timeout(300)
        check(await ev("O.vid===''&&/8 MB/.test(document.querySelector('#vidnote').textContent)"), 'a 9 MB file is refused with an explanation')
        data = await ev(MAKE_WEBM)
        vpath = os.path.join(OUT, 'clip.webm'); open(vpath, 'wb').write(base64.b64decode(data.split(',', 1)[1]))
        await pg.set_input_files('#vfile', vpath); await pg.wait_for_timeout(1200)
        st = await ev("(()=>{const v=document.querySelector('.pv-bgv');return [O.wall,O.gl,O.vid.slice(0,15),document.querySelector('#pv').dataset.bgs,getComputedStyle(v).display,v.readyState,v.paused]})()")
        check(st[0] == 'Video' and st[2] == 'data:video/webm' and 'video' in st[3] and st[4] == 'block' and st[5] >= 2 and st[6] is False, 'uploaded video plays in the preview', st)
        js = await ev('tjs()'); css = await ev('css(0)'); view = await ev('tjsView()')
        check(data.split(',', 1)[1][:200] in js and len(view) < len(js) - 1000 and 'MB video embedded' in view, 'video is inside theme.js; the code view shortens it', len(js), len(view))
        await pg.screenshot(path=os.path.join(OUT, 'studio_video.png'))
        tb = await open_tb(b, css, js, {'names': 'mapped', 'nav': 'grid', 'apps': 'hist', 'route': '/'}, width=1200); await tb.wait_for_timeout(1500)
        r = await tb.evaluate("(()=>{const v=document.querySelector('[data-sm-bg-video]');return v?[v.src.slice(0,5),v.readyState,v.paused,v.muted,v.loop,getComputedStyle(v).objectFit,smDebug().studio]:null})()")
        check(bool(r) and r[0] == 'blob:' and r[1] >= 2 and r[2] is False and r[3] and r[4], 'test bed: embedded video plays (muted, looping)', r)
        await tb.evaluate("document.hasFocus=()=>false;window.dispatchEvent(new Event('blur'))"); await tb.wait_for_timeout(150)
        check(await tb.evaluate("document.querySelector('[data-sm-bg-video]').paused"), 'test bed: video pauses when Spotify is not the active window')
        await tb.evaluate("document.hasFocus=()=>true;window.dispatchEvent(new Event('focus'))"); await tb.wait_for_timeout(300)
        check(not await tb.evaluate("document.querySelector('[data-sm-bg-video]').paused"), 'test bed: video plays again on focus')
        check(not tb.errs and not (await tb.evaluate('smDebug().errors')), 'no theme.js errors (video)', tb.errs)
        await tb.close()
        # link instead of a file
        await pg.click('#vrm'); await pg.wait_for_timeout(100)
        check(await ev("O.vid===''&&O.wall!=='Video'"), 'Remove video clears it')
        # serve the clip over http (a page made with set_content may not load file: videos; Spotify uses https links anyway)
        class Q(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a): pass
        H = functools.partial(Q, directory=OUT)
        srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
        url = 'http://127.0.0.1:%d/clip.webm' % srv.server_address[1]
        await pg.fill('#o_bgVu', url); await pg.wait_for_timeout(800)
        st = await ev("[O.wall,document.querySelector('.pv-bgv').readyState]")
        check(st[0] == 'Video' and st[1] >= 2, 'a video link switches to Video and plays in the preview', st)
        js = await ev('tjs()'); css = await ev('css(0)')
        tb = await open_tb(b, css, js, {'names': 'mapped', 'nav': 'grid', 'apps': 'hist', 'route': '/'}, width=1200); await tb.wait_for_timeout(1500)
        r = await tb.evaluate("(()=>{const v=document.querySelector('[data-sm-bg-video]');return v?[v.src.startsWith('http:'),v.readyState]:null})()")
        check(bool(r) and r[0] and r[1] >= 2, 'test bed: a video link plays', r)
        await tb.close(); srv.shutdown()
        # everything off again: no studio CSS, no layer
        await ev("O.wall='Aurora';O.bgFv=0;O.bgFg=0;O.bgFo=0;O.bgVu='';setOpts();paint()")
        check('[data-sm-bg]' not in await ev('css(0)') and await ev("JSON.parse(tjs().split('const CFG = ')[1].split(';\\n')[0]).studio===null") if 'const CFG = ' in await ev('tjs()') else '[data-sm-bg]' not in await ev('css(0)'), 'nothing studio-related is exported when it is not used')
        check(not errs, 'no page errors', errs)
        await b.close()
    print('FAILS', len(fails))
    for f in fails: print('  ', f)
if __name__ == "__main__": asyncio.run(main())
