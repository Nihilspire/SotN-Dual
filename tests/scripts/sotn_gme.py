#!/usr/bin/env python3
# Convert a folder's DexDrive .gme saves to raw 128 KB memory cards (.srm) and list what each holds.
#   python3 tests/scripts/sotn_gme.py [FOLDER]     (default: the one above the tree)
import glob, os, sys, zipfile, io
P = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
OUT = os.path.expanduser('~/sotn-work/saves')
os.makedirs(OUT, exist_ok=True)

def card_from(data):
    if len(data) == 131072: return data
    if len(data) == 134976 and data[:12].startswith(b'123-456-STD'): return data[3904:]
    if len(data) > 131072 and data[3904:3906] == b'MC': return data[3904:3904 + 131072]
    return None

def entries(card):
    out = []
    for i in range(1, 16):
        fr = card[i * 128:(i + 1) * 128]
        if fr[0] == 0x51:  # first block of a save
            name = fr[10:30].split(b'\0')[0].decode('ascii', 'replace')
            blk = card[i * 8192:(i + 1) * 8192]
            title = blk[4:68].split(b'\0\0')[0]
            try: t = title.decode('shift_jis', 'replace')
            except Exception: t = '?'
            out.append((i, name, t))
    return out

items = []
for f in sorted(glob.glob(P + '/*.gme')):
    items.append((os.path.basename(f), open(f, 'rb').read()))
for z in sorted(glob.glob(P + '/*.zip')):
    with zipfile.ZipFile(z) as zf:
        for n in zf.namelist():
            items.append((os.path.basename(z) + ':' + n, zf.read(n)))
for name, data in items:
    c = card_from(data)
    tag = os.path.splitext(name.split(':')[0])[0].replace('castlevania-symphony-of-the-night.', '')
    if c is None:
        print('%-50s %7d bytes: not a card' % (name, len(data))); continue
    open(os.path.join(OUT, tag + '.srm'), 'wb').write(c)
    print('%-50s -> %s.srm' % (name, tag))
    for i, n, t in entries(c):
        print('     block %2d  %-22s %s' % (i, n, t))
