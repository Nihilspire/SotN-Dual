"""The backdrops carried on to the wide picture's edges (0.28, core/ws/sotn_back.c). The game lays its skies, seas, clouds, far walls and shelves only as far as
its own 256 columns need them. Here its display list is read out of RAM after a frame, sotn_back.c (compiled by itself) is asked what it adds to that list, and the two are laid together:
    - what runs right across the game's picture goes on to both edges, at 294 and at 342 wide (STOPS: what rightly ends there, and why);
    - nothing see-through lies twice on one place;
    - what is worked out from the game's numbers (the clouds in perspective; the caverns' wall, water, line and falls; the nave's windows; the pines) is worked out for the game's own picture too, and there
      it is the game's own, piece for piece;
    - the core has sent as many pieces as sotn_back.c gives for that list;
    - in the finished picture no flat strip is left with nothing drawn in it (bare);
    - a layer of tiles that ends with the game's picture goes on as its mirror image, pixel for pixel (mirror);
    - no piece of a backdrop comes in or goes out inside the strips while the camera runs (pops);
    - and none goes missing while the game shakes its picture (shake).
  ep_backs.py rooms [stage:room ...]   every wide room on its highest and lowest screens, the camera at seven places, both ends of the room among them, and at every sixth frame of the way there (also up or down and back
                                       in high rooms): the game moves some finished pieces with the camera; the Outer Walls in rain, clear and in fog
  ep_backs.py bare [stage:room ...]    the same places on two consoles alike but for the colour the game clears its picture with: what differs was never drawn. Flagged: a block of it 30 rows high and more, beside the
                                       game's columns, where the game does draw something once its own picture gets there (W=342: the widest picture)
  ep_backs.py mirror [stage:room ...]  the rooms with such a layer, at the same places: each pixel beyond its end and the one it is the image of, where both are the layer's own (they change when the same frames are drawn without it) and nothing see-through lies over them (the core's labels; sotn_ws.c side_layer)
  ep_backs.py pops [stage:room ...]    every wide room, 3 pixels a frame to the right and back (FAST=8: as fast as he ever goes): pieces of the backdrops that are there in one frame and not in the one before or after,
                                       more than 6 columns of them in the strips (W=342: the widest picture). In two halves side by side
  ep_backs.py shake [stage:room ...]   every wide room, the camera at rest at three places: the same frames without and with the game's own sideways jolt (3 columns to and fro, as when he charges into a wall): in the
                                       strips and at the seam the second is the first, moved (W=342: the widest picture)
  ep_backs.py walk                     the clouds frame by frame while he walks and jumps, and with the screen shaken, sideways and up and down
  ep_backs.py scenes [part of a name]  every boss, spell, form and passage of ep_events.py
  ep_backs.py CORE                     the same places on an older core (0.27's: ~/sotn-work/host_027) and on today's: the console the same to the byte but for the words
                                       of SCENERY and what comes of them in five rooms (SOONER), the picture's own 256 columns the same but for the first forest's trees,
                                       the last (the game's sky ends one short of it) and the few where the game's rows lap over each other (LAPS); beside them something new in
                                       each of the rooms that were asked for, and no thin line with nothing in it left between the two
  ep_backs.py old CORE [stage:room ...]  CONTINUE after an update: a state saved by that older core and one saved by today's at the same place and tick, both loaded in today's: the same picture 1, 3 and 15 frames on,
                                       but for the trees and houses the older one had put in already (SOONER)
Each about half a minute; bare in two halves side by side. ROOMS=FRAMED (bare, mirror, pops, shake, old): with borders, as players have it; OPEN hides least. JOBS=n processes, PART=i/n only the ith of n shares, HOST=folder in ~/sotn-work: another core, BACK=file: another sotn_back.c (a fault has to show), WHY=1: every finding."""
import collections, contextlib, ctypes, multiprocessing as mp, tempfile, time
from ep_things import *
import ep_events, ep_place, ep_same
WIDE = int(os.environ.get('W', 294)); TAG = '%s %d' % (os.environ.get('ROOMS', 'OPEN'), WIDE)
M_S = (19, 43); GB, SIZE, OT, SPRITES = 0x3CB08, 0x177F4, 0x474, (0x117F4, 0x13FF4); FRONT = 0x1B8     # the margins at 294 and 342; g_GpuBuffers, one's size, its ordering table, RenderTilemap's sprites; from slot 0x1B8 on numbers, letters, HUD
ASKED = [(1, r) for r in (1, 2, 3, 4, 7, 13)] + [(0x21, r) for r in (1, 2, 3, 4, 7, 8, 13)] + [(0x41, 0), (0x41, 18), (7, 0), (0x27, 0), (0x27, 18)] + [(6, r) for r in (0, 1, 2, 3, 5)]
CLOUDS = {6: (0x1C, 0x18, 0x1C), 0x19: (0x1C, 0x18, 0x1C), 0x26: (0x1C, 0x18, 0x1C), 0x3B: (0x1C, 0x18, 0x1C), 0xB: (0x18, 0x1C), 0x2B: (0x18, 0x1C), 0x1F: (0x1C, 0x18)}                  # the stages with clouds in perspective: each layer's slot
STOPS = {((2, 0x22), (0x20,)): "the Libraries' far shelves: there are sixteen, and the widest picture sees past them",
         ((3, 0x23), (0x9F,)): "the lava's far edge: it ends short of the PS1's picture too, behind a bridge",
         ((6, 0x26), (0x54,)): "the nave's vault: what is behind it is the colour the game clears its picture with",
         ((0x2D,), (0x16,)): 'a corner of the Reverse Clock Tower\'s sky, bent by the game itself',
         ((0x41,), (0x39,)): 'the bushes by the gate: painted no further',
         ((0x41,), (0xBF, 0xC0)): 'the big trees in front of the first forest, gaps between them; the drawbridge',
         ((5, 0x25), (0xC0,), (0x3F,)): 'the torches\' halos: round, each about its own torch',
         ((0x29,), (0x88,), (0x3D,)): 'a row of octopuses',
         ((0x1F,), (0x6C,)): 'the room that falls to pieces as Dracula changes: the game\'s photograph of its own picture',
         ((0x1F,), (3,)): 'the tunnel behind Dracula\'s second form: the game works out only the walls it sees itself; FRAMED covers the rest'}   # (stages, slots[, commands]): what rightly ends beside the game's picture

