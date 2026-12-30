"""watch.py - plays the recordings of the playthrough again on the test core and looks at every frame (watch.c), then says what is odd.

  watch.py play [STEP ...]        plays the steps (all that have a recording), several at once; the measurements stay in ~/sotn-work/play/look/NAME.watch
  watch.py say [STEP ...]         what stands out in them
  watch.py sheet [STEP ...]       the same, and the worst frames as sheets (look/NAME_say_K.png; MOST=3 of each kind, KINDS=seam,flat)
  watch.py beside FOLDER [STEP]   another core's measurements (a folder like look/, or its name in ~/sotn-work/play) beside these: which frames differ, and what stands out more or less
  watch.py shots STEP FRAME ...   those frames as pictures (~/sotn-work/play/look/NAME_FRAME.png): the picture, VRAM's own frame, where they differ
PLAY=folder: recordings from there. HOST=folder in ~/sotn-work: another core, its measurements in look_HOST/. OPEN=1: with WIDE ROOMS on OPEN instead of FRAMED (look_open/); the recordings were made with FRAMED, so the memory differs a little, and he may lose his way.
Pictures hold game art: they stay in the work folder."""
import concurrent.futures as cf, os, struct, subprocess, sys, time
import numpy as np
from route import *
OPEN = bool(os.environ.get('OPEN')); HOST = os.environ.get('HOST', ''); LOOK = P + 'look%s%s/' % ('_' + HOST if HOST else '', '_open' if OPEN else ''); os.makedirs(LOOK, exist_ok=True)
if HOST: sotn_warp.B = W + '/' + HOST
T = np.dtype([('frame', '<u4'), ('timer', '<u4'), ('w', '<u2'), ('h', '<u2'), ('state', 'u1'), ('gstep', 'u1'), ('engine', 'u1'), ('menu', 'u1'), ('stage', 'u1'), ('open', 'u1'), ('pause', 'u1'), ('disp', 'u1'),
              *[(n, '<i2') for n in ('l', 't', 'r', 'b', 'px', 'py', 'sx', 'sy', 'bx', 'bw', 'by', 'bh')], ('mid', '<u2', (3, 8)), ('lum', '<u2', 4), ('black', '<u2', 4), ('flat', '<u2', 4), ('seam', '<u2', 2), ('seam_in', '<u2', 2), ('chg', '<u2', 3), ('aba', '<u2', 3), ('vol', '<u2'), ('pad', '<u2')])


class Watch(Cold):
    """the core just switched on, in the player that also watches"""
    BIN = './watch'
    def __init__(s, *k): super().__init__(*k); OPEN and s.c('framed 0')


def ask(d, c):
    """a command whose answer can take minutes"""
    d.p.stdin.write(c + '\n'); d.p.stdin.flush(); return d.p.stdout.readline().strip()


def play_one(n, frames=()):
    """the step's recording once more, from the state it began with. frames: pictures of these"""
    t0 = time.time(); d = Watch('watch_' + n, P + n + '.from.srm' if os.path.exists(P + n + '.from.srm') else None)
    if os.path.exists(P + n + '.from.state'): d.c('loadstate ' + P + n + '.from.state')
    f = LOOK + n; more = ''
    if frames: open(f + '.list', 'w').write(''.join('%d\n' % i for i in sorted(set(frames)))); more = ' %s.list %s.pics' % (f, f)
    r = ask(d, 'play %s%s.rec %s%s%s' % (P, n, f, '.watch' if not frames else '.again', more)); d.c('dumpram %s.ram' % f); d.c('quit'); d.p.wait()
    a, b = np.fromfile(f + '.ram', np.uint8), np.fromfile(P + n + '.ram', np.uint8); same = int((a != b).sum())
    if frames: return pictures(f + '.pics')
    return '%-12s %s frames, %.0f s, RAM at the end %s' % (n, r.split()[0], time.time() - t0, 'the same' if not same else 'DIFFERS in %d bytes' % same)


