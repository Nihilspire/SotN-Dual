"""Every room with the effects on (0.23): none too bright, shadows that look real, nothing that overwhelms the picture or flashes
much, and the same with the LCD and CRT looks on. From the GBA Castlevanias'
tests/effects_pass, so the limits are the same ones. What the others here share: the game sent to any room, its rooms read from its own tables, the app's
GameFx (or a copy with parts changed) over frames, and the measures. Work: ~/sotn-work/pass24 (game data: local only)."""
import json, os, shutil, struct, subprocess, sys, zlib
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); T = os.path.dirname(HERE); ROOT = os.path.dirname(T)
sys.path.insert(0, T + '/scripts'); sys.dont_write_bytecode = True
import sotn_warp
from sotn_warp import Drive
W = os.path.expanduser('~/sotn-work'); D = W + '/pass24/'; G = W + '/fxgl'
LK = os.environ.get('LOOK', 'look'); PIC = D + LK + '/'                                            # LOOK=name: another set of pictures (look256: in 4:3)
def cap(lk=LK): return D + ('cap.json' if lk == 'look' else 'cap_%s.json' % lk)
CAP = cap(); HOST = {'host': sotn_warp.B, 'host_022': W + '/host_022'}
def core(tag):
    """which core and pictures a copy goes with: 0.22's drawing knows only 0.22's labels (LOOK=look022 HOST=host_022 ep_cap.py makes its pictures)"""
    import ep_var
    return ('host_022', 'look022') if ep_var.old(tag) else ('host', LK)
if os.environ.get('HOST'): sotn_warp.B = HOST.get(os.environ['HOST'], W + '/' + os.environ['HOST'])
SRC = ROOT + '/app/src/com/jack/sotndual/GameFx.java'
os.makedirs(D, exist_ok=True)

# ---------------------------------------------------------------- the game's stages and rooms
NAMES = {0: 'Marble Gallery', 1: 'Outer Wall', 2: 'Long Library', 3: 'Catacombs', 4: "Olrox's Quarters", 5: 'Abandoned Mine', 6: 'Royal Chapel', 7: 'Castle Entrance', 8: 'Castle Center',
         9: 'Underground Caverns', 0xA: 'Colosseum', 0xB: 'Castle Keep', 0xC: 'Alchemy Laboratory', 0xD: 'Clock Tower', 0xE: 'Warp Rooms', 0x12: 'Nightmare', 0x16: 'Cerberus', 0x17: 'Maria',
         0x18: 'Richter', 0x19: 'Hippogryph', 0x1A: 'Doppleganger 10', 0x1B: 'Scylla', 0x1C: 'Minotaur and Werewolf', 0x1D: 'Granfaloon', 0x1E: 'Olrox', 0x1F: 'Final Stage',
         0x20: 'Black Marble Gallery', 0x21: 'Reverse Outer Wall', 0x22: 'Forbidden Library', 0x23: 'Floating Catacombs', 0x24: "Death Wing's Lair", 0x25: 'Cave', 0x26: 'Anti-Chapel',
         0x27: 'Reverse Entrance', 0x28: 'Reverse Castle Center', 0x29: 'Reverse Caverns', 0x2A: 'Reverse Colosseum', 0x2B: 'Reverse Keep', 0x2C: 'Necromancy Laboratory', 0x2D: 'Reverse Clock Tower',
         0x2E: 'Reverse Warp Rooms', 0x36: 'Galamoth', 0x37: 'Akmodan II', 0x38: 'Dracula', 0x39: 'Doppleganger 40', 0x3A: 'Creature', 0x3B: 'Medusa', 0x3C: 'Death', 0x3D: 'Beelzebub', 0x3E: 'Trio', 0x41: 'Castle Entrance (first visit)'}
