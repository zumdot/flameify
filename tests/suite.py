import os, sys, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import SRC, TOOL, OUT
import asyncio, sys, itertools, io, zipfile, base64
sys.path.insert(0,'.')
from mock import MOCK, SPICE, HOSTILE
from playwright.async_api import async_playwright
SRC=SRC
PAINT='''sel=>{const e=typeof sel==='string'&&sel[0]!=='#'&&sel[0]!=='.'?document.getElementById(sel):document.querySelector(sel);if(!e)return 'MISSING';const c=getComputedStyle(e);const bg=c.backgroundImage!=='none'&&/text/.test(c.webkitBackgroundClip||c.backgroundClip)?c.backgroundPosition:'';return c.webkitTextFillColor+'|'+bg+'|'+c.filter}'''
async def moving(pg,ids,n=4,gap=200):
    out={i:set() for i in ids}
    for _ in range(n):
        for i in ids: out[i].add(await pg.evaluate(PAINT,i))
        await pg.wait_for_timeout(gap)
    return {i:len(v)>1 for i,v in out.items()}
async def spot(b,css,code,hostile=True,mock=MOCK):
    p2=await b.new_page(); errs=[]; p2.on('pageerror',lambda e:errs.append(str(e)[:140]))
    await p2.set_content(mock.replace('HOSTILE',HOSTILE if hostile else '')); await p2.add_style_tag(content=css)
    await p2.evaluate(SPICE)
    if code: await p2.add_script_tag(content=code)
    await p2.wait_for_timeout(400)
    return p2,errs
