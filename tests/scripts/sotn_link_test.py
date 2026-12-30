#!/usr/bin/env python3
"""The map screen's page (link/index.html) where the game shows no map (0.36), in headless Chromium.
  python3 tests/scripts/sotn_link_test.py TRACK1.bin [OUTDIR]     (WSL; starts tests/menutest/serve.py itself; under a minute)
At ten sizes:
  - before the disc has been read the game's name stands on the screen whole, with and without a game running; afterwards its logo does
  - THE END comes in the game's five endings and at no other time: the film of the second castle runs in the same state. A card kept from there is thrown away
  - in the dream, in Dracula's room and in the prologue he is on no map: no mark; NEAR keeps the place he was at last, or shows the whole map if there is none or it is another game's
  - while an area loads everything stays as it was: the game has his new place then, and still the old room
ASSETS=folder: another build's pages. The page is fed RAM dumps of the game (sotn_map_probe.py makes them). OUTDIR's pictures hold game art: local only."""
import os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PORT = '8779'; URL = 'http://127.0.0.1:' + PORT; OUT = sys.argv[2] if len(sys.argv) > 2 else None
DUO = 1920 / 832
SIZES = [('Duo lower', 1280, 960, 2, 0), ('Duo upper, swapped', 1920, 1080, DUO, 0), ('Thor lower', 1240, 1080, 3, 0), ('beside the game', 960, 1080, DUO, 0), ('small 4-3', 640, 480, 1.5, 0),
         ('16-10 display', 2560, 1600, 2, 0), ('Duo, one screen', 1920, 1080, DUO, 1), ('Thor, one screen', 1920, 1080, 3, 1), ('Pocket S, one screen', 2560, 1440, 3, 1), ('phone, one screen', 2400, 1080, 2.625, 1)]
STATE, STEP, VARIANT, MAP, STAGE, PX, HPMAX = 0x8003C734, 0x80073060, 0x800978B4, 0x8013AED0, 0x800974A0, 0x800973F0, 0x80097BA4
# what is wrong with the quiet screen: letters of the name, and whatever stands on it, inside the page and clear of each other
QUIET = """n => { const R = e => e.getBoundingClientRect(), a = R(document.getElementById('app')), bad = [], box = {left: Math.max(0, a.left), top: Math.max(0, a.top), right: Math.min(innerWidth, a.right), bottom: Math.min(innerHeight, a.bottom)};
 const out = r => r.left < box.left - .5 || r.top < box.top - .5 || r.right > box.right + .5 || r.bottom > box.bottom + .5, show = e => getComputedStyle(e).display !== 'none' && R(e).width > 0;
 const q = document.getElementById('quiet'), g = [...document.querySelectorAll('#name .g')]; if (!show(q)) return ['the quiet screen is not up'];
 if (g.length !== n) bad.push(g.length + ' letters in the name, not ' + n);
 const cut = [...q.querySelectorAll('.g')].filter(e => out(R(e))).length, l = document.getElementById('logo'); if (cut) bad.push(cut + ' letters off the screen');
 if (n ? show(l) : !show(l)) bad.push(n ? 'the logo is up without the disc' : 'no logo'); if (show(l) && out(R(l))) bad.push('the logo runs off the screen');
 const parts = [['logo', [l]], ['name', g], ['strip', [...document.querySelectorAll('#qstats .g')]], ['last ending', [...document.querySelectorAll('#qend .g')]]].map(([w, e]) => [w, e.filter(show).map(R)]).filter(p => p[1].length)
  .map(([w, r]) => [w, Math.min(...r.map(x => x.top)), Math.max(...r.map(x => x.bottom))]);
 parts.forEach((p, i) => { if (i && p[1] < parts[i - 1][2] - .5) bad.push('the ' + p[0] + ' runs into the ' + parts[i - 1][0]); });
 const w = [...document.querySelectorAll('#name .t')].map(R); w.forEach((r, i) => { if (i && r.top < w[i - 1].bottom - .5) bad.push('the lines of the name overlap'); if (Math.abs(r.left + r.right - box.left - box.right) > 3) bad.push('a line of the name is not in the middle'); });
 return bad; }"""


