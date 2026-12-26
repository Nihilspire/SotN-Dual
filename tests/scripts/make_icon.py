#!/usr/bin/env python3
"""The app's icon (0.29): the castle, the same castle turned half round under it, and DUAL where the two meet. An adaptive icon:
the sky and the moons behind, the castles and the word in front, and a one-colour layer for themed icons. Pixel art on 108 cells
(1 dp each; the word's are 2 dp), all of it drawn here from shapes: nothing comes from the game.
Run:  python3 tests/scripts/make_icon.py                  app/res/mipmap-*/ic_launcher* and app/icon-512.png
      python3 tests/scripts/make_icon.py --sheet FILE     round, rounded square, small and themed, on one picture
      python3 tests/scripts/make_icon.py --check          the safe circle, the half turn, the word's place, the files' sizes"""
import functools, math, os, sys
from PIL import Image, ImageDraw

APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'app')
N = 108; SEEN = (18, 18, 90, 90)        # the 72 dp a launcher shows; what matters stays within 33 cells of the middle (66 dp)
INK, WHITE = '#080610', '#ffffff'
NIGHT, BLOOD = ('#141a48', '#1c2660', '#28357c'), ('#4c0a1c', '#6c1024', '#8e182c')      # the two skies, from the rim inwards
MOON, RED_MOON, LAMP, EMBER = ('#f4ecc8', '#d8caa0'), ('#e8485a', '#c02c44'), '#f8c048', '#ff7a50'
GLYPH = {'D': ['1111.', '1...1', '1...1', '1...1', '1...1', '1...1', '1111.'], 'U': ['1...1'] * 6 + ['.111.'],
         'A': ['.111.', '1...1', '1...1', '11111', '1...1', '1...1', '1...1'], 'L': ['1....'] * 6 + ['11111']}
#         middle, width, foot of the roof, height of the roof
TOWERS = ((55, 8, 31, 9.6), (47, 5, 37, 7), (64, 5, 35, 8), (70, 5, 40, 6), (39, 5, 39, 8), (33, 4, 43, 5), (77, 4, 42.5, 6))
WALLS = ((29, 46, 82, 48), (36, 43, 74, 48), (45, 40, 66, 48))
WINDOWS = ((54, 33, 55, 35), (47, 39, 47, 40), (63, 37, 64, 38), (39, 41, 39, 42), (57, 41, 57, 42), (70, 42, 70, 43))
DENSITIES = (('mdpi', 1), ('hdpi', 1.5), ('xhdpi', 2), ('xxhdpi', 3), ('xxxhdpi', 4))


def rgb(s): return tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))
def disc(cx, cy, r): return {(x, y) for y in range(N) for x in range(N) if (x + .5 - cx) ** 2 + (y + .5 - cy) ** 2 <= r * r}
def box(x0, y0, x1, y1): return {(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)}
def turned(px): return {(N - 1 - x, N - 1 - y) for x, y in px}


@functools.lru_cache(None)
def castle():
    """the upper castle's cells: those its towers, roofs and walls cover at least half"""
    k = 8; im = Image.new('L', (N * k, N * k), 0); d = ImageDraw.Draw(im); put = lambda *q: d.polygon([(x * k, y * k) for x, y in q], fill=255)
    for x, w, top, roof in TOWERS:
        h = w / 2; put((x - h, top), (x + h, top), (x + h, 48), (x - h, 48)); put((x - h - 1.1, top + .5), (x, top - roof), (x + h + 1.1, top + .5))
    for x0, y0, x1, y1 in WALLS: put((x0, y0), (x1, y0), (x1, y1), (x0, y1))
    put((59, 36), (62.5, 38), (62.5, 41), (59, 41))
    px = im.resize((N, N), Image.BOX).load(); return frozenset((x, y) for y in range(N) for x in range(N) if px[x, y] >= 128)


@functools.lru_cache(None)
def word():
    pts = set(); x = N // 2 - 23; y = N // 2 - 7          # 46 by 14 cells, in the very middle
    for c in 'DUAL':
        pts |= {(x + 2 * i + a, y + 2 * r + b) for r, row in enumerate(GLYPH[c]) for i, ch in enumerate(row) if ch == '1' for a in (0, 1) for b in (0, 1)}; x += 12
    return frozenset(pts)


