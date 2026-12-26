#!/usr/bin/env python3
"""Plays from a state with the 16:9 picture on and off and keeps the frames side by side (game art: local only).

  sotn_wide_test.py OUT.png CARD.srm STATE [width=342] [popin=1] ["steps"]
Steps as sotn_walk.py (R/L/U/D<frames>, J, r/l<frames>, W<frames>), and S (Start); each run ends with 4 frames standing still.
OUT.png: the 4:3 frame (stretched to its shape) above the wide frame, both at 3x; prints the core's wide line and,
for the middle 256 columns, how many pixels differ from the 4:3 frame (sprites that moved aside, the HUD moved).
"""
import subprocess, os, sys
from PIL import Image, ImageChops
OUT, CARD, STATE = sys.argv[1:4]
WIDTH = int(sys.argv[4]) if len(sys.argv) > 4 else 342
POPIN = int(sys.argv[5]) if len(sys.argv) > 5 else 1
STEPS = sys.argv[6] if len(sys.argv) > 6 else 'W60'
B = os.path.expanduser('~/sotn-work/b/work/host'); W = os.path.expanduser('~/sotn-work')
K = {'R': 0x80, 'L': 0x40, 'U': 0x10, 'D': 0x20}


def play(width):
    p = subprocess.Popen(['./drive'], cwd=B, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    def c(cmd): p.stdin.write(cmd + '\n'); p.stdin.flush(); return p.stdout.readline().strip()
    c('init %s/sys %s/run' % (W, W))
    for k, v in [('pcsx_rearmed_bios', 'auto'), ('pcsx_rearmed_frameskip_type', 'disabled'), ('pcsx_rearmed_memcard1', 'libretro'),
                 ('pcsx_rearmed_memcard2', 'disabled'), ('pcsx_rearmed_show_bios_bootlogo', 'disabled'),
                 ('pcsx_rearmed_gpu_thread_rendering', os.environ.get('THREAD', 'auto'))]:   # THREAD=enabled|disabled
        c('var %s %s' % (k, v))
    c('load %s/disc/sotn.cue %s/saves/%s 0' % (W, W, CARD))
    c('wide %d %d' % (width, POPIN if width else 0))
    st = STATE if STATE.startswith('/') else '%s/states/%s' % (W, STATE)
    c('loadstate %s' % st); c('run 10')
    for s in STEPS.split(','):
        if s[0] in K: c('btn %x' % K[s[0]]); c('run %d' % int(s[1:])); c('btn 0')
        elif s[0] == 'J': c('btn 1'); c('run 12'); c('btn 0'); c('run 30')
        elif s[0] in 'rl': c('btn %x' % (K[s[0].upper()] | 1)); c('run %d' % int(s[1:])); c('btn 0')
        elif s[0] == 'W': c('run %d' % int(s[1:]))
        elif s == 'S': c('btn 8'); c('run 4'); c('btn 0'); c('run 60')   # Start: the pause menu
    c('run 4')
    shown = c('wide %d %d' % (width, POPIN if width else 0))
    t = '/tmp/sotn_wide_%d.ppm' % width
    c('shot %s' % t)
    p.stdin.write('diag\n'); p.stdin.flush()
    diag = []
    while True:
        l = p.stdout.readline()
        if not l or l.startswith('<<end>>'): break
        if l.startswith('wide:'): diag.append(l.strip())
    c('quit')
    im = Image.open(t).convert('RGB'); os.remove(t)
    return im, shown, diag


a, _, _ = play(0)
b, shown, diag = play(WIDTH)
print('4:3 frame', a.size, '| wide frame', b.size, '| shown', shown, '|', ' '.join(diag))
if b.size[0] > a.size[0]:
    m = (b.size[0] - a.size[0]) // 2
    mid = b.crop((m, 0, m + a.size[0], a.size[1]))
    d = ImageChops.difference(a, mid).convert('L').point(lambda v: 255 if v else 0)
    print('middle: %d of %d pixels differ' % (sum(1 for v in d.getdata() if v), a.size[0] * a.size[1]))
S = 3
h = a.size[1] * S
wa = round(h * 4 / 3); wb = round(wa * b.size[0] / a.size[0]) if b.size[0] > a.size[0] else wa
sheet = Image.new('RGB', (max(wa, wb), 2 * h + 8), (40, 40, 40))
sheet.paste(a.resize((wa, h), Image.NEAREST), ((max(wa, wb) - wa) // 2, 0))
sheet.paste(b.resize((wb, h), Image.NEAREST), (0, h + 8))
sheet.save(OUT)
print(OUT)
