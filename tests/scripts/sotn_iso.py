#!/usr/bin/env python3
"""Lists or extracts files from SotN's track 1 (raw 2352-byte MODE2 sectors, ISO 9660).

  sotn_iso.py BIN list [DIR]          every file under DIR (default the root), recursively
  sotn_iso.py BIN get PATH OUT         one file (PATH like ST/NO0/NO0.BIN)
  sotn_iso.py BIN glob PATTERN OUTDIR  every file whose path matches (fnmatch), into OUTDIR (game data: local only)
"""
import sys, struct, fnmatch, os
f = open(sys.argv[1], 'rb')
def sec(n):
    f.seek(n * 2352); s = f.read(2352)
    return s[24:24 + 2048]
def read(lba, size):
    out = bytearray(); n = 0
    while len(out) < size: out += sec(lba + n); n += 1
    return bytes(out[:size])
pvd = sec(16)
root = pvd[156:156 + 34]
def entries(lba, size):
    d = read(lba, size); o = 0
    while o < len(d):
        l = d[o]
        if l == 0: o = (o // 2048 + 1) * 2048; continue
        e = d[o:o + l]; elba, esz, flags, nl = struct.unpack_from('<I', e, 2)[0], struct.unpack_from('<I', e, 10)[0], e[25], e[32]
        name = e[33:33 + nl].decode('latin1').split(';')[0]
        if name not in ('\x00', '\x01'): yield name, elba, esz, bool(flags & 2)
        o += l
def walk(lba, size, path=''):
    for n, l, s, d in entries(lba, size):
        p = path + n
        if d: yield from walk(l, s, p + '/')
        else: yield p, l, s
rl, rs = struct.unpack_from('<I', root, 2)[0], struct.unpack_from('<I', root, 10)[0]
files = list(walk(rl, rs))
cmd = sys.argv[2]
if cmd == 'list':
    pre = sys.argv[3] if len(sys.argv) > 3 else ''
    for p, l, s in files:
        if p.startswith(pre): print('%8d %8d %s' % (l, s, p))
elif cmd == 'get':
    for p, l, s in files:
        if p == sys.argv[3]: open(sys.argv[4], 'wb').write(read(l, s))
elif cmd == 'glob':
    os.makedirs(sys.argv[4], exist_ok=True)
    for p, l, s in files:
        if fnmatch.fnmatch(p, sys.argv[3]): open(os.path.join(sys.argv[4], p.replace('/', '_')), 'wb').write(read(l, s)); print(p, s)
