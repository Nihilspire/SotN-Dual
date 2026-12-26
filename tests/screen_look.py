#!/usr/bin/env python3
"""0.21: Screen look on the menu and the map screen (app/assets/menu/screen.js), in headless Chromium.
  python3 tests/screen_look.py TRACK1.bin [OUTDIR]     (WSL; starts tests/menutest/serve.py itself; OUTDIR's pictures hold game art: local only)
Off to the pixel, the light with each look against without, lines for each page pixel, dark corners on curved only, taps, the rows' steps,
a change while the map is open, and on one screen nothing outside the panel. 0.26: the lighting effects' page is there for everyone, without the dev code (0.22 to 0.25 kept it behind that), all off."""
import io, os, subprocess, sys
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = sys.argv[2] if len(sys.argv) > 2 else None; URL = 'http://127.0.0.1:8772'; fails = []
def check(n, ok, i=''):
    print('%s %s  %s' % ('PASS' if ok else 'FAIL', n, i), flush=True)
    if not ok: fails.append(n)
def pic(pg, name=None):
    b = pg.screenshot()
    if OUT and name: open(os.path.join(OUT, name + '.png'), 'wb').write(b)
    a = np.array(Image.open(io.BytesIO(b)).convert('RGB')).astype(float) / 255
    return a[:-2, :-2]   # the viewport is whole CSS pixels, so the last row and column can be part of one
