"""The picture while the next area or a boss's arena loads (0.24). CORE is a folder with the core to compare with (0.23's: a copy of
~/sotn-work/b/work/host from before the change; never 0.24's or later, which keep the picture themselves: then every way is "no picture kept"); ways.json (every way out of an area, `ep_rooms.py ways`) and the stages' states come from the examination.
  ep_load.py CORE [setting ...]        every way out, walked on CORE and on today's core side by side in each setting. It asks for:
    - the wide picture stands whole from the last of play to the first black of the new area: one picture all the time, one that was on the screen just before, with the status bar there on every frame of it;
    - not a pixel different from CORE anywhere else, and in 4:3 (which must stay CORE's to the bit) nowhere at all;
    - the console itself, memory, video memory and all, the same to the byte in the middle of the load and after it.
                                       Not for framed rooms (all but open and the two in 4:3) since 0.26: he stands elsewhere there than on 0.23's core. For those, ep_load.py alone.
  ep_load.py alone [setting ...]       every way out on today's core by itself (HOST=name: another): the last live picture or two, then one and the same to the black, wide, that was on the screen just
    before, with the status bar and the sides in it. The setting gallery is only for this: 0.37's borders out of a picture (here a made-up one), which has to stay where it is, dot by dot.
  ep_load.py CORE mid [setting ...]    the load interrupted: REWIND back over it and out again, a state saved in it and loaded (here, and in a game just started), the settings changed in it.
  ep_load.py CORE rooms [boss|card|down|up ...]   a load begun in every room, in every boss's arena with the boss there, and by the special ways (the Library Card, down and up between the castles: the
    game shows plain white then), the four wide settings in turn; or only in those named.
JOBS=n processes, PART=i/n only the ith of n shares (to run side by side, or 1/30 for a quick try), THREAD=enabled the renderer in a thread of its own (on both cores: it shifts the game's own timing a little, in 0.23 too).
In the work folder: load_<setting>.json, what each way came to, and load_<setting>.png: before | CORE's loading picture | today's, for looking (game art: local only)."""
import multiprocessing as mp, time
from ep_lib import *
from PIL import Image, ImageDraw
SET = {                                                                                             # framed, borders, effects, width
    'gilded': (1, 1, 0, 294), 'black': (1, 0, 0, 342), 'open': (0, 1, 0, 294), 'effects': (1, 1, 1, 294), 'plain43': (1, 1, 0, 0), 'effects43': (1, 1, 1, 256)}
GALLERY = (1, 2, 0, 294)                                                                            # not in SET: the older cores don't have it
FULL = 'write 80097BA0 0F270000'; STEP = 0x80073060
ART = np.random.default_rng(37).integers(0, 2, (240, 80, 3), np.uint16)                             # a border for GALLERY: 80 columns, the first one nearest to the game's picture, each colour all or nothing
def art(a): return a.shape[:2] == (207, 294) and ((a[:, -19:] > 128) == ART[20:227, :19]).all(2).mean() > .9        # is it there, at the right (at the left the status bar lies over it)?
def give(d):
    p = '/dev/shm/ld_%d.art' % os.getpid(); (ART @ np.array([31, 31 << 5, 31 << 10], np.uint16)).astype('<u2').tofile(p); d.c('borderart 2 ' + p); os.remove(p)
def pic(d, i):
    p = '/dev/shm/ld_%d_%d.ppm' % (os.getpid(), i); d.c('shot ' + p); b = open(p, 'rb').read(); os.remove(p); a, w, h = b.split(b'\n', 1)[0].split()[:3]; w, h = int(w), int(h); return np.frombuffer(b, np.uint8, w * h * 3, len(b) - w * h * 3).reshape(h, w, 3)
def lab(d, i):
    """the labels GameFx would get with this frame, as a set of kinds; None: no frame of play"""
    p = '/dev/shm/ld_%d_%d.fx' % (os.getpid(), i)
    if not int(d.c('fxshot ' + p)): return None
    k = set(np.unique(kinds(load(p)[2])).tolist()); os.remove(p); return k
def state(d, i): p = '/dev/shm/ld_%d_%d.st' % (os.getpid(), i); d.c('statebytes ' + p); b = open(p, 'rb').read(); os.remove(p); return b
def start(cores):
    global DR; DR = []
    for i, b in enumerate(cores): sotn_warp.B = b; DR.append(Drive('load%d_%d' % (os.getpid(), i), os.environ.get('THREAD', 'disabled')))
