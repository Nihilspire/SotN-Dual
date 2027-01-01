#!/usr/bin/env python3
"""One-button spells (0.9) on the PC: each spell's motion played in by the core, from a state (game art: local only).

  sotn_spell_test.py CARD.srm STATE [OUTDIR] [spells, e.g. 0,1,2]
For each spell: load the state, take every spell he knows from him, face right (or left: LEFT=1), change form for Wolf Charge
(R2 here, FORM_WOLF) and Wing Smash (R1, FORM_BAT) if needed, ask for the spell, run the motion out, and check the game took the
spell's MP (its own table) and learned it: a spell needn't be known to be cast, and casting it teaches it (0.31). Also checks
the refusals: a human-form spell as a bat (-3), and with no MP (-4).
"""
import subprocess, os, sys, struct
OUT = sys.argv[3] if len(sys.argv) > 3 else None
CARD, STATE = sys.argv[1:3]
ONLY = [int(x) for x in sys.argv[4].split(',')] if len(sys.argv) > 4 else list(range(8))
LEFT = os.environ.get('LEFT') == '1'
NAMES = ['Dark Metamorphosis', 'Summon Spirit', 'Hellfire', 'Tetra Spirit', 'Wolf Charge', 'Soul Steal', 'Wing Smash', 'Sword Brothers']
B = os.path.expanduser('~/sotn-work/b/work/host'); W = os.path.expanduser('~/sotn-work')
BAT = int(os.environ.get('FORM_BAT', '800'), 16)     # R1
WOLF = int(os.environ.get('FORM_WOLF', '2000'), 16)  # R2 (libretro bit 13)

def session():
    p = subprocess.Popen(['./drive'], cwd=B, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    def c(cmd): p.stdin.write(cmd + '\n'); p.stdin.flush(); return p.stdout.readline().strip()
    c('init %s/sys %s/run' % (W, W))
    for k, v in [('pcsx_rearmed_bios', 'auto'), ('pcsx_rearmed_frameskip_type', 'disabled'), ('pcsx_rearmed_memcard1', 'libretro'),
                 ('pcsx_rearmed_memcard2', 'disabled'), ('pcsx_rearmed_gpu_thread_rendering', os.environ.get('THREAD', 'auto'))]:
        c('var %s %s' % (k, v))
    c('load %s/disc/sotn.cue %s/saves/%s 0' % (W, W, CARD))
    st = STATE if STATE.startswith('/') else '%s/states/%s' % (W, STATE)
    c('loadstate %s' % st); c('run 10')
    c('write 80097b9c 00000000'); c('write 80097982 0000000000000000')   # g_Status.spellsLearnt and .spells: he knows none
    return p, c

def rd(c, a, n): return bytes.fromhex(c('read %x %d' % (a, n)))
def u32(c, a): return struct.unpack('<I', rd(c, a, 4))[0]
def s32(c, a): return struct.unpack('<i', rd(c, a, 4))[0]
def u16(c, a): return struct.unpack('<H', rd(c, a, 2))[0]
def answer(c):
    v = int(c('spellstate')); a = v & 0xFF
    return (a - 256 if a > 127 else a), bool(v & (1 << 30))

fails = 0
for sid in ONLY:
    p, c = session()
    c('btn %x' % (0x40 if LEFT else 0x80)); c('run 3'); c('btn 0'); c('run 10')      # turned round, whichever way the state has him
    if sid in (4, 6):
        c('btn %x' % (WOLF if sid == 4 else BAT)); c('run 4'); c('btn 0'); c('run 50')
        if sid == 6: c('btn 1'); c('run 1'); c('btn 0'); c('run 6')    # a bat: up off the floor
        if sid == 4: c('btn 80'); c('run 8'); c('btn 0'); c('run 20')  # the wolf: a step first (fresh from turning it waits)
    status = u32(c, 0x80072F2C)
    cost = rd(c, 0x800A8410 + sid * 0x1C + 0x0C, 1)[0]
    mp0 = s32(c, 0x80097BB0)
    known = lambda: (u32(c, 0x80097B9C) >> sid & 1, sid | 0x80 in rd(c, 0x80097982, 8))   # the game's two lists
    known0 = known()
    c('spell %d' % sid); c('run 1')
    ans, busy = answer(c)
    frames = 1
    while busy and frames < 300:
        c('run 1'); frames += 1
        if OUT and frames == 40: c('shot /tmp/sp.ppm')
        ans2, busy = answer(c)
    c('run 30')
    mp1 = s32(c, 0x80097BB0)
    if OUT:
        from PIL import Image
        c('shot /tmp/sp.ppm'); Image.open('/tmp/sp.ppm').save('%s/spell_%d%s.png' % (OUT, sid, '_left' if LEFT else ''))
    known1 = known()
    ok = ans == 1 and mp0 - mp1 >= cost and known0 == (0, False) and known1 == (1, True)
    fails += not ok
    print('%-19s %s  answer %d, motion %d frames, MP %d -> %d (cost %d), form %x, facing %s, %s' % (
        NAMES[sid], 'CAST' if ok else 'FAILED', ans, frames, mp0, mp1, cost, status & 7, 'left' if u16(c, 0x800733EC) & 1 else 'right', 'learned by it' if known1 == (1, True) else 'NOT learned'))
    c('quit')

if not ONLY or ONLY == list(range(8)):
    # refusals: a human spell as a bat; a spell with no MP
    p, c = session()
    c('btn %x' % BAT); c('run 4'); c('btn 0'); c('run 50')
    c('spell 2'); c('run 1'); a1 = answer(c)[0]
    c('quit')
    p, c = session()
    c('write 80097bb0 00000000'); c('spell 5'); c('run 1'); a2 = answer(c)[0]
    c('quit')
    print('refusals: Hellfire as a bat %d (want -3), Soul Steal with 0 MP %d (want -4)' % (a1, a2))
    fails += (a1 != -3) + (a2 != -4)
print('ALL CAST' if not fails else '%d FAILED' % fails)
