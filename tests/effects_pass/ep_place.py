"""Where he stands (0.26). With WIDE ROOMS on FRAMED the camera stops short of a room's edges. Until 0.25 he came into a wide room that much too far in,
hopped back after arriving in an area, and went along when a boss's lock moved the camera (core/ws/sotn_cam.s says why). 4:3 is the game itself, so every walk is made in 4:3 first, then in OPEN and
FRAMED from the same start, and compared. His place in the room is PLAYER.posX + scrollX (what is seen, and what walls go by); the game's own record of it is g_PlayerX.
He is steered and compared by the game's own clock (g_Timer), not by screen frames: the game has slow frames, and with another width they fall otherwise. So a pixel of difference means something.
Every room is made in the setting it is walked in, as in play (0.27; until then most were made in 4:3 and the setting came after: that hides what a room made wide would lack).
  ep_place.py doors            through every door of every stage (found in the tiles: a floor and air at the room's edge, another room beyond it), and 100 frames on into the next room
  ep_place.py floors           down through every hole in a floor and up through every one in a ceiling
  ep_place.py ways             out of every area by every way (those in the tiles, and ways.json's into the bosses' arenas) and 200 frames on into the next
  ep_place.py start            the run through the forest a new game begins with, and through the castle's door
  ep_place.py edges            against every edge with nothing beyond it, where the game itself stops him, and back
  ep_place.py switch           the settings changed while he stands at the left end, in the middle and at the right end of wide rooms: he must not move
  ep_place.py scripts          past everything in a wide room whose code moves the camera's bounds or goes by his place on the screen (lock cameras, the red doors, the chapel's towers, the way to Richter;
                               found in the stages' own lists and code), from both sides and from above, and on into the next room. Without a walk: ep_place.py scripts list
  ep_place.py scenes           every boss, spell, form and passage of ep_events.py: his place and the record of it no further apart than in 4:3
  ep_place.py old CORE         states CORE saved in FRAMED just after arriving in an area (0.6 to 0.25 keep their own camera code in the state), loaded today: he must be put right at once
  ep_place.py bytes CORE       doors in 4:3 and OPEN on both cores: the console the same to the byte. Against a core before 0.27: ep_place.py bytes CORE 4:3 (it moved the edges things come alive at
                               right after the state was loaded, so OPEN differs there)
JOBS=n processes, PART=i/n only the ith of n shares, HOST=folder in ~/sotn-work another core (HOST=host_024: the faults must show). He can't be hurt here, or an enemy's blow would move him."""
import atexit, collections, contextlib, glob, multiprocessing as mp, re, time
from ep_lib import *
SETS = {'4:3': (1, 0), 'OPEN 294': (0, 294), 'FRAMED 294': (1, 294), 'FRAMED 342': (1, 342)}                          # rooms framed, width
MORE = {**SETS, 'OPEN 342': (0, 342)}                                                               # with the wide picture enemies and boats come alive a little sooner: what OPEN does as well isn't the camera's doing
SAFE = ('write 80072F1A FF7FFF7F', 'write 80097BA0 0F270000'); STEP = 0x80073060; CLOCK = 0x8003C998
s16 = lambda b, o: struct.unpack_from('<h', b, o)[0]
RUN = os.getpid()                                                                                   # the workers are forked: theirs is this run's too
def own(what): return '%s-%d_%d' % (what, RUN, os.getpid())                                         # the dash: in a name that ends in a digit tidy() has to find the run too
def tidy():
    """each process writes a copy of the card into its run folder and a state of 4 MB into memory: gone at the end of the run, and those of a run that was stopped with the next one"""
    for f in glob.glob('/dev/shm/p[bl]_*_*') + glob.glob(W + '/run/place*_*') + glob.glob(W + '/run/pair*_*_*') + glob.glob(D + 'old/st-*_*'):
        n = int(re.search(r'(\d+)_\d+', os.path.basename(f))[1])
        if n != RUN and os.path.exists('/proc/%d' % n): continue                                    # another run, still going
        with contextlib.suppress(OSError): shutil.rmtree(f) if os.path.isdir(f) else os.remove(f)
atexit.register(tidy)
def look(d):
    """(his place in the room, the game's record of it, the same down, room, engine step, stage, camera, its bounds)"""
    a = d.rd(0x8007308C, 0x44); p = d.rd(0x800733D8, 8); g = d.rd(0x800973F0, 8); gx, gy = struct.unpack('<ii', g); l, t, r, b, x, y, w, h = struct.unpack_from('<8i', a, 0x24); sx = s16(a, 2)
    return dict(w=s16(p, 2) + sx, g=gx, v=s16(p, 6) + s16(a, 6), room=(l, t, r, b), e=d.u32(0x8003C9A4), st=d.u32(0x800974A0), sx=sx, px=s16(p, 2), x=x, wd=w, t=d.u32(CLOCK))
