"""ep_clock.py [NAME] - the water's, mist's and dust's patterns go by a clock of frames. Where it starts again every pattern jumps in one frame, so it may only do that where the picture changes anyway
(until 0.23 it did every 100,000 frames, 28 minutes, wherever he stood). One still picture of a room with water, the clock set just before each number where it could start again: no frame may change more
than the others do; and going to another room does start it again."""
from ep_lib import *
import ep_var
tag = sys.argv[1] if len(sys.argv) > 1 else 'app'; PRIV = 'gx, gy, inv, tick;'
M = json.load(open(D + 'p_%s.json' % 'app')); wet = max((n for n in M if M[n].get('water|0') and n.startswith('09')), key=lambda n: M[n]['water|0']['much']); other = next(n for n in M if n.startswith('07'))
def runs(at, files, n):
    fx = Fx(build('clock', ep_var.V.get(tag, []) + [(PRIV, 'gx, gy, inv, tick = %d;' % at)], ep_var.src(tag))); out = [lum(P[0].astype(float)).copy() for h, P in fx.draw([PIC + f + '.fxz' for f in files], ['water+air|0'], 1, n)]; fx.close()
    return np.array([np.abs(a - b).mean() for a, b in zip(out[1:], out)])
bad = 0
for at in (0, 19980, 99980, 999000):
    c = runs(at, [wet], 60); c = c[4:]; worst = c.max() / np.median(c); bad += worst > 1.6; print('%s, the clock from %7d: a frame changes %.3f, the most %.3f (x%.2f) %s' % (wet, at, np.median(c), c.max(), worst, 'JUMPS' if worst > 1.6 else 'ok'))
a = runs(20100, [other] * 3 + [wet] * 27, 30); b = runs(-1, [other] * 3 + [wet] * 27, 30)          # both at 0 on the first picture
again = np.abs(a - b).max() < 1e-9; print('another room starts it again:', again); sys.exit(bool(bad) or not again)
