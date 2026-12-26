#!/bin/bash
# core/ws/sotn_cam.s -> its 101 words as C, with the indices of MM and LIM, and a check that no branch in the
# game's function lands inside the block (its only way in must be the top). Usage: sotn_cam_asm.sh [RAM.bin]
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"; S="$HERE/../../core/ws/sotn_cam.s"; T=$(mktemp -d)
mipsel-linux-gnu-as -march=r3000 -mabi=32 -no-pad-sections -O0 "$S" -o $T/c.o
mipsel-linux-gnu-objcopy -O binary -j .text $T/c.o $T/c.bin
python3 - "$T/c.bin" "$T/c.o" "${1:-}" <<'EOF'
import sys, struct, subprocess
b = open(sys.argv[1], 'rb').read()
assert len(b) == 0x194, 'block is %d bytes, not 0x194' % len(b)
w = struct.unpack('<101I', b)
syms = subprocess.run(['mipsel-linux-gnu-nm', sys.argv[2]], capture_output=True, text=True).stdout.split('\n')
idx = {s.split()[2]: int(s.split()[0], 16) // 4 for s in syms if len(s.split()) == 3}
print('/* core/ws/sotn_cam.s, assembled by tests/scripts/sotn_cam_asm.sh */')
print('#define CAM_MM_AT %d   /* ori t7, zero, MM */' % idx['mm'])
print('#define CAM_LIM_AT %d  /* slti t0, t0, LIM */' % idx['lim'])
print('static const uint32_t cam_block[CAM_N] = {')
for i in range(0, 101, 6): print('  ' + ', '.join('0x%08X' % x for x in w[i:i + 6]) + ',')
print('};')
if sys.argv[3]:
    ram = open(sys.argv[3], 'rb').read()
    lo, hi = 0x800F105C, 0x800F11F0
    org = struct.unpack('<101I', ram[lo & 0x1FFFFF:(lo & 0x1FFFFF) + 0x194])
    h = 2166136261
    for x in org:
        for k in range(4): h = ((h ^ ((x >> (8 * k)) & 255)) * 16777619) & 0xFFFFFFFF
    print('#define CAM_ORIG_HASH 0x%08Xu   /* FNV-1a of the game\'s 101 words there (only the hash is kept) */' % h)
    # branches anywhere in dra (0x800A0000..0x80140000) into the block, other than to its start
    into = []
    for a in range(0x800A0000, 0x80140000, 4):
        x = struct.unpack('<I', ram[a & 0x1FFFFF:(a & 0x1FFFFF) + 4])[0]
        op = x >> 26; t = None
        if op in (4, 5, 6, 7) or (op == 1 and ((x >> 16) & 31) in (0, 1, 16, 17)):
            t = a + 4 + ((x & 0xFFFF) - (0x10000 if x & 0x8000 else 0)) * 4
        elif op in (2, 3):
            t = (a & 0xF0000000) | ((x & 0x3FFFFFF) << 2)
        if t is not None and lo < t < hi and not (lo <= a < hi):
            into.append('%08x -> %08x' % (a, t))
    print('/* branches into the block from outside: %s */' % (', '.join(into) if into else 'none'))
EOF
rm -rf $T
