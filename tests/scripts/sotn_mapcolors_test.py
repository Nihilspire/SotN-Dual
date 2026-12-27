#!/usr/bin/env python3
"""The castle map's colors and its place inside the frame (0.33), on the map screen and in SETTINGS > PICTURE, in headless Chromium.
  python3 tests/scripts/sotn_mapcolors_test.py TRACK1.bin [OUTDIR]     (WSL; starts tests/menutest/serve.py itself; under a minute)
Map screen, at ten sizes, both castles with every room seen, one with every second room only bought, and a game just begun; NEAR and WHOLE:
  - every map pixel has the color it should, in DS STYLE and in ORIGINAL: the picture is built again here from the blueprint and the RAM
  - WHOLE has every room on it, a map pixel clear of the frame's art, and is drawn no smaller than 0.32 drew it
  - the strip, the map and the tabs lie on whole screen pixels and don't touch, nor does the list on SPELLS, whose outline is outside it
  - the app's call changes the map at once with the game paused, and the page starts in the color it is set to
MAP COLORS in PICTURE, at nine sizes: its words, its note whole in the room it has, a press, and greyed out with LINK off.
The map screen is fed RAM dumps of the game (sotn_map_probe.py makes them). OUTDIR's pictures hold game art: local only."""
import base64, io, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PORT = '8773'; URL = 'http://127.0.0.1:' + PORT; OUT = sys.argv[2] if len(sys.argv) > 2 else None
DUO = 1920 / 832
LINK = [('Duo lower', 1280, 960, 2, 0), ('Duo upper, swapped', 1920, 1080, DUO, 0), ('Thor lower', 1240, 1080, 3, 0), ('beside the game', 960, 1080, DUO, 0), ('small 4-3', 640, 480, 1.5, 0),
        ('16:10 display', 2560, 1600, 2, 0), ('Duo, one screen', 1920, 1080, DUO, 1), ('Thor, one screen', 1920, 1080, 3, 1), ('Pocket S, one screen', 2560, 1440, 3, 1), ('phone, one screen', 2400, 1080, 2.625, 1)]
MENU = [('Duo upper', 1920, 1080, DUO), ('Duo lower', 1280, 960, 2), ('Thor upper', 1920, 1080, 3), ('Thor lower', 1240, 1080, 3), ('Pocket S', 2560, 1440, 3),
        ('beside the game', 960, 1080, DUO), ('phone across', 2400, 1080, 2.625), ('phone upright', 1080, 2400, 2.625), ('small 4-3', 640, 480, 1.5)]
# the palette's entries on this map: a room, its walls, a save room, a warp room; a room only bought and its walls
COLORS = {True: {1: 0xA04080, 14: 0xF8F8F8, 4: 0xF80000, 5: 0x0000F8, 3: 0x400040, 13: 0xF8F8F8}, False: {1: 0x5070F8, 14: 0xC0C0C0, 4: 0xF80000, 5: 0xF88000, 3: 0x383860, 13: 0x909090}}
# what the RAM says he has seen. 1782 is a finished game (both castles whole), standing in the inverted one
CASES = [('inverted castle, all seen', '1782', '0'), ('castle, all seen', '1782', '__poke(0x800974A0, XenoLink.u32(0x800974A0) & ~0x20)'), ('a game just begun', '2666', '0'),
         ('castle, half of it only bought', '1782', """__poke(0x800974A0, XenoLink.u32(0x800974A0) & ~0x20); for (let i = 0; i < 0x400; i += 4) __poke(0x8006BB74 + i, XenoLink.u32(0x8006BB74 + i) & 0x11111111 | (XenoLink.u32(0x8006BB74 + i) & 0x44444444) * 2)""")]
