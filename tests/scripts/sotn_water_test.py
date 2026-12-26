#!/usr/bin/env python3
"""The merman room's water at 16:9 (0.13) on the PC.

  sotn_water_test.py CARD.srm STATE [OUTDIR]
The state must be in the Castle Entrance (NP3 or NO3; save 2666's state is). The merman room's EntityTransparentWater
(entity 0x18) is put in a free entity slot of the room you're in, the room's right bound (0x800730C8) is pushed out to 1024
so the camera follows Alucard, and he walks right, left and right (save 2666's room is walled: scroll 0 to about 70,
every value mod 38). Every frame it reads
the strips the water drew (its 16 GT4 prims) and checks they reach both wide edges: -m and 256 + m, m = (WIDE - 256) / 2.
Runs twice: pop-in (and the water fix) off, then on. Env WIDE (294, the Duo's). With OUTDIR, a shot of each run (game art:
local only). The water's texture in another room is whatever that room has there: only where it is drawn matters.
"""
import subprocess, os, sys, struct
CARD, STATE = sys.argv[1], sys.argv[2]
OUT = sys.argv[3] if len(sys.argv) > 3 else None
WIDE = int(os.environ.get('WIDE', '294')); M = (WIDE - 256) // 2
B = os.path.expanduser('~/sotn-work/b/work/host'); W = os.path.expanduser('~/sotn-work')
ENT, ESZ = 0x800733D8, 0xBC

def run(popin):
    p = subprocess.Popen(['./drive'], cwd=B, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    def c(cmd): p.stdin.write(cmd + '\n'); p.stdin.flush(); return p.stdout.readline().strip()
    c('init %s/sys %s/run' % (W, W))
    for k, v in [('pcsx_rearmed_bios', 'auto'), ('pcsx_rearmed_frameskip_type', 'disabled'), ('pcsx_rearmed_memcard1', 'libretro'),
                 ('pcsx_rearmed_memcard2', 'disabled'), ('pcsx_rearmed_show_bios_bootlogo', 'disabled')]:
        c('var %s %s' % (k, v))
    c('load %s/disc/sotn.cue %s/saves/%s 0' % (W, W, CARD))
    c('framed 0'); c('wide %d %d' % (WIDE, popin))
    c('loadstate %s' % (STATE if STATE.startswith('/') else '%s/states/%s' % (W, STATE)))
    c('run 10')
    rd = lambda a, n: bytes.fromhex(c('read %x %d' % (a, n)))
    u32 = lambda a: struct.unpack('<I', rd(a, 4))[0]
    s16 = lambda a: struct.unpack('<h', rd(a, 2))[0]
    # the water's code: the site the fix looks for (normal: addiu a3,a3,-38; its prologue before it)
    ovl = rd(0x80180000, 0x80000); wd = struct.unpack('<%dI' % (len(ovl) // 4), ovl)
    site = next(i for i, x in enumerate(wd) if x == 0x24E7FFDA and wd[i + 0x54 // 4] >> 16 == 0x1CE0)
    fn = next(i for i in range(site, site - 200, -1) if wd[i] >> 16 == 0x27BD and (wd[i] & 0x8000))
    fn = 0x80180000 + 4 * fn
    slot = next(e for e in range(160, 255) if u32(ENT + e * ESZ + 0x28) == 0)
    e = ENT + slot * ESZ
    c('write %x %s' % (e, '00' * ESZ))
    c('write %x %s' % (e + 2, struct.pack('<h', 128).hex()))      # posX.i.hi (screen)
    c('write %x %s' % (e + 6, struct.pack('<h', 120).hex()))      # posY.i.hi
    c('write %x %s' % (e + 0x26, struct.pack('<H', 0x18).hex()))  # entityId
    c('write %x %s' % (e + 0x28, struct.pack('<I', fn).hex()))    # pfnUpdate
    c('run 4')
    lo_hi, short, midway = [], 0, []
    def frame():
        nonlocal short
        c('write 800730c8 %s' % struct.pack('<i', 1024).hex())   # the room's right bound pushed out: the camera follows Alucard
        c('run 1')
        prim = u32(e + 0x7C); xs = []
        k = 0
        while prim and k < 16:
            k += 1
            q = rd(prim, 0x34)
            if struct.unpack_from('<H', q, 0x32)[0] != 8:             # not DRAW_HIDE
                xs += [struct.unpack_from('<h', q, o)[0] for o in (8, 0x14)]
            prim = struct.unpack_from('<I', q, 0)[0]
        if xs:
            lo, hi = min(xs), max(xs); lo_hi.append((lo, hi, s16(0x8007308E)))
            if lo > -M or hi < 256 + M:
                # the emulator's frame can end while the game is still in the loop (a slow frame): the strips so far are
                # contiguous, 38 apart, but the loop would go on (the next strip's left edge > the loop's end, -popin*M..0)
                x0s = xs[0::2]; x1s = xs[1::2]
                contiguous = all(x1s[i + 1] == x0s[i] for i in range(len(x0s) - 1))
                if contiguous and x0s[-1] > -M * popin and popin:
                    midway.append((len(lo_hi), lo, hi))
                elif contiguous and x0s[-1] > 0:
                    midway.append((len(lo_hi), lo, hi))
                else:
                    short += 1
    for b, n in [(0x80, 120), (0x40, 160), (0x80, 160)]:
        c('btn %x' % b); [frame() for _ in range(n)]; c('btn 0')
    if OUT: c('shot /tmp/water.ppm'); os.system('python3 -c "from PIL import Image; Image.open(\'/tmp/water.ppm\').save(\'%s/water_popin%d.png\')"' % (OUT, popin))
    # WIDESCREEN off again: the game's own words back at the site (compared with the unpatched run's)
    c('wide %d 0' % WIDE); c('run 3')
    words = rd(0x80180000 + 4 * site - 0x50, 0x100)
    info = ''
    p.stdin.write('diag\n'); p.stdin.flush()
    while True:
        l = p.stdout.readline()
        if not l or l.startswith('<<end>>'): break
        if l.startswith('wide:'): info = l.strip()
    c('quit')
    scrolls = sorted(set(x[2] for x in lo_hi))
    print('pop-in %d: water fn %08x in slot %d, %d frames drawn, scroll %d..%d; strips from %d..%d to %d..%d; %d frames short of -%d..%d'
          % (popin, fn, slot, len(lo_hi), scrolls[0], scrolls[-1], min(x[0] for x in lo_hi), max(x[0] for x in lo_hi),
             min(x[1] for x in lo_hi), max(x[1] for x in lo_hi), short, M, 256 + M))
    if midway: print('  caught midway through the loop (left out): %s' % midway)
    print('  ' + info)
    return short, len(lo_hi), len(set(s % 38 for s in scrolls)), len(midway), words, ovl[4 * site - 0x50:4 * site + 0xB0]

a = run(0); b = run(1)
print('scroll mod 38 seen: %d of 38' % b[2])
restored = b[4] == a[5]
print("WIDESCREEN off after on: the game's words back %s" % ('exactly' if restored else 'NOT EXACTLY'))
# a few frames caught midway are the emulator's frame ending inside the loop; many would mean the loop ends short
print('PASS' if b[0] == 0 and b[3] <= 3 and b[1] > 200 and b[2] == 38 and a[0] > 100 and restored else 'FAIL')
