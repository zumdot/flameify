import os, sys, pathlib, threading, functools, base64
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import TOOL, OUT
# User requests (Dec 2026), on mock pages:
#  - background videos did not load in Spotify: a file inside theme.js is now unpacked without fetch (Spotify's security
#    rules may block it), each video is tried a second way, and a failure shows a notification and goes into the report
#  - brightness / contrast / saturation also apply to the video; new Sharpness (baked once into pictures, live on video)
#  - snow direction (wind)
#  - grey "now playing" icon reaches newer icon kinds; the report lists the icon
# Usage: python tests/batch6.py [path/to/index.html]
import asyncio
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from tbh import open_tb
from playwright.async_api import async_playwright
tool_url = pathlib.Path(sys.argv[1]).resolve().as_uri() if len(sys.argv) > 1 else TOOL
BASE = {'names': 'mapped', 'nav': 'grid', 'apps': 'hist'}
MAKE_CLIP = """async()=>{const c=document.createElement('canvas');c.width=320;c.height=180;const g=c.getContext('2d'),s=c.captureStream(30),
 r=new MediaRecorder(s,{mimeType:'video/webm;codecs=vp8'}),parts=[];r.ondataavailable=e=>parts.push(e.data);let n=0;
 const t=setInterval(()=>{g.fillStyle='hsl('+(n*12)+',70%,50%)';g.fillRect(0,0,320,180);g.fillStyle='#fff';g.fillRect(n*8%320,60,40,40);n++},33);
 r.start();await new Promise(z=>setTimeout(z,1300));r.stop();await new Promise(z=>r.onstop=z);clearInterval(t);
 const b=new Blob(parts,{type:'video/webm'});return await new Promise(z=>{const f=new FileReader();f.onload=()=>z(f.result);f.readAsDataURL(b)})}"""
