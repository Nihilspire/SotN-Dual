#!/usr/bin/env python3
"""A 16:9 mock of SotN's play screen from one RAM dump and its state's VRAM (local study; the output is game art).

The room's tile layers (g_Tilemap and g_BgLayers) are drawn as RenderTilemap (sotn-decomp src/dra/4CE2C.c) draws them, but
with SIDE more pixels each side; the middle 256 columns are then checked against the frame the game really drew (either
VRAM half, whichever matches better) and replaced by it, so the middle has the sprites and HUD and only the sides are ours.

  sotn_wide_mock.py RAM.bin STATE OUT.png [width]
Prints how many middle pixels the layer render got wrong where the real frame has no sprite (the check of the renderer).
"""
import struct, sys
from PIL import Image

ram = open(sys.argv[1], 'rb').read()
st = open(sys.argv[2], 'rb').read(); vr = st[0x299745:0x299745 + 0x100000]
OUT = sys.argv[3]; WIDTH = int(sys.argv[4]) if len(sys.argv) > 4 else 428
SIDE = (WIDTH - 256) // 2

def r8(a): return ram[a & 0x1FFFFF]
def r16(a): return struct.unpack_from('<H', ram, a & 0x1FFFFF)[0]
def s16(a): return struct.unpack_from('<h', ram, a & 0x1FFFFF)[0]
def r32(a): return struct.unpack_from('<I', ram, a & 0x1FFFFF)[0]
def hw(x, y): o = (y & 511) * 2048 + (x & 1023) * 2; return vr[o] | vr[o + 1] << 8
CLUTS = 0x8003C104