# ---------------------------------------------------------------- sotn_back.c by itself, over a copy of the console's RAM
SRC = '''
#include "%s"
#include "gte_divider.c"
psxRegisters psxRegs; static unsigned char ram[0x200000];
unsigned char *t_ram(void) { psxRegs.ptrs.psxM = (void *)ram; return ram; }
int t_list(uint32_t ot, int margin) { const struct sotn_back *b; return sotn_back_list(ot, margin, &b); }
int t_get(int i, int32_t *o, uint32_t *w) { o[0] = add_seq[i]; o[1] = adds[i].lo; o[2] = adds[i].hi; o[3] = adds[i].at; o[4] = adds[i].slot; memcpy(w, adds[i].w, adds[i].n * 4); return adds[i].n; }
/* the clouds of a layer as the game's own picture has them; -1: no such layer */
int t_own(int layer, uint32_t *w, int max)
{
  int i; stage = r32(A_STAGE); m = 19; shake_x = r32(A_SHAKE); shake_y = r32(A_SHAKE + 4);
  for (i = 0; i < (int)(sizeof cloud / sizeof *cloud); i++) if (cloud[i].stage == stage) {
    uint32_t e = thing(cloud[i].code);
    return !e || layer >= cloud[i].layers ? -1 : cloud[i].ahead == 96 && layer == 2 && r16(e + 0x30) ? 0 : cloud_layer(&cloud[i], e, layer, -1024, 1024, 1, w, max);
  }
  return -1;
}
/* the same of the caverns' things and of Scylla's, all there are of a kind: 0 the far wall, 1 the line, 2 the water, 3 the falls; 4: the nave's windows that the game cuts into parts; 5: the forest's pines. -1: none here */
int t_worked(int what, uint32_t *w, int max)
{
  int i, n = -1; uint32_t e = 0, p; stage = r32(A_STAGE); m = 19; shake_x = r32(A_SHAKE); shake_y = r32(A_SHAKE + 4);
  if (what == 4) {
    if ((stage != 6 && stage != 0x26) || !(e = thing(stage == 6 ? 0x801D97D0u : 0x801B2C28u))) return -1;
    for (n = i = 0, p = first_prim(e); p && i < 12; p = next_prim(p), i++) if (HIDDEN(p) && rs16(p + 20) >= 0 && rs16(p + 8) <= 256) n += window(p, i < 6, PARTS(i), w + n);
    return n;
  }
  if (what == 5) {
    for (; stage == 0x41 && (e = next_thing(e, 0x801BCE08u)); ) for (i = 0, n = n < 0 ? 0 : n; i < 2; i++) n += pines(e, i, 2, w + n, max - n);
    return n;
  }
  for (i = 0; i < 3; i++) if (cave[i].stage == stage) {
    const struct cave *c = &cave[i]; uint32_t code = what == 0 ? c->wall : what == 1 ? c->line : what == 2 ? c->water : c->fall;
    while (code && (e = next_thing(e, code))) {
      n = n < 0 ? 0 : n;
      n += what == 0 ? wall(c, e, -CUT, 256 + CUT, w + n, max - n) : what == 1 ? line(c, e, -CUT, 256 + CUT, w + n, max - n) : what == 2 ? water(c, e, -CUT, 256 + CUT, w + n, max - n) : falls(c, e, 1, -99, 999, w + n, max - n);
    }
  }
  return n;
}
'''
def module():
    third = W + '/third_party/pcsx_rearmed'
    with tempfile.TemporaryDirectory() as t:
        open(t + '/t.c', 'w').write(SRC % os.environ.get('BACK', ROOT + '/core/ws/sotn_back.c')); inc = [ROOT + '/core/inc', ROOT + '/core/ws', third + '/include', third + '/libpcsxcore', third + '/plugins/gpulib']
        subprocess.run(['gcc', '-shared', '-fPIC', '-O2', '-w', '-DHAVE_LIBRETRO', '-DNO_FRONTEND', '-DREARMED', '-DDRC_DISABLE', *('-I' + i for i in inc), t + '/t.c', '-o', t + '/t.so'], check=True); L = ctypes.CDLL(t + '/t.so')
    L.t_ram.restype = ctypes.POINTER(ctypes.c_ubyte * 0x200000); return L
def ram(d): t = '/dev/shm/%s.ram' % own('pl_'); d.c('dumpram ' + t); b = open(t, 'rb').read(); os.remove(t); return b
def u32(M, a): return struct.unpack_from('<I', M, a & 0x1FFFFF)[0]
def current(M): return GB + ((u32(M, 0x6C37C) & 0x1FFFFF) >= GB + SIZE) * SIZE + OT                       # the ordering table of g_CurrentBuffer: the things' numbers in RAM belong to its list
def chain(M):
    """the current list, node by node as sotn_back.c counts them: (number, slot, place in RAM, words, the E1 word in force)"""
    a = base = current(M); slot = 0; e1 = 0
    for n in range(20000):
        tag = u32(M, a); w = struct.unpack_from('<%dI' % (tag >> 24), M, a + 4)
        if base <= a < base + 0x800: slot = (a - base) >> 2
        yield n, slot, a, w, e1
        if w and w[0] >> 24 == 0xE1: e1 = w[0]
        if tag & 0x800000: return
        a = tag & 0x1FFFFF
def packets(w):
    """the words of several packets one by one"""
    i = 0
    while i < len(w):
        c = w[i] >> 24; n = (4 if c & 8 else 3) * (1 + (c >> 2 & 1) + (c >> 4 & 1)) + (not c & 16) if 0x20 <= c < 0x40 else 4 if 0x50 <= c < 0x54 else 2 + (c >> 2 & 1) + (not c >> 3 & 3) if 0x60 <= c < 0x80 else 1
        yield w[i:i + n]; i += n
XY = lambda v: struct.unpack('<hh', struct.pack('<I', v))
def shape(w, e1=0):
    """(command, corners, its places in the texture, palette, page) of a polygon, a sprite or a line; None: anything else"""
    c = w[0] >> 24; t = c >> 2 & 1
    if 0x20 <= c < 0x40: g = c >> 4 & 1; k = 1 + t + g; n = 4 if c & 8 else 3; return (c, [XY(w[1 + i * k]) for i in range(n)], [w[2 + i * k] & 0xFFFF for i in range(n)] if t else None, w[2] >> 16 if t else None, w[2 + k] >> 16 & 0x1FF if t else None)
    if 0x50 <= c < 0x54: return c, [XY(w[1]), XY(w[3])], None, None, None
    if 0x60 <= c < 0x80: x, y = XY(w[1]); z = c >> 3 & 3; W_, H = ((1, 1), (8, 8), (16, 16))[z - 1] if z else (w[2 + t] & 0x3FF, w[2 + t] >> 16 & 0x1FF); return c, [(x, y), (x + W_, y), (x, y + H), (x + W_, y + H)], [w[2] & 0xFFFF] if t else None, w[2] >> 16 if t else None, e1 & 0x1FF if t else None
class List:
    """a frame's list as the console's RAM has it, and what sotn_back.c adds to it at a margin"""
    def __init__(self, M): self.M = M; self.N = list(chain(M)); L.t_ram(); RAM_[:] = np.frombuffer(M, np.uint8)
    def adds(self, m):
        """[(number of the packet it goes before, slot, E1, first column, last column + 1, [its packets])]"""
        o = []
        for i in range(L.t_list(current(self.M), m)): n = L.t_get(i, HEAD, BUF); q = self.N[HEAD[0] - 1]; o.append((HEAD[0], HEAD[4], q[3][0] if q[3] and q[3][0] >> 24 == 0xE1 else q[4], HEAD[1], HEAD[2], list(packets(list(BUF[:n])))))
        return o
    def own(self): return ((s, a, w, e1) for n, s, a, w, e1 in self.N if w and s < FRONT and not SPRITES[0] <= a - current(self.M) + OT < SPRITES[1])
    def clouds(self):
        """the pieces of cloud only the game has, those only worked out, and how many it has"""
        s = self.M[0x974A0]; G = collections.Counter((k, *still(w)) for k, a, w, e in self.own() if k in (0x18, 0x1C) and w[0] >> 24 in (0x3C, 0x3E) and w[5] >> 16 != 0x16); C = collections.Counter()   # page 0x16: the tunnel's far pieces
        for i, k in enumerate(CLOUDS[s]):
            n = L.t_own(i, BUF, 8192)
            for q in range(0, max(n, 0), 12): C[(k, *still(BUF[q:q + 12]))] += 1
        near = lambda D: sum(n for q, n in D.items() if min(XY(q[2])[1], XY(q[8])[1]) < 240 and max(XY(q[2])[1], XY(q[8])[1]) > 0)
        return near(G - C), near(C - G), sum(G.values())
    def worked(self, before=None):
        """the caverns' things and the nave's near windows: [(what, how many the game has, how many only it has, how many are only worked out)]. before: the RAM a tick ago"""
        o = []; G = collections.defaultdict(collections.Counter); sx = s16(self.M, 0x7308E); water = 0x9B if self.M[0x974A0] == 0x1B else 0x9D
        for i, (what, slot, cmd) in enumerate((('the far wall', 0x18, 0x3C), ('the line on the water', water + 1, 0x3F), ('the water', water, 0x62), ('the falls', 0xC0, 0x3F), ('the windows', 0x56, None), ('the pines', None, 0x3C))):
            n = L.t_worked(i, BUF, 8192)
            if n < 0: continue
            if i == 4: f = lambda w: tuple(v & 0xFFFF if j in (1, 4, 7, 10) else v for j, v in enumerate(still(w)))                  # but for the cuts' heights: those to within a row, below
            else: f = still
            some = lambda w: (w[2] & 0x3FF and w[2] >> 16) if len(w) == 3 else XY(w[1])[0] != XY(w[4])[0] and XY(w[4])[1] != XY(w[7])[1]                                        # the game also sends pieces of no width or no height
            own_ = [w for k, a, w, e in self.own() if (k == slot if slot else 0x3A <= k <= 0x3F and w[5] >> 16 in (0x0E, 0x0F)) and (w[0] >> 24 == cmd if cmd else w[0] >> 24 in (0x3C, 0x3E) and w[5] >> 16 in (0x0F, 0x2F)) and some(w)]; C = [w for w in packets(list(BUF[:n])) if some(w)]
            if i == 5:                                                                                 # each to within a column: where in its step the camera was as a tree was made, nothing says
                if own_ and not C: o.append(('a forest he came to from its far end, its pines not where their list says', len(own_), 0, 0)); continue
                bare_ = lambda w: tuple(v >> 16 if j in (1, 4, 7, 10) else v for j, v in enumerate(still(w))); H = collections.defaultdict(list); [H[bare_(w)].append(XY(w[1])[0]) for w in C]; more = 0
                for w in own_: q = [x for x in H[bare_(w)] if abs(x - XY(w[1])[0]) <= 1]; more += not q; q and H[bare_(w)].remove(q[0])
                o.append((what, len(C), more, sum(map(len, H.values())))); continue
            if i == 0 and sx < 96: g = lambda w: XY(w[1])[0] > -14; own_, C = [w for w in own_ if g(w)], [w for w in C if g(w)]                # near the room's left end the game's own begins with columns of another picture
            A, B_ = collections.Counter(f(w) for w in own_), collections.Counter(f(w) for w in C)
            if i == 1 and A != B_ and before:                                                          # where a fall meets the water the game sets the line's table anew, later in the tick than the line is laid
                t = LINES[self.M[0x974A0]]; now = RAM_[t:t + 400].copy(); RAM_[t:t + 400] = np.frombuffer(before[t:t + 400], np.uint8); B_ = collections.Counter(f(w) for w in packets(list(BUF[:L.t_worked(i, BUF, 8192)])) if some(w)); RAM_[t:t + 400] = now
            more, less = sum((A - B_).values()) if i != 4 else 0, sum((B_ - A).values())               # the farther windows are not cut: the game has more of them
            if i == 4 and not less:
                H = collections.defaultdict(list); [H[f(w)].append(w) for w in own_]
                less = sum(min(max(abs(XY(v[j])[1] - XY(w[j])[1]) for j in (1, 4, 7, 10)) for v in H[f(w)]) > 1 for w in C)
            o.append((what, len(C), more, less))
        return o
