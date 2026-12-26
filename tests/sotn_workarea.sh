#!/bin/bash
# Hash the disc and set up ~/sotn-work (test material, no spaces in paths).
#   bash tests/sotn_workarea.sh ["folder with the disc's .cue and .bin files"]     (default: the one above the tree)
set -e
D="${1:-$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)/Castlevania - Symphony of the Night (USA)}"
W=~/sotn-work
mkdir -p $W/disc $W/saves $W/shots
cat "$D/Castlevania - Symphony of the Night (USA).cue"
echo "--- hashes"
for f in "$D"/*.bin; do echo "$(basename "$f")"; md5sum "$f" | cut -d' ' -f1; sha1sum "$f" | cut -d' ' -f1; crc32 "$f" 2>/dev/null || python3 -c "import zlib,sys;c=0
f=open(sys.argv[1],'rb')
while True:
  b=f.read(1<<24)
  if not b: break
  c=zlib.crc32(b,c)
print('%08x'%c)" "$f"; done
cp "$D/Castlevania - Symphony of the Night (USA).cue" $W/disc/sotn.cue
for f in "$D"/*.bin; do ln -sf "$f" "$W/disc/$(basename "$f")"; done
ls -la $W/disc
echo "--- SYSTEM.CNF"
python3 - "$D/Castlevania - Symphony of the Night (USA) (Track 1).bin" <<'EOF'
import sys
f=open(sys.argv[1],'rb')
def sec(n):
    f.seek(n*2352+24); return f.read(2048)
pvd=sec(16); root=pvd[156:156+34]
lba=int.from_bytes(root[2:6],'little'); size=int.from_bytes(root[10:14],'little')
d=b''.join(sec(lba+i) for i in range((size+2047)//2048)); i=0
while i<len(d):
    l=d[i]
    if l==0: i=(i//2048+1)*2048; continue
    name=d[i+33:i+33+d[i+32]].decode('ascii','replace'); el=int.from_bytes(d[i+2:i+6],'little'); sz=int.from_bytes(d[i+10:i+14],'little')
    print(name, el, sz)
    if name.startswith('SYSTEM.CNF'): print(sec(el)[:sz].decode('ascii','replace'))
    i+=l
EOF
