"""tests/pc's own test: the window (front.html) shows what the exact pictures (Pc.screens) show, for a device's two screens: the launcher, a page of the settings, the game in play, the map.
python3 tests/pc/pc_test.py [duo|thor|one] [STATE]    under a minute. The game moves on between two pictures, so in play the best of many is taken, and what stands still has to be the same."""
import io, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
from pc import Pc, PC, App
import app as rig
rig.SCREENS['one'] = [(1920, 1080, 369 / 160)]
SAVE = os.path.expanduser('~/sotn-work/states/1782_f4760.state')
bad = 0


def t(what, ok, *more):
    global bad; bad += not ok; print(('ok   ' if ok else 'FAIL ') + what + ('' if ok else '   ' + str(more)), flush=True)
def far(a, b):
    """how two pictures differ: the share of dots within 2 levels, within 8, and over 24"""
    e = np.abs(np.asarray(a.convert('RGB')).astype(int) - np.asarray(b.convert('RGB')).astype(int)).max(2); return (e <= 2).mean() * 100, (e <= 8).mean() * 100, (e > 24).mean() * 100


class Window(Pc):
    """the app as live.py starts it, and its window in a headless browser at one dot to one"""
    JVM = ['-Drig.gl=tape', '-Drig.pc=' + PC]
    def sync(s): return []
    def open(s, gap=48):
        s.W = rig.SCREENS[s.dev]; s.w = max(w for w, h, d in s.W); s.h = sum(h for w, h, d in s.W) + gap * (len(s.W) - 1)
        from playwright.sync_api import sync_playwright
        if App.P is None: App.P = sync_playwright().start()
        s.b = App.P.chromium.launch(args=['--force-device-scale-factor=1', '--disable-lcd-text', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--window-size=%d,%d' % (s.w, s.h), '--autoplay-policy=no-user-gesture-required'])
        s.f = s.b.new_context(viewport={'width': s.w, 'height': s.h}).new_page(); s.said = []; s.f.on('pageerror', lambda e: s.said.append(str(e)[:300])); s.f.on('console', lambda m: s.said.append(m.text[:300]) if m.type == 'error' else None)
        s.f.goto('http://127.0.0.1:%d/?bare&size=both' % s.port)
    def frame(s, web): return next((f for f in s.f.frames if 'rigweb=%d' % web in f.url), None)
    def pic(s):
        im = Image.open(io.BytesIO(s.f.screenshot())).convert('RGB'); y, o = 0, []
        for w, h, d in s.W: x = (s.w - w) // 2; o.append(im.crop((x, y, x + w, y + h))); y += h + 48
        return o
    def rest(s, ms): s.f.wait_for_timeout(ms)
    def hit(s, k, ms=70, wait=250): s.cmd('key', k=k); s.rest(ms); s.cmd('key', k=k, down=False); s.rest(wait)


def main(dev='duo', state=SAVE):
    st = {'1': state} if os.path.exists(state) else {}; pr = {'fxLight': True, 'fxShadow': True, 'fxWater': True, 'fxAir': True, 'screen': 1}
    st = {'slot1': state} if st else {}
    w = Window(dev, prefs=pr, states=st, alone=True); w.dev = dev; w.open(); e = Pc(dev, prefs=pr, states=st); e.pause(300)
    seen = "try{localStorage.sotnmenutour='1';localStorage.sotnlinktour='1'}catch(e){}"; w.f.evaluate(seen); w.f.reload(); w.rest(1500)
    e.until(lambda: e.menu.E('!ART.busy&&!!ART.for'), 60000, 100); m = w.frame(1); m.wait_for_function('!ART.busy&&!!ART.for', timeout=60000); e.pause(500); w.rest(800)
    # 1080 lines at a density of 3 make the launcher's backdrop 4.5 dots to a pixel of the art: every second edge falls on half a dot, and the two round it to different sides
    def same(what, least=98.5 if dev == 'thor' else 99.5):
        a, b = list(e.screens().values()), w.pic(); r = [far(x, y) for x, y in zip(a, b)]
        t('%s: the window is the exact picture, dot for dot' % what, all(q[1] >= least for q in r), [tuple(round(v, 2) for v in q) for q in r]); print('     ', [tuple(round(v, 2) for v in q) for q in r])
        for i, (x, y) in enumerate(zip(a, b)): x.save('/dev/shm/pct_%d_exact.png' % i); y.save('/dev/shm/pct_%d_window.png' % i)
    same('launcher')
    # both pages were just loaded over another one (a frame's empty first document, a window loaded again), whose question to the app may still stand: the app's next word has to reach the new page
    on = "document.querySelector('.screen.on').id"; L = []
    for page, back, rest in ((e.menu.E, lambda: (e.cmd('key', k='BACK'), e.pause(40), e.cmd('key', k='BACK', down=False), e.pause(400)), e.pause), (m.evaluate, lambda: w.hit('BACK', wait=400), w.rest)):
        page("document.querySelector('.screen.on [data-key=settings]').click()"); rest(300); L.append(page(on)); back(); L.append(page(on))
    t('the first BACK reaches the page, in the exact one and in the window', L == ['s-settings', 's-launch'] * 2, L)
    e.press('settings', 'picture'); e.pause(300)
    for k in ('settings', 'picture'): m.evaluate("k=>document.querySelector('.screen.on [data-key=\"'+k+'\"]').click()", k); w.rest(350)
    e.menu.E('document.activeElement.blur()'); m.evaluate('document.activeElement.blur()'); e.pause(200); w.rest(200); same('a page of the settings')
    if st:
        for a in (e.menu, m): a.evaluate("go('s-launch')") if a is m else a.E("go('s-launch')")
        e.pause(400); w.rest(400)
        e.press('states', 'sl1'); e.pause(450); e.press('sl1'); ok = e.until(e.playing, 15000); m.evaluate("document.querySelector('.screen.on [data-key=states]').click()"); w.rest(400)
        for i in range(2): m.evaluate("document.querySelector('.screen.on [data-key=sl1]').click()"); w.rest(450)
        t('both in play', ok and w.get('running') and not w.get('menuVisible')); e.pause(1500); w.rest(1500)
        a = [e.screens() for i in range(12)]; b = [w.pic() for i in range(12)]; n = len(b[0])
        for i in range(n):
            r = max((far(x[list(x)[i]], y[i]) for x in a for y in b[::3]), key=lambda q: q[1]); t('in play, screen %d: the same but for what moves' % i, r[1] >= 97, [round(v, 2) for v in r]); print('     ', [round(v, 2) for v in r])
        for i in range(n): a[0][list(a[0])[i]].save('/dev/shm/pct_%d_exact.png' % i); b[0][i].save('/dev/shm/pct_%d_window.png' % i)
        # an achievement's card over the game (0.39): its heading whole beside the badge, and the same in both
        head = 'ACHIEVEMENT UNLOCKED: 100 POINTS'; badge = '/dev/shm/pct_badge.png'; Image.new('RGB', (64, 64), (60, 90, 160)).save(badge); c = []
        for a, look in ((e, lambda: list(e.screens().values())[0]), (w, lambda: w.pic()[0])):          # a card is up for 4.5 seconds, a picture can take two
            a.cmd('card', head=head, title='What Is a Man?', desc='Defeat Dracula in the prologue', image=badge); w.rest(500); x = look()
            px = w.W[0][1] / 240; q = np.argwhere(np.abs(np.asarray(x)[:int(34 * px)].astype(int) - (0x7F, 0xD8, 0xFF)).max(2) < 12); c.append(((np.ptp(q[:, 1]) + 1) / px / 8, np.ptp(q[:, 0]) / px) if len(q) else (0, 0))   # in letters, and its height; the rows two lines would take
        t('the heading of an achievement\'s card is whole, in one line', all(len(head) - .5 < l <= len(head) and r < 8 for l, r in c), c); print('     ', [tuple(round(float(v), 2) for v in q) for q in c])
        f = []                                                 # only now: the pictures above hold the window up for as long as they take
        for i in range(5): w.rest(1000); f.append(w.f.evaluate('stats')['fps'])
        t('the window keeps up (the middle one of five seconds)', sorted(f)[2] > 50 or os.environ.get('SLOW'), f); print('     ', f)
    t('nothing went wrong', not w.said and not e.errors and not w.cmd('faults') and not e.cmd('faults') and not w.f.evaluate('stats.errors'), w.said[:3], e.errors[:3], w.cmd('faults')[:3], e.cmd('faults')[:3], w.f.evaluate('stats.errors')[:3])
    for a in (w, e): a.cmd('life', to='pause')
    w.b.close(); w.close(); e.close(); print('%d failed' % bad if bad else 'all right'); return bad


if __name__ == '__main__': sys.exit(1 if main(*sys.argv[1:]) else 0)
