#!/usr/bin/env python3
"""0.21: the picture under the effects is 0.20's, and they only touch play.   sotn_fx_test.py STATE...   (CARD, THREAD)
For each state, the same buttons twice, every tenth frame compared pixel for pixel:
  43    4:3: the effects off (no wide picture at all, as 0.20) and on (the wide renderer at the game's own 256 columns)
  wide  16:9 (294): off and on
  back  16:9 through REWIND: 60 frames on, 40 held back, 20 on, off and on
and how many of the frames copyFx had something to light in (0 in menus, movies, the ending)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sotn_warp import Drive
from sotn_fx_dump import shot
d = Drive('fxt%d' % os.getpid(), os.environ.get('THREAD', 'auto')); d.c('framed 1'); d.c('borders 1'); bad = 0
def go(st, w, on, back):
    d.c('fx %d' % on); d.c('wide %d %d' % (w if w > 256 or on else 0, w > 256)); d.c('rewind %d 2 64' % back); d.c('loadstate ' + st); d.c('run 6'); f = []; lit = 0
    def look():
        f.append(shot(d, 't'))
        return int(d.c('fxshot /tmp/fxt_%d.fx' % os.getpid())) > 0
    for i in range(6):
        d.c('btn %x' % (0 if i % 3 == 2 else 0x81 if i % 3 == 1 else 0x80)); d.c('run 10'); lit += look()
    d.c('btn 0')
    if back:
        d.c('rwhold 1')
        for i in range(10): d.c('run 4'); lit += look()
        d.c('rwhold 0')
        for i in range(4): d.c('run 5'); lit += look()
    return f, lit
for st in sys.argv[1:]:
    out = []
    for name, w, back in (('43', 256, 0), ('wide', 294, 0), ('back', 294, 1)):
        (a, _), (b, lit) = go(st, w, 0, back), go(st, w, 1, back)
        n = sum(int((x != y).any(-1).sum()) if x.shape == y.shape else 10 ** 6 for x, y in zip(a, b)); moved = sum(int((x != y).any()) for x, y in zip(a, a[1:]) if x.shape == y.shape)
        bad += n > 0; out.append('%s %d off (lit %d of %d, %d moved)' % (name, n, lit, len(b), moved))
    print('%-16s %s' % (os.path.basename(st)[:-6], ' | '.join(out)), flush=True)
d.c('quit'); print('PROBLEMS %d' % bad); sys.exit(bad > 0)