def one(size):
    name, W, H, dpr, panel = size; res = []; t = lambda what, ok, info='': res.append((what, bool(ok), info))
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--disable-gpu']); ctx = b.new_context(viewport={'width': round(W / dpr), 'height': round(H / dpr)}, device_scale_factor=dpr, has_touch=True); g = ctx.new_page(); err = []; g.on('pageerror', lambda e: err.append(str(e))); ev = g.evaluate
        def up(rail, art=False):   # the page has started itself (its font is there), on one screen with the panel out
            g.wait_for_function("art => !!document.querySelector('#hint .g') && (!art || !!ART.logo && document.getElementById('logo').complete)", arg=art, timeout=20000)
            if panel and rail: ev('railOpen(true)'); g.wait_for_timeout(330)
        def page(more):
            g.goto(URL + '/link/index.html?' + more + ('&panel=1' if panel else '')); up('ram' in more); still()
        def still():   # its own timers off: every look at the game is one that is asked for here, or on a busy PC one falls between two steps of a check
            ev('() => { for (let i = 1; i < 1e5; i++) clearTimeout(i); tick(); draw(); }')
        def shot(n):
            if OUT: g.screenshot(path=os.path.join(OUT, '%s, %s.png' % (name, n)))
        poke = lambda **k: ev('l => l.forEach(([a, v]) => __poke(a, v))', [[globals()[a], v] for a, v in k.items()])
        # ---- the name, before any disc has been read
        n = len('SYMPHONY' + 'OF THE NIGHT'); page('x'); r = ev(QUIET, n); t('no game, no art: the name is whole', not r, r); shot('1 no art')
        page('ram=1782'); r = ev(QUIET, n); t('in play, no art: the name and the strip', not r and ev("document.querySelectorAll('#qstats .g').length") > 8, r); poke(STATE=1); ev('tick()'); r = ev(QUIET, n); t('at the title, no art', not r, r)
        # ---- the art read, by the menu page as in the app
        m = ctx.new_page(); m.goto(URL + '/menu/index.html'); m.wait_for_function("localStorage.getItem('sotnart')", timeout=60000); up(True, True); still(); m.close()
        poke(STATE=1); ev('tick()'); g.wait_for_timeout(120); r = ev(QUIET, 0); t('the art comes while it is up: the logo by itself', not r, r); shot('2 art')
        # ---- THE END
        page('ram=1782'); got = []
        for v in range(8): ev("() => { END = null; localStorage.removeItem('sotnend'); endView(false); }"); poke(STATE=9, VARIANT=v); ev('tick()'); got.append(ev("document.body.classList.contains('end') && !!END && END.live"))
        t('THE END in endings 1 to 5 only', got == [1 <= v <= 5 for v in range(8)], got)
        ev("() => { END = null; localStorage.removeItem('sotnend'); endView(false); }"); poke(STATE=2, VARIANT=0); ev('tick()'); was = ev("[st.on, st.rx, st.ry]"); poke(STATE=9); ev('tick()'); film = ev("[document.body.classList.contains('end'), document.body.classList.contains('map'), !!localStorage.getItem('sotnend')]"); poke(STATE=2); ev('tick()')
        t('the film: no card, none kept, the map again after it', film == [False, False, False] and ev("[st.on, st.rx, st.ry]") == was and was[0], [film, was])
        for v, keep in ((0, False), (6, False), (3, True)):
            page('ram=1782'); ev("v => { END = { d: endData(), s: [], ink: false, saved: false, closed: true, live: false, msg: '' }; END.d.v = v; endKeep(); }", v); page('ram=1782'); poke(STATE=1); ev('tick()'); n = ev("document.querySelectorAll('#qend .g').length")
            t('a card kept from variant %d %s' % (v, 'is offered again' if keep else 'is thrown away'), (ev('!!END'), n > 0) == (keep, keep), n)
        ev("() => { END = null; localStorage.removeItem('sotnend'); }")
        # ---- where the game has no map
        now = lambda mark: ev("m => { Date.now = () => m ? 256 : 0; draw(); return map.toDataURL(); }", mark); near = "view = 'near'; hint(); draw()"; whole = "view = 'whole'; hint(); draw()"
        for tag in ('2666', '1782'):
            page('ram=' + tag); ev(near); ev('tick()'); at = ev('[st.rx, st.ry]'); a, z = now(1), now(0); t(tag + ': in play the mark blinks', a != z and ev('st.here') and ev('!!st.room'))
            poke(MAP=0); ev('tick()'); t(tag + ': no map there: his last place, no mark', now(1) == z and now(0) == z and not ev('st.here') and not ev('st.room') and ev("document.body.classList.contains('map')")); shot('3 dream ' + tag)
            px = ev('a => XenoLink.u32(a)', PX); poke(PX=px + 0x300); ev('tick()'); t(tag + ': it stays as he walks', now(1) == z and ev('[st.rx, st.ry]') == at)
            ev(whole); q = now(1); t(tag + ': WHOLE without a mark too', q == now(0)); ev(near); poke(PX=px, MAP=1); ev('tick()'); t(tag + ': back on the map', now(1) == a and ev('[st.rx, st.ry]') == at)
            stage = ev('a => XenoLink.u32(a)', STAGE); up_ = "document.body.classList.contains('map')"
            for s, to in ((6, 0x12), (9, stage ^ 0x20), (2, stage)): poke(STEP=s, STAGE=to, PX=px + 0x300); ev('tick()'); t('%s: an area loads (step %d, stage %x): all as it was' % (tag, s, to), now(1) == a and now(0) == z and ev(up_) and ev('st.here') and ev('[st.rx, st.ry]') == at)
            poke(STEP=6, PX=0x7FFFFFFF); ev('tick()'); t(tag + ': also with a place that is nowhere', now(1) == a and ev(up_))
            poke(STEP=3, MAP=0, STAGE=0x12 if tag == '2666' else stage, PX=0); ev('tick()'); t(tag + ': and in the dream then the place he came from, no mark', now(1) == z and now(0) == z and ev('[st.rx, st.ry]') == at)
            poke(STATE=1, STAGE=stage, PX=px, MAP=1); ev('tick()'); off = ev(up_); poke(STATE=4); ev('tick()'); off2 = ev(up_); poke(STATE=2, STEP=6); ev('tick()'); off3 = ev(up_); poke(STEP=3); ev('tick()'); t(tag + ': a game that begins: the quiet screen until he is there', not (off or off2 or off3) and ev(up_) and now(1) == a, [off, off2, off3])
            if tag == '1782': continue
            stage = ev('a => XenoLink.u32(a)', STAGE); poke(STAGE=0x1F); ev('tick()'); t('the prologue: no mark', now(1) == now(0) and not ev('st.here')); poke(STAGE=stage); ev('tick()')
            ev('_linkTourGo(0)'); i = ev("() => _linkTour().steps.findIndex(s => s[0] === 'here')"); poke(MAP=0); ev('() => { tick(); draw(); }'); ev('i => _linkTourGo(i)', i); c = ev("() => { const r = document.querySelector('#tour .tcard').getBoundingClientRect(); return [r.left, r.top, innerWidth - r.right, innerHeight - r.bottom].map(Math.round); }")
            t('the tour at WHERE YOU ARE: the card alone', min(c) >= 0 and ev("document.querySelector('#tour .tfr').style.display") == 'none', c); ev('_linkTourGo(-1)')
        page('ram=2666&map=0'); ev(near); a = now(1); ev(whole); t('begun in the dream: NEAR shows the whole map', a == now(1) and ev('st.rx') == -1, ev('st.rx')); ev(near); poke(MAP=1); ev('tick()'); t('and his place as soon as there is one', now(1) != a and ev('st.here') and ev('st.rx') >= 0)
        page('ram=1782'); ev(near); ev('tick()'); at = ev('[st.rx, st.ry, st.inv]'); ev("() => { __ram('2666'); }"); poke(MAP=0); ev('tick()'); t("another game's place is dropped", ev('st.rx') == -1, at)
        t('no page errors', not err, err[:3]); b.close()
    return name, res


if __name__ == '__main__':
    if OUT: os.makedirs(OUT, exist_ok=True)
    root = os.path.dirname(HERE); srv = subprocess.Popen([sys.executable, os.path.join(HERE, 'menutest/serve.py'), os.environ.get('ASSETS', os.path.join(root, 'app/assets')), sys.argv[1], PORT], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); bad = n = 0; t0 = time.time()
    try:
        time.sleep(1.2)
        with ThreadPoolExecutor(int(os.environ.get('JOBS', '4'))) as X:
            for name, res in X.map(one, SIZES):
                F = [(w, i) for w, ok, i in res if not ok]; n += len(res); bad += len(F); print('%s %s: %d checks' % ('FAIL' if F else 'PASS', name, len(res)), flush=True); [print('     %s  (%s)' % (w, i)) for w, i in F]
    finally: srv.kill()
    print('\n%d checks, %s, %.0f s' % (n, '%d failed' % bad if bad else 'all passed', time.time() - t0)); sys.exit(1 if bad else 0)
