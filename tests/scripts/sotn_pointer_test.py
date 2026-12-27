#!/usr/bin/env python3
"""The menu's red pointer (0.30): on every page and at every screen size the selected item has its mark, and a pointer is whole: not cut
off by the screen or a list's edge, and not over letters or another control.
  python3 tests/scripts/sotn_pointer_test.py TRACK1.bin [OUTDIR]     (starts tests/menutest/serve.py itself; OUTDIR's pictures hold game art: local only)
Each item is selected in turn, as the pad does it. The pointer's box comes from the layout, cut by the screen and by every list it is
in; on the pages with an arrow button its red pixels are counted as well."""
import io, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = sys.argv[2] if len(sys.argv) > 2 else None; PORT = '8774'; URL = 'http://127.0.0.1:' + PORT
SIZES = [('Duo upper', 1920, 1080, 1920 / 832), ('Duo lower', 1280, 960, 2), ('Thor upper', 1920, 1080, 3), ('Thor lower', 1240, 1080, 3),
         ('phone across', 2400, 1080, 2.625), ('phone upright', 1080, 2400, 2.625), ('small 4-3', 640, 480, 1.5)]
# a stand-in app with something on every page
FILL = """()=>{ const st = App.state, o = {}, day = 864e5, now = Date.now(); window.__run = false; window.__o = o; window.__s = {};
 App.state = () => { const s = JSON.parse(st()); Object.assign(s.opts, {wide:true, wideFramed:true}, o); Object.assign(s, __s); s.running = __run; s.secondScreen = true; s.folder = '/storage/emulated/0/SotN';
  s.mods = [{id:'a', name:'Infinite health points', on:true, removable:true}, {id:'b', name:'Max hearts', on:false, removable:true}, {id:'c', name:'From mods.txt', on:false}];
  s.slots = [{t:now - 6e5, img:'', w:256, h:240}, {t:now - day, img:'', w:256, h:240}, {t:now - 40 * day, img:'', w:256, h:240}, {t:0}];
  s.resume = {t:now - 36e5, disc:0}; s.card = {exists:true, formatted:true, blocksUsed:3, saves:['ALUCARD 200.6%', 'RICHTER', 'ALUCARD 12%', 'MARIA']}; s.bios = ['scph1001.bin'];
  s.ra = {on:true, game:'Castlevania: Symphony of the Night', user:'someone', points:1234, unlocked:2, total:5, state:'in'}; return JSON.stringify(s); };
 App.setBool = App.setInt = (k, v) => { o[k] = v; };
 App.raList = () => JSON.stringify({title:'Castlevania: Symphony of the Night', icon:'', unlocked:2, total:5, points:15, pointsTotal:60, list:[1, 1, 2, 2, 7].map((b, i) => ({id:i, b:b, title:'Achievement number ' + (i + 1),
  desc:'Defeat the boss of the Marble Gallery without being hit once', pts:5 * (i + 1), time:b === 2 ? now / 1000 - i * 9e4 : 0, type:i % 4, rarity:12.3, prog:b === 7 ? '3/9' : '', pct:33}))});
 App.listDir = p => JSON.stringify({path:p || '/storage/emulated/0/Download/PlayStation', parent:'/storage/emulated/0', entries:[{name:'Castlevania - Symphony of the Night (USA)', path:'/a', dir:true}]
  .concat([...Array(14)].map((_, i) => ({name:'Castlevania - Symphony of the Night (USA) (Track ' + (i + 1) + ').cue', path:'/f' + i, disc:true, bios:true, card:true, size:5e5 * (i * i * 90 + 1)})))});
 localStorage.setItem('sotnhall', JSON.stringify([1, 2, 5].map(v => ({ts:'DEC ' + v + ' 2026', d:{h:9, m:5, s:7, rooms:900, v:v}, sig:''})))); refresh(); }"""
PAGES = [('launcher', "stack=['s-launch'];show('s-launch')")] + [(n, "go('s-%s')" % n) for n in ('settings', 'discs', 'picture', 'effects', 'controls', 'buttons', 'spellkeys', 'runs', 'card', 'system', 'mods', 'lics')] + [
    ('picture, long words', "__o.screen=2;__o.wideGilded=false;refresh();go('s-picture')"), ('disc picker', 'pickDisc(0)'), ('bios picker', 'pickBios()'), ('card picker', 'pickCard()'),
    ('retroachievements', 'openRa()'), ('achievements', 'openAch()'), ('save states', 'openStates()')] + [('licence %d' % i, "go('s-lics');openLic(%d)" % i) for i in range(6)] + [
    ('paused', "__run=true;refresh();openPause()"), ('launcher, game on', "__run=true;refresh();openLauncher()"), ('launcher, no files', "__s={storage:false};refresh()"), ('launcher, asks no more', "__s={storage:false,allowIn:'Files and media'};refresh()")]
