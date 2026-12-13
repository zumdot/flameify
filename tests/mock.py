# Realistic Spotify-like DOM: Encore color classes, React-style className rewrites, marquee title.
MOCK = '''<style>
:root{--spice-button:#1db954;--spice-equalizer:#1ed760;--spice-notification:#4687d6;--spice-text:#fff;--spice-main:#121212;--spice-rgb-main:18,18,18}
body{background:#111;color:#fff;font:14px sans-serif}
.encore-internal-color-text-base{color:#ffffff}
.encore-internal-color-text-bright-accent{color:#1ed760}
.encore-internal-color-text-subdued{color:#b3b3b3}
HOSTILE
.main-trackList-trackListRow{display:flex;gap:10px;height:40px;align-items:center}
</style>
<div class="Root__top-container">
<div class="Root__globalNav" style="height:48px"></div>
<div class="Root__main-view">
 <div role="row" aria-selected="false"><div data-testid="tracklist-row" class="main-trackList-trackListRow main-trackList-trackListRowGrid" id="r1">
   <div class="main-trackList-rowSectionIndex"><span class="main-trackList-number">1</span></div>
   <div class="main-trackList-rowSectionStart"><div class="main-trackList-rowMainContent">
     <a class="main-trackList-rowTitle standalone-ellipsis-one-line" data-testid="internal-track-link" href="/track/zzz"><div class="encore-text encore-text-body-medium encore-internal-color-text-base main-trackList-rowTitle standalone-ellipsis-one-line" id="t1">Other Song</div></a>
     <span class="encore-internal-color-text-subdued main-trackList-rowSubTitle"><a href="/artist/2">Someone</a></span></div></div></div></div>
 <div role="row" aria-selected="false"><div data-testid="tracklist-row" class="main-trackList-trackListRow main-trackList-trackListRowGrid" id="r2">
   <div class="main-trackList-rowSectionIndex"><span class="main-trackList-number">2</span></div>
   <div class="main-trackList-rowSectionStart"><div class="main-trackList-rowMainContent">
     <a class="main-trackList-rowTitle standalone-ellipsis-one-line" data-testid="internal-track-link" href="/track/abc"><div class="encore-text encore-text-body-medium encore-internal-color-text-bright-accent main-trackList-rowTitle standalone-ellipsis-one-line" id="t2">Glass Highway</div></a>
     <span class="encore-internal-color-text-subdued main-trackList-rowSubTitle"><a href="/artist/1">The Afterglows</a></span></div></div></div></div>
</div>
<div class="Root__right-sidebar"><aside class="NowPlayingView"><div class="main-nowPlayingView-nowPlayingWidget">
  <div>Liked Songs</div><div class="main-nowPlayingView-coverArt"><img></div>
  <div class="main-nowPlayingView-contextItemInfo"><div class="encore-text encore-internal-color-text-base" id="vtw"><span><a href="/album/9" id="vt">Glass Highway</a></span></div><div>The Afterglows</div></div></div></aside></div>
<div class="Root__now-playing-bar"><div class="main-nowPlayingWidget-nowPlaying">
  <div class="main-coverSlotCollapsed-container" id="cv"><img data-testid="cover-art-image"></div>
  <div class="main-trackInfo-container"><div class="main-trackInfo-name" data-testid="context-item-info-title"><div class="main-trackInfo-overlay"><div class="main-trackInfo-contentContainer"><div class="main-trackInfo-contentWrapper">
     <div class="encore-text encore-text-body-small encore-internal-color-text-base" dir="auto" id="npw"><span draggable="true"><a data-testid="context-item-link" href="/album/9" id="np">Glass Highway</a></span></div></div></div></div></div>
   <div class="main-trackInfo-artists"><a href="/artist/1">The Afterglows</a></div></div></div>
  <div class="playback-bar"><div class="progress-bar" style="width:500px;height:12px"></div></div>
  <div class="volume-bar" style="margin-left:700px"><div class="progress-bar" style="width:90px;height:12px"></div></div></div>
</div>'''
SPICE = '''window.__song={uri:"spotify:track:abc",name:"Glass Highway",artists:[{name:"The Afterglows"}]};window.__h=[];
window.Spicetify={Player:{get data(){return {item:window.__song}},addEventListener(t,f){window.__h.push(f)},getProgressPercent:()=>0.4,getVolume:()=>0.6},Platform:{}};
// React-style update when the playing song changes: className is rewritten wholesale on rows and titles, text nodes are replaced in place.
window.__reactRerender=()=>{document.querySelectorAll('.main-trackList-trackListRow').forEach(r=>{r.className='main-trackList-trackListRow main-trackList-trackListRowGrid'});
  [['t1','base'],['t2','bright-accent']].forEach(x=>{document.getElementById(x[0]).className='encore-text encore-text-body-medium encore-internal-color-text-'+x[1]+' main-trackList-rowTitle standalone-ellipsis-one-line'});
  document.getElementById('npw').className='encore-text encore-text-body-small encore-internal-color-text-base';document.getElementById('vtw').className='encore-text encore-internal-color-text-base'};
window.__setSong=(id,name,artist)=>{window.__song={uri:"spotify:track:"+id,name:name,artists:[{name:artist}]};
  [['t1','zzz'],['t2','abc']].forEach(x=>{document.getElementById(x[0]).className='encore-text encore-text-body-medium encore-internal-color-text-'+(x[1]===id?'bright-accent':'base')+' main-trackList-rowTitle standalone-ellipsis-one-line'});
  document.getElementById('np').firstChild.nodeValue=name;document.getElementById('vt').firstChild.nodeValue=name;window.__h.forEach(f=>f())};0'''
HOSTILE = '.main-trackList-rowTitle,.main-trackInfo-name a,.main-nowPlayingView-contextItemInfo a{color:#ffffff !important}'
