"""ep_shade.py NAME [all | N] - are the shadows where they would be? One picture a place (ep_run.py's captured pictures), s_NAME.json:
where they fall (only the wall behind should have any), how much of the wall's light they take, and for every figure with a lamp near it whether its shadow lies away from the lamp
(measured with the ledges' shadows left out, and against the light the copy itself lays on the wall)."""
import multiprocessing as mp, time
from scipy import ndimage
from ep_lib import *
import ep_var
FX = ONE = None; REACH = 70                                                                        # game pixels round a figure in which a lamp counts as near
STONE = 'max(.9 * smoothstep(.02, .8, m1.r), smoothstep(.05, .8, m1.g))'
def start(o, q):
    global FX, ONE; FX, ONE = Fx(o), Fx(q)
def job(f):
    for h, P in FX.draw([f], ['raw', 'shadow|0', 'light|0'], 12): P = [p.copy() for p in P]
    a, k = lum(P[0][..., :3].astype(float)), kinds(P[0]); dark, lit = a - lum(P[1].astype(float)), lum(P[2].astype(float)) - a; wall = k == 1; deep = dark[wall] / np.maximum(a[wall], 8); H, W = k.shape; Y, X = np.mgrid[:H, :W]
    R = dict(on={c: float((dark[k == c] > 2).sum()) for c in range(8) if c != 1}, wall=float((dark[wall] > 4).mean() * 100) if wall.any() else 0., most=float(dark.max()), deep=float(np.percentile(deep, 99.9)) if deep.size else 0., fig=[])
    for h, Q in ONE.draw([f], ['raw', 'shadow|0'], 12): own = a - lum(Q[1].astype(float))
    L, n = ndimage.label(ndimage.binary_dilation(k == 3)); lamp = np.where(lit > 6, lit, 0.)
    for i, sl in enumerate(ndimage.find_objects(L)):
        m = L == i + 1; c = int((m & (k == 3)).sum())
        if not 250 <= c <= 5000: continue
        y, x = Y[m].mean(), X[m].mean(); d = np.hypot(X - x, Y - y); ring = ndimage.binary_dilation(m, iterations=9) & ~m & wall
        if ring.sum() < 200: continue                                                              # nothing behind it to fall on
        far = np.where((d < REACH) & (d > 8), lamp, 0.); g = far.sum(); s = np.where(ring, np.maximum(own, 0) / np.maximum(a, 8), 0.); q = s.sum()
        if q < 6: continue
        sv = np.array([(s * (X - x)).sum(), (s * (Y - y)).sum()]) / q - np.array([X[ring].mean() - x, Y[ring].mean() - y])                                                 # where the shadow lies, against an even ring round the figure
        lv = np.array([(far * (X - x)).sum(), (far * (Y - y)).sum()]) / max(g, 1e-6); clear = g > 6000 and np.hypot(*lv) > 15
        R['fig'].append((float(sv[0]), float(sv[1]), float(lv[0]), float(lv[1]), bool(clear), float(-(sv @ lv) / max(1e-6, np.hypot(*sv) * np.hypot(*lv))), int(x), int(y), float(own[ring].max())))
    return os.path.basename(f)[:-4], R
if __name__ == '__main__':
    tag, what = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else 'all'; t0 = time.time(); fs = [f for f in sorted(r[0] for r in json.load(open(cap(core(tag)[1])))) if f.endswith('_0.fxz')]
    if what.isdigit(): fs = fs[::max(1, len(fs) // int(what))]
    pt = ep_var.V.get(tag, []); o = build('sh_' + tag, pt, ep_var.src(tag)); o1 = build('sh1_' + tag, pt + [(STONE, 'smoothstep(.05, .8, m1.g)')], ep_var.src(tag))
    with mp.get_context('fork').Pool(int(os.environ.get('JOBS', 5)), start, (o, o1)) as p: M = dict(p.imap_unordered(job, fs, 6))
    json.dump(M, open(D + 's_%s.json' % tag, 'w'), default=num); F_ = [(n, *f) for n, r in M.items() for f in r['fig']]; near = [f for f in F_ if f[5]]; away = [f for f in near if f[6] > 0]; none = [f for f in F_ if not f[5]]
    print(tag, 'pictures', len(M), '%.0f s' % (time.time() - t0)); on = {c: sum(r['on'].get(c, 0) for r in M.values()) for c in range(8) if c != 1}; top = lambda k: ' '.join('%s:%.0f' % (n, r[k]) for n, r in sorted(M.items(), key=lambda t: -t[1][k])[:8])
    print('darkened pixels that are not the wall behind:', {k: int(v) for k, v in on.items()}, '| of the wall behind, darker by over 4: %.1f%% on the whole, most' % np.mean([r['wall'] for r in M.values()]), top('wall'))
    print('it takes at most %.0f%% of the wall\'s light (999 of 1000 pixels in every picture under that); darkest spots, of 255:' % (max(r['deep'] for r in M.values()) * 100), top('most'))
    print('figures with a shadow %d | a lamp near: %d, away from it %d (%.0f%%), clearly %d | no lamp near: %d, falling down %d' % (len(F_), len(near), len(away), 100 * len(away) / max(1, len(near)), sum(f[6] > .5 for f in near), len(none), sum(f[2] > 0 for f in none)))
    for f in sorted(near, key=lambda f: f[6])[:14]: print('   towards the lamp: %s at %d,%d shadow %+.1f,%+.1f lamp %+.0f,%+.0f' % (f[0], f[7], f[8], f[1], f[2], f[3], f[4]))
