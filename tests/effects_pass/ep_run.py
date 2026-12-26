"""ep_run.py NAME [all | N | over | looks | parts] - draw the captured pictures with copy NAME (ep_var.py) and measure them against the game's own: m_NAME.json (looks: l_NAME.json, parts: p_NAME.json).
all: every picture, all four effects. N: about N of them. over: those over a limit in m_now.json. parts: one picture a place, each effect alone. looks: one picture a place, through the LCD and both CRTs, with and without the effects."""
import multiprocessing as mp, time
from ep_lib import *
import ep_var
FX = None
SETS = {'all': ['raw', 'all|0'], 'parts': ['raw', 'light|0', 'water|0', 'shadow|0', 'air|0'], 'looks': ['raw', 'none|1', 'none|2', 'none|3', 'all|1', 'all|2', 'all|3']}
def nm(f): return os.path.basename(f)[:-4]
def start(o):
    global FX; FX = Fx(o)
def job(j):
    fs, opts, settle = j; R = {}
    for f in fs:
        for h, P in FX.draw([f], opts, settle):
            a, k = P[0][..., :3], kinds(P[0]); s, r, p, n = nm(f).split('_'); x = dict(stage=int(s, 16), room=int(r), place=int(p), x=h[5], y=h[6], wet=h[10])
            for o, z in zip(opts[1:], P[1:]):
                x[o] = cmp(a, z, k)
                if o == 'all|0': x['spr'] = edges(a, z, k == 3)
                if o.startswith('all|') and o != 'all|0': x['+' + o[4:]] = cmp(P[opts.index('none|' + o[4:])], z, k)          # the effects against the same look without them
            if x[opts[1]]: R[nm(f)] = x
    return R
def rooms_over(M, o, f): return len({(x['stage'], x['room']) for x in M.values() if x.get(o) and f(x[o])})
def said(tag, M, o):
    b = [x[o] for x in M.values() if x.get(o)]; r = np.array([m['lz'] / max(1, m['la']) for m in b]); q = lambda k, p: np.percentile([m[k] for m in b], p)
    return '%-8s %-8s rooms over: %s any %d | light x%.2f (5-95%%: %.2f-%.2f) | biggest rise %.0f drop %.0f | much changed: half the pictures under %.1f%%, 95%% under %.1f%%, most %.0f%% | detail %.2f' % (
        tag, o, ' '.join('%s %d' % (k, rooms_over(M, o, f)) for k, f in F.items()), rooms_over(M, o, over), np.median(r), *np.percentile(r, [5, 95]), max(m['up'] for m in b), min(m['dn'] for m in b), q('much', 50), q('much', 95), q('much', 100), np.median([m['det'] for m in b]))
def run(tag, what='all', fs=None):
    t0 = time.time(); fs = fs or sorted(r[0] for r in json.load(open(cap(core(tag)[1]))))
    if what in ('looks', 'parts'): fs = [f for f in fs if f.endswith('_0.fxz')]
    elif what == 'over': M = json.load(open(D + 'm_now.json')); fs = [f for f in fs if over(M[nm(f)]['all|0'])]
    elif what.isdigit(): fs = fs[::max(1, len(fs) // int(what))]
    o = build(tag, ep_var.V.get(tag, []), ep_var.src(tag)); opts = SETS.get(what, SETS['all']); settle = int(os.environ.get('SETTLE', 12)); R = {}; n = 6
    with mp.get_context('fork').Pool(int(os.environ.get('JOBS', 6)), start, (o,)) as p:
        for r in p.imap_unordered(job, [(fs[i:i + n], opts, settle) for i in range(0, len(fs), n)]): R.update(r)
    json.dump(R, open(D + '%s_%s%s.json' % ({'looks': 'l', 'parts': 'p'}.get(what, 'm'), tag, '' if what in ('all', 'looks', 'parts') else '_' + what), 'w'), default=num)
    print(tag, what, 'pictures', len(R), 'rooms', len({(x['stage'], x['room']) for x in R.values()}), '%.0f s' % (time.time() - t0), flush=True)
    for k in opts[1:] + (['+1', '+2', '+3'] if what == 'looks' else []): print(said(tag, R, k), flush=True)
    return R
if __name__ == '__main__':
    R = run(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else 'all')
    sp = [e for x in R.values() for e in x.get('spr', [])]
    if sp: print('characters and things', len(sp), '| under half their colour difference', sum(e[1] < .5 * e[0] and e[0] > 30 for e in sp), '| new near-white over 20%', sum(e[5] > 20 for e in sp))
