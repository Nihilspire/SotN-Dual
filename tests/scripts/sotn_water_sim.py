#!/usr/bin/env python3
"""The merman room's water fix (0.13), run on the overlays' own code in a small R3000 interpreter.

  sotn_water_sim.py [OVLDIR]
OVLDIR holds the stage overlays pulled off the disc (default ~/sotn-work/look/ovl: ST_NO3_NO3.BIN, ST_NP3_NP3.BIN,
ST_RNO3_RNO3.BIN; game data, local only). For each, the patch core/ws/sotn_ws.c's water_set() writes for margin m is put
in (the same words), then EntityTransparentWater's drawing part runs from its scrollX read to its return for every
scroll 0..75 and m 0, 19 (the Duo's 294) and 43 (342). Checks: the strips are contiguous, reach -m and 256 + m, use 16
prims at most, and at m 0 are exactly where the unpatched code puts them. The inverted castle's (RNO3) can't be reached
from any state we have, so this is its test; the normal one is also checked in the real core by sotn_water_test.py.
"""
import struct, sys, os
D = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser('~/sotn-work/look/ovl')
BASE = 0x80180000

def find(w):
    for i, x in enumerate(w):
        if x == 0x24E7FFDA and w[i + 21] == 0x1CE0FFEA: return 'normal', BASE + 4 * (i - 20)
        if x == 0x24E70025 and w[i - 24] == 0x96030030 and w[i - 22] == 0x10600002: return 'inverted', BASE + 4 * (i - 24)