def setting(d, tag): fr, wide = MORE[tag]; [d.c(c) for c in ('framed %d' % fr, 'borders 1', 'fx 0', 'wide %d %d' % (wide, wide > 0))]
def frame(d, btn, i): d.c('btn %x' % btn); [d.c(c) for c in SAFE] if i % 6 == 0 else None; d.c('run 1'); return look(d)
def walk(d, n, btn):
    """n frames, the button by the ticks of the game's clock since the first"""
    F = []; t0 = d.u32(CLOCK); t = t0
    for i in range(n): v = frame(d, btn(t - t0), i); F.append(v); t = v['t']
    return F
def pairs(o, z, since=False):
    """[(4:3's frame, the other's)] at the same tick (since: of those since the first frame of each) in the same room, and at how many ticks he was in another room"""
    a, b = (o[0]['t'], z[0]['t']) if since else (0, 0); T = {u['t'] - a: u for u in o}; P = []; n = set()
    for k, v in {v['t'] - b: v for v in z}.items():                                                  # a tick can last several screen frames, the first of them in the middle of the game's work: the last counts
        u = T.get(k)
        if u and (u['st'], u['room']) == (v['st'], v['room']): P.append((u, v))
        elif u and u['e'] == v['e'] == 1: n.add(k)
    return P, len(n)
def begin(core=None): global DR; DR = [None]; sotn_warp.B = core or sotn_warp.B; DR[0] = Drive(own('place'))
def passages(d):
    """the loaded stage's ways out of each room, from its tiles: [(room, 'left'|'right'|'down'|'up', x, y, what is beyond: 'room', 'exit' or None, the room's place on the map)]"""
    tab, lay = d.u32(ROOMS), d.u32(LAYERS); T = []; seen = {}; O = []
    for i in range(128):
        r = d.rd(tab + i * 8, 8)
        if r[0] == 0x40: break
        T.append((i, *r[:4], r[4], r[5] == 0xFF))
    def beyond(x, y, me):
        for i, l, t, r, b, lo, ex in T:
            if l <= x <= r and t <= y <= b and i != me: return 'exit' if ex else 'room'
    for i, l, t, r, b, lo, ex in T:
        if ex or not ok(d.u32(lay + lo * 8)): continue
        data, td, rect = struct.unpack('<III', d.rd(d.u32(lay + lo * 8), 12)); w, h = r - l + 1, b - t + 1
        if not ok(data) or not ok(td) or not 0 < w * h <= 160: continue
        if td not in seen: seen[td] = tiles(d, td)
        n = w * h * 256; m = np.frombuffer(b''.join(d.rd(data + o, min(4096, n * 2 - o)) for o in range(0, n * 2, 4096)), '<u2'); k = seen[td][m & 4095].reshape(h * 16, w * 16); air = (k != 1) & (k != 5)
        for sy in range(h):
            for side, c, x, nx in (('left', slice(0, 3), 24, l - 1), ('right', slice(-3, None), w * 256 - 24, r + 1)):
                p = [ty for ty in range(sy * 16 + 3, sy * 16 + 16) if (k[ty, c] == 1).all() and air[ty - 3:ty, c].all()]
                if p: O.append((i, side, x, p[-1] * 16 - 28, beyond(nx, t + sy, i), (l, t)))
        for sx in range(w):
            for side, rows, y, ny in (('down', slice(-4, None), h * 256 - 60, b + 1), ('up', slice(0, 4), 40, t - 1)):
                p = [tx for tx in range(sx * 16 + 1, sx * 16 + 14) if air[rows, tx - 1:tx + 2].all()]
                for tx in dict.fromkeys((p[0], p[-1]) if p else ()): O.append((i, side, tx * 16 + 8, y, beyond(l + sx, ny, i), (l, t)))
    return O
def listed(s): begin(); d = DR[0]; d.c('loadstate %sstage/%02x.state' % (D, s)); d.c('run 2'); o = passages(d); d.c('quit'); d.p.wait(); return [(s, *q) for q in o]
OV = (0x80180000, 0x801E8000); ENT = 0x800733D8
def table(d, w):
    """the stage's list of what runs each entity (PfnEntityUpdates), as an index into its words; found by those alive in the room"""
    P = {}; C = collections.Counter()
    for i in range(64, 256):
        n, fn = struct.unpack('<HI', d.rd(ENT + i * 0xBC + 0x26, 6))
        if n and OV[0] <= fn < OV[1]: P[n & 0x3FF] = fn
    for n, fn in P.items(): C.update(int(k) - n + 1 for k in np.flatnonzero(w == fn))
    return (*C.most_common(1)[0], len(P)) if C else (0, 0, 1)
