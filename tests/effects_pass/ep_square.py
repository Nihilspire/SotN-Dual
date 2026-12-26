"""ep_square.py stills | events [scene ...] - squares the effects draw where the game has none. One that stays put is within every limit, so this makes lists to look at:
boxes: rectangles of 32 pixels and more a side that are all 'figure' or all 'behind a wall', cut off by straight edges: a door, or a panel, a copy of the screen or a stone that moves, which are none;
edges: straight edges of 16 pixels and more between a wall and another label where the game's own picture has none, and the step in light the effects put there (light and shadow alone: the water
wavers). s_square_stills.png / s_square_events.png: the twenty strongest edges, the game | the effects | what they add, x6. Four minutes each."""
import multiprocessing as mp, time
from PIL import Image, ImageDraw
from ep_lib import *
import ep_events, ep_var
from ep_film import film
from ep_same import begin
SIDE, LEAST, OPT, L = 32, 16, ['raw', 'light+shadow|0'], {0: 'far', 2: 'front', 3: 'figure', 4: 'behind'}
def box(al):
    """the squarest: (share of its outline where the label changes, area, label, x, y, w, h)"""
    out = []; H, W_ = al.shape
    for k in (3, 4):
        m = al == k; i = np.pad(np.cumsum(np.cumsum(m, 0, dtype=np.int32), 1), ((1, 0), (1, 0))); f = i[SIDE:, SIDE:] - i[:-SIDE, SIDE:] - i[SIDE:, :-SIDE] + i[:-SIDE, :-SIDE] == SIDE * SIDE
        for y, x in np.argwhere(f)[::max(1, int(f.sum()) // 40)]:
            y, x = int(y), int(x); w = h = SIDE
            while x > 0 and m[y:y + h, x - 1].all(): x -= 1; w += 1
            while x + w < W_ and m[y:y + h, x + w].all(): w += 1
            while y > 0 and m[y - 1, x:x + w].all(): y -= 1; h += 1
            while y + h < H and m[y + h, x:x + w].all(): h += 1
            e = ([~m[y:y + h, x - 1]] if x > 0 else []) + ([~m[y:y + h, x + w]] if x + w < W_ else []) + ([~m[y - 1, x:x + w]] if y > 0 else []) + ([~m[y + h, x:x + w]] if y + h < H else [])
            out.append((float(np.concatenate(e).mean()) if e else 1., w * h, k, x, y, w, h))
    return max(out) if out else None
def runs(b):
    e = np.diff(np.pad(b.astype(np.int8), ((0, 0), (1, 1))), axis=1); s, t = np.argwhere(e == 1), np.argwhere(e == -1); k = t[:, 1] - s[:, 1] >= LEAST; return [(int(a), int(x), int(y)) for (a, x), (_, y) in zip(s[k], t[k])]
def edge(raw, z):
    """the strongest: (levels, axis, line, from, to, label, the game's light on both sides)"""
    al = raw[..., 3] & 7; g = lum(raw[..., :3].astype(float)); d = lum(z.astype(float)) - g; out = []
    for ax in (0, 1):
        A, G_, D_ = (al, g, d) if ax == 0 else (al.T, g.T, d.T)
        for k in L:
            for a, b in ((A[:-1], A[1:]), (A[1:], A[:-1])):
                m = (a == k) & (b == 1); m[:4] = False; m[-5:] = False
                for i, x0, x1 in runs(m):
                    up, dn = slice(i - 2, i + 1), slice(i + 1, i + 4); u, v = G_[up, x0:x1].mean(), G_[dn, x0:x1].mean(); line = lambda j: np.abs(G_[j, x0:x1] - G_[j + 1, x0:x1]).mean()
                    if (A[i - 2:i + 4, x0:x1] > 5).any() or max(u, v) < 10 or abs(u - v) > .15 * max(u, v) or line(i) > 1.6 * np.mean([line(j) for j in (i - 3, i - 2, i + 2, i + 3)]) + 3: continue      # the game has an edge there itself
                    out.append((abs(float(np.median(D_[up, x0:x1].mean(0) - D_[dn, x0:x1].mean(0)))), ax, i, x0, x1, k, float(u), float(v)))
    return max(out) if out else None
def start(o): global DR, FX; DR = Drive('sq%d' % os.getpid()); [DR.c(c) for c in ('framed 1', 'borders 1', 'fx 1', 'wide 294 1')]; FX = Fx(o)
def still(n):
    f = '/dev/shm/ep_sq%d.fx' % os.getpid(); open(f, 'wb').write(zlib.decompress(open(PIC + n + '.fxz', 'rb').read())); P = next(FX.draw([f], OPT, 30))[1]; P = [p.copy() for p in P]; os.remove(f); e = edge(*P); return n[:6], (box(P[0][..., 3] & 7), n), e and (e, n, P)
def scene(j):
    B = E = None
    if begin(DR, j):
        for t, (h, P) in enumerate(film(DR, FX, j[6], OPT, 12)):
            if t % 4 or h[15] == -1: continue
            b, e = box(P[0][..., 3] & 7), edge(*P)
            if b and (B is None or b > B[0]): B = (b, 'frame %d' % t)
            if e and (E is None or e[0] > E[0][0]): E = (e, 'frame %d' % t, [p.copy() for p in P])
    return j[0], B or (None, ''), E
if __name__ == '__main__':
    what = sys.argv[1]; t0 = time.time(); o = build('sq_' + what, [], ep_var.src('app')); B, E = {}, {}
    if what == 'stills': S, f, say = sorted(n[:-4] for n in os.listdir(PIC) if n.endswith('.fxz')), still, lambda r: name(int(r[:2], 16), int(r[3:]))
    else: S = ep_events.scenes({int(s, 16): {int(i): r for i, r in R.items()} for s, R in json.load(open(D + 'rooms.json')).items()}); S, f, say = [x for x in S if not sys.argv[2:] or any(a in x[0] for a in sys.argv[2:])], scene, str
    with mp.get_context('fork').Pool(int(os.environ.get('JOBS', 5)), start, (o,)) as p:
        for n, b, e in p.imap(f, S, 16 if what == 'stills' else 1):
            if b[0] and b > B.get(n, ((0,), '')): B[n] = b
            if e and e[0] > E.get(n, ((0,),))[0]: E[n] = e if len(E) < 40 or e[0][0] > 8 else (*e[:2], None)
    b = sorted(B.items(), key=lambda t: t[1][0], reverse=True); e = sorted(E.items(), key=lambda t: -t[1][0][0]); print('%d looked at, %.0f s | boxes in %d, over half cut off by straight edges in %d | edges only the effects show in %d; over 5 levels in %d, 12 in %d' % (len(S), time.time() - t0, len(b), sum(v[0][0] > .5 for n, v in b), len(e), *(sum(v[0][0] > q for n, v in e) for q in (5, 12))))
    for n, (q, at) in b[:60]: print('  box  %-44s %-6s %3d x %-3d at %3d,%-3d cut off %.2f | %s' % (say(n)[:44], L[q[2]], q[5], q[6], q[3], q[4], q[0], at))
    for n, (q, at, P) in e[:40]: print('  edge %-44s %-6s %4.1f levels, %3d long at %s %d, the game there %.0f and %.0f | %s' % (say(n)[:44], L[q[5]], q[0], q[4] - q[3], ('row', 'column')[q[1]], q[2], q[6], q[7], at))
    T = [(say(n), *v) for n, v in e if v[2]][:20]; I = Image.new('RGB', (2 * 894, (len(T) + 1) // 2 * 222), (18, 18, 22)); g = ImageDraw.Draw(I)
    for i, (n, q, at, (a, z)) in enumerate(T):
        X, Y = i % 2 * 894, i // 2 * 222; g.text((X + 2, Y + 1), '%s, %s: %.0f levels' % (n, at, q[0]), fill=(235, 235, 225)); l = q[2] + 1
        for v, p in enumerate((a[..., :3], z, np.clip((z.astype(int) - a[..., :3]) * 6 + 40, 0, 255).astype(np.uint8))): I.paste(Image.fromarray(np.ascontiguousarray(p)), (X + v * 298, Y + 13))
        g.line([X + q[3], Y + 13 + l, X + q[4], Y + 13 + l] if q[1] == 0 else [X + l, Y + 13 + q[3], X + l, Y + 13 + q[4]], fill=(255, 60, 60))
    I.save(D + 's_square_%s.png' % what); shutil.rmtree(o, ignore_errors=True)
