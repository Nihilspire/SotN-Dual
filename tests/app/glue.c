/* tests/app: what the app's native library asks of Android, on the PC. Its log goes to stderr with RIG_LOG set. crashlog.c stays out: its signal handlers
 * would take the PC's Java down (it has its own use for SIGSEGV); tests/crash covers it. RIG_PKG (build.sh) is the app's package with underscores. */
#include <jni.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include "libretro.h"
/* every frame and every state the app asks of the core goes by here (the recording at the end of this file) */
static void rig_run(void);
static bool rig_state(const void *d, size_t n);
static bool rig_disc(const struct retro_game_info *g);
#define retro_run rig_run
#define retro_unserialize rig_state
#define retro_load_game rig_disc
#include "psxlink.c"            /* the app's, whole: what it keeps for the core is read below (build.sh leaves it off its own list) */
#undef retro_run
#undef retro_unserialize
#undef retro_load_game

int __android_log_vprint(int prio, const char *tag, const char *fmt, va_list ap) {
    if (!getenv("RIG_LOG") && prio < 6) return 0;
    char b[2048];
    vsnprintf(b, sizeof b, fmt, ap);
    fprintf(stderr, "[%s] %s\n", tag, b);
    return 0;
}
int __android_log_print(int prio, const char *tag, const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    __android_log_vprint(prio, tag, fmt, ap);
    va_end(ap);
    return 0;
}
/* what the game's first pad is told now: its buttons, then the two sticks */
JNIEXPORT jintArray JNICALL Java_fake_Server_pad(JNIEnv *e, jclass c) {
    jint v[5] = { (jint)g_btn[0], g_axis[0][0], g_axis[0][1], g_axis[0][2], g_axis[0][3] };
    jintArray a = (*e)->NewIntArray(e, 5);
    (void)c;
    (*e)->SetIntArrayRegion(e, a, 0, 5, v);
    return a;
}
/* A recording (tests/playthrough): for each frame the pad and what is written into RAM before it. It begins with the next state the app loads, or with the disc
 * (load, whence 1 or 0); the core then does what it did when the recording was made, to the byte, while the app around it does what it does on a device.
 * File: "SPLY", frames (4 bytes); a frame: the pad (4), how many writes (2), each of them address (4), length (2), bytes */
static struct { uint8_t *b; size_t n, at; int size, whence; volatile int frame, on; } g_rec = { .whence = -1, .frame = -1 };
static void rec_begin(int whence) { if (g_rec.b && g_rec.whence == whence) { g_rec.at = 8; g_rec.frame = 0; g_rec.on = 1; g_rec.whence = -1; } }
static bool rig_state(const void *d, size_t n) { bool ok = retro_unserialize(d, n); if (ok && !g_rw_hold) rec_begin(1); return ok; }
static bool rig_disc(const struct retro_game_info *g) { bool ok = retro_load_game(g); if (ok) rec_begin(0); return ok; }
static void rig_run(void) {
    if (g_rec.on) {
        if (g_rec.frame < g_rec.size && g_rec.at + 6 <= g_rec.n) {
            uint8_t *ram = retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM); uint32_t v, a; uint16_t k, m;
            memcpy(&v, g_rec.b + g_rec.at, 4); memcpy(&k, g_rec.b + g_rec.at + 4, 2); g_rec.at += 6;
            for (; k; k--) { memcpy(&a, g_rec.b + g_rec.at, 4); memcpy(&m, g_rec.b + g_rec.at + 4, 2); if ((a & 0x1FFFFF) + m <= 0x200000) memcpy(ram + (a & 0x1FFFFF), g_rec.b + g_rec.at + 6, m); g_rec.at += 6 + m; }
            g_btn[0] = v; memset(g_axis[0], 0, sizeof g_axis[0]);
        } else { g_rec.on = 0; g_btn[0] = 0; }
    }
    retro_run();
    if (g_rec.on) g_rec.frame++;
}
JNIEXPORT jint JNICALL Java_fake_Film_load(JNIEnv *e, jclass c, jstring path, jint whence) {
    const char *p = (*e)->GetStringUTFChars(e, path, NULL); FILE *f = fopen(p, "rb"); long n; (void)c;
    (*e)->ReleaseStringUTFChars(e, path, p); g_rec.on = 0; g_rec.frame = -1; g_rec.whence = -1; free(g_rec.b); g_rec.b = NULL;
    if (!f) return -1;
    fseek(f, 0, SEEK_END); n = ftell(f); rewind(f); g_rec.b = malloc(n); g_rec.n = fread(g_rec.b, 1, n, f); fclose(f);
    memcpy(&g_rec.size, g_rec.b + 4, 4); g_rec.whence = whence; return g_rec.size;
}
/* how many of its frames the core has run; -1 before the first */
JNIEXPORT jint JNICALL Java_fake_Film_at(JNIEnv *e, jclass c) { (void)e; (void)c; return g_rec.frame; }
/* the core's own picture made small, w x h fields of brightness (0-255), for comparing with what the app made of it; its size in dots (width << 16 | height) */
JNIEXPORT jint JNICALL Java_fake_Film_small(JNIEnv *e, jclass c, jint w, jint h, jobject to) {
    uint8_t *o = (*e)->GetDirectBufferAddress(e, to); static uint32_t s[4096], n[4096]; int x, y, i, W, H; (void)c;
    memset(s, 0, sizeof s); memset(n, 0, sizeof n);
    pthread_mutex_lock(&g_fb_lock); W = g_fb_w; H = g_fb_h;
    for (y = 0; y < H; y++) for (x = 0; x < W; x++) { uint32_t p = g_fb[y * W + x]; i = y * h / H * w + x * w / W; s[i] += (p >> 11) * 8 * 77 + (p >> 5 & 63) * 4 * 150 + (p & 31) * 8 * 29; n[i]++; }
    pthread_mutex_unlock(&g_fb_lock);
    for (i = 0; i < w * h; i++) o[i] = n[i] ? s[i] / n[i] >> 8 : 0;
    return W << 16 | H;
}
#define RIG_JOIN2(a, b, c) a##b##c
#define RIG_JOIN(a, b, c) RIG_JOIN2(a, b, c)
JNIEXPORT void JNICALL RIG_JOIN(Java_, RIG_PKG, _Native_crashInstall)(JNIEnv *e, jclass c, jstring path) { (void)e; (void)c; (void)path; }
