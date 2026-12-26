#!/usr/bin/env python3
"""The wide study's comparison sheet: for each stop, the game as it is (4:3, pillarboxed in 16:9), 16:9 with black past
the room, and 16:9 with the neighbouring rooms drawn there. Game art: into the project's Renders folder only.

  sotn_wide_sheet.py OUTDIR TAG [TAG...]   (TAGs as sotn_walk.py keeps them in ~/sotn-work/look/map)
"""
import os, subprocess, sys
from PIL import Image, ImageDraw
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
M = os.path.expanduser('~/sotn-work/look/map'); HERE = os.path.dirname(os.path.abspath(__file__))
W, S = 428, 2
rows = []
for t in sys.argv[2:]:
    pics = []
    for flags, name in (([], 'black'), (['-n'], 'neighbours')):
        o = '/tmp/sheet_%s_%s.png' % (t, name)
        subprocess.run(['python3', os.path.join(HERE, 'sotn_wide_mock.py'), '%s/ram_%s.bin' % (M, t), '%s/play_%s.state' % (M, t), o, str(W)] + flags,
                       check=True, stdout=subprocess.DEVNULL)
        pics.append(Image.open(o))
    four = Image.new('RGB', (W, 240)); four.paste(pics[0].crop(((W - 256) // 2, 0, (W + 256) // 2, 240)), ((W - 256) // 2, 0))
    rows.append([four] + pics)
    for k, p in zip(('4x3', 'black', 'neighbours'), [four] + pics): p.resize((W * 3, 720), Image.NEAREST).save(os.path.join(OUT, '%s_%s.png' % (t, k)))
lab = 16
sheet = Image.new('RGB', (3 * W * S + 4 * 8, len(rows) * (240 * S + lab) + lab), (24, 24, 32))
d = ImageDraw.Draw(sheet)
for c, name in enumerate(('as the game is (4:3 in 16:9)', '16:9, black past the room', '16:9, the next rooms drawn past the edge')):
    d.text((8 + c * (W * S + 8), 2), name, fill=(220, 220, 220))
for r, row in enumerate(rows):
    for c, p in enumerate(row):
        sheet.paste(p.resize((W * S, 240 * S), Image.NEAREST), (8 + c * (W * S + 8), lab + r * (240 * S + lab)))
sheet.save(os.path.join(OUT, 'sheet.png'))
print('wrote', OUT)