def pictures(path):
    """{frame: (the picture, VRAM's own)} out of a .pics file"""
    b = open(path, 'rb').read(); q = 0; o = {}
    while q < len(b):
        i, w, h = struct.unpack_from('<IHH', b, q); q += 8; p = np.frombuffer(b, '<u2', w * h, q).reshape(h, w); q += w * h * 2
        o[i] = np.stack([(p >> 11) << 3, (p >> 5 & 63) << 2, (p & 31) << 3], -1).astype(np.uint8)
    return {i: (p, o.get(i | 1 << 31)) for i, p in o.items() if i < 1 << 31}


def versus(p, v):
    """the picture, below it VRAM's own under the same columns, below that where the two differ"""
    m = (p.shape[1] - v.shape[1]) // 2; z = np.zeros_like(p); o = np.zeros_like(p); z[:, m:m + v.shape[1]] = v; d = np.abs(p[:, m:m + v.shape[1]].astype(int) - v).max(2); o[:, m:m + v.shape[1]] = np.where(d[..., None] > 0, np.minimum(80 + 3 * d, 255)[..., None], 0); return np.concatenate([p, z, o])


def load(n, d=None): return np.fromfile((d or LOOK) + n + '.watch', T)


def steps(a): return a or [f.__name__ for f in STEPS if os.path.exists(P + f.__name__ + '.rec')]



# ---------------------------------------------------------------- what is odd
WIDE, ROWS = 294, 207; M = (WIDE - 256) // 2; AREA = M * ROWS                                       # the picture on a 16:9 screen, its strips


def runs(m, gap=8):
    """[first, last] of each stretch of true frames, with holes of up to gap frames in them"""
    i = np.nonzero(m)[0]
    if not len(i): return []
    c = np.nonzero(np.diff(i) > gap)[0]; return list(zip(i[np.r_[0, c + 1]], i[np.r_[c, len(i) - 1]]))


def around(x, k=2, f=np.minimum):
    """the least (or f) of each number and its k neighbours on both sides: RAM is a frame ahead of the picture"""
    o = x.copy()
    for j in range(1, k + 1): o[j:] = f(o[j:], x[:-j]); o[:-j] = f(o[:-j], x[j:])
    return o


