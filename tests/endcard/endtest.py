#!/usr/bin/env python3
"""THE END card's signing (0.16, Dual Playbook 05 "Tap to sign"): the Link page in headless Chromium with real touches, fed the
real ending's RAM (~/sotn-work/look/map/ram_end5.bin, ram_cred5.bin, ram_1782.bin), at each device's real size and density.

  python3 tests/endcard/endtest.py TRACK1.bin [OUTDIR]      (WSL; starts tests/menutest/serve.py itself)

OUTDIR's pictures hold game art: keep them local (Renders)."""
import json, os, subprocess, sys, time
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..', '..')
OUT = sys.argv[2] if len(sys.argv) > 2 else None
PORT = '8771'; URL = 'http://127.0.0.1:%s' % PORT
DEV = [('Duo second display', 1280, 960, 2.25, 0), ('Duo top display (swapped)', 1920, 1080, 2.25, 0), ('Duo one screen', 1920, 1080, 2.25, 1),
       ('Thor lower screen', 1240, 1080, 3, 0), ('Thor one screen', 1920, 1080, 3, 1), ('Pocket S one screen', 2560, 1440, 3, 1),
       ('Duo beside the game', 960, 1080, 2.25, 0)]
fails = []
def check(name, ok, info=''):
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, '  (%s)' % (info,) if info != '' else ''), flush=True)
    if not ok: fails.append(name)

BOX = "s=>{const r=document.querySelector(s).getBoundingClientRect();return [r.left,r.top,r.width,r.height]}"
# the ink's bounds on a canvas, CSS px
INK = """s=>{const c=document.querySelector(s),g=c.getContext('2d'),d=g.getImageData(0,0,c.width,c.height).data;let a=1e9,b=1e9,x=-1,y=-1;
for(let j=0;j<c.height;j++)for(let i=0;i<c.width;i++)if(d[(j*c.width+i)*4+3]>80){a=Math.min(a,i);x=Math.max(x,i);b=Math.min(b,j);y=Math.max(y,j)}
const k=c.clientWidth/c.width;return x<0?null:[a*k,b*k,(x-a+1)*k,(y-b+1)*k,c.clientWidth,c.clientHeight]}"""

class Page:
    def __init__(s, ctx, panel):
        s.pg = ctx.new_page(); s.err = []; s.pg.on('pageerror', lambda e: s.err.append(str(e)))
        s.cdp = ctx.new_cdp_session(s.pg)
        s.pg.goto(URL + '/link/index.html?ram=1782' + ('&panel=1' if panel else '')); s.pg.wait_for_function("window.SIGW!==undefined&&document.body.classList.contains('map')")
        s.ev("localStorage.removeItem('sotnhall');END=null;0")
        s.ev("__ram('end5')"); s.pg.wait_for_function("document.body.classList.contains('end')"); s.wait(500)
    def ev(s, j, *a): return s.pg.evaluate(j, *a)
    def wait(s, ms): s.pg.wait_for_timeout(ms)
    def touch(s, kind, pts): s.cdp.send('Input.dispatchTouchEvent', {'type': kind, 'touchPoints': [{'x': p[0], 'y': p[1], 'id': p[2] if len(p) > 2 else 0} for p in pts]})
    def tapat(s, x, y): s.touch('touchStart', [(x, y)]); s.touch('touchEnd', [])
    def mid(s, sel): b = s.ev(BOX, sel); return b[0] + b[2] / 2, b[1] + b[3] / 2
    def btn(s, where, fn): return '%s .chip[onclick="%s"]' % (where, fn)
    def tap(s, sel, n=1):
        x, y = s.mid(sel)
        for i in range(n):
            s.tapat(x, y)
            if n > 1: s.wait(60)
        s.wait(320)
    def write(s):
        b = s.ev(BOX, '#padbox canvas'); cx, cy = b[0] + b[2] / 2, b[1] + b[3] / 2; s.touch('touchStart', [(cx - 100, cy)])
        for i in range(1, 41): s.touch('touchMove', [(cx - 100 + i * 5, cy + (22 if i % 4 < 2 else -22))])
        s.touch('touchEnd', []); s.wait(60)
    def st(s): return s.ev("({pad:padUp,full:__rail.full,n:END?END.s.length:-1,saved:!!(END&&END.saved),end:document.body.classList.contains('end'),compact:compact,open:railIsOpen,hall:hallRead().length})")
    def shot(s, n):
        if OUT: s.pg.screenshot(path=os.path.join(OUT, n + '.png'))

