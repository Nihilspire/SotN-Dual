#!/usr/bin/env python3
# Loads the save-1782 state, dumps RAM and a state (for VRAM), shots with the map (SELECT) open. Game art: local only.
import subprocess, os, struct, sys
TAG, CARD, STATE = (sys.argv[1:4] + ['1782', '1782.srm', '1782_f4760.state'][len(sys.argv) - 1:])[:3]
from PIL import Image
B = os.path.expanduser('~/sotn-work/b/work/host'); W = os.path.expanduser('~/sotn-work'); L = W + '/look/map'
os.makedirs(L, exist_ok=True)
p = subprocess.Popen(['./drive'], cwd=B, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
def c(cmd): p.stdin.write(cmd + '\n'); p.stdin.flush(); return p.stdout.readline().strip()
c('init %s/sys %s/run' % (W, W))
for k, v in [('pcsx_rearmed_bios', 'auto'), ('pcsx_rearmed_frameskip_type', 'disabled'), ('pcsx_rearmed_memcard1', 'libretro'),
             ('pcsx_rearmed_memcard2', 'disabled'), ('pcsx_rearmed_show_bios_bootlogo', 'disabled')]:
    c('var %s %s' % (k, v))
print('load', c('load %s/disc/sotn.cue %s/saves/%s 0' % (W, W, CARD)))
print('loadstate', c('loadstate %s/states/%s' % (W, STATE)))
c('run 20')
def shot(n):
    c('shot %s/%s.ppm' % (L, n)); Image.open('%s/%s.ppm' % (L, n)).save('%s/%s.png' % (L, n)); os.remove('%s/%s.ppm' % (L, n))
shot('play_' + TAG)
def rd(a, n): return bytes.fromhex(c('read %x %d' % (a, n)))
u32 = lambda a: struct.unpack('<I', rd(a, 4))[0]
left, top = u32(0x800730B0), u32(0x800730B4)
px, py = u32(0x800973F0) & 0xffff, u32(0x800973F4) & 0xffff
print('tilemap left top right bottom', left, top, u32(0x800730B8), u32(0x800730BC))
print('player x y', px, py, '-> tile', left + (px >> 8), top + (py >> 8))
print('stage', hex(u32(0x800974A0)), 'rooms', u32(0x8003C760), 'clutid[0x1C0]', hex(struct.unpack('<H', rd(0x8003C104 + 0x1C0 * 2, 2))[0]))
c('dumpram %s/ram_%s.bin' % (L, TAG))
c('save %s/play_%s.state' % (L, TAG))
c('btn 4'); c('run 4'); c('btn 0'); c('run 60'); shot('mapopen_' + TAG)
c('save %s/mapopen_%s.state' % (L, TAG))
c('quit')
