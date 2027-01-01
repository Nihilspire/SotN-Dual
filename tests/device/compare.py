"""compare.py - a device's pictures of the playthrough (duo.py) beside the PC app's of the same frames (tests/playthrough/replay.py).

  compare.py pack [STEP ...]        the device's PNGs as JPEGs (as the PC's are), to save room
  compare.py look [STEP ...]        how unlike the two are: for each picture the mean difference (0-255) and the worst of its 32 x 18 (below: 16 x 12) fields; WORST=n lists so many (12)
  compare.py pair STEP FRAME ...    the device's, the PC's and the difference (x4) one below the other, upper and lower screen: play/device/STEP_FRAME.png
  compare.py sheet [STEP ...]       the device's pictures, small, as sheets: play/device/STEP_sheet_K.jpg
Pictures hold game art: they stay in the work folder."""
import concurrent.futures as cf, glob, json, os, sys
import numpy as np
from PIL import Image, ImageDraw
PLAY = os.path.expanduser(os.environ.get('PLAY', '~/sotn-work/play')).rstrip('/') + '/'; DEV, PC = PLAY + 'device/', PLAY + 'app/'
SMALL = {0: (480, 270, 15), 1: (320, 240, 20)}


def pic(d, n, f, k):
    for e in ('.jpg', '.png'):
        p = '%s%s/%06d_%d%s' % (d, n, f, k, e)
        if os.path.exists(p): return Image.open(p).convert('RGB')


def pack(p):
    q = p[:-4] + '.jpg'; Image.open(p).convert('RGB').save(q, quality=93); os.remove(p); return 1


def frames(n): return sorted({int(os.path.basename(p)[:6]) for p in glob.glob(DEV + n + '/[0-9]*_0.*')})


def far(n, f, k):
    """(mean difference, worst field, where) of the two pictures made small; None: one of them isn't there"""
    a, b = pic(DEV, n, f, k), pic(PC, n, f, k); w, h, q = SMALL[k]
    if a is None or b is None: return None
    a, b = (np.asarray(x.resize((w, h), Image.BOX), np.int16) for x in (a, b)); d = np.abs(a - b).mean(2); g = d.reshape(h // q, q, w // q, q).mean((1, 3)); y, x = np.unravel_index(int(g.argmax()), g.shape); return float(d.mean()), float(g.max()), (int(x), int(y))


def look(n):
    F = frames(n); R = {k: [(f, r) for f in F for r in [far(n, f, k)] if r] for k in (0, 1)}; return n, R


def pair(n, f):
    L = []
    for k in (0, 1):
        a, b = pic(DEV, n, f, k), pic(PC, n, f, k); w = 960 if k == 0 else 640; s = (w, w * a.height // a.width); a = a.resize(s, Image.LANCZOS); b = b.resize(s, Image.LANCZOS) if b else Image.new('RGB', s)
        d = Image.fromarray(np.clip(np.abs(np.asarray(a, np.int16) - np.asarray(b, np.int16)) * 4, 0, 255).astype(np.uint8)); I = Image.new('RGB', (w, s[1] * 3 + 8), (200, 60, 200)); [I.paste(x, (0, i * (s[1] + 4))) for i, x in enumerate((a, b, d))]; L.append(I)
    I = Image.new('RGB', (sum(x.width for x in L) + 8, max(x.height for x in L)), (20, 20, 24)); x = 0
    for i in L: I.paste(i, (x, 0)); x += i.width + 8
    p = '%s%s_%06d.png' % (DEV, n, f); I.save(p); return p


def sheet(n, per=6, rows=5):
    l = json.load(open(DEV + n + '/log.json')); C = [(int(f), e['why']) for f, e in l['at'].items()]; O = []
    for k in range(0, len(C), per * rows):
        q = C[k:k + per * rows]; w, h = 484, 270 + 16 + 182; I = Image.new('RGB', (w * per, h * -(-len(q) // per)), (20, 20, 24)); g = ImageDraw.Draw(I)
        for j, (f, why) in enumerate(q):
            x, y = j % per * w, j // per * h; g.text((x + 2, y + 1), '%d %s' % (f, why), fill=(240, 240, 230)); u, d = pic(DEV, n, f, 0), pic(DEV, n, f, 1)
            if u: I.paste(u.resize((480, 270), Image.LANCZOS), (x, y + 14))
            if d: I.paste(d.resize((240, 180), Image.LANCZOS), (x + 120, y + 14 + 272))
        p = '%s%s_sheet_%d.jpg' % (DEV, n, k // (per * rows)); I.save(p, quality=88); O.append(p)
    return O


if __name__ == '__main__':
    what, a = sys.argv[1], sys.argv[2:]; N = a or sorted({os.path.basename(os.path.dirname(p)) for p in glob.glob(DEV + '*/log.json')})
    with cf.ProcessPoolExecutor(int(os.environ.get('JOBS', '6'))) as X:
        if what == 'pack': print(sum(X.map(pack, [p for n in N for p in glob.glob(DEV + n + '/*.png')], chunksize=4)), 'packed')
        elif what == 'look':
            A = {0: [], 1: []}
            for n, R in X.map(look, N):
                for k in (0, 1): A[k] += [(n, f, *r) for f, r in R[k]]
                print('%-11s %3d stops; ' % (n, len(R[0])) + '; '.join('%s: mean %.2f, worst picture %.2f, worst field %.1f' % (('above', 'below')[k], np.mean([r[0] for f, r in R[k]] or [0]), max([r[0] for f, r in R[k]] or [0]), max([r[1] for f, r in R[k]] or [0])) for k in (0, 1)))
            for k in (0, 1): print(('ABOVE', 'BELOW')[k], 'the most unlike:'); [print('   %-11s %6d  mean %5.2f  field %5.1f at %s' % x) for x in sorted(A[k], key=lambda x: -x[3])[:int(os.environ.get('WORST', '12'))]]
        elif what == 'pair': [print(pair(a[0], int(f))) for f in a[1:]]
        elif what == 'sheet': [print('\n'.join(o)) for o in X.map(sheet, N)]
        else: print(__doc__)