def does(w, fn):
    """(which bounds of the camera its code writes, the numbers it compares his place on the screen with or sets it to)"""
    a = (fn - OV[0]) // 4; k = a; hi = {}; ptr = {}; bounds = set(); at = set(); s16_ = lambda v: v - 65536 if v & 0x8000 else v
    while k < len(w) - 1 and k - a < 3000 and w[k] != 0x03E00008: k += 1
    B = [int(x) for x in w[a:k + 1]]
    for i, x in enumerate(B):
        op, rs, rt, v = x >> 26, x >> 21 & 31, x >> 16 & 31, s16_(x & 0xFFFF)
        if op == 15: hi[rt] = (x & 0xFFFF) << 16; ptr.pop(rt, None); continue
        if op == 9 and (rs in ptr or rs in hi and rs == rt): ptr[rt] = (ptr[rs] if rs in ptr else hi[rs]) + v; continue
        m = (ptr.get(rs) or hi.get(rs) or 0) + v
        if op in (0x29, 0x2B) and m in (0x800730C0, 0x800730C8): bounds.add('left' if m == 0x800730C0 else 'right')
        if m == 0x800733DA and op in (0x21, 0x25): at |= {'<%d' % s16_(y & 0xFFFF) for y in B[i + 1:i + 7] if y >> 26 in (10, 11) and y >> 21 & 31 == rt}
        if m == 0x800733DA and op == 0x29: at |= {'=%d' % (y & 0xFFFF) for y in B[max(0, i - 6):i + 2] if y >> 16 in (0x3400 | rt, 0x2400 | rt)}
    return sorted(bounds), sorted(at)
def lists(w):
    """where the stage keeps its rooms' lists of things (g_pStObjLayoutHorizontal): the longest run of pointers to lists, each beginning with 0xFFFE. Ten stages' headers don't name it"""
    h = w.view('<u2'); at = (w.astype(np.int64) - OV[0]) // 2; good = (at >= 0) & (at < len(h)) & (w % 2 == 0); good[good] = h[at[good]] == 0xFFFE; e = np.flatnonzero(np.diff(np.concatenate(([0], good.astype(np.int8), [0]))))
    a, b = max(zip(e[::2], e[1::2]), key=lambda t: t[1] - t[0], default=(0, 0)); return OV[0] + 4 * int(a), int(b - a)
def scripted(s):
    """[(stage, room, x, y, params, bounds, numbers, [places to start from: (x, y, button)])]"""
    begin(); d = DR[0]; d.c('loadstate %sstage/%02x.state' % (D, s)); d.c('run 4'); w = np.frombuffer(b''.join(d.rd(a, 4096) for a in range(*OV, 4096)), '<u4'); T = table(d, w); O = []
    for r, q in sorted(json.load(open(D + 'rooms.json'))['%02x' % s].items(), key=lambda t: -t[1][2]):
        if T[1] >= 3 and T[1] == T[2]: break
        p = next((v for v in q[4] if v[2]), None)
        if p and send(d, s, int(r), p[0], p[1], False): T = max(T, table(d, w), key=lambda t: t[1])
    tab, lay, L = d.u32(ROOMS), d.u32(0x8003C790), d.u32(LAYERS); q = lists(w); assert not ok(lay) or lay == q[0], (name(s), hex(lay), hex(q[0]), q[1]); lay = q[0]
    for i in range(128 * (T[1] > 0)):
        r = d.rd(tab + i * 8, 8)
        if r[0] == 0x40: break
        p = d.u32(lay + 4 * r[7])
        if r[5] == 0xFF or r[2] == r[0] or not ok(p): continue
        data, td, rect = struct.unpack('<III', d.rd(d.u32(L + r[4] * 8), 12)); W_, H = (r[2] - r[0] + 1) * 16, (r[3] - r[1] + 1) * 16; n = W_ * H; k = None
        for x, y, e, slot, par in np.frombuffer(d.rd(p, 1600), '<u2').reshape(-1, 5).tolist():
            if x == 0xFFFF: break
            q = T[0] + (e & 0x3FF) - 1
            if x == 0xFFFE or not 0 <= q < len(w) or not OV[0] <= int(w[q]) < OV[1]: continue
            b, at = does(w, int(w[q]))
            if not b and not at: continue
            if k is None: k = tiles(d, td)[np.frombuffer(b''.join(d.rd(data + o, min(4096, n * 2 - o)) for o in range(0, n * 2, 4096)), '<u2') & 4095].reshape(H, W_); air = (k != 1) & (k != 5)
            stand = [(tx * 16 + 8, ty * 16 - 28) for ty in range(3, H) for tx in range(1, W_ - 1) if k[ty, tx] == 1 and air[ty - 3:ty, tx - 1:tx + 2].all()]; S = []
            for side in (-1, 1):                                                                   # the floor on either side, then the air above it
                c = [(abs(abs(a - x) - 56) + 2 * abs(c - y), a, c) for a, c in stand if 28 <= (a - x) * side <= 120 and abs(c - y) < 90]
                if c: S.append((*min(c)[1:], 0x80 if side < 0 else 0x40))
            tx, ty = x // 16, (y - 72) // 16
            if ty > 2 and 0 < tx < W_ - 1 and air[ty - 1:min(H, ty + 6), tx].all(): S.append((x, y - 72, 0))
            O.append((s, i, x, y, par, b, at, S))
    d.c('quit'); d.p.wait(); return O