def hud(a): return (a[2:28, 2:100].max(2) > 60).mean()                                            # how much of the status bar's corner is lit
def one(j):
    for near in (0, 24, 48):                                                                       # the ways were walked in 4:3; where he doesn't get out in this setting, from nearer the exit
        R, P = walk(j, near)
        if not R.get('stuck'): break
    return R, P
def walk(j, near):
    s, n, w, st = j; k, x, y, b, boss, t, to = w; fr, bo, fx, wide = SET[st]; who = '%s to %s' % (name(s, k), name(to)); R = dict(way=who, stage=s, n=n, set=st, bad=[], near=near)
    for d in DR:
        for c in ('btn 0', 'rwhold 0', 'framed %d' % fr, 'borders %d' % bo, 'fx %d' % fx, 'wide %d %d' % (wide, wide > 256), 'loadstate %sstage/%02x.state' % (D, s), 'run 4'): d.c(c)
        if not send(d, s, k, x + (near if b == 0x80 else -near), y, False, bool(boss)): R['bad'].append('not reached'); return R, None
        d.c('run 20')
    seen = []; out = held = bar = 0; one_ = None; shown = []; after = 0; mid = False; first = None
    for i in range(t + 1500):
        for d in DR:
            d.c('btn %x' % (b if not after else 0))
            if i % 6 == 0: d.c(FULL)
            d.c('run 1')
        g = [d.u32(STEP) for d in DR]
        if g[0] != g[1]: R['bad'].append('frame %d: the games run apart, steps %s' % (i, g)); break
        if g[0] == 3 and not out and i > t + 150: R['bad'].append('he never got out'); R['stuck'] = True; return R, None
        if g[0] == 3 and not out and i < t - 60: continue                                           # the walk there: ep_same.py compares play
        a, z = pic(DR[0], 0), pic(DR[1], 1); same = a.shape == z.shape and np.array_equal(a, z)
        if g[0] != 3: out = 1
        if not out: seen.append(z.copy()); bar = hud(z); continue
        black = z.max() < 8
        if g[0] != 3 or not black and held and not after:
            if not same and wide <= 256: R['bad'].append('frame %d, step %d: not the same in 4:3' % (i, g[0]))
            if not same:
                held += 1; first = first or (i, a.copy(), z.copy())
                if one_ is None:
                    one_ = z.copy(); back = [len(seen) - q for q, v in enumerate(seen) if np.array_equal(v, z)]; R['back'] = min(back) if back else None
                    if not back: R['bad'].append('frame %d: the picture kept was not on the screen before' % i)
                elif not np.array_equal(one_, z): R['bad'].append('frame %d, step %d: the picture kept changes' % (i, g[0]))
                if fx: L = lab(DR[1], 1); R['bad'] += [] if L == {6} else ['frame %d: labels %s, not all flat' % (i, L)]
            else: shown.append(i); seen.append(z.copy())
            if wide > 256 and not after and not black and hud(z) < .8 * bar: R['bad'].append('frame %d, step %d: the status bar is not all there (%.2f of %.2f)' % (i, g[0], hud(z), bar))
            if held == 40 and not mid:
                mid = True; p, q = state(DR[0], 0), state(DR[1], 1)
                if p != q: R['bad'].append('in the load: the console differs in %d bytes' % (sum(u != v for u, v in zip(p, q)) + abs(len(p) - len(q))))
        else:
            if not after: after = i
            if not same: R['bad'].append('frame %d, step %d: another picture after the load' % (i, g[0]))
            if i > after + 90: break
    p, q = state(DR[0], 0), state(DR[1], 1)
    if p != q: R['bad'].append('after the load: the console differs')
    if not after: R['bad'].append('no new area')
    if wide > 256 and not held: R['bad'].append('never kept a picture')
    R.update(held=held, to=DR[1].u32(0x800974A0), whole=len(shown)); P = None
    if first and wide > 256: P = [seen[-1], first[1], first[2]]
    elif after: P = [seen[-1]] if seen else None
    return R, P
