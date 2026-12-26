#!/usr/bin/env python3
# Contact sheet of a folder's PNGs (sorted), each scaled to 256x192 cell with its name.
import sys, glob, os
from PIL import Image, ImageDraw
d, out = sys.argv[1], sys.argv[2]
pat = sys.argv[3] if len(sys.argv) > 3 else '*.png'
fs = sorted(f for f in glob.glob(os.path.join(d, pat)) if not os.path.basename(f).startswith('sheet'))
cols = 6; cw, ch = 256, 206
rows = (len(fs) + cols - 1) // cols
S = Image.new('RGB', (cols * cw, rows * ch), (40, 40, 40))
dr = ImageDraw.Draw(S)
for i, f in enumerate(fs):
    im = Image.open(f).convert('RGB').resize((cw - 4, 188))
    x, y = (i % cols) * cw, (i // cols) * ch
    S.paste(im, (x + 2, y + 16)); dr.text((x + 4, y + 2), os.path.basename(f)[:-4] + ' %dx%d' % Image.open(f).size, fill=(255, 255, 0))
S.save(out)
print(out, len(fs))
