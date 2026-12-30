#!/usr/bin/env python3
"""The pictures that the game has for a 4:3 screen only, and the borders, on a wide screen (0.37), on the PC's core (game art: local only).

  sotn_sides_test.py CARD.srm STATE [OUTDIR] [PART ...]        CARD and STATE: in play, in a room one screen wide (1782.srm 1782_f4760.state)

Two games get the same buttons, one in 4:3 and one at WIDE (294) columns. In each of these scenes, frame by frame:
  - the wide one's picture is as broad as play on the same screen, and none is 4:3, not even the first one or the last;
  - its middle is the 4:3 one's picture to the dot. In the START menu that goes for all but the two ends of a window, which have moved out;
  - the sides go on where the picture ends: no jump, not empty, no letters in them, and nothing beside a picture that is black.
The parts, side by side, half a minute together:
  boot      from power on: the logo's film with a border, the white logo, the title, the main menu, the words on black before the next film
  prologue  the text after it (a new game, then straight to it)
  menu      the START menu: opening, each of its pages, closing
  over      Game Over: the last picture of play falls down column by column, then the desert
  ending    the ending's film, then the epilogue
  rooms     the narrow room, a film: each of the BORDERS (0 black, 1 the bronze line, 2 the game's graphics), every dot where it belongs
  back      a state loaded and REWIND in the START menu and in the title, WIDESCREEN off and on in there
OUTDIR gets a picture of each scene. Env: WIDE, THREAD (disabled, enabled), HIRES=1 (HIGH-RES 3D on: twice the dots where the core draws them)."""
import concurrent.futures as cf, os, struct, subprocess, sys
import numpy as np
W = os.path.expanduser('~/sotn-work'); B = W + '/' + os.environ.get('HOST', 'b/work/host'); WIDE = int(os.environ.get('WIDE', '294')); HIRES = os.environ.get('HIRES') == '1'; THREAD = os.environ.get('THREAD', 'disabled')
STATE, STEP, ENGINE, MENU, VARIANT, CLOCK = 0x8003C734, 0x80073060, 0x8003C9A4, 0x800978F8, 0x800978B4, 0x8003C998
UP, DOWN, LEFT, RIGHT, X, SQ, SELECT, START, CIRCLE, TRI = 0x10, 0x20, 0x40, 0x80, 1, 2, 4, 8, 0x100, 0x200
CARD = PLAY = OUT = None
# a border's picture whose every dot says where it is from: 80 x 240, 15 bits a dot
AT = np.fromfunction(lambda y, x: (x % 31 + 1) | (y % 31 + 1) << 5 | (x // 31 * 9 + y // 31 + 1) << 10, (240, 80), dtype=int).astype('<u2')


def margin(own, rows): return min(((own * rows * WIDE + 128 * 207) // (256 * 207) - own + 1) >> 1, 160)      # as broad as play: 256 columns, 207 rows


class Game:
    """a core in the test player"""
    def __init__(s, tag, wide, kind=2, card=None, state=None, art=True):
        run = '%s/run/sides_%s_%d' % (W, tag, os.getpid()); os.makedirs(run, exist_ok=True); s.run, s.pic = run, '/dev/shm/sides_%s_%d.ppm' % (tag, os.getpid()); s.n = 0
        s.p = subprocess.Popen(['./drive'], cwd=B, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1); s.c('init %s/sys %s' % (W, run))
        for k, v in [('bios', 'auto'), ('frameskip_type', 'disabled'), ('memcard1', 'libretro'), ('memcard2', 'disabled'), ('show_bios_bootlogo', 'disabled'), ('gpu_thread_rendering', THREAD), ('neon_enhancement_enable', 'enabled' if HIRES else 'disabled')]: s.c('var pcsx_rearmed_%s %s' % (k, v))
        if art:
            for k in (1, 2): (AT ^ (k == 1)).astype('<u2').tofile(run + '/art%d' % k); s.c('borderart %d %s/art%d' % (k, run, k))
        s.c('framed 1'); s.c('borders %d' % kind)
        if os.path.exists(run + '/card.srm'): os.remove(run + '/card.srm')
        if card: open(run + '/card.srm', 'wb').write(open(card, 'rb').read())     # a copy: play may save
        s.c('load %s/disc/sotn.cue %s/card.srm 0' % (W, run)); s.c('wide %d 1' % wide)
        if state: assert s.c('loadstate ' + state) == '1', state
    def c(s, q): s.p.stdin.write(q + '\n'); s.p.stdin.flush(); return s.p.stdout.readline().strip()
    def go(s, n=1, btn=0): s.c('btn %x' % btn); s.c('run %d' % n); s.n += n
    def u(s, a): return struct.unpack('<I', bytes.fromhex(s.c('read %x 4' % a)))[0]
    def w(s, a, v): s.c('write %x %s' % (a, struct.pack('<I', v).hex()))
    def shot(s):
        """the picture the app would get, 5, 6 and 5 bits a dot"""
        s.c('shot ' + s.pic); b = open(s.pic, 'rb').read(); i = b.index(b'\n'); w, h = map(int, b[2:i].split()[:2]); return (np.frombuffer(b, np.uint8, w * h * 3, i + 1).reshape(h, w, 3) >> (3, 2, 3)).astype(int)
    def shape(s): return float(s.c('aspect'))
    def end(s):
        s.c('quit'); s.p.wait()
        if os.path.exists(s.pic): os.remove(s.pic)
        for f in os.listdir(s.run): os.path.isfile(s.run + '/' + f) and os.remove(s.run + '/' + f)
        os.rmdir(s.run) if not os.listdir(s.run) else None


class Part:
    def __init__(s, name): s.name, s.bad, s.said, s.games = name, [], [], []
    def game(s, *a, **k): g = Game('%s%d' % (s.name, len(s.games)), *a, **k); s.games.append(g); return g
    def ok(s, good, what):
        if not good and len(s.bad) < 12: s.bad.append(what)
        return good
    def keep(s, name, p):
        if OUT: from PIL import Image; Image.fromarray((p << (3, 2, 3)).astype(np.uint8)).save('%s/%s_%s.png' % (OUT, s.name, name))


def dies(g):
    """on into Game Over by the game's own last step of play; in the prologue that is its end, white, then the text"""
    g.w(MENU, 0); g.w(ENGINE, 10)


def light(p): return p.sum(-1) * 255 // 126                                          # 0 to 252 or so
def look(t, name, f, p, q, rows=None, letters=None, ends=(), flat=False):
    """p: the wide picture, q: the 4:3 one of the same frame. rows: which of its rows the wide one shows; letters: no dot in the sides is as bright as this; ends: columns at the game's own edges that are the sides'"""
    z = 2 if q.shape[0] == 480 else 1; own = q.shape[1] // z; a, b = rows or (0, 240); m = margin(own, b - a)
    if not t.ok(p.shape == ((b - a) * z, (own + 2 * m) * z, 3), '%s %s: %d x %d, not %d x %d' % (name, f, p.shape[1], p.shape[0], (own + 2 * m) * z, (b - a) * z)): return
    q = q[a * z:b * z]; mid = p[:, m * z:(m + own) * z]; d = (mid != q).any(-1); d[:, [e % (own * z) for e in ends for e in range(e * z, (e + 1) * z)]] = False
    t.ok(not d.any(), '%s %s: %d dots of the game\'s own picture differ, columns %s' % (name, f, d.sum(), np.nonzero(d.any(0))[0][:8]))
    L = light(p); k = 8 * z; M = m * z; e = (own + m) * z
    for side, x, out, in_ in (('left', M, slice(M - k, M), slice(M, M + k)), ('right', e, slice(e, e + k), slice(e - k, e))):
        jump = np.abs(L[:, x] - L[:, x - 1]).mean(); near = np.abs(np.diff(L[:, x - k:x + k], axis=1)).mean()
        t.ok(jump <= 2 * near + 4, '%s %s: a jump of %.1f at the %s edge, %.1f beside it' % (name, f, jump, side, near))
        o, i = L[:, out].mean(), L[:, in_].mean(); t.ok(flat or o >= .6 * i - 3, '%s %s: %s side %.1f bright, the picture beside it %.1f' % (name, f, side, o, i))
    if letters: t.ok(max(L[:, :M].max(), L[:, e:].max()) < letters, '%s %s: a dot of %d in the sides' % (name, f, max(L[:, :M].max(), L[:, e:].max())))


# ---------------------------------------------------------------- the parts
def boot(t):
    a, b = t.game(0), t.game(WIDE); seen = {}; full = None; m = margin(320, 240); last = 0
    def step(n, btn=0): [g.go(n, btn) for g in (a, b)]
    def there():
        p, q = b.shot(), a.shot(); st = a.u(STATE); t.ok(st == b.u(STATE), 'the two games are not at the same place: %d and %d' % (st, b.u(STATE))); return st, p, q
    while a.n < 1500:
        step(20 if a.n < 460 else 10); st, p, q = there(); z = 2 if q.shape[0] == 480 else 1
        if st == 0 and q.any():
            if not t.ok(p.shape[1] in (320 * z, (320 + 2 * m) * z), 'film %d: %d wide' % (a.n, p.shape[1])): continue
            if p.shape[1] == 320 * z: seen['bare'] = a.n; continue
            t.ok((p[:, m * z:(m + 320) * z] == q).all(), 'film %d: its own picture differs' % a.n); s = light(p[:, :m * z]).mean(); white = light(q)[:, [0, -1]].min() > 200
            if white: seen['white'] = max(seen.get('white', 0), s)
            elif 'white' not in seen: t.ok(s >= last - 1, 'film %d: the border goes from %.0f to %.0f' % (a.n, last, s)); last = s; full = p
        elif st == 1 and q.shape[1] == 512 * z and q.any():
            seen['title'] = seen.get('title', 0) + 1; look(t, 'title', a.n, p, q, letters=150)
            if seen['title'] == 20: t.keep('title', p); play = t.ok(abs(b.shape() - WIDE * 1.25 / 207) < .02, 'the title\'s shape is %.3f' % b.shape())
    t.keep('film', full); t.ok(seen.get('white', 0) > 230, 'beside the white logo: %s' % seen.get('white')); t.ok(seen.get('title', 0) > 25, 'the title was seen %s times' % seen.get('title')); t.ok(seen.get('bare', 0) < 560, 'a film with nothing beside it at %s' % seen.get('bare'))
    for btn, n in ((START, 90), (START, 120), (X, 90), (X, 90), (DOWN, 30), (DOWN, 30), (X, 90), (X, 40), (X, 40), (START, 60)):
        step(4, btn)
        for k in range(n // 10):
            step(10); st, p, q = there()
            if st == 8 and q.any(): seen['menu'] = seen.get('menu', 0) + 1; look(t, 'main menu', a.n, p, q, letters=150)
            if st == 8 and seen.get('menu') == 30: t.keep('menu', p)
            if st == 1 and q.any(): look(t, 'title', a.n, p, q, letters=150)
    t.ok(seen.get('menu', 0) > 30, 'the main menu was seen %s times' % seen.get('menu')); words = 0
    for k in range(120):
        step(10, X if k % 20 == 19 else 0); st, p, q = there()
        if st == 5 and q.any() and light(q)[:, 8:-8].mean() < 12 and light(q)[:60].max() == 0: words += p.shape == q.shape and (p == q).all()
        if st in (2, 5) and words and k > 60: break
    t.ok(words > 3, 'the words on black before the film: seen %d times without a border' % words); t.said.append('title %d, main menu %d, words on black %d pictures' % (seen.get('title', 0), seen.get('menu', 0), words))


def opening(g):
    """a new game, to the first room of the prologue"""
    g.go(1500)
    for btn, n in ((START, 90), (START, 120), (X, 90), (X, 90), (DOWN, 30), (DOWN, 30), (X, 90), (X, 40), (X, 40), (START, 60)) + ((X, 120), (START, 120), (X, 200)) * 4:
        g.go(4, btn); g.go(n)
        if g.u(STATE) == 2 and g.u(STEP) == 3: return
    raise AssertionError('the prologue never came: %d' % g.u(STATE))


def prologue(t):
    a, b = t.game(0), t.game(WIDE); n = held = 0; was = None
    with cf.ThreadPoolExecutor(2) as x: list(x.map(opening, (a, b)))
    for g in (a, b): g.go(60); dies(g); g.go(2)
    for k in range(560):
        for g in (a, b): g.go(2 if k < 200 else 15)                                 # it comes out of the white first
        p, q = b.shot(), a.shot()
        if a.u(STATE) not in (3, 7): break
        own = q.shape[1] // max(q.shape[0] // 240, 1)
        if own == 512 and not n and was is not None and p.shape == was.shape and (p == was).all(): held += 1; continue        # the last picture of play, until the first one of this has its sides
        was = p
        if own == 512 and light(q).mean() > 2: n += 1; look(t, 'text', a.n, p, q, ends=(0, -1), flat=True); n in (15, 80, 200) and t.keep('text%d' % n, p)
        elif own == 256: t.ok(p.shape[1] in (WIDE, WIDE * 2) or not q.any() or light(q).mean() <= 2, 'text %d: 4:3, and there is a picture' % a.n)
    t.ok(n > 200, 'the prologue\'s text was seen %d times' % n); t.ok(held <= 5, 'the last picture of play stayed for %d frames' % (2 * held)); t.said.append('%d pictures, %d held' % (n, held))


def menu(t):
    a, b = t.game(0, card=CARD, state=PLAY), t.game(WIDE, card=CARD, state=PLAY); [g.go(30) for g in (a, b)]; n = held = still = 0; shape = b.shape(); was = None
    def presses():
        """each of the five pages, what a press opens or moves in there, and back; then out"""
        yield START, 60
        for page in range(5):
            yield X, 50
            for btn in (X, TRI) if page % 2 else (X, DOWN, X): yield btn, 40
            while a.u(MENU) != 16: yield TRI, 40
            yield DOWN, 12
        yield START, 60
    for i, (btn, f) in enumerate(presses()):
        if not t.ok(i < 60, 'no way out of the menu: %d' % a.u(MENU)): break
        for k in range(f):
            for g in (a, b): g.go(1, btn if k < 3 else 0)
            for g, h in ((a, b), (b, a)):                                          # a page full of words takes the game some frames, and that can be one more in one of the two: it catches up, or the pointer blinks a frame apart
                if g.u(CLOCK) < h.u(CLOCK): g.go(1, btn if k < 3 else 0)
            p, q = b.shot(), a.shot()
            if q.shape[1] % 364:                                                   # play, before and after
                t.ok(p.shape[1] == WIDE or not q.any(), 'play %d.%d: %d wide' % (i, k, p.shape[1])); continue
            if p.shape[1] == WIDE and p.any(): held += 1; continue               # the last picture of play, until the menu's first one has its sides
            if not q.any(): t.ok(not p.any(), 'menu %d.%d: the picture is black, its sides are not' % (i, k)); continue
            n += 1; m = margin(364, 207); z = q.shape[0] // 240; want = (207 * z, (364 + 2 * m) * z, 3)
            if not t.ok(p.shape == want, 'menu %d.%d: %d x %d' % (i, k, p.shape[1], p.shape[0])): continue
            d = (p[:, m * z:(m + 364) * z] != q[20 * z:227 * z]).any(-1); c = d.sum(0); gone = [int(x) // z for x in np.nonzero(c)[0]]; over = [x for x in gone if 6 <= x < 354]
            still = still + 1 if was is not None and (was == q)[:, :60].all() else 0; was = q; t.ok(still < 4 or not over, 'menu %d.%d: dots of the game\'s own picture differ in columns %s' % (i, k, sorted(set(gone))[:12]))          # while a window moves, its ends are further out than its own
            if k == f - 1:
                e = 4 * z; col = p[30 * z:170 * z, e]; t.ok(all((light(x) > 245).mean() > .95 for x in (col, p[30 * z:170 * z, -e - z])), 'menu %d: no white line 4 columns from the edge' % i)
                t.ok(not p[:, :e].any() and not p[:, -e:].any(), 'menu %d: something outside the line' % i); L = light(p); r = slice(24 * z, 90 * z); jump = np.abs(L[r, m * z] - L[r, m * z - 1]).mean(); t.ok(jump < 6, 'menu %d: the field jumps by %.1f at the old edge' % (i, jump)); t.keep('page%02d' % i, p)
                top = next(y for y in range(12 * z) if L[y, m * z + 40 * z] > 245); thick = [int((L[top:top + 4, x * z] > 245).sum()) for x in (8, m + 40, p.shape[1] // z - 9)]; t.ok(len(set(thick)) == 1, 'menu %d: the upper line is %s dots thick, left, middle and right' % (i, thick))
                t.ok(abs(b.shape() - shape) < .02, 'menu %d: shape %.3f, play %.3f' % (i, b.shape(), shape))
    t.ok(n > 700, 'the menu was seen in %d frames' % n); t.ok(held <= 20, 'the last picture of play stayed for %d frames' % held); t.ok(a.u(ENGINE) == b.u(ENGINE) == 1, 'not back in play'); t.said.append('%d frames, %d held' % (n, held))


def over(t):
    a, b = t.game(0, card=CARD, state=PLAY), t.game(WIDE, card=CARD, state=PLAY); [g.go(30) for g in (a, b)]; last = b.shot(); n = 0
    for g in (a, b): dies(g); g.go(1)
    for k in range(460):
        for g in (a, b): g.go(1)
        if a.u(STATE) != 3: break
        p, q = b.shot(), a.shot()
        if k < 10 and p.shape == last.shape and (p == last).all(): continue                # the last picture of play, until the first one of this has its sides
        if not q.any(): t.ok(not p.any(), 'frame %d: the picture is black, its sides are not' % k); continue
        m = margin(256, 207); z = q.shape[0] // 240
        if not t.ok(p.shape == (207 * z, WIDE * z, 3) or k < 10 and p.shape == last.shape, 'frame %d: %d x %d' % (k, p.shape[1], p.shape[0])): continue
        n += 1; L = light(p); z = p.shape[0] // 207; left, right, mid = L[:, :m * z].mean(), L[:, -m * z:].mean(), L[:, m * z:-m * z].mean(); t.ok(mid < 8 or max(left, right) > .3 * mid, 'frame %d: sides %.0f and %.0f, middle %.0f' % (k, left, right, mid))
        n in (2, 60, 150, 250) and t.keep('%d' % n, p)
        if n == 1 and z == 1: same = (p == last).all(-1).mean(); t.ok(same > .9, 'the first picture of it is %.0f%% the last one of play' % (same * 100))
    t.ok(n > 200, 'Game Over was seen in %d frames' % n); t.said.append('%d frames' % n)


def ending(t):
    a, b = t.game(0, card=CARD, state=PLAY), t.game(WIDE, card=CARD, state=PLAY); n = f = 0; m = margin(320, 240)
    for g in (a, b): g.go(10); g.w(VARIANT, 5); g.w(STEP, 0); g.w(STATE, 9)
    for k in range(700):
        for g in (a, b): g.go(20)
        p, q = b.shot(), a.shot(); e = a.u(ENGINE); z = q.shape[0] // 240
        if a.u(STATE) != 9 or e in (7, 8) and n: break
        if light(q).mean() < 3: continue
        if q.shape[1] == 320 * z: f += p.shape[1] == (320 + 2 * m) * z and (p[:, m * z:(m + 320) * z] == q).all(); continue
        if q.shape[1] == 256 * z and e == 3: n += 1; look(t, 'epilogue', a.n, p, q, rows=(20, 224), ends=(-1,)); n in (20, 90) and t.keep('%d' % n, p)
    t.ok(n > 100, 'the epilogue was seen %d times' % n); t.ok(f > 60, 'the film was seen %d times with its border' % f); t.said.append('film %d, epilogue %d pictures' % (f, n))


def rooms(t):
    g = t.game(WIDE, card=CARD, state=PLAY); m = (WIDE - 256) // 2; g.go(60); pic = {}
    want = np.stack([AT & 31, (AT >> 5 & 31) * 2, AT >> 10 & 31], -1).astype(int)
    for kind in (0, 1, 2): g.c('borders %d' % kind); g.go(3); pic[kind] = g.shot(); t.keep('kind%d' % kind, pic[kind])
    t.ok(pic[2].shape == (207, WIDE, 3), 'the room is %d x %d' % (pic[2].shape[1], pic[2].shape[0]))
    five = lambda p: p // (1, 2, 1) * (1, 2, 1); r = slice(60, 200)                # below the life bar, above any words
    left, right = five(pic[2][r, :m][:, ::-1]), five(pic[2][r, -m:])
    for side, p in (('left', left), ('right', right)): d = (p != want[20:227][r, :m]).any(-1); t.ok(not d.any(), 'the border out of the game\'s graphics, %s: %d dots differ' % (side, d.sum()))
    t.ok(not pic[0][r, :m].any() and not pic[0][r, -m:].any(), 'BLACK is not black'); s = light(pic[1]); t.ok(2 < s[r, :m].mean() < 60 and not s[60:190, 0].any(), 'the bronze line: %.1f bright' % s[r, :m].mean())
    for i, j in ((0, 1), (1, 2)): d = (pic[i][r, m:-m] != pic[j][r, m:-m]).any(-1).mean(); t.ok(d < .1, 'the room changes with its border: %.0f%%' % (d * 100))
    g.c('borderart 2'); g.go(3); p = g.shot(); d = (p[r, :m] != pic[1][r, :m]).any(-1).mean(); t.ok(d < .02, 'without its art the border is not the bronze line: %.0f%% differ' % (d * 100))
    f = {k: t.game(WIDE, kind=k, art=k != 3) for k in (0, 1, 2, 3)}; w = margin(320, 240)                                  # films: 3 stands for no art at all
    for k, h in f.items(): k == 3 and h.c('borders 2'); h.go(700)
    pic = {k: h.shot() for k, h in f.items()}; z = pic[0].shape[0] // 240; t.ok(pic[0].shape[1] == pic[3].shape[1] == 320 * z, 'a film with BLACK or no art is %d and %d wide' % (pic[0].shape[1], pic[3].shape[1]))
    for k in (1, 2):
        p = pic[k][::z, ::z]; x = np.arange(w); art = (AT ^ (k == 1)) if k == 1 else AT; c = np.stack([art & 31, art >> 5 & 31, art >> 10 & 31], -1).astype(float)
        if not t.ok(p.shape[1] == 320 + 2 * w, 'a film with border %d is %d wide' % (k, p.shape[1])): continue
        lo = x * 4 // 5; exact = [(i, j) for i, j in zip(x, lo) if i * 4 % 5 < 2]; q = p[:, w + 320:] / (1, 2, 1); d = max(np.abs(q[:, i] - c[:, j]).max() for i, j in exact); t.ok(d <= 1, 'the border %d of a film is off by %.1f' % (k, d)); t.ok((p[:, :w][:, ::-1] == p[:, w + 320:]).all(), 'the film\'s two borders are not alike')


def back(t):
    g = t.game(WIDE, card=CARD, state=PLAY); m = margin(364, 207); z = 2 if HIRES else 1; wide = {WIDE, 364 + 2 * m, (364 + 2 * m) * 2}; g.c('rewind 1 2 64'); g.go(60); first = g.shot(); g.go(4, START); g.go(60); there = g.shot(); f = g.run + '/state'; g.c('save ' + f)
    t.ok(there.shape[1] in wide - {WIDE}, 'the menu is %d wide' % there.shape[1])
    def see(what, n, btn=0):
        for k in range(n):
            g.go(1, btn); p = g.shot(); w = p.shape[1]
            if not t.ok(w in wide or not p.any(), '%s, frame %d: %d wide' % (what, k, w)): return
    g.c('rwhold 1'); see('REWIND out of the menu', 60); p = g.shot(); t.ok(p.shape[1] == WIDE and p.any(), 'REWIND does not lead back into play: %d wide' % p.shape[1]); g.c('rwhold 0'); see('play again', 20)
    g.go(4, START); see('the menu again', 60); g.c('rwhold 1'); see('REWIND in the menu', 10); g.c('rwhold 0'); see('on in the menu', 20); g.go(4, START); see('closing', 80); t.ok(g.shot().shape[1] == WIDE, 'not in play')
    g.c('loadstate ' + f); see('a state of the menu, loaded in play', 12); d = (g.shot() != there).any(-1).mean() if g.shot().shape == there.shape else 1; t.ok(d < .03, 'the loaded menu differs in %.1f%%' % (d * 100)); t.keep('loaded', g.shot())
    g.c('wide 0 1'); g.go(3); t.ok(g.shot().shape[1] in (364, 728), 'WIDESCREEN off in the menu: %d wide' % g.shot().shape[1]); g.c('wide %d 1' % WIDE); g.go(3); t.ok(g.shot().shape == there.shape, 'WIDESCREEN on again: %d wide' % g.shot().shape[1])
    h = t.game(WIDE); h.go(1400); q = h.shot(); f = h.run + '/title'; h.c('save ' + f); w = q.shape[1]; h.go(4, START); h.go(300); h.c('loadstate ' + f)
    for k in range(6): h.go(1); p = h.shot(); t.ok(p.shape[1] == w, 'the title, loaded: %d wide in frame %d' % (p.shape[1], k))
    h.c('wide 256 0'); h.go(3); t.ok(h.shot().shape[1] in (512, 1024), 'the effects alone, in 4:3: %d wide' % h.shot().shape[1])
    h.c('loadstate ' + PLAY); h.go(1); g.c('loadstate ' + PLAY)


def one(job):
    global CARD, PLAY, OUT
    name, CARD, PLAY, OUT = job; t = Part(name)
    try: globals()[name](t)
    except Exception as e: import traceback; t.bad.append(traceback.format_exc()[-900:])
    for g in t.games:
        try: g.end()
        except Exception as e: t.bad.append('the player ended: %r' % e)
    t.games = []; return t


if __name__ == '__main__':
    a = sys.argv[1:]; CARD, PLAY = a[0] if '/' in a[0] else '%s/saves/%s' % (W, a[0]), a[1] if '/' in a[1] else '%s/states/%s' % (W, a[1]); ALL = 'boot prologue menu over ending rooms back'.split(); rest = a[2:]
    if rest and rest[0] not in ALL: OUT = rest.pop(0); os.makedirs(OUT, exist_ok=True)
    with cf.ProcessPoolExecutor(7) as x: R = list(x.map(one, [(n, CARD, PLAY, OUT) for n in rest or ALL]))
    for t in R: print('%-9s %s%s' % (t.name, 'ok' if not t.bad else 'FAILED', '  ' + '; '.join(t.said) if t.said else '')); [print('    ' + b) for b in t.bad]
    print('WRONG' if any(t.bad for t in R) else 'all right'); sys.exit(any(t.bad for t in R))
