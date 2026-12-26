#!/usr/bin/env python3
"""Finds the entity spawn and despawn edges in every stage and boss overlay (loaded at 0x80180000).

  sotn_edges.py DIR [RAM.bin]   DIR: the overlays from sotn_iso.py glob ('ST/*/*.BIN' and 'BOSS/*/*.BIN')
Spawn (st/create_entity.h): an addiu of -0x40 or +0x140 on a value loaded from g_Tilemap.scrollX (lhu 0x308e after
lui 0x8007), within 10 instructions. Despawn (st/st_update.h): addiu +0x40 / andi 0xffff / sltiu 0x181 (barely out) and
addiu +0x80 / andi 0xffff / sltiu 0x201 (out), the x checks, each followed by its y check. Prints the counts per overlay,
so the shapes the compiler made can be compared; with RAM.bin, also which overlay is loaded in it.
"""
import os, struct, sys
from collections import Counter
D = sys.argv[1]
def ins(b, o): return struct.unpack_from('<I', b, o)[0]
def imm(w): v = w & 0xFFFF; return v - 0x10000 if v & 0x8000 else v
def scan(b):
    spawn, desp = [], []
    n = len(b) // 4
    for i in range(n):
        w = ins(b, i * 4)
        # an addiu -0x40 and an addiu +0x140 from the same register within 8 instructions (the range helper, the
        # room-entry spawn and the scroll spawn: st/create_entity.h)
        if w >> 26 == 0x09 and imm(w) == -0x40:
            for j in range(max(0, i - 8), min(n, i + 9)):
                x = ins(b, j * 4)
                if x >> 26 == 0x09 and imm(x) == 0x140 and (x >> 21) & 31 == (w >> 21) & 31:
                    spawn.append((min(i, j) * 4, '%x/%x' % (i * 4, j * 4)))
                    break
        if False and w >> 26 == 0x25 and (w & 0xFFFF) == 0x308E:
            src = {(w >> 16) & 31}
            for j in range(i + 1, min(n, i + 11)):
                x = ins(b, j * 4)
                if x >> 26 == 0x09 and (x >> 21) & 31 in src and imm(x) in (-0x40, 0x140):
                    spawn.append((j * 4, imm(x)))
                elif x >> 26 == 0x09 and (x >> 21) & 31 in src and imm(x) == 0:    # move
                    src.add((x >> 16) & 31)
                elif (x & 0xFC1FFFFF) == 0x00000021 and False:
                    pass
                # a "move rd, rs" (addu rd, rs, zero)
                if x >> 26 == 0 and x & 0x3F == 0x21 and (x >> 16) & 31 == 0 and (x >> 21) & 31 in src:
                    src.add((x >> 11) & 31)
        # addiu rt, rs, 0x40|0x80 ; andi rt, rt, 0xffff ; sltiu rt, rt, 0x181|0x201
        if w >> 26 == 0x0B and (w & 0xFFFF) in (0x181, 0x201) and i >= 2:
            a, m = ins(b, (i - 2) * 4), ins(b, (i - 1) * 4)
            if a >> 26 == 0x09 and imm(a) == (0x40 if (w & 0xFFFF) == 0x181 else 0x80) and m >> 26 == 0x0C and m & 0xFFFF == 0xFFFF:
                desp.append(((i - 2) * 4, w & 0xFFFF))
    return spawn, desp
names = sorted(os.listdir(D))
shapes = Counter()
for nm in names:
    b = open(os.path.join(D, nm), 'rb').read()
    sp, de = scan(b)
    k = (len(sp), tuple(v for _, v in de))
    shapes[k] += 1
    print('%-22s spawn %-40s despawn %s' % (nm, ' '.join(v for o, v in sp), ' '.join('%x:%x' % (o, v) for o, v in de)))
print('\nshapes:'); [print(c, k) for k, c in shapes.most_common()]
if len(sys.argv) > 2:
    ram = open(sys.argv[2], 'rb').read()
    for nm in names:
        b = open(os.path.join(D, nm), 'rb').read()
        if ram[0x180000:0x180000 + 0x800] == b[:0x800]: print('loaded in RAM:', nm)
