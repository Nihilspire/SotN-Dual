#!/usr/bin/env python3
"""Framed rooms (0.6) on the PC: the camera stops so the 16:9 view ends at the room's edge (game art: local only).

  sotn_frame_test.py OUTDIR CARD.srm STATE "steps" [framed=1]
Steps as sotn_wide_test.py (R/L/U/D<frames>, J, r/l<frames>, W<frames>), and A<n>: attack n times. Env: WIDE (342),
GILDED (0 black, 1 the bronze line), THREAD, SEQ=1 (a picture every frame). Every frame it logs g_Tilemap scrollX, the
camera's bounds (x, width), Alucard's place and the room (left, top). Each step ends with a shot OUTDIR/frame_<n>.png.
Checks, each frame, in play:
  - a room 342 or more wide: scrollX stays in x + 43 .. width - 299 (the view inside the room);
  - a narrower one: the game's own (x .. width - 256);
  - scrollX never jumps more than 16 px in a frame within a room (a room change may jump: it's a new room).
Not while the game is at a door: there the room's numbers change a few frames before the camera does.
"""
import subprocess, os, sys, struct
from PIL import Image
OUT, CARD, STATE, STEPS = sys.argv[1:5]
FRAMED = int(sys.argv[5]) if len(sys.argv) > 5 else 1
WIDE = int(os.environ.get('WIDE', '342'))   # 0.8: the wide width (the app picks it from the screen's shape)
M = (WIDE - 256) // 2
SEQ = os.environ.get('SEQ')                       # SEQ=1: a picture every frame too, OUTDIR/seq_<frame>.png (transitions)
B = os.path.expanduser('~/sotn-work/b/work/host'); W = os.path.expanduser('~/sotn-work')
K = {'R': 0x80, 'L': 0x40, 'U': 0x10, 'D': 0x20}
p = subprocess.Popen(['./drive'], cwd=B, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
def c(cmd): p.stdin.write(cmd + '\n'); p.stdin.flush(); return p.stdout.readline().strip()
c('init %s/sys %s/run' % (W, W))
for k, v in [('pcsx_rearmed_bios', 'auto'), ('pcsx_rearmed_frameskip_type', 'disabled'), ('pcsx_rearmed_memcard1', 'libretro'),
             ('pcsx_rearmed_memcard2', 'disabled'), ('pcsx_rearmed_show_bios_bootlogo', 'disabled'),
             ('pcsx_rearmed_gpu_thread_rendering', os.environ.get('THREAD', 'auto'))]:
    c('var %s %s' % (k, v))
c('load %s/disc/sotn.cue %s/saves/%s 0' % (W, W, CARD))
c('framed %d' % FRAMED)
c('borders %s' % os.environ.get('GILDED', '0'))   # 0.7: GILDED=1 for the HUD's gilded frame round the borders
c('wide %d 1' % WIDE)
st = STATE if STATE.startswith('/') else '%s/states/%s' % (W, STATE)
c('loadstate %s' % st)
def rd(a, n): return bytes.fromhex(c('read %x %d' % (a, n)))
def s32(a): return struct.unpack('<i', rd(a, 4))[0]
def s16(a): return struct.unpack('<h', rd(a, 2))[0]
log, bad, prev = [], [], None
def frame():
    global prev
    c('run 1')
    st = s32(0x8003C734)
    sx, x, w = s16(0x8007308E), s32(0x800730C0), s32(0x800730C8)
    room = (s32(0x800730B0), s32(0x800730B4))
    px = s32(0x800973F0)
    if st == 2 and w > x and s32(0x8003C9A4) != 3:   # 3: at a door, where the room's numbers are the next one's a few frames before the camera is
        lo, hi = (x + M, w - 256 - M) if w - x >= 256 + 2 * M else (x, w - 256)
        if FRAMED and not (lo <= sx <= hi):
            bad.append('frame %d room %s: scroll %d outside %d..%d (x %d, width %d)' % (len(log), room, sx, lo, hi, x, w))
        if prev and prev[1] == room and abs(sx - prev[0]) > 16:
            bad.append('frame %d room %s: scroll jumped %d -> %d' % (len(log), room, prev[0], sx))
    prev = (sx, room)
    log.append((st, sx, x, w, room, px))
    if SEQ:
        c('shot /tmp/seq_%d.ppm' % os.getpid()); Image.open('/tmp/seq_%d.ppm' % os.getpid()).save('%s/seq_%04d.png' % (OUT, len(log)))
c('run 10')
n = 0
for s in STEPS.split(','):
    if s[0] in K: c('btn %x' % K[s[0]]); [frame() for _ in range(int(s[1:]))]; c('btn 0')
    elif s[0] == 'J': c('btn 1'); [frame() for _ in range(12)]; c('btn 0'); [frame() for _ in range(30)]
    elif s[0] in 'rl': c('btn %x' % (K[s[0].upper()] | 1)); [frame() for _ in range(int(s[1:]))]; c('btn 0')
    elif s[0] == 'W': [frame() for _ in range(int(s[1:]))]
    elif s[0] == 'A':                              # A<n>: attack (Square) n times
        for _ in range(int(s[1:])): c('btn 2'); [frame() for _ in range(4)]; c('btn 0'); [frame() for _ in range(16)]
    for _ in range(4): frame()
    c('shot /tmp/frame_%d_%d.ppm' % (os.getpid(), n))
    Image.open('/tmp/frame_%d_%d.ppm' % (os.getpid(), n)).save('%s/frame_%d.png' % (OUT, n)); os.remove('/tmp/frame_%d_%d.ppm' % (os.getpid(), n))
    st, sx, x, w, room, px = log[-1]
    print('step %d %-6s room %s  x %d width %d (%d wide)  scroll %d  Alucard %d' % (n, s, room, x, w, w - x, sx, px))
    n += 1
p.stdin.write('diag\n'); p.stdin.flush()
while True:
    l = p.stdout.readline()
    if not l or l.startswith('<<end>>'): break
    if l.startswith('wide:'): print(l.strip())
c('quit')
rooms = []
for e in log:
    if not rooms or rooms[-1][0] != e[4]: rooms.append([e[4], e[2], e[3], e[1], e[1]])
    rooms[-1][3] = min(rooms[-1][3], e[1]); rooms[-1][4] = max(rooms[-1][4], e[1])
for r in rooms: print('room %s: x %d width %d, scroll went %d..%d' % tuple(r))
print('%d frames, %d problems' % (len(log), len(bad)))
for b in bad[:20]: print('  ' + b)