def alone(j):
    s, n, w, st = j; k, x, y, b, boss, t, to = w; fr, bo, fx, wide = SET.get(st, GALLERY); d = DR[0]; who = '%s to %s' % (name(s, k), name(to)); bad = []; m = (wide - 256) // 2; side = lambda a: float(np.concatenate((a[:, :m], a[:, -m:]), 1).mean())
    if bo == 2: give(d)
    for near in (0, 24, 48):
        for c in ('btn 0', 'rwhold 0', 'framed %d' % fr, 'borders %d' % bo, 'fx %d' % fx, 'wide %d 1' % wide, 'loadstate %sstage/%02x.state' % (D, s), 'run 4'): d.c(c)
        if not send(d, s, k, x + (near if b == 0x80 else -near), y, False, bool(boss)): return st, who, ['not reached'], 0, False
        d.c('run 20'); play = []; L = []
        for i in range(t + 1500):
            d.c('btn %x' % (0 if L else b)); i % 6 or d.c(FULL); d.c('run 1'); g = d.u32(STEP)
            if g == 3:
                if L or i > t + 150: break
                if i >= t - 60: play = play[-13:] + [pic(d, 0).copy()]
                continue
            z = pic(d, 0).copy()
            if z.max() < 8: break
            L.append(z)
        if L: break
    else: return st, who, ['he never got out'], 0, False
    k = len(L) - 1
    while k and np.array_equal(L[k - 1], L[-1]): k -= 1
    P = L[k]; back = next((q for q, z in enumerate(reversed(play + L[:k]), 1) if np.array_equal(z, P)), 0)
    if len(L) - k < 50: bad.append('it stands for only %d of %d frames' % (len(L) - k, len(L)))
    if k > 8: bad.append('it begins only at frame %d of the load' % k)                              # in four of the warp rooms the game itself goes on for 6
    if not 0 < back < 7: bad.append('it was %s' % ('on the screen %d frames before' % back if back else 'never on the screen'))
    if P.shape[1] != wide: bad.append('it is %d wide' % P.shape[1])
    if hud(P) < .8 * hud(play[-1]): bad.append('the status bar is not all there')
    if side(play[-1]) > 2 and side(P) < .6 * side(play[-1]): bad.append('its sides are darker: %.1f, before %.1f' % (side(P), side(play[-1])))
    if art(play[-1]) != art(P): bad.append('the border was %sthere before' % ('' if art(play[-1]) else 'not '))
    return st, who, bad, len(L) - k, art(P)
def judge(bad, O, F, what, forward=1):
    """CORE's frames O and today's F of the same input: the same, but for the load, which shows one picture that was on the screen just before it"""
    if [g for g, a in O] != [g for g, a in F]: bad.append(what + ': the games run apart'); return
    q = [i for i, (u, v) in enumerate(zip(O, F)) if not np.array_equal(u[1], v[1])]
    if not q:                                                                                      # nothing to keep: a black room, or the plain white of the special ways, edge to edge
        if not all(int(a.max()) - int(a.min()) < 8 for g, a in F if 7 <= g <= 10): bad.append(what + ': no picture kept')
        return
    P = F[q[-1]][1]
    if any(not np.array_equal(F[i][1], P) for i in q): bad.append(what + ': more than one picture in the load')
    if any(F[i][0] == 3 and not any(5 <= F[z][0] <= 10 for z in range(max(0, i - 3), min(len(F), i + 4))) for i in q): bad.append(what + ': another picture outside the load')
    if forward and not any(np.array_equal(a, P) for g, a in O[max(0, q[0] - 12):q[0]]): bad.append(what + ': the kept picture was not on the screen before')
    if forward and q != list(range(q[0], q[-1] + 1)): bad.append(what + ': the kept picture comes and goes')
    return P