# the pointer beside the selected item: its box, how much of it shows and what it lies over; with none, the item's own mark
LOOK = """()=>{ const e = document.activeElement, s = getComputedStyle(e, '::before'), f = parseFloat, key = e.dataset.key || e.id, edge = x => { const c = getComputedStyle(x); return [c.borderColor, c.outlineStyle + c.outlineColor + c.outlineWidth, c.backgroundColor].join(); };
 if (!e.dataset || !('nav' in e.dataset)) return {key, field: true};
 if (s.display === 'none' || s.content === 'none') { const on = edge(e); e.blur(); const off = edge(e); e.focus({preventScroll:true}); return {key, ring: on !== off}; }
 const r = e.getBoundingClientRect(), x = r.left + e.clientLeft + f(s.left), y = r.top + e.clientTop + f(s.top) + f(s.marginTop), w = f(s.borderLeftWidth), h = f(s.borderTopWidth) + f(s.borderBottomWidth);
 const cut = (a, n) => { a = [Math.max(0, a[0]), Math.max(0, a[1]), Math.min(innerWidth, a[2]), Math.min(innerHeight, a[3])];   /* what the screen and the lists it is in leave of a box */
  for (let p = n.parentElement; p; p = p.parentElement) { if (getComputedStyle(p).overflowX === 'visible') continue; const q = p.getBoundingClientRect(), l = q.left + p.clientLeft, t = q.top + p.clientTop;
   a = [Math.max(a[0], l), Math.max(a[1], t), Math.min(a[2], l + p.clientWidth), Math.min(a[3], t + p.clientHeight)]; } return a; };
 const a = cut([x, y, x + w, y + h], e);
 const over = [...document.querySelectorAll('.screen.on .g, .screen.on .nav, .screen.on input')].filter(n => n !== e && !e.contains(n) && !n.contains(e)).filter(n => { const r = n.getBoundingClientRect(), q = cut([r.left, r.top, r.right, r.bottom], n);
  return q[2] > q[0] && q[3] > q[1] && q[0] < x + w - .5 && q[2] > x + .5 && q[1] < y + h - .5 && q[3] > y + .5; }).map(n => n.dataset.key || n.id || 'letters');
 return {key, box: [x, y, w, h], shows: Math.max(0, a[2] - a[0]) * Math.max(0, a[3] - a[1]) / (w * h), left: (a[0] - x) / w, over: [...new Set(over)]}; }"""

def run(size):
    name, W, H, dpr = size; out, bad, seen = [], [], 0
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--disable-gpu']); g = b.new_context(viewport={'width': round(W / dpr), 'height': round(H / dpr)}, device_scale_factor=dpr, has_touch=True).new_page(); err = []
        g.on('pageerror', lambda e: err.append(str(e)))
        g.goto(URL + '/menu/index.html'); g.wait_for_function("localStorage.getItem('sotnart')", timeout=60000); g.wait_for_timeout(900)
        g.evaluate(FILL); rem = float(g.evaluate('parseFloat(document.documentElement.style.fontSize)'))
        for page, js in PAGES:
            g.evaluate("()=>{ __run = false; __s = {}; delete __o.screen; delete __o.wideGilded; refresh(); stack = ['s-launch']; show('s-launch'); }"); g.evaluate('()=>{' + js + '}'); g.wait_for_timeout(40)
            n = g.evaluate('navItems().length'); flaws = {}
            for i in range(n):
                g.evaluate("i=>{ const e = navItems()[i]; e.focus(); e.scrollIntoView({block:'nearest'}); }", i); r = g.evaluate(LOOK); seen += 1
                if r.get('field'): continue
                if 'ring' in r:
                    if not r['ring']: flaws.setdefault('no mark at all', []).append(r['key'])
                    continue
                if r['shows'] < .995: flaws.setdefault('cut off (%d%% shows)' % round(100 * r['shows']), []).append(r['key'])
                if r['over']: flaws.setdefault('over ' + ', '.join(r['over'][:3]), []).append(r['key'])
                if g.evaluate("!!document.activeElement.closest('.top')"):
                    x, y, w, h = r['box']; p = {'x': max(0, x - rem), 'y': max(0, y - rem), 'width': w + 2 * rem, 'height': h + 2 * rem}; im = Image.open(io.BytesIO(g.screenshot(clip=p))).convert('RGB')
                    a = np.asarray(im).astype(int); red = ((a[..., 0] > 170) & (a[..., 1] < 110) & (a[..., 2] < 100)).sum(); full = w * h * dpr * dpr / 2
                    if not .85 < red / full < 1.15: flaws.setdefault('%d%% of its red on the picture' % round(100 * red / full), []).append(r['key'])
                    if OUT and i == 0: g.screenshot(path=os.path.join(OUT, '%s, %s.png' % (name, page)))
            for k, v in flaws.items(): bad.append((page, k, v))
        if err: bad.append(('any page', 'errors: ' + '; '.join(err[:3]), []))
        b.close()
    return name, '%dx%d, 1rem = %.2f px' % (round(W / dpr), round(H / dpr), rem), seen, bad

if __name__ == '__main__':
    if OUT: os.makedirs(OUT, exist_ok=True)
    srv = subprocess.Popen([sys.executable, HERE + '/menutest/serve.py', os.path.join(os.path.dirname(HERE), 'app/assets'), sys.argv[1], PORT]); time.sleep(.6); flaws = 0
    try:
        with ThreadPoolExecutor(len(SIZES)) as ex:
            for name, what, seen, bad in ex.map(run, SIZES):
                print('%s %s (%s): %d items' % ('FAIL' if bad else 'PASS', name, what, seen)); flaws += len(bad)
                for page, k, v in bad: print('       %-20s %-34s %s' % (page, k, ', '.join(v[:6]) + (' and %d more' % (len(v) - 6) if len(v) > 6 else '')))
    finally: srv.kill()
    print('%d flaws' % flaws if flaws else 'all passed'); sys.exit(1 if flaws else 0)
