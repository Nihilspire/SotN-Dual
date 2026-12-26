#!/usr/bin/env python3
"""0.21, the lighting effects: frames for GameFx (game data, so local only), and that the core's picture stays what it was.

  sotn_fx_dump.py OUTDIR WIDTH STATE...      WIDTH 294 (16:9), 256 (4:3)
For each state: runs it with the effects' class map off and on, the same buttons (walk right, jump), and compares every
tenth frame, pixel for pixel; then keeps OUTDIR/<state>.fx (GameFx's input) and OUTDIR/<state>_k.png (picture beside its
kinds: far black, wall grey, stone in front light grey, figure red, figure behind a wall orange, HUD green; the light laid over a pixel is in the
label's upper bits, sotn_ws.c). FRAMES=n (60). SEQ=n: n frames one after the other
instead, OUTDIR/<state>_000.fx ..., walking right and jumping (flicker: tests/fx)."""
import os, struct, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sotn_warp import Drive
PAL = np.array([[0, 0, 0], [110, 110, 110], [170, 170, 170], [230, 50, 50], [255, 150, 40], [60, 110, 255], [40, 190, 90]] + [[255, 0, 255]] * 249, np.uint8)
def shot(d, tag):
    p = '/tmp/fx_%s_%d.ppm' % (tag, os.getpid()); d.c('shot ' + p); a = np.array(Image.open(p)); os.remove(p); return a
def load(path):
    b = open(path, 'rb').read(); h = struct.unpack('<16i', b[:64]); g = np.frombuffer(b, np.uint8, 2048, 64).reshape(16, 32, 4)
    return h, g, np.frombuffer(b, np.uint8, h[1] * h[2] * 4, 2112).reshape(h[2], h[1], 4)
if __name__ == '__main__':
    out, w = sys.argv[1], int(sys.argv[2]); os.makedirs(out, exist_ok=True); n = int(os.environ.get('FRAMES', 60)); bad = 0
    d = Drive('fx%d' % os.getpid(), os.environ.get('THREAD', 'auto')); d.c('framed 1'); d.c('borders 1')
    if os.environ.get('SEQ'):
        d.c('fx 1'); d.c('wide %d %d' % (w, w > 256))
        for st in sys.argv[3:]:
            d.c('loadstate ' + st); d.c('run 20')
            for i in range(int(os.environ['SEQ'])):
                d.c('btn %x' % (0x81 if i % 60 > 45 else 0x80)); d.c('run 1'); d.c('fxshot %s/%s_%03d.fx' % (out, os.path.basename(st)[:-6], i))
        d.c('quit'); sys.exit(0)
    for st in sys.argv[3:]:
        name = os.path.basename(st).replace('.state', ''); seen = []
        for on in (0, 1):
            d.c('fx %d' % on); d.c('wide %d %d' % (w, w > 256)); d.c('loadstate ' + st); d.c('run 6'); f = []
            for i in range(n // 10):
                d.c('btn %x' % (0 if i % 3 == 2 else 0x81 if i % 3 == 1 else 0x80)); d.c('run 10'); f.append(shot(d, 'a'))
            d.c('btn 0'); seen.append(f)
        diff = sum(int((a != b).any(-1).sum()) if a.shape == b.shape else 10 ** 6 for a, b in zip(*seen))
        p = '%s/%s.fx' % (out, name); size = int(d.c('fxshot ' + p)); note = 'no play'
        if size:
            h, g, px = load(p); k = px[..., 3] & 7; pic = px[..., :3]
            same = (pic >> 3 == shot(d, 'b')[: h[2]] >> 3).all()
            t = np.zeros_like(pic); gx, gy = h[3], h[4]
            for y in range(16):
                for x in range(32):
                    c = g[y, x, 0] // 32
                    if c in (2, 3, 4):
                        x0, y0 = gx + x * 16, gy + y * 16 + (8 if c == 3 else 0); t[max(0, y0):max(0, y0 + (16 if c == 2 else 8)), max(0, x0):max(0, x0 + 16), 2] = 90
                    elif c == 1: t[max(0, gy + y * 16):max(0, gy + y * 16 + 16), max(0, gx + x * 16):max(0, gx + x * 16 + 16), 1] = 50
            Image.fromarray(np.hstack([pic, np.maximum(PAL[k], 0), np.clip(pic // 2 + t, 0, 255)])).save('%s/%s_k.png' % (out, name))
            note = 'stage %02x wet %d kinds %s%s' % (h[7], h[10], ' '.join('%.0f' % (100 * (k == i).mean()) for i in range(7)), '' if same else ' PICTURE DIFFERS')
            bad += not same
        bad += diff > 0
        print('%-14s off/on pixels different %d  %s' % (name, diff, note), flush=True)
    d.c('quit'); print('PROBLEMS %d' % bad); sys.exit(bad > 0)