@functools.lru_cache(None)
def background():
    out = {}; up = box(0, 0, N - 1, N // 2 - 1); rings = [box(0, 0, N - 1, N - 1), disc(54, 54, 46), disc(54, 54, 36)]
    for r, a, b in zip(rings, NIGHT, BLOOD):
        for p in r: out[p] = a if p in up else b
    moon = disc(45, 33, 9); lit = disc(43.6, 31.8, 8.6)
    for p in moon: out[p] = MOON[0 if p in lit else 1]
    for p in turned(moon): out[p] = RED_MOON[0 if p in turned(lit) else 1]
    return out


@functools.lru_cache(None)
def foreground():
    out = {p: INK for p in box(0, 46, N - 1, 61) | castle() | turned(castle())}; lamps = set().union(*(box(*w) for w in WINDOWS))
    for p in lamps: out[p] = LAMP
    for p in turned(lamps): out[p] = EMBER
    for p in word(): out[p] = WHITE
    return out


def monochrome():
    """the castles with their windows open and the word: the ground between them stays clear"""
    return {p: WHITE for p, c in foreground().items() if p in word() or (c == INK and not 46 <= p[1] < 62)}


def picture(px, size=N):
    im = Image.new('RGBA', (N, N), (0, 0, 0, 0))
    for p, c in px.items(): im.putpixel(p, rgb(c) + (255,))
    return im.resize((size, size), Image.NEAREST) if size % N == 0 else im.resize((N * 8, N * 8), Image.NEAREST).resize((size, size), Image.BOX)


def seen(size, form=None, themed=None):
    """what a launcher shows; form = its mask, themed = (back, ink)"""
    if themed: im = Image.new('RGBA', (N, N), rgb(themed[0]) + (255,)); im.paste(Image.new('RGBA', (N, N), rgb(themed[1]) + (255,)), (0, 0), picture(monochrome()))
    else: im = picture(background()); im.alpha_composite(picture(foreground()))
    big = im.crop(SEEN).resize((1152, 1152), Image.NEAREST)
    if form: m = Image.new('L', (1152, 1152), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, 1151, 1151], {'round': 576, 'square': 210}[form], fill=255); big.putalpha(m)
    return big.resize((size, size), Image.BOX if 1152 % size == 0 else Image.LANCZOS)


XML = '''<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@mipmap/ic_launcher_background"/>
    <foreground android:drawable="@mipmap/ic_launcher_foreground"/>
    <monochrome android:drawable="@mipmap/ic_launcher_monochrome"/>
</adaptive-icon>
'''


def write(app):
    for name, k in DENSITIES:
        out = os.path.join(app, 'res', 'mipmap-' + name); os.makedirs(out, exist_ok=True); save = lambda im, f: im.save(os.path.join(out, 'ic_launcher%s.png' % f), optimize=True)
        s = int(N * k); save(picture(background(), s).convert('RGB'), '_background'); save(picture(foreground(), s), '_foreground'); save(picture(monochrome(), s), '_monochrome')
        save(seen(int(48 * k), 'square'), '')          # Android 7 and older
    out = os.path.join(app, 'res', 'mipmap-anydpi-v26'); os.makedirs(out, exist_ok=True); open(os.path.join(out, 'ic_launcher.xml'), 'w', newline='\n').write(XML)
    seen(512).convert('RGB').save(os.path.join(app, 'icon-512.png'), optimize=True)


def sheet(path):
    im = Image.new('RGB', (980, 360), (38, 40, 48)); put = lambda q, x, y: im.paste(q, (x, y), q)
    put(seen(288, 'round'), 24, 36); put(seen(288, 'square'), 336, 36); x = 648
    for s in (96, 72, 48): put(seen(s, 'round'), x, 36 + (96 - s) // 2); put(seen(s, 'square'), x, 140 + (96 - s) // 2); x += s + 20
    put(seen(96, 'round', ('#1f2b3a', '#c6dcff')), 648, 244); put(seen(96, 'round', ('#d9e4c8', '#33421f')), 764, 244); im.save(path)


def check():
    bad = []; far = lambda p: max(math.hypot(p[0] + a - 54, p[1] + b - 54) for a in (0, 1) for b in (0, 1)); art = {p for p in castle() if p[1] < 46} | word()
    if max(map(far, art)) > 33: bad.append('art past the safe circle: %s' % sorted(p for p in art if far(p) > 33)[:6])
    fg = foreground()
    if turned(fg) != set(fg): bad.append('the lower castle is not the upper one turned')
    xs, ys = {x for x, y in word()}, {y for x, y in word()}
    if (min(xs) + max(xs), min(ys) + max(ys)) != (N - 1, N - 1): bad.append('the word is off the middle')
    if len(background()) != N * N: bad.append('the background has holes')
    if set(map(lambda p: fg[p], box(0, 46, N - 1, 61))) != {INK, WHITE}: bad.append('something shows through the ground behind the word')
    for name, k in DENSITIES:
        for f, s in (('', 48), ('_background', 108), ('_foreground', 108), ('_monochrome', 108)):
            q = os.path.join(APP, 'res', 'mipmap-' + name, 'ic_launcher%s.png' % f)
            if not os.path.exists(q) or Image.open(q).size != (int(s * k),) * 2: bad.append('missing or of the wrong size: ' + os.path.relpath(q, APP))
    print('\n'.join(bad) or 'icon: all checks passed'); return bad


if __name__ == '__main__':
    if len(sys.argv) < 2: write(APP); print('icon: written'); sys.exit(1 if check() else 0)
    elif sys.argv[1] == '--sheet': sheet(sys.argv[2])
    elif sys.argv[1] == '--check': sys.exit(1 if check() else 0)