def mid(j):
    """what can happen in the middle of a load: REWIND back over it and out again, a state saved there and loaded (here, and in a game just started), the settings changed"""
    s, n, w, st = j; k, x, y, b, boss, t, to = w; fr, bo, fx, wide = SET[st]; old, d = DR; bad = []; R = dict(way='%s to %s' % (name(s, k), name(to)), stage=s, n=n, set=st, bad=bad); black = lambda a: a.max() < 8; eq = np.array_equal
    def ready(d, near, rw=0):
        for c in ('btn 0', 'rwhold 0', 'rewind 0 2 64', 'framed %d' % fr, 'borders %d' % bo, 'fx %d' % fx, 'wide %d %d' % (wide, wide > 256), 'loadstate %sstage/%02x.state' % (D, s), 'run 4'): d.c(c)
        r = send(d, s, k, x + (near if b == 0x80 else -near), y, False, bool(boss)); d.c('run 20'); d.c('rewind %d 2 64' % rw); return r
    def step(d, btn, i=0): d.c('btn %x' % btn); i % 6 or d.c(FULL); d.c('run 1'); return d.u32(STEP), pic(d, 1).copy()
    def out(d, on=0):
        """walks out: every frame until the new area is black (and on more frames of it)"""
        F = []; i = 0
        while True:
            g, a = step(d, b, i); i += 1; F.append((g, a))
            if g == 3 and i > t + 150: return None
            if g != 3: break
        while not black(a) and i < 2000: g, a = step(d, 0, i); i += 1; F.append((g, a))
        for _ in range(on): step(d, 0)
        return F
    def back(d):
        d.c('btn 0'); d.c('rwhold 1'); F = []
        for i in range(2000):
            d.c('run 1'); F.append((d.u32(STEP), pic(d, 1).copy()))
            if len(F) > 40 and all(q[0] == 3 for q in F[-14:]) and any(q[0] != 3 for q in F): break
        d.c('rwhold 0'); return F
    for near in (0, 24, 48):
        if ready(d, near, 1) and ready(old, near, 1):
            o = [out(q, 90) for q in (old, d)]
            if all(o): break
    else: bad.append('not reached'); return R, None
    P = judge(bad, *o, 'the way out'); B = [back(q) for q in (old, d)]; Q = judge(bad, *B, 'REWIND', 0)      # back over it, and out again
    if P is not None and Q is not None and not eq(P, Q): bad.append('REWIND: not the picture of the way out')
    if sum(5 <= g <= 10 for g, a in B[1]) < 20: bad.append('REWIND: only %d frames of the load' % sum(5 <= g <= 10 for g, a in B[1]))
    o = [out(q) for q in (old, d)]
    if all(o): judge(bad, *o, 'out again after REWIND')
    else: bad.append('after REWIND he never got out')
    f = '/dev/shm/ldm_%d.state' % os.getpid(); ready(d, near)                                       # a state in the middle of it
    def to_load(ds):
        for i in range(t + 400):
            g = [step(q, b, i)[0] for q in ds][0]
            if 6 <= g <= 10: break
        for q in ds: q.c('btn 0'); q.c('run 30')
    to_load([d]); g, P = d.u32(STEP), pic(d, 1).copy(); d.c('save ' + f); d.c('run 25'); d.c('loadstate ' + f); S = [step(d, 0) for _ in range(12)]
    if not 6 <= g <= 10: bad.append('the state is from step %d' % g)
    # after a state is loaded the wide picture is off for two frames and drawn anew: six frames at most
    if not all(eq(a, P) for g, a in S[6:]): bad.append('a state loaded in the load: the kept picture is not back (%s)' % ''.join('PX'[not eq(a, P)] for g, a in S))
    for q in (old, d):                                                                              # settings, side by side with CORE from the same state: another width has no kept picture, so it is CORE's
        for c in ('rewind 0 2 64', 'framed %d' % fr, 'borders %d' % bo, 'fx %d' % fx, 'wide %d %d' % (wide, wide > 256), 'loadstate ' + f, 'run 6'): q.c(c)
    def both(c, n=4): [(q.c(c), q.c('run %d' % n)) for q in (old, d)]; return pic(old, 0).copy(), pic(d, 1).copy()
    u, v = both('wide 0 0')
    if not eq(u, v): bad.append('4:3 set in the load: not CORE\'s')
    other = 342 if wide != 342 else 294; u, v = both('wide %d 1' % other)
    if not eq(u, v) or v.shape[1] != other: bad.append('width %d set in the load: not CORE\'s' % other)
    both('wide 0 0'); u, v = both('wide %d 1' % wide, 8)                                           # a new width is taken up once the wide picture has been off
    if not eq(v, P): bad.append('width %d set again: the kept picture is not back' % wide)
    for c in ('fx %d' % (not fx), 'framed %d' % (not fr), 'borders %d' % (not bo), 'fx %d' % fx):
        u, v = both(c)
        if not eq(v, P): bad.append('%s in the load: another picture' % c)
    for c in ('framed %d' % fr, 'borders %d' % bo): both(c)
    for i in range(400):
        u, v = both('btn 0', 1)
        if old.u32(STEP) == 3 and i > 60 or black(v): break
    for i in range(60):
        u, v = both('btn 0', 1)
        if not eq(u, v): bad.append('frame %d of the new area after all that: not CORE\'s' % i); break
    q = Drive('loadn%d' % os.getpid())                                                              # a game just started has nothing kept: CORE's picture
    for z in (q, old):
        for c in ('framed %d' % fr, 'borders %d' % bo, 'fx %d' % fx, 'wide %d %d' % (wide, wide > 256), 'loadstate ' + f): z.c(c)
    for i in range(40):
        u, v = step(old, 0)[1], step(q, 0)[1]
        if not eq(u, v): bad.append('the state in a game just started, frame %d: not CORE\'s' % i); break
    q.c('quit'); q.p.wait(); os.remove(f)
    return R, None
