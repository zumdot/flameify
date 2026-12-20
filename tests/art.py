import os, sys, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import SRC, TOOL, OUT
import asyncio, json, sys
from playwright.async_api import async_playwright
SRC=sys.argv[1] if len(sys.argv)>1 else SRC
PNG="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
def rows(named):
    c='class="main-trackList-trackListRow"' if named else 'class="zq81" data-testid="tracklist-row"'
    return ''.join(f'<div role="row"><div {c} style="display:flex;gap:12px;height:48px;align-items:center"><div>{i}</div><div style="display:flex;gap:8px"><img id="cov{i}" class="{"main-trackList-rowImage" if named else "im3"}" src="{PNG}" width="40" height="40"><div><a href="/track/{i}"><div>Song {i}</div></a></div></div><div id="pc{i}" class="{"main-trackList-rowPlayCount" if named else "c5"}">{123456789-i*1000:,}</div><div>3:4{i}</div></div></div>' for i in (1,2,3))
def page(named):
    n=(lambda a,b:a if named else b)
    bg=f'<div id="bg" class="{n("main-entityHeader-background main-entityHeader-gradient","k3x")}" style="position:absolute;inset:0;background-image:url({PNG});background-size:cover"></div>'
    under=f'<div class="under-main-view" style="position:absolute;left:336px;top:72px;right:8px;height:340px"><div class="u1" style="height:100%"><div id="bg" class="u2" style="height:100%;background-image:url({PNG});background-size:cover"></div></div></div>' if named else ''
    return f'''<style>:root{{--spice-button:#1db954;--spice-main:#121212;--spice-text:#fff}}body{{margin:0;background:#111;color:#fff;font:14px sans-serif}}</style>
<div class="Root__top-container" style="position:relative;height:900px"><div class="Root__globalNav" style="height:64px"></div>{under}
<div class="Root__main-view" style="position:absolute;left:336px;top:72px;right:8px;height:820px;overflow:auto">
 <section class="{n("artist-artistOverview-overview","s0aa")}">
  <div id="header" class="{n("main-entityHeader-container main-entityHeader-withBackgroundImage","hd9")}" style="height:340px;display:flex;align-items:flex-end;position:relative;padding:0 24px 24px;box-sizing:border-box">
   {"" if named else bg}
   <div id="hdr" class="{n("main-entityHeader-headerText","t7")}" style="z-index:1">
     <span id="badge" class="{n("artist-artistVerifiedBadge-wrapper","vb")}" style="display:flex;gap:6px"><svg width="16" height="16"></svg><span>Verified Artist</span></span>
     <span class="{n("main-entityHeader-title","tt")}"><h1 id="name" style="font-size:96px;line-height:1;margin:0">Dei V</h1></span>
     <span id="mon" class="{n("main-entityHeader-detailsText","ml")}" style="display:block">12,345,678 monthly listeners</span></div></div>
  <div class="{n("main-actionBar-ActionBarRow","ab")}" style="display:flex;gap:16px;padding:24px;align-items:center"><button aria-label="Play" id="play" style="width:56px;height:56px"><svg width="20" height="20"></svg></button><button aria-label="Shuffle" id="shuf"><svg width="20" height="20"></svg></button><button id="fol" data-encore-id="buttonSecondary" style="background:transparent;border:1px solid #777;color:#fff;border-radius:99px;padding:6px 16px"><span>Follow</span></button><button aria-label="More"><svg width="20" height="20"></svg></button></div>
  <h2>Popular</h2><div role="grid" class="gl">{rows(named)}</div>
 </section></div><div class="Root__now-playing-bar"></div></div>'''
SPICE='''window.__copied="";window.__ls=[];window.Spicetify={showNotification(m){window.__note=m},Player:{data:{item:{uri:"spotify:track:a",name:"x"}},addEventListener(){},getProgressPercent:()=>0.4,getVolume:()=>0.6},
 Platform:{version:"1.2.92.148",ClipboardAPI:{copy(t){window.__copied=t}},History:{location:{pathname:"/artist/abc"},listen(f){window.__ls.push(f)}}}};
window.__go=p=>{Spicetify.Platform.History.location.pathname=p;window.__ls.forEach(f=>f())};0'''
Q='''()=>{const g=id=>document.getElementById(id),c=id=>g(id)?getComputedStyle(g(id)):null,av=document.querySelector('[data-sm-a="avatar"]'),ar=av&&av.getBoundingClientRect(),nr=g('name').getBoundingClientRect();
 return {name:c('name').fontSize,badge:c('badge').display,mon:c('mon').display,cov:c('cov1').display,cov3:c('cov3').display,pc:c('pc1').visibility,pc3:c('pc3').visibility,fol:c('fol').backgroundColor,folText:getComputedStyle(g('fol').querySelector('span')).color,
  bgFilter:(()=>{const f=[];for(let n=g('bg');n&&n!==document.body;n=n.parentElement){const v=getComputedStyle(n).filter;if(v!=='none')f.push(v)}return f.join(' ')||'none'})(),bgOpacity:c('bg').opacity,header:Math.round(g('header').getBoundingClientRect().height),bgH:Math.round(g('bg').getBoundingClientRect().height),
  avatar:av?{w:Math.round(ar.width),h:Math.round(ar.height),round:getComputedStyle(av).borderRadius,img:getComputedStyle(av).backgroundImage.slice(0,14),leftOfName:ar.right<=nr.left+1,insideHeader:g('header').contains(av),vCentre:Math.abs((ar.top+ar.bottom)/2-(g('hdr').getBoundingClientRect().top+g('hdr').getBoundingClientRect().bottom)/2)<2}:null,
  marks:[...document.querySelectorAll('[data-sm-a]')].map(e=>e.getAttribute('data-sm-a')).sort().join(','),pageAttr:document.documentElement.getAttribute('data-sm-page'),play:c('play').backgroundColor,dbg:smDebug()}}'''
