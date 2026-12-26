#!/usr/bin/env python3
"""A relic picked up (0.17) on the PC: the game's own relic orb put on Alucard, for each relic the save hasn't got.

  sotn_relic_test.py CARD.srm STATE [OUTDIR]      (a state in the Castle Entrance, NP3: save 2666's)
The orb's code is entity 0x0B of the stage's table, found by the table's entity 0x18 (the water, as sotn_water_test.py finds it).
Checks relicGot: the relic, once, with the game's "Obtained" orb running; -2 after a state load; nothing for a relic written
straight into g_Status (a save, the shop, a cheat) or for no pickup. OUTDIR: shots (game art: local only).
"""
import subprocess, os, sys, struct
CARD, STATE = sys.argv[1], sys.argv[2]; OUT = sys.argv[3] if len(sys.argv) > 3 else None
B = os.path.expanduser('~/sotn-work/b/work/host'); W = os.path.expanduser('~/sotn-work')
ENT, ESZ, REL = 0x800733D8, 0xBC, 0x80097964
p = subprocess.Popen(['./drive'], cwd=B, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
def c(cmd): p.stdin.write(cmd + '\n'); p.stdin.flush(); return p.stdout.readline().strip()
rd = lambda a, n: bytes.fromhex(c('read %x %d' % (a, n)))
u32 = lambda a: struct.unpack('<I', rd(a, 4))[0]
fails = 0
def check(n, ok, i=''):
    global fails
    print('%s %s %s' % ('PASS' if ok else 'FAIL', n, i)); fails += not ok
c('init %s/sys %s/run' % (W, W))
for k, v in [('pcsx_rearmed_bios', 'auto'), ('pcsx_rearmed_frameskip_type', 'disabled'), ('pcsx_rearmed_memcard1', 'libretro'), ('pcsx_rearmed_memcard2', 'disabled')]: c('var %s %s' % (k, v))
c('load %s/disc/sotn.cue %s/saves/%s 0' % (W, W, CARD)); c('wide 294 1')
load = lambda: c('loadstate %s/states/%s' % (W, STATE))
def frames(n):
    got = []
    for i in range(n):
        c('run 1'); v = int(c('relicgot'))
        if v != -1: got.append((i, v))
    return got
load(); g = frames(60); check('a state loaded: the box away, no relic', [v for _, v in g] == [-2], g)
wd = struct.unpack('<%dI' % 0x20000, rd(0x80180000, 0x80000))
site = next(i for i, x in enumerate(wd) if x == 0x24E7FFDA)
fn = next(i for i in range(site, site - 300, -1) if wd[i] >> 16 == 0x27BD and wd[i] & 0x8000)
tab = next(i for i, x in enumerate(wd) if x == 0x80180000 + 4 * fn) - 0x17
orb = wd[tab + 0x0A]; print('relic orb code %08x' % orb)
have = rd(REL, 30)
for r in [i for i in range(30) if not have[i] & 1 and i not in (23, 24)]:
    load(); frames(20)
    slot = next(e for e in range(160, 255) if u32(ENT + e * ESZ + 0x28) == 0); e = ENT + slot * ESZ
    x, y = rd(ENT + 2, 2), rd(ENT + 6, 2)
    c('write %x %s' % (e, '00' * ESZ))
    for o, v in [(2, x), (6, y), (0x26, struct.pack('<H', 0x0B)), (0x28, struct.pack('<I', orb)), (0x30, struct.pack('<H', r))]: c('write %x %s' % (e + o, v.hex()))
    g = frames(60)
    if OUT and r in (13, 26): c('shot /tmp/relic.ppm'); subprocess.run([sys.executable, '-c', "from PIL import Image; Image.open('/tmp/relic.ppm').save('%s/relic_%d.png')" % (OUT, r)])
    g += frames(120)
    check('relic %2d picked up: told once' % r, [v for _, v in g] == [r] and rd(REL + r, 1)[0] & 1, g)
load(); frames(20); c('write %x 03' % (REL + 16)); g = frames(60); check('a relic written straight in (shop, save, cheat): nothing', g == [], g)
c('quit'); print('%d failed' % fails if fails else 'all passed'); sys.exit(1 if fails else 0)
