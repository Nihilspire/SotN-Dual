#!/usr/bin/env python3
"""Finds the spawn and despawn edges (st/create_entity.h, st/st_update.h) in a stage overlay in a RAM dump.

  sotn_spawn_scan.py RAM.bin
Lists every addiu / slti / slti(u) with an immediate of -64, 320, 321, 288, -128, 384, 385, 352 in the overlay at 0x80180000,
grouped by function-sized windows, so the copies the compiler made of the edges can be told apart from other uses.
"""
import struct, sys
ram = open(sys.argv[1], 'rb').read()
BASE = 0x180000
OPS = {0x09: 'addiu', 0x0A: 'slti', 0x0B: 'sltiu'}
WANT = {-64, 320, 321, 288, 289, -128, 384, 385, 352, 353, -63, -127}
R = ['zero', 'at', 'v0', 'v1', 'a0', 'a1', 'a2', 'a3'] + ['t%d' % i for i in range(8)] + ['s%d' % i for i in range(8)] + ['t8', 't9', 'k0', 'k1', 'gp', 'sp', 'fp', 'ra']
hits = []
for o in range(BASE, min(len(ram), BASE + 0x70000), 4):
    w = struct.unpack_from('<I', ram, o)[0]; op = w >> 26
    if op in OPS:
        imm = w & 0xFFFF; imm = imm - 0x10000 if imm & 0x8000 else imm
        if imm in WANT and (w >> 16) & 31 != 29:   # not stack adjusts
            hits.append((o | 0x80000000, '%s %s, %s, %d' % (OPS[op], R[(w >> 16) & 31], R[(w >> 21) & 31], imm)))
prev = 0
for a, s in hits:
    if a - prev > 0x100: print('--')
    print('%08x  %s' % (a, s)); prev = a
