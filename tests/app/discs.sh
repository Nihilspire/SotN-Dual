#!/bin/bash
# tests/app: the player's own disc in the shapes the rig wants, into <WORK>/disc on WSL's own disk (2 GB more than the two .bin files):
#   tracks/   a file for each track, with the .cue (hard links where they can be)     disc1.chd   made here by chdman
#   one/      the whole disc in one .bin with its .cue                                iso/        its first track as an .iso, which has no music
# bash tests/app/discs.sh [the .cue]   (the one tests/sotn_workarea.sh sets up when none is given). It is only read. What's there already stays.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"; . "$HERE/game.env"; W="${RIG_WORK:-$HOME/$WORK}"; D="$W/disc"; N="${DISC1%.chd}"
CUE="$(readlink -f "${1:-$HOME/$WORK/disc/sotn.cue}")"; mkdir -p "$D/tracks" "$D/one" "$D/iso"
python3 -I - "$CUE" "$D" "$N" <<'EOF'
import os, re, shutil, sys
cue, D, N = sys.argv[1:]; txt = open(cue, encoding='utf-8', errors='replace').read(); src = [os.path.realpath(os.path.join(os.path.dirname(cue), f)) for f in re.findall(r'FILE\s+"([^"]+)"', txt)]
if len(src) != 2: sys.exit('%s has %d files, not two' % (cue, len(src)))
def put(a, b):
    if os.path.exists(b): return
    try: os.link(a, b)
    except OSError: shutil.copyfile(a, b + '.part'); os.replace(b + '.part', b)
names = ['%s (Track %d).bin' % (N, i + 1) for i in range(2)]
for a, n in zip(src, names): put(a, '%s/tracks/%s' % (D, n))
it = iter(names); open('%s/tracks/%s.cue' % (D, N), 'w', newline='').write(re.sub(r'(FILE\s+")[^"]+(")', lambda m: m[1] + next(it) + m[2], txt))
one, iso = '%s/one/%s.bin' % (D, N), '%s/iso/%s.iso' % (D, N)
if not os.path.exists(one):
    with open(one + '.part', 'wb') as o:
        for a in src:
            with open(a, 'rb') as f: shutil.copyfileobj(f, o, 1 << 22)
    os.replace(one + '.part', one)
n = os.path.getsize(src[0]) // 2352; msf = lambda s: '%02d:%02d:%02d' % (s // 4500, s // 75 % 60, s % 75)
open('%s/one/%s.cue' % (D, N), 'w').write('FILE "%s.bin" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n  TRACK 02 AUDIO\n    INDEX 00 %s\n    INDEX 01 %s\n' % (N, msf(n), msf(n + 150)))
if not os.path.exists(iso):
    with open(src[0], 'rb') as f, open(iso + '.part', 'wb') as o:
        while True:
            b = f.read(2352 * 4096)
            if not b: break
            o.write(b''.join(b[i + 24:i + 2072] for i in range(0, len(b), 2352)))
    os.replace(iso + '.part', iso)
EOF
[ -s "$D/disc1.chd" ] || { nice chdman createcd -np 4 -i "$D/tracks/$N.cue" -o "$D/part.chd" > /dev/null 2>&1; mv "$D/part.chd" "$D/disc1.chd"; }
echo "$D: disc1.chd $(stat -c %s "$D/disc1.chd") bytes, tracks/ $(ls "$D/tracks" | wc -l) files, one/ $(ls "$D/one" | wc -l) files, iso/ $(ls "$D/iso" | wc -l) file"
