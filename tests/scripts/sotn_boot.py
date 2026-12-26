#!/usr/bin/env python3
# First boot of Symphony of the Night in sotn-dual's desktop driver, unchanged fork. Shots as PNGs into the
# project's Renders folder (game art: local only).
import subprocess, os, sys, shutil
from PIL import Image
B = os.path.expanduser('~/sotn-work/b/work/host')
W = os.path.expanduser('~/sotn-work')
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
os.makedirs(W + '/sys', exist_ok=True); os.makedirs(W + '/run', exist_ok=True)
CROSS, SQUARE, SEL, START, UP, DOWN, LEFT, RIGHT, CIRCLE, TRI, L1, R1 = [1 << i for i in range(12)]

class D:
    def __init__(s):
        s.p = subprocess.Popen(['./drive'], cwd=B, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        s.f = 0
    def c(s, cmd):
        s.p.stdin.write(cmd + '\n'); s.p.stdin.flush(); return s.p.stdout.readline().strip()
    def run(s, n):
        s.c('run %d' % n); s.f += n
    def shot(s, name):
        ppm = W + '/run/%s.ppm' % name
        r = s.c('shot ' + ppm)
        im = Image.open(ppm); im.save(os.path.join(OUT, '%s.png' % name)); os.remove(ppm)
        print('%6d  %-24s %s' % (s.f, name, r), flush=True)
        return im
    def tap(s, m, hold=4, after=30):
        s.c('btn %x' % m); s.run(hold); s.c('btn 0'); s.run(after)

mode = sys.argv[2] if len(sys.argv) > 2 else 'new'
card = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != 'blank' else ''
d = D()
print(d.c('init %s/sys %s/run' % (W, W)))
# the core settings MainActivity.applyCoreVars sets before a load
for k, v in [('pcsx_rearmed_bios', 'auto'), ('pcsx_rearmed_frameskip_type', 'disabled'),
             ('pcsx_rearmed_neon_enhancement_enable', 'disabled'), ('pcsx_rearmed_memcard1', 'libretro'),
             ('pcsx_rearmed_memcard2', 'disabled'), ('pcsx_rearmed_show_bios_bootlogo', 'disabled'),
             ('pcsx_rearmed_spu_interpolation', 'simple')]:
    d.c('var %s %s' % (k, v))
srm = W + '/run/card.srm'
if card: shutil.copy(card, srm)
elif os.path.exists(srm): os.remove(srm)
print('load:', d.c('load %s/disc/sotn.cue %s 0' % (W, srm)))
print('gameid:', d.c('gameid'))
print('card:', d.c('cardstatus'))
if mode == 'new':
    for i in range(12):
        d.run(300); d.shot('boot_%02d' % i)
    # through the title: START until the menu, shots between
    for i in range(10):
        d.tap(START, after=90); d.shot('start_%02d' % i)
    d.c('save %s/run/title.state' % W)
elif mode == 'load':
    for i in range(7):
        d.run(300)
        if i >= 6: d.tap(START, after=200)
        d.shot('l_boot_%02d' % i)
    seq = sys.argv[4] if len(sys.argv) > 4 else 'x,x,x,x,x,x'
    names = {'x': CROSS, 'o': CIRCLE, 's': START, 'u': UP, 'd': DOWN, 'l': LEFT, 'r': RIGHT, 't': TRI}
    for i, k in enumerate(seq.split(',')):
        if k.startswith('w'): d.run(int(k[1:]))
        else: d.tap(names[k], after=90)
        d.shot('l_%02d_%s' % (i, k))
    for i in range(4):
        d.run(300); d.shot('l_after_%d' % i)
    # walk: right then left, a jump, to see play take input
    d.c('btn %x' % RIGHT); d.run(90); d.shot('l_walk_r'); d.c('btn 0')
    d.tap(CROSS, hold=10, after=20); d.shot('l_jump')
    d.c('btn %x' % LEFT); d.run(90); d.c('btn 0'); d.run(10); d.shot('l_walk_l')
    os.makedirs(W + '/states', exist_ok=True)
    tag = os.path.splitext(os.path.basename(card))[0] if card else 'newgame'
    print('state:', d.c('save %s/states/%s_f%d.state' % (W, tag, d.f)))
    print('ram 0x80097BA0 (hp..):', d.c('read 80097ba0 32'))
    print('room 0x80073084:', d.c('read 80073084 4'))
print(d.c('quit'))