def texel(tp, clut, u, v):
    """one texel of a 16x16 tile: tpage tp (bit 7 = 8-bit), palette halfword id clut"""
    bx, by = (tp & 15) * 64, ((tp >> 4) & 1) * 256
    cx, cy = (clut & 0x3F) * 16, clut >> 6
    if tp & 0x80:
        w = hw(bx + u // 2, by + v); idx = (w >> ((u & 1) * 8)) & 0xFF
    else:
        w = hw(bx + u // 4, by + v); idx = (w >> ((u & 3) * 4)) & 15
    return hw(cx + idx, cy)

def rgb(c): return ((c & 31) << 3, ((c >> 5) & 31) << 3, ((c >> 10) & 31) << 3)

# the stage's rooms (g_api's copy of the stage header, Overlay: rooms at +0x10, tileLayers at +0x20), for the tiles past
# the room's edge: the room that owns that map cell, its foreground layer (NEIGHBOURS=1)
NEIGHBOURS = '-n' in sys.argv
ROOMS = []
a = r32(0x8003C784)
for k in range(200):
    l, t, rr, b = r8(a + k * 8), r8(a + k * 8 + 1), r8(a + k * 8 + 2), r8(a + k * 8 + 3)
    if l == 0x40: break
    lid = r8(a + k * 8 + 4)
    if lid == 0xFF: continue
    fgdef = r32(r32(0x8003C794) + lid * 8)
    if fgdef < 0x80000000: continue
    ROOMS.append((l, t, rr, b, fgdef))
LEFT, TOP = r32(0x800730B0), r32(0x800730B4)
def neighbour(gx, gy):
    """the tile at global tile (gx, gy) from whichever other room covers it: (tile, tdef, flags) or None"""
    cx, cy = gx >> 4, gy >> 4
    for l, t, rr, b, ld in ROOMS:
        if l <= cx <= rr and t <= cy <= b and not (l == LEFT and t == TOP):
            w16 = (rr - l + 1) * 16
            return r16(r32(ld) + 2 * ((gx - l * 16) + (gy - t * 16) * w16)), r32(ld + 4), r16(ld + 0x0E), r16(ld + 0x0C)
    return None

# the layers, in draw order: by OT slot (order + page), low first
spr = []   # (slot, x, y, tpage, clut, u, v, semi)
def layer(tiles, tdef, sx, sy, order, flags, w16, h16, wrap, main=False):
    if not flags & 1: return
    page, gfx, clutt = r32(tdef), r32(tdef + 4), r32(tdef + 8)
    semi = bool(flags & 0x80); tpb = (flags & 0x60) if semi else 0
    alt = 0x80 if flags & 0x100 else 0
    subX, startTx, subY, startTy = sx & 15, sx >> 4, sy & 15, sy >> 4
    if wrap: startTx &= 15; startTy &= 15
    ncol = 17 + 2 * ((SIDE + 15) // 16)
    y0 = -subY
    for i in range(16):
        ty = startTy + i
        if wrap: ty &= 15
        if 0 <= ty < h16:
            x0 = -subX - 16 * ((SIDE + 15) // 16)
            for j in range(ncol):
                tx = startTx - (SIDE + 15) // 16 + j
                if wrap: tx &= 15
                if 0 <= tx < w16:
                    t = r16(tiles + 2 * (tx + ty * w16))
                    if t:
                        g = r8(gfx + t); pg = r8(page + t)
                        cl = r16(CLUTS + 2 * (r8(clutt + t) + (0x100 if flags & 0x200 else 0)))
                        spr.append((order + pg, x0, y0, (pg + 8 + tpb + alt) & 0xFF | ((pg + 8 + tpb) & 0x100), cl, (g << 4) & 0xFF, g & 0xF0, semi))
                elif main and NEIGHBOURS:
                    nb = neighbour(LEFT * 16 + tx, TOP * 16 + ty)
                    if nb and nb[0]:
                        t, td, nf, nz = nb
                        g = r8(r32(td + 4) + t); pg = r8(r32(td) + t)
                        cl = r16(CLUTS + 2 * r8(r32(td + 8) + t))
                        spr.append((order + pg, x0, y0, pg + 8, cl, (g << 4) & 0xFF, g & 0xF0, False))
                x0 += 16
        y0 += 16

T = 0x80073084
sxT, syT = s16(T + 0x0A), s16(T + 0x0E)
layer(r32(T), r32(T + 4), sxT, syT, r32(T + 0x18), r32(T + 0x1C), r32(T + 0x20) * 16, r32(T + 0x24) * 16, False, True)
if '-v' in sys.argv: print('rooms', len(ROOMS), 'this room', LEFT, TOP)
for k in range(16):
    b = 0x800730D8 + k * 0x30
    if r32(b + 0x28): continue
    f = r32(b + 0x1C)
    layer(r32(b), r32(b + 4), s16(b + 0x0A), s16(b + 0x0E), r32(b + 0x18), f, r32(b + 0x20) * 16, r32(b + 0x24) * 16, bool(f & 0x1000))
spr.sort(key=lambda s: s[0])   # stable: tiles of one slot never overlap

img = [[None] * WIDTH for _ in range(240)]
for slot, x0, y0, tp, cl, u0, v0, semi in spr:
    for v in range(16):
        y = y0 + v
        if not 0 <= y < 240: continue
        for u in range(16):
            x = x0 + u + SIDE
            if not 0 <= x < WIDTH: continue
            c = texel(tp, cl, u0 + u, v0 + v)
            if c == 0: continue
            col = rgb(c)
            if semi and c & 0x8000 and img[y][x]:
                b = img[y][x]; mode = (tp >> 5) & 3
                col = tuple(min(255, max(0, (b[i] + col[i]) // 2 if mode == 0 else b[i] + col[i] if mode == 1 else b[i] - col[i] if mode == 2 else b[i] + col[i] // 4)) for i in range(3))
            img[y][x] = col

# the real frame: whichever buffer matches the layer render better
best = None
for fx in (0, 256):
    same = tot = 0
    for y in range(0, 240, 2):
        for x in range(0, 256, 2):
            a = img[y][x + SIDE]
            if a is None: continue
            tot += 1; same += rgb(hw(fx + x, y)) == a
    if best is None or same > best[1]: best = (fx, same, tot)
fx = best[0]
if '-v' in sys.argv:
    print('fg scroll', sxT, syT, 'cameraOffset', s16(0x8006C39C), s16(0x8006C39C + 4) if False else '', 'order', r32(T + 0x18), 'flags', hex(r32(T + 0x1C)))
    for k in range(16):
        b = 0x800730D8 + k * 0x30
        if r32(b + 0x1C) & 1: print(' bg', k, 'scroll', s16(b + 0x0A), s16(b + 0x0E), 'order', r32(b + 0x18), 'flags', hex(r32(b + 0x1C)), 'size', r32(b + 0x20), r32(b + 0x24), 'hide', r32(b + 0x28))
    sc = []
    for dy in range(-8, 9):
        for dx in range(-8, 9):
            s = t = 0
            for y in range(16, 224, 3):
                for x in range(16, 240, 3):
                    q = img[y][x + SIDE]
                    if q is None: continue
                    t += 1; s += rgb(hw(fx + x + dx, y + dy)) == q
            sc.append((s / max(1, t), dx, dy))
    print('best shifts', sorted(sc)[-3:])
off = sum(1 for y in range(240) for x in range(256) if img[y][x + SIDE] is not None and rgb(hw(fx + x, y)) != img[y][x + SIDE])
print('layers %d tiles; frame at x=%d; middle pixels that differ from the real frame: %d of %d (sprites, HUD and effects differ too)'
      % (len(spr), fx, off, sum(1 for y in range(240) for x in range(256) if img[y][x + SIDE] is not None)))
out = Image.new('RGB', (WIDTH, 240))
px = out.load()
band = [all(hw(fx + x, y) & 0x7FFF == 0 for x in range(256)) for y in range(240)]   # the game's black lines top and bottom
print('black lines', [y for y in range(240) if band[y]][:3], '...', [y for y in range(240) if band[y]][-3:])
for y in range(240):
    for x in range(WIDTH):
        px[x, y] = (0, 0, 0) if band[y] else img[y][x] or (0, 0, 0)
    for x in range(256):
        px[x + SIDE, y] = rgb(hw(fx + x, y))
out.save(OUT)
diff = Image.new('RGB', (256, 240)); dp = diff.load()
for y in range(240):
    for x in range(256):
        a = img[y][x + SIDE]
        dp[x, y] = (40, 40, 40) if a is None else (255, 0, 0) if rgb(hw(fx + x, y)) != a else (0, 90, 0)
diff.save(OUT.replace('.png', '_diff.png'))
