/* sums.c - the PC's side of the picture sums (sum.h): the test core (tests/drive.c) with one command more, "sums REC OUT": it plays a recording of tests/playthrough and writes
 * one number for each frame's picture, 4 bytes each. A device's list of the same step (duo.py: play/device/STEP/sum) has to be the same number for number. */
#include <stdint.h>
#include <jni.h>
#include "sum.h"
static void sums_play(JNIEnv *e, jclass c, const char *rec, const char *out);
#define DRIVE_MORE else if (!strcmp(cmd, "sums")) { sscanf(line, "%*s %s %s", a1, a2); sums_play(e, c, a1, a2); }
#include "../drive.c"

static void sums_play(JNIEnv *e, jclass c, const char *rec, const char *out)
{
   FILE *f = fopen(rec, "rb"), *o = fopen(out, "wb");
   uint8_t *ram = retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM), head[8];
   static short snd[16384];
   Arr aa = {16384, snd};
   uint32_t n = 0, i, btn, a, s;
   uint16_t k, m;
   if (!f || !o || fread(head, 1, 8, f) != 8 || memcmp(head, "SPLY", 4)) { puts("-1"); return; }
   memcpy(&n, head + 4, 4);
   for (i = 0; i < n; i++) {
      if (fread(&btn, 4, 1, f) != 1 || fread(&k, 2, 1, f) != 1) break;
      while (k--) if (fread(&a, 4, 1, f) != 1 || fread(&m, 2, 1, f) != 1 || fread(ram + (a & 0x1FFFFF), 1, m, f) != m) break;
      J(setButtons)(e, c, 0, (jint)btn); J(runFrame)(e, c); J(readAudio)(e, c, (jshortArray)&aa);
      s = pic_sum(g_fb, g_fb_w, g_fb_h, g_ws_frame_wide); fwrite(&s, 4, 1, o);
   }
   fclose(f); fclose(o); printf("%u\n", i);
}
