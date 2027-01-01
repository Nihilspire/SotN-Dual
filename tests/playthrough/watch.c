/* watch.c - plays a recording of the playthrough (hero.py, route.py) on the test core and measures the picture in every frame.
 *
 * It is tests/drive.c with one command more:
 *   play REC OUT [LIST PICTURES]
 * REC: a step's recording ("SPLY": for each frame the pad and the bytes written before it). OUT gets one record a frame (struct watch, watch.py reads
 * it). LIST: frame numbers, one a line, rising: those pictures go into PICTURES, one after another (frame, width, height, RGB565), each followed by
 * the frame VRAM shows (its number with the top bit set).
 *
 * What the wide picture is measured against: the renderer draws everything a second time into the wide copy and leaves the PS1's VRAM as it is. So the
 * middle 256 columns of the picture have to be the frame in VRAM, but for what the port moves (the HUD) or adds (borders; since 0.40
 * up to two columns of wall at the ten doors of tower_doors, sotn_ws.c). The side strips have no such twin; for them it counts the rows with a jump in colour just where the strip begins, black and flat strips, and flicker.
 * 0.37: so are the pictures that the game has for 4:3 only (title, menus, Game Over), whose own columns are more, and those the port has put sides to. */
#include <stdint.h>
#include <jni.h>
static void watch_play(JNIEnv *e, jclass c, const char *rec, const char *out, const char *list, const char *pics);
#define DRIVE_MORE else if (!strcmp(cmd, "play")) { static char a3[4096], a4[4096]; a3[0] = a4[0] = 0; sscanf(line, "%*s %s %s %s %s", a1, a2, a3, a4); watch_play(e, c, a1, a2, a3, a4); }
#include "../drive.c"

struct watch {
   uint32_t frame, timer;
   uint16_t w, h;
   uint8_t state, gstep, engine, menu, stage, open, pause, disp;
   int16_t l, t, r, b, px, py, sx, sy, bx, bw, by, bh;      /* the room's squares, his place on the screen, the camera, its bounds */
   uint16_t mid[3][8];                                      /* the game's own columns against VRAM: dots that differ by two levels or more, in eight pieces (in play 32 wide): rows 0-39 (the HUD), 40-169, 170 on (popups) */
   uint16_t lum[4];                                         /* mean light x 64 (0 to 31 a channel): left strip, as many columns beside it, right strip, beside it */
   uint16_t black[4], flat[4];                              /* the same four: black dots; rows of a single colour */
   uint16_t seam[2], seam_in[2];                            /* rows with a jump at the strip's inner edge, left and right; the same 8 columns further in, to compare */
   uint16_t chg[3], aba[3];                                 /* left strip, middle, right strip: change from the picture before x 64; the part of it that the next picture takes back */
   uint16_t vol;                                            /* the frame's loudest sample */
};