async def main():
    fails = []
    def check(ok, what, *info):
        print(('ok   ' if ok else 'FAIL ') + what, *[str(i)[:170] for i in info])
        if not ok: fails.append((what,) + info)
    srv = ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(SimpleHTTPRequestHandler, directory=OUT))
    srv.RequestHandlerClass.log_message = lambda *a: None
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
        pg = await b.new_page(viewport={'width': 1440, 'height': 1000})
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
        await pg.add_init_script("try{localStorage.setItem('sm-agreed-2','1')}catch(e){}")
        await pg.goto(tool_url); await pg.wait_for_timeout(700)
        ev = pg.evaluate
        async def setp(js, wait=250):
            await ev(js + ";setOpts();paint()"); await pg.wait_for_timeout(wait)
        async def tb(cfg=None, wait=900, pre=''):
            css = await ev('css(0)'); js = await ev('tjs()')
            t = await open_tb(b, css, pre + js, dict(BASE, **(cfg or {'route': '/'})), width=1360); await t.wait_for_timeout(wait); return t
        clip = await ev(MAKE_CLIP)
        check(clip.startswith('data:video/webm;base64,') and len(clip) > 2000, 'made a small test video', len(clip))
        with open(os.path.join(OUT, 'clip.webm'), 'wb') as f: f.write(base64.b64decode(clip.split(',', 1)[1]))
        VSTATE = "(()=>{const v=document.querySelector('[data-sm-bg-video]'),d=smDebug();return {video:d.studio&&d.studio.video,formats:d.studio&&d.studio.formats,src:v&&v.src.slice(0,5),t:v&&v.currentTime,filter:v&&getComputedStyle(v).filter,toasts:(TB.toasts||[]).filter(x=>x.indexOf('video')>=0)}})()"

        # ---- video: embedded file, link, broken file
        await setp("O.gl=1;O.bgP=0;O.wall='Video';O.bgVu='';O.vid=" + repr(clip) + ";O.vidInfo='test'", 400)
        c = await ev('css(0)')
        check('[data-sm-bg-video] {' in c and 'filter: contrast(50%) saturate(70%) brightness(120%)' in c.split('[data-sm-bg-video] {')[1][:300], 'video gets brightness / contrast / saturation in user.css', c.split('[data-sm-bg-video] {')[1][:200])
        t = await tb(wait=2500)
        v = await t.evaluate(VSTATE)
        check(v['video'] == 'playing (file)' and v['src'] == 'blob:' and v['t'] > 0, 'embedded video plays (unpacked into a blob address)', v)
        check('contrast(0.5)' in v['filter'] and 'saturate(0.7)' in v['filter'], 'the colour settings show on the video', v['filter'])
        check(v['formats'] and v['formats']['webm'] != 'no', 'report lists which video formats Spotify can play', v['formats'])
        check(not t.errs, 'test bed: no page errors', t.errs); await t.close()
        t = await tb(wait=2500, pre='window.fetch=function(){return Promise.reject(new TypeError("blocked by security rules"))};')
        v = await t.evaluate(VSTATE)
        check(v['video'] == 'playing (file)' and v['t'] > 0, 'embedded video still plays when fetch is blocked (the old way failed here)', v); await t.close()
        await setp("O.vid='';O.vidInfo='';O.bgVu='http://127.0.0.1:%d/clip.webm'" % port, 300)
        t = await tb(wait=2500)
        v = await t.evaluate(VSTATE)
        check(v['video'] == 'playing (link)' and v['t'] > 0, 'video link plays', v); await t.close()
        await setp("O.bgVu='http://127.0.0.1:%d/missing.webm'" % port, 300)
        t = await tb(wait=2500)
        v = await t.evaluate(VSTATE)
        check(v['video'].startswith('could not be played') and 'link downloaded first' in v['video'] and len(v['toasts']) == 1, 'broken link: both ways tried, one notification, reason in the report', v)
        rep = await t.evaluate("smReport&&smReport()") if False else None
        check(not t.errs, 'test bed: no page errors', t.errs); await t.close()
        await setp("O.bgVu='';O.vid='data:video/webm;base64,AAAAAAAAAAAAAAAA';O.vidInfo='bad'", 300)
        t = await tb(wait=2500)
        v = await t.evaluate(VSTATE)
        check(v['video'].startswith('could not be played') and len(v['toasts']) == 1, 'broken file: tells the user once', v)
        check(not t.errs, 'test bed: no page errors', t.errs); await t.close()

        # ---- sharpness
        await setp("O.vid=" + repr(clip) + ";O.vidInfo='test';O.wsh=60", 400)
        c = await ev('css(0)')
        check('filter: url(#sm-sharp) contrast(50%)' in c, 'video sharpness: filter in user.css', c.split('[data-sm-bg-video] {')[1][:200])
        t = await tb(wait=2500)
        s = await t.evaluate("(()=>{const m=document.querySelector('#sm-sharp feConvolveMatrix'),v=document.querySelector('[data-sm-bg-video]');return [m&&m.getAttribute('kernelMatrix'),getComputedStyle(v).filter,smDebug().studio.video]})()")
        check(s[0] == '0 -0.540 0 -0.540 3.160 -0.540 0 -0.540 0' and 'url' in s[1] and s[2] == 'playing (file)', 'Spotify: sharpness filter added once and used by the video', s); await t.close()
        pv = await ev("[getComputedStyle(document.querySelector('.pv')).getPropertyValue('--wshf').trim(),document.getElementById('pv-sharpk').getAttribute('kernelMatrix'),getComputedStyle(document.querySelector('.pv-bgv')).filter]")
        check(pv[0] == 'url(#pv-sharp)' and pv[1].startswith('0 -0.540') and 'url' in pv[2] and 'contrast(0.5)' in pv[2], 'preview: video sharpened and colour-adjusted', pv)
        await setp("O.vid='';O.vidInfo='';O.wall='Aurora';O.wsh=0", 300)
        t = await tb(wait=1800)
        plain = await t.evaluate("[smDebug().wallpaper,getComputedStyle(document.documentElement).getPropertyValue('--sm-wall-baked').slice(0,9)]"); await t.close()
        await setp("O.wsh=80", 300)
        check('pv-sharp' in await ev("getComputedStyle(document.querySelector('.pv'),'::before').filter"), 'preview: wallpaper sharpened')
        t = await tb(wait=1800)
        sh = await t.evaluate("[smDebug().wallpaper,getComputedStyle(document.documentElement).getPropertyValue('--sm-wall-baked').slice(0,9),smDebug().wallSharpen,!!document.getElementById('sm-sharp')]")
        check(sh[0].startswith('blurred once') and sh[1] == 'url("blob' and sh[2] is None and not sh[3], 'Spotify: wallpaper sharpened once while baking (no live filter)', plain, sh)
        check(not t.errs, 'test bed: no page errors', t.errs); await t.close()
        k = await ev("""(()=>{const c=document.createElement('canvas');c.width=c.height=8;const g=c.getContext('2d');g.fillStyle='#808080';g.fillRect(0,0,8,8);g.fillStyle='#a0a0a0';g.fillRect(4,0,4,8);
          const d=g.getImageData(0,0,8,8),s=d.data,o=s.slice(),r=32,kk=.5,cc=3;for(let y=1;y<7;y++)for(let x=1;x<7;x++){const i=y*r+x*4;for(let j=i;j<i+3;j++)s[j]=cc*o[j]-kk*(o[j-4]+o[j+4]+o[j-r]+o[j+r])}
          return [s[4*32+3*4],s[4*32+4*4]]})()""")
        check(k[0] < 128 and k[1] > 160, 'sharpen formula: the edge gets more contrast', k)
        await setp("O.wsh=0", 200)

        # ---- snow direction
        await setp("O.bgFs=1;O.bgFd=0", 300)
        c = await ev('css(0)')
        check('[data-sm-bg-snow] { inset' not in c, 'snow straight down: no tilt rule')
        a = await ev("getComputedStyle(document.querySelector('.pv-bgs')).transform")
        await setp("O.bgFd=25", 300)
        c = await ev('css(0)')
        b2 = await ev("[getComputedStyle(document.querySelector('.pv-bgs')).transform,getComputedStyle(document.querySelector('.pv-bgs')).top]")
        check('[data-sm-bg-snow] { inset: calc(-50vw * 0.423 - 20px) calc(-50vh * 0.423 - 20px); transform: rotate(-25deg); }' in c, 'snow direction in user.css (tilted and oversized so no corner shows)')
        check(a in ('none', 'matrix(1, 0, 0, 1, 0, 0)') and b2[0] != 'none' and b2[1].startswith('-'), 'preview: snow tilts with the wind', a, b2)
        t = await tb(wait=1200)
        sn = await t.evaluate("(()=>{const e=document.querySelector('[data-sm-bg-snow]'),r=e.getBoundingClientRect();return [getComputedStyle(e).transform,Math.round(r.left),Math.round(r.right)-innerWidth]})()")
        check(sn[0] != 'none' and sn[1] < 0 and sn[2] > 0, 'Spotify: snow layer tilted and covers the window', sn); await t.close()
        await setp("O.bgFs=0;O.bgFd=0", 200)

        # ---- grey playing icon
        await setp("O.eqg=1", 200)
        t = await tb({'route': '/playlist/p1'}, 900)
        g = await t.evaluate("""(()=>{const box=document.createElement('div');box.innerHTML='<div class="main-trackList-rowSectionIndex"><svg width="10" height="10"></svg></div><div data-testid="tracklist-row"><div aria-colindex="1"><canvas width="4" height="4"></canvas></div></div><img class="x7PlayingIcon-new" src="data:,">';
          document.body.appendChild(box);return [...box.querySelectorAll('svg,canvas,img')].map(e=>getComputedStyle(e).filter)})()""")
        check(g == ['grayscale(1)'] * 3, 'grey playing icon: newer icon kinds (drawn icon, canvas, renamed class) are greyed too', g)
        r = await t.evaluate("(()=>{const i=document.createElement('img');i.className='main-trackList-playingIcon';document.querySelector('main, .Root__main-view').appendChild(i);return typeof smReport})()")
        check(not t.errs, 'test bed: no page errors', t.errs); await t.close()
        await setp("O.eqg=0", 200)
        saved = await ev('settingsJson()'); st = await ev(f"cleanSettings({saved})")
        check(not st['skipped'], 'saved settings with the new options import again', st['skipped'])
        check(not errs, 'tool: no page errors', errs)
        await b.close()
    srv.shutdown()
    print('FAILS', len(fails))
    sys.exit(1 if fails else 0)
asyncio.run(main())