# the page's map and frame as pictures, his room not blinking, and the picture's entries as the game would have them in VRAM
STATE = """()=>{ const hx = (a, n) => hexBytes(XenoLink.readHex(a, n)), inv = !!(XenoLink.u32(SM.STAGE) & 0x20), cm = hx(SM.CASTLE_MAP, 0x800), img = SM.build(blue, cm, hx(SM.FLAGS, 0x300), inv);
 const d = devicePixelRatio, R = q => { const r = document.querySelector(q).getBoundingClientRect(); return [r.left * d, r.top * d, r.right * d, r.bottom * d]; };
 const s = st.room[2] / 3, o = inv ? 0 : 1; return {inv, img: btoa(String.fromCharCode(...img)), b: SM.bounds(cm, inv), s, ox: st.room[0] - (st.rx * 4 + o) * s, oy: st.room[1] - (st.ry * 4 + o) * s, map: map.toDataURL(), frame: frame_.toDataURL(),
  rem: framePx(), strip: R('#strip'), win: R('#mapwin'), tabs: R('#tabs'), hint: R('#hint'), h: innerHeight * d}; }"""
png = lambda u: np.asarray(Image.open(io.BytesIO(base64.b64decode(u.split(',')[1]))).convert('RGBA')).astype(np.int64)

def want(r, ds):   # the 256 x 256 picture, turned round in the inverted castle, in this setting's colors; None where an entry has no color of its own
    b = np.frombuffer(base64.b64decode(r['img']), dtype=np.uint8).reshape(256, 128); v = np.zeros((256, 256), int); v[:, 0::2] = b & 15; v[:, 1::2] = b >> 4
    if r['inv']: v = v[::-1, ::-1]
    c = np.full(v.shape, -1); [c.__setitem__(v == k, q) for k, q in COLORS[ds].items()]; return c, v