LINES = {9: 0x181150, 0x29: 0x181094, 0x1B: 0x180830}
def went(M):
    """how far the camera has gone sideways in this tick (sotn_back.c went)"""
    s = s16(M, 0x7308E) - struct.unpack_from('<i', M, 0x1375AC)[0]; return s if s == -struct.unpack_from('<i', M, 0x1375B4)[0] else 0
def still(w): return tuple(v & (0xFFFFFF if i in (3, 6, 9) else 0xFFFF if i in (8, 11) else 0xFFFFFFFF) for i, v in enumerate(w))          # without the bytes the console doesn't look at
def fill(C, p, lo, hi):
    """a polygon's pixels between two columns, as rows of the picture C, column -128 its first; the console draws none more than 1023 wide or 511 high"""
    for q in ((p[0], p[1], p[2]), (p[1], p[2], p[3])) if len(p) == 4 else (p,):
        X, Y = [v[0] for v in q], [v[1] for v in q]
        if max(X) - min(X) > 1023 or max(Y) - min(Y) > 511: continue
        y = np.arange(max(20, min(Y)), min(227, max(Y)))
        if not len(y): continue
        l, r = np.full(len(y), 9999.), np.full(len(y), -9999.)
        for (x0, y0), (x1, y1) in ((q[0], q[1]), (q[1], q[2]), (q[2], q[0])):
            if y0 == y1: continue
            on = (y >= min(y0, y1)) & (y <= max(y0, y1)); x = x0 + (y - y0) * (x1 - x0) / (y1 - y0); l = np.where(on, np.minimum(l, x), l); r = np.where(on, np.maximum(r, x), r)
        for i, u, v in zip(y, np.clip(np.floor(l + .01), lo, hi).astype(int), np.clip(np.ceil(r - .01), lo, hi).astype(int)):
            if v > u: C[i, u + 128:v + 128] = True
def open_to(M):
    """the columns, -128 to 383, that lie in the room, and of them those where the Outer Wall's sky is open: from x0 on, and a window of 32 (sotn-decomp st/no1/unk_36490.c)"""
    x = np.arange(-128, 384); sx, sy = s16(M, 0x7308E), s16(M, 0x73092); room = (x >= -sx) & (x < (u32(M, 0x730A4) << 8) - sx); sky = room
    e = [a for a in range(0x733D8 + 0xBC * 64, 0x733D8 + 0xBC * 256, 0xBC) if M[0x974A0] == 1 and u32(M, a + 0x28) == 0x801B6490]
    if e:
        i = s16(M, e[0] + 0x30); x0, x1 = s16(M, 0x180ED4 + 4 * i), s16(M, 0x180ED6 + 4 * i)
        if i == 4: x0 += (0x50 if sy < 0x260 else 0) + (0x10 if sy < 0x80 else 0); x1 = 0x7000 if sy > 0x190 else x1
        if i == 2 and sy > 0x1B0: x0 -= 0x210; x1 = 0x7000
        at = sx - went(M); sky = room & ((x >= x0 - at) | (x >= x1 - at) & (x < x1 - at + 32))                # laid before the camera moved
    return room, sky
def missing(T, m):
    """groups of like primitives that cover every column of the game's picture and then stop, at its edge or in the strip beside it: [(slot, command, page, palette, rows short on the left, on the right)]"""
    G = {}; o = []; room, sky = open_to(T.M); s0 = T.M[0x974A0]
    def lay(s, w, e1, lo, hi):
        q = shape(w, e1)
        if q and q[0] & 4 and s != 0xB0 and not (s0 in CLOUDS and s in (0x18, 0x1C)): G.setdefault((s, q[0], q[4], q[3]), []).append((q[1], lo, hi))            # the clouds have a check of their own; 0xB0 is the trail of the sword that follows him
    for s, a, w, e1 in T.own(): lay(s, w, e1, -128, 384)
    for n, s, e1, lo, hi, P in T.adds(m):
        for w in P: lay(s, w, e1, lo, hi)
    for k, Q in G.items():
        if min(p[0] for q in Q for p in q[0]) > 0 or max(p[0] for q in Q for p in q[0]) < 255: continue
        C = np.zeros((227, 512), bool); [fill(C, *q) for q in Q]; across = C[:, 128:383].all(1); U = C | ~(sky if s0 == 1 and k[0] in (0x40, 0x42, 0x46) else room)
        l = across & ~U[:, 128 - m:128].all(1); r = across & ~U[:, 384:384 + m].all(1)
        if l.sum() >= 3 or r.sum() >= 3: o.append((*k, int(l.sum()), int(r.sum())))
    return o