#define WT_MOST (1024 * 240)
static uint16_t wt_pic[3][WT_MOST];
static int wt_dim[3];
static int wt_own(int w) { return g_ws_frame_wide ? g_ws_frame_wide : w >= 320 ? w : 256; }      /* the game's own columns in a picture w wide */
static int wt_d(unsigned a, unsigned b)                     /* two RGB565 dots: how far apart, 0 to 93 */
{
   return abs((int)(a >> 11) - (int)(b >> 11)) + abs((int)(a >> 6 & 31) - (int)(b >> 6 & 31)) + abs((int)(a & 31) - (int)(b & 31));
}
static int wt_l(unsigned a) { return (a >> 11) + (a >> 6 & 31) + (a & 31); }
static int wt_seams(const uint16_t *p, int w, int h, int x)
{
   int y, k, n = 0;
   for (y = 0; y < h; y++, p += w) {
      int d0 = wt_d(p[x], p[x - 1]), s = 0;
      if (d0 <= 6) continue;
      for (k = 1; k <= 6; k++) s += wt_d(p[x + k], p[x + k - 1]) + wt_d(p[x - k], p[x - k - 1]);
      n += d0 * 12 > 3 * s + 24;
   }
   return n;
}
static void wt_measure(struct watch *o, int now, int was, int was2)
{
   const uint16_t *p = wt_pic[now], *v = sotn_gpu_vram() + sotn_gpu_dispx() + sotn_gpu_dispy() * 1024;
   int w = o->w, h = o->h, own = wt_own(w), m = (w - own) / 2, row = h < 240 ? 20 : 0, deep = sotn_gpu_status() >> 21 & 1, x, y, i;
   if (w < 256 || w > 1024 || h > 240) return;
   for (y = 0; y < h; y++) {
      const uint16_t *a = p + y * w + m, *b = v + (y + row) * 1024;
      int band = y < 40 ? 0 : y < 170 ? 1 : 2;
      for (x = 0; x < own && !deep; x++) {                  /* deep: a film of 24 bits a dot lies otherwise in VRAM */
         unsigned q = b[x];
         int r = (a[x] >> 11) - (q & 31), g = (a[x] >> 6 & 31) - (q >> 5 & 31), l = (a[x] & 31) - (q >> 10 & 31);
         if (r > 1 || r < -1 || g > 1 || g < -1 || l > 1 || l < -1) o->mid[band][x * 8 / own]++;      /* one level is the dither's, whose pattern lies elsewhere in the wide copy */
      }
   }
   if (m >= 8) {
      const int at[4] = {0, m, m + own, own};
      for (i = 0; i < 4; i++) {
         int s = 0, n = 0, f = 0;
         for (y = 0; y < h; y++) {
            const uint16_t *a = p + y * w + at[i];
            int same = 1;
            for (x = 0; x < m; x++) { s += wt_l(a[x]); n += !(a[x] & 0xFFDF); same &= a[x] == a[0]; }
            f += same;
         }
         o->lum[i] = s * 64 / 3 / (m * h); o->black[i] = n; o->flat[i] = f;
      }
      o->seam[0] = wt_seams(p, w, h, m); o->seam_in[0] = wt_seams(p, w, h, m + 8);
      o->seam[1] = wt_seams(p, w, h, m + own); o->seam_in[1] = wt_seams(p, w, h, m + own - 8);
   }
   if (wt_dim[now] == wt_dim[was] && wt_dim[was] == wt_dim[was2]) {
      const uint16_t *q = wt_pic[was], *r = wt_pic[was2];
      const int from[3] = {0, m, m + own}, to[3] = {m, m + own, w};
      for (i = 0; i < 3; i++) {
         int64_t s = 0, t = 0;
         int n = (to[i] - from[i]) * h;
         if (n <= 0) continue;
         for (y = 0; y < h; y++)
            for (x = from[i]; x < to[i]; x++) {
               int k = y * w + x, d = wt_d(p[k], q[k]), g = wt_d(q[k], r[k]), z = wt_d(p[k], r[k]);
               s += d;
               z = (d < g ? d : g) - z;                     /* there and back again: the picture before was the odd one out */
               if (z > 0) t += z;
            }
         o->chg[i] = s * 64 / 3 / n > 65535 ? 65535 : s * 64 / 3 / n; o->aba[i] = t * 64 / 3 / n > 65535 ? 65535 : t * 64 / 3 / n;
      }
   }
}

static void watch_play(JNIEnv *e, jclass c, const char *rec, const char *out, const char *list, const char *pics)
{
   FILE *f = fopen(rec, "rb"), *o = fopen(out, "wb"), *l = list[0] ? fopen(list, "r") : NULL, *q = pics[0] ? fopen(pics, "wb") : NULL;
   uint8_t *ram = retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM), head[8];
   static short snd[16384];
   Arr aa = {16384, snd};
   uint32_t n = 0, i;
   long want = -1;
   int now = 0;
   if (!f || !o || fread(head, 1, 8, f) != 8 || memcmp(head, "SPLY", 4)) { puts("-1"); return; }
   memcpy(&n, head + 4, 4);
   if (l && fscanf(l, "%ld", &want) != 1) want = -1;