STAGES = [s for s in NAMES if s < 0xF or 0x20 <= s < 0x2F] + [0x41, 0x1F, 0x12]                  # the castle's own; the bosses' stages are apart (ep_events.py)
BOSS = [s for s in NAMES if 0x16 <= s < 0x1F or 0x36 <= s < 0x3F]
def name(s, r=None): return NAMES.get(s, 'stage %02x' % s) + ('' if r is None else ' %d' % r)
ROOMS, LAYERS, TM, PL, PX = 0x8003C784, 0x8003C794, 0x80073084, 0x800733D8, 0x800973F0
def ok(a): return 0x80000000 <= a < 0x80200000
def u16(d, a, v): d.c('write %x %s' % (a, struct.pack('<H', v & 0xFFFF).hex()))
def heal(d): d.w32(0x80097BA0, d.u32(0x80097BA4)); d.w32(0x80097BA8, d.u32(0x80097BAC)); d.w32(0x80097BB0, d.u32(0x80097BB4))     # HP, hearts, MP full
def send(d, sid, rm, x, y, gfx=True, alive=False):
    """the game sent to a room through its own stage teleport (sotn_warp.py); gfx: the stage's graphics first, needed when it is another stage than now. alive: bosses beaten are there again."""
    d.w32(0x8003C730, 0); d.c('write 800A245C ' + struct.pack('<5H', x, y, rm * 8, sid & ~0x20, sid & ~0x20).hex())
    if alive: d.c('write 8003CA28 ' + '00' * 112)
    s = d.u32(0x800974A0); s = s | 0x20 if sid & 0x20 else s & ~0x20; d.w32(0x800974A0, s)
    if gfx:
        d.w32(0x80097918, sid); d.w32(0x8006BAFC, 3); d.w32(0x8006C398, 1)
        for i in range(60):
            d.c('run 10')
            if i > 2 and not d.u32(0x8006C3B0) and not d.u32(0x8006C398): break
        d.w32(0x8003C730, 0); d.w32(0x800974A0, s)
    d.w32(0x8006C374, 0); d.w32(0x80073060, 4); n = 0
    for i in range(240):
        d.c('run 5')
        if d.u32(0x8003C734) != 2: return False
        n = n + 1 if d.u32(0x80073060) == 3 and i > 4 else 0
        if n == 3: break
    heal(d); return n == 3
def tiles(d, td):
    """what each tile number is: 0 air, 1 solid, 2 water, 5 spikes (sotn_ws.c tile_kind)"""
    c = np.frombuffer(d.rd(d.u32(td + 12), 4096), np.uint8); k = np.where(c & 0x80, 1, (c & 3) != 0).astype(int); s = c & 0x7F
    k[(c & 0x80 > 0) & np.isin(s, (0x6D, 0x79, 0x6A))] = 2; k[(c & 0x80 > 0) & np.isin(s, (0x74, 0x75, 0x76, 0x77))] = 5; k[(c & 0x80 > 0) & np.isin(s, (0x69, 0x6B, 0x6C, 0x78, 0x7A, 0x7B))] = 0; return k
def rooms(d):
    """the loaded stage's rooms: {index: (left, top, screens wide, screens high, [(x, y, stands)] one place a screen)}"""
    R = {}; tab, lay = d.u32(ROOMS), d.u32(LAYERS); seen = {}
    if not ok(tab) or not ok(lay): return R
    for i in range(128):
        r = d.rd(tab + i * 8, 8)
        if r[0] == 0x40: break
        if r[5] == 0xFF: continue                                                                  # an exit to another stage
        fg = d.u32(lay + r[4] * 8)
        if not ok(fg): continue
        data, td, rect = struct.unpack('<III', d.rd(fg, 12))
        if not ok(data) or not ok(td): continue
        w, h = r[2] - r[0] + 1, r[3] - r[1] + 1
        if not 0 < w * h <= 160: continue
        if td not in seen: seen[td] = tiles(d, td)
        n = w * h * 256; b = b''.join(d.rd(data + o, min(4096, n * 2 - o)) for o in range(0, n * 2, 4096)); m = np.frombuffer(b, '<u2')
        if len(m) != n: continue
        k = seen[td][m & 4095].reshape(h * 16, w * 16); air = (k != 1) & (k != 5); P = []
        for sy in range(h):
            for sx in range(w):
                best = None
                for ty in range(sy * 16 + 3, min(h * 16, sy * 16 + 16)):
                    for tx in range(sx * 16 + 1, sx * 16 + 15):
                        if k[ty, tx] == 1 and air[ty - 3:ty, tx - 1:tx + 2].all():
                            c = abs(tx - sx * 16 - 7.5) + .7 * abs(ty - sy * 16 - 10)
                            if best is None or c < best[0]: best = (c, tx * 16 + 8, ty * 16 - 28, True)
                if best is None:
                    for ty in range(sy * 16 + 2, sy * 16 + 14):
                        for tx in range(sx * 16 + 2, sx * 16 + 14):
                            if air[ty - 1:ty + 2, tx - 1:tx + 2].all():
                                c = abs(tx - sx * 16 - 7.5) + abs(ty - sy * 16 - 8)
                                if best is None or c < best[0]: best = (c, tx * 16 + 8, ty * 16 + 8, False)
                if best: P.append(best[1:])
        R[i] = (r[0], r[1], w, h, P)
    return R
