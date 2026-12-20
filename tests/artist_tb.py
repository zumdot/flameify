import os, sys, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import SRC, TOOL, OUT
# Artist page on the test bed: every option, with and without theme.js, readable and hashed class names.
import asyncio, sys
sys.path.insert(0,'.')
from tbh import open_tb
from playwright.async_api import async_playwright
TOOL=TOOL
Q='''()=>{const q=s=>document.querySelector(s),cs=e=>e?getComputedStyle(e):null,name=q('h1'),pic=q('.tb-heroImg'),wrap=pic&&pic.parentElement,
  badge=q('.tb-verified'),mon=[...document.querySelectorAll('.tb-heroText > *')].find(e=>/monthly|mensuales/.test(e.textContent)),cov=q('[data-testid=popular-tracks] .tb-rowImg'),pc=q('[data-testid=popular-tracks] .tb-plays > div'),fol=q('.tb-follow'),av=q('[data-sm-art-avatar]'),hero=q('.tb-hero');
  const ar=av&&av.getBoundingClientRect(),nr=name&&name.getBoundingClientRect();
  return {name:cs(name).fontSize,picFilter:(()=>{const f=[];for(let n=pic;n&&n!==document.body;n=n.parentElement){const v=cs(n).filter;if(v!=='none')f.push(v)}return f.join(' ')||'none'})(),picOpacity:cs(pic).opacity,wrapOpacity:cs(wrap).opacity,picVis:cs(pic).visibility,wrapAnim:cs(pic).animationName+'|'+cs(wrap).animationName+'|'+cs(q('.tb-under')).animationName,
   picH:Math.round(pic.getBoundingClientRect().height),heroH:Math.round(hero.getBoundingClientRect().height),badge:cs(badge).display,mon:cs(mon).display,cov:cs(cov).display,pc:cs(pc).visibility,fol:cs(fol).backgroundColor,
   av:av?{w:Math.round(ar.width),h:Math.round(ar.height),round:cs(av).borderRadius,img:cs(av).backgroundImage.slice(0,14),left:ar.right<=nr.left+1,filt:cs(av).filter}:null,
   page:document.documentElement.getAttribute('data-sm-page'),art:window.smDebug?smDebug().artist:null,errors:window.smDebug?smDebug().errors:{}}}'''