CARD, PAD = '#sigbtn', '#padbtn'
def run(ctx, name, dpr, panel, W, H):
    p = Page(ctx, panel); t = lambda n, ok, i='': check(name + ': ' + n, ok, i)
    if panel: t('the card slides out by itself', p.st()['open'])
    small = p.ev(BOX, '#sigbox'); o = p.ev("[endc.scrollHeight-endc.clientHeight, sigmsg.getBoundingClientRect().bottom<=innerHeight, sigbtn.getBoundingClientRect().right<=endc.getBoundingClientRect().right]")
    t('the card fits, no scrolling, buttons in it', o[0] <= 1 and o[1] and o[2], o)
    p.shot(name + ' 1 card'); p.wait(300)
    p.tap('#sigbox'); a = p.st(); t('a tap on the field opens the pad; nothing drawn', a['pad'] and a['full'] and a['n'] == 0, a)
    b = p.ev(BOX, '#padbox'); c = p.ev(BOX, PAD + ' .chip'); vw, vh = W / dpr, H / dpr
    t('the field %d x %d px of %d x %d (%d x %d on the card)' % (b[2] * dpr, b[3] * dpr, W, H, small[2] * dpr, small[3] * dpr), b[2] > .95 * vw and b[3] > .75 * vh)
    t('buttons %.0f dp tall, on screen' % c[3], c[3] >= min(47.9, .159 * vh) and c[1] + c[3] <= vh)
    p.shot(name + ' 2 pad'); p.tap(p.btn(PAD, 'sigSave()')); t('SAVE with no ink does nothing', p.st()['pad'] and p.st()['hall'] == 0)
    p.write(); k = p.ev(INK, '#padbox canvas')
    t('the ink under the finger (%d x %d dp for 200 x 44)' % (k[2], k[3]), abs(k[2] - 204) < 8 and abs(k[3] - 48) < 8 and abs(k[0] + k[2] / 2 - k[4] / 2) < 4, k); p.shot(name + ' 3 ink')
    # a palm: a second pointer while the first writes; it neither draws nor presses CLEAR
    x, y = p.mid(p.btn(PAD, 'sigClear()')); q = p.ev(BOX, '#padbox'); pen = (q[0] + 60, q[1] + 40, 0); palm = (x, y, 1)
    p.touch('touchStart', [pen]); p.touch('touchStart', [pen, palm]); p.touch('touchMove', [(pen[0] + 30, pen[1] + 20, 0), palm]); p.touch('touchEnd', [pen]); p.touch('touchEnd', []); p.wait(100)
    t('a palm on CLEAR while writing does nothing', p.st()['n'] == 2 and p.st()['pad'], p.st())
    p.ev("END.s.pop();padDraw()"); p.wait(300)
    p.tap(p.btn(PAD, 'padClose()')); a = p.st(); t('BACK: the card, the ink kept, unsaved', not a['pad'] and not a['full'] and a['n'] == 1 and not a['saved'] and a['end'], a)
    i = p.ev(INK, '#sigbox canvas'); t('the same proportions on the card, filling its field', abs(i[2] / i[3] / (k[2] / k[3]) - 1) < .15 and (i[2] > .7 * i[4] or i[3] > .7 * i[5]), [round(v) for v in i]); p.shot(name + ' 4 card signed')
    t('the card\'s button reads SAVE', p.ev("!!document.querySelector('#sigbtn .chip[onclick=\"sigSave()\"]')"))
    x, y = p.mid('#sigbox'); p.touch('touchStart', [(x, y)]); p.touch('touchMove', [(x + 20, y)]); p.touch('touchMove', [(x + 40, y + 10)])
    was = p.st()['pad']; p.touch('touchEnd', []); p.wait(300); t('a stroke begun on the field opens the pad as it lifts', not was and p.st()['pad'] and p.st()['n'] == 1)
    p.ev('onPadShut()'); p.wait(300); t('folded by the app (BACK): the card, the ink kept', not p.st()['pad'] and p.st()['n'] == 1)
    if panel:
        p.tap('#sigbox'); p.ev('railToggle()'); a = p.st(); t('the panel shut from the pad: both gone', not a['pad'] and not a['open']); p.wait(300)
        p.ev('railToggle()'); p.wait(400); a = p.st(); t('opened again: the card, the ink kept', a['open'] and a['end'] and a['n'] == 1)
        p.ev('endClose()'); p.wait(500); t('CLOSE: shut, held while the credits run', not p.st()['end'] and not p.st()['open']); p.ev('railToggle()'); p.wait(500)
        a = p.st(); t('the panel opened again brings the card back', a['end'] and a['open'] and a['n'] == 1, a)
    p.tap('#sigbox'); p.tap(p.btn(PAD, 'sigSave()'), 2); a = p.st()
    t('twice on the pad\'s SAVE: saved once, nothing closed' + (', straight to the small box' if panel else ''), a['saved'] and a['hall'] == 1 and not a['pad'] and a['end'] and a['compact'] == bool(panel), a); p.shot(name + ' 5 saved')
    e = p.ev("(()=>{const h=hallRead()[0];return [h.u,h.s.length,/^data:image.png/.test(h.sig)]})()"); t('kept with its strokes and its picture', e == [1, 1, True], e)
    if panel: p.tap('#endmini', 2); a = p.st(); t('twice on the box: the whole card, nothing pressed', a['end'] and not a['compact'] and a['open'] and not a['pad'], a)
    p.tap(p.btn(CARD, 'padOpen()'), 2); a = p.st(); t('twice on SIGN AGAIN: the pad, the ink not wiped', a['pad'] and a['n'] == 1 and a['saved'], a)
    p.write(); p.tap(p.btn(PAD, 'sigSave()')); a = p.st(); t('signed again: the same run, not a second', a['hall'] == 1 and a['saved'] and p.ev('hallRead()[0].s.length') == 2, a)
    if panel: p.ev('miniTap()'); p.wait(300)
    # the game goes on: the pad and unsaved ink outlive the ending
    p.ev('sigClear();padOpen()'); p.wait(300); p.ev("__ram('1782')"); p.wait(700); t('the ending over, the pad stays', p.st()['pad'] and p.st()['end'])
    p.write(); p.ev('padClose()'); p.wait(700); a = p.st(); t('and the card with unsaved ink', a['end'] and a['n'] == 1 and not a['saved'])
    p.pg.reload(); p.wait(900); t('a reload: not over the map, the ink kept for LAST ENDING', not p.st()['end'] and p.st()['n'] == 1 and not p.st()['full'], p.st())
    # a run signed before 0.16 has only its picture
    p.ev("END.s=[];END.saved=true;localStorage.setItem('sotnhall',JSON.stringify([{ts:'x',d:END.d,sig:document.createElement('canvas').toDataURL()}]));endReopen()"); p.wait(300)
    t('a run signed before 0.16 still shows its picture', p.ev("!!document.querySelector('#sigbox img')"))
    t('no page errors', not p.err, p.err[:3]); p.pg.close()

if OUT: os.makedirs(OUT, exist_ok=True)
srv = subprocess.Popen([sys.executable, os.path.join(ROOT, 'tests/menutest/serve.py'), os.path.join(ROOT, 'app/assets'), sys.argv[1], PORT], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    time.sleep(1.5)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        art = None
        for name, w, h, dpr, panel in DEV:
            ctx = b.new_context(viewport={'width': round(w / dpr), 'height': round(h / dpr)}, device_scale_factor=dpr, has_touch=True)
            g = ctx.new_page()
            if art is None:   # the disc's font and logo, made once by the menu page
                g.goto(URL + '/menu/index.html'); g.wait_for_function("localStorage.getItem('sotnart')", timeout=60000); g.wait_for_timeout(1500); art = g.evaluate("localStorage.getItem('sotnart')")
            else: g.goto(URL + '/linkstub.js'); g.evaluate("a=>localStorage.setItem('sotnart',a)", art)
            g.close(); print('--', name); run(ctx, name, dpr, panel, w, h); ctx.close()
        b.close()
finally: srv.kill()
print('\n%d failed: %s' % (len(fails), '; '.join(fails)) if fails else '\nall passed'); sys.exit(1 if fails else 0)
