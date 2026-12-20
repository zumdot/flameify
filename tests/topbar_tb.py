import os, sys, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import SRC, TOOL, OUT
# Top bar on the test bed: every search position x app-icon option x 2 class-name variants x 2 bar layouts x 3 app placements (+ Spanish labels).
import asyncio, itertools, sys, json
sys.path.insert(0,'.')
from tbh import open_tb
from playwright.async_api import async_playwright
TOOL=TOOL
QUICK='quick' in sys.argv
MEASURE='''()=>{const q=s=>document.querySelector(s),R=e=>{if(!e)return null;const r=e.getBoundingClientRect();return r.width>1&&r.height>1?{l:r.left,r:r.right,t:r.top,b:r.bottom,w:r.width}:null};
 const nav=q('#global-nav-bar'),nr=nav.getBoundingClientRect(),input=q('[data-testid=search-input]');
 const ctl=[...nav.querySelectorAll('button,a[href],input')].filter(e=>!e.closest('[role=listbox]'));
 const vis=ctl.map(e=>[e,R(e)]).filter(x=>x[1]),ov=[];
 for(let i=0;i<vis.length;i++)for(let j=i+1;j<vis.length;j++){const a=vis[i][1],c=vis[j][1];if(vis[i][0].contains(vis[j][0])||vis[j][0].contains(vis[i][0]))continue;if(a.l<c.r-1&&c.l<a.r-1&&a.t<c.b-1&&c.t<a.b-1)ov.push((vis[i][0].getAttribute('aria-label')||vis[i][0].tagName)+'/'+(vis[j][0].getAttribute('aria-label')||vis[j][0].tagName))}
 const g=sel=>[...document.querySelectorAll(sel)].map(R).filter(Boolean);
 return {input:R(input),arrows:g('[data-tb=back],[data-tb=fwd]'),apps:g('[data-tb=app]'),menu:R(q('[data-tb=menu]')),appsTotal:document.querySelectorAll('[data-tb=app]').length,home:R(q('[data-tb=home]')),right:g('[data-tb=rightbtn]'),
   overlaps:ov,outside:vis.filter(x=>x[1].l<nr.left-1||x[1].r>nr.right+1).map(x=>x[0].getAttribute('aria-label')),navL:nr.left,navR:nr.right,mid:(nr.left+nr.right)/2,collapsed:TB.collapsed,
   dbg:window.smDebug?smDebug():null,tbErr:TB.errors||[]}}'''
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(); tool=await b.new_page(viewport={'width':1360,'height':900})
        await tool.goto(TOOL); await tool.wait_for_timeout(700)
        fails=[]; runs=0; rollbacks=[]
        variants=[{'names':n,'nav':v,'apps':a,'lang':l} for n in ('mapped','hashed') for v in ('grid','abs') for a in ('hist','own','none') for l in ('en',)]+[{'names':'hashed','nav':'grid','apps':'hist','lang':'es'}]
        # structures seen in other Spotify builds: an extra wrapper inside the bar, plain buttons inside the arrows' group, Windows "..." menu
        NEW=[{'names':n,'nav':v,'apps':a,'lang':'en','wrap':w,'menu':m} for n in ('mapped','hashed') for v in ('grid','abs') for a,w,m in (('inner','',False),('hist','inner',False),('inner','inner',True),('hist','',True))]
        variants+=NEW
        if 'new' in sys.argv: variants=NEW
        LAYOUT=[{'names':n,'nav':v,'apps':a,'lang':'en','wrap':w} for n in ('mapped','hashed') for v in ('overlay','innerabs') for a,w in (('hist',''),('own',''),('inner','inner'))]
        variants+=LAYOUT
        if 'layout' in sys.argv: variants=LAYOUT
        settings=list(itertools.product(['center','left','farleft'],['stay','hidden']))  # 'after' was removed (5ac)
        if QUICK: variants=variants[:3]+variants[-1:]
        for V in variants:
            base=await open_tb(b,cfg=dict(V,route='/'),width=1360)
            B=await base.evaluate(MEASURE); await base.close()
            for sbx,app in settings:
                if V['apps']=='none' and app!='stay': continue
                await tool.evaluate(f"O.sbx='{sbx}';O.app='{app}';O.sbwOn=0;O.sph='Find music…';O.sbk=1;O.sbb=1;setOpts();paint()")
                css=await tool.evaluate('css(0)'); js=await tool.evaluate('tjs()')
                pg=await open_tb(b,css,js,dict(V,route='/'),width=1360)
                await pg.wait_for_timeout(250)
                M=await pg.evaluate(MEASURE); runs+=1
                tag=(V['names'][0]+V['nav'][:2]+V['apps'][0]+V['lang']+('W' if V.get('wrap') else '')+('M' if V.get('menu') else ''),sbx,app)
                nav=(M['dbg'] or {}).get('nav') or {}
                want_on = sbx!='center' or app in ('after','right')
                if want_on and not nav.get('on'): rollbacks.append((tag,nav.get('reason'))); 
                errs=pg.errs+M['tbErr']+list(((M['dbg'] or {}).get('errors') or {}).keys())
                if errs: fails.append((tag,'errors',errs))
                if M['overlaps']: fails.append((tag,'overlap',M['overlaps']))
                if M['menu'] and sbx!='farleft' and M['arrows'] and not M['menu']['r']<=min(x['l'] for x in M['arrows'])+1: fails.append((tag,'menu button moved after the arrows'))
                if M['outside']: fails.append((tag,'outside bar',M['outside']))
                if M['collapsed']: fails.append((tag,'search collapsed'))
                if not M['input'] or M['input']['w']<B['input']['w']*0.75: fails.append((tag,'search shrank',B['input']['w'],M['input'] and M['input']['w']))
                if len(M['arrows'])!=2 or not M['home'] or len(M['right'])!=3: fails.append((tag,'missing buttons',len(M['arrows']),bool(M['home']),len(M['right'])))
                if app=='hidden' and M['apps']: fails.append((tag,'apps not hidden'))
                if app!='hidden' and len(M['apps'])!=M['appsTotal']: fails.append((tag,'app icon lost',len(M['apps']),M['appsTotal']))
                if nav.get('on'):
                    I,A=M['input'],M['arrows']
                    if sbx=='left' and not I['l']>max(a['r'] for a in A): fails.append((tag,'search not after the buttons'))
                    if sbx=='farleft' and not I['r']<min(a['l'] for a in A): fails.append((tag,'search not before the buttons'))
                    if sbx=='right' and not (I['l']>max(a['r'] for a in A)+40 and I['r']>min(r['l'] for r in M['right'])-(140 if app in ('right','after') else 100)): fails.append((tag,'search not on the right',round(I['l']),round(I['r']),round(min(r['l'] for r in M['right']))))
                    if M['apps'] and app=='after' and not min(a['l'] for a in M['apps'])>I['r']: fails.append((tag,'apps not after search'))
                    if M['apps'] and app=='right' and not min(a['l'] for a in M['apps'])>I['r'] and sbx!='right': fails.append((tag,'apps not on the right'))
                    if M['apps'] and app=='stay' and sbx in('left','center','right') and not max(a['r'] for a in M['apps'])<I['l']: fails.append((tag,'apps left their place'))
                # search box extras
                ph=await pg.evaluate("document.querySelector('[data-testid=search-input]').placeholder")
                if ph!='Find music…': fails.append((tag,'placeholder',ph))
                br=await pg.evaluate("getComputedStyle(document.querySelector('[data-tb=browse]')).display==='none'||!document.querySelector('[data-tb=browse]').getBoundingClientRect().width")
                dv=await pg.evaluate("(()=>{const d=document.querySelector('.tb-divider');return !d.getBoundingClientRect().width})()")
                if not (br and dv): fails.append((tag,'browse/divider visible',br,dv))
                if sbx in ('left','farleft') and app in ('stay','hidden') or QUICK or V['lang']=='es':
                    # tooltip and dropdown checks (subset: they don't depend on app placement)
                    tip=await pg.evaluate("TB.showTooltip().then(t=>t?[getComputedStyle(t).display,t.hasAttribute('data-sm-tip-hide')]:null)")
                    if not tip or tip[0]!='none': fails.append((tag,'Ctrl+L tooltip visible',tip))
                    await pg.evaluate("TB.openDropdown()"); await pg.wait_for_timeout(350)
                    dd=await pg.evaluate('''(()=>{const d=document.querySelector('#recent-searches-dropdown,#search-dropdown'),r=d.getBoundingClientRect(),i=document.querySelector('[data-testid=search-input]').getBoundingClientRect();
                       const t=document.elementFromPoint(r.left+r.width/2,r.top+60);return {onTop:d.contains(t),under:r.left>=i.left-60&&r.left<=i.right&&r.top>=i.bottom-4&&r.top<=i.bottom+40,nav:smDebug().nav}})()''')
                    if not dd['onTop'] or not dd['under']: fails.append((tag,'dropdown',dd))
                    if want_on and not dd['nav'].get('on'): fails.append((tag,'rolled back when dropdown opened',dd['nav']))
                    # wheel over the dropdown where it overlaps the library: the library must not move
                    box=await pg.evaluate("(()=>{const r=document.querySelector('#recent-searches-dropdown').getBoundingClientRect(),l=document.querySelector('.Root__nav-bar').getBoundingClientRect();return {x:Math.max(r.left,Math.min(r.right,l.right)-20),y:r.top+100,overLib:r.left<l.right}})()")
                    if box['overLib']:
                        await pg.mouse.move(box['x'],box['y'])
                        for _ in range(25): await pg.mouse.wheel(0,120); await pg.wait_for_timeout(10)
                        moved=await pg.evaluate("[document.querySelector('.tb-libList').scrollTop,document.querySelector('[data-tb=ddscroll]').scrollTop]")
                        if moved[0]>0: fails.append((tag,'library scrolled under the dropdown',moved))
                await pg.close()
        print('runs',runs,'| arrangement switched itself off:',len(rollbacks),'| failures:',len(fails))
        seen=set()
        for r in rollbacks[:6]: print('  off:',r)
        for f in fails:
            k=(f[0][0],f[1])
            if k in seen: continue
            seen.add(k); print('  ',f)
        await b.close()
asyncio.run(main())