def look(r, ds, whole):   # what is wrong with the map on the page
    bad = []; m, f = png(r['map']), png(r['frame']); H, W = m.shape[:2]; s, ox, oy = int(r['s']), int(r['ox']), int(r['oy']); c, v = want(r, ds); on = m[..., 3] > 0
    if ((c < 0) & (v > 0)).any(): bad.append('a palette entry with no color of its own: %s' % sorted(set(v[(c < 0) & (v > 0)].tolist())))
    y, x = np.mgrid[0:H, 0:W]; my, mx = (y - oy) // s, (x - ox) // s; inside = (my >= 0) & (my < 256) & (mx >= 0) & (mx < 256); w = np.full((H, W), -1); w[inside] = c[my[inside], mx[inside]]
    got = np.where(on, m[..., 0] << 16 | m[..., 1] << 8 | m[..., 2], -1)
    if (got != w).any(): i = np.argwhere(got != w)[0]; bad.append('%d pixels differ, the first is #%06x and should be #%06x' % ((got != w).sum(), got[tuple(i)] & 0xFFFFFF, w[tuple(i)] & 0xFFFFFF))
    if whole:
        if on.sum() != (v > 0).sum() * s * s: bad.append('%d of %d map pixels are on the window' % (on.sum() // s // s, (v > 0).sum()))
        art = f[..., 3] > 0; near = [(dy, dx) for dy in (-s, 0, s) for dx in (-s, 0, s) if (np.roll(on, (dy, dx), (0, 1)) & art).any()]
        if near: bad.append('rooms %s the frame' % ('under' if (0, 0) in near else 'nearer than a map pixel to'))
        b = r['b']; bw, bh = [(b[k + 2] - b[k] + 1) * 4 + 1 for k in (0, 1)]; old = max(1, int(min(W / (bw + 8), (H - 6 * r['rem']) / (bh + 8))))
        if s < old: bad.append('drawn at %d, 0.32 had %d' % (s, old))
    return bad

def link(size):
    name, W, H, dpr, panel = size; res, n, notes = [], 0, []
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--disable-gpu']); ctx = b.new_context(viewport={'width': round(W / dpr), 'height': round(H / dpr)}, device_scale_factor=dpr, has_touch=True); g = ctx.new_page(); err = []; g.on('pageerror', lambda e: err.append(str(e)))
        g.goto(URL + '/menu/index.html'); g.wait_for_function("localStorage.getItem('sotnart')", timeout=60000)
        def page(tag, more=''):
            g.goto(URL + '/link/index.html?ram=%s%s%s' % (tag, '&panel=1' if panel else '', more)); g.wait_for_function("document.body.classList.contains('map')"); g.evaluate("()=>{ Date.now = () => 0; window.frame_ = document.getElementById('frame'); }")
            if panel: g.evaluate('railOpen(true)'); g.wait_for_timeout(330)
        for case, tag, js in CASES:
            page(tag); g.evaluate('()=>{' + js + '; tick(); }')
            for view in ('whole', 'near'):
                for ds in (True, False):
                    g.evaluate('([v, ds])=>{ view = v; hint(); mapLookIs(ds); }', [view, ds]); r = g.evaluate(STATE); n += 1; res += [('%s, %s, %s' % (case, view.upper(), 'DS STYLE' if ds else 'ORIGINAL'), x) for x in look(r, ds, view == 'whole')]
                    if OUT and ds: g.evaluate('()=>{ Date.now = () => 256; draw(); }'); g.screenshot(path=os.path.join(OUT, '%s, %s, %s.png' % (name, case, view))); g.evaluate('()=>{ Date.now = () => 0; draw(); }')
                    if view == 'whole' and ds:
                        m = png(r['map'])[..., 3] > 0; q = [r['hint'][k] - r['win'][k % 2] for k in range(4)]; notes.append('%dx%s' % (r['s'], ' (%d map pixels behind the word)' % round(m[round(q[1]):round(q[3]), round(q[0]):round(q[2])].sum() / r['s'] ** 2) if m[round(q[1]):round(q[3]), round(q[0]):round(q[2])].any() else ''))
            for q, i in (('strip', 1), ('strip', 3), ('win', 1), ('win', 3), ('tabs', 1), ('tabs', 3)):   # the page's lengths go by 64ths, so a tenth is none; from the bottom too, as this window can end within a pixel
                if min(abs(x - round(x)) for x in (r[q][i], r['h'] - r[q][i])) > .1: res.append((case, '%s is off the screen\'s pixels: %.2f' % (q, r[q][i])))
            if not (r['strip'][1] >= r['rem'] and r['strip'][3] + r['rem'] < r['win'][1] < r['win'][3] < r['tabs'][1] < r['tabs'][3] < r['h']): res.append((case, 'the strip, the map and the tabs touch: %s' % [r[k] for k in ('strip', 'win', 'tabs')]))
        # the app's call, with the game paused under the menu: no tick builds the map again, and it changes all the same
        for start in (True, False):
            page('1782', '' if start else '&mapds=0'); g.evaluate("()=>{ tick(); XenoLink.running = () => false; }"); whole = g.evaluate("view === 'whole'")
            for what, js, ds in (('starts in', 'draw()', start), ('paused, set to', 'mapLookIs(%s)' % str(not start).lower(), not start), ('paused, set back to', 'mapLookIs(%s)' % str(start).lower(), start)):
                r = g.evaluate(STATE.replace('()=>{', '()=>{ %s;' % js, 1)); n += 1; res += [('%s %s' % (what, 'DS STYLE' if ds else 'ORIGINAL'), x) for x in look(r, ds, whole)]
        gap = g.evaluate("()=>{ showTab('spells'); const R = q => document.querySelector(q).getBoundingClientRect(), u = parseFloat(document.documentElement.style.fontSize); return [(R('#spells').top - R('#strip').bottom) / u, (R('#tabs').top - R('#spells').bottom) / u]; }")
        if min(gap) < 2.95: res.append(('SPELLS', 'its list is %.1f from the strip and %.1f from the tabs, and should be 3' % tuple(gap)))
        res += [('page error', e) for e in err[:3]]; b.close()
    return name, n, res, ', '.join(notes)

NOTE = """()=>{ const e = document.querySelector('#s-picture [data-key="mapds"]'), l = document.querySelector('#s-picture .line'), f = document.querySelector('#s-picture .foot'), R = x => x.getBoundingClientRect(), bad = []; e.blur(); e.focus(); e.scrollIntoView({block: 'nearest'});
 const n = e.dataset.note, rows = [...l.children].filter(d => d.querySelector('.g')), g = [...l.querySelectorAll('.g')].map(R), room = 18 * parseFloat(document.documentElement.style.fontSize), k = R(e), t = [...e.querySelectorAll('.g')].map(R);
 if (rows.reduce((a, d) => a + d.querySelectorAll('.g').length, 0) !== n.length - rows.length + 1) bad.push('letters missing'); if ([...n].some(x => x !== ' ' && !GL[x])) bad.push('a sign the font has not');
 if (rows.length > 2 || R(l).height > room + 1) bad.push(rows.length + ' lines in the room of two'); if (g.some(r => r.left < 0 || r.right > innerWidth || r.bottom > R(f).top + 1) || R(f).bottom > innerHeight + 1) bad.push('the note runs off its place');
 if (t.some(r => r.left < k.left || r.right > k.right || r.top < k.top || r.bottom > k.bottom)) bad.push('its letters run out of the button'); return [e.getAttribute('aria-label'), n, e.classList.contains('off'), bad]; }"""
def menu(size):
    name, W, H, dpr = size; res = []
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--disable-gpu']); g = b.new_context(viewport={'width': round(W / dpr), 'height': round(H / dpr)}, device_scale_factor=dpr, has_touch=True).new_page(); err = []; g.on('pageerror', lambda e: err.append(str(e)))
        g.goto(URL + '/menu/index.html'); g.wait_for_function("localStorage.getItem('sotnart')", timeout=60000); g.wait_for_timeout(300)
        g.evaluate("()=>{ const st = App.state, o = window.__o = {wide: true, wideFramed: true, wideGilded: true}; window.__set = []; App.state = () => { const s = JSON.parse(st()); Object.assign(s.opts, o); s.secondScreen = true; return JSON.stringify(s); }; App.setBool = (k, v) => { __set.push(k + ' ' + v); o[k] = v; }; refresh(); go('s-settings'); go('s-picture'); }"); g.wait_for_timeout(60)
        for val, words in (('DS STYLE', "As in the DS Castlevanias: red save rooms, blue warp rooms."), ('ORIGINAL', "As on this game's own map: red save rooms, orange warp rooms."), ('DS STYLE', "As in the DS Castlevanias: red save rooms, blue warp rooms.")):
            label, note, off, bad = g.evaluate(NOTE); res += [(val, x) for x in bad]
            if label != 'MAP COLORS: ' + val or note != words or off: res.append((val, 'reads %r, %r' % (label, note)))
            if OUT: g.screenshot(path=os.path.join(OUT, 'menu, %s, %s.png' % (name, val)))
            r = g.evaluate("()=>{ const r = document.querySelector('#s-picture [data-key=\"mapds\"]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }"); g.touchscreen.tap(*r); g.wait_for_timeout(120)
        if g.evaluate('__set') != ['mapDs false', 'mapDs true', 'mapDs false']: res.append(('presses', str(g.evaluate('__set'))))
        g.evaluate("()=>{ __o.link = false; __set.length = 0; refresh(); }"); label, note, off, bad = g.evaluate(NOTE); g.evaluate("document.querySelector('#s-picture [data-key=\"mapds\"]').click()")
        if not off or g.evaluate('__set'): res.append(('LINK off', 'it is not greyed out, or a press still counts'))
        res += [('page error', e) for e in err[:3]]; b.close()
    return name, res

def crowd():   # how many browsers at once: one for each GB that is free, as other work may share the machine
    try: return max(2, min(9, int(next(l for l in open('/proc/meminfo') if l.startswith('MemAvailable')).split()[1]) // 1000000))
    except OSError: return 4

if __name__ == '__main__':
    if OUT: os.makedirs(OUT, exist_ok=True)
    srv = subprocess.Popen([sys.executable, HERE + '/menutest/serve.py', os.path.join(os.path.dirname(HERE), 'app/assets'), sys.argv[1], PORT]); time.sleep(.6); flaws = 0; T0 = time.time()
    try:
        with ThreadPoolExecutor(crowd()) as ex:
            a, m = [ex.submit(link, s) for s in LINK], [ex.submit(menu, s) for s in MENU]
            for f in a:
                name, n, bad, notes = f.result(); flaws += len(bad); print('%s map screen, %s: %d pictures; WHOLE at %s' % ('FAIL' if bad else 'PASS', name, n, notes)); [print('       %-52s %s' % x) for x in bad[:12]]
            for f in m: name, bad = f.result(); flaws += len(bad); print('%s MAP COLORS, %s' % ('FAIL' if bad else 'PASS', name)); [print('       %-52s %s' % x) for x in bad[:12]]
    finally: srv.kill()
    print('\n%s, %.0f s' % ('%d flaws' % flaws if flaws else 'all passed', time.time() - T0)); sys.exit(1 if flaws else 0)
