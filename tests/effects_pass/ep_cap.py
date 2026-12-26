"""ep_cap.py [STAGE(hex)/ROOM ...] - every screen of every room as the game draws it at 16:9 with Alucard in it: look/<stage>_<room>_<place>_<n>.fxz, cap.json. n: 0 settled, 1 after a walk and a swing, 2 later.
Each picture's room is checked against the game's own word for where it is. WIDE=256 LOOK=look256: in 4:3."""
import multiprocessing as mp, time, threading
from ep_lib import *
WIDE = int(os.environ.get('WIDE', 294)); OUT = PIC; DR = None
def start():
    global DR; DR = Drive('cap%d' % os.getpid()); DR.c('framed 1'); DR.c('borders 1'); DR.c('fx 1'); DR.c('wide %d %d' % (WIDE, WIDE > 256))
def stay(d, n):
    """n frames without falling"""
    for i in range(n): d.w32(PL + 0xC, 0); d.c('run 1')
def one(j):
    s, i, r, k = j; d = DR; x, y, stands = r[4][k]; got = []; d.c('btn 0'); d.c('loadstate %sstage/%02x.state' % (D, s))
    d.c('run 2')
    if not send(d, s, i, x, y, False): return s, i, k, got, 'did not settle'
    if here(d) != (s, r[0], r[1], r[2], r[3]): return s, i, k, got, 'landed in %02x %d,%d' % here(d)[:3]
    for n in range(3):
        go = 0x40 if (k + n) & 1 else 0x80
        if stands:
            if n == 0: d.c('run 30')
            else: d.c('btn %x' % go); d.c('run %d' % (18 if n == 1 else 50)); d.c('btn %x' % (go | 2)); d.c('run 3'); d.c('btn 0'); d.c('run %d' % (3 if n == 1 else 12))
        else: stay(d, 26 if n == 0 else 20)
        heal(d)
        if here(d) != (s, r[0], r[1], r[2], r[3]): return s, i, k, got, 'left after %d' % n
        f = '%s%02x_%03d_%03d_%d.fxz' % (OUT, s, i, k, n); h = shot(d, f)
        if h: got.append((f, h[5], h[6]))
    return s, i, k, got, '' if got else 'black'
if __name__ == '__main__':
    J = {int(s, 16): {int(i): r for i, r in R.items()} for s, R in json.load(open(D + 'rooms.json')).items()}; want = [tuple(int(v, 16 if q == 0 else 10) for q, v in enumerate(a.split('/'))) for a in sys.argv[1:]]
    todo = [(s, i, r, k) for s, R in J.items() if os.path.exists('%sstage/%02x.state' % (D, s)) for i, r in R.items() if not want or (s, i) in want or (s,) in want for k in range(len(r[4]))]
    if not want: shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT, exist_ok=True); t0 = time.time(); R = []; why = {}; f = CAP
    with mp.get_context('fork').Pool(int(os.environ.get('JOBS', 6)), start) as p:
        for s, i, k, got, note in p.imap_unordered(one, todo, 8):
            R += [[g, s, i, k, x, y] for g, x, y in got]
            if note: why.setdefault(note.split(' in ')[0].split(' after')[0], []).append('%02x/%d.%d' % (s, i, k))
    old = [r for r in json.load(open(f)) if (r[1], r[2]) not in {(s, i) for s, i, _, _ in todo}] if want and os.path.exists(f) else []
    json.dump(sorted(old + R), open(f, 'w')); seen = {(r[1], r[2]) for r in old + R}; every = {(s, i) for s, Q in J.items() for i in Q}
    print('places %d, pictures %d, rooms seen %d of %d, %.0f s, %.0f MB' % (len(todo), len(R), len(seen), len(every), time.time() - t0, sum(os.path.getsize(r[0]) for r in R) / 1e6)); [print(' ', w, len(v), ' '.join(v[:14])) for w, v in why.items()]
    if want: every = {(s, i) for s, i, _, _ in todo}
    print('  rooms with no picture:', ' '.join('%02x/%d(%dx%d)' % (s, i, J[s][i][2], J[s][i][3]) for s, i in sorted(every - seen)) or 'none')