def past(j):
    """by it in every setting: every frame, whatever room or stage he gets to"""
    s, r, x, y, par, b, at, (sx, sy, btn), alive = j; d = DR[0]; A = {}
    for tag in MORE:
        if not placed(d, s, r, sx, sy, alive, tag=tag): return j, None
        d.c('run 2'); A[tag] = walk(d, 330, lambda k: btn if k < 250 else BACK.get(btn, 0))
    return j, A
def told(R):
    """each walk against 4:3's: where he is, the way he went, the camera's jumps. What OPEN does too at that width is left out"""
    key = lambda v: (v['st'], v['room']); bad = 0; play = lambda F: [v for v in F if v['e'] == 1]
    for j, A in sorted(R, key=lambda t: t[0][:4]):
        s, r, x, y, par, b, at, (sx, sy, btn), alive = j; who = '%s, %d,%d/%x %s%s from %d,%d' % (name(s, r), x, y, par, 'moves ' + ' and '.join(b) if b else '', ' his place ' + ' '.join(at) if at else '', sx, sy)
        if not A: print('      %s: couldn\'t be sent' % who); continue
        o = A['4:3']; n43 = [(a['x'], a['wd']) != (c['x'], c['wd']) and key(a) == key(c) for a, c in zip(o, o[1:])]; hop = lambda F: max((abs(c['sx'] - a['sx']) for a, c in zip(F, F[1:]) if key(a) == key(c) and a['e'] == c['e'] == 1), default=0); L = []; ways = list(dict.fromkeys(key(v) for v in play(o)))
        same = {}; left = {}
        for tag in ('OPEN 294', 'OPEN 342', 'FRAMED 294', 'FRAMED 342'):
            z = A[tag]; wz = list(dict.fromkeys(key(v) for v in play(z))); wo = list(dict.fromkeys(key(v) for v in play(o))); Q, el = pairs(o, z, True); off = [abs(a['w'] - c['w']) if a['e'] == c['e'] == 1 else 0 for c, a in Q]; ap = max((abs(v['w'] - v['g']) for v in play(z)), default=0); a4 = max((abs(v['w'] - v['g']) for v in play(o)), default=0); m = max(off); same[tag] = m <= 3 and wz == wo; left[tag] = m, el
            if tag[0] == 'O' or not same['OPEN' + tag[6:]]: continue
            if wz != wo: L.append('%s: goes another way: %s, in 4:3 %s' % (tag, [('%02x' % q[0], q[1]) for q in wz], [('%02x' % q[0], q[1]) for q in wo]))
            if m > 3: i = next(i for i, v in enumerate(off) if v > 3); c, a = Q[i]; L.append('%s: up to %d off, first in frame %d (at %d, in 4:3 %d; camera %d, %d; bounds %d..%d)' % (tag, m, i, a['w'], c['w'], a['sx'], c['sx'], a['x'], a['wd']))
            if ap > a4 + 3: L.append('%s: the records up to %d apart (4:3 %d)' % (tag, ap, a4))
        bad += bool(L); print('%s %s: bounds changed %d times, %d rooms, the camera\'s longest step %s%s' % ('  ' if not L else 'X ', who, sum(n43), len(ways), ' / '.join('%d' % hop(A[t]) for t in SETS), '' if all(same[q] for q in same if q[0] == 'O') else ' | OPEN goes otherwise than 4:3 too (what lives there)') + ''.join(' | %s by %d at most, in another room at %d ticks' % (q, *left[q]) for q in left if any(left[q]))); [print('         ' + q) for q in L[:8]]
    return bad
def sent(d, s, r, x, y, alive=False):
    """send(), but just there in the inverted castle as well: the game's teleport turns the place round and knows only the screen it is on, so he is held in the air there (g_unkGraphicsStruct.unk20: no walls, no floor)
    and carried to it, the game's own camera with him. (Set there by hand, camera and all, until 0.27: a camera that FRAMED then moved back by the margin left everything alive standing that much off, a red door out of his reach)"""
    q = d.rd(d.u32(ROOMS) + r * 8, 4); x = max(8, min((q[2] - q[0] + 1) * 256 - 8, x))
    if not s & 0x20: return send(d, s, r, x, y, False, alive)
    wd, ht = (q[2] - q[0] + 1) * 256, (q[3] - q[1] + 1) * 256; d.w32(0x8003C730, 0); d.c('write 800A245C ' + struct.pack('<5H', wd - x, ht - 256 - (y & ~255) + 128, r * 8, s & ~0x20, s & ~0x20).hex())
    if alive: d.c('write 8003CA28 ' + '00' * 112)
    d.w32(0x800974A0, d.u32(0x800974A0) | 0x20); d.w32(0x8006C374, 0); d.w32(STEP, 4); n = 0
    for i in range(1200):
        d.c('run 1')
        if d.u32(0x8003C734) != 2: return False
        n = n + 1 if d.u32(STEP) == 3 and i > 4 else 0
        if n: d.w32(0x80097418, 1)
        if n == 14: break
    for i in range(200):
        v = look(d); a = [p + max(-12, min(12, q - p)) for p, q in ((v['w'], x), (v['v'], y))]; q = d.rd(0x8007308C, 8)
        d.w32(0x800973F0, a[0]); d.w32(0x800973F4, a[1]); u16(d, 0x800733DA, a[0] - s16(q, 2)); u16(d, 0x800733DE, a[1] - s16(q, 6)); d.c('write 800733E0 ' + '00' * 8); d.c('run 1')
        if (v['w'], v['v']) == (x, y): break
    d.w32(0x80097418, 0); heal(d); d.c('run 3'); v = look(d); return n == 14 and v['st'] == s and abs(v['w'] - x) < 6
