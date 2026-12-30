#!/usr/bin/env python3
"""core/ws/sotn_sides.c over damaged RAM (0.37). It reads the display lists of the title, the menus, Game Over and the ending in RAM, also right after a state or a step of REWIND, so none of what
stands there may make it crash, read or write outside, hang, or keep an old picture for good. Here it is compiled with the address and undefined-behaviour sanitizers and gets RAM and VRAM of each
of those scenes: as they are, with words of the lists changed, with corners of the pieces moved, with torn lists, with one scene's numbers and another's lists, and all of that at once.

  sotn_sides_fuzz.py CARD.srm STATE [SECONDS]     60 by default, after ../sotn_build_host.sh. CARD and STATE as for sotn_sides_test.py. JOBS=n processes (6), SEED=n other damage, SIDES=file: another sotn_sides.c"""
import concurrent.futures as cf, os, subprocess, sys, tempfile
import sotn_sides_test as T
ROOT = os.path.abspath(os.path.dirname(os.path.abspath(__file__)) + '/../..'); VRAM = 0x299745          # where VRAM begins in a state
C = r'''
#include <signal.h>
#include <stdio.h>
#include <time.h>
#include <unistd.h>
#include "SIDESC"
#define DOTS (2048 * 1024)                 /* psxlink.c: FB_MAX */
psxRegisters psxRegs;
char CdromId[10] = "SLUS00067";
static unsigned char *ram;
static uint16_t *vram, *wide;
static int wide_w, dispx, dispy;
static uint32_t status;
const uint16_t *sotn_gpu_vram(void) { return vram; }
uint32_t sotn_gpu_status(void) { return status; }
int sotn_gpu_dispx(void) { return dispx; }
int sotn_gpu_dispy(void) { return dispy; }
void gpulib_sotn_ws_sync(void) { }
const uint16_t *gpulib_sotn_wide_last(int f, int *w) { *w = wide_w; return wide_w ? wide + (f & 1) * 512 : NULL; }
#define MOST (1040 * 512)                              /* dots of the biggest picture the core could show */
static uint16_t *shown[3], *noise;                     /* noise, black, white; a picture is the last part of one, so that a read past it is one past the store */
static uint64_t rs;
static char what[400];
static uint32_t rnd(void) { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return (uint32_t)(rs >> 16); }
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec * 1e-9; }
static void late(int s) { (void)!write(1, "HANGS: ", 7); (void)!write(1, what, strlen(what)); (void)!write(1, "\n", 1); _exit(3); }
static void put32(uint32_t a, uint32_t w) { memcpy(ram + (a & 0x1FFFFC), &w, 4); }
static uint32_t word(void)
{
  switch (rnd() % 8) {
  case 0: return 0;
  case 1: return 0xFFFFFFFF;
  case 2: return rnd();
  case 3: return 0x80000000u | (rnd() & 0x1FFFFF);
  case 4: return (0x20 + rnd() % 0x60) << 24 | (rnd() & 0xFFFFFF);
  case 5: return (rnd() & 0x3FF) | (rnd() & 0x3FF) << 16;
  case 6: return 0x7FFFFFFF;
  default: return 0u - (rnd() & 0x7FF);
  }
}
/* corners of the list's pieces moved: anywhere, or to the same distance from the middle of the menu's page */
static void corners(int b)
{
  uint32_t a = (A_GPUBUF + b * GPUBUF_SIZE + GPUBUF_OT) & 0x1FFFFC;
  int count;
  for (count = 0; count < 3000; count++) {
    uint32_t tag = r32(a), c;
    int len = tag >> 24, at = 0, n;
    if (a + 4 + len * 4 > 0x200000) return;
    while (at < len && (n = words((c = r32(a + 4 + at * 4)) >> 24)) && at + n <= len) {
      int cmd = c >> 24, step = 1 + (cmd >> 2 & 1) + (cmd >> 4 & 1), i;
      if (cmd >= 0x28 && cmd < 0x40 && cmd & 8 && rnd() % 4 == 0) {
        int half = rnd() % 1200, x0 = rnd() & 1 ? 180 - half : (int)(rnd() % 2048) - 1024, x1 = rnd() & 1 ? 360 - x0 : (int)(rnd() % 2048) - 1024, y0 = (int)(rnd() % 2048) - 1024, y1 = rnd() & 1 ? y0 + rnd() % 300 : (int)(rnd() % 2048) - 1024;
        for (i = 0; i < 4; i++)
          put32(a + 4 + (at + 1 + i * step) * 4, ((i & 1 ? x1 : x0) & 0xFFFF) | (uint32_t)((i & 2 ? y1 : y0) & 0xFFFF) << 16);
      }
      at += n;
    }
    if (tag & 0x800000) return;
    a = tag & 0x1FFFFC;
  }
}
int main(int argc, char **argv)            /* SECONDS SEED DUMP...: 2 MB of RAM and 1 MB of VRAM each */
{
  static const short W_[] = { 256, 320, 364, 368, 384, 512, 640, 1024, 728 }, H_[] = { 240, 480, 224, 239, 207, 16, 256 };
  double end = now() + atof(argv[1]), t, worst = 0, whole = 0;
  int i, k, dumps = argc - 3, run = 0;
  long n = 0, pictures = 0, kept = 0, plain_n = 0;
  unsigned char **dump = malloc(dumps * sizeof *dump);
  uint16_t *dst = malloc(DOTS * 2), *art = malloc(240 * BORDER_W * 2);
  rs = strtoull(argv[2], 0, 0) * 0x9E3779B97F4A7C15ull + 1;
  ram = malloc(0x200000); vram = malloc(0x100000); wide = calloc(1024 * 240, 2);
  psxRegs.ptrs.psxM = (void *)ram;
  signal(SIGALRM, late);
  for (k = 0; k < 3; k++) for (shown[k] = malloc(MOST * 2), i = 0; i < MOST; i++) shown[k][i] = k ? -(k == 2) : rnd();
  noise = shown[0];
  for (i = 0; i < dumps; i++) {
    FILE *f = fopen(argv[3 + i], "rb");
    dump[i] = malloc(0x300000);
    if (!f || fread(dump[i], 1, 0x300000, f) != 0x300000) return 2;
    fclose(f);
  }
  for (; now() < end; n++) {
    int kind = rnd() % 7, d = rnd() % dumps, width = rnd() % 8 ? 258 + rnd() % 43 * 2 : (int)(rnd() % 600), dim[3], frames = rnd() % 8 ? 1 + rnd() % 4 : 12 + rnd() % 20;
    memcpy(ram, dump[d], 0x200000);
    memcpy(vram, dump[d] + 0x200000, 0x100000);
    snprintf(what, sizeof what, "%s, damage %d, width %d, seed %s, round %ld", argv[3 + d], kind, width, argv[2], n);
    if (kind == 4 || kind == 6) {          /* the numbers of one scene, the lists of another */
      put32(A_GAMESTATE, rnd() % 11);
      if (rnd() & 1) put32(A_ENGSTEP, rnd() % 12);
      if (rnd() & 1) memcpy(ram + (A_GPUBUF & 0x1FFFFF), dump[rnd() % dumps] + (A_GPUBUF & 0x1FFFFF), 2 * GPUBUF_SIZE);
    }
    if (kind == 1 || kind == 6)
      for (k = 1 + rnd() % 400; k--; ) put32(A_GPUBUF + rnd() % (2 * GPUBUF_SIZE), word());
    if (kind == 2 || kind == 6) corners(0), corners(1);
    if (kind == 3 || kind == 6)            /* torn: links that lead elsewhere, lengths that aren't theirs */
      for (k = 1 + rnd() % 12; k--; ) put32(rnd() & 1 ? A_GPUBUF + rnd() % (2 * GPUBUF_SIZE) : A_GPUBUF + (rnd() & 1) * GPUBUF_SIZE + GPUBUF_OT + rnd() % 0x200 * 4, (rnd() & 1 ? A_GPUBUF + rnd() % (2 * GPUBUF_SIZE) : word()) & 0x1FFFFC | (rnd() & 1 ? rnd() % 16 : rnd() % 256) << 24);
    if (kind == 5 || kind == 6)            /* the drawing environment: where the buffer lies, how big, its colour */
      for (k = 1 + rnd() % 4; k--; ) { uint32_t a = A_GPUBUF + (rnd() & 1) * GPUBUF_SIZE + 4 + rnd() % 7 * 4; if (rnd() & 1) put32(a, word()); else ram[(a + rnd() % 4) & 0x1FFFFF] ^= 1 << rnd() % 8; }
    alarm(20);
    if (rnd() % 3 == 0) {                  /* the last wide picture of play is the one the game keeps, or another */
      int m, x, y;
      wide_w = 256 + 2 * (m = 1 + rnd() % 43);
      for (y = 0; y < 240; y++) for (x = 0; x < 256; x++) wide[y * 1024 + x + m] = wide[y * 1024 + 512 + x + m] = vram[y * 1024 + KEPT_X + x] ^ (noise[y * 256 + x] < 200);
    } else if (rnd() & 1) wide_w = 0;
    if (rnd() % 4 == 0) { for (i = 0; i < 240 * BORDER_W; i++) art[i] = rnd(); k = 1 + (rnd() & 1); sotn_sides_art(k, rnd() % 4 ? art : NULL); }
    sotn_sides_borders(rnd() % 3);
    sotn_sides_config(width);
    t = now();
    if (rnd() & 1) sotn_sides_loaded();
    for (k = 0; k < 2; k++) if (rnd() % 4) sotn_sides_list(rnd() % 50 ? 0x80000000u * (rnd() & 1) | (A_GPUBUF + k * GPUBUF_SIZE + GPUBUF_OT) & 0x1FFFFF : rnd());
    t = now() - t;
    if (t > worst) worst = t;
    whole += t;
    for (run = 0; frames--; ) {            /* what the core shows meanwhile, a frame after the other */
      int s = rnd() & 1, w = side[s].made && rnd() % 4 ? side[s].w : W_[rnd() % 9], z = 1 + (rnd() % 3 == 0), h = rnd() % 5 ? 240 : H_[rnd() % 7], pitch, r;
      if (rnd() % 12 == 0) { sotn_sides_wide(); run = 0; }
      if (w <= 512 && h <= 256) w *= z, h *= z;
      pitch = w + rnd() % 3 * 8;
      dispx = side[s].x; dispy = side[s].y;
      if (rnd() % 6 == 0) dispx = rnd() % 1024, dispy = rnd() % 512;
      status = rnd() & 1 ? 1 << 21 : rnd();
      dim[0] = dim[1] = dim[2] = -1;
      r = sotn_sides_frame(shown[rnd() % 3 ? 0 : 1 + rnd() % 2] + MOST - pitch * h, pitch, w, h, dst, dim);
      if (r < -1 || r > 1) return printf("ANSWER %d: %s\n", r, what), 4;
      if (r == 1 && (dim[0] < 1 || dim[1] < 1 || dim[2] < 1 || dim[2] > dim[0] || (long)dim[0] * dim[1] > DOTS)) return printf("SIZE %d x %d, %d: %s\n", dim[0], dim[1], dim[2], what), 5;
      run = r < 0 ? run + 1 : 0;
      if (run > HOLD) return printf("AN OLD PICTURE STAYS for %d frames: %s\n", run, what), 6;
      pictures += r > 0; kept += r < 0; plain_n += !r;
    }
    alarm(0);
  }
  printf("%ld rounds: %ld pictures with sides, %ld without, %ld frames kept; both lists %.2f ms, the slowest %.0f ms\n", n, pictures, plain_n, kept, whole / n * 1e3, worst * 1e3);
  return 0;
}
'''


