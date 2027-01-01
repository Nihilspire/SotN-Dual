#!/usr/bin/env python3
"""The edges 16:9 moves in the stages' code (core/ws/sotn_ws.c, popin_set and popin_tick), checked without the game: the module's own C over every stage and boss overlay on the disc, at every margin and back.

  python3 sotn_popin_test.py [DIR]     DIR: the overlays from sotn_iso.py glob (~/sotn-work/look/ovl; game data: local only)
At margin m every spawn pair of the game's (-64 and +320) has to stand at -(64+m) and 320+m, and every despawn check (64 and 128) at 64+m and 128+m. Nothing else may be touched but the water's own words in three overlays
and, since 0.28, the limit of the houses behind the windows (1025 + 2m, in four) and the three planters of the first forest (NO3), and back at 0 the code has to be the disc's to the byte. The same from what 0.4 to 0.26 left in a state: there 128 had become 64+m, so at 16:9 the Wargs of the first Castle Entrance were gone in the frame they were made in (found in 0.27).
Then when the edges may move: as an area begins and at a door, never in the middle of a room. The game's edges are looked for here in the disc's words alone, by the numbers they have there."""
import ctypes, glob, os, struct, subprocess, sys, tempfile
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); W = os.path.expanduser('~/sotn-work/'); S = W + 'third_party/pcsx_rearmed'
DIR = sys.argv[1] if len(sys.argv) > 1 else W + 'look/ovl'; OVL = 0x180000; bad = 0
C = """
#include "%s/core/ws/sotn_ws.c"
psxRegisters psxRegs; R3000Acpu *psxCpu; char CdromId[10] = "SLUS00067"; static unsigned char ram[0x200000];
const uint16_t *sotn_gpu_vram(void) { return 0; }  int sotn_gpu_dispx(void) { return 0; }  uint32_t sotn_gpu_ex(int i) { return 0; }
int gpulib_sotn_ws_set(int w) { return 0; }  void gpulib_sotn_ws_view(const int16_t *v) {}  int gpulib_sotn_ws_prims(const uint32_t *w, int n) { return 0; }
uint32_t gpulib_sotn_ws_status(void) { return 0; }  void gpulib_sotn_ws_sync(void) {}  const uint8_t *gpulib_sotn_wide_class(int f, int *id) { return 0; }
int sotn_back_list(uint32_t ot, int m, const struct sotn_back **o) { return 0; }
const uint16_t *sotn_border_px;  void sotn_sides_config(int w) {}  void sotn_sides_borders(int k) {}  void sotn_sides_loaded(void) {}  int sotn_sides_info(int *m) { return 0; }
unsigned char *t_ram(void) { psxRegs.ptrs.psxM = (void *)ram; return ram; }
int t_set(int m, int wm) { return popin_set(m, wm); }  int t_m(void) { return popin_m; }  void t_tick(int m) { popin_tick(m); }  void t_loaded(void) { sotn_ws_loaded(); }
""" % ROOT
with tempfile.TemporaryDirectory() as t:
    open(t + '/t.c', 'w').write(C)
    subprocess.run(['gcc', '-shared', '-fPIC', '-Wl,-z,defs', '-O1', '-w', '-DHAVE_LIBRETRO', '-DNO_FRONTEND', '-DREARMED', '-DDRC_DISABLE', '-I' + ROOT + '/core/inc', '-I' + ROOT + '/core/ws', '-I' + S + '/include', '-I' + S + '/libpcsxcore', '-I' + S + '/plugins/gpulib', t + '/t.c', '-o', t + '/t.so'], check=True)
    L = ctypes.CDLL(t + '/t.so')