def twice(T, m):
    """see-through pieces that lie on one place twice, or a see-through layer of ours over the game's own of the same kind: [(why, slot, piece)]"""
    f = lambda q: (q[0], tuple(q[1]), tuple(q[2] or ()), q[3], q[4]); own = {f(q) for s, a, w, e1 in T.own() if w[0] >> 25 & 1 for q in [shape(w, e1)] if q}; C = collections.Counter(); o = []
    for n, s, e1, lo, hi, P in T.adds(m):
        for w in P:
            q = shape(w, e1)
            if q and q[0] & 2:
                k = f(q); C[lo < 0, k] += 1
                if k in own and max(p[0] for p in q[1]) > -m and min(p[0] for p in q[1]) < 256 + m: o.append(('there already', s, k))
    G = {}; s0 = T.M[0x974A0]
    def lay(ours, s, w, e1, lo, hi):
        q = shape(w, e1)
        if q and q[0] & 2 and q[0] >= 0x20 and not 0x50 <= q[0] < 0x54 and not (s0 in CLOUDS and s in (0x18, 0x1C)): G.setdefault((s, q[0] & ~1, q[4], q[3]), ([], []))[ours].append((q[1], lo, hi))
    for s, a, w, e1 in T.own(): lay(0, s, w, e1, -128, 384)
    for n, s, e1, lo, hi, P in T.adds(m):
        for w in P: lay(1, s, w, e1, lo, hi)
    for (s, c, page, pal), (own_, ours) in G.items():
        if not own_ or not ours: continue
        def all_(Q):
            N = np.zeros((227, 512), np.uint8)
            for q in Q: C = np.zeros((227, 512), bool); fill(C, *q); N += C
            return N
        a, b = all_(own_), all_(ours)
        if (a[:, 128:384] > 1).any(): continue                                                         # it lies over itself in the game's own picture: so it is
        both = (a > 0) & (b > 0); both[:, 128:384] = False
        if (both.sum(1) >= 3).sum() >= 8: x = np.flatnonzero(both.any(0)) - 128; o.append(('over the game\'s own of its kind on columns %d to %d' % (x[0], x[-1]), s, '%02x of page %s' % (c, page)))
    return o + [('added twice', 0, k[1]) for k, n in C.items() if n > 1]
def sent(d):
    """how many pieces the core has added to the last list (its own line in "diag")"""
    d.p.stdin.write('diag\n'); d.p.stdin.flush(); n = None
    while True:
        l = d.p.stdout.readline()
        if not l or l.startswith('<<end>>'): return n
        if 'backdrops ' in l: n = int(l.split('backdrops ')[1].split(',')[0])
def checked(d, m=19):
    """a frame's list the core has seen whole: after some frames the console is in the middle of the next"""
    for i in range(12):
        T = List(ram(d)); n = sent(d)
        if n is None or n == len(T.adds(m)): return T, n
        d.c('run 1')
    return T, n
def lead(d, X, y, goal, see=None, down=None):
    """he, held in the air, to that place in the room, and there until the camera is at rest: over frames in which the game's clock goes on. Just after a room is made it stands still for some, and the console is in the middle of the next picture.
    see: called after each frame in which the camera has moved, with how far. down: he begins at that height and goes to y"""
    a = d.rd(0x8007308C, 8); was = b''; still_ = t = 0; to = y; y = to if down is None else down
    for i in range(1400):
        y += max(-8, min(8, to - y)); X += max(-8, min(8, goal - X)); many(d, 'btn 0', 'write 800973F0 ' + hexed('<ii', X, y), 'write 800733DA ' + hexed('<h', X - s16(a, 2)), 'write 800733DE ' + hexed('<h', y - s16(a, 6)), 'write 800733E0 ' + '00' * 8, 'run 1'); o = a; a = d.rd(0x8007308C, 8)
        if see and (o[2:4], o[6:8]) != (a[2:4], a[6:8]): see(max(abs(s16(a, k) - s16(o, k)) for k in (2, 6)))
        t0, t = t, d.u32(0x8003C998); still_ = still_ + (t != t0) if a == was and X == goal and y == to else 0; was = a
        if still_ >= 3 or i > 1300: break
    return X
def weather(d, w):
    """the Outer Walls' (0 rain, 1 clear, 2 fog): the game's own word for it, before each frame. None: as it comes"""
    f = type(d).c
    def c(s, *a):
        if w is not None and s.startswith('run'): f(d, 'write 8003BDFF %02x' % w)
        return f(d, s, *a)
    d.c = c
def stops(s, r, k): return next((v for q, v in STOPS.items() if s in q[0] and k[0] in q[1] and (len(q) < 3 or k[1] in q[2])), None)

