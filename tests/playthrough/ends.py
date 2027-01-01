"""ends.py - where a wall stops inside the strips of the wide picture because the room holds nothing further on.

The game leaves out what a PS1 never shows. At a door in the middle of a big room (a tower's way out to the next one) the PS1's camera stops at most two dots past
the end of what is painted, and the wide picture looks 19 dots further. No picture has to be looked at for it: the room's own tables say where nothing is painted,
and the playthrough's measurements where the camera stood.
  ends.py read     both layers of every room, out of the stages' states (ep_rooms.py), into ~/sotn-work/play/tiles.pkl; once, half a minute
  ends.py          every such place, how near the camera came to it, and a frame to look at (watch.py shots STEP FRAME); a minute
  ends.py doors    the ten that are known, in the picture, frame by frame: does the wall go on there as its pattern does (sotn_ws.c, tower_doors; sotn_back.c, walkway), and is it the same to the
                   light? Four seconds; the first time two minutes more. W=342: the widest picture. OPEN=1: WIDE ROOMS on OPEN. JOLT=2 or 4: the game shakes its screen meanwhile, sideways or up and
                   down. HOST=folder in ~/sotn-work: another core. OUT=folder: each door's worst picture. 0.40 has to fail it at all ten: it let the tiles go on, but not the stones before them
The first two ask the game's tables, not the picture: a place that is mended stays in KNOWN. Game data: stays in the work folder."""
import concurrent.futures as cf, multiprocessing as mp, os, pickle, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'effects_pass'))
import numpy as np
from ep_lib import BOSS, D, Drive, LAYERS, ROOMS, STAGES, ok, unpack
from watch import M, P, ROWS, T, WIDE, Rec, Watch, ask, load, pictures, steps
TILES = P + 'tiles.pkl'; DOORS = P + 'doors/'
# stage, the room's left and top, the last painted column of tiles, the strip it shows in: the doors of the chapels' towers, mended in 0.41 (0.40 did half of it). The stones' picture (EntityCastleWall1)
# is at these ten and nowhere else on the disc
KNOWN = {(0x06, 13, 12, 16, 'left'), (0x06, 13, 12, 47, 'right'), (0x06, 18, 11, 16, 'left'), (0x06, 18, 11, 47, 'right'), (0x06, 26, 10, 16, 'left'),
         (0x26, 34, 50, 47, 'right'), (0x26, 42, 49, 16, 'left'), (0x26, 42, 49, 47, 'right'), (0x26, 47, 42, 16, 'left'), (0x26, 47, 42, 47, 'right')}


def layer(d, a, back):
    """a layer as tile numbers; a back one only if it goes with the room"""
    if not ok(a): return None
    lay, td, rect = struct.unpack('<III', d.rd(a, 12)); w, h = (rect >> 12 & 63) - (rect & 63) + 1, (rect >> 18 & 63) - (rect >> 6 & 63) + 1; n = w * h * 256
    if not ok(lay) or back and rect >> 24 != 1 or not 0 < w * h <= 200: return None
    m = np.frombuffer(b''.join(d.rd(lay + o, min(4096, n * 2 - o)) for o in range(0, n * 2, 4096)), '<u2'); return m.reshape(h * 16, w * 16).copy() if len(m) == n else None


def read(s):
    d = Drive('ends%d' % os.getpid()); d.c('loadstate %sstage/%02x.state' % (D, s)); d.c('run 2'); tab, lay = d.u32(ROOMS), d.u32(LAYERS); R = {}
    for i in range(128):
        r = d.rd(tab + i * 8, 8)
        if r[0] == 0x40: break
        if r[4] == 0xFF or r[5] == 0xFF: continue
        L = [layer(d, d.u32(lay + r[4] * 8 + 4 * k), k) for k in (0, 1)]; L = [m > 0 for m in L if m is not None and m.shape == ((r[3] - r[1] + 1) * 16, (r[2] - r[0] + 1) * 16)]
        if L: R[tuple(r[:4])] = L[0] | L[-1]
    d.c('quit'); d.p.wait(); return s, R


def places(S):
    """a screen with nothing in it beside one that is painted up to their common edge: (stage, room), side, the last painted column, its rows"""
    for st, rooms in sorted(S.items()):
        for k, f in sorted(rooms.items()):
            for x in range(16, f.shape[1], 16):
                for side, own, out in (('right', x - 1, x), ('left', x, x - 16)):
                    for y in range(0, len(f), 16):
                        rows = np.flatnonzero(f[y:y + 16, own]) + y
                        if len(rows) > 1 and not f[y:y + 16, out:out + 16].any(): yield (st, *k), side, own, int(rows[0]), int(rows[-1])


