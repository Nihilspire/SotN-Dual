"""Frames in a row, straight from the game into the app's own drawing (nothing kept on the disk), and what flashes in them.
ep_film.py NAME [all | N] - every room (or about N): 90 frames of play, walking, swinging, jumping; f_NAME.json. PROVE=1: the plain picture made to blink, which the measures must see.
LOOKS=1: through the LCD and both CRTs as well (f_NAME_N_looks.json)."""
import multiprocessing as mp, threading, time
from ep_lib import *
import ep_var
DR = FX = None; LOOKS = bool(os.environ.get('LOOKS')); OPTS = ['raw', 'all|0'] + ['all|1', 'all|2', 'all|3'] * LOOKS
def film(d, fx, moves, opts, settle=1):
    """moves: for each frame the commands before it runs. Yields (head, pictures) a frame; head[15] is -1 where the game wasn't in play."""
    p = '/dev/shm/ep_%d.fifo' % os.getpid(); bad = []
    if not os.path.exists(p): os.mkfifo(p)
    keep = os.open(p, os.O_RDWR)                                                                   # never at its end between two frames
    def run():
        try:
            size = (294, 207)
            for m in moves:
                for c in m: d.c(c)
                d.c('run 1')
                if int(d.c('fxshot ' + p)) == 0:
                    b = memoryview(struct.pack('<16i', 0, size[0], size[1], *([0] * 12), -1) + bytes(2048 + size[0] * size[1] * 4))
                    while b: b = b[os.write(keep, b[:65536]):]
        except Exception as e: bad.append(e)
    t = threading.Thread(target=run, daemon=True); t.start()
    try: yield from fx.draw([p], opts, settle, len(moves))
    finally: t.join(20); os.close(keep); os.remove(p)
    if bad: raise bad[0]
def grid(v, wd, n): return cut(v * wd).sum((1, 3)) / np.maximum(n, 1)
class Eye:
    """what an eye would call flashing, for each option, in blocks of 16 x 12 game pixels"""
    def __init__(self): self.y = []; self.ok = []; self.cam = []; self.blank = self.kept = 0; self.stale = 0.; self.mask = self.lit = None
    def add(self, h, P):
        k = kinds(P[0]); wd = (k < 6).astype(float)
        if h[15] != -1:                                                                            # a frame without any label (a plain flash, or the game's last picture while it loads): judged where the one before it was, or it would not be looked at at all
            if wd.any(): self.mask, self.lit = wd, [q.copy() for q in P]
            elif self.mask is not None and self.mask.shape == wd.shape:
                wd = self.mask
                if np.array_equal(P[1], self.lit[1]):                                              # GameFx kept the last lit picture: against the game's own of that moment (in its own 256 columns and under the HUD: until 0.24 it showed no more, with the HUD at its 4:3 place), and what has moved in it since
                    m = (P[0].shape[1] - 256) // 2; f = lambda p: cut(lum(p[48:, m:m + 256, :3].astype(float))).mean((1, 3)); self.kept += 1; self.stale = max(self.stale, float(np.abs(f(P[0]) - f(self.lit[0])).max())); P = [self.lit[0]] + P[1:]
        n = cut(wd).sum((1, 3)); self.ok.append(n >= 96); self.blank += h[15] != -1 and (k == 0).mean() > .995 and P[0][..., :3].max() > 60      # a frame the core gave no labels: all of it "far"
        self.y.append([grid(lum(z[..., :3].astype(float)), wd, n) for z in P]); self.cam.append((h[7], h[8], h[5], h[6], h[15]))
    def told(self, names):
        """per option after the first (the game's own): own: blocks that jump over 6 of 255 in a frame where the game's own move under 2 (most in one frame, frames with over 3 of them, a second);
        big: the most of the picture (%) that flashes three times or more within a second, a flash being the usual web guideline's: up and down again by a tenth of full light, the darker under .8;
        jump: the whole picture's largest step in a frame; swing: frames where a quarter of the picture steps over 20; stir: how much a block changes from one frame to the next, on the whole;
        pulse: the most a block that stands still in the game (within 4 for half a second) goes up and down in that time, wide: the most blocks that do by over 12 at once."""
        win = np.lib.stride_tricks.sliding_window_view
        Y = np.array(self.y); ok = np.array(self.ok); T_, N = Y.shape[:2]; hold = ok[1:] & ok[:-1]; R = {}; d = np.abs(np.diff(Y, axis=0)); steady = (d[:, 0] < 2) & hold; calm = (d[:, 0] * hold).sum((1, 2)) < 2 * hold.sum((1, 2)); same = np.array([a[4] != -1 and b[4] != -1 and (a[:2] == b[:2] or c) for a, b, c in zip(self.cam, self.cam[1:], calm)]); area = np.maximum(ok.sum((1, 2)), 1); V = win(Y, min(30, T_), axis=0); V = V.max(-1) - V.min(-1); still = win(ok, min(30, T_), axis=0).all(-1) & (V[:, 0] < 4)
        for k, o in enumerate(names):
            own = ((d[:, k] > 6) & steady).sum((1, 2)) * same; L = (Y[:, k] / 255) ** 2.2; m = (Y[:, k] * ok).sum((1, 2)) / area
            R[o] = dict(blank=int(self.blank), kept=self.kept, stale=self.stale, own=int(own.max(initial=0)), often=float((own > 3).sum() * 60 / max(1, T_ - 1)), big=self.flash(L, ok), jump=float(np.abs(np.diff(m) * same).max(initial=0)), swing=float((((d[:, k] > 20) & hold).sum((1, 2)) * 4 > area[1:]).sum() * 60 / max(1, T_ - 1)), stir=float((d[:, k] * hold).sum() / max(1, hold.sum())), up=float(((Y[:, k] - Y[:, 0]) * ok).max()), dn=float(((Y[:, k] - Y[:, 0]) * ok).min()), over=int((((Y[:, k] - Y[:, 0]) * ok).max((1, 2)) > 60).sum()), pulse=float((V[:, k] * still).max()), wide=int(((V[:, k] > 12) & still).sum((1, 2)).max()))
        return R
    @staticmethod
    def flash(L, ok):
        n, h, w = L.shape; at = [[[] for _ in range(w)] for _ in range(h)]; big = 0.
        for i in range(h):
            for j in range(w):
                v = L[:, i, j]
                if not ok[:, i, j].all() or v.max() - v.min() < .1: continue
                lo = hi = v[0]; way = 0                                                            # the last turn: extremes since then
                for t in range(1, n):
                    lo, hi = min(lo, v[t]), max(hi, v[t])
                    if way <= 0 and v[t] - lo >= .1 and lo < .8: at[i][j].append(t); way = 1; hi = lo = v[t]
                    elif way >= 0 and hi - v[t] >= .1 and v[t] < .8: at[i][j].append(t); way = -1; lo = hi = v[t]
        for t in range(0, max(1, n - 59), 5):
            c = sum(sum(t <= q < t + 60 for q in at[i][j]) >= 6 for i in range(h) for j in range(w)); big = max(big, 100. * c / max(1, ok[t].sum()))
        return float(big)
