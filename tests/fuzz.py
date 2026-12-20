import os, sys, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import SRC, TOOL, OUT
# Random settings -> export -> run on the mock Spotify; collect any error.
import asyncio,sys,json,random,subprocess,re
import tbh
from playwright.async_api import async_playwright
STATS=[]
N=int(sys.argv[1]) if len(sys.argv)>1 else 60
random.seed(int(sys.argv[2]) if len(sys.argv)>2 else 7)
D=OUT+'/'
RAND='''(seed)=>{let x=seed;const rnd=()=>{x=(x*1103515245+12345)%2147483648;return x/2147483648};
 const els=[...document.querySelectorAll('[data-o]')].filter(e=>e.type!=='text'&&e.type!=='file');const changed={};
 els.forEach(e=>{if(rnd()>0.35)return;const k=e.dataset.o;
  if(e.tagName==='SELECT'){const o=[...e.options];e.value=o[Math.floor(rnd()*o.length)].value}
  else if(e.type==='checkbox'){e.checked=rnd()<0.5}
  else if(e.type==='range'){const mn=+e.min,mx=+e.max,st=+(e.step||1);e.value=String(mn+Math.round(rnd()*(mx-mn)/st)*st)}
  else return;
  e.dispatchEvent(new Event(e.type==='range'?'input':'change',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));changed[k]=e.type==='checkbox'?e.checked:e.value});
 if(rnd()<0.3){O.sph='Find ✦ music';}
 setOpts();paint();return changed}'''
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch()
    tool=await b.new_page(viewport={'width':1440,'height':1000}); terr=[]
    tool.on('pageerror',lambda e:terr.append(str(e)[:200]))
    await tool.goto(TOOL); await tool.wait_for_timeout(800)
    base=await tool.evaluate("JSON.stringify(O)")
    bad=[]
    for i in range(N):
      await tool.evaluate("Object.assign(O,JSON.parse(%r));setOpts();paint()"%base)
      ch=await tool.evaluate(RAND, random.randint(1,10**9)); STATS.append(len(ch))
      css=await tool.evaluate('css(0)'); js=await tool.evaluate('tjs()'); ini=await tool.evaluate('ini()')
      open(D+'fz.js','w').write(js)
      r=subprocess.run(['node','--check',D+'fz.js'],capture_output=True,text=True)
      if r.returncode: bad.append((i,'theme.js syntax',r.stderr[:200],ch)); continue
      nrules=await tool.evaluate("(c=>{const s=new CSSStyleSheet();s.replaceSync(c);return s.cssRules.length})",css)
      # a :has() with nothing in front (any element) made Spotify's search and hover slow (MAINTENANCE NOTES 5s)
      bare=[m.group(0) for m in re.finditer(r'(^|[\s,>{])\*?:has\([^{]{0,50}',re.sub(r'/\*.*?\*/','',css,flags=re.S),flags=re.M)]
      if bare: bad.append((i,'unscoped :has() in user.css',bare[:3],ch))
      # ':not(X *)' and '[attr*=...] *' made opening / closing panels slow (MAINTENANCE NOTES 5ad)
      nocm=re.sub(r'/\*.*?\*/','',css,flags=re.S)
      def nots(t):
        for m in re.finditer(r':not\(',t):
          d,j=1,m.end()
          while j<len(t) and d:
            d+=(t[j]=='(')-(t[j]==')');j+=1
          if t[m.end():j-1].rstrip().endswith(' *'):yield t[m.start():j][:80]
      slow=list(nots(nocm))+re.findall(r'\[[\w-]+\*=[^\]]*\]\s+\*',nocm)
      if slow: bad.append((i,'slow selector in user.css',slow[:3],ch))
      cfg={'names':random.choice(['mapped','hashed']),'nav':random.choice(['grid','abs','overlay','innerabs']),'apps':random.choice(['hist','own','inner','none']),
           'hero':random.choice(['classic','v92','img','pseudo','inline','video','noheader']),'route':random.choice(['/artist/a1','/playlist/p1','/']),'lang':random.choice(['en','es'])}
      pg=await tbh.open_tb(b,css,js,cfg,width=random.choice([1000,1280,1600]),height=800); await pg.wait_for_timeout(700)
      await pg.evaluate("(()=>{const s=document.querySelector('.Root__main-view [data-overlayscrollbars-viewport]');if(s)s.scrollTop=300})()"); await pg.wait_for_timeout(300)
      await pg.evaluate("TB.openDropdown()"); await pg.wait_for_timeout(300); await pg.evaluate("TB.closeDropdown()")
      await pg.evaluate("TB.go('/artist/a2')"); await pg.wait_for_timeout(500)
      d=await pg.evaluate("window.smDebug?smDebug():null")
      errs=list((d or {}).get('errors',{}).items()) if d else ['theme.js did not start']
      navr=((d or {}).get('nav') or {}).get('reason')
      if pg.errs or errs or navr or nrules<20 or terr:
        bad.append((i,{'pageErrors':pg.errs[:3],'jobErrors':errs,'navReason':navr,'rules':nrules,'toolErrors':terr[:3]},cfg,ch))
      terr.clear(); await pg.close()
    print('runs',N,'| problems',len(bad),'| settings changed per run ~',round(sum(STATS)/max(1,len(STATS)),1))
    for x in bad: print(json.dumps(x)[:700])
asyncio.run(main())