def odd(a):
    """(kind, mask, size) for each thing that should not be: size says how bad each frame is"""
    n = len(a); i = lambda f: a[f].astype(int); play_ = (a['state'] == 2) & (a['gstep'] == 3); play_[:3] = False; wide = play_ & (a['w'] == WIDE) & (a['h'] == ROWS)
    bl = np.where(wide, i('bx') - i('sx') + M, 0).clip(0, WIDE); br = np.where(wide, i('sx') + 256 + M - i('bw'), 0).clip(0, WIDE)      # how wide a border has to be, left and right
    talk = a['pause'] == 0; menu = (a['engine'] == 2) | (a['engine'] == 20) | (a['open'] != 0); see = wide & ~menu
    still = np.zeros(n, bool); still[1:] = (a['sx'][1:] == a['sx'][:-1]) & (a['sy'][1:] == a['sy'][:-1]) & (a['l'][1:] == a['l'][:-1]) & (a['t'][1:] == a['t'][:-1]); still = around(still.astype(int), 2) > 0
    O = [('not wide', play_ & (a['w'] != WIDE), np.abs(i('w') - WIDE)), ('not 207 rows', play_ & (a['w'] == WIDE) & (a['h'] != ROWS), np.abs(i('h') - ROWS))]
    # the middle, but for what is moved: the status display, the names that pop up below, and in the prologue Dracula's life bar at the right
    m = a['mid'].astype(int); q = np.where(a['stage'] == 0x1F, 0, m[:, 0, 5:].sum(1)) + m[:, 1].sum(1) + m[:, 2, 5:].sum(1); O += [('middle', see & ~talk & (q > 30), q), ('middle, talk', see & talk & (q > 30), q)]
    over = np.maximum(around(bl), around(br)) - M; O.append(('border over the game', wide & (over > 1) & (q > over * ROWS // 2), over))          # by the room's bounds one would lie there (at a door they change a few frames early), and as much as that is another picture
    for k, (s, b) in enumerate((('left', bl), ('right', br))):
        no = see & (around(b, 3, np.maximum) == 0); q = 2 * k; name_ = s + ' strip '
        O.append((name_ + 'empty', no & (a['black'][:, q] >= .97 * AREA) & (a['black'][:, q + 1] < .6 * AREA), i('black')[:, q] - i('black')[:, q + 1]))
        O.append((name_ + 'flat', no & (a['flat'][:, q] >= 90) & (a['flat'][:, q + 1] < 25), i('flat')[:, q] - i('flat')[:, q + 1]))
        L = i('lum'); d = np.abs(L[:, q] - L[:, q + 1]); O.append((name_ + 'other light', no & (d > 14 * 64), d)); f = np.zeros(n, int)
        for j in (3, 10):                                                                           # a flash or a fade that the strip has no part in
            c = np.abs(L[j:, q + 1] - L[:-j, q + 1]); e = np.abs(L[j:, q] - L[:-j, q]); f[j:] = np.maximum(f[j:], np.where((c > 4 * 64) & (e * 3 < c) & (np.abs(i('sx')[j:] - i('sx')[:-j]) < 4) & (np.abs(i('sy')[j:] - i('sy')[:-j]) < 4) & (a['l'][j:] == a['l'][:-j]) & (a['t'][j:] == a['t'][:-j]), c, 0))
        O.append((name_ + 'no flash', no & (f > 0), f))
        e = i('seam')[:, k] - i('seam_in')[:, k]; O.append((name_ + 'seam', no & (e >= 60), e))
        c = 2 * k; g = i('chg'); O.append((name_ + 'jumps', no & still & (g[:, c] > 350) & (g[:, 1] < 60), g[:, c])); f = i('aba'); O.append((name_ + 'flickers', no & still & (f[:, c] > 250) & (f[:, 1] < 60), f[:, c]))
    O.append(('silence', play_ & (a['vol'] == 0), np.ones(n, int))); return O


LEAST = {'silence': 240, 'left strip no flash': 2, 'right strip no flash': 2, 'left strip seam': 5, 'right strip seam': 5, 'left strip flat': 5, 'right strip flat': 5}


def say(n, most=6, d=None, aloud=True):
    """prints what stands out in a step, by room; returns [(kind, frames, worst frame, how bad, stage, room, place)]"""
    a = load(n, d); F = []
    for kind, m, size in odd(a):
        G = {}
        for p, q in runs(m):
            if q - p + 1 < LEAST.get(kind, 1): continue
            w = p + int(np.argmax(np.where(m[p:q + 1], size[p:q + 1], -1))); r = (int(a['stage'][w]), *(int(a[k][w]) for k in 'ltrb')); c = int(m[p:q + 1].sum()); g = G.setdefault(r, [0, 0, 0, 0]); g[0] += c; g[3] += 1
            if size[w] >= g[2]: g[1], g[2] = w, int(size[w])
        for r, (c, w, z, k) in G.items(): F.append((kind, c, w, z, r[0], r[1:], (r[1] * 256 + int(a['px'][w] + a['sx'][w]), r[2] * 256 + int(a['py'][w] + a['sy'][w])), k))
    if not aloud: return F
    print('%s: %d frames, %d wide in play' % (n, len(a), int(((a['state'] == 2) & (a['gstep'] == 3) & (a['w'] == WIDE)).sum())))
    for kind in dict.fromkeys(f[0] for f in F):
        L = sorted((f for f in F if f[0] == kind), key=lambda f: -f[3] * min(f[1], 60)); print('  %-26s %5d frames in %d rooms: %s' % (kind, sum(f[1] for f in L), len(L), '; '.join('%02x (%d,%d)-(%d,%d) %d fr in %d, worst %d at %d' % (f[4], *f[5], f[1], f[7], f[3], f[2]) for f in L[:most])))
    return F


def beside(n, old):
    """another core's measurements (a folder like look/) beside these: in how many frames each number differs and where, then what say() finds more or less of"""
    a, b = load(n, old), load(n); m = min(len(a), len(b)); o = [] if len(a) == len(b) else ['%d frames, now %d' % (len(a), len(b))]; a, b = a[:m], b[:m]
    for f in T.names:
        d = a[f] != b[f]; d = d.reshape(m, -1).any(1); R = runs(d, 30)
        if R: o.append('%s in %d frames: %s' % (f, int(d.sum()), ' '.join('%d-%d' % r for r in R[:7]) + (' ...' if len(R) > 7 else '')))
    print('%-12s %s' % (n, '; '.join(o) or 'the same in every number')); A, B = ({(k, s, r): (c, z, w) for k, c, w, z, s, r, *_ in say(n, 0, d, False)} for d in (old, None))
    for k in sorted(set(A) | set(B)):
        if o and A.get(k, (0, 0))[:2] != B.get(k, (0, 0))[:2]: print('      %-26s %02x (%d,%d): %d frames, now %d; worst %d, now %d%s' % (k[0], k[1], *k[2][:2], A.get(k, (0, 0))[0], B.get(k, (0, 0))[0], A.get(k, (0, 0))[1], B.get(k, (0, 0))[1], ' at %d' % B[k][2] if k in B else ''))
    return not o


def sheet(n, most=3, kinds=None, per=6):
    """the worst frames of what say() found in a step, as sheets look/NAME_say_K.png; what differs from VRAM with VRAM's own frame below"""
    from PIL import Image, ImageDraw
    F = say(n); W_ = []
    for kind in dict.fromkeys(f[0] for f in F):
        if kind not in ('silence', 'not wide') and (not kinds or any(k in kind for k in kinds)): W_ += sorted((f for f in F if f[0] == kind), key=lambda f: -f[3] * min(f[1], 60))[:most]
    if not W_: return
    Q = play_one(n, [f[2] for f in W_]); C = []
    for f in W_: p, v = Q[f[2]]; C.append(('%d %s %d x%d %02x (%d,%d)' % (f[2], f[0], f[3], f[1], f[4], *f[5][:2]), versus(p, v) if f[0].startswith('middle') else p))
    C.sort(key=lambda c: c[1].shape[0]); k = 0
    while C:
        b = []; h = C[0][1].shape[0]
        while C and len(b) < per * (4 if h < 300 else 2) and C[0][1].shape[0] == h: b.append(C.pop(0))
        I = Image.new('RGB', (per * (WIDE + 6), -(-len(b) // per) * (h + 16)), (20, 20, 24)); g = ImageDraw.Draw(I)
        for j, (t, p) in enumerate(b): x, y = j % per * (WIDE + 6), j // per * (h + 16); I.paste(Image.fromarray(p).crop((0, 0, WIDE, h)), (x, y + 13)); g.text((x + 1, y + 1), t, fill=(240, 240, 230))
        I.save('%s%s_say_%d.png' % (LOOK, n, k)); print('%s%s_say_%d.png' % (LOOK, n, k), I.size); k += 1


if __name__ == '__main__':
    what, a = sys.argv[1], sys.argv[2:]
    if what == 'play':
        with cf.ThreadPoolExecutor(int(os.environ.get('JOBS', '6'))) as ex:
            for r in ex.map(play_one, steps(a)): print(r, flush=True)
    elif what == 'say':
        for n in [n for n in steps(a) if os.path.exists(LOOK + n + '.watch')]: say(n, int(os.environ.get('MOST', '6')))
    elif what == 'beside':
        old = os.path.expanduser(a[0]).rstrip('/') + '/'; old = old if os.path.isdir(old) else P + old; N = [n for n in steps(a[1:]) if os.path.exists(LOOK + n + '.watch') and os.path.exists(old + n + '.watch')]
        same = [beside(n, old) for n in N]; print('%d of %d steps the same in every number' % (sum(same), len(N)))
    elif what == 'sheet':
        for n in [n for n in steps(a) if os.path.exists(LOOK + n + '.watch')]: sheet(n, int(os.environ.get('MOST', '3')), os.environ.get('KINDS', '').split(',') if os.environ.get('KINDS') else None)
    elif what == 'shots':
        from PIL import Image
        for i, (p, v) in play_one(a[0], [int(x) for x in a[1:]]).items(): Image.fromarray(versus(p, v)).save('%s%s_%d.png' % (LOOK, a[0], i)); print('%s%s_%d.png' % (LOOK, a[0], i), p.shape)
