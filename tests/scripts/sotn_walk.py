#!/usr/bin/env python3
"""Walks Alucard from a state and keeps RAM dumps and states along the way, for the wide-render study (game art: local only).

  sotn_walk.py TAG CARD.srm STATE "R240,J,R120,s,L300,s"
Steps: R/L/U/D<frames> hold a direction, J a jump, W<frames> wait, s keep a stop (ram_TAG_N.bin, play_TAG_N.state and a
shot in ~/sotn-work/look/map). Each stop prints the room, Alucard's place and the camera.
"""
import subprocess, os, struct, sys
from PIL import Image
TAG, CARD, STATE, STEPS = sys.argv[1:5]
B = os.path.expanduser('~/sotn-work/b/work/host'); W = os.path.expanduser('~/sotn-work'); L = W + '/look/map'
p = subprocess.Popen(['./drive'], cwd=B, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
def c(cmd): p.stdin.write(cmd + '\n'); p.stdin.flush(); return p.stdout.readline().strip()
c('init %s/sys %s/run' % (W, W))
for k, v in [('pcsx_rearmed_bios', 'auto'), ('pcsx_rearmed_frameskip_type', 'disabled'), ('pcsx_rearmed_memcard1', 'libretro'),
             ('pcsx_rearmed_memcard2', 'disabled'), ('pcsx_rearmed_show_bios_bootlogo', 'disabled')]:
    c('var %s %s' % (k, v))
c('load %s/disc/sotn.cue %s/saves/%s 0' % (W, W, CARD)); c('loadstate %s/states/%s' % (W, STATE)); c('run 20')
def rd(a, n): return bytes.fromhex(c('read %x %d' % (a, n)))
u32 = lambda a: struct.unpack('<I', rd(a, 4))[0]
s16 = lambda a: struct.unpack('<h', rd(a, 2))[0]
K = {'R': 0x80, 'L': 0x40, 'U': 0x10, 'D': 0x20}
n = 0
for s in STEPS.split(','):
    if s[0] in K: c('btn %x' % K[s[0]]); c('run %d' % int(s[1:])); c('btn 0')
    elif s[0] == 'J': c('btn 1'); c('run 12'); c('btn 0'); c('run 30')
    elif s[0] in 'rl': c('btn %x' % (K[s[0].upper()] | 1)); c('run %d' % int(s[1:])); c('btn 0')   # jump while moving
    elif s[0] == 'W': c('run %d' % int(s[1:]))
    elif s == 's':
        n += 1; t = '%s_%d' % (TAG, n)
        c('dumpram %s/ram_%s.bin' % (L, t)); c('save %s/play_%s.state' % (L, t))
        c('shot %s/%s.ppm' % (L, t)); Image.open('%s/%s.ppm' % (L, t)).save('%s/play_%s.png' % (L, t)); os.remove('%s/%s.ppm' % (L, t))
        print(t, 'room', u32(0x800730B0), u32(0x800730B4), 'size', u32(0x800730A4), u32(0x800730A8), 'scroll', s16(0x8007308E), s16(0x80073092),
              'player', u32(0x800973F0) & 0xffff, u32(0x800973F4) & 0xffff, flush=True)
c('quit')