light = lambda a: (a ** 2).mean()
NAMES = ['off', 'lcd', 'crt curved', 'crt flat']
FITS = "id=>{const e=document.querySelector(id+' .body');return e.scrollHeight<=e.clientHeight+1}"
srv = subprocess.Popen([sys.executable, HERE + '/menutest/serve.py', os.path.join(os.path.dirname(HERE), 'app/assets'), sys.argv[1], '8772'])
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(); art = None
        for dev, w, h, dpr in (('Duo', 1920, 1080, 2.25), ('Duo below', 1280, 960, 2.25), ('Thor below', 1240, 1080, 3)):
            c = b.new_context(viewport={'width': round(w / dpr), 'height': round(h / dpr)}, device_scale_factor=dpr, has_touch=True); g = c.new_page(); err = []; g.on('pageerror', lambda e: err.append(str(e)))
            for t in range(50):
                try: g.goto(URL + '/linkstub.js'); break
                except Exception: g.wait_for_timeout(100)
            if art: g.evaluate("a=>localStorage.setItem('sotnart',a)", art)
            g.goto(URL + '/menu/index.html'); g.wait_for_function("localStorage.getItem('sotnart')", timeout=60000); g.wait_for_timeout(1500); art = g.evaluate("localStorage.getItem('sotnart')")
            # the stand-in app keeps what the page sets
            g.evaluate("()=>{const o={},st=App.state;App.state=()=>{const s=JSON.parse(st());Object.assign(s.opts,o);return JSON.stringify(s)};App.setBool=(k,v)=>{o[k]=v};App.setInt=(k,v)=>{o[k]=v};window.__o=o;refresh();go('s-settings');go('s-picture')}")
            n = round(float(g.evaluate("parseFloat(document.documentElement.style.fontSize)")) * dpr)
            rows = lambda: g.evaluate("[...document.querySelectorAll('.screen .mb')].map(e=>e.getAttribute('aria-label')).join()"); FX = ('EFFECTS', 'LIGHT AND GLOW', 'WATER', 'SHADOWS', 'MIST AND DUST')
            check(dev + ': EFFECTS and SCREEN LOOK on PICTURE, both off, the four effects off', 'EFFECTS: OFF' in rows() and 'SCREEN LOOK: OFF' in rows() and all(k + ': OFF' in rows() for k in FX[1:]))
            if dev == 'Duo': check(dev + ': PICTURE fits', g.evaluate(FITS, '#s-picture'))   # the menu's own screen; on a 4:3 one the list scrolls, as before 0.21
            pic(g, dev + ' picture')
            lab = lambda k: g.evaluate("k=>document.querySelector('.screen.on [data-key='+k+']').getAttribute('aria-label')", k)
            def tap(k): q = g.evaluate("k=>{const e=document.querySelector('.screen.on [data-key='+k+']');e.scrollIntoView({block:'nearest'});const r=e.getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]}", k); g.touchscreen.tap(*q); g.wait_for_timeout(150)
            tap('effects'); check(dev + ': a tap on EFFECTS opens its page, and it fits', g.evaluate("cur()") == 's-effects' and g.evaluate(FITS, '#s-effects')); pic(g, dev + ' effects')
            for k, o in (('fxlight', 'fxLight'), ('fxwater', 'fxWater'), ('fxshadow', 'fxShadow'), ('fxair', 'fxAir')):
                was = lab(k); tap(k); check('%s: %s -> %s' % (dev, was, lab(k)), was.endswith('OFF') and lab(k).endswith('ON') and g.evaluate("__o." + o) is True)
            g.evaluate("refresh()"); check(dev + ': all four on, and a refresh stays on the page', g.evaluate("cur()") == 's-effects' and 'EFFECTS: 4 ON' in rows()); pic(g, dev + ' effects on')
            for k in ('fxlight', 'fxwater', 'fxshadow', 'fxair'): tap(k)
            tap('eback'); check(dev + ': BACK is on PICTURE, EFFECTS off again', g.evaluate("cur()") == 's-picture' and lab('effects') == 'EFFECTS: OFF', lab('effects')); shots = []
            for i, v in enumerate((0, 1, 2, 3, 0)):   # taps through the overlay itself: the row's own four steps
                check('%s: step %s' % (dev, NAMES[v]), lab('look') == 'SCREEN LOOK: ' + ['OFF', 'LCD GRID', 'CRT CURVED', 'CRT FLAT'][v], lab('look'))
                pic(g, '%s picture %s' % (dev, NAMES[v]))
                # the row's words differ from step to step, so the light is compared on the launcher
                g.evaluate("show('s-launch')"); g.wait_for_timeout(60); g.evaluate("document.activeElement.blur()"); g.wait_for_timeout(100); shots.append(pic(g, '%s launcher %s' % (dev, NAMES[v])))
                g.evaluate("show('s-picture')"); g.wait_for_timeout(60)
                if i < 4: tap('look')
            check(dev + ': off again is off to the pixel', (shots[0] == shots[4]).all())
            for v in (1, 2, 3):
                a = shots[v]; H, W = a.shape[:2]; mid = slice(H // 4, 3 * H // 4); r = light(a[mid]) / light(shots[0][mid]); check('%s: %s light %.2f' % (dev, NAMES[v], r), .8 <= r <= 1.15)
                rows = (a[mid] ** 2).mean((1, 2)) / np.maximum((shots[0][mid] ** 2).mean((1, 2)), 1e-4); rows = rows[:len(rows) // n * n].reshape(-1, n).mean(0)
                check('%s: %s a line for each of the page\'s pixels (%d px)' % (dev, NAMES[v], n), rows.min() < .88 * rows.max(), ' '.join('%.2f' % x for x in rows))
                k = a[:3, :3].max(); check('%s: %s corner %s' % (dev, NAMES[v], 'black' if v == 2 else 'not cut'), k < .02 if v == 2 else (k > .02 or shots[0][:3, :3].max() < .06), '%.3f (off %.3f)' % (k, shots[0][:3, :3].max()))
            check(dev + ': no page errors', not err, err); g.close()
            for panel in (0, 1):
                L = {}; P = ' panel' if panel else ''
                for v in (0, 1, 2, 3):
                    q = c.new_page(); er = []; q.on('pageerror', lambda e: er.append(str(e))); q.goto(URL + '/link/index.html?ram=1782&look=%d%s' % (v, '&panel=1' if panel else '')); q.wait_for_function("document.body.classList.contains('map')"); q.wait_for_timeout(400)
                    # his room blinks: hold the clock, draw once
                    q.evaluate("for(let i=1;i<999;i++)clearInterval(i);Date.now=()=>0;performance.now=()=>0")
                    if panel: q.evaluate("railOpen(true)"); q.wait_for_timeout(500)
                    q.evaluate("draw()"); q.wait_for_timeout(100); L[v] = pic(q, '%s map%s %s' % (dev, P, NAMES[v]))
                    if v == 3: q.evaluate("lookIs(0)"); q.wait_for_timeout(100); x = np.abs(pic(q) - L[0]).max(-1).astype(bool).mean(); check('%s map%s: turned off while open, as off from the start' % (dev, P), x < .001, x)
                    check('%s map%s %s: no page errors' % (dev, P, NAMES[v]), not er, er); q.close()
                W = L[0].shape[1]
                for v in (1, 2, 3):
                    r = light(L[v][:, W // 3 + 20:]) / light(L[0][:, W // 3 + 20:]); check('%s map%s: %s light %.2f' % (dev, P, NAMES[v], r), .75 <= r <= 1.15)
                    if panel: check('%s map panel: %s leaves the game\'s side alone' % (dev, NAMES[v]), not len(np.argwhere((L[v] != L[0]).any(-1)[:, :W // 3 - 60])), np.argwhere((L[v] != L[0]).any(-1)[:, :W // 3 - 60])[:4].tolist())
            c.close()
        b.close()
finally: srv.kill()
print('%d failed: %s' % (len(fails), '; '.join(fails)) if fails else 'all passed'); sys.exit(1 if fails else 0)