def patch(w, kind, A, m):   # what water_set() writes (from the game's words, m 0 = as they are)
    w = list(w); i = (A - BASE) // 4
    if not m: return w
    if kind == 'normal':
        w[i] = (w[i] & 0xFFFF0000) | (0x130 + 2 * m); w[i + 1] = (w[i + 1] & 0xFFFF0000) | (0x60 + m)
        for o in (0x4C, 0x5C, 0xA8): w[i + o // 4] = 0x24E20000 | (-m & 0xFFFF)
    else:
        k = (m + 36) // 37 * 37
        w[i + 1] = 0x00823823; w[i + 3] = 0x24E70000 | (-k & 0xFFFF)
        for o in (0x30, 0x80): w[i + o // 4] = (w[i + o // 4] & 0xFFFF0000) | (256 + m)
    return w

def run(words, start, scroll, params=0):
    mem = {}
    def rd(a, n):
        a &= 0x1FFFFFFF
        if 0x180000 <= a < 0x180000 + 4 * len(words):
            o = a - 0x180000; b = struct.pack('<I', words[o // 4]) + struct.pack('<I', words[o // 4 + 1] if o // 4 + 1 < len(words) else 0)
            return int.from_bytes(b[o % 4:o % 4 + n], 'little')
        return int.from_bytes(bytes(mem.get(a + k, 0) for k in range(n)), 'little')
    def wr(a, v, n):
        a &= 0x1FFFFFFF
        for k in range(n): mem[a + k] = (v >> (8 * k)) & 255
    # the entity in s0 (0x100000), its 16 prims from 0x110000 (0x34 each, chained), scrollX
    ENT, PR = 0x80100000, 0x80110000
    for k in range(16): wr(PR + 0x34 * k, PR + 0x34 * (k + 1) if k < 15 else 0, 4); wr(PR + 0x34 * k + 0x32, 8, 2)
    wr(ENT + 0x7C, PR, 4); wr(ENT + 6, 100, 2); wr(ENT + 0x30, params, 2); wr(ENT + 0x56, 0, 2)
    wr(0x8007308E, scroll & 0xFFFF, 2)
    r = [0] * 32; r[16] = ENT; r[29] = 0x801FFF00; r[31] = 0xDEAD0000
    lo = hi = 0; pc = start; npc = pc + 4; steps = 0
    s = lambda x: x - (1 << 32) if x & 0x80000000 else x
    while pc != 0xDEAD0000 and steps < 20000:
        steps += 1
        ins = rd(pc, 4); op = ins >> 26; rs = (ins >> 21) & 31; rt = (ins >> 16) & 31; rd_ = (ins >> 11) & 31
        sa = (ins >> 6) & 31; fn = ins & 63; im = ins & 0xFFFF; si = im - 0x10000 if im & 0x8000 else im
        cur, pc, npc = pc, npc, npc + 4
        def br(c):
            nonlocal npc
            if c: npc = (cur + 4 + (si << 2)) & 0xFFFFFFFF
        def st(reg, v):
            if reg: r[reg] = v & 0xFFFFFFFF
        if op == 0:
            if fn == 0x00: st(rd_, r[rt] << sa)
            elif fn == 0x02: st(rd_, r[rt] >> sa)
            elif fn == 0x03: st(rd_, s(r[rt]) >> sa)
            elif fn == 0x08: npc = r[rs]
            elif fn == 0x10: st(rd_, hi)
            elif fn == 0x12: st(rd_, lo)
            elif fn == 0x18: p = s(r[rs]) * s(r[rt]); lo, hi = p & 0xFFFFFFFF, (p >> 32) & 0xFFFFFFFF
            elif fn == 0x21: st(rd_, r[rs] + r[rt])
            elif fn == 0x23: st(rd_, r[rs] - r[rt])
            elif fn == 0x25: st(rd_, r[rs] | r[rt])
            elif fn == 0x2A: st(rd_, int(s(r[rs]) < s(r[rt])))
            else: raise Exception('special %x at %x' % (fn, cur))
        elif op == 2: npc = (cur & 0xF0000000) | ((ins & 0x3FFFFFF) << 2)
        elif op == 3: r[31] = cur + 8; npc = (cur & 0xF0000000) | ((ins & 0x3FFFFFF) << 2); raise Exception('jal at %x' % cur)
        elif op == 4: br(r[rs] == r[rt])
        elif op == 5: br(r[rs] != r[rt])
        elif op == 6: br(s(r[rs]) <= 0)
        elif op == 7: br(s(r[rs]) > 0)
        elif op == 9: st(rt, r[rs] + si)
        elif op == 0x0A: st(rt, int(s(r[rs]) < si))
        elif op == 0x0C: st(rt, r[rs] & im)
        elif op == 0x0D: st(rt, r[rs] | im)
        elif op == 0x0F: st(rt, im << 16)
        elif op == 0x20: v = rd(r[rs] + si, 1); st(rt, v - 256 if v & 0x80 else v)
        elif op == 0x21: v = rd(r[rs] + si, 2); st(rt, v - 65536 if v & 0x8000 else v)
        elif op == 0x23: st(rt, rd(r[rs] + si, 4))
        elif op == 0x24: st(rt, rd(r[rs] + si, 1))
        elif op == 0x25: st(rt, rd(r[rs] + si, 2))
        elif op == 0x28: wr(r[rs] + si, r[rt], 1)
        elif op == 0x29: wr(r[rs] + si, r[rt], 2)
        elif op == 0x2B: wr(r[rs] + si, r[rt], 4)
        else: raise Exception('op %x at %x' % (op, cur))
    strips = []
    for k in range(16):
        q = PR + 0x34 * k
        if rd(q + 0x32, 2) != 8:
            x0, x1 = (rd(q + o, 2) for o in (8, 0x14))
            x0, x1 = (v - 65536 if v & 0x8000 else v for v in (x0, x1))
            strips.append((min(x0, x1), max(x0, x1)))
    return sorted(strips)

ok = True
for st in ('NO3', 'NP3', 'RNO3'):
    w0 = list(struct.unpack('<%dI' % (os.path.getsize('%s/ST_%s_%s.BIN' % (D, st, st)) // 4), open('%s/ST_%s_%s.BIN' % (D, st, st), 'rb').read()))
    kind, A = find(w0)
    i = (A - BASE) // 4
    start = next(BASE + 4 * j for j in range(i, i - 40, -1) if w0[j] >> 16 == 0x3C02 and w0[j + 1] == 0x3C048007)   # lui v0,magic; lui a0,0x8007
    base0 = {sc: run(w0, start, sc) for sc in range(76)}
    for m in (0, 19, 43):
        w = patch(w0, kind, A, m); bad = []
        for sc in range(76):
            S = run(w, start, sc)
            cont = all(S[j][1] == S[j + 1][0] for j in range(len(S) - 1))
            if not S or not cont or S[0][0] > -m or S[-1][1] < 256 + m or len(S) > 16 or (m == 0 and S != base0[sc]):
                bad.append((sc, S[0][0] if S else None, S[-1][1] if S else None, len(S)))
        # params != 0: the strips start at a fixed place (0x60 normal, 0xA0 inverted) and go out to the edge on their side
        P = run(w, start, 10, params=1); pe = (P[0][0] > -m) if kind == 'normal' else (P[-1][1] < 256 + m)
        span = [(min(s[0][0] for s in [run(w, start, sc)]), max(s[-1][1] for s in [run(w, start, sc)])) for sc in (0, 37)]
        print('%-4s %-8s m %2d: scroll 0..75 %s; e.g. %s; fixed-place strips %d..%d %s' % (st, kind, m, 'all good' if not bad else 'BAD %s' % bad[:4],
              span, P[0][0], P[-1][1], 'BAD' if pe else 'ok'))
        ok = ok and not bad and not pe
print('PASS' if ok else 'FAIL')