HOW = {'card': (6, 'by the Library Card'), 'down': (4, 'to the inverted castle'), 'up': (5, 'back to the castle')}
def begun(j):
    """a load begun where he stands: into the same room again, or by one of the game's special ways (D_80097C98, set as its own effect sets it when the screen is white)"""
    s, r, x, y, st, how = j; fr, bo, fx, wide = SET[st]; bad = []; R = dict(way=name(s, r) + (' ' + HOW[how][1] if how in HOW else ''), set=st, bad=bad); boss = how == 'boss'; F = [[], []]
    for d in DR:
        for c in ('btn 0', 'rwhold 0', 'rewind 0 2 64', 'framed %d' % fr, 'borders %d' % bo, 'fx %d' % fx, 'wide %d %d' % (wide, wide > 256), 'loadstate ' + (W + '/states/1782_f4760.state' if boss else '%sstage/%02x.state' % (D, s)), 'run 4'): d.c(c)
        if not send(d, s, r, x, y, boss, boss) or d.u32(0x800974A0) != s: bad.append('not reached'); return R, None
        d.c('run %d' % (150 if boss else 20)); d.c(FULL); d.c('run 8')
    first = None
    for i in range(1500):
        for q, d in enumerate(DR):
            if i == 12: d.w32(0x80097C98, HOW[how][0]) if how in HOW else (d.w32(0x8006C374, 0), d.w32(STEP, 4))
            if i % 6 == 0: d.c(FULL)
            d.c('run 1'); F[q].append((d.u32(STEP), pic(d, q).copy()))
        if first is None and F[0][-1][0] != 3 and i >= 12: first = i
        if first is not None and all(g == 3 for g, a in F[0][-40:]): break
    else: bad.append('no new area: steps %s' % sorted({g for g, a in F[0][-40:]}))
    judge(bad, *F, 'begun')
    if state(DR[0], 0) != state(DR[1], 1): bad.append('the console differs')
    R['held'] = sum(not np.array_equal(u[1], v[1]) for u, v in zip(*F)); return R, None
def share(J):
    i, n = map(int, os.environ.get('PART', '1/1').split('/')); return J[i - 1::n]