def placed(d, s, r, x, y, alive=False, at=None, tag='4:3'):
    """set down there in 4:3 (at: in the room at that place on the map, or not at all); the state every setting then starts from. tag: in that setting instead, so the room is made with its edges (sotn_ws.c, popin_tick)"""
    d.c('btn 0'); setting(d, tag); d.c('loadstate %sstage/%02x.state' % (D, s)); d.c('run 4')
    if not sent(d, s, r, x, y, alive) or at and here(d)[:3] != (s, *at): return None
    [d.c(c) for c in SAFE]; f = '/dev/shm/%s.state' % own('pl_'); d.c('save ' + f); return f
BTN = dict(left=0x40, right=0x80, down=0, up=0); BACK = {0x40: 0x80, 0x80: 0x40}
def through(j):
    """one passage in every setting: [each frame in the room behind it], None where he didn't get there"""
    s, r, side, x, y, to, at = j; d = DR[0]; A = {}
    for tag in SETS:
        if not placed(d, s, r, x, y, at=at, tag=tag):
            if tag == '4:3': return j, None
            A[tag] = None; continue
        d.c('run %d' % (8 if BTN[side] else 1)); a = look(d); F = []; far = BTN[side]
        if a['st'] != s: A[tag] = None; continue
        if side == 'up': u16(d, 0x800733DE, 0); d.w32(0x800973F4, 3)                                # as if he had flown up through it
        for i in range(400):
            v = frame(d, far, i)
            if v['st'] != s or F and v['room'] != F[0]['room'] or not F and i > 150: break
            if v['room'] != a['room'] and v['e'] == 1: F.append(v)
            if len(F) == (12 if side == 'up' else 100): break
        A[tag] = F or None
    return j, A
def against(j):
    s, r, side, x, y, to, at = j; d = DR[0]; A = {}
    for tag in SETS:
        if not placed(d, s, r, x, y, at=at, tag=tag): return j, None
        d.c('run 8'); A[tag] = walk(d, 170, lambda k: BTN[side] if k < 70 else BACK[BTN[side]])
    return j, A
def away(j):
    s, k, x, y, b, boss, t, to = j; d = DR[0]; A = {}
    for near in (0, 24, 48) if b else (0,):
        for tag in SETS:
            A[tag] = None
            if not placed(d, s, k, x + (near if b == 0x80 else -near), y, bool(boss), tag=tag): continue
            d.c('run %d' % (8 if b else 1)); F = []
            if to == 'up': u16(d, 0x800733DE, 0); d.w32(0x800973F4, 3)
            for i in range(t + 1500):
                v = frame(d, b, i)
                if v['st'] == s and i > t + 200: break
                if v['st'] != s and v['e'] == 1 and d.u32(STEP) == 3: F.append(v)
                if len(F) == 200 or F and v['room'] != F[0]['room']: break
            A[tag] = F or None
            if not A['4:3']: break
        if A['4:3']: break
    return j, A
def opening(tag):
    d = DR[0]; setting(d, tag); d.c('loadstate %sstage/41.state' % D); d.c('run 4'); d.c('write 8003BE20 00')           # g_CastleFlags[PROLOGUE_COMPLETE]
    assert send(d, 0x41, 18, 16, 132, False); return tag, walk(d, 1300, lambda k: 0)