# the map squares where a boss's own stage loads while the boss lives (sotn-decomp dra/5087C.c g_RoomBossTeleports)
BOSS_AT = {0x00: [(0x20, 0x1A)], 0x01: [(0x39, 0x17)], 0x03: [(0x13, 0x32)], 0x04: [(0x14, 0x10)], 0x05: [(0x1E, 0x28), (0x1F, 0x28)], 0x06: [(0x17, 0x0D), (0x18, 0x0D)], 0x09: [(0x28, 0x27)], 0x0A: [(0x13, 0x16), (0x14, 0x16)], 0x0B: [(0x21, 8)],
           0x21: [(6, 0x28), (5, 0x28)], 0x23: [(0x2C, 0x0D)], 0x24: [(0x2B, 0x2F)], 0x25: [(0x21, 0x17), (0x20, 0x17)], 0x26: [(0x28, 0x32), (0x27, 0x32)], 0x29: [(0x17, 0x18)], 0x2A: [(0x2B, 0x29), (0x2C, 0x29)], 0x2C: [(0x33, 0x23), (0x36, 0x24)]}
def ways(d, R):
    """the places beside each way out of the loaded stage: [(room, x, y, button, 1 when it leads to a boss)]"""
    tab = d.u32(ROOMS); E = []; at = [(x, y, x, 1) for x, y in BOSS_AT.get(d.u32(0x800974A0), [])]
    for i in range(128):
        r = d.rd(tab + i * 8, 8)
        if r[0] == 0x40: break
        if r[5] == 0xFF: at.append((r[0], r[1], r[2], 0))
    for x0, y, x1, boss in at:
        for k, (l, t, w, h, P) in R.items():
            for b, side in ((0x80, l + w == x0), (0x40, x1 + 1 == l)):
                p = sorted((q for q in P if q[1] // 256 == y - t and q[2]), key=lambda q: -q[0] if b == 0x80 else q[0]) if side and t <= y < t + h else None
                if p: E.append((k, p[0][0], p[0][1], b, boss))
    return E
def here(d):
    """(stage, left, top, screens wide, high) of the room the game says it is in"""
    t = struct.unpack('<4I', d.rd(TM + 0x2C, 16)); return d.u32(0x800974A0), t[0], t[1], t[2] - t[0] + 1, t[3] - t[1] + 1

# ---------------------------------------------------------------- frames
def unpack(b):
    h = struct.unpack('<16i', b[:64]); return h, np.frombuffer(b, np.uint8, 2048, 64).reshape(16, 32, 4), np.frombuffer(b, np.uint8, h[1] * h[2] * 4, 2112).reshape(h[2], h[1], 4)
def load(p): b = open(p, 'rb').read(); return unpack(zlib.decompress(b) if p.endswith('.fxz') else b)
def kinds(p): return p[..., 3] & 7                                                                 # what each pixel is; over it (0.23) 8: that light is no lamp, and in the upper four bits how much light was laid over it
def shot(d, path):
    """the frame on the screen as GameFx gets it, packed; None when it isn't play"""
    t = '/dev/shm/ep_%d.fx' % os.getpid(); n = int(d.c('fxshot ' + t))
    if not n: return None
    b = open(t, 'rb').read(); os.remove(t); h, g, p = unpack(b); m = kinds(p) < 6
    if m.sum() < 5000 or p[m][:, :3].max(1).mean() < 4: return None                                # black: a fade, or nothing there
    open(path, 'wb').write(zlib.compress(b, 3)); return h

# ---------------------------------------------------------------- the app's own drawing
def build(tag, patches=(), src=None):
    """a copy of GameFx.java with [(text, what it becomes)] put in, compiled: its folder"""
    o = D + 'b_' + tag; shutil.rmtree(o, ignore_errors=True); os.makedirs(o + '/cls'); t = open(src or SRC, encoding='utf-8').read().replace('\r', '')
    for a, b in patches: assert t.count(a) == 1, (tag, t.count(a), a); t = t.replace(a, b)
    open(o + '/GameFx.java', 'w', encoding='utf-8').write(t)
    subprocess.run(['javac', '-nowarn', '-encoding', 'UTF-8', '-d', o + '/cls', G + '/gen/android/opengl/GLES20.java', T + '/fx/FxRun.java', HERE + '/FxPass.java', o + '/GameFx.java'], check=True, stderr=subprocess.DEVNULL); return o
class Fx:
    """one FxPass; draw() gives each frame's (head, [picture for every option])"""
    SIZE = (1764, 1242)                                                                             # six screen pixels to one, so the grid averages out evenly
    def __init__(self, o, size=None, threads=2):
        s = size or self.SIZE; e = dict(os.environ, LP_NUM_THREADS=str(threads)); self.err = open('%s/err%d.txt' % (o, os.getpid()), 'w+')
        self.p = subprocess.Popen(['java', '-Xmx700m', '-XX:+UseSerialGC', '--enable-native-access=ALL-UNNAMED', '-Dgles.lib=' + G + '/libgles.so', '-cp', o + '/cls', 'com.jack.sotndual.FxPass', str(s[0]), str(s[1])], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.err, env=e, bufsize=1 << 20)
    def get(self, n):
        b = self.p.stdout.read(n)
        if len(b) < n: self.err.flush(); self.err.seek(0); raise RuntimeError('FxPass: ' + self.err.read()[-600:])
        return b
    def draw(self, files, opts, settle=40, n=None):
        self.p.stdin.write(('%d\t%d\t%s\t%s\n' % (n or len(files), settle, ';'.join(opts), '+'.join(files))).encode()); self.p.stdin.flush()
        for i in range(n or len(files)):
            h = struct.unpack('<16i', self.get(64)); w, q = h[1], h[2]
            yield h, [np.frombuffer(self.get(w * q * (4 if o == 'raw' else 3)), np.uint8).reshape(q, w, -1) for o in opts]
    def close(self): self.p.stdin.close(); self.p.wait(); self.err.close(); os.remove(self.err.name)

# ---------------------------------------------------------------- the measures
lum = lambda a: a @ np.array([.299, .587, .114])
BY, BX = 12, 16
def cut(v): h, w = v.shape; ox = w % BX // 2; return v[:h // BY * BY, ox:ox + w // BX * BX].reshape(h // BY, BY, w // BX, BX)
def cmp(a, z, k):
    """z against a, 0-255, k the kinds, in blocks of 16 x 12 game pixels, what is text, HUD or border (kind 6) left out. As the GBA Castlevanias measure it, and:
    much: % of the picture's pixels over 40 lighter or darker; glare: % that got 30 lighter and end over 200."""
    a, z = a.astype(float), z.astype(float); la, lz = lum(a), lum(z); wd = k < 6; n = cut(wd.astype(float)).sum((1, 3)); g = lambda v: cut(v * wd).sum((1, 3)) / np.maximum(n, 1); good = n >= 96
    if not good.any(): return None
    d = np.where(good, g(lz) - g(la), 0); s = lambda v: np.sqrt(np.maximum(0, g(v * v) - g(v) ** 2)); sa, sz = s(la), s(lz); m = good & (sa > 8); A, Z = la[wd], lz[wd]; pt = lambda i: [int(x) for x in np.unravel_index(i, d.shape)]
    q = np.where(m, sz / np.maximum(sa, 1), 9); ca, cz = a[wd].mean(0), z[wd].mean(0); ca = ca / max(1, ca.mean()); cz = cz / max(1, cz.mean()); kr = {c: (float(lz[k == c].mean() / max(1, la[k == c].mean())) if (k == c).sum() > 300 else None) for c in range(6)}
    return dict(la=A.mean(), lz=Z.mean(), up=d.max(), upat=pt(d.argmax()), dn=d.min(), dnat=pt(d.argmin()), wash=np.percentile(Z, 5) - np.percentile(A, 5), white=((z[wd].min(1) > 215).mean() - (a[wd].min(1) > 215).mean()) * 100,
        crush=((Z < 10) & (A >= 48)).mean() * 100, det=float(sz[m].mean() / sa[m].mean()) if m.sum() > 4 else 1., lost=float((q < .5).sum() / max(1, good.sum()) * 100), lostat=pt(q.argmin()), much=(np.abs(Z - A) > 40).mean() * 100,
        glare=((Z > 200) & (Z - A > 30)).mean() * 100, red=(cz - ca)[0], green=(cz - ca)[1], blue=(cz - ca)[2], kinds=kr)
LIM = dict(up=60, dn=60, wash=12, white=2, lost=10); WORD = dict(up='too bright', dn='too dark', wash='blacks greyed', white='near-white', lost='detail lost')
F = {k: (lambda m, k=k: (-m[k] if k == 'dn' else m[k]) > LIM[k]) for k in LIM}
def over(m): return any(f(m) for f in F.values())
def edges(a, z, mask):
    """each thing drawn (a patch of mask): its colour's difference from what is round it before and after, its size and place, new near-white in it (%), its rise"""
    from scipy import ndimage
    L, n = ndimage.label(mask); out = []; a, z = a.astype(float), z.astype(float)
    for i, sl in enumerate(ndimage.find_objects(L)):
        big = tuple(slice(max(0, s.start - 3), s.stop + 3) for s in sl); m = L[big] == i + 1; c = int(m.sum())
        if c < 60 or c > 12000: continue
        r = ndimage.binary_dilation(m, iterations=3) & ~mask[big]
        if r.sum() < 30: continue
        f = lambda v: float(np.linalg.norm(v[big][m].mean(0) - v[big][r].mean(0))); q = lambda v: float((v[big][m].min(1) > 215).mean() * 100); out.append((f(a), f(z), c, int(sl[1].start), int(sl[0].start), q(z) - q(a), float(lum(z[big][m]).mean() - lum(a[big][m]).mean())))
    return out
def num(x): return float(x)