if __name__ == '__main__':
    if sys.argv[1] == 'alone':
        X = json.load(open(D + 'ways.json')); t0 = time.time(); sets = sys.argv[2:] or ('gilded', 'gallery', 'black', 'open', 'effects'); J = share([(int(s, 16), n, w, st) for st in sets for s, o in X.items() for n, w in enumerate(o)]); no = 0
        with mp.get_context('fork').Pool(int(os.environ.get('JOBS', 5)), start, ([sotn_warp.B],)) as p: R = list(p.imap_unordered(alone, J, 1))
        for st in sets:
            v = [r for r in R if r[0] == st]; q = [r for r in v if r[2]]; no += len(q); print('%-8s %d ways, one picture for %d to %d frames, %d with something wrong%s' % (st, len(v), min(r[3] for r in v), max(r[3] for r in v), len(q), ', the border in it %d times' % sum(r[4] for r in v) if st == 'gallery' else '')); [print('      %s: %s' % (r[1], '; '.join(r[2]))) for r in q[:6]]
        print('alone: %d wrong, %.0f s' % (no, time.time() - t0)); sys.exit(no > 0)
    if sys.argv[2:3] == ['rooms']:
        from ep_events import BOSS_IN
        X = json.load(open(D + 'rooms.json')); t0 = time.time(); four = ('gilded', 'open', 'black', 'effects'); no = 0; J = []
        for s, o in X.items():
            for r, q in o.items():
                at = [z for z in q[4] if z[2]] or q[4]
                if at: J.append((int(s, 16), int(r), *at[len(at) // 2][:2], four[len(J) % 4], ''))
        J += [(s, *q, st, 'boss') for s, q in BOSS_IN.items() for st in four] + [(s, r, x, y, st, how) for how, s in (('card', 7), ('card', 3), ('down', 0xB), ('up', 0x2B)) for st in four for r, x, y in [next((q[1], q[2], q[3]) for q in J if q[0] == s)]]
        J = share([q for q in J if not sys.argv[3:] or q[5] in sys.argv[3:]]); H = []
        with mp.get_context('fork').Pool(int(os.environ.get('JOBS', 5)), start, ([sys.argv[1], sotn_warp.B],)) as p:
            for r, _ in p.imap_unordered(begun, J, 1):
                H.append(r.get('held', 0))
                if r['bad']: no += 1; print('BAD', r['set'], r['way'], '|', '; '.join(r['bad'][:5]), flush=True)
        print('%d loads begun: %d with something wrong | the picture kept for up to %d frames, never in %d (a black room or a white screen) | %.0f s' % (len(J), no, max(H), sum(h == 0 for h in H), time.time() - t0)); sys.exit(no > 0)
    if sys.argv[2:3] == ['mid']:
        X = json.load(open(D + 'ways.json')); t0 = time.time(); J = share([(int(s, 16), n, w, st) for st in sys.argv[3:] or ('gilded', 'open', 'effects') for s, o in X.items() for n, w in enumerate(o)]); no = 0
        with mp.get_context('fork').Pool(int(os.environ.get('JOBS', 5)), start, ([sys.argv[1], sotn_warp.B],)) as p:
            for r, _ in p.imap_unordered(mid, J, 1):
                if r['bad']: no += 1; print('BAD', r['set'], r['way'], '|', '; '.join(r['bad'][:5]), flush=True)
        print('%d loads interrupted by REWIND, a save state and the settings: %d with something wrong, %.0f s' % (len(J), no, time.time() - t0)); sys.exit(no > 0)
    core_, sets = sys.argv[1], sys.argv[2:] or list(SET); X = json.load(open(D + 'ways.json')); t0 = time.time(); A = {}; P = {}
    J = share([(int(s, 16), n, w, st) for st in sets for s, o in X.items() for n, w in enumerate(o)])
    with mp.get_context('fork').Pool(int(os.environ.get('JOBS', 5)), start, ([core_, sotn_warp.B],)) as p:
        for r, q in p.imap_unordered(one, J, 1):
            A['%s %02x %d' % (r['set'], r['stage'], r['n'])] = r; P['%s %02x %d' % (r['set'], r['stage'], r['n'])] = q
            if r['bad']: print('BAD', r['set'], r['way'], '|', '; '.join(r['bad'][:4]), '(%d)' % len(r['bad']), flush=True)
    for st in sets: json.dump({k: r for k, r in A.items() if r['set'] == st}, open(D + 'load_%s.json' % st, 'w'), default=num)
    for st in sets:
        v = [r for r in A.values() if r['set'] == st]; h = [r['held'] for r in v if 'held' in r]
        print('%-10s %3d ways, %d with something wrong | the wide picture kept for %d to %d frames, %.1f s on average | it was on the screen %s frames before' % (st, len(v), sum(bool(r['bad']) for r in v), min(h, default=0), max(h, default=0), sum(h) / max(1, len(h)) / 60, sorted({r.get('back') for r in v if r.get('back')}) or '-'))
        K = [k for k in sorted(P) if k.startswith(st + ' ') and P[k] and len(P[k]) == 3]
        if not K: continue
        w, h = P[K[0]][0].shape[1], P[K[0]][0].shape[0]; I = Image.new('RGB', (2 * (3 * w + 12), (len(K) + 1) // 2 * (h + 15)), (18, 18, 22)); g = ImageDraw.Draw(I)
        for i, k in enumerate(K):
            X_, Y_ = i % 2 * (3 * w + 12), i // 2 * (h + 15); g.text((X_ + 2, Y_ + 1), A[k]['way'], fill=(235, 235, 225)); [I.paste(Image.fromarray(a), (X_ + m * (w + 2), Y_ + 13)) for m, a in enumerate(P[k])]
        I.save(D + 'load_%s.png' % st)
    print('%d walks, %.0f s' % (len(A), time.time() - t0)); sys.exit(any(r['bad'] for r in A.values()))
