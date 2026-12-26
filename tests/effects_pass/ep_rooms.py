"""ep_rooms.py [STAGE(hex) ...] - goes into every stage of both castles once: stage/<id>.state, and rooms.json, every room of each from the stage's own tables with a place to stand on every screen of it.
Then (or alone: ep_rooms.py ways) walks out of every stage: ways.json, the ways that lead to another area or, the boss alive, to its arena, and how many frames until the game stands still to load."""
import multiprocessing as mp, time
from ep_lib import *
# a way in that the game itself uses (sotn-decomp dra/5087C.c D_800A245C): room, x, y; the inverted castle's are tried with the same numbers, then any room
WAY = {0x00: (21, 128, 212), 0x01: (7, 16, 132), 0x02: (12, 752, 132), 0x03: (17, 240, 132), 0x04: (0, 240, 648), 0x05: (10, 16, 388), 0x06: (12, 240, 132), 0x07: (15, 496, 132), 0x08: (0, 128, 388), 0x09: (0, 240, 132),
       0x0A: (6, 1264, 132), 0x0B: (6, 240, 388), 0x0C: (20, 496, 392), 0x0D: (11, 240, 132), 0x0E: (3, 240, 132), 0x12: (0, 16, 180), 0x1F: (0, 1248, 396), 0x41: (18, 16, 132)}
def one(s):
    t0 = time.time(); d = Drive('rooms%d' % os.getpid()); d.c('framed 1'); d.c('borders 1'); st = W + '/states/1782_f4760.state'; R = {}; note = ''
    for rm, x, y in [WAY[s if s in WAY else s & 0x1F]] + [(k, 128, 132) for k in range(1, 7)]:
        d.c('loadstate ' + st); d.c('run 4')
        if not send(d, s, rm, x, y): note = 'did not settle (room %d)' % rm; continue
        if d.u32(0x800974A0) != s: note = 'landed in %02x' % d.u32(0x800974A0); continue
        R = rooms(d)
        if not R: note = 'no tables'; continue
        good = [(i, p) for i, r in R.items() for p in r[4] if p[2] and r[2] * r[3] < 9]
        for i, p in good[:6]:                                                                     # settled on its feet in a known room: what every look at this stage starts from
            if send(d, s, i, p[0], p[1], False) and here(d) == (s,) + R[i][:4]: d.c('run 30'); d.c('save %sstage/%02x.state' % (D, s)); note = 'ok'; break
        if note == 'ok': break
    d.c('quit'); d.p.wait(); return s, R, note, time.time() - t0
def leave(s):
    d = Drive('ways%d' % os.getpid()); d.c('framed 1'); d.c('borders 1'); st = 'loadstate %sstage/%02x.state' % (D, s); d.c(st); d.c('run 2'); out = []
    for k, x, y, b, boss in ways(d, rooms(d)):
        d.c('btn 0'); d.c(st); d.c('run 2')
        if not send(d, s, k, x, y, False, bool(boss)): continue
        d.c('run 20'); d.c('btn %x' % b)
        for t in range(0, 300, 2):
            if t % 6 == 0: heal(d)
            d.c('run 2')
            if d.u32(0x800974A0) != s: out.append((k, x, y, b, boss, t, d.u32(0x800974A0))); break
    d.c('quit'); d.p.wait(); return s, out
def leaves():
    S = [int(s, 16) for s in json.load(open(D + 'rooms.json'))]
    with mp.get_context('fork').Pool(int(os.environ.get('JOBS', 6)), maxtasksperchild=1) as p: E = {'%02x' % s: o for s, o in p.imap_unordered(leave, S, 1)}
    json.dump(E, open(D + 'ways.json', 'w')); print('ways out', sum(len(o) for o in E.values()), 'to a boss', sum(w[4] for o in E.values() for w in o), 'of', len(E), 'stages')
if __name__ == '__main__':
    if sys.argv[1:] == ['ways']: leaves(); sys.exit()
    todo = [int(x, 16) for x in sys.argv[1:]] or STAGES; os.makedirs(D + 'stage', exist_ok=True); f = D + 'rooms.json'; J = json.load(open(f)) if sys.argv[1:] and os.path.exists(f) else {}
    with mp.get_context('fork').Pool(int(os.environ.get('JOBS', 6)), maxtasksperchild=1) as p:
        for s, R, note, t in p.imap_unordered(one, todo, 1):
            J['%02x' % s] = R; print('%02x %-32s rooms %3d screens %4d places %4d standing %4d  %s  %.0f s' % (s, name(s), len(R), sum(r[2] * r[3] for r in R.values()), sum(len(r[4]) for r in R.values()), sum(p[2] for r in R.values() for p in r[4]), note, t), flush=True)
    json.dump(J, open(f, 'w')); print('stages', len(J), 'rooms', sum(len(r) for r in J.values()), 'screens', sum(q[2] * q[3] for r in J.values() for q in r.values())); leaves()
