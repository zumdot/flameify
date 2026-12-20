import os, sys, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import SRC, TOOL, OUT
# Test-bed harness: builds the test bed with a given user.css / theme.js / variant and opens it in Chromium.
import json, os
TB=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'testbed.html'),encoding='utf-8').read()
# Spicetify also writes every colour as --spice-rgb-<name>: r,g,b (used inside rgba())
DEFAULT_COLORS=':root{--spice-text:#ffffff;--spice-subtext:#b3b3b3;--spice-main:#121212;--spice-main-elevated:#1a1a1a;--spice-highlight:#1f1f1f;--spice-highlight-elevated:#2a2a2a;--spice-sidebar:#000000;--spice-player:#181818;--spice-card:#282828;--spice-shadow:#000000;--spice-selected-row:#ffffff;--spice-button:#1db954;--spice-button-active:#1ed760;--spice-button-disabled:#535353;--spice-tab-active:#232323;--spice-notification:#4687d6;--spice-notification-error:#e22134;--spice-equalizer:#1ed760;--spice-misc:#535353;--spice-rgb-text:255,255,255;--spice-rgb-subtext:179,179,179;--spice-rgb-main:18,18,18;--spice-rgb-main-elevated:26,26,26;--spice-rgb-highlight:31,31,31;--spice-rgb-highlight-elevated:42,42,42;--spice-rgb-sidebar:0,0,0;--spice-rgb-player:24,24,24;--spice-rgb-card:40,40,40;--spice-rgb-shadow:0,0,0;--spice-rgb-selected-row:255,255,255;--spice-rgb-button:29,185,84;--spice-rgb-button-active:30,215,96;--spice-rgb-button-disabled:83,83,83;--spice-rgb-tab-active:35,35,35;--spice-rgb-notification:70,135,214;--spice-rgb-notification-error:226,33,52;--spice-rgb-equalizer:30,215,96;--spice-rgb-misc:83,83,83}'
def build(css='', js='', cfg=None, colors=DEFAULT_COLORS):
    s=TB.replace('/*__COLORS__*/',colors).replace('/*__USERCSS__*/',css.replace('</style','<\\/style'))
    s=s.replace('/*__THEMEJS__*/',js.replace('</script','<\\/script'))
    s=s.replace('<div id="main"></div>','<div id="main"></div><script>window.TB_CFG='+json.dumps(cfg or {})+'</script>',1)
    return s
async def open_tb(browser, css='', js='', cfg=None, width=1360, height=820, colors=DEFAULT_COLORS):
    pg=await browser.new_page(viewport={'width':width,'height':height})
    errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)[:200]))
    await pg.set_content(build(css,js,cfg,colors)); await pg.wait_for_timeout(450)
    pg.errs=errs
    return pg