def cameras():
    """where the camera stood in play, by room: {(stage, left, top, right, bottom): [(x, y, step, frame)]}"""
    cam = {}
    for n in steps([]):
        a = load(n, P + 'look/'); a = a[(a['state'] == 2) & (a['gstep'] == 3) & (a['engine'] == 1) & (a['w'] > 256)]
        u, at = np.unique(np.stack([a[c].astype(int) for c in ('stage', 'l', 't', 'r', 'b', 'sx', 'sy')], 1), axis=0, return_index=True)
        for q, i in zip(u.tolist(), at): cam.setdefault(tuple(q[:5]), []).append((q[5], q[6], n, int(a['frame'][i])))
    return cam


def near(cam, k, side, own, y0, y1):
    """how many dots before the wall's end the camera stopped while these rows were in the picture, the nearest first: [(dots, step, frame)]"""
    edge = (own + 1) * 16 if side == 'right' else own * 16
    return [v for v in sorted((edge - x - 256 if side == 'right' else x - edge, n, f) for x, y, n, f in cam.get(k, []) if y + 20 <= y1 * 16 + 15 and y + 226 >= y0 * 16) if v[0] > -256]


def main():
    S = pickle.load(open(TILES, 'rb')); cam = cameras(); new = shown = 0
    for k, side, own, y0, y1 in places(S):
        V = near(cam, k, side, own, y0, y1); what = 'never seen by the script'
        if V: what = 'the PS1 shows the end itself' if V[0][0] < -7 else 'the camera stops %d dots before it' % V[0][0] if V[0][0] >= M else '%d dots of the strip are past it, %s %d' % (M - max(0, V[0][0]), *V[0][1:])
        bare = bool(V) and -7 <= V[0][0] < M; known = (k[0], k[1], k[2], own, side) in KNOWN; shown += bare; new += bare and not known
        print('stage %02x room (%d,%d)-(%d,%d)' % k, side, 'of column %d, rows %d-%d:' % (own, y0, y1), what + (' (known, mended)' if bare and known else ' NEW' if bare else ''))
    print('%d places show in a strip, %d of them new' % (shown, new)); return new


def door_states(Q):
    """once, two minutes: a state a second and a half before the camera is furthest past each door's wall, and the buttons of the two and a half seconds from there on. Q: {step: [(frame, name)]}"""
    def go(n):
        d = Watch('doors_' + n, P + n + '.from.srm' if os.path.exists(P + n + '.from.srm') else None); r = Rec.read(P + n + '.rec'); at = 0
        if os.path.exists(P + n + '.from.state'): d.c('loadstate ' + P + n + '.from.state')
        for f, name in sorted(Q[n]):
            to = max(at, f - 90); Rec.write('%sway_%s.rec' % (DOORS, n), r[at:to]); ask(d, 'play %sway_%s.rec %sway_%s.watch' % (DOORS, n, DOORS, n)); at = to
            Rec.write(DOORS + name + '.rec', r[to:to + 150]); d.c('save %s%s.state' % (DOORS, name))
        d.c('quit'); d.p.wait()
    os.makedirs(DOORS, exist_ok=True)
    with cf.ThreadPoolExecutor(2) as ex: list(ex.map(go, Q))


def shaken(d, rec, kind):
    """the same buttons, and every twelve frames the game's own jolt (../effects_pass/ep_backs.py, jolt), 3 dots to and fro"""
    way = struct.pack('<I', d.u32(0x800A3194 + 4 * kind)); return [(b, [*put, (0x801379B0, way), (0x801379AC, struct.pack('<hh', kind, 0))] if i % 12 == 3 else put) for i, (b, put) in enumerate(rec)]