def judge(R, what, at=0):
    """against 4:3's frames of the same walk; his place counts in frame at. Up to three pixels are listed apart: things that wake sooner with the wide picture, and the red doors at the right end of the Reverse Outer Wall's rooms, which hold the room change until he is 257 across the screen: with FRAMED that is at most a tick sooner"""
    far = lambda F: max((abs(v['w'] - v['g']) for v in F), default=0); bad = 0
    for tag in list(SETS)[1:]:
        H = collections.Counter(); n = apart = hop = same = lost = 0; L = []; near = []
        for j, A in R:
            if not A or not A['4:3']: continue
            o, z = A['4:3'], A[tag]; who = name(j[0], j[1]) + ' ' + str(j[2])
            if not z or z[0]['room'] != o[0]['room']: lost += 1; L.append(who + ': not the same way out'); continue
            n += 1; Q, el = pairs(o, z, True); u, v = Q[min(at, len(Q) - 1)]; q = v['w'] - u['w']; H[abs(q)] += 1; q = q if abs(q) > 3 else 0; ap = far(z) > far(o) + 3; D_ = [v['w'] - u['w'] for u, v in Q]; hp = max((abs(b - a) for a, b in zip(D_, D_[1:])), default=0); apart += ap; hop += hp >= 8; same += not any(D_) and not el
            if q or ap or hp >= 8: L.append('%s: 4:3 at %d, here %d (room %d..%d); the records up to %d apart (4:3 %d); he moves %d by himself in a frame' % (who, u['w'], v['w'], z[0]['x'], z[0]['wd'], far(z), far(o), hp))
            elif any(D_) or el: k = next((i for i, v in enumerate(D_) if v), -1); near.append('%s by %d at most, from frame %d, in another room at %d ticks' % (who, max(map(abs, D_)), k, el))
        print('%-10s %4d %s | off his place, in pixels: %s | the two records apart: %d | hops: %d | in every frame where he is in 4:3: %d%s' % (tag, n, what, ', '.join('%d: %d' % (k, v) for k, v in sorted(H.items())), apart, hop, same, ' | didn\'t get there: %d' % lost if lost else ''), flush=True)
        for x in L[:12]: print('      ' + x)
        if len(L) > 12: print('      ... %d in all' % len(L))
        if near: print('      a little otherwise than in 4:3: ' + '; '.join(near[:6]) + ' ...' * (len(near) > 6))
        bad += len(L)
    return bad
def shares(J): i, n = map(int, os.environ.get('PART', '1/1').split('/')); return J[i - 1::n]
def pool(f, J, init=()):
    with mp.get_context('fork').Pool(int(os.environ.get('JOBS', 6)), begin, init) as p: return list(p.imap_unordered(f, J, 1))
def every():
    S = [int(s, 16) for s in json.load(open(D + 'rooms.json'))]
    with mp.get_context('fork').Pool(int(os.environ.get('JOBS', 6)), maxtasksperchild=1) as p: return [q for o in p.imap(listed, S, 1) for q in o]
def turns(j):
    """he stands; the settings change. Every setting after every other once"""
    s, r, x, y = j; d = DR[0]; f = placed(d, s, r, x, y); order = ['4:3', 'FRAMED 294', 'OPEN 294', 'FRAMED 342', 'FRAMED 294', '4:3', 'FRAMED 342', 'OPEN 294', '4:3', 'OPEN 294', 'FRAMED 294', 'FRAMED 342', '4:3']; o = []
    if not f: return j, None
    d.c('loadstate ' + f); d.c('run 40'); a = look(d)
    for t in range(len(order) * 10): v = frame(d, 0, t); o.append(v['w'])
    if len(set(o)) > 1: return j, None                                                             # he doesn't stand still there in 4:3 either
    d.c('loadstate ' + f); d.c('run 40'); bad = []
    for tag in order:
        setting(d, tag)
        for i in range(10):
            v = frame(d, 0, i)
            if v['w'] != a['w'] or v['g'] != a['g']: bad.append('%s: at %d, on record %d, he stood at %d (%d)' % (tag, v['w'], v['g'], a['w'], a['g'])); break
    return j, bad
def scene(j):
    """a scene of ep_events.py in 4:3 and FRAMED: how far his place and the record of it get apart in it"""
    import ep_same
    d = DR[0]; o = []
    for tag in ('4:3', 'FRAMED 294', 'FRAMED 342'):
        setting(d, tag)
        if not ep_same.begin(d, j): return j[0], None
        a = look(d); m = 0
        for q in j[6]:
            for c in q: d.c(c)
            if not any(c.startswith('run') for c in q): d.c('run 1')
            v = look(d); m = max(m, abs(v['w'] - v['g'])) if v['e'] == 1 == a['e'] and v['room'] == a['room'] and v['st'] == a['st'] and d.u32(STEP) == 3 else m; a = v   # in play: a load wipes him first
        o.append(m)
    return j[0], o
def kept(n): return '%sold/st-%d_%d.state' % (D, RUN, n)                                                # each run its own: two at once took each other's away
def early(j):
    """on the other core: out by a way in FRAMED, a state in the first frames of the new area"""
    n, (s, k, x, y, b, boss, t, to) = j; d = DR[0]; f = kept(n); os.makedirs(D + 'old', exist_ok=True)
    for near in (0, 24, 48):
        d.c('btn 0'); setting(d, 'FRAMED 294'); d.c('loadstate %sstage/%02x.state' % (D, s)); d.c('run 4')
        if not sent(d, s, k, x + (near if b == 0x80 else -near), y, bool(boss)): continue
        for i in range(t + 1500):
            v = frame(d, b, i)
            if v['st'] == s and i > t + 200: break
            if v['st'] != s and v['e'] == 1 and d.u32(STEP) == 3: d.c('btn 0'); d.c('run 12'); d.c('save ' + f); v = look(d); return n, v['w'] - v['g']
    return n, None
