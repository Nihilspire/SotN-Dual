"""ep_same.py CORE [again] - after a change to the core: which scenes of ep_events.py have to be measured again. Each is played on the core kept in the folder CORE (the copy of
~/sotn-work/b/work/host that e_app_looks.json was measured with) and on today's, and all that GameFx gets is compared, frame by frame: its head, the light's grid, the picture, the labels. It
draws from nothing else, so a scene with the same frames keeps its results: three minutes, against half an hour for all of them through the looks. again: those that differ go through the looks
anew and take their old places in e_app_looks.json. same.json: every scene, and the frames that differ."""
import multiprocessing as mp, time
from ep_lib import *
import ep_events, ep_open
from ep_film import film
WHAT = ('head', 'grid', 'picture', 'labels')
def begin(d, j):
    """a scene of ep_events.scenes() brought to its first frame, as ep_events.py does it; False where it can't be reached"""
    n, s, r, x, y, wait, moves, alive, more = (*j, {})[:9]; d.c('btn 0'); d.c('loadstate ' + (more.get('state') or ('%sstage/%02x.state' % (D, s) if not alive else W + '/states/1782_f4760.state'))); d.c('run 2')
    if 'state' not in more and not send(d, s, r, x, y, alive, alive or more.get('boss')) or d.u32(0x800974A0) != s: return False
    if 'wear' in more and not ep_events.wear(d, *more['wear']): return False
    if more.get('gone'): ep_open.dead(d, more['gone'])
    d.c('run %d' % wait); return True
class Plain:
    """in GameFx's place: the frames as they come, (head, (head's bytes, grid, picture with the labels in its fourth byte))"""
    def draw(self, files, opts, settle, n):
        with open(files[0], 'rb', buffering=0) as f:
            def get(k):
                b = bytearray()
                while len(b) < k: b += f.read(k - len(b))
                return bytes(b)
            for i in range(n): b = get(64); h = struct.unpack('<16i', b); g = get(2048); yield h, (b, g, np.frombuffer(get(h[1] * h[2] * 4), np.uint8).reshape(-1, 4))
def start(cores):
    global DRS; DRS = []
    for i, b in enumerate(cores):
        sotn_warp.B = b; d = Drive('same%d_%d' % (os.getpid(), i)); DRS.append(d); [d.c(c) for c in ('framed 1', 'borders 1', 'fx 1', 'wide 294 1')]
def one(j):
    F_ = []
    for d in DRS:
        if not begin(d, j): return j[0], None
        F_.append([(hash(b), hash(g), hash(p[:, :3].tobytes()), hash(p[:, 3].tobytes())) for h, (b, g, p) in film(d, Plain(), j[6], None)])
    return j[0], dict(frames=len(F_[0]), **{w: [t for t, (a, b) in enumerate(zip(*F_)) if a[k] != b[k]] for k, w in enumerate(WHAT)})
if __name__ == '__main__':
    J = {int(s, 16): {int(i): r for i, r in R.items()} for s, R in json.load(open(D + 'rooms.json')).items()}; S = ep_events.scenes(J); t0 = time.time(); M = {}
    with mp.get_context('fork').Pool(int(os.environ.get('JOBS', 5)), start, ([sys.argv[1], sotn_warp.B],)) as p:
        for n, x in p.imap_unordered(one, S, 1):
            if x is None: print('not reached:', n, flush=True)
            else: M[n] = x
    json.dump(M, open(D + 'same.json', 'w')); no = {n: x for n, x in M.items() if any(x[w] for w in WHAT)}
    print('%d scenes, %d frames, %.0f s: the same to the last bit in %d; %d differ (%d in the picture itself)' % (len(M), sum(x['frames'] for x in M.values()), time.time() - t0, len(M) - len(no), len(no), sum(bool(x['picture']) for x in no.values())))
    for n, x in sorted(no.items(), key=lambda t: -len(t[1]['labels'])): print('  %-46s %4d frames, differ: %s' % (n[:46], x['frames'], ', '.join('%s %d' % (w, len(x[w])) for w in WHAT if x[w])))
    if sys.argv[2:] == ['again'] and no:
        f = D + 'e_app_looks.json'; old = json.load(open(f)); shutil.copy(f, D + 'e_app_looks_old.json')
        subprocess.run([sys.executable, '-B', HERE + '/ep_events.py', 'app', *no], env=dict(os.environ, LOOKS='1'), check=True, cwd=HERE); new = json.load(open(f)); old.update(new); json.dump(old, open(f, 'w')); assert set(no) <= set(new), set(no) - set(new)
        for o in ('all|1', 'all|2', 'all|3'): print('all %d scenes, %s: over 60 brighter in %d, most %.1f; flashing over the game\'s at most %.1f' % (len(old), o, sum(x[o]['over'] > 0 for x in old.values()), max(x[o]['up'] for x in old.values()), max(x[o]['big'] - x['raw']['big'] for x in old.values())))
