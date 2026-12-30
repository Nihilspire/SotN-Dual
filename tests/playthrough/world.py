"""world.py - both castles as one map of tiles, read from the stages' own tables in RAM, and ways through it.

A castle is 64 x 64 screens of 16 x 16 tiles. A place is (x, y) in pixels from the castle's top left corner: screen x // 256, tile x // 16.
Every stage lays its rooms on that map, and where two stages meet both have the room between them, at the same place, so all of them together are one drawing.
  world.py            reads every stage (needs ep_rooms.py's states) into ~/sotn-work/play/world.pkl, and says what is joined to what
Game data: stays in the work folder."""
import heapq, multiprocessing as mp, os, pickle, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'effects_pass'))
from ep_lib import *
P = os.environ.get('PLAY', W + '/play').rstrip('/') + '/'; os.makedirs(P, exist_ok=True)
AIR, SOLID, WATER, STEP, GRATE, HURT, SLOPE, DOOR = range(8)                                             # STEP: a floor one can come up through; GRATE: for mist only


def kinds_of(d, td):
    """what each tile number of the loaded stage is (sotn-decomp dra/collider.c)"""
    c = np.frombuffer(d.rd(d.u32(td + 12), 4096), np.uint8); s = c & 0x7F; hi = c & 0x80 > 0
    k = np.where(hi, SOLID, np.where(c & 3, SOLID, AIR)).astype(np.uint8)
    k[hi & (s < 0x28)] = SLOPE; k[hi & np.isin(s, (0x7C, 0x7D, 0x7E, 0x7F))] = SLOPE
    k[hi & np.isin(s, (0x6D, 0x79, 0x6A))] = WATER; k[hi & np.isin(s, (0x74, 0x75, 0x76, 0x77))] = HURT; k[hi & (s == 0x78)] = GRATE
    k[hi & np.isin(s, (0x69, 0x6B, 0x6C, 0x7A, 0x7B))] = AIR; k[hi & np.isin(s, (0x65, 0x66, 0x67, 0x68))] = STEP
    k[(~hi) & (c & 3 == 1)] = STEP                                                                  # stops feet, not sides
    return k


def rooms_of(d):
    """the loaded stage's rooms as they are now: {index: (left, top, w, h, leads out, layer, tiles h*16 x w*16 or None)}"""
    tab, lay = d.u32(ROOMS), d.u32(LAYERS); R = {}; seen = {}
    if not ok(tab) or not ok(lay): return R
    for i in range(128):
        r = d.rd(tab + i * 8, 8)
        if r[0] == 0x40: break
        w, h = r[2] - r[0] + 1, r[3] - r[1] + 1
        if r[5] == 0xFF: R[i] = (r[0], r[1], w, h, True, r[4], None); continue
        fg = d.u32(lay + r[4] * 8)
        if not ok(fg) or not 0 < w * h <= 200: continue
        data, td, rect = struct.unpack('<III', d.rd(fg, 12))
        if not ok(data) or not ok(td): continue
        if td not in seen: seen[td] = kinds_of(d, td)
        n = w * h * 256; b = b''.join(d.rd(data + o, min(4096, n * 2 - o)) for o in range(0, n * 2, 4096)); m = np.frombuffer(b, '<u2')
        if len(m) == n: R[i] = (r[0], r[1], w, h, False, r[4], seen[td][m & 4095].reshape(h * 16, w * 16).copy())
    return R


def doors(k):
    """the shut doors in a map of tiles, by their shape: a wall one tile thick and four high with a passage on both sides of it. Marked DOOR"""
    air = np.isin(k, (AIR, WATER, STEP)); s = k == SOLID; m = np.zeros_like(s); m[:, 1:-1] = s[:, 1:-1] & air[:, :-2] & air[:, 2:]; o = k.copy()
    for x in np.flatnonzero(m.any(0)):
        c = np.concatenate(([0], m[:, x].astype(np.int8), [0])); e = np.flatnonzero(np.diff(c))
        for a, b in zip(e[::2], e[1::2]):
            if b - a == 4 and s[a - 1, x] and s[min(b, len(k) - 1), x]: o[a:b, x] = DOOR
    return o


def one(s):
    d = Drive('world%d' % os.getpid()); d.c('loadstate %sstage/%02x.state' % (D, s)); d.c('run 2'); R = rooms_of(d); d.c('quit'); d.p.wait(); return s, R


class World:
    """one castle (inv: the inverted one) as tiles. own[y, x] says which stage's room a screen is of; a room that is only a way out isn't in it"""
    def __init__(s, stages, inv, first=False):
        s.inv = inv; s.k = np.full((1024, 1024), SOLID, np.uint8); s.own = {}; s.rooms = {}
        for st, R in stages.items():
            if st >= 0x41 or st in (0x1F, 0x12): continue
            if bool(st & 0x20) != inv: continue
            if first and st == 7: st, R = 7, stages[0x41]
            for i, (l, t, w, h, out, lay, k) in R.items():
                if out or k is None: continue
                s.rooms[st, i] = (l, t, w, h)
                a = s.k[t * 16:(t + h) * 16, l * 16:(l + w) * 16]
                if a.shape == k.shape: a[:] = np.where(a == SOLID, k, a) if any((x, y) in s.own for x in range(l, l + w) for y in range(t, t + h)) else k
                for x in range(l, l + w):
                    for y in range(t, t + h): s.own.setdefault((x, y), []).append((st, i))


def load(first=False):
    S = pickle.load(open(P + 'world.pkl', 'rb')); return World(S, False, first), World(S, True)


if __name__ == '__main__':
    with mp.get_context('fork').Pool(8, maxtasksperchild=1) as p: S = dict(p.imap_unordered(one, STAGES, 1))
    pickle.dump(S, open(P + 'world.pkl', 'wb'))
    from scipy import ndimage
    for inv in (False, True):
        w = World(S, inv); free = np.isin(w.k, (AIR, WATER, STEP, SLOPE)); L, n = ndimage.label(free); z = np.bincount(L.ravel()); z[0] = 0; big = np.argsort(-z)[:12]
        print('inverted' if inv else 'castle', 'rooms', len(w.rooms), 'screens', len(w.own), 'pieces', n, 'biggest', [(int(b), int(z[b])) for b in big[:8]])
        for b in big[1:]:
            ys, xs = np.nonzero(L == b)
            if len(ys) < 30: continue
            at = {}
            for x, y in set(zip((xs // 16).tolist(), (ys // 16).tolist())):
                for q in w.own.get((x, y), []): at[q] = at.get(q, 0) + 1
            print('   apart: %d tiles in' % len(ys), ', '.join('%s %d' % (name(st), i) for st, i in sorted(at)[:6]))