L.t_ram.restype = ctypes.POINTER(ctypes.c_ubyte * 0x200000); RAM = np.frombuffer(L.t_ram().contents, np.uint8); CODE = RAM[OVL:].view('<u4')
def put(a, v): RAM[a & 0x1FFFFF:(a & 0x1FFFFF) + 4].view('<u4')[0] = v
def edges(w):
    """{word: (its number on the disc, what a margin of 1 adds to it)}, [the far checks with no near one 11 instructions before them]"""
    op = w >> 26; v = (w & 0xFFFF).astype(np.uint16).view(np.int16).astype(int); rs = w >> 21 & 31; E = {}; far = []
    for i in np.flatnonzero((op == 9) & (v == -64)).tolist():
        j = next((j for j in range(max(0, i - 8), min(len(w), i + 9)) if op[j] == 9 and v[j] == 320 and rs[j] == rs[i]), None)
        if j is not None: E[i] = -64, -1; E[j] = 320, 1
    for i in np.flatnonzero((op == 11) & ((v == 385) | (v == 513))).tolist():
        D = 64 if v[i] == 385 else 128
        if op[i - 1] == 12 and w[i - 1] & 0xFFFF == 0xFFFF and op[i - 2] == 9 and v[i - 2] == D:
            E[i - 2] = D, 1; E[i] = int(v[i]), 2
            if D == 128: far.append(i)
    return E, far
def scenery(who, w):
    """what the game puts in at a column of its own: ({word: margin -> what it has to be}, how many places)"""
    S = {}; n = 0
    for i in np.flatnonzero(w == 0x2C420401).tolist():                                              # a house: addiu 512, andi 0xffff, sltiu 1025
        if w[i - 1] == 0x3042FFFF and w[i - 2] == 0x24420200: S[i] = lambda m: 0x2C420401 + 2 * m; n += 1
    for a, line, to, subu, more in ((0x801BCAA4, 352, 368, 0x4C, 0), (0x801BCD6C, 288, 288, 0x44, 16), (0x801BD66C, 288, 288, 0x44, 16)) if who == 'NO3' else ():
        i, j = a - 0x80180000 >> 2, a + subu - 0x80180000 >> 2; k = int(w[j]) >> 21 & 31               # addiu s,v0,line ... subu v0,s,v0; addiu v0,v0,to
        assert int(w[i]) == 0x24400000 | k << 16 | line and int(w[j]) == 0x00021023 | k << 21 and int(w[j + 1]) == 0x24420000 | to, '%x' % a
        S[i] = lambda m, v=int(w[i]), more=more: v + (m + more if m else 0); S[j + 1] = lambda m, v=int(w[j + 1]), more=more: v + (m + more if m else 0)
        S[j] = lambda m, v=int(w[j]), k=k: 0x00401023 | k << 16 if m else v; n += 1
    return S, n
def check(who, disc, E, m, water, lone={}, sm=None):
    """the code as it is now against the disc's with every edge at margin m (lone: {word: another number it may have}), and the water and the scenery at sm (m)"""
    global bad
    now = CODE[:len(disc)]; want = disc.copy(); sm = m if sm is None else sm
    for i, f in SC.items(): want[i] = f(sm)
    for i, (n, k) in E.items(): want[i] = (int(disc[i]) & 0xFFFF0000) | ((lone[i] if i in lone else n + k * m) & 0xFFFF)
    off = np.flatnonzero(now != want); edge = [i for i in off.tolist() if i in E]; other = len(off) - len(edge)
    if edge or other != (water if sm else 0):
        bad += 1; print('  WRONG %s at margin %d: %d edges, %d other words (%d are the water\'s)%s' % (who, m, len(edge), other, water, ''.join('; %08x is %d' % (0x80180000 + 4 * i, struct.unpack('<h', struct.pack('<H', int(now[i]) & 0xFFFF))[0]) for i in edge[:3])))