def camera(d): w = np.frombuffer(d.rd(0x800F105C, 404), '<u4').copy(); w[[50, 51]] &= 0xFFFF0000; return w.tobytes()    # without its two numbers, which go with the setting (sotn_ws.c, CAM_LIM_AT and CAM_MM_AT)
def fresh():
    """the camera code today's core puts into the game"""
    begin(); d = DR[0]; setting(d, 'FRAMED 294'); d.c('loadstate %sstage/00.state' % D); d.c('run 12'); q = camera(d); d.c('quit'); d.p.wait(); return q
def later(j):
    n, off, now = j; d = DR[0]; f = kept(n); bad = []
    for tag in ('FRAMED 294', 'OPEN 294', '4:3', 'FRAMED 342'):
        setting(d, tag); d.c('loadstate ' + f); L = []
        for i in range(12): d.c('run 1'); L.append(look(d))                                        # a state can be from the middle of one of the game's own frames: its next clamp comes up to 5 of ours later
        a = L[-1]; k = next((i for i, v in enumerate(L) if v['w'] == v['g']), 12); m = (SETS[tag][1] - 256) // 2 if SETS[tag][0] and SETS[tag][1] else 0; m = m if a['wd'] - a['x'] >= 256 + 2 * m and not (a['x'] | a['wd']) & 0x7F else 0
        if camera(d) != now: bad.append(tag + ': not today\'s camera code')
        if k > 6 or max(abs(v['w'] - v['g']) for v in L[k:]) > 3: bad.append('%s: he is at %d, on record %d' % (tag, a['w'], a['g']))
        if not a['x'] + m <= a['sx'] <= a['wd'] - 256 - m: bad.append('%s: the camera at %d, not in %d..%d' % (tag, a['sx'], a['x'] + m, a['wd'] - 256 - m))
    return n, bad
def both(j):
    """the same walk in 4:3 and OPEN on two cores, from a state with the game's own camera code in it: all of the console the same?"""
    s, r, side, x, y, to, at = j; bad = []
    for tag in sys.argv[3:] or ('4:3', 'OPEN 294'):
        H = []
        for d in PAIR:
            d.c('btn 0'); setting(d, tag); d.c('loadstate %sstage/%02x.state' % (D, s)); d.c('run 4'); up = sent(d, s, r, x, y)
            for i in range(90): d.c('btn %x' % BTN[side]); d.c('run 1')
            p = '/dev/shm/%s.st' % own('pb_'); d.c('statebytes ' + p); H.append((up, zlib.crc32(open(p, 'rb').read()))); os.remove(p)
        if H[0] != H[1]: bad.append(tag)
    return j, bad
def pair(cores):
    global PAIR; PAIR = []
    for i, b in enumerate(cores): sotn_warp.B = b; PAIR.append(Drive(own('pair') + '_%d' % i))
