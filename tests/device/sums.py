"""sums.py - the PC's picture sums of the playthrough's recordings (sums.c), and a device's beside them.

  sums.py make [STEP ...]    plays them on the test core, JOBS at once (6): ~/sotn-work/play/sums/STEP
  sums.py beside [STEP ...]  how many frames of the device's run (play/device/STEP/sum) have another picture than on the PC, and where
Build once: tests/sotn_build_host.sh, then this makes its own player."""
import concurrent.futures as cf, os, subprocess, sys, time
ME = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(ME, '..', 'playthrough')]
import numpy as np
from route import *                                     # its HERE is another folder: this file's own is ME
SUMS = P + 'sums/'; H = W + '/b/work/host'


def build():
    s = [ME + '/' + f for f in ('sums.c', 'sum.h')] + [ME + '/../drive.c', ME + '/../../app/jni/psxlink.c', H + '/libpcsx_rearmed.so']; o = H + '/sums'
    if os.path.exists(o) and os.path.getmtime(o) > max(map(os.path.getmtime, s)): return
    t = open(ME + '/../playthrough/build.sh').read().replace('$HERE/watch.c', ME + '/sums.c').replace('$H/watch', '$H/sums').replace('$(cd "$(dirname "$(readlink -f "$0")")" && pwd)', ME + '/../playthrough'); subprocess.run(['bash', '-c', t], check=True)


class Sums(Cold): BIN = './sums'


def one(n):
    t0 = time.time(); d = Sums('sums_' + n, P + n + '.from.srm' if os.path.exists(P + n + '.from.srm') else None)
    if os.path.exists(P + n + '.from.state'): d.c('loadstate ' + P + n + '.from.state')
    d.p.stdin.write('sums %s%s.rec %s%s\n' % (P, n, SUMS, n)); d.p.stdin.flush(); r = d.p.stdout.readline().strip(); d.c('quit'); d.p.wait(); return '%-12s %s frames, %.0f s' % (n, r, time.time() - t0)


def beside(n):
    a, b = np.fromfile(SUMS + n, '<u4'), np.fromfile(P + 'device/%s/sum' % n, '<u4'); m = min(len(a), len(b)); i = np.nonzero(a[:m] != b[:m])[0]
    if not len(i): return '%-12s %d of %d frames: every picture is the PC\'s' % (n, m, len(a))
    c = np.nonzero(np.diff(i) > 1)[0]; R = list(zip(i[np.r_[0, c + 1]], i[np.r_[c, len(i) - 1]])); return '%-12s %d of %d frames: %d are other pictures, in %d runs: %s' % (n, m, len(a), len(i), len(R), ' '.join('%d-%d' % r for r in R[:12]))


if __name__ == '__main__':
    what, a = sys.argv[1], sys.argv[2:]; N = a or [f.__name__ for f in STEPS] + ['fall']; os.makedirs(SUMS, exist_ok=True)
    if what == 'make':
        build()
        with cf.ThreadPoolExecutor(int(os.environ.get('JOBS', '6'))) as x: [print(r, flush=True) for r in x.map(one, N)]
    elif what == 'beside': [print(beside(n)) for n in N if os.path.exists(P + 'device/%s/sum' % n) and os.path.exists(SUMS + n)]
    else: print(__doc__)
