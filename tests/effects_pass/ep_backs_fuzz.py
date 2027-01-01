"""core/ws/sotn_back.c over damaged RAM. It reads the game's numbers in every frame, also while an area is being loaded over the last one, so none of them may make it crash, read or write outside, hang, or send
anything but whole packets of its own kinds into the strips. Here it is compiled with the address and undefined-behaviour sanitizers and run over RAM from every stage with a backdrop: as it is, with up to 400 words
of what it reads changed, with a whole table overwritten, with another stage's number, with a torn display list, and all of that at once.
  python3 -B ep_backs_fuzz.py [SECONDS]     60 by default, after ../sotn_build_host.sh. JOBS=n processes (6), SEED=n other damage, BACK=file: another sotn_back.c"""
import os, subprocess, sys, tempfile
from ep_backs import *
WANT = [(0, 8), (1, 1), (1, 3), (1, 13), (0x21, 3), (0x21, 13), (2, 9), (0x22, 9), (3, 10), (3, 24), (4, 2), (4, 4), (4, 8), (0x24, 8), (6, 0), (6, 9), (6, 14), (0x26, 0), (0x26, 9), (7, 0), (7, 2), (0x27, 0), (9, 12), (9, 15),
        (9, 25), (0x29, 15), (0xB, 0), (0x2B, 1), (0xC, 19), (0xD, 9), (0x2D, 9), (0x12, 0), (0x1F, 0), (0x41, 0), (0x41, 18),
        (6, 18, 11, 384, 896), (6, 18, 11, 640, 640), (0x26, 42, 49, 384, 384), (0x26, 42, 49, 640, 128)]                                            # the walls outside the chapels' towers (0.41): the room's left and top on the map, where he sees the wall's end
