#!/usr/bin/env python3
"""States all over both castles, for tests that want many rooms (0.21; game data, so local only).

  sotn_warp.py CARD.srm STATE OUTDIR FIRST LAST [inv]
  sotn_warp.py CARD.srm STATE OUTDIR rooms STAGE(hex):ROOM:X:Y ...     any room of a stage, Alucard at (X, Y) in it (states s<stage>_<room>)
Sends the game through its own stage teleports (sotn-decomp dra/5087C.c D_800A245C, picked by D_8006C374, and
g_GameStep 4 = Play_PrepareNextStage) and keeps a state OUTDIR/w<n>.state (r<n> with "inv", the inverted castle) once play
has settled. Prints the stage, room and what the room's own tiles say of water. HP is kept full."""
import os, struct, subprocess, sys
CARD = os.environ.get('CARD', '1782.srm')
W = os.path.expanduser('~/sotn-work'); B = W + '/b/work/host'
class Drive:
    def __init__(self, tag='t', thread='disabled'):
        run = '%s/run/%s' % (W, tag); os.makedirs(run, exist_ok=True)
        self.p = subprocess.Popen(['./drive'], cwd=B, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        self.c('init %s/sys %s' % (W, run))
        for k, v in [('pcsx_rearmed_bios', 'auto'), ('pcsx_rearmed_frameskip_type', 'disabled'), ('pcsx_rearmed_memcard1', 'libretro'),
                     ('pcsx_rearmed_memcard2', 'disabled'), ('pcsx_rearmed_show_bios_bootlogo', 'disabled'),
                     ('pcsx_rearmed_gpu_thread_rendering', thread)]:
            self.c('var %s %s' % (k, v))
        card = '%s/card.srm' % run
        open(card, 'wb').write(open('%s/saves/%s' % (W, CARD), 'rb').read())     # a copy: play may save
        self.c('load %s/disc/sotn.cue %s 0' % (W, card))
    def c(self, s):
        self.p.stdin.write(s + '\n'); self.p.stdin.flush(); a = self.p.stdout.readline().strip()
        assert a != '0' or not s.startswith('loadstate'), 'the state did not load: ' + s          # the driver only says 0, and a test would go on from wherever the game was (0.27)
        return a
    def rd(self, a, n): return bytes.fromhex(self.c('read %x %d' % (a, n)))
    def u32(self, a): return struct.unpack('<I', self.rd(a, 4))[0]
    def w32(self, a, v): self.c('write %x %s' % (a, struct.pack('<I', v & 0xffffffff).hex()))
def water(d):
    t = struct.unpack('<11I', d.rd(0x80073084, 44)); fg, td, w, h = t[0], t[1], t[8] * 16, t[9] * 16
    if not (0x80000000 <= fg < 0x80200000) or not (0x80000000 <= td < 0x80200000) or w * h > 40000: return '?'
    col = d.rd(d.u32(td + 12), 4096); m = struct.unpack('<%dH' % (w * h), d.rd(fg, w * h * 2)); n = {}
    for v in m:
        k = col[v] if v < 4096 else 0
        if k & 0x80 and k & 0x7F in (0x6A, 0x6D, 0x79, 0x74, 0x75, 0x76, 0x77): n[k & 0x7F] = n.get(k & 0x7F, 0) + 1
    return ' '.join('%02x:%d' % e for e in sorted(n.items())) or '-'
if __name__ == '__main__':
    CARD, STATE, OUT = sys.argv[1:4]; os.makedirs(OUT, exist_ok=True)
    rooms = [r.split(':') for r in sys.argv[5:]] if sys.argv[4] == 'rooms' else None
    INV = not rooms and len(sys.argv) > 6
    d = Drive('warp%d' % os.getpid())
    st = STATE if STATE.startswith('/') else '%s/states/%s' % (W, STATE)
    for n in rooms or range(int(sys.argv[4]), int(sys.argv[5]) + 1):
        d.c('loadstate ' + st); d.c('run 4')
        d.w32(0x8003C730, 0)
        if rooms:                             # the teleport table's first entry made to lead there
            sid, rm, x, y = int(n[0], 16), int(n[1]), int(n[2]), int(n[3]); INV = sid & 0x20; name = 's%02x_%d' % (sid, rm); n = 0
            d.c('write 800A245C ' + struct.pack('<5H', x, y, rm * 8, sid & ~0x20, sid & ~0x20).hex())
        else: name = '%s%d' % ('r' if INV else 'w', n)
        s = d.u32(0x800974A0); d.w32(0x800974A0, s | 0x20 if INV else s & ~0x20)
        # the stage's graphics first, as its loading room would (0.21: without them every tile is another stage's)
        to = struct.unpack('<H', d.rd(0x800A245C + 10 * n + 8, 2))[0] ^ (0x20 if INV else 0)
        d.w32(0x80097918, to); d.w32(0x8006BAFC, 3); d.w32(0x8006C398, 1)
        for i in range(60):
            d.c('run 10')
            if i > 2 and not d.u32(0x8006C3B0) and not d.u32(0x8006C398): break
        d.w32(0x8003C730, 0); d.w32(0x800974A0, s | 0x20 if INV else s & ~0x20)
        d.w32(0x8006C374, n); d.w32(0x80073060, 4)
        ok = 0
        for i in range(60):
            d.c('run 20')
            if d.u32(0x8003C734) != 2: break
            if d.u32(0x80073060) == 3 and i > 4: ok += 1
            if ok == 8: break
        hp = d.u32(0x80097BA4); d.w32(0x80097BA0, hp)
        d.c('save %s/%s.state' % (OUT, name)); d.c('shot %s/%s.ppm' % (OUT, name))
        print(name, 'state', d.u32(0x8003C734), 'step', d.u32(0x80073060), 'stage %02x' % d.u32(0x800974A0), 'room', d.u32(0x800730B0), d.u32(0x800730B4),
              'size', d.u32(0x800730A4), d.u32(0x800730A8), 'hp', d.u32(0x80097BA0), 'water', water(d), flush=True)
    d.c('quit')