#define R32(a) (*(int32_t *)(ram + ((a) & 0x1FFFFF)))
#define R16(a) (*(int16_t *)(ram + ((a) & 0x1FFFFF)))
   for (i = 0; i < n; i++) {
      uint32_t btn, a;
      uint16_t k, m;
      struct watch s;
      int j, was = (now + 2) % 3, was2 = (now + 1) % 3;
      if (fread(&btn, 4, 1, f) != 1 || fread(&k, 2, 1, f) != 1) break;
      while (k--) {
         if (fread(&a, 4, 1, f) != 1 || fread(&m, 2, 1, f) != 1 || fread(ram + (a & 0x1FFFFF), 1, m, f) != m) break;
      }
      J(setButtons)(e, c, 0, (jint)btn);
      J(runFrame)(e, c);
      j = J(readAudio)(e, c, (jshortArray)&aa);
      memset(&s, 0, sizeof s);
      while (j-- > 0) if (abs(snd[j & 16383]) > s.vol) s.vol = abs(snd[j & 16383]);
      pthread_mutex_lock(&g_fb_lock);
      s.w = g_fb_w; s.h = g_fb_h;
      if (s.w * s.h <= WT_MOST) memcpy(wt_pic[now], g_fb, s.w * s.h * 2);
      if (q && want == (long)i) {
         uint16_t d[2] = {s.w, s.h};
         fwrite(&i, 4, 1, q); fwrite(d, 2, 2, q); fwrite(g_fb, 2, s.w * s.h, q);
         {
            uint32_t vi = i | 0x80000000u;
            const uint16_t *v = sotn_gpu_vram() + sotn_gpu_dispx() + (sotn_gpu_dispy() + (s.h < 240 ? 20 : 0)) * 1024;
            uint16_t line[1024];
            int x, y, vw = wt_own(s.w);
            d[0] = vw;
            fwrite(&vi, 4, 1, q); fwrite(d, 2, 2, q);
            for (y = 0; y < s.h; y++, v += 1024) {
               for (x = 0; x < vw; x++) line[x] = (v[x] & 31) << 11 | (v[x] >> 5 & 31) << 6 | (v[x] >> 10 & 31);
               fwrite(line, 2, vw, q);
            }
         }
         if (!l || fscanf(l, "%ld", &want) != 1) want = -1;
      }
      pthread_mutex_unlock(&g_fb_lock);
      wt_dim[now] = s.w << 16 | s.h;
      s.frame = i; s.timer = R32(0x8003C998);
      s.state = R32(0x8003C734); s.gstep = R32(0x80073060); s.engine = R32(0x8003C9A4); s.menu = R32(0x800978F8); s.stage = R32(0x800974A0); s.open = R32(0x800974A4); s.pause = R32(0x8003C8B8) > 0; s.disp = sotn_gpu_dispx() >= 256;
      s.l = R32(0x800730B0); s.t = R32(0x800730B4); s.r = R32(0x800730B8); s.b = R32(0x800730BC); s.bx = R32(0x800730C0); s.by = R32(0x800730C4); s.bw = R32(0x800730C8); s.bh = R32(0x800730CC);
      s.px = R16(0x800733DA); s.py = R16(0x800733DE); s.sx = R16(0x8007308E); s.sy = R16(0x80073092);
      wt_measure(&s, now, was, was2);
      fwrite(&s, sizeof s, 1, o);
      now = (now + 1) % 3;
   }
   fclose(f); fclose(o);
   if (l) fclose(l);
   if (q) fclose(q);
   printf("%u %d\n", i, (int)sizeof(struct watch));
}