def dumps(job):
    """RAM and VRAM of one game's scenes; answers the files"""
    what, card, play, out = job; F = []; g = T.Game('fuzz_' + what, T.WIDE, card=None if what in ('title', 'text') else card, state=None if what in ('title', 'text') else play)
    def take(name):
        p = '%s/%s_%s' % (out, what, name); g.c('dumpram ' + p); g.c('statebytes %s.st' % p); s = open(p + '.st', 'rb').read(); os.remove(p + '.st'); open(p, 'ab').write(s[VRAM:VRAM + 0x100000]); F.append(p)
    try:
        if what == 'title':
            g.go(700); take('film'); g.go(800); take('title')
            for btn, n in ((T.START, 90), (T.START, 120), (T.X, 90), (T.X, 90)): g.go(4, btn); g.go(n // 2); take('menu%d' % len(F)); g.go(n - n // 2)
        elif what == 'text': T.opening(g); g.go(60); take('play'); T.dies(g); g.go(300); take('a'); g.go(3000); take('b')
        elif what == 'menu':
            g.go(30); take('play'); g.go(3, T.START)
            for n in (4, 6, 8, 40): g.go(n); take('open%d' % len(F))
            for btn in (T.X, T.X, T.DOWN, T.TRI, T.DOWN, T.X): g.go(3, btn); g.go(9); take('in%d' % len(F)); g.go(30)
        elif what == 'over':
            g.go(30); T.dies(g)
            for n in (2, 10, 30, 60, 100, 100): g.go(n); take('%d' % len(F))
        else:
            g.go(10); g.w(T.VARIANT, 5); g.w(T.STEP, 0); g.w(T.STATE, 9)
            for k in range(700):
                g.go(20)
                if g.u(T.ENGINE) == 3 and g.shot().any(): break
            take('a'); g.go(900); take('b')
    finally: g.end()
    return F


if __name__ == '__main__':
    a = sys.argv[1:]; card, play = a[0] if '/' in a[0] else '%s/saves/%s' % (T.W, a[0]), a[1] if '/' in a[1] else '%s/states/%s' % (T.W, a[1]); n = int(os.environ.get('JOBS', 6)); seed = int(os.environ.get('SEED', 1))
    third = T.W + '/third_party/pcsx_rearmed'; inc = [ROOT + '/core/inc', ROOT + '/core/ws', third + '/include', third + '/libpcsxcore', third + '/plugins/gpulib']
    with tempfile.TemporaryDirectory(dir=T.W) as t:                                                     # on the disk: the dumps are 3 MB each
        open(t + '/t.c', 'w').write(C.replace('SIDESC', os.environ.get('SIDES', ROOT + '/core/ws/sotn_sides.c')))
        subprocess.run(['gcc', '-g', '-O1', '-w', '-fsanitize=address,undefined', '-fno-sanitize=alignment', '-fno-sanitize-recover=undefined', '-fno-omit-frame-pointer', '-DHAVE_LIBRETRO', '-DNO_FRONTEND', '-DREARMED', '-DDRC_DISABLE', *('-I' + i for i in inc), t + '/t.c', '-o', t + '/t'], check=True)
        with cf.ProcessPoolExecutor(5) as x: F = sum(x.map(dumps, [(w, card, play, t) for w in ('title', 'text', 'menu', 'over', 'ending')]), [])
        P = [subprocess.Popen([t + '/t', a[2] if len(a) > 2 else '60', str(seed * 1000 + i), *F], env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0', 'UBSAN_OPTIONS': 'print_stacktrace=1'}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for i in range(n)]
        O = [p.communicate()[0].strip()[:3000] for p in P]; bad = [o for p, o in zip(P, O) if p.returncode]
    print('\n'.join(bad[:3] or O)); print('%d scenes, %d processes: %s' % (len(F), n, '%d WITH A FAULT' % len(bad) if bad else 'nothing wrong')); sys.exit(bool(bad))