files = sorted(glob.glob(DIR + '/*.BIN')); WATER = {'NO3': 5, 'NP3': 5, 'RNO3': 4}; n = pairs = near = fars = alone = 0; none = []; SCENES = {}
for f in files:
    who = os.path.basename(f)[:-4].split('_')[-1]; b = open(f, 'rb').read(); b = b[:len(b) // 4 * 4]; disc = np.frombuffer(b, '<u4').copy(); E, far = edges(disc); wet = WATER.get(who, 0)
    if not E: none.append(who); continue
    p = sum(k == -1 for n_, k in E.values()); n += 1; pairs += p; fars += len(far); near += sum(v == (385, 2) for v in E.values()); lone = [i for i in far if E.get(i - 11) != (385, 2)]; alone += len(lone)
    if p != 3 or len(far) - len(lone) != 1: bad += 1; print('  WRONG %s: %d spawn pairs, %d far checks after a near one' % (who, p, len(far) - len(lone)))
    SC, places = scenery(who, disc); CODE[:] = 0; CODE[:len(disc)] = disc
    if places: SCENES[who] = places
    L.t_set(-1, 43); check(who + ', the picture just made wider,', disc, E, 0, wet, sm=43)
    for m in [*range(64), 0, 43, 19, 0, 19, 43, 0]:
        L.t_set(m, m); check(who, disc, E, m, wet)
        if L.t_set(-1, m) != len(E) // 2 + (wet > 0) + places: bad += 1; print('  WRONG %s at margin %d: not every edge is known again' % (who, m))
        check(who, disc, E, m, wet)
        if L.t_m() != m: bad += 1; print('  WRONG %s: the edges hold %d and are said to hold %d' % (who, m, L.t_m()))
    for m in (0, 19, 43):                                                                            # a state from 0.4 to 0.26
        for then in (-1, 0, 19, 43):
            CODE[:len(disc)] = disc
            for i, (v, k) in E.items(): CODE[i] = (int(disc[i]) & 0xFFFF0000) | ((v + k * m if not (i in far or i + 2 in far) else 64 + m if i + 2 in far else 385 + 2 * m) & 0xFFFF)
            L.t_set(then, 0); m2 = m if then < 0 else then; check('%s, a state from 0.26 at margin %d,' % (who, m), disc, E, m2, 0, {j: v for i in lone for j, v in ((i - 2, 64 + m2), (i, 385 + 2 * m2))}, sm=0)
print('%d overlays (%s have none): %d spawn pairs, %d near and %d far checks, at 64 margins each and back, and from 0.26\'s states%s' % (n, ', '.join(none) or 'all', pairs, near, fars, ' (%d far ones without a near one before them stay near there until the area is read again)' % alone if alone else ''))
if SCENES != {'BO0': 1, 'DRE': 1, 'NO2': 1, 'RNO2': 1, 'NO3': 3}: bad += 1; print('  WRONG: the houses and planters are in', SCENES)
# when they may move, in the first Castle Entrance's code
disc = np.frombuffer(open(next(f for f in files if f.endswith('ST_NO3_NO3.BIN')), 'rb').read(), '<u4').copy(); E, far = edges(disc); CODE[:] = 0; CODE[:len(disc)] = disc
def at(what, state, step, engine, menu, m, want, loaded=False):
    global bad
    for a, v in ((0x8003C734, state), (0x80073060, step), (0x8003C9A4, engine), (0x800978F8, menu)): put(a, v)
    if loaded: L.t_loaded()
    L.t_tick(m); now = {(struct.unpack('<h', struct.pack('<H', int(CODE[i]) & 0xFFFF))[0] - n) / k for i, (n, k) in E.items()}
    if now != {want}: bad += 1; print('  WRONG %s: the edges hold %s, not %d' % (what, sorted(now), want))
L.t_loaded()
for q in (('16:9 set in a room', 2, 3, 1, 0, 19, 0), ('the menu is open', 2, 3, 1, 1, 19, 0), ('through a door, the picture fades out', 2, 3, 3, 0, 19, 19), ('wider while the next room is made', 2, 3, 3, 3, 43, 19), ('while it fades in', 2, 3, 3, 5, 43, 19),
          ('he can move there', 2, 3, 1, 0, 43, 19), ('4:3 in that room', 2, 3, 1, 0, 0, 19), ('through the next door', 2, 3, 3, 2, 0, 0), ('out of play', 4, 1, 0, 0, 43, 0), ('the next area is read', 2, 6, 1, 0, 43, 0), ('it begins', 2, 1, 1, 0, 43, 43), ('its first room is made', 2, 3, 0, 0, 0, 43)): at(*q)
at('a state from a room at 43, in 4:3', 2, 3, 1, 0, 0, 43, True); at('its next door', 2, 3, 3, 1, 0, 0)
at('a state from inside a door', 2, 3, 3, 1, 19, 19, True); at('a state from inside a door, the room made', 2, 3, 3, 4, 43, 19, True)
print('sotn_popin_test: %d wrong' % bad); sys.exit(bad > 0)