C = r'''
#include <signal.h>
#include <stdio.h>
#include <time.h>
#include <unistd.h>
#include "BACKC"
#include "gte_divider.c"
psxRegisters psxRegs;
static unsigned char *ram;
static uint64_t rs;
static char what[400];
static uint32_t rnd(void) { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return (uint32_t)(rs >> 16); }
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec * 1e-9; }
static void late(int s) { (void)!write(1, "HANGS: ", 7); (void)!write(1, what, strlen(what)); (void)!write(1, "\n", 1); _exit(3); }
static void put(uint32_t a, uint32_t w) { memcpy(ram + a, &w, 4); }
static uint32_t word(void)
{
  switch (rnd() % 8) {
  case 0: return 0;
  case 1: return 0xFFFFFFFF;
  case 2: return rnd();
  case 3: return 0x80000000u | (rnd() & 0x1FFFFF);
  case 4: return rnd() & 0xFF;
  case 5: return (rnd() & 0x3FF) | (rnd() & 0x3FF) << 16;
  case 6: return 0x7FFFFFFF;
  default: return 0u - (rnd() & 0x7FF);
  }
}
/* the things, their primitives, the tile layers, the stage's own tables, the two frames' buffers, the palettes' ids, the camera's step, the shake, the stage's number */
static const struct { uint32_t at, len; } AREA[] = { { 0x733D8, 0xBC * 256 }, { 0x86FEC, 0x34 * 0x600 }, { 0x73084, 0x400 }, { 0x180000, 0x58000 }, { 0x3CB08, 2 * 0x177F4 }, { 0x3C104, 0x800 }, { 0x137500, 0x400 }, { 0x6C370, 0x40 }, { 0x974A0, 4 } };
#define AREAS (sizeof AREA / sizeof *AREA)
static const uint8_t STAGES[] = { 0, 1, 2, 3, 4, 6, 7, 9, 0xB, 0xC, 0xD, 0x12, 0x16, 0x19, 0x1F, 0x20, 0x21, 0x22, 0x23, 0x24, 0x26, 0x27, 0x29, 0x2B, 0x2C, 0x2D, 0x3B, 0x41, 0xFF };
static int length(uint32_t w)              /* a packet's words; 0: not one of ours */
{
  int c = w >> 24;
  return c >= 0x20 && c < 0x40 ? (c & 8 ? 4 : 3) * (1 + (c >> 2 & 1) + (c >> 4 & 1)) + !(c & 16) : c >= 0x50 && c < 0x54 ? 4 : c >= 0x60 && c < 0x80 ? 2 + (c >> 2 & 1) + !(c >> 3 & 3) : c == 0xE1;
}
int main(int argc, char **argv)            /* SECONDS SEED DUMP... */
{
  double end = now() + atof(argv[1]), t, worst = 0;
  int i, k, r, dumps = argc - 3, most = 0;
  long n = 0, got = 0;
  unsigned char **dump = malloc(dumps * sizeof *dump);
  rs = strtoull(argv[2], 0, 0) * 0x9E3779B97F4A7C15ull + 1;
  ram = calloc(1, 0x210000);               /* what lies behind the 2 MB is the console's too */
  psxRegs.ptrs.psxM = (void *)ram;
  signal(SIGALRM, late);
  for (i = 0; i < dumps; i++) {
    FILE *f = fopen(argv[3 + i], "rb");
    dump[i] = malloc(0x200000);
    if (!f || fread(dump[i], 1, 0x200000, f) != 0x200000) return 2;
    fclose(f);
  }
  for (; now() < end; n++) {
    int kind = rnd() % 6, margin = rnd() & 1 ? 19 : 43, d = rnd() % dumps;
    const struct sotn_back *b;
    uint32_t ot, w;
    memcpy(ram, dump[d], 0x200000);
    memcpy(&w, ram + 0x6C37C, 4);
    ot = 0x3CB08 + ((w & 0x1FFFFF) >= 0x3CB08 + 0x177F4) * 0x177F4 + 0x474;
    if (kind == 1 || kind == 5)
      for (k = 1 + rnd() % 400; k--; ) { int a = rnd() % AREAS; put(AREA[a].at + (rnd() % AREA[a].len & ~3u), word()); }
    if (kind == 2) {
      int a = rnd() % AREAS, same = rnd() & 1;
      uint32_t from = rnd() % AREA[a].len & ~3u, len = rnd() % (AREA[a].len - from + 1) & ~3u, j;
      for (w = word(), j = 0; j < len; j += 4) { if (!same) w = word(); put(AREA[a].at + from + j, w); }
    }
    if (kind == 3 || kind == 5) put(0x974A0, STAGES[rnd() % sizeof STAGES]);
    if (kind == 4 || kind == 5)
      for (k = 1 + rnd() % 12; k--; ) { w = word(); put(rnd() & 1 ? 0x3CB08 + (rnd() % (2 * 0x177F4) & ~3u) : ot + (rnd() % 0x200) * 4, rnd() & 1 ? (w & 0x1FFFFF & ~3u) | (rnd() % 16) << 24 : w); }
    snprintf(what, sizeof what, "%s, damage %d, margin %d, seed %s, round %ld", argv[3 + d], kind, margin, argv[2], n);
    alarm(20);
    t = now();
    r = sotn_back_list(ot | 0x80000000u, margin, &b);
    t = now() - t;
    alarm(0);
    got += r;
    if (t > worst) worst = t;
    if (r > most) most = r;
    if (r < 0 || r > ADDS) return printf("%d PIECES: %s\n", r, what), 4;
    for (i = 0; i < r; i++) {
      const uint32_t *p = b[i].w, *e = p + b[i].n;
      if (b[i].lo >= b[i].hi || b[i].lo < -margin || b[i].hi > 256 + margin || b[i].n <= 0 || p < words || e > words + WORDS)
        return printf("PIECE %d: columns %d to %d, %d words: %s\n", i, b[i].lo, b[i].hi, b[i].n, what), 5;
      for (; p < e; p += k)
        if (!(k = length(*p)) || k > e - p)
          return printf("PACKET %08x in piece %d, %d words left: %s\n", *p, i, (int)(e - p), what), 6;
    }
  }
  printf("%ld lists, %.1f pieces each and at most %d, the slowest %.1f ms\n", n, (double)got / n, most, worst * 1e3);
  return 0;
}
'''
def dump(j):
    (s, r, *wall), t = j; d = ep_place.DR[0]; o = []
    if wall: r = next(int(i) for k, R in json.load(open(D + 'rooms.json')).items() if int(k, 16) == s for i, v in R.items() if v[:2] == [r, wall[0]])
    for f in [f for f in sorted(set(flights())) if f[:2] == (s, r)][:1 if wall else 2]:
        weather(d, 0 if s == 1 else 1 if s == 0x21 else None)
        if not placed(d, s, r, *f[3:5], tag='OPEN 294'): continue
        d.w32(0x80097418, 1); q = sorted(places(f[2])); lead(d, f[3], f[4], q[len(q) // 2]) if not wall else lead(d, f[3], wall[2], wall[1], down=f[4]); o.append('%s/%02x_%d_%d.ram' % (t, s, r, sum(wall) + len(o))); open(o[-1], 'wb').write(ram(d))
    return o
if __name__ == '__main__':
    third = W + '/third_party/pcsx_rearmed'; inc = [ROOT + '/core/inc', ROOT + '/core/ws', third + '/include', third + '/libpcsxcore', third + '/plugins/gpulib']; n = int(os.environ.get('JOBS', 6)); seed = int(os.environ.get('SEED', 1))
    with tempfile.TemporaryDirectory(dir=W) as t:                                                    # on the disk: the dumps are 2 MB each
        open(t + '/t.c', 'w').write(C.replace('BACKC', os.environ.get('BACK', ROOT + '/core/ws/sotn_back.c')))
        subprocess.run(['gcc', '-g', '-O1', '-w', '-fsanitize=address,undefined', '-fno-sanitize=alignment', '-fno-sanitize-recover=undefined', '-fno-omit-frame-pointer', '-DHAVE_LIBRETRO', '-DNO_FRONTEND', '-DREARMED', '-DDRC_DISABLE', *('-I' + i for i in inc), t + '/t.c', '-o', t + '/t'], check=True)
        with mp.get_context('fork').Pool(4, ep_place.begin, ()) as p: F = sum(p.map(dump, [(q, t) for q in WANT], 1), [])
        P = [subprocess.Popen([t + '/t', sys.argv[1] if len(sys.argv) > 1 else '60', str(seed * 1000 + i), *F], env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0', 'UBSAN_OPTIONS': 'print_stacktrace=1'}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for i in range(n)]
        O = [p.communicate()[0].strip() for p in P]; bad = [o for p, o in zip(P, O) if p.returncode]
    print('\n'.join(O if not bad else bad)); print('%d dumps, %d processes: %s' % (len(F), n, '%d WITH A FAULT' % len(bad) if bad else 'nothing wrong')); sys.exit(bool(bad))
