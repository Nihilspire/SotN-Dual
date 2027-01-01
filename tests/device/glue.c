/* tests/device: the app's native library, whole, with a player for the recordings of tests/playthrough in it (tests/app/glue.c is the same thing for the PC).
 * A recording begins with the next state the app loads, or with the disc (load, whence 1 or 0). With the core's interpreter (pcsx_rearmed_drc disabled) a device
 * then does what the PC did when the recording was made, to the byte; the recompiler's timing is its own, so with that one the game soon goes other ways.
 * File: "SPLY", frames (4 bytes); a frame: the pad (4), how many writes (2), each of them address (4), length (2), bytes */
#include <jni.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "libretro.h"
static void rig_run(void);
static bool rig_state(const void *d, size_t n);
static bool rig_disc(const struct retro_game_info *g);
#define retro_run rig_run
#define retro_unserialize rig_state
#define retro_load_game rig_disc
#include "psxlink.c"            /* the app's, as it is */
#undef retro_run
#undef retro_unserialize
#undef retro_load_game
#include "sum.h"

static struct { uint8_t *b; uint32_t *sum; size_t n, at; int size, whence; volatile int frame, on; } g_rec = { .whence = -1, .frame = -1 };
static struct { int64_t all, most; int n, h[64]; } g_took;                                          /* the core's time for a frame; h: how many took 0, 1, 2 ... half milliseconds */

static void rec_begin(int whence) { if (g_rec.b && g_rec.whence == whence) { g_rec.at = 8; g_rec.frame = 0; g_rec.on = 1; g_rec.whence = -1; } }
static bool rig_state(const void *d, size_t n) { bool ok = retro_unserialize(d, n); if (ok && !g_rw_hold) rec_begin(1); return ok; }
static bool rig_disc(const struct retro_game_info *g) { bool ok = retro_load_game(g); if (ok) rec_begin(0); return ok; }
static int64_t rec_now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1000000000ll + t.tv_nsec; }
static void rig_run(void) {
    int64_t t;
    if (g_rec.on) {
        if (g_rec.frame < g_rec.size && g_rec.at + 6 <= g_rec.n) {
            uint8_t *ram = retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM); uint32_t v, a; uint16_t k, m;
            memcpy(&v, g_rec.b + g_rec.at, 4); memcpy(&k, g_rec.b + g_rec.at + 4, 2); g_rec.at += 6;
            for (; k; k--) { memcpy(&a, g_rec.b + g_rec.at, 4); memcpy(&m, g_rec.b + g_rec.at + 4, 2); if ((a & 0x1FFFFF) + m <= 0x200000) memcpy(ram + (a & 0x1FFFFF), g_rec.b + g_rec.at + 6, m); g_rec.at += 6 + m; }
            g_btn[0] = v; memset(g_axis[0], 0, sizeof g_axis[0]);
        } else { g_rec.on = 0; g_btn[0] = 0; }
    }
    t = rec_now(); retro_run(); t = rec_now() - t;
    g_took.all += t; g_took.n++; if (t > g_took.most) g_took.most = t; g_took.h[t / 500000 > 63 ? 63 : t / 500000]++;
    if (g_rec.on) {
        pthread_mutex_lock(&g_fb_lock);
        if (g_rec.sum && g_rec.frame < g_rec.size) g_rec.sum[g_rec.frame] = pic_sum(g_fb, g_fb_w, g_fb_h, g_ws_frame_wide);
        pthread_mutex_unlock(&g_fb_lock);
        g_rec.frame++;
    }
}

#define P(n) JNICALL Java_com_jack_sotndual_Play_##n
static FILE *rec_open(JNIEnv *e, jstring path, const char *how) { const char *p = (*e)->GetStringUTFChars(e, path, NULL); FILE *f = fopen(p, how); (*e)->ReleaseStringUTFChars(e, path, p); return f; }
/* its frames, or -1 */
JNIEXPORT jint P(load)(JNIEnv *e, jclass c, jstring path, jint whence) {
    FILE *f = rec_open(e, path, "rb"); long n; (void)c;
    g_rec.on = 0; g_rec.frame = -1; g_rec.whence = -1; free(g_rec.b); free(g_rec.sum); g_rec.b = NULL; g_rec.sum = NULL;
    if (!f) return -1;
    fseek(f, 0, SEEK_END); n = ftell(f); rewind(f); g_rec.b = malloc(n); g_rec.n = fread(g_rec.b, 1, n, f); fclose(f);
    if (g_rec.n < 8 || memcmp(g_rec.b, "SPLY", 4)) return -1;
    memcpy(&g_rec.size, g_rec.b + 4, 4); g_rec.sum = calloc(g_rec.size, 4); g_rec.whence = whence; return g_rec.size;
}
/* how many of its frames the core has run; -1 before it began */
JNIEXPORT jint P(at)(JNIEnv *e, jclass c) { (void)e; (void)c; return g_rec.frame; }
/* how many bytes of the game's memory are unlike the file's; -1: no such file */
JNIEXPORT jint P(differs)(JNIEnv *e, jclass c, jstring path) {
    FILE *f = rec_open(e, path, "rb"); const uint8_t *ram = retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM); uint8_t *b; int i, n = 0; (void)c;
    if (!f) return -1;
    b = malloc(0x200000); if (fread(b, 1, 0x200000, f) != 0x200000) n = -1;
    fclose(f); for (i = 0; n >= 0 && i < 0x200000; i++) n += b[i] != ram[i];
    free(b); return n;
}
/* the sum of every frame's picture so far (sum.h), 4 bytes each */
JNIEXPORT jint P(sums)(JNIEnv *e, jclass c, jstring path) {
    FILE *f; int n = g_rec.frame; (void)c;
    if (!g_rec.sum || n < 1 || !(f = rec_open(e, path, "wb"))) return -1;
    if (n > g_rec.size) n = g_rec.size;
    n = (int)fwrite(g_rec.sum, 4, n, f); fclose(f); return n;
}
/* frames, all their time and the longest (ns), then the list of half milliseconds; it starts anew */
JNIEXPORT jlongArray P(took)(JNIEnv *e, jclass c) {
    jlong v[67]; jlongArray a = (*e)->NewLongArray(e, 67); int i; (void)c;
    v[0] = g_took.n; v[1] = g_took.all; v[2] = g_took.most; for (i = 0; i < 64; i++) v[3 + i] = g_took.h[i];
    memset(&g_took, 0, sizeof g_took); (*e)->SetLongArrayRegion(e, a, 0, 67, v); return a;
}