# ---------------------------------------------------------------- the parts
ROOM = 0x800730B0                                                                                      # where the room lies on the map: another one, and he has gone through a door
def places(wide): return sorted({40, 148, wide // 4, wide // 2, 3 * wide // 4, wide - 148, wide - 40})
def room(j):
    s, r, wide, x, y, w = j; d = ep_place.DR[0]; o = collections.Counter(); bad = []; weather(d, w)
    if not placed(d, s, r, x, y, tag='OPEN 294'): return j, None
    d.w32(0x80097418, 1); X = x; here = d.rd(ROOM, 8); q = d.rd(d.u32(ROOMS) + r * 8, 4); high = (q[3] - q[1] + 1) * 256; off = y + 96 if y < 104 else y - 96; before = None; i = 0; found = []; kind = lambda q: re.sub(r' palette \w+|(?<!\w)\d+ (?!wide)', '', q.split(': stops')[0].split(' on columns')[0])
    def see(step):
        """the camera moves: every sixth such frame is looked at, with the RAM of the one before. What is found has to be there in the next frame too: now and then a dump falls into the middle of the next list"""
        nonlocal before, i, found
        i += 1; last, found = found, []
        if i % 6 == 5: before = ram(d)
        if (i % 6 and not last) or step > 8 or d.u32(STEP) != 3 or d.rd(ROOM, 8) != here: return     # further than 8 in a frame the camera goes only when he is set down somewhere
        M = ram(d); T = List(M); n = sent(d); Q = []
        if n is not None and n != len(T.adds(19)): o['looks in motion at the middle of the next frame'] += 1; return
        o['looks in motion'] += 1; judge(T, s, r, 'in motion, the camera at %d, %d' % (s16(M, 0x7308E), s16(M, 0x73092)), o, Q, before); before = M
        if last: K = {kind(q) for q, at in Q}; two = [q for q in last if kind(q[0]) in K]; bad.extend(two); o['findings in one frame only'] += len(last) - len(two)
        else: found = Q
    for goal in sorted(places(wide), key=lambda g: abs(g - x)):
        X = lead(d, X, y, goal, see); v = look(d)
        if v['st'] != s or d.u32(STEP) != 3 or d.rd(ROOM, 8) != here: break
        T, n = checked(d); o['looks'] += 1; o['pieces sent'] += n or 0
        if n is not None and n != len(T.adds(19)): bad.append(('the core has sent %d pieces, not %d' % (n, len(T.adds(19))), goal))
        judge(T, s, r, goal, o, bad)
        if high > 256: lead(d, X, off, goal, see, y); lead(d, X, y, goal, see, off)                    # up or down and back, where the camera goes with him
    cut = o['looks in motion at the middle of the next frame']                                       # in the rooms where the game is slow, every second or third
    if cut > 5 and cut > 3 * o['looks in motion']: bad.append(('the core sends otherwise than sotn_back.c gives, in %d of %d looks in motion' % (cut, cut + o['looks in motion']), 0))
    return j, (o, bad)
def judge(T, s, r, at, o, bad, before=None):
    for m in M_S:
        for k in missing(T, m):
            v = stops(s, r, k)
            if v: o[v] += 1
            else: bad.append(('%d wide, slot %x, %02x of page %s palette %s: stops on %d rows left, %d right' % (256 + 2 * m, k[0], k[1], *('-' if q is None else '%x' % q for q in k[2:4]), *k[4:]), at))
        bad += [('%d wide, %s, slot %x: %s' % (256 + 2 * m, *q), at) for q in twice(T, m)]
    if s in CLOUDS:
        a, b, n = T.clouds(); o['looks with clouds'] += n > 0
        if n and (a or b): bad.append(('clouds: %d only the game has, %d only worked out' % (a, b), at))
    for what, n, a, b in T.worked(before):
        o['pieces of %s' % what] += n
        if a or b: bad.append(('%s: %d only the game has, %d only worked out' % (what, a, b), at))
def scene(j):
    d = ep_same.DRS[0]; o = collections.Counter(); bad = []; near = j[0] in ('boss Hippogryph', 'boss Medusa', 'boss Cerberus')
    if not ep_same.begin(d, j): return j, None
    late = None
    for i, c in enumerate(j[6]):
        for q in c: d.c(q)
        d.c('run 1')
        if late:                                                                                       # where the game is busy (the first forest) its list is drawn in the next frame
            M, k, at = late; late = None
            if sent(d) == k: o['looks'] += 1; o['lists drawn a frame later'] += 1; judge(List(M), M[0x974A0], u32(M, 0x3C9A4), at, o, bad)
            else: o['frames that end in the middle of the next one\'s things'] += 1
        if i % (3 if near else 9): continue
        M = ram(d)
        if u32(M, 0x3C734) != 2 or u32(M, STEP) > 4: continue
        T = List(M); n = sent(d); k = len(T.adds(19))
        if n is not None and n != k: late = M, k, i; continue
        o['looks'] += 1; judge(T, M[0x974A0], u32(M, 0x3C9A4), i, o, bad)
    cut = o['frames that end in the middle of the next one\'s things']
    if cut > 2 and 3 * cut > cut + o['looks']: bad.append(('the core sends otherwise than sotn_back.c gives, in %d of %d frames' % (cut, cut + o['looks']), 0))
    G = collections.defaultdict(set); [G[q.split(': stops')[0]].add(i) for q, i in bad if ': stops' in q]; step = 3 if near else 9; gone = set()
    for q, v in G.items():                                                                             # a backdrop stays; a spell's flash that grows past the picture is over in less than half a second
        if not any(all(i + k in v for k in range(0, 28, step)) for i in v): gone.add(q); o['flashes'] += 1
    return j, (o, [(q, i) for q, i in bad if q.split(': stops')[0] not in gone])
JOLT, JOLTS = 0x801379AC, 0x800A3194                                                                   # the engine's shaking (dra func_80102CD8): its kind and how far it is, then the pattern it follows; the patterns, by kind
def jolt(d, kind):
    """the game's own: 2 goes sideways, 3 columns to and fro for 12 frames, 4 the same up and down. Written into the shake itself (0x8006C39C) it comes too late: the packets have the one before"""
    many(d, 'write %08x %s' % (JOLT + 4, hexed('<I', d.u32(JOLTS + 4 * kind))), 'write %08x %s' % (JOLT, hexed('<hh', kind, 0)))
def stroll(j):
    s, r, wide, x, y, w = j; d = ep_place.DR[0]; o = collections.Counter(); bad = []; weather(d, None)
    if not placed(d, s, r, x, y, tag='OPEN 294'): return j, None
    d.w32(0x80097418, 1); lead(d, x, y, wide // 2); was = clock = None; jolts = []
    for btn, shake in ((0x80, 0), (0x40, 0), (0x81, 0), (0x41, 0), (0x80, 1)):
        Q = {}
        for i in range(44):
            if shake and not i % 14: jolt(d, (2, 4)[i // 14 % 2])
            d.c('btn %x' % btn); d.c('run 1'); M = ram(d)
            if M[0x974A0] != s: break
            T = List(M); a, b, n = T.clouds(); at = struct.unpack_from('<hxxh', M, 0x7308E)
            for q in jolts[-3:][::-1] if shake else ():                                                # in a slow frame the list is still the one before, made with that frame's shake
                if n and (a or b): RAM_[0x6C39C:0x6C3A4] = np.frombuffer(q, np.uint8); a, b, n = T.clouds()
            if u32(M, 0x3C998) != clock: jolts.append(M[0x6C39C:0x6C3A4]); clock = u32(M, 0x3C998)     # the game's own clock: it stands still for some frames now and then
            if not a and not b and not n: o['frames without clouds'] += 1
            elif not n: o['frames without a list'] += 1
            elif a or b: Q[i] = 'clouds: %d only the game has, %d only worked out, %s' % (a, b, 'shaken' if shake else 'camera at %d, %d' % at)
            else: o['frames, shaken' if shake else 'frames, the camera moving' if was not in (None, at) else 'frames, the camera still'] += 1
            was = at
        two = [i for i in Q if i - 1 in Q or i + 1 in Q]; o['looks off in one frame only: the console in the middle of the next'] += len(Q) - len(two); bad += [(Q[i], i) for i in two]
    d.c('btn 0'); return j, (o, bad)
def pic(d): f = '/dev/shm/%s.ppm' % own('pl_'); d.c('shot ' + f); b = open(f, 'rb').read(); os.remove(f); a, w, h = b.split(b'\n', 1)[0].split()[:3]; w, h = int(w), int(h); return np.frombuffer(b, np.uint8, w * h * 3, len(b) - w * h * 3).reshape(h, w, 3).astype(int)
def console(d, but=()):
    f = '/dev/shm/%s.st' % own('pl_'); d.c('statebytes ' + f); b = bytearray(open(f, 'rb').read()); os.remove(f)
    if but:
        at = b.find(ram(d)[0x10000:0x11000]) - 0x10000; assert at >= 0
        for a in but: b[at + (a & 0x1FFFFF):at + (a & 0x1FFFFF) + 4] = bytes(4)
    return b
# the words of the game's code that sotn_ws.c scenery_set moves with the picture's width, by stage; and the rooms where trees and houses are therefore made sooner than by 0.27
SCENERY = {0x41: [a + k for a, b in ((0x801BCAA4, 0x4C), (0x801BCD6C, 0x44), (0x801BD66C, 0x44)) for k in (0, b, b + 4)], 4: [0x801B4B80], 0x24: [0x801B3750], 0x12: [0x801A3040]}
SOONER = {(0x41, 18): 'trees', (4, 8): 'houses', (0x24, 8): 'houses', (0x12, 0): 'houses', (0x12, 1): 'houses'}
# where the pieces of a row lap over each other the one that is added goes on into the game's own picture: so many columns on the left, on the right
LAPS = {(s, r): (8, 0) for s in (4, 0x24) for r in (2, 4)} | {(0, 8): (0, 2), (0x20, 8): (0, 2)}
def seam(h, g, m):
    """upright gaps, up to 12 columns wide, where the game's own picture and the strips meet: h (what nothing was drawn on) has something on both sides of them, and g, the older picture's, nothing beyond them either: [(side, first column, last, rows)]"""
    o = collections.Counter()
    for side, lo, hi in (('left', -10, 14), ('right', 242, 266)):
        for y in range(45 if side == 'left' else 0, h.shape[0]):
            e = np.flatnonzero(np.diff(np.pad(h[y, lo + m:hi + m], 1).astype(int))) + lo
            for a, b in zip(e[::2], e[1::2]):
                if a > lo and b < hi and b - a <= 12 and (a <= 8 and b >= 0 if side == 'left' else a <= 256 and b >= 248) and g[y, (a - 1 if side == 'left' else b) + m]: o[side, int(a), int(b) - 1] += 1
    return [(*k, n) for k, n in o.items() if n >= 10]                                                  # fewer rows: the ragged edge of a cloud
def older(j):
    s, r, wide, x, y, w = j; o = collections.Counter(); bad = []; D_ = ep_place.DR
    for d in D_:
        weather(d, w)
        if not placed(d, s, r, x, y, tag='OPEN 294'): return j, None
        d.w32(0x80097418, 1)
    X = x
    for goal in sorted(places(wide), key=lambda g: abs(g - x)):
        X = [lead(d, X, y, goal) for d in D_][0]; v = look(D_[1])
        if v['st'] != s or D_[1].u32(STEP) != 3: break
        for d in D_: paint(d, 'f800f8'); d.c('run 2')
        a, b = (pic(d) for d in D_); o['looks'] += 1; k = a.shape == b.shape and (a != b).any(2); m = b.shape[1] - 256 >> 1
        if console(D_[0], SCENERY.get(s, ())) != console(D_[1], SCENERY.get(s, ())):
            if (s, r) in SOONER: o['looks where the console has %s that 0.27 had not made yet' % SOONER[s, r]] += 1
            else: bad.append(('the console is not the same', goal))
        if k is not False and SOONER.get((s, r)) == 'trees': o['looks at the first forest: its trees stand where their list says, so the game\'s own columns differ'] += k[:, m:m + 255].any(); k[:, m:m + 256] = 0
        if k is not False and (s, r) in LAPS: l, e = LAPS[s, r]; o['pixels of the game\'s own columns that a lapping row goes on into'] += int(k[:, m:m + l].sum() + k[:, m + 256 - e:m + 256].sum()); k[:, m:m + l] = k[:, m + 256 - e:m + 256] = 0
        if k is not False and (s, r) not in BARE: bad += [('a thin line with nothing in it on the %s: columns %d to %d, %d rows' % q, goal) for q in seam((b == (248, 0, 248)).all(2), (a == (248, 0, 248)).all(2), m)]
        if k is False or k[:, m:m + 255].any(): bad.append(('the game\'s own columns: %s' % ('another size' if k is False else '%d pixels' % k[:, m:m + 255].sum()), goal)); continue
        o['pixels new on the left'] += int(k[:, :m].sum()); o['pixels new on the right'] += int(k[:, m + 256:].sum())
    return j, (o, bad)
def updated(j):
    s, r, wide, x, y, w = j; o = collections.Counter(); bad = []; D_ = ep_place.DR; t = D_[1]; S = ['/dev/shm/%s.st%d' % (own('pl_'), i) for i in (0, 1)]; at = lambda d: (d.u32(0x8003C998), d.rd(0x8007308C, 8), d.rd(ROOM, 8))
    for d in D_:
        weather(d, w)
        if not placed(d, s, r, x, y, tag=TAG): return j, None
        d.w32(0x80097418, 1)
    X = x
    for goal in sorted({148, wide // 2, wide - 148}, key=lambda g: abs(g - x)):
        X = [lead(d, X, y, goal) for d in D_][0]; P = []
        for d, f in zip(D_, S): d.c('run 2'); d.c('save ' + f)
        if look(t)['st'] != s or t.u32(STEP) != 3: break
        if at(D_[0]) != at(t): o['places the two reach a tick apart'] += 1; continue
        for f in S:
            was = pic(t); t.c('loadstate ' + f); P.append([])
            for n in (1, 2, 12): t.c('run %d' % n); a = pic(t); P[-1].append((a, at(t), a.shape == was.shape and (a == was).all()))
        for n, (a, p, i), (b, q, k) in zip((1, 3, 15), *P):
            if p != q: o['looks a tick apart'] += 1; continue
            o['looks'] += 1
            if n == 1 and i and k: o['looks where the picture from before the load is still there (0.37)'] += 1; continue
            k = a.shape != b.shape or (a != b).any(2)
            if not np.any(k): continue
            if (s, r) in SOONER: o['looks with %s where the older core had put them' % SOONER[s, r]] += 1; continue
            bad.append(('another picture, %d frames after the load: %s' % (n, 'another size' if k is True else '%d pixels' % k.sum()), goal))
        D_[0].c('loadstate ' + S[0]); t.c('loadstate ' + S[1]); [d.c('run 1') for d in D_]                 # and on, each from its own
    for f in S:
        with contextlib.suppress(OSError): os.remove(f)
    return j, (o, bad)
def paint(d, c): many(d, *('write %08x %s' % (0x80000000 + GB + k * SIZE + 4 + 0x19, c) for k in (0, 1)))              # the colour the game clears each of its two pictures with
def undrawn(D_):
    """the picture's pixels that nothing was drawn on, and where the camera is, at rest"""
    for i in range(12):
        c0 = D_[1].rd(0x8007308C, 8)
        for d, c in zip(D_, ('f80000', '0000f8')): paint(d, c); d.c('run 2')
        if D_[1].rd(0x8007308C, 8) == c0 and i: break
    a, b = (pic(d) for d in D_); return (a != b).any(2) if a.shape == b.shape else None, s16(c0, 2), s16(c0, 6), a.astype(np.uint8)
def straight(q):
    """the longest upright edge of what is marked at least three columns wide: rows"""
    q = q[:, :-2] & q[:, 1:-1] & q[:, 2:]; e = np.diff(np.pad(q, ((0, 0), (1, 1))).astype(int), axis=1) != 0; best = 0
    for c in e.T:
        i = np.flatnonzero(np.diff(np.pad(c, 1).astype(int))); best = max([best, *(i[1::2] - i[::2])])
    return int(best)
def lit(d):
    """until the room has faded in: two see-through rectangles in slot 0x1FD; the Final Stage brightens by itself after that"""
    for i in range(60):
        if not any(k == 0x1FD and w and w[0] >> 24 == 0x62 for n, k, a, w, e in chain(ram(d))): break
        d.c('run 5')
    d.c('run %d' % (220 if d.u32(0x800974A0) == 0x1F else 8))
TALL = 30
POPS = {((1,), (0x40, 0x42, 0x46)): 'the Outer Wall\'s sky beside a window: behind the wall there',
        ((0xD, 0x2D), (0x16,)): 'the clock towers\' sky, bent by the game: its pieces change, the picture doesn\'t',
        ((0x2D,), (0x20,)): 'the Reverse Clock Tower\'s gears: made once the camera is near them, in 4:3 too',
        ((3, 0x23), (0x24,)): 'an enemy\'s shadow on the wall'}                                         # ((stages), (slots)): why a piece of a backdrop rightly comes or goes in the strips
BARE = {(6, 9): 'the nave: nothing between its windows', (0x26, 9): 'the nave: nothing between its windows', (4, 8): 'gaps between the houses', (0x24, 8): 'gaps between the houses',
        (0x1F, 0): 'the moon and the clouds: nothing behind them'}                                     # upright sides, or a backdrop that goes by at another speed than the room: what is seen a step further on isn't what belongs there
def bare(j):
    s, r, wide, x, y, w = j; D_ = ep_place.DR; o = collections.Counter(); bad = []; tag = TAG; step = 24 if tag.endswith('294') else 48
    for d in D_:
        weather(d, w)
        if not placed(d, s, r, x, y, tag=tag): return j, None
        d.w32(0x80097418, 1); lit(d)
    X = x; here = D_[1].rd(ROOM, 8); to = lambda g: ([lead(d, X, y, g) for d in D_][0], undrawn(D_))
    for goal in sorted(places(wide), key=lambda g: abs(g - x)):
        X, (h, cx, cy, a) = to(goal)
        if look(D_[1])['st'] != s or D_[1].u32(STEP) != 3 or any(d.rd(ROOM, 8) != here for d in D_): break
        if h is None: bad.append(('two pictures of different size', goal)); continue
        o['looks'] += 1; m = h.shape[1] - 256 >> 1
        for side in (0, 1):
            cut = lambda h: np.concatenate([np.zeros((45, m), bool) if not side else h[:45, 256 + m:], h[45:, 256 + m:] if side else h[45:, :m]])                    # the status bar lies over the rows at the top left
            strip = cut(h)
            if strip.sum() < 40: continue
            X, (g, gx, gy, b) = to(goal + (step if side else -step)); at = np.arange(256, 256 + m) if side else np.arange(-m, 0); there = at + cx - gx; ok = (there >= 3) & (there < 252) & (at + cx >= 0) & (at + cx < wide)
            if g is None or gy != cy or not ok.any() or any(d.rd(ROOM, 8) != here for d in D_): continue
            q = np.zeros(strip.shape, bool); q[:, ok] = strip[:, ok] & ~g[:, there[ok] + m]; o['edges with something undrawn'] += 1
            if straight(q) < TALL: continue
            X, (h, hx, hy, a) = to(goal)                                                               # some backdrops are made only as he comes near their place in the room, and he was set down in the middle of it
            if h is None or (hx, hy) != (cx, cy): continue
            q &= cut(h); tall = straight(q)
            if tall < TALL: continue
            if (s, r) in BARE: o[BARE[s, r]] += 1; continue
            bad.append(('%s of the game\'s picture a flat strip with nothing in it: %d pixels, %d rows' % (('left', 'right')[side], q.sum(), tall), goal))
            if os.environ.get('KEEP'): np.savez_compressed('%s/%02x_%d_%d_%d_%s_%s.npz' % (os.environ['KEEP'], s, r, y, goal, w, 'lr'[side]), h=h, q=q, near=g, cx=[cx, gx], a=a, b=b)
    return j, (o, bad)
def shaken(j):
    s, r, wide, x, y, w = j; d = ep_place.DR[0]; o = collections.Counter(); bad = []; tag = TAG; st = '/dev/shm/%s.st' % own('pl_')
    weather(d, w)
    if not placed(d, s, r, x, y, tag=tag): return j, None
    d.w32(0x80097418, 1); lit(d); X = x; here = d.rd(ROOM, 8); m = WIDE - 256 >> 1; at = np.arange(-m, 256 + m); own_ = (at >= 8) & (at < 248); Q = collections.defaultdict(list)
    def frames(kind):
        """the same six frames, without the jolt or with it: [(the game's clock, the shake, the picture)]"""
        d.c('loadstate ' + st); d.c('run 3'); F = []
        if kind: jolt(d, kind)
        for i in range(6): d.c('run 1'); F.append((d.u32(0x8003C998), struct.unpack('<ii', d.rd(0x8006C39C, 8)), pic(d)))
        return F
    for goal in sorted({148, wide // 2, wide - 148}, key=lambda g: abs(g - x)):
        X = lead(d, X, y, goal); lit(d)
        if look(d)['st'] != s or d.u32(STEP) != 3 or d.rd(ROOM, 8) != here: break
        sx, bx, bw = s16(d.rd(0x8007308C, 8), 2), d.u32(0x800730C0), d.u32(0x800730C8); lo, hi = (max(-m, bx - sx), min(256 + m, bw - sx)) if TAG[0] == 'F' else (-m, 256 + m)                  # between the borders: those stand still
        d.c('save ' + st); A = frames(0); T = [(0, 0)] * 3
        for (t0, k0, a), (t1, k1, b) in zip(A, frames(2)):
            T.append(k1)
            if t0 != t1 or a.shape != b.shape: o['frames the two are apart'] += 1; continue
            if a.shape[1] != 256 + 2 * m: o['frames without a wide picture'] += 1; continue
            def off(k):                                                                                # a moved by k and laid over b, where both have something: more than the dither pattern makes
                q = np.zeros(a.shape[:2], bool); l, e = m + lo + max(k[0], 0), m + hi + min(k[0], 0); u, v = max(k[1], 0), a.shape[0] + min(k[1], 0)
                q[u:v, l:e] = np.abs(b[u:v, l:e] - a[u - k[1]:v - k[1], l - k[0]:e - k[0]]).max(2) > 24; q[:45, :m + 122] = False; q[:100] &= s != 0x1F or (at >= 100) & (at < 236); return q      # the status bars stand still: Alucard's; Richter's and Dracula's
            k, q = min(((k, off(k)) for k in dict.fromkeys(T[:0:-1])), key=lambda v: (v[1][:, own_].sum(), v[1].sum()))         # the picture on the screen is a tick or two behind
            if q[:, own_].mean() > .1: o['frames that can\'t be laid together'] += 1; continue
            o['frames, shaken' if any(k) else 'frames'] += 1
            for side, c in (('left', at < 8), ('right', at >= 248)):
                n = q & c
                if n.sum() >= 40: Q[side].append((goal, n)); o['frames with a strip that is off'] += 1
        d.c('loadstate ' + st); d.c('run 1')
    for side, v in Q.items():
        if len(v) >= 2: g, n = max(v, key=lambda q: q[1].sum()); c, e = np.flatnonzero(n.any(0)), np.flatnonzero(n.any(1)); bad += [('on the %s something else while it shakes: up to %d pixels, columns %d to %d, rows %d to %d' % (side, n.sum(), at[c[0]], at[c[-1]], e[0], e[-1]), q[0]) for q in v]
    with contextlib.suppress(OSError): os.remove(st)
    return j, (o, bad)
def layers(M):
    """the back layers that end by themselves (sotn_ws.c build_side_tiles): [(where their flags are, slot, the picture's column their first tile begins at, the one after their last)]"""
    u = lambda a: u32(M, a); fg = 0x73084; room = u(fg + 0x20); o = []
    for k in range(16):
        b = 0x730D8 + 0x30 * k; f, how, tw, th = u(b + 0x1C), u(b + 0x2C), u(b + 0x20) * 16, u(b + 0x24) * 16; sx = s16(M, b + 0xA)
        if not f & 1 or 0 < u(b + 0x28) < 1 << 31 or how == 1 or room <= 1 or f & 0x1000 or not 0 < tw * th <= 40960: continue
        A = np.frombuffer(M, '<u2', tw * th, u(b) & 0x1FFFFF).reshape(th, tw); l, r = 0, tw
        if how:
            i = (sx - int(s16(M, fg + 0xA) / 2) + 8) >> 4; e = i + room * 8 + 8
            if 0 < i < tw and not A[:, :i].any(): l = i
            if l < e < tw and not A[:, e:].any(): r = e
        x = s16(M, 0x6C39C) - sx; o.append((0x80000000 + b + 0x1C, u(b + 0x18), x + 16 * l, x + 16 * r))
    return o
def mirror(j):
    s, r, wide, x, y, w = j; d = ep_place.DR[0]; o = collections.Counter(); bad = []; tag = TAG
    weather(d, w)
    if not placed(d, s, r, x, y, tag=tag): return j, None
    d.w32(0x80097418, 1); X = x; here = d.rd(ROOM, 8); f = '/dev/shm/%s.fx' % own('pl_')
    if not layers(ram(d)): return j, (o, bad)
    d.c('fx 1'); lit(d); st = f + '.st'
    def shown(n, *first):
        d.c('loadstate ' + st); [d.c(c) for c in first]; d.c('run %d' % (n or 8)); n = n or 8
        while not int(d.c('fxshot ' + f)): assert n < 60; d.c('run 1'); n += 1                      # the labels begin anew with a state, and the game may be slow there
        p = unpack(open(f, 'rb').read())[2]; return p[..., :3].astype(int), p[..., 3] == 0, n
    for goal in sorted(places(wide), key=lambda g: abs(g - x)):
        X = lead(d, X, y, goal)
        if d.rd(ROOM, 8) != here or d.u32(STEP) != 3: break
        d.c('save ' + st); c, far, n = shown(0); m = c.shape[1] - 256 >> 1; Q = layers(ram(d))
        for a, slot, l, e in Q:
            S = [(side, at, 2 * z - 1 - at) for side, at, z in (('left', np.arange(-m, min(l, 0)), l), ('right', np.arange(max(e, 256), 256 + m), e))]
            if not any(len(at) for side, at, of in S): continue
            own_ = (shown(n, 'write %08x %s' % (a, hexed('<I', d.u32(a) & ~1)))[0] != c).any(2) & far
            for side, at, of in S:
                k = (of >= -m) & (of < 256 + m); at, of = at[k], of[k]
                if not len(at): continue
                ok = own_[:, at + m] & own_[:, of + m]; off = (c[:, at + m] != c[:, of + m]).any(2) & ok; o['pixels beside an end'] += int(ok.sum()); o['ends in the picture'] += 1
                if off.any(): z, far_, n_ = shown(n + 9); off &= (z[:, at + m] != z[:, of + m]).any(2) & far_[:, at + m] & far_[:, of + m]                                      # a speck that drifts past, or the edge of a figure: gone by then
                if off.any(): bad.append(('slot %x, %s: %d of %d pixels not their image\'s' % (slot, side, off.sum(), ok.sum()), goal))
        d.c('loadstate ' + st); d.c('run 1')
    for q in (f, st):
        with contextlib.suppress(OSError): os.remove(q)
    d.c('fx 0'); return j, (o, bad)
def pieces(d, m):
    """the backdrops' pieces by slot, command and page: the columns each takes up, what of them lies in the strips, its top (the big trees in front of the first forest too)"""
    T = List(ram(d)); G = collections.defaultdict(list)
    def lay(s, w, e1, lo, hi):
        q = shape(w, e1)
        if not q or not q[0] & 4 or not (0 < s < 0x60 or s in (0xBF, 0xC0) and T.M[0x974A0] == 0x41) or s in (0x18, 0x1C) and T.M[0x974A0] in CLOUDS: return
        a, b = min(p[0] for p in q[1]), max(p[0] for p in q[1]); l, r = max(a, lo, -m), min(b, hi, 256 + m); n = max(min(r, 0) - l, r - max(l, 256))
        if b > a: G[s, q[0], q[4]].append((a, b, min(p[1] for p in q[1]), n, 'left' if l < 0 else 'right'))
    for s, a, w, e1 in T.own(): lay(s, w, e1, -9999, 9999)
    for n, s, e1, lo, hi, P in T.adds(m):
        for w in P: lay(s, w, e1, lo, hi)
    return G, struct.unpack_from('<hxxh', T.M, 0x7308E)
FAST = int(os.environ.get('FAST', 3))
def pops(j):
    s, r, wide, x, y, w = j; d = ep_place.DR[0]; o = collections.Counter(); bad = []; E = collections.defaultdict(list); tag = TAG; m = WIDE - 256 >> 1; weather(d, w)
    if not placed(d, s, r, x, y, tag=tag): return j, None
    d.w32(0x80097418, 1); X = lead(d, x, y, min(max(wide // 2 - 200, 128), wide - 128)); F = [pieces(d, m)]; here = d.rd(ROOM, 8)
    for to in (1, -1):
        for i in range(400 // FAST):
            X += FAST * to
            if not 128 <= X <= wide - 128 or d.rd(ROOM, 8) != here: break
            a = d.rd(0x8007308C, 8); many(d, 'btn 0', 'write 800973F0 ' + hexed('<ii', X, y), 'write 800733DA ' + hexed('<h', X - s16(a, 2)), 'write 800733DE ' + hexed('<h', y - s16(a, 6)), 'write 800733E0 ' + '00' * 8, 'run 1')
            F = F[-3:] + [pieces(d, m)]; o['frames'] += 1
            if len(F) < 4 or not all(q[0] for q in F) or any(abs(p[1][0] - q[1][0]) > 8 or p[1][1] != q[1][1] for p, q in zip(F, F[1:])): continue        # a list of another frame, or the camera was set somewhere
            at = F[2][1][0]
            for A, new, what in ((F[:2], F[2][0], 'comes in'), (F[2:], F[1][0], 'goes out')):           # not there in the two frames before, or after: a slow frame's list is short for once
                there = lambda k, v: any((abs(u[0] - v[0]) <= 14 or abs(u[1] - v[1]) <= 14) and abs(u[2] - v[2]) <= 32 for q in A for u in q[0].get(k, ()))
                for k, V in new.items(): [E[k, what, v[4]].append((at, v[:4])) for v in V if v[3] > max(6, 2 * FAST if k[0] >= 0xBF else FAST + 1) and not there(k, v)]        # what comes in at the edge by itself is as wide as a step of his; the trees in front go by faster
    for (k, what, side), v in E.items():
        if len(v) < 2 and (k[1] & 2 or (s, k[0]) == (0x24, 0x58)): o['single ones'] += 1; continue     # a puff of smoke, a spark; a house of Death Wing's Lair turns another side to him
        q = next((q for z, q in POPS.items() if s in z[0] and k[0] in z[1]), None)
        if q: o[q] += len(v)
        else: bad.append(('slot %x, %02x of page %s %s on the %s, %d times: columns %s' % (k[0], k[1], '-' if k[2] is None else '%x' % k[2], what, side, len(v), ', '.join('%d..%d' % q[1][:2] for q in v[:5])), v[0][0]))
    return j, (o, bad)
def begin_scenes(b): ep_same.start([b]); [ep_same.DRS[0].c(c) for c in ('framed 0', 'borders 0', 'fx 0')]
def begin_two(cores):
    ep_place.DR = []
    for i, b in enumerate(cores): sotn_warp.B = b; ep_place.DR.append(Drive('%s_%d' % (own('pair'), i)))
def told(R, n, t0):
    A = collections.Counter(); F = [(j, v) for j, v in R if v is None or v[1]]
    for j, v in R: A += v[0] if v else {}
    for j, v in sorted(F, key=lambda q: str(q[0])):
        w = j[0] if isinstance(j[0], str) else '%s from %d, %d%s' % (name(*j[:2]), *j[3:5], {None: '', 0: ', rain', 1: ', clear', 2: ', fog'}[j[5]])
        if v is None: print('  not reached:', w); continue
        T = collections.OrderedDict(); [T.setdefault(q, []).append(at) for q, at in v[1]]
        for q, at in list(T.items())[:None if os.environ.get('WHY') else 3]: print('  %s: %s (%d times, first at %s)' % (w, q, len(at), at[0]))
    print('%d %s, %s, %.0f s: %s' % (len(R), n, ', '.join('%d %s' % (v, k) for k, v in sorted(A.items())), time.time() - t0, 'nothing wrong' if not F else '%d WITH A FAULT' % sum(v is not None for j, v in F))); return F
if __name__ == '__main__':
    t0 = time.time(); what = sys.argv[1]; L = module(); RAM_ = np.frombuffer(L.t_ram().contents, np.uint8); BUF = (ctypes.c_uint32 * 8192)(); HEAD = (ctypes.c_int32 * 8)(); ctx = mp.get_context('fork'); n = int(os.environ.get('JOBS', 14))
    if what == 'scenes': S = {int(s, 16): {int(i): r for i, r in R.items()} for s, R in json.load(open(D + 'rooms.json')).items()}; J = shares([j for j in sorted(ep_events.scenes(S), key=lambda j: -len(j[6])) if not sys.argv[2:] or any(a in j[0] for a in sys.argv[2:])]); P = (scene, 'scenes', begin_scenes, (sotn_warp.B,))
    else:
        F = sorted(set(flights())); only = {tuple(int(v, 16 if not i else 10) for i, v in enumerate(a.split(':'))) for a in sys.argv[2 + (what == 'old'):]}; F = [(*f, w) for f in F if not only or f[:2] in only for w in ((0, 1, 2) if f[0] == 1 else (0, 1) if f[0] == 0x21 else (None,))]
        P = (room, 'rooms and heights', ep_place.begin, ()) if what == 'rooms' else (bare, 'rooms and heights', begin_two, ([sotn_warp.B] * 2,)) if what == 'bare' else (mirror, 'rooms and heights', ep_place.begin, ()) if what == 'mirror' else (shaken, 'rooms and heights', ep_place.begin, ()) if what == 'shake' else (stroll, 'rooms and heights', ep_place.begin, ()) if what == 'walk' else (pops, 'rooms and heights', ep_place.begin, ()) if what == 'pops' else (updated, 'rooms and heights', begin_two, ([os.path.expanduser(sys.argv[2]), sotn_warp.B],)) if what == 'old' else (older, 'rooms and heights', begin_two, ([os.path.expanduser(what), sotn_warp.B],)); J = shares([f for f in F if f[0] in CLOUDS] if what == 'walk' else F)
    with ctx.Pool(n, P[2], P[3]) as p: R = list(p.imap_unordered(P[0], J, 1))
    F = told(R, P[1], t0)
    if P[0] is older:
        new = {}; [new.setdefault(j[:2], collections.Counter()).update(v[0]) for j, v in R if v]; no = [name(*q) for q in ASKED if q in new and not new[q]['pixels new on the left'] + new[q]['pixels new on the right']]; print('of the %d rooms asked for %d have something new beside the game\'s picture%s; so do %d more' % (len(ASKED), sum(q in new for q in ASKED) - len(no), ', NOT ' + ', '.join(no) if no else '', sum(v['pixels new on the left'] + v['pixels new on the right'] > 0 for q, v in new.items() if q not in ASKED))); F += no
    sys.exit(bool([q for q in F if isinstance(q, str) or q[1]]))
