/* tests/ra/jvm (0.49): the core's side of RetroAchievements, standing in, for a PC build of app/jni/rajni.c + ra.c +
 * rcheevos that the PC's JVM loads as libsotnlink.so. The app's Ra.java and Native.java run over it unchanged.
 * Ported from Fire Emblem Dual 0.43's tests/ra/jvm/testlib.c, with Parasite Eve Dual 0.30's PlayStation memory:
 *  - what ra.c takes from psxlink.c: xg_mem_ram (main RAM, 2 MB) and xg_mem_scratch (the 1 KB scratchpad), NULL while
 *    there is none (psxlink.c: no game loaded). The test pokes them at RA's PlayStation addresses (0x000000-0x1FFFFF
 *    main RAM, 0x200000-0x2003FF the scratchpad) and can take both away (mem);
 *  - RaJniTest's helpers: the server's address, rc_client's clock in frames, live, the requests waiting, frames run
 *    (xg_ra_frame once after each, as psxlink.c's runFrame does after retro_run), pokes, and the hooks psxlink.c calls:
 *    xg_ra_state_saved / _loaded after its saveState / loadState, xg_ra_reset after retro_reset. */
#include <jni.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

#include "ra.h"

static uint8_t ram[0x200000], scratch[0x400];
static int have_mem = 1;

const uint8_t *xg_mem_ram(void) { return have_mem ? ram : NULL; }
const uint8_t *xg_mem_scratch(void) { return have_mem ? scratch : NULL; }

#define T(name) Java_com_jack_sotndual_RaJniTest_##name

JNIEXPORT void JNICALL T(host)(JNIEnv *env, jclass c, jstring url)
{
    (void)c;
    const char *u = (*env)->GetStringUTFChars(env, url, NULL);
    xg_ra_set_host(u);
    (*env)->ReleaseStringUTFChars(env, url, u);
}

JNIEXPORT void JNICALL T(clock)(JNIEnv *env, jclass c, jboolean frames) { (void)env; (void)c; xg_ra_frame_clock(frames ? 1 : 0); }
JNIEXPORT void JNICALL T(live)(JNIEnv *env, jclass c, jboolean on) { (void)env; (void)c; xg_ra_live(on ? 1 : 0); }
JNIEXPORT jint JNICALL T(pending)(JNIEnv *env, jclass c) { (void)env; (void)c; return xg_ra_pending(); }
/* the game's memory there (a game loaded) or not (xg_mem_ram / xg_mem_scratch NULL) */
JNIEXPORT void JNICALL T(mem)(JNIEnv *env, jclass c, jboolean on) { (void)env; (void)c; have_mem = on ? 1 : 0; }

/* n frames, as the emulation thread runs them */
JNIEXPORT void JNICALL T(frames)(JNIEnv *env, jclass c, jint n)
{
    (void)env; (void)c;
    for (int i = 0; i < n; i++) xg_ra_frame();
}

/* One byte at RA's PlayStation address, where ra.c reads it: 0x000000-0x1FFFFF main RAM, 0x200000-0x2003FF the
 * scratchpad (PS1 0x1F800000). */
static void poke1(unsigned a, uint8_t v)
{
    if (a < 0x200000) ram[a] = v;
    else if (a - 0x200000 < sizeof scratch) scratch[a - 0x200000] = v;
}

JNIEXPORT void JNICALL T(poke)(JNIEnv *env, jclass c, jint addr, jbyteArray b)
{
    (void)c;
    jsize n = (*env)->GetArrayLength(env, b);
    jbyte v[64];
    if (addr < 0 || n > 64) return;
    (*env)->GetByteArrayRegion(env, b, 0, n, v);
    for (jsize i = 0; i < n; i++) poke1((unsigned)addr + (unsigned)i, (uint8_t)v[i]);
}

/* psxlink.c's state hooks, after a state is written / loaded at path: "<path>.ra" beside it */
JNIEXPORT void JNICALL T(stateSaved)(JNIEnv *env, jclass c, jstring path)
{
    (void)c;
    const char *p = (*env)->GetStringUTFChars(env, path, NULL);
    xg_ra_state_saved(p);
    (*env)->ReleaseStringUTFChars(env, path, p);
}

JNIEXPORT void JNICALL T(stateLoaded)(JNIEnv *env, jclass c, jstring path)
{
    (void)c;
    const char *p = (*env)->GetStringUTFChars(env, path, NULL);
    xg_ra_state_loaded(p);
    (*env)->ReleaseStringUTFChars(env, path, p);
}

/* psxlink.c's reset: retro_reset, then this */
JNIEXPORT void JNICALL T(reset)(JNIEnv *env, jclass c) { (void)env; (void)c; xg_ra_reset(); }