def door(q):
    """plays on from the state before a door and holds each picture against itself, 64 columns further in: [(share of the dots that are alike, frame, columns past the wall's end, the picture)], and
    the share of the labels for the light (GameFx) that are alike in the frame that shows most of it"""
    name, k, side, own, y0, y1 = q; wide = int(os.environ.get('W', WIDE)); m = (wide - 256) // 2; f = '%s%s_%d' % (DOORS, name, os.getpid()); R = []
    d = Watch('door_' + name); d.c('wide %d 1' % wide); d.c('loadstate %s%s.state' % (DOORS, name)); open(f + '.list', 'w').write(''.join('%d\n' % i for i in range(150)))
    rec = Rec.read(DOORS + name + '.rec'); jolt = int(os.environ.get('JOLT', 0)); rec = shaken(d, rec, jolt) if jolt else rec; Rec.write(f + '.rec', rec)
    ask(d, 'play %s.rec %s.watch %s.list %s.pics' % (f, f, f, f)); a = np.fromfile(f + '.watch', T); pics = pictures(f + '.pics'); [os.remove(f + x) for x in ('.watch', '.list', '.pics')]
    for i in range(6, len(a)):                                                                           # the first ones after a state have nothing in the strips yet
        c = a[i - 2:i + 1]; p = pics.get(int(a['frame'][i]), [None])[0]                                    # RAM is a step ahead of the picture: what the last three frames agree on
        if p is None or p.shape[1] != wide or ((c['l'] != k[1]) | (c['t'] != k[2]) | (c['stage'] != k[0]) | (c['state'] != 2) | (c['gstep'] != 3)).any(): continue
        sx, sy = c['sx'].astype(int), c['sy'].astype(int); e = own * 16 - sx + m if side == 'left' else sx + 256 + m - (own + 1) * 16; r = slice(max(0, y0 * 16 - int(sy.min()) - 20) + jolt, min(ROWS, (y1 + 1) * 16 - int(sy.max()) - 20) - jolt)
        if e.min() < 1 or r.stop - r.start < 48: continue
        cut = lambda p: (p[r, :n], p[r, 64:64 + n]) if side == 'left' else (p[r, -n:], p[r, -n - 64:-64])
        n = int(e.max()) + 8; x, y = cut(p); R.append((float((x == y).all(-1).mean()), int(a['frame'][i]), int(e.min()), p, r, n))
    light = 0.
    if R:
        best = max((q for q in R if q[0] > .99), key=lambda q: (q[2], q[1]), default=R[-1]); r, n = best[4:]; Rec.write(f + '.rec', rec[:best[1] - int(a['frame'][0]) + 1])
        d.c('loadstate %s%s.state' % (DOORS, name)); ask(d, 'play %s.rec %s.watch' % (f, f)); d.c('fxshot %s.fx' % f); k = unpack(open(f + '.fx', 'rb').read())[2][..., 3] & 7; x, y = cut(k); light = float((x == y).mean()); [os.remove(f + x) for x in ('.watch', '.fx')]
    os.remove(f + '.rec'); d.c('quit'); d.p.wait(); return R, light


def doors():
    """The wall outside is a picture that comes again every 64 columns, windows and all, so in the strip every dot of it has its like 64 further in: where sky, or the inner wall behind it, shows instead, it has not"""
    there = lambda q: os.path.exists(DOORS + q[0] + '.state'); bad = 0; out = os.environ.get('OUT')
    D_ = [('%02x_%d_%d_%s' % (*k[:3], side), k, side, own, y0, y1) for k, side, own, y0, y1 in places(pickle.load(open(TILES, 'rb'))) if (k[0], k[1], k[2], own, side) in KNOWN and y1 - y0 == 5]
    if not all(map(there, D_)):                                                                           # only then the whole playthrough's measurements are needed (watch.py play)
        cam = cameras(); Q = {}
        for q in D_:
            V = near(cam, *q[1:])
            if V: Q.setdefault(V[0][1], []).append((V[0][2], q[0]))
        door_states(Q)
    gone = [q[0] for q in D_ if not there(q)]; D_ = list(filter(there, D_)); gone += ['%d more' % (len(KNOWN) - len(D_) - len(gone))] * (len(D_) + len(gone) < len(KNOWN))
    with cf.ThreadPoolExecutor(3) as ex:
        for q, (R, light) in zip(D_, ex.map(door, D_)):
            low = sorted(R, key=lambda r: r[0])[:1]; whole = sum(r[0] > .99 for r in R); good = whole >= 10 and whole * 3 >= len(R) and light > .99; bad += not good      # a skeleton stands before one of them for a while
            print('  %s %-16s %3d frames with up to %2d columns past the wall\'s end, the wall whole in %3d; to the light %3.0f%% of it is the same%s' % ('ok  ' if good else 'FAIL', q[0], len(R), max([r[2] for r in R] or [0]), whole, 100 * light, '; at worst %.0f%% alike, frame %d' % (100 * low[0][0], low[0][1]) if low else ''))
            if out and low: from PIL import Image; os.makedirs(out, exist_ok=True); Image.fromarray(low[0][3]).save('%s/%s.png' % (out, q[0]))
    print('%d of the %d doors looked at, %d wrong%s' % (len(D_), len(KNOWN), bad, '; NOT LOOKED AT: %s (no state: watch.py play first)' % ', '.join(gone) if gone else '')); return bad or gone


if __name__ == '__main__':
    if sys.argv[1:] == ['read']:
        with mp.get_context('fork').Pool(4, maxtasksperchild=1) as p: S = dict(p.imap_unordered(read, [s for s in STAGES + BOSS if os.path.exists('%sstage/%02x.state' % (D, s))], 1))
        pickle.dump(S, open(TILES, 'wb')); print(len(S), 'stages,', sum(map(len, S.values())), 'rooms')
    else: sys.exit(bool(doors() if sys.argv[1:] == ['doors'] else main()))