CASES=[
 ('defaults (nothing should change; fill + Spotify\'s own picture)','O.afit="fill";O.aph="spotify"',lambda r,b:r['marks']=='' and all(r[k]==b[k] for k in ['name','badge','mon','cov','pc','fol','bgFilter','bgOpacity','header'])),
 ('artist name size 40','O.atsOn=1;O.ats=40',lambda r,b:r['name']=='40px'),
 ('hide Verified badge','O.aver=0',lambda r,b:r['badge']=='none' and r['mon']!='none' and r['name']==b['name']),
 ('hide monthly listeners','O.amon=0',lambda r,b:r['mon']=='none' and r['badge']!='none'),
 ('hide covers on popular songs','O.acov=0',lambda r,b:r['cov']=='none' and r['cov3']=='none'),
 ('hide play counts','O.apc=0',lambda r,b:r['pc']=='hidden' and r['pc3']=='hidden'),
 ('Follow button filled','O.afol="filled"',lambda r,b:r['fol']=='rgb(29, 185, 84)' and r['folText']=='rgb(18, 18, 18)' and r['play']==b['play']),
 ('Follow button glass','O.afol="glass"',lambda r,b:r['fol']=='rgba(255, 255, 255, 0.12)' and r['play']==b['play']),
 ('picture grayscale + blur + dim','O.ags=100;O.ablur=10;O.adim=60',lambda r,b:'grayscale(1)' in r['bgFilter'] and 'blur(10px)' in r['bgFilter'] and 'brightness(0.7)' in r['bgFilter']),
 ('banner height 200','O.afit="fill";O.abh=200',lambda r,b:r['header']==200 and r['bgH']==200),
 ('banner height 480','O.afit="fill";O.abh=480',lambda r,b:r['header']==480 and r['bgH']==480),
 ('no picture','O.ahs="none"',lambda r,b:r['bgOpacity']=='0' and r['header']<b['header'] and r['avatar'] is None),
 ('everything at once','O.ahs="none";O.atsOn=1;O.ats=48;O.aver=0;O.amon=0;O.acov=0;O.apc=0;O.afol="filled";O.ags=100',lambda r,b:r['name']=='48px' and r['badge']=='none' and r['mon']=='none' and r['cov']=='none' and r['pc']=='hidden' and r['fol']=='rgb(29, 185, 84)' and r['bgOpacity']=='0'),
]
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(); pg=await b.new_page(viewport={'width':1360,'height':900})
        await pg.goto('file://'+SRC); await pg.wait_for_timeout(600)
        defaults=await pg.evaluate("JSON.stringify(Object.fromEntries(Object.keys(ADEF).map(k=>[k,O[k]])))")
        tot=0; bad=[]
        for named in (False,True):
            label='Spotify/Hazy class names' if named else 'scrambled class names'
            for name,setup,ok in CASES:
                await pg.evaluate("Object.assign(O,"+defaults+");"+setup+";setOpts();paint()")
                css=await pg.evaluate('css(0)'); code=await pg.evaluate('tjs()')
                p2=await b.new_page(viewport={'width':1300,'height':920}); errs=[]; p2.on('pageerror',lambda e:errs.append(str(e)[:140]))
                await p2.set_content(page(named)); await p2.evaluate(SPICE)
                base=await p2.evaluate(Q.replace("dbg:smDebug()","dbg:{}"))
                await p2.add_style_tag(content=css); await p2.add_script_tag(content=code); await p2.wait_for_timeout(400)
                r=await p2.evaluate(Q); tot+=1
                good=False
                try: good=bool(ok(r,base))
                except Exception as e: errs.append('check: '+str(e))
                if not good or errs or r['dbg']['errors']: bad.append((label,name,{k:r[k] for k in ['name','badge','mon','cov','pc','fol','bgFilter','bgOpacity','header','bgH','avatar','marks']},errs,r['dbg']['errors'],r['dbg'].get('artist')))
                if name=='everything at once':
                    # leave the artist page: every change must be undone
                    await p2.evaluate('__go("/playlist/1")'); await p2.wait_for_timeout(900)
                    r2=await p2.evaluate(Q); tot+=1
                    if not (r2['marks']=='' and r2['pageAttr']=='playlist' and r2['name']==base['name'] and r2['badge']==base['badge'] and r2['fol']==base['fol'] and r2['avatar'] is None and r2['cov']==base['cov']): bad.append((label,'leaving the artist page undoes it',r2['marks'],r2['pageAttr'],r2['name'],r2['fol']))
                    await p2.evaluate('__go("/artist/zzz")'); await p2.wait_for_timeout(900)
                    r3=await p2.evaluate(Q); tot+=1
                    if not (r3['name']=='48px' and r3['bgOpacity']=='0'): bad.append((label,'coming back re-applies it',r3['name'],r3['marks']))
                    # diagnostic report
                    rep=await p2.evaluate("(()=>{const r=smReport();return {keys:Object.keys(r),artist:Object.keys(r.artistPage||{}),size:window.__copied.length,valid:!!JSON.parse(window.__copied).topBar,note:window.__note}})()")
                    await p2.keyboard.down('Control'); await p2.keyboard.down('Alt'); await p2.evaluate('window.__copied=""'); await p2.keyboard.press('r'); await p2.keyboard.up('Alt'); await p2.keyboard.up('Control')
                    rep['shortcut copies']=await p2.evaluate('window.__copied.length>100'); print(f'[{label}] report:',rep)
                await p2.close()
        print(f'artist checks: {tot}, failed: {len(bad)}'); [print('  ',x) for x in bad[:12]]
        await b.close()
asyncio.run(main())