if __name__ == '__main__':
    what = sys.argv[1]; t0 = time.time(); bad = 0
    if what in ('doors', 'floors', 'edges'):
        P = every(); J = [q for q in P if (q[5] == 'room' if what != 'edges' else q[5] is None) and (q[2] in ('left', 'right')) == (what != 'floors')]; J = shares(J)
        R = pool(against if what == 'edges' else through, J); print('%s: %d in the tiles, %d walked in 4:3 (to %d he couldn\'t be sent, at the others something is in the way)' % (what, len(J), sum(bool(A and A['4:3']) for j, A in R), sum(not A for j, A in R))); bad = judge(R, what, 69 if what == 'edges' else 0)
    elif what == 'ways':
        J = shares([(int(s, 16), *w) for s, o in json.load(open(D + 'ways.json')).items() for w in o if w[4]] + [(s, r, x, y, BTN[side], 0, 200, side) for s, r, side, x, y, to, at in every() if to == 'exit'])
        R = [((j[0], j[1], '%s to %s' % (j[7] if isinstance(j[7], str) else 'boss', name(A['4:3'][0]['st']) if A and A['4:3'] else '-')), A) for j, A in pool(away, J)]; print('ways: %d, %d walked in 4:3' % (len(J), sum(bool(A and A['4:3']) for j, A in R))); bad = judge(R, what); no = [q for q, A in R if not A or not A['4:3']]
        if no: print('      not walked: ' + ', '.join('%s %s' % (name(*q[:2]), q[2].split()[0]) for q in sorted(no)))
    elif what == 'start':
        A = dict(mp.get_context('fork').Pool(4, begin).imap(opening, SETS)); R = [((0x41, 18, 'the opening run'), A)]; print('start: %d frames, rooms %s; at the end he is at %s' % (len(A['4:3']), [q for q in dict.fromkeys(v['room'] for v in A['4:3'])], {tag: F[-1]['w'] for tag, F in A.items()})); bad = judge(R, what)
        for tag in list(SETS)[1:]: q = [(i, a['w'], b['w'], a['sx'], b['sx']) for i, (a, b) in enumerate(pairs(A['4:3'], A[tag])[0]) if a['w'] != b['w']]; print('      %s: another place in %d frames%s' % (tag, len(q), ', the first: frame %d, 4:3 at %d, here %d (camera %d, %d); the most %d' % (*q[0], max(abs(a[1] - a[2]) for a in q)) if q else ''))
    elif what == 'switch':
        J = []
        for s, o in json.load(open(D + 'rooms.json')).items():
            for r, q in sorted(o.items(), key=lambda t: -t[1][2])[:4]:
                p = [v for v in q[4] if v[2]]
                if q[2] > 1 and p: J += [(int(s, 16), int(r), x, y) for x, y in dict.fromkeys(((p[0][0], p[0][1]), (p[len(p) // 2][0], p[len(p) // 2][1]), (p[-1][0], p[-1][1])))] + [(int(s, 16), int(r), 24, p[0][1])] * (p[0][0] < 256)
        R = pool(turns, shares(J)); n = [r for r in R if r[1] is not None]; no = [r for r in n if r[1]]; bad = len(no); print('switch: %d places he stands still in, 13 settings in a row at each: moved by one at %d' % (len(n), bad)); [print('      %s %d,%d: %s' % (name(*j[:2]), *j[2:], '; '.join(b[:3]))) for j, b in no[:12]]
    elif what == 'scripts':
        S = [int(s, 16) for s in json.load(open(D + 'rooms.json'))]
        with mp.get_context('fork').Pool(int(os.environ.get('JOBS', 6)), maxtasksperchild=1) as p: O = [q for o in p.imap(scripted, S, 1) for q in o]
        if sys.argv[2:] == ['list']: [print('%s, %d,%d/%x: moves %s, his place on the screen %s, from %s' % (name(s, r), x, y, par, b, at, S)) for s, r, x, y, par, b, at, S in O]; sys.exit()
        J = shares([(*q[:7], g, alive) for q in O for g in q[7] for alive in ((False, True) if q[0] == 0xB else (False,))]); R = pool(past, J); print('scripts: %d things in wide rooms, %d walks' % (len(O), len(J))); bad = told(R)
    elif what == 'scenes':
        import ep_events
        S = shares(ep_events.scenes({int(s, 16): {int(i): r for i, r in o.items()} for s, o in json.load(open(D + 'rooms.json')).items()})); R = [(n, x) for n, x in pool(scene, S) if x]; no = [(n, x) for n, x in R if max(x[1:]) > x[0] + 3]; bad = len(no)
        print('scenes: %d; his place and the record of it further apart than in 4:3 in %d; in 4:3 at most %d (%s)' % (len(R), bad, *max((x[0], n) for n, x in R))); [print('      %s: 4:3 %d, FRAMED %d, %d' % (n, *x)) for n, x in no[:12]]
    elif what == 'old':
        J = list(enumerate(shares([(int(s, 16), *w) for s, o in json.load(open(D + 'ways.json')).items() for w in o]))); tag = int(os.environ.get('PART', '1/1').split('/')[0]) * 1000; J = [(tag + i, w) for i, w in J]
        A = {n: q for n, q in pool(early, J, (sys.argv[2],)) if q is not None}; now = mp.get_context('fork').Pool(1).apply(fresh); R = pool(later, [(n, q, now) for n, q in A.items()]); no = [(n, b) for n, b in R if b]; bad = len(no)
        print('old: %d states of the other core just after arriving, in %d of them he was off the record (by %s) | loaded today in four settings: %d wrong' % (len(A), sum(q != 0 for q in A.values()), sorted({abs(q) for q in A.values()}), bad)); [print('      %d: %s' % (n, '; '.join(b[:3]))) for n, b in no[:12]]
    elif what == 'bytes':
        J = shares([q for q in every() if q[5] == 'room' and q[2] in ('left', 'right')])
        with mp.get_context('fork').Pool(int(os.environ.get('JOBS', 6)), pair, ([sys.argv[2], sotn_warp.B],)) as p: R = list(p.imap_unordered(both, J, 1))
        no = [r for r in R if r[1]]; bad = len(no); print('bytes: %d doors, in %s on both cores: the console differs in %d' % (len(R), ' and '.join(sys.argv[3:] or ('4:3', 'OPEN')), bad)); [print('      %s %s: %s' % (name(*j[:2]), j[2], b)) for j, b in no[:12]]
    print('%s %s: %d wrong, %.0f s' % (what, os.environ.get('PART', ''), bad, time.time() - t0)); sys.exit(bad > 0)
