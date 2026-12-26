#!/usr/bin/env python3
"""SCREEN LOOK's light patch by patch, and its lines one by one (look_even.py, the family's), on a card made up here: the app's own GameFx.look() at every
size the game's picture has on a screen. effects_pass measures every room, but at six screen pixels to one, where the lines are even by themselves.
    python3 tests/look_light.py [GameFx.java]     (WSL, half a minute; needs what tests/fx/build.sh needs. A file: another copy than the app's)"""
import os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
sys.dont_write_bytecode = True; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import look_even as E  # noqa: E402
bad = []; n = 0


def ck(ok, what, more=''):
    global n
    n += 1
    if not ok: bad.append(what); print('FAIL', what, more, flush=True)


def half(v): return int(np.floor(v + .5))
def wide(W, H): return max(288, min(342, half(207 * W / H * .8) & ~1))                              # MainActivity.wideWidth: columns of 5/4 of a row, 207 rows
def fit(W, H, a): h = half(W / a); return (W, h) if h <= H else (half(H * a), H)                    # GameView.fit
def frame(a):
    """what Native.copyFx would give, with nothing in it but the picture"""
    h, w = a.shape[:2]; head = np.zeros(16, '<i4'); head[1:3] = w, h; return head.tobytes() + bytes(32 * 16 * 4) + np.dstack([a, np.full((h, w), 255, np.uint8)]).tobytes()


def one(job):
    """the card in each look on one screen: {look: picture}"""
    d, run, name, w, h, (W, H) = job; t = tempfile.mkdtemp(dir=d); f = t + '/card.fx'; open(f, 'wb').write(frame(E.card(w, h)))
    r = subprocess.run(['bash', run, str(W), str(H)] + ['%s|%s/%d.png|none|%d' % (f, t, i, i) for i in range(4)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=dict(os.environ, LP_NUM_THREADS='4'))
    if r.returncode: raise SystemExit(name + ': ' + r.stdout[-800:])
    return name, w, h, [np.array(Image.open('%s/%d.png' % (t, i)).convert('RGB')) for i in range(4)]


if __name__ == '__main__':
    d = tempfile.mkdtemp(prefix='looklight')
    try:
        subprocess.run(['bash', HERE + '/fx/build.sh'], check=True, stdout=subprocess.DEVNULL, env=dict(os.environ, FX_OUT=d + '/gl'))
        if len(sys.argv) > 1: shutil.copy(sys.argv[1], d + '/GameFx.java'); subprocess.run(['javac', '-nowarn', '-encoding', 'UTF-8', '-cp', d + '/gl/cls', '-d', d + '/gl/cls', d + '/GameFx.java'], check=True)
        jobs = []
        for s, z in E.SCREENS.items():
            w = wide(*z); jobs.append((d, d + '/gl/run.sh', s, w, 207, fit(*z, w * 1.25 / 207))); jobs += [(d, d + '/gl/run.sh', s + ', 4:3', v, 240, fit(*z, 4 / 3)) for v in (256, 320, 364, 512)]     # play; WIDE off, movies, file select, title
        with ThreadPoolExecutor(4) as P:
            for name, w, h, p in P.map(one, jobs):
                E.same(ck, name, p[0], w, h)
                if min(p[0].shape[1] / w, p[0].shape[0] / h) < 2: continue                            # the pattern fades out from 3 to 1 on and is gone at 1.5: what is left here is rounding
                for i, k in enumerate(E.KINDS): E.judge(ck, name, p[i + 1], w, h, k)
    finally: shutil.rmtree(d)
    print('SCREEN LOOK, its light and lines: %d checks, %d failed' % (n, len(bad))); sys.exit(1 if bad else 0)