PLAY = [['btn 80']] * 16 + [['btn 82']] * 3 + [['btn 80']] * 14 + [['btn 0']] * 6 + [['btn 1']] * 6 + [['btn 42']] * 3 + [['btn 40']] * 20 + [['btn 42']] * 3 + [['btn 0']] * 19
def start(o, host):
    global DR, FX; sotn_warp.B = HOST[host]; DR = Drive('film%d' % os.getpid()); DR.c('framed 1'); DR.c('borders 1'); DR.c('fx 1'); DR.c('wide 294 1'); FX = Fx(o)
def one(j):
    s, i, r, k, opts = j; x, y, stands = r[4][k]; DR.c('btn 0'); DR.c('loadstate %sstage/%02x.state' % (D, s)); DR.c('run 2')
    if not send(DR, s, i, x, y, False) or here(DR) != (s, r[0], r[1], r[2], r[3]): return s, i, k, None
    DR.c('run 20'); e = Eye(); n = 0
    for h, P in film(DR, FX, PLAY, opts, 12):
        if os.environ.get('PROVE') and n % 8 > 3: P = [P[0], (P[1] * .5).astype(np.uint8)]
        e.add(h, P); n += 1
    return s, i, k, e.told(opts)
def said(M, o):
    v = [x[o] for x in M.values()]; return '%-8s rooms %d | stir x%.2f | frames without labels %d in %d rooms | steps of its own: over 3 blocks in one frame in %d rooms, most %d | flashing three times a second: %d rooms, most %.0f%% of the picture | whole picture steps over 8 in %d rooms, most %.0f | quarter-picture swings in %d rooms | over 60 brighter in %d rooms | a still wall goes up and down within half a second by over 12 in %d rooms, 30 in %d, most %.0f' % (
        o, len(v), sum(m['stir'] for m in v) / max(1e-9, sum(x['raw']['stir'] for x in M.values())), sum(m['blank'] for m in v), sum(m['blank'] > 0 for m in v), sum(m['own'] > 3 for m in v), max(m['own'] for m in v), sum(m['big'] > 0 for m in v), max(m['big'] for m in v), sum(m['jump'] > 8 for m in v), max(m['jump'] for m in v), sum(m['swing'] > 0 for m in v), sum(m['over'] > 0 for m in v), *(sum(m['pulse'] > q for m in v) for q in (12, 30)), max(m['pulse'] for m in v))
if __name__ == '__main__':
    tag, what = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else 'all'; t0 = time.time(); J = {int(s, 16): {int(i): r for i, r in R.items()} for s, R in json.load(open(D + 'rooms.json')).items()}; opts = OPTS
    seen = {(r[1], r[2], r[3]) for r in json.load(open(CAP))}; todo = []
    for s, R in J.items():
        for i, r in R.items():
            ks = [k for k, p in enumerate(r[4]) if (s, i, k) in seen]; ks.sort(key=lambda k: (not r[4][k][2], abs(k - len(r[4]) / 2)))
            if ks: todo.append((s, i, r, ks[0], opts))
    if what.isdigit(): todo = todo[::max(1, len(todo) // int(what))]
    o = build('film_' + tag, ep_var.V.get(tag, []), ep_var.src(tag)); M = {}; lost = 0
    with mp.get_context('fork').Pool(int(os.environ.get('JOBS', 6)), start, (o, core(tag)[0])) as p:
        for s, i, k, r in p.imap_unordered(one, todo, 2):
            if r: M['%02x_%03d_%03d' % (s, i, k)] = r
            else: lost += 1
    json.dump(M, open(D + 'f_%s%s%s.json' % (tag, '' if what == 'all' else '_' + what, '_looks' * LOOKS), 'w'), default=num); print(tag, 'films', len(M), 'not reached', lost, '%.0f s' % (time.time() - t0)); [print(said(M, q)) for q in opts]
    for key in ('own', 'big', 'jump'): print('  most', key, ' '.join('%s:%.0f(%.0f)' % (n, x[opts[1]][key], x['raw'][key]) for n, x in sorted(M.items(), key=lambda t: t[1]['raw'][key] - t[1][opts[1]][key])[:10]))
