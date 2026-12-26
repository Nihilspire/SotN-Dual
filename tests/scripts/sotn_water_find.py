#!/usr/bin/env python3
"""Where core/ws/sotn_ws.c's water_set() (0.13) would patch: its matcher over every stage overlay pulled off the disc
(~/sotn-work/look/ovl). Expect one site each in NO3 and NP3 (normal) and RNO3 (inverted), none elsewhere."""
import struct, glob, os
def scan(b):
    n = len(b) // 4; w = struct.unpack('<%dI' % n, b[:n * 4]); base = 0x80180000
    r = lambda a: w[(a - base) // 4] if base <= a < base + n * 4 else None
    out = []
    for i in range(n):
        a = base + 4 * i
        # normal: anchor addiu a3,a3,-38 at A+0x50
        if w[i] == 0x24E7FFDA:
            A = a - 0x50
            x = [r(A), r(A + 4), r(A + 0x4C), r(A + 0x5C), r(A + 0xA4), r(A + 0xA8)]
            if None in x: continue
            if x[0] >> 16 == 0x24E7 and x[1] >> 16 == 0x3407 and x[4] == 0x1CE0FFEA:
                out.append(('normal', hex(A), [hex(v) for v in x]))
        # inverted: anchor addiu a3,a3,37 at A+0x60
        if w[i] == 0x24E70025:
            A = a - 0x60
            x = [r(A), r(A + 4), r(A + 8), r(A + 0xC), r(A + 0x10), r(A + 0x30), r(A + 0x80)]
            if None in x: continue
            if x[0] == 0x96030030 and x[2] == 0x10600002 and x[4] == 0x340700A0 and x[5] >> 16 == 0x28E3 and x[6] >> 16 == 0x28E2:
                out.append(('inverted', hex(A), [hex(v) for v in x]))
    return out
for f in sorted(glob.glob(os.path.expanduser('~/sotn-work/look/ovl/*.BIN'))):
    s = scan(open(f, 'rb').read())
    if s: print(os.path.basename(f), s)
