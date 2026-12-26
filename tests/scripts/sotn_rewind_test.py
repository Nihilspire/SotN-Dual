#!/usr/bin/env python3
"""REWIND on the PC (0.5): walks, rewinds and checks it lands where it was (game art: local only).

  sotn_rewind_test.py CARD.srm STATE [OUTDIR]
1. Takes a state every 2 frames and walks right 120 frames, then 4 still: keeps Alucard's place (A) and RAM.
2. Walks left 120 frames (B), then holds REWIND for 62 frames (half way, the picture is the one 60 frames into the walk): 2 frames back a step, so back past the left walk to A.
   Alucard must be at A's place again, and the RAM must match A's but for what one frame with no buttons changes.
3. Lets go and walks right 60 frames: play goes on from there.
4. Holds REWIND far past the start: the last step says 0 (no further back); with REWIND off nothing is kept (-1).
Prints the history's size, a state's bytes and the time to take one. With OUTDIR, shots at A, B, after the rewind.
"""
import subprocess, os, sys, struct, hashlib
CARD, STATE = sys.argv[1:3]
OUT = sys.argv[3] if len(sys.argv) > 3 else None
B = os.path.expanduser('~/sotn-work/b/work/host'); W = os.path.expanduser('~/sotn-work')
p = subprocess.Popen(['./drive'], cwd=B, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
def c(cmd): p.stdin.write(cmd + '\n'); p.stdin.flush(); return p.stdout.readline().strip()
c('init %s/sys %s/run' % (W, W))
for k, v in [('pcsx_rearmed_bios', 'auto'), ('pcsx_rearmed_frameskip_type', 'disabled'), ('pcsx_rearmed_memcard1', 'libretro'),
             ('pcsx_rearmed_memcard2', 'disabled'), ('pcsx_rearmed_show_bios_bootlogo', 'disabled'),
             ('pcsx_rearmed_gpu_thread_rendering', os.environ.get('THREAD', 'auto'))]:
    c('var %s %s' % (k, v))
c('load %s/disc/sotn.cue %s/saves/%s 0' % (W, W, CARD))
c('framed %s' % os.environ.get('FRAMED', '1'))   # 0.6: rooms framed (the camera code patched) unless FRAMED=0
c('wide %s 1' % os.environ.get('WIDE', '342'))
st = STATE if STATE.startswith('/') else '%s/states/%s' % (W, STATE)
c('loadstate %s' % st)
c('rewind 1 2 64')
def rd(a, n): return bytes.fromhex(c('read %x %d' % (a, n)))
def place(): return struct.unpack('<HH', rd(0x800973F0, 2) + rd(0x800973F4, 2)) + (struct.unpack('<h', rd(0x8007308E, 2))[0],)
def info(): return [int(v) for v in c('rwinfo').split()]
def shotdiff(a, b):
    from PIL import Image, ImageChops
    d = ImageChops.difference(Image.open(a).convert('RGB'), Image.open(b).convert('RGB'))
    return sum(1 for q in d.getdata() if q != (0, 0, 0))
def shot(n):
    c('shot /tmp/rw_%s.ppm' % n)   # the driver's paths can't hold spaces
c('run 10')
c('btn 80'); c('run 120'); c('btn 0'); c('run 4')
a = place(); c('dumpram /tmp/rw_a.bin'); shot('a')
c('btn 40'); c('run 60'); m = place(); c('shot /tmp/rw_m.ppm'); c('run 60'); c('btn 0')
b = place(); shot('b')
i0 = info()
print('A (x, y, scroll)', a, '| B', b, '| history: states %d, %d KB, state %d bytes, take %d us (mean %d), %d B a delta, VRAM in the state at %d, in play %d' % (i0[0], i0[1], i0[2], i0[3], i0[4], i0[5], i0[9] & 0x3fffffff if i0[9] >= 0 else i0[9], i0[9] >> 30 & 1))
c('rwhold 1'); c('run 31'); rm = place(); c('shot /tmp/rw_rm.ppm'); c('run 31'); c('rwhold 0')
r = place(); shot('r')
print('half way back:', rm, 'and on the way there:', m, '| pixels unlike: %d' % shotdiff('/tmp/rw_m.ppm', '/tmp/rw_rm.ppm'))
c('dumpram /tmp/rw_r.bin')
ra, rr = open('/tmp/rw_a.bin', 'rb').read(), open('/tmp/rw_r.bin', 'rb').read()
diff = sum(1 for i in range(0, len(ra), 4) if ra[i:i + 4] != rr[i:i + 4])
i1 = info()
print('after 62 frames of REWIND:', r, '| last step', i1[8], '| words of RAM unlike A: %d of %d' % (diff, len(ra) // 4))
print('back at A' if r[:2] == a[:2] and r[2] == a[2] else 'NOT at A', '| picture: %d pixels unlike A' % shotdiff('/tmp/rw_a.ppm', '/tmp/rw_r.ppm'))
c('btn 80'); c('run 60'); c('btn 0')
print('walked on after:', place())
c('rwhold 1'); c('run 400'); c('rwhold 0')
print('held far past the start: last step', info()[8], '(0 = no further back), at', place())
c('rewind 0 2 64'); c('rwhold 1'); c('run 2'); c('rwhold 0')
print('REWIND off: states', info()[0], 'last', info()[8])
c('quit')
if OUT:
    from PIL import Image
    for n in 'abr':
        f = '/tmp/rw_%s.ppm' % n
        if os.path.exists(f): Image.open(f).save('%s/rw_%s.png' % (OUT, n)); os.remove(f)