async def main():
    fails=[]; counts={}
    async with async_playwright() as p:
        b=await p.chromium.launch(); pg=await b.new_page(viewport={'width':1360,'height':900}); await pg.add_init_script("try{localStorage.setItem('sm-agreed-2','1')}catch(e){}")  # skip the first-visit notice
        perr=[]; pg.on('pageerror',lambda e:perr.append(str(e)[:160])); pg.on('console',lambda m: perr.append('console:'+m.text[:120]) if m.type=='error' else None)
        await pg.goto('file://'+SRC); await pg.wait_for_timeout(600); await pg.evaluate('openPlaylist()')  # the preview opens on Home; these checks use the playlist rows

        # ---- A. exported files on the Spotify-like mock: every rainbow combination ----
        n=0
        for pal,smooth,style,ta,target in itertools.product(['classic','neon','pastel','theme','custom'],[1,0],['cycle','gradient'],['playing','all'],['active','both']):
            await pg.evaluate(f"O.rbT=1;O.rbN=1;O.rbV=1;O.rbB=0;O.rbE=0;O.rbP='{pal}';O.rbC=['#ff0000','#00ff00','#0000ff'];O.rbG={smooth};O.rbTS='{style}';O.rbTA='{ta}';O.rbTarget='{target}';setOpts();paint()")
            css=await pg.evaluate('css(0)'); code=await pg.evaluate('tjs()')
            p2,errs=await spot(b,css,code)
            m=await moving(p2,['t2','np','vt','t1'],n=3,gap=180)
            want={'t2':True,'np':True,'vt':True,'t1':ta=='all'}
            dbg=await p2.evaluate('smDebug()')
            if m!=want or errs or dbg['errors']: fails.append(('A',pal,smooth,style,ta,target,m,errs,dbg['errors']))
            # the <a> wrapper must not be animated as well (that doubled the speed before)
            dbl=await p2.evaluate("getComputedStyle(document.querySelector('#r2 a.main-trackList-rowTitle')).animationName")
            if dbl!='none': fails.append(('A-double',pal,smooth,style,ta,dbl))
            await p2.close(); n+=1
        counts['A rainbow combos on Spotify mock']=n

        # ---- B. smoothness of the color cycle + pause + CSS-only fallback ----
        await pg.evaluate("O.rbT=1;O.rbN=1;O.rbV=1;O.rbB=1;O.rbE=1;O.rbNC=1;O.rbS='both';O.rbP='custom';O.rbC=['#ff0000','#00ff00','#0000ff'];O.rbG=1;O.rbTS='cycle';O.rbTA='playing';O.rbTarget='active';O.rbSp=4;setOpts();paint()")
        css=await pg.evaluate('css(0)'); code=await pg.evaluate('tjs()')
        p2,errs=await spot(b,css,code)
        cols=[]
        for _ in range(40):
            c=await p2.evaluate("getComputedStyle(document.getElementById('t2')).webkitTextFillColor"); cols.append([float(x) for x in c[c.index('(')+1:-1].split(',')[:3]]); await p2.wait_for_timeout(50)
        steps=[max(abs(a-b2) for a,b2 in zip(x,y)) for x,y in zip(cols,cols[1:])]
        counts['B max colour step per 50ms (0-255)']=round(max(steps)); counts['B distinct colours in 2s']=len({tuple(c) for c in cols})
        if max(steps)>60 or len({tuple(c) for c in cols})<20: fails.append(('B-smooth',max(steps)))
        st=lambda sel,pe=None:p2.evaluate("([s,pe])=>getComputedStyle(document.querySelector(s),pe).animationPlayState",[sel,pe])
        run=[await st('#t2'),await st('#r2','::before'),await st('#r2','::after'),await st('#np'),await st('#vt'),await st('#cv','::after'),await st('.sm-pbL .sm-fill','::before')]
        await p2.evaluate("document.documentElement.setAttribute('data-sm-paused','')")
        pau=[await st('#t2'),await st('#r2','::before'),await st('#r2','::after'),await st('#np'),await st('#vt'),await st('#cv','::after'),await st('.sm-pbL .sm-fill','::before')]
        counts['B pause']=f"running={run.count('running')}/7 paused={pau.count('paused')}/7"
        if run.count('running')!=7 or pau.count('paused')!=7: fails.append(('B-pause',run,pau))
        await p2.close()
        # CSS only (theme.js not loaded): playing icon fallback, inner title only
        mock2=MOCK.replace('<span class="main-trackList-number">2</span>','<img class="main-trackList-playingIcon">')
        p2,errs=await spot(b,css,None,mock=mock2)
        m=await moving(p2,['t2','t1'],n=3)
        dbl=await p2.evaluate("getComputedStyle(document.querySelector('#r2 a.main-trackList-rowTitle')).animationName")
        counts['B CSS-only fallback']=f"playing title moves={m['t2']} other={m['t1']} wrapper={dbl}"
        if not m['t2'] or m['t1'] or dbl!='none': fails.append(('B-fallback',m,dbl))
        await p2.close()

        # ---- C. theme.js robustness: empty app, a broken part must not stop the others ----
        p2=await b.new_page(); errs=[]; p2.on('pageerror',lambda e:errs.append(str(e)[:140]))
        await p2.set_content('<div class="Root__top-container"><div class="Root__main-view"></div></div>'); await p2.evaluate(SPICE.replace('document.getElementById','(x=>document.getElementById(x)||{firstChild:{},className:""})'))
        await p2.add_script_tag(content=code); await p2.wait_for_timeout(500)
        d=await p2.evaluate('smDebug()'); 
        if errs or d['errors']: fails.append(('C-empty',errs,d['errors']))
        await p2.close()
        p2,errs=await spot(b,css,None)
        await p2.evaluate("Object.defineProperty(document.querySelector('.Root__globalNav'),'querySelector',{value(){throw new Error('boom')}})")
        await p2.add_script_tag(content=code); await p2.wait_for_timeout(500)
        d=await p2.evaluate('smDebug()'); m=await moving(p2,['t2','np'],n=3)
        counts['C isolation']=f"topBar error caught={'topBar' in d['errors']} rainbow still on={m['t2'] and m['np']}"
        if errs or 'nav' not in d['errors'] or not (m['t2'] and m['np']): fails.append(('C-isolation',errs,d['errors'],m))
        await p2.close()

        # ---- D. live preview: every title rainbow combination ----
        n=0
        for pal,smooth,style,ta in itertools.product(['classic','theme','custom'],[1,0],['cycle','gradient'],['playing','all']):
            for flags in [(1,1,1),(1,0,0),(0,1,0),(0,0,1),(0,0,0)]:
                await pg.evaluate(f"O.rbT={flags[0]};O.rbN={flags[1]};O.rbV={flags[2]};O.rbP='{pal}';O.rbG={smooth};O.rbTS='{style}';O.rbTA='{ta}';setOpts();paint()")
                m=await moving(pg,['#pv .pv-row.now b','#pv .pv-row:not(.h):not(.now) b','#pv .pv-np b','#pv .pv-rmeta b'],n=3,gap=150)
                want=[bool(flags[0]),bool(flags[0]) and ta=='all',bool(flags[1]),bool(flags[2])]
                if list(m.values())!=want: fails.append(('D',pal,smooth,style,ta,flags,list(m.values()),want))
                n+=1
        counts['D preview combos']=n

        # ---- E. every control, both files stay valid; zip is a real zip ----
        await pg.reload(); await pg.wait_for_timeout(500); await pg.evaluate('openPlaylist()')
        res=await pg.evaluate('''()=>{const bad=[];const check=tag=>{try{const c=css(0);const sh=new CSSStyleSheet();sh.replaceSync(c);
              const want=(c.match(/^[^@\\n\\/ ][^\\n]*\\{[^\\n]*\\}\\s*$/gm)||[]).length;if(sh.cssRules.length<want)bad.push(tag+': dropped rules '+sh.cssRules.length+'/'+want);
              new Function(tjs());ini();inst();if(/undefined|NaN|\\[object/.test(c))bad.push(tag+': bad token '+(c.match(/.{30}(undefined|NaN|\\[object).{20}/)||[''])[0])}catch(e){bad.push(tag+': '+e.message)}};
          const els=[...document.querySelectorAll('[data-o]')];let n=0;
          els.forEach(el=>{const k=el.dataset.o;
            if(el.type==='checkbox'){el.checked=!el.checked;el.dispatchEvent(new Event('input',{bubbles:true}));check(k+' toggle');n++}
            else if(el.tagName==='SELECT'){[...el.options].forEach(o=>{el.value=o.value;el.dispatchEvent(new Event('input',{bubbles:true}));check(k+'='+o.value);n++})}
            else if(el.type==='range'){[el.min,el.max].forEach(v=>{el.value=v;el.dispatchEvent(new Event('input',{bubbles:true}));check(k+'='+v);n++})}});
          const keys=els.map(e=>e.dataset.o),missing=[...new Set(keys)].filter(k=>!(k in O));
          return {steps:n,bad:bad.slice(0,10),missing}}''')
        counts['E control states checked']=res['steps']
        if res['bad'] or res['missing']: fails.append(('E',res))
        z=await pg.evaluate('''async()=>{const b=zip('T');const u=new Uint8Array(await b.arrayBuffer());let s='';u.forEach(x=>s+=String.fromCharCode(x));return [btoa(s),css(0),tjs(),ini()]}''')
        zf=zipfile.ZipFile(io.BytesIO(base64.b64decode(z[0])))
        names=zf.namelist(); ok=zf.testzip() is None and zf.read('T/user.css').decode()==z[1] and zf.read('T/theme.js').decode()==z[2] and zf.read('T/color.ini').decode()==z[3]
        counts['E zip']=f"{names} intact={ok}"
        if not ok: fails.append(('E-zip',names))

        # ---- F. page health ----
        await pg.reload(); await pg.wait_for_timeout(500); await pg.evaluate('openPlaylist()')
        for sel in ['.pv-row:nth-of-type(5)','.pp','.cb.nx','.cb.pr','.cb.sh','.cb.rp','.pv-lib:nth-of-type(3)']:
            try: await pg.click('#pv '+sel,timeout=1500)
            except Exception as e: fails.append(('F-click',sel,str(e)[:80]))
        for t in ['col','gls','lay','ply','mot','spd']:
            await pg.click(f'[data-tab="{t}"]')
            for i in range(await pg.locator('#subseg [data-sub]').count()): await pg.click(f'#subseg [data-sub="{i}"]')
        ids=await pg.evaluate("(()=>{const m={};document.querySelectorAll('[id]').forEach(e=>m[e.id]=(m[e.id]||0)+1);return Object.keys(m).filter(k=>m[k]>1)})()")
        await pg.set_viewport_size({'width':390,'height':800}); await pg.wait_for_timeout(300)
        ov=await pg.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth")
        counts['F page']=f"errors={len(perr)} duplicate ids={ids} phone overflow={ov}px"
        if perr or ids or ov>1: fails.append(('F',perr[:4],ids,ov))
        await b.close()
    globals()['perr']=perr
    for k,v in counts.items(): print(f"{k}: {v}")
    print('FAILS',len(fails)); [print('  ',f) for f in fails[:14]]
    print('PAGE ERRORS',perr[:6])
asyncio.run(main())