CASES=[
 ('defaults change nothing (but the picture size)','1',lambda r,b:all(r[k]==b[k] for k in ['name','picFilter','picOpacity','badge','mon','cov','pc','fol'])),
 ('default: whole picture, header as tall as the picture','1',lambda r,b:r['heroH']>0 and abs(r['picH']-r['heroH'])<=24),
 ('fill + Spotify\'s own change nothing','O.afit="fill";O.aph="spotify"',lambda r,b:all(r[k]==b[k] for k in ['name','picFilter','picOpacity','badge','mon','cov','pc','fol','heroH'])),
 ('picture grayscale 100','O.ags=100',lambda r,b:'grayscale(1)' in r['picFilter']),
 ('picture blur 8 + dim 60','O.ablur=8;O.adim=60',lambda r,b:'blur(8px)' in r['picFilter'] and 'brightness(0.7)' in r['picFilter']),
 ('picture visibility 40% (partial)','O.aop=40',lambda r,b:'opacity(0.4)' in r['picFilter']),
 ('picture removed completely','O.ahs="none"',lambda r,b:(r['picOpacity']=='0' or r['wrapOpacity']=='0' or r['picVis']=='hidden') and r['heroH']<b['heroH']),
 ('picture height 200','O.afit="fill";O.abh=200',lambda r,b:r['heroH']==200 and abs(r['picH']-200)<=12),
 ('picture height 480','O.afit="fill";O.abh=480',lambda r,b:r['heroH']==480 and abs(r['picH']-480)<=24),
 ('fade out as you scroll','O.afd=1',lambda r,b:'sm-picfade' in r['wrapAnim']),
 ('artist name size 40','O.atsOn=1;O.ats=40',lambda r,b:r['name']=='40px'),
 ('hide Verified badge','O.aver=0',lambda r,b:r['badge']=='none' and r['mon']!='none'),
 ('hide monthly listeners','O.amon=0',lambda r,b:r['mon']=='none' and r['badge']!='none'),
 ('hide covers on popular songs','O.acov=0',lambda r,b:r['cov']=='none'),
 ('hide play counts','O.apc=0',lambda r,b:r['pc']=='hidden'),
 ('Follow button filled','O.afol="filled"',lambda r,b:r['fol']=='rgb(29, 185, 84)'),
 ('Follow button glass','O.afol="glass"',lambda r,b:r['fol']=='rgba(255, 255, 255, 0.12)'),
]
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(); tool=await b.new_page(viewport={'width':1360,'height':900})
        await tool.goto(TOOL); await tool.wait_for_timeout(700)
        defaults=await tool.evaluate("JSON.stringify(Object.fromEntries(Object.keys(ADEF).map(k=>[k,O[k]])))")
        res=[]
        HEROES=['classic','v92','img','pseudo','inline'] if 'quick' not in sys.argv else ['classic','v92']
        for hero in HEROES:
          for names in ('mapped','hashed'):
            for withjs in (True,False):
                if not withjs and (names=='hashed' or hero!='classic'): continue   # without theme.js only Spicetify's readable names can be targeted
                base=await open_tb(b,cfg={'names':names,'route':'/artist/a1','hero':hero}); B=await base.evaluate(Q); await base.close()
                for label,setup,ok in CASES:
                    if not withjs and ('avatar' in setup or 'afd' in setup): continue   # these need theme.js
                    await tool.evaluate("Object.assign(O,"+defaults+");"+setup+";setOpts();paint()")
                    css=await tool.evaluate('css(0)'); js=await tool.evaluate('tjs()') if withjs else ''
                    pg=await open_tb(b,css,js,{'names':names,'route':'/artist/a1','hero':hero}); await pg.wait_for_timeout(500 if 'avatar' in setup else 300)
                    r=await pg.evaluate(Q)
                    try: good=bool(ok(r,B))
                    except Exception as e: good=False; r['exc']=str(e)
                    if pg.errs or (r['errors'] or {}): good=False
                    res.append((hero+'/'+names,'theme.js' if withjs else 'CSS only',label,good,None if good else {k:r[k] for k in r if k not in('errors',)} ))
                    await pg.close()
        # navigation: leave the artist page -> everything undone; come back -> re-applied; React-style re-render of the page
        await tool.evaluate("Object.assign(O,"+defaults+");O.ahs='none';O.atsOn=1;O.ats=48;O.aver=0;O.acov=0;setOpts();paint()")
        css=await tool.evaluate('css(0)'); js=await tool.evaluate('tjs()')
        pg=await open_tb(b,css,js,{'names':'hashed','route':'/artist/a1'}); await pg.wait_for_timeout(300)
        await pg.evaluate("TB.go('/playlist/p1')"); await pg.wait_for_timeout(600)
        left=await pg.evaluate("({marks:document.querySelectorAll('[data-sm-art-title],[data-sm-art-pic],[data-sm-art-avatar]').length,page:document.documentElement.getAttribute('data-sm-page'),h1:getComputedStyle(document.querySelector('h1')).fontSize})")
        await pg.evaluate("TB.go('/artist/a2')"); await pg.wait_for_timeout(600)
        back=await pg.evaluate(Q)
        await pg.evaluate("TB.play('t3')"); await pg.wait_for_timeout(600)   # song change re-creates the rows
        rer=await pg.evaluate(Q)
        ok_nav=left['marks']==0 and left['page']=='playlist' and back['name']=='48px' and not back['av'] and back['cov']=='none' and rer['cov']=='none' and (back['picOpacity']=='0' or back['picVis']=='hidden')
        print('navigation + re-render checks:','pass' if ok_nav else 'FAIL',left,'| new artist page: name',back['name'],'avatar',bool(back['av']),'covers',back['cov'],'| after rows re-render: covers',rer['cov'],'avatar',bool(rer['av']))
        bad=[x for x in res if not x[3]]
        print('artist checks:',len(res),'failed:',len(bad))
        for x in bad: print('  ',x[:3],x[4])
        await b.close()
asyncio.run(main())
