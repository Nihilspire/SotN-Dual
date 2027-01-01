/*
 * SotN Dual's native frontend (libsotnlink.so): a small libretro host for the bundled pcsx_rearmed core
 * (libpcsx_rearmed.so: c881679 plus Dual's core/ws additions for widescreen, inert until this file turns them on).
 * Java drives the frame loop (Emu.vsync -> runFrame); this file owns:
 *   - the libretro callbacks: core options, log, video and audio hand-off buffers, input
 *   - helpers: memory card format, writing files safely, Java strings
 *   - JNI, in this order: start-up and options; loading a game and the pad type; 
 *     widescreen; the diagnostics report; running a frame, timing, picture and
 *     sound; input; RAM for Link and the core's messages; memory card and save states; reset and GameShark codes;
 *     analog mode and card status; the live memory card; unloading.
 * It's also compiled into tests/drive.c, which drives the same functions headless.
 * Anything extra it needs from the core is exported by core/psxlink-version-script (CdromId, padToggleAnalog, ...).
 */
#include <jni.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <pthread.h>
#include <time.h>
#include "libretro.h"

extern int __android_log_print(int prio, const char *tag, const char *fmt, ...);
extern int __android_log_vprint(int prio, const char *tag, const char *fmt, va_list ap);
#define LOGI(...) __android_log_print(4, "XenoLink", __VA_ARGS__)
#define LOGE(...) __android_log_print(6, "XenoLink", __VA_ARGS__)

/* ---------- what we use from inside the core (exported by core/psxlink-version-script) ---------- */
extern char CdromId[10];
extern char CdromLabel[33];
extern int padToggleAnalog(unsigned int index);
/* The core marks memory cards "new" at power-on, reset and every state load. The built-in BIOS then answers the
 * game's card check with "new card" until something is written, and Xenogears' save menu takes that as
 * "not formatted" (loading still works). The card in the slot never changes behind the game's back here,
 * so the flag is cleared after every frame. */
extern unsigned char McdFlag[2];
/* widescreen's 2D squash and the movie detector (core/ws, Dual's own additions to the core) */
#include "../../core/ws/dual_ws.h"
#include "../../core/ws/sotn_ws.h"    /* 0.4: SotN's 16:9 picture (core/ws/sotn_ws.c) */
/* RetroAchievements, softcore (ra.c, 0.49): a frame's check after each retro_run, progress beside save states */
#include "ra.h"
/* crash reports (0.15, Dual Playbook 15; crashlog.c, from Mega Man Legends Dual 0.19): W("what the emulator thread is doing")
 * and crashlog_frame() for the report. Only on Android: the desktop driver (tests/drive.c) compiles this file without them. */
#if defined(__ANDROID__) || defined(SOTN_CRASHLOG)
#include "crashlog.h"
#else
#define W(s) ((void)0)
static inline void crashlog_frame(void) {}
#endif
static int g_cheats_set = 0;
/* widescreen (see "Widescreen" below): the frame last handed to Java is a wide one: so many of its columns would be a 4:3 picture, if it had all
 * its rows (Native.aspect); 0: a 4:3 one */
static volatile int g_ws_frame_wide;
static volatile int g_sotn_w;               /* 0.4: the width SotN is drawn at now (0 = 4:3) */

/* ---------- paths / options ---------- */
static char g_sys_dir[512] = "", g_save_dir[512] = "", g_srm_path[600] = "";
#define MAX_VARS 64
static char g_var_key[MAX_VARS][64], g_var_val[MAX_VARS][64];
static int g_var_count = 0, g_var_dirty = 0;
static pthread_mutex_t g_var_lock = PTHREAD_MUTEX_INITIALIZER;

/* ---------- video ---------- */
#define FB_MAX (2048 * 1024)
static uint16_t g_fb[FB_MAX];          /* latest frame, RGB565, tightly packed */
static int g_fb_w = 0, g_fb_h = 0, g_fb_seq = 0;
/* 0.8 (the wide picture had black bars above and below): in play SotN draws only rows 20-226
 * of its 240 (its drawing area; the rest is black on a PS1 too), so a wide play frame is cut to those 207 rows and its
 * shape worked out from them: with the width the app picks from the screen (294 on a 16:9 screen), it fills it. */
#define SOTN_ROW0  20
#define SOTN_ROWS  207
static int g_fb_full_h = 0;
static pthread_mutex_t g_fb_lock = PTHREAD_MUTEX_INITIALIZER;
/* 0.21, the lighting effects (GameFx.java): the same frame as RGBA with each pixel's label in A (its kind and the light laid
 * over it, psx_gpu_wide.c), after a head of 16 int32
 * (0 seq, 1 w, 2 h, then sotn_ws_fx's) and the room's tiles round the camera (SOTN_FX_COLS x SOTN_FX_ROWS x 4 bytes) */
#define FX_HEAD (64 + SOTN_FX_COLS * SOTN_FX_ROWS * 4)
static volatile int g_fx_on;
static int g_fx_ok;                        /* g_fb is a frame of play the effects can light */
static uint8_t g_fx[FX_HEAD + 512 * 240 * 4];
static enum retro_pixel_format g_pixfmt = RETRO_PIXEL_FORMAT_0RGB1555;
static struct retro_system_av_info g_av;

/* ---------- audio ring (stereo int16 frames) ---------- */
#define AR_FRAMES 16384
static int16_t g_ar[AR_FRAMES * 2];
static volatile int g_ar_r = 0, g_ar_w = 0;
static pthread_mutex_t g_ar_lock = PTHREAD_MUTEX_INITIALIZER;

/* ---------- input ---------- */
static volatile uint32_t g_btn[2];          /* retro joypad bitmask per port */
static volatile int16_t g_axis[2][4];       /* lx, ly, rx, ry */
static volatile int g_stick_dpad = 0;       /* left stick also drives the d-pad */
static volatile int g_stick_dpad_thresh = 12000;

/* ---------- misc state ---------- */
static int g_loaded = 0, g_inited = 0;
static struct retro_disk_control_callback g_disk;   /* the core's disc drive (0.35: unload_game) */
static int g_disk_have = 0;
static const uint8_t *g_scratch;            /* the scratchpad (SET_MEMORY_MAPS), for RetroAchievements */
static char g_msg[256];
static volatile int g_msg_seq = 0;

/* ================= libretro callbacks =================
 * The core calls these: environment (settings and capabilities), log, video, audio and input. */
/* the core's last log lines, for the diagnostics report */
#define LOGRING 48
static char g_logring[LOGRING][160];
static int g_loghead = 0;
static pthread_mutex_t g_log_lock = PTHREAD_MUTEX_INITIALIZER;
static void log_cb(enum retro_log_level level, const char *fmt, ...)
{
   va_list ap; char line[160]; size_t n;
   va_start(ap, fmt);
   __android_log_vprint(level >= RETRO_LOG_ERROR ? 6 : level >= RETRO_LOG_WARN ? 5 : 4, "pcsx", fmt, ap);
   va_end(ap);
   va_start(ap, fmt); vsnprintf(line, sizeof(line), fmt, ap); va_end(ap);
   n = strlen(line); while (n && (line[n - 1] == '\n' || line[n - 1] == '\r')) line[--n] = 0;
   if (!n) return;
   pthread_mutex_lock(&g_log_lock);
   snprintf(g_logring[g_loghead % LOGRING], 160, "%s", line); g_loghead++;
   pthread_mutex_unlock(&g_log_lock);
}

/* a core option's value as Java set it (setVariable), or NULL for the core's default; call with g_var_lock held */
static const char *var_get(const char *key)
{
   int i;
   for (i = 0; i < g_var_count; i++)
      if (!strcmp(g_var_key[i], key)) return g_var_val[i];
   return NULL;
}

/* the environment callback: folders, pixel format, options, the disc-control interface, messages; the rest is
 * acknowledged and ignored */
static bool env_cb(unsigned cmd, void *data)
{
   switch (cmd & ~RETRO_ENVIRONMENT_EXPERIMENTAL) {
   case RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY: *(const char **)data = g_sys_dir; return true;
   case RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY:   *(const char **)data = g_save_dir; return true;
   case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT: {
      enum retro_pixel_format f = *(const enum retro_pixel_format *)data;
      if (f == RETRO_PIXEL_FORMAT_RGB565 || f == RETRO_PIXEL_FORMAT_XRGB8888 || f == RETRO_PIXEL_FORMAT_0RGB1555) { g_pixfmt = f; return true; }
      return false;
   }
   case RETRO_ENVIRONMENT_GET_VARIABLE: {
      struct retro_variable *v = data; const char *val;
      pthread_mutex_lock(&g_var_lock);
      val = var_get(v->key);
      v->value = val;
      pthread_mutex_unlock(&g_var_lock);
      return val != NULL;
   }
   case RETRO_ENVIRONMENT_GET_VARIABLE_UPDATE:
      *(bool *)data = g_var_dirty; g_var_dirty = 0; return true;
   case RETRO_ENVIRONMENT_GET_LOG_INTERFACE:
      ((struct retro_log_callback *)data)->log = log_cb; return true;
   case RETRO_ENVIRONMENT_GET_CAN_DUPE: *(bool *)data = true; return true;
   case RETRO_ENVIRONMENT_GET_INPUT_BITMASKS: return true;
   case RETRO_ENVIRONMENT_SET_DISK_CONTROL_INTERFACE: memcpy(&g_disk, data, sizeof(g_disk)); g_disk_have = 1; return true;
   case RETRO_ENVIRONMENT_SET_SYSTEM_AV_INFO: memcpy(&g_av, data, sizeof(g_av)); return true;
   case RETRO_ENVIRONMENT_SET_GEOMETRY: memcpy(&g_av.geometry, data, sizeof(g_av.geometry)); return true;
   case RETRO_ENVIRONMENT_GET_MESSAGE_INTERFACE_VERSION: *(unsigned *)data = 1; return true;
   case RETRO_ENVIRONMENT_SET_MESSAGE: {
      const struct retro_message *m = data;
      if (m && m->msg) { snprintf(g_msg, sizeof(g_msg), "%s", m->msg); g_msg_seq++; }
      return true;
   }
   case RETRO_ENVIRONMENT_SET_MESSAGE_EXT: {
      const struct retro_message_ext *m = data;
      if (m && m->msg && m->target != RETRO_MESSAGE_TARGET_LOG) { snprintf(g_msg, sizeof(g_msg), "%s", m->msg); g_msg_seq++; }
      return true;
   }
   case RETRO_ENVIRONMENT_GET_CORE_OPTIONS_VERSION: *(unsigned *)data = 0; return true;
   case RETRO_ENVIRONMENT_SET_MEMORY_MAPS & ~RETRO_ENVIRONMENT_EXPERIMENTAL: {
      /* RetroAchievements reads the scratchpad (1F800000, 1 KB) as well as main RAM: the core gives its address here
         (retro_load_game). Without the experimental bit, as the switch takes cmd (until 0.49 the list below had the
         name with the bit, which never matched). A case of its own: in that list, the cases above it fell into it with
         their own data (a crash at start, caught by the PC driver's first run, 4 Dec); tests/drive.c's ramap checks it */
      const struct retro_memory_map *mm = (const struct retro_memory_map *)data;
      unsigned i;
      g_scratch = NULL;
      if (mm) for (i = 0; i < mm->num_descriptors; i++)
         if (mm->descriptors[i].start == 0x1f800000 && mm->descriptors[i].ptr && mm->descriptors[i].len >= 0x400)
            g_scratch = (const uint8_t *)mm->descriptors[i].ptr + mm->descriptors[i].offset;
      return true;
   }
   case RETRO_ENVIRONMENT_SET_VARIABLES:
   case RETRO_ENVIRONMENT_SET_CORE_OPTIONS_DISPLAY:
   case RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS:
   case RETRO_ENVIRONMENT_SET_CONTROLLER_INFO:
   case RETRO_ENVIRONMENT_SET_PERFORMANCE_LEVEL:
   case RETRO_ENVIRONMENT_SET_SUPPORT_NO_GAME:
      return true;
   }
   return false;
}

/* a new frame: converted to RGB565 into g_fb for GameView (copyFrame) */
static void fx_take(unsigned w, unsigned h, int row)          /* under g_fb_lock, g_fb just filled; row: its first in the frame, -1 not play */
{
   int32_t *hd = (int32_t *)g_fx;
   const uint8_t *grid, *c;
   unsigned x, y;
   g_fx_ok = 0;
   if (row < 0 || w > 512 || h > 240 || !(c = sotn_ws_fx(hd, &grid))) return;
   hd[1] = w; hd[2] = h; hd[4] -= row; hd[6] += row;
   memcpy(g_fx + 64, grid, FX_HEAD - 64);
   for (y = 0; y < h; y++) {
      const uint16_t *s = g_fb + y * w;
      const uint8_t *k = c + (y + row) * 1024;
      uint32_t *d = (uint32_t *)(g_fx + FX_HEAD) + y * w;
      for (x = 0; x < w; x++) {
         uint32_t p = s[x], r = p >> 11, g = (p >> 5) & 63, b = p & 31;
         d[x] = (r << 3 | r >> 2) | (g << 2 | g >> 4) << 8 | (b << 3 | b >> 2) << 16 | (uint32_t)k[x] << 24;
      }
   }
   g_fx_ok = 1;
}
static void video_cb(const void *data, unsigned w, unsigned h, size_t pitch)
{
   unsigned x, y, full_h = h;
   int four = 0, sides = 0, dim[3];                      /* four: g_ws_frame_wide */
   if (!data || w == 0 || h == 0) return;                /* dupe: keep last frame */
   if ((size_t)w * h > FB_MAX) return;
   int fx_row = g_fx_on && g_sotn_w && (int)w == g_sotn_w && h == 240 ? 0 : -1;
   if (g_sotn_w > 256 && (int)w == g_sotn_w && h == 240) {      /* a wide play frame: only the rows the game draws */
      data = (const uint8_t *)data + SOTN_ROW0 * pitch;
      h = SOTN_ROWS;
      if (!fx_row) fx_row = SOTN_ROW0;
      four = 256;
      sotn_sides_wide();
   }
   pthread_mutex_lock(&g_fb_lock);
   if (!four && g_pixfmt == RETRO_PIXEL_FORMAT_RGB565) {      /* 0.37: a picture the game has for 4:3 only, with its sides (core/ws/sotn_sides.c) */
      sides = sotn_sides_frame((const uint16_t *)data, (int)(pitch / 2), w, h, g_fb, dim);
      if (sides < 0) { pthread_mutex_unlock(&g_fb_lock); return; }                             /* the one before stays a moment longer */
      if (sides) { w = dim[0]; h = dim[1]; four = dim[2]; }
   }
   if (sides) {
      /* it is in g_fb */
   } else if (g_pixfmt == RETRO_PIXEL_FORMAT_RGB565) {
      for (y = 0; y < h; y++)
         memcpy(g_fb + y * w, (const uint8_t *)data + y * pitch, w * 2);
   } else if (g_pixfmt == RETRO_PIXEL_FORMAT_XRGB8888) {
      for (y = 0; y < h; y++) {
         const uint32_t *s = (const uint32_t *)((const uint8_t *)data + y * pitch);
         uint16_t *d = g_fb + y * w;
         for (x = 0; x < w; x++) { uint32_t p = s[x]; d[x] = ((p >> 8) & 0xF800) | ((p >> 5) & 0x07E0) | ((p >> 3) & 0x1F); }
      }
   } else { /* 0RGB1555 */
      for (y = 0; y < h; y++) {
         const uint16_t *s = (const uint16_t *)((const uint8_t *)data + y * pitch);
         uint16_t *d = g_fb + y * w;
         for (x = 0; x < w; x++) { uint16_t p = s[x]; d[x] = ((p & 0x7FE0) << 1) | (p & 0x1F); }
      }
   }
   g_fb_w = w; g_fb_h = h; g_fb_full_h = full_h; g_fb_seq++;
   g_ws_frame_wide = four;
   fx_take(w, h, fx_row);
   pthread_mutex_unlock(&g_fb_lock);
}

/* sound into the ring buffer Emu reads with readAudio; when it's full, the oldest is dropped */
static size_t audio_batch_cb(const int16_t *data, size_t frames)
{
   size_t i;
   pthread_mutex_lock(&g_ar_lock);
   for (i = 0; i < frames; i++) {
      int nw = (g_ar_w + 1) % AR_FRAMES;
      if (nw == g_ar_r) g_ar_r = (g_ar_r + 1) % AR_FRAMES;    /* overrun: drop oldest */
      g_ar[g_ar_w * 2] = data[i * 2]; g_ar[g_ar_w * 2 + 1] = data[i * 2 + 1];
      g_ar_w = nw;
   }
   pthread_mutex_unlock(&g_ar_lock);
   return frames;
}
static void audio_cb(int16_t l, int16_t r) { int16_t s[2] = { l, r }; audio_batch_cb(s, 1); }

static void input_poll_cb(void) {}

/* input: buttons as Java set them, plus the d-pad from the left stick when "Stick also moves D-pad" is on */
static uint32_t port_mask(unsigned port)
{
   uint32_t m = g_btn[port];
   if (g_stick_dpad) {
      int t = g_stick_dpad_thresh;
      if (g_axis[port][0] < -t) m |= 1u << RETRO_DEVICE_ID_JOYPAD_LEFT;
      if (g_axis[port][0] >  t) m |= 1u << RETRO_DEVICE_ID_JOYPAD_RIGHT;
      if (g_axis[port][1] < -t) m |= 1u << RETRO_DEVICE_ID_JOYPAD_UP;
      if (g_axis[port][1] >  t) m |= 1u << RETRO_DEVICE_ID_JOYPAD_DOWN;
   }
   return m;
}

static int g_rw_stepping;                   /* 0.5: this frame was stepped back to (REWIND held): the game gets no buttons */

/* ---- 0.9: one-button spells (a SPELLS tab on the map screen and
 * controller bindings). The spell's motion is played into port 0, a few frames a step, exactly as a player could put it
 * in: the game's own checkers (sotn-decomp dra/704D0.c CheckSpecialMoveInputs, 71830.c CheckWingSmashInput, wolfForm.c)
 * see it, take the MP and learn the spell as ever. Steps are relative to the way Alucard faced when it began (the
 * checkers keep that too). Read from RAM here only: whether he can move, facing, form, step, MP, each spell's MP cost (the
 * game's g_SpellDefs). While a motion plays, the pad's d-pad and face buttons are the motion's. */
#define SP_U 1
#define SP_D 2
#define SP_F 4
#define SP_K 8            /* back */
#define SP_SQ 16          /* Square (a hand: the checkers take Square or Circle) */
#define SP_X 32           /* Cross (jump), held through Wing Smash */
#define A_FACING   0x800733ECu   /* PLAYER (g_Entities[0]) .facingLeft, u16 */
#define A_PSTEP    0x80073404u   /* PLAYER.step, u16: 0 stand, 1 walk, 2 crouch */
#define A_PSTATUS  0x80072F2Cu   /* g_Player.status: 1 bat, 2 mist, 4 wolf, 0x10000 dead */
#define A_MP       0x80097BB0u
#define A_PAUSED   0x800974A4u   /* 1 while the pause menu or the map is up (dra 5087C.c) */
#define A_GSTATE   0x8003C734u   /* g_GameState: 2 in play */
#define A_GENGINE  0x8003C9A4u   /* g_GameEngineStep: in play, 1 while he can move, 2 the START menu, 3 a door, 5 a flash or a message, 20 the map */
#define A_STEERED  0x80072EFCu   /* g_Player.demo_timer: not 0 while a scene moves him (a talk, a lift, a warp, the dream); the game doesn't ask the pad then */
#define A_SPELLDEF 0x800A8410u   /* g_SpellDefs (US), 0x1C each, mpUsage at +0x0C */
#define A_COMBOS   0x80138FC0u   /* g_ButtonCombo[16] (US): s16 buttonsCorrect, s16 timer (found by its count stepping up) */
/* each spell's checker in g_ButtonCombo (Wing Smash has its own counter, which lets go whenever Cross is up) */
static const int8_t sp_combo[8] = { 15, 14, 3, 4, 1, 6, -1, 9 };
struct sp_step { uint8_t keys, frames; };
/* 0 Dark Metamorphosis, 1 Summon Spirit, 2 Hellfire, 3 Tetra Spirit, 4 Wolf Charge, 5 Soul Steal, 6 Wing Smash,
 * 7 Sword Brothers (the game's SpellIds); each ends {0,0} */
static const struct sp_step sp_moves[8][12] = {
   { {SP_K,3}, {SP_K|SP_U,3}, {SP_U,3}, {SP_U|SP_F,3}, {SP_F,3}, {SP_F|SP_SQ,2}, {0,0} },
   { {SP_K,3}, {SP_F,3}, {SP_U,3}, {SP_D,3}, {SP_D|SP_SQ,2}, {SP_D,2}, {0,0} },
   { {SP_U,3}, {SP_D,3}, {SP_D|SP_F,3}, {SP_F,3}, {SP_F|SP_SQ,2}, {0,0} },
   { {SP_U,36}, {SP_U|SP_F,3}, {SP_F,3}, {SP_D|SP_F,3}, {SP_D,3}, {SP_D|SP_SQ,2}, {SP_D,2}, {0,0} },   /* ↑ held 32 frames */
   { {SP_D,4}, {SP_D|SP_F,4}, {SP_F,4}, {SP_F|SP_SQ,2}, {0,0} },        /* the wolf needs 4 frames a step (3 fail) */
   { {SP_K,3}, {SP_F,3}, {SP_D|SP_F,3}, {SP_D,3}, {SP_D|SP_K,3}, {SP_K,3}, {SP_F,3}, {SP_F|SP_SQ,2}, {0,0} },
   { {SP_X,2}, {SP_X|SP_U,3}, {SP_X|SP_U|SP_K,3}, {SP_X|SP_K,3}, {SP_X|SP_D|SP_K,3}, {SP_X|SP_D,3}, {SP_X|SP_D|SP_F,3},
     {SP_X|SP_F,3}, {SP_F,3}, {0,0} },                                                                /* Cross let go at the end */
   { {SP_D,3}, {SP_D|SP_F,3}, {SP_F,3}, {SP_U|SP_F,3}, {SP_U,68}, {SP_D,3}, {SP_D|SP_SQ,2}, {SP_D,2}, {0,0} },   /* ↑ held 64 */
};
static uint8_t *ram_ptr(uint32_t addr, uint32_t len);
static uint32_t g_sp_script[200];
static int g_sp_len, g_sp_pos;
static volatile int g_sp_req = -1;          /* a spell asked for (UI thread), started by the next frame */
static volatile int g_sp_last, g_sp_seq;    /* how the last ask went: 1 begun, -1 busy, -2 not now (not in play, a menu, a door, a scene), -3 wrong form or in the air, -4 MP */
#define SP_PAD_MASK ((1u << RETRO_DEVICE_ID_JOYPAD_UP) | (1u << RETRO_DEVICE_ID_JOYPAD_DOWN) | (1u << RETRO_DEVICE_ID_JOYPAD_LEFT) | \
   (1u << RETRO_DEVICE_ID_JOYPAD_RIGHT) | (1u << RETRO_DEVICE_ID_JOYPAD_Y) | (1u << RETRO_DEVICE_ID_JOYPAD_A) | \
   (1u << RETRO_DEVICE_ID_JOYPAD_B) | (1u << RETRO_DEVICE_ID_JOYPAD_X))
static void rw_free(void);
static void rw_clear(void);
static uint32_t pad_now(unsigned port)
{
   uint32_t m = port_mask(port);
   if (port == 0 && g_sp_pos < g_sp_len) m = (m & ~SP_PAD_MASK) | g_sp_script[g_sp_pos];   /* 0.9: a spell's motion */
   return m;
}
static int16_t input_state_cb(unsigned port, unsigned device, unsigned index, unsigned id)
{
   if (port > 1 || g_rw_stepping) return 0;
   switch (device & RETRO_DEVICE_MASK) {
   case RETRO_DEVICE_JOYPAD:
      if (id == RETRO_DEVICE_ID_JOYPAD_MASK) return (int16_t)pad_now(port);
      return (pad_now(port) >> id) & 1;
   case RETRO_DEVICE_ANALOG:
      if (index == RETRO_DEVICE_INDEX_ANALOG_BUTTON) {
         if (id == RETRO_DEVICE_ID_JOYPAD_L2 || id == RETRO_DEVICE_ID_JOYPAD_R2)
            return ((port_mask(port) >> id) & 1) ? 0x7fff : 0;
         return 0;
      }
      if (index > 1 || id > 1) return 0;
      if (port == 0 && index == 0 && g_sp_pos < g_sp_len) return 0;   /* the stick's d-pad stays out of a spell's motion */
      return g_axis[port][index * 2 + id];
   }
   return 0;
}

/* ================= helpers ================= */
#include "save_io.h"
static int g_card_status;

/* a Java string into a C buffer (cut to fit) */
static const char *jstr(JNIEnv *e, jstring s, char *out, size_t n)
{
   const char *c = (*e)->GetStringUTFChars(e, s, NULL);
   snprintf(out, n, "%s", c ? c : "");
   if (c) (*e)->ReleaseStringUTFChars(e, s, c);
   return out;
}

/* Loads a state. The map screen's page reads RAM from threads of its own (readRam), and with the built-in BIOS the core clears
 * all 2 MB of it before it puts a state's there: for that moment there was nothing but zeros. Under a held REWIND, which
 * loads one a frame, the map's numbers fell to 0 now and then and the map went away (0.40). So nobody reads meanwhile. */
static pthread_mutex_t g_ram_lock = PTHREAD_MUTEX_INITIALIZER;
static int state_in(const void *buf, size_t n)
{
   int ok;
   pthread_mutex_lock(&g_ram_lock);
   ok = retro_unserialize(buf, n);
   pthread_mutex_unlock(&g_ram_lock);
   return ok;
}

#define J(name) Java_com_jack_sotndual_Native_##name

/* ================= JNI (Native.java) ================= */

/* ---- start-up and core options ---- */
JNIEXPORT void JNICALL J(init)(JNIEnv *e, jclass c, jstring sys, jstring save)
{
   jstr(e, sys, g_sys_dir, sizeof(g_sys_dir));
   jstr(e, save, g_save_dir, sizeof(g_save_dir));
   if (g_inited) return;
   retro_set_environment(env_cb);
   retro_set_video_refresh(video_cb);
   retro_set_audio_sample(audio_cb);
   retro_set_audio_sample_batch(audio_batch_cb);
   retro_set_input_poll(input_poll_cb);
   retro_set_input_state(input_state_cb);
   W("starting the core (init)");
   retro_init();
   g_inited = 1;
   W("idle after the core started");
   LOGI("core initialised, sys=%s save=%s", g_sys_dir, g_save_dir);
}

JNIEXPORT void JNICALL J(setVariable)(JNIEnv *e, jclass c, jstring k, jstring v)
{
   char key[64], val[64]; int i;
   jstr(e, k, key, sizeof(key)); jstr(e, v, val, sizeof(val));
   pthread_mutex_lock(&g_var_lock);
   for (i = 0; i < g_var_count; i++) if (!strcmp(g_var_key[i], key)) break;
   if (i == g_var_count && g_var_count < MAX_VARS) g_var_count++;
   if (i < MAX_VARS) { strcpy(g_var_key[i], key); strcpy(g_var_val[i], val); g_var_dirty = 1; }
   pthread_mutex_unlock(&g_var_lock);
}

/* The core's own retro_unload_game does nothing: the disc's file stays open until the next game is loaded. On an SD card
 * that goes out that's a file still open there, and Android ends the app for it (0.35: cardsig.c, CardWatch.java). So the
 * disc is taken out of the drive first, the way a frontend does it: the place after the last disc. */
static void unload_game(void)
{
   if (g_disk_have && g_disk.set_image_index && g_disk.get_num_images) g_disk.set_image_index(g_disk.get_num_images());
   retro_unload_game();
}

/* Check the USA executable before accessing saves or running game-specific hooks. */
JNIEXPORT jboolean JNICALL J(loadGame)(JNIEnv *e, jclass c, jstring jpath, jstring jsrm, jint padType)
{
   char path[600]; struct retro_game_info gi; void *sram; size_t sz;
   jstr(e, jpath, path, sizeof(path));
   jstr(e, jsrm, g_srm_path, sizeof(g_srm_path));
   memset(&gi, 0, sizeof(gi)); gi.path = path;
   g_card_status = CARD_OK;
   W("loading the disc (retro_load_game)");
   if (!retro_load_game(&gi)) { unload_game(); LOGE("load failed: %s", path); W("idle: the disc didn't load"); return JNI_FALSE; }
   W("reading the memory card");
   retro_get_system_av_info(&g_av);
   /* padType: 0 = standard, 1 = analog (dual analog), 2 = DualShock */
   {
      unsigned dev = padType == 2 ? RETRO_DEVICE_SUBCLASS(RETRO_DEVICE_ANALOG, 1)
                   : padType == 1 ? RETRO_DEVICE_SUBCLASS(RETRO_DEVICE_ANALOG, 0)
                   : RETRO_DEVICE_SUBCLASS(RETRO_DEVICE_JOYPAD, 0);
      retro_set_controller_port_device(0, dev);
      retro_set_controller_port_device(1, RETRO_DEVICE_SUBCLASS(RETRO_DEVICE_JOYPAD, 0));
   }
   sram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
   sz = retro_get_memory_size(RETRO_MEMORY_SAVE_RAM);
   if (strncmp(CdromId, "SLUS00067", 9)) g_card_status = WRONG_DISC;
   else if (!sram || sz != MCD_BYTES || !g_srm_path[0]) g_card_status = CARD_IO_ERROR;
   else g_card_status = read_card(g_srm_path, sram);
   if (g_card_status != CARD_OK && g_card_status != CARD_NEW) {
      LOGE("refusing startup: id=%s status=%d", CdromId, g_card_status);
      unload_game();
      g_scratch = NULL;
      W("idle: disc or card rejected");
      return JNI_FALSE;
   }
   g_loaded = 1;
   sotn_ws_reset();
   rw_free();
   W("starting RetroAchievements for the disc");
   xg_ra_live(1);
   W("idle after loading the disc");
   LOGI("loaded %s id=%s fps=%f", path, CdromId, g_av.timing.fps);
   return JNI_TRUE;
}

JNIEXPORT void JNICALL J(setPadType)(JNIEnv *e, jclass c, jint padType)
{
   unsigned dev = padType == 2 ? RETRO_DEVICE_SUBCLASS(RETRO_DEVICE_ANALOG, 1)
                : padType == 1 ? RETRO_DEVICE_SUBCLASS(RETRO_DEVICE_ANALOG, 0)
                : RETRO_DEVICE_SUBCLASS(RETRO_DEVICE_JOYPAD, 0);
   if (g_loaded) retro_set_controller_port_device(0, dev);
}

/* 0.4: SotN's 16:9 picture. width 0 = off, 342 = 16:9 (the game's 256 columns and 43 more each side); popin: enemies
 * spawn and despawn at the wide edges instead of the 4:3 ones. Shown only in play (sotn_ws.c says when). */
JNIEXPORT void JNICALL J(setWide)(JNIEnv *e, jclass c, jint width, jboolean popin) { sotn_ws_config(width, popin); }
/* 0.21: the effects on or off; copyFx: the frame copyFrame gave last, as g_fx (its bytes, 0 when there is nothing to light) */
JNIEXPORT void JNICALL J(setFx)(JNIEnv *e, jclass c, jboolean on)
{
   sotn_ws_fx_on(on);
   g_fx_on = on;
   if (!on) { pthread_mutex_lock(&g_fb_lock); g_fx_ok = 0; pthread_mutex_unlock(&g_fb_lock); }
}
JNIEXPORT jint JNICALL J(copyFx)(JNIEnv *e, jclass c, jobject buf)
{
   uint8_t *dst = (*e)->GetDirectBufferAddress(e, buf);
   int n = 0;
   if (!dst) return 0;
   pthread_mutex_lock(&g_fb_lock);
   if (g_fx_ok) {
      const int32_t *hd = (const int32_t *)g_fx;
      n = FX_HEAD + hd[1] * hd[2] * 4;
      memcpy(dst, g_fx, n);
   }
   pthread_mutex_unlock(&g_fb_lock);
   return n;
}
JNIEXPORT jint JNICALL J(wideState)(JNIEnv *e, jclass c) { return g_sotn_w; }
/* 0.6: rooms framed as on the DS (the camera stops so the wide view ends at the room's edge; narrow rooms get borders), or open (the next rooms) */
JNIEXPORT void JNICALL J(setWideFramed)(JNIEnv *e, jclass c, jboolean framed) { sotn_ws_frame(framed); }
/* 0.7: framed rooms' borders: 0 black, 1 with the HUD's bronze line round them, 2 (0.37) out of the game's own graphics, once setBorderArt has given them */
JNIEXPORT void JNICALL J(setWideBorders)(JNIEnv *e, jclass c, jint kind) { sotn_ws_borders(kind); }
/* 0.37: a border's picture as the menu page made it from the disc: BORDER_W x 240 dots of 15 bits, the first column nearest to the room. which: 1 the
 * bronze line (beside films), 2 the game's graphics. null: none */
JNIEXPORT void JNICALL J(setBorderArt)(JNIEnv *e, jclass c, jint which, jbyteArray px)
{
   static uint16_t a[BORDER_W * 240];
   if (px && (*e)->GetArrayLength(e, px) != (jsize)sizeof(a)) return;
   if (px) (*e)->GetByteArrayRegion(e, px, 0, sizeof(a), (jbyte *)a);
   sotn_sides_art(which, px ? a : NULL);
}

/* ---- REWIND (0.5) ----
 * Secret of Mana Dual's somrewind.inc in C, on pcsx_rearmed's own save state (retro_serialize: RAM, VRAM, the SPU,
 * the CPU and the rest; not the memory card, which is its own file, so going back never undoes a save in the game).
 * Every g_rw_every frames a state is taken. Only the newest is kept whole; for each older one the history keeps what
 * turns the state after it back into it: the bytes that differ, XORed, as (bytes alike, bytes in the run, the run)
 * varints, a run ending at 3 alike. The oldest go once the history passes g_rw_budget. While REWIND is held, each
 * frame first steps one state back and loads it, then runs one frame with no buttons to draw it, and no state is taken
 * after that frame: so the picture goes back g_rw_every frames a frame, and play goes on from where it's let go.
 * A load, a reset, a new game and the setting going off clear the history.
 * Only the two 256x240 display buffers are disposable in play. VRAM rows 240-255 hold palette data:
 * swapping these with the buffers on rewind corrupts sprite and background colors. Keep their deltas. */
#define RW_CAP 16384                        /* deltas kept at most (9 minutes at a state every 2 frames) */
static int g_rw_on, g_rw_every = 2;
static volatile int g_rw_hold;
static size_t g_rw_budget = (size_t)64 << 20, g_rw_size, g_rw_bytes, g_rw_scap;
static uint8_t *g_rw_cur, *g_rw_new, *g_rw_scratch;
static struct { uint8_t *d; size_t n; int omitted; } g_rw_ring[RW_CAP];
static int g_rw_omitted;                    /* current state's display buffers were deliberately omitted */
static int g_rw_first, g_rw_n;              /* the oldest delta's index, how many */
static long g_rw_vram = -2;                 /* where the state holds VRAM (-1 not found, -2 not looked yet) */
#define RW_FB_ROWS 240
#define RW_FB_BYTES 1024
static void rw_find_vram(const uint8_t *s, size_t n)
{
   /* a 64-byte piece of VRAM that isn't one value throughout (textures, y 256 on), found in the state; then the whole
    * 1 MB must match but for what the frame being drawn has changed (the GPU keeps drawing after the state is taken) */
   const uint8_t *v = (const uint8_t *)sotn_gpu_vram();
   size_t o, p, k, same;
   g_rw_vram = -1;
   if (!v || n < (1u << 20)) return;
   for (p = 256 * 2048; p + 64 <= (1u << 20); p += 64) {
      for (k = 1; k < 64; k++) if (v[p + k] != v[p]) break;
      if (k < 64) break;
   }
   if (p + 64 > (1u << 20)) return;
   for (o = p; o + (1u << 20) - p <= n; o++) {     /* byte by byte: it isn't aligned (0x299745 in c8816799's state) */
      if (memcmp(s + o, v + p, 64)) continue;
      for (k = same = 0; k < (1u << 20); k += 256) same += !memcmp(s + o - p + k, v + k, 256);
      if (same > 3900) { g_rw_vram = (long)(o - p); return; }
   }
}
static int g_rw_have, g_rw_count, g_rw_last = -1, g_rw_us, g_rw_us_sum, g_rw_us_n, g_rw_us_mean;

static void rw_clear(void)
{
   while (g_rw_n) { free(g_rw_ring[g_rw_first].d); g_rw_ring[g_rw_first].d = NULL; g_rw_first = (g_rw_first + 1) % RW_CAP; g_rw_n--; }
   g_rw_first = 0; g_rw_bytes = 0; g_rw_have = 0; g_rw_count = 0; g_rw_stepping = 0; g_rw_last = -1;
}
static void rw_free(void)
{
   rw_clear();
   free(g_rw_cur); free(g_rw_new); free(g_rw_scratch);
   g_rw_cur = g_rw_new = g_rw_scratch = NULL; g_rw_size = g_rw_scap = 0; g_rw_vram = -2;
}
static size_t rw_put(uint8_t *o, size_t at, size_t v) { while (v >= 128) { o[at++] = (uint8_t)(v | 128); v >>= 7; } o[at++] = (uint8_t)v; return at; }
static size_t rw_get(const uint8_t **p) { size_t v = 0; int s = 0; uint8_t b; do { b = *(*p)++; v |= (size_t)(b & 127) << s; s += 7; } while (b & 128); return v; }

/* the delta from a to b (bytes that differ, XORed) into g_rw_scratch; its length, or (size_t)-1 if out of memory */
static size_t rw_encode(const uint8_t *a, const uint8_t *b, size_t n)
{
   size_t i = 0, o = 0;
   while (i < n) {
      size_t z = i, e, same = 0, k;
      while (z + 8 <= n) { uint64_t x, y; memcpy(&x, a + z, 8); memcpy(&y, b + z, 8); if (x != y) break; z += 8; }
      while (z < n && a[z] == b[z]) z++;
      if (z == n) break;
      for (e = z + 1; e < n; e++) {
         if (a[e] != b[e]) same = 0;
         /* A short gap and the next length normally cost two one-byte varints. */
         else if (++same == 3) { e -= 2; break; }
      }
      if (o + 20 + (e - z) > g_rw_scap) {
         size_t c = (o + 20 + (e - z)) * 2 + 65536;
         uint8_t *t = realloc(g_rw_scratch, c);
         if (!t) return (size_t)-1;
         g_rw_scratch = t; g_rw_scap = c;
      }
      o = rw_put(g_rw_scratch, o, z - i);
      o = rw_put(g_rw_scratch, o, e - z);
      for (k = z; k < e; k++) g_rw_scratch[o++] = a[k] ^ b[k];
      i = e;
   }
   return o;
}
static void rw_apply(uint8_t *s, const uint8_t *d, size_t n)
{
   const uint8_t *p = d, *end = d + n;
   size_t i = 0;
   while (p < end) {
      size_t l, k;
      i += rw_get(&p);
      l = rw_get(&p);
      for (k = 0; k < l; k++) s[i + k] ^= p[k];
      p += l; i += l;
   }
}

/* after each frame */
static void rw_take(void)
{
   struct timespec t0, t1;
   if (!g_rw_on || !g_loaded) return;
   if (g_rw_stepping) { g_rw_stepping = 0; g_rw_count = 0; return; }
   if (++g_rw_count < g_rw_every) return;
   g_rw_count = 0;
   clock_gettime(CLOCK_MONOTONIC, &t0);
   if (!g_rw_size) {
      size_t n = retro_serialize_size();
      if (!n) return;
      g_rw_cur = malloc(n); g_rw_new = malloc(n);
      if (!g_rw_cur || !g_rw_new) { free(g_rw_cur); free(g_rw_new); g_rw_cur = g_rw_new = NULL; return; }
      g_rw_size = n; g_rw_have = 0;
   }
   if (!retro_serialize(g_rw_new, g_rw_size)) return;
   if (g_rw_vram == -2) rw_find_vram(g_rw_new, g_rw_size);
   int omit = g_rw_vram >= 0 && sotn_ws_playing() && sotn_gpu_vram();
   if (omit) {
      int y;
      for (y = 0; y < RW_FB_ROWS; y++) memset(g_rw_new + g_rw_vram + y * 2048, 0, RW_FB_BYTES);
   }
   if (g_rw_have) {
      size_t n = rw_encode(g_rw_new, g_rw_cur, g_rw_size);
      uint8_t *d = n == (size_t)-1 ? NULL : malloc(n ? n : 1);
      if (!d) { rw_clear(); return; }
      if (n) memcpy(d, g_rw_scratch, n);
      if (g_rw_n == RW_CAP) { g_rw_bytes -= g_rw_ring[g_rw_first].n; free(g_rw_ring[g_rw_first].d); g_rw_first = (g_rw_first + 1) % RW_CAP; g_rw_n--; }
      { int at = (g_rw_first + g_rw_n) % RW_CAP; g_rw_ring[at].d = d; g_rw_ring[at].n = n; g_rw_ring[at].omitted = g_rw_omitted; g_rw_n++; }
      g_rw_bytes += n;
      while (g_rw_bytes > g_rw_budget && g_rw_n) { g_rw_bytes -= g_rw_ring[g_rw_first].n; free(g_rw_ring[g_rw_first].d); g_rw_ring[g_rw_first].d = NULL; g_rw_first = (g_rw_first + 1) % RW_CAP; g_rw_n--; }
   }
   { uint8_t *t = g_rw_cur; g_rw_cur = g_rw_new; g_rw_new = t; }
   g_rw_omitted = omit;
   g_rw_have = 1;
   clock_gettime(CLOCK_MONOTONIC, &t1);
   g_rw_us = (int)((t1.tv_sec - t0.tv_sec) * 1000000 + (t1.tv_nsec - t0.tv_nsec) / 1000);
   g_rw_us_sum += g_rw_us; if (++g_rw_us_n == 60) { g_rw_us_mean = g_rw_us_sum / 60; g_rw_us_sum = 0; g_rw_us_n = 0; }
}

/* One step back, before a frame while REWIND is held: 1 stepped back, 0 at the oldest (loaded again), -1 nothing kept */
static int rw_step(void)
{
   int r = 0;
   if (!g_rw_on || !g_loaded || !g_rw_have) return -1;
   if (g_rw_n) {
      int at = (g_rw_first + g_rw_n - 1) % RW_CAP;
      rw_apply(g_rw_cur, g_rw_ring[at].d, g_rw_ring[at].n);
      g_rw_omitted = g_rw_ring[at].omitted;
      g_rw_bytes -= g_rw_ring[at].n; free(g_rw_ring[at].d); g_rw_ring[at].d = NULL; g_rw_n--;
      r = 1;
   }
   if (g_rw_vram >= 0) {
      /* frames kept as zeros: filled from the screen now. The game shows, a frame after it was drawn, the frame it drew
       * last: so the frame the state will show next (the one its display start isn't on) gets the newest picture (the
       * one the screen's display start isn't on), and the other gets the other. Else, a step every 2 frames, the same
       * one would be redrawn each step and the screen would stand still on the picture from before REWIND. */
      const uint8_t *v = (const uint8_t *)sotn_gpu_vram();
      uint8_t *fb = g_rw_cur + g_rw_vram;
      uint32_t c5;
      int y, sd, ld = sotn_gpu_dispx(), swap = 0;
      memcpy(&c5, fb - 1024 + 5 * 4, 4);      /* the GPU header's ulControl[5] (GP1 05, the display start), just before VRAM */
      sd = c5 & 0x3ff;
      if (g_rw_omitted) {
         if (!v) { rw_clear(); return -1; }
         swap = (sd == 0 || sd == 256) && (ld == 0 || ld == 256) && sd != ld;
         for (y = 0; y < RW_FB_ROWS; y++) {
            memcpy(fb + y * 2048, v + y * 2048 + (swap ? 512 : 0), 512);
            memcpy(fb + y * 2048 + 512, v + y * 2048 + (swap ? 0 : 512), 512);
         }
      }
      if (g_sotn_w) gpulib_sotn_wide_keep(0, swap);
      if (!state_in(g_rw_cur, g_rw_size)) { rw_clear(); return -1; }
      if (g_sotn_w) gpulib_sotn_wide_keep(1, swap);
      if (g_rw_omitted) for (y = 0; y < RW_FB_ROWS; y++) memset(fb + y * 2048, 0, RW_FB_BYTES);
   } else if (!state_in(g_rw_cur, g_rw_size)) { rw_clear(); return -1; }
   sotn_ws_loaded();                        /* the wide picture stays; the pop-in edges are looked at again */
   g_rw_stepping = 1; g_rw_count = 0;
   return r;
}

/* on, a state every `every` frames (1-4), `mb` MB of history (4-512); off frees it all */
JNIEXPORT void JNICALL J(rewind)(JNIEnv *e, jclass c, jboolean on, jint every, jint mb)
{
   g_rw_every = every < 1 ? 1 : every > 4 ? 4 : every;
   g_rw_budget = (size_t)(mb < 4 ? 4 : mb > 512 ? 512 : mb) << 20;
   if (!!on != g_rw_on) { g_rw_on = !!on; rw_free(); }
   if (!on) g_rw_hold = 0;
}
JNIEXPORT void JNICALL J(rewindHold)(JNIEnv *e, jclass c, jboolean held) { g_rw_hold = held && g_rw_on; }
/* out[10]: states held (the newest whole counts), history KB, a state's bytes, the last take's us, the mean over 60,
 * the mean delta's bytes, the budget's MB, on, the last step (1 back, 0 at the oldest, -1 nothing kept), and where\n * the state holds VRAM (-1 not found, -2 not looked) plus 1 << 30 while in play */
JNIEXPORT void JNICALL J(rewindInfo)(JNIEnv *e, jclass c, jintArray out)
{
   jint o[10];
   o[0] = g_rw_n + (g_rw_have ? 1 : 0); o[1] = (jint)(g_rw_bytes >> 10); o[2] = (jint)g_rw_size; o[3] = g_rw_us; o[4] = g_rw_us_mean;
   o[5] = g_rw_n ? (jint)(g_rw_bytes / g_rw_n) : 0; o[6] = (jint)(g_rw_budget >> 20); o[7] = g_rw_on; o[8] = g_rw_last; o[9] = (jint)g_rw_vram + (sotn_ws_playing() ? 1 << 30 : 0);
   if (out) { jsize n = (*e)->GetArrayLength(e, out); (*e)->SetIntArrayRegion(e, out, 0, n < 10 ? n : 10, o); }
}

JNIEXPORT jstring JNICALL J(diagnostics)(JNIEnv *e, jclass c)
{
   static char out[12000];
   size_t o = 0; int i;
   uint8_t *card = g_loaded ? (uint8_t *)retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) : NULL;
#define P(...) do { if (o < sizeof(out)) o += snprintf(out + o, sizeof(out) - o, __VA_ARGS__); } while (0)
   P("loaded %d  game %s  cheats %d\n", g_loaded, g_loaded ? CdromId : "-", g_cheats_set);
   if (g_loaded && o < sizeof(out)) o += sotn_ws_info(out + o, (int)(sizeof(out) - o));
   if (card) {
      int used = 0, x = 0;
      for (i = 0; i < 127; i++) x ^= card[i];
      P("card: status %d size %u hdr %c%c chk %02x/%02x formatted %d |", g_card_status, (unsigned)retro_get_memory_size(RETRO_MEMORY_SAVE_RAM),
        card[0] >= 32 ? card[0] : '?', card[1] >= 32 ? card[1] : '?', card[127], x, card_formatted(card));
      for (i = 1; i < 16; i++) {
         const uint8_t *d = card + i * 128;
         if ((d[0] & 0xF0) == 0x50) { used++; P(" %d:%02x %.20s", i, d[0], (const char *)d + 10); }
         else if (d[0] != 0xA0) P(" %d:%02x", i, d[0]);
      }
      P(" | used %d\n", used);
   }
   P("core log:\n");
   pthread_mutex_lock(&g_log_lock);
   for (i = g_loghead > LOGRING ? g_loghead - LOGRING : 0; i < g_loghead; i++) P("  %s\n", g_logring[i % LOGRING]);
   pthread_mutex_unlock(&g_log_lock);
#undef P
   for (i = 0; out[i]; i++) if (out[i] != '\n' && ((unsigned char)out[i] < 0x20 || (unsigned char)out[i] > 0x7e)) out[i] = '?';   /* JNI wants plain text */
   return (*e)->NewStringUTF(e, out);
}

/* ---- running a frame, timing, picture and sound ---- */
static uint32_t sp_u32(uint32_t a) { uint8_t *p = ram_ptr(a, 4); return p ? (uint32_t)p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24 : 0; }
/* a spell asked for: checked against the game as it is now, then its motion laid out frame by frame */
static int sp_begin(int id)
{
   const struct sp_step *s;
   uint32_t st = sp_u32(A_PSTATUS), fwd, back, pstep = sp_u32(A_PSTEP) & 0xFFFF;
   int need, k, n = 0;
   if (id < 0 || id > 7) return -2;
   if (g_sp_pos < g_sp_len) return -1;
   if (sp_u32(A_GSTATE) != 2 || (sp_u32(A_PAUSED) & 0xFF) || (st & 0x10000)) return -2;
   /* 0.40: nor in the START menu, at a door or in a scene. Until then the spell's name came up there as if it had been cast, and in the menu the motion moved the cursor */
   if (sp_u32(A_GENGINE) != 1 || sp_u32(A_STEERED)) return -2;
   if (id == 6 ? !(st & 1) : id == 4 ? !(st & 4) : ((st & 7) || pstep > 2)) return -3;
   need = ram_ptr(A_SPELLDEF + id * 0x1C + 0x0C, 1) ? *ram_ptr(A_SPELLDEF + id * 0x1C + 0x0C, 1) : 0;
   if ((int32_t)sp_u32(A_MP) < need) return -4;
   if (sp_u32(A_FACING) & 1) { fwd = 1u << RETRO_DEVICE_ID_JOYPAD_LEFT; back = 1u << RETRO_DEVICE_ID_JOYPAD_RIGHT; }
   else { fwd = 1u << RETRO_DEVICE_ID_JOYPAD_RIGHT; back = 1u << RETRO_DEVICE_ID_JOYPAD_LEFT; }
   /* the spell's checker from its start: a step just walked may have begun it the other way round (a back tap) */
   if (sp_combo[id] >= 0) {
      uint8_t *cb = ram_ptr(A_COMBOS + sp_combo[id] * 4, 4);
      if (cb && !(cb[0] == 0xFF && cb[1] == 0)) memset(cb, 0, 4);   /* not while it's COMBO_COMPLETE (a summon running) */
   }
   g_sp_script[n++] = 0;                                       /* a frame with nothing, so the first step is a fresh tap */
   for (s = sp_moves[id]; s->frames; s++) {
      uint32_t m = (s->keys & SP_U ? 1u << RETRO_DEVICE_ID_JOYPAD_UP : 0) | (s->keys & SP_D ? 1u << RETRO_DEVICE_ID_JOYPAD_DOWN : 0)
         | (s->keys & SP_F ? fwd : 0) | (s->keys & SP_K ? back : 0)
         | (s->keys & SP_SQ ? 1u << RETRO_DEVICE_ID_JOYPAD_Y : 0) | (s->keys & SP_X ? 1u << RETRO_DEVICE_ID_JOYPAD_B : 0);
      for (k = 0; k < s->frames && n < (int)(sizeof g_sp_script / sizeof *g_sp_script) - 1; k++) g_sp_script[n++] = m;
   }
   g_sp_script[n++] = 0;
   g_sp_pos = 0; g_sp_len = n;
   return 1;
}
/* ---- 0.17: a relic picked up (RelicBox.java shows what it does) ----
 * g_Status.relics (30 bytes, bit 1 = found) watched a frame at a time in play. A newly found one counts only with its relic
 * orb collected beside it (an entity with the relic as its params, past step 5, where the orb gives the relic and shows
 * "Obtained ..."; sotn-decomp st/e_collect.h EntityRelicOrb), so a loaded save, the Librarian's shop and cheats say nothing.
 * The frame can end between the orb giving the relic and moving on, hence a few frames' grace. */
#define A_RELICS 0x80097964u
#define A_ENTITIES 0x800733D8u             /* g_Entities (US), 256 of 0xBC: step +0x2C, params +0x30, flags +0x34 */
static uint8_t g_rel_old[30];
static int g_rel_sync = 1, g_rel_wait = -1, g_rel_left;
static volatile int g_rel_out = -1;        /* for relicGot: an id, -2 take the box away, -1 nothing */
static void relic_resync(void) { g_rel_sync = 1; g_rel_wait = -1; g_rel_out = -2; }
static int relic_orb(int id)
{
   const uint8_t *p = ram_ptr(A_ENTITIES, 256 * 0xBC);
   int i;
   if (!p) return 0;
   for (i = 64, p += 64 * 0xBC; i < 256; i++, p += 0xBC)
      if (((p[0x30] | p[0x31] << 8) & 0x7FFF) == id && p[0x2C] >= 6 && p[0x2C] <= 9 && !p[0x2D] && (p[0x36] & 1) && (p[0x28] | p[0x29] | p[0x2A])) return 1;
   return 0;
}
static void relic_tick(void)
{
   const uint8_t *r = ram_ptr(A_RELICS, 30);
   int i;
   if (!r) return;
   if (g_rw_hold || sp_u32(A_GSTATE) != 2) { if (!g_rel_sync) relic_resync(); return; }
   if (g_rel_sync) { memcpy(g_rel_old, r, 30); g_rel_sync = 0; return; }
   for (i = 0; i < 30; i++) if ((r[i] & 1) && !(g_rel_old[i] & 1)) { g_rel_wait = i; g_rel_left = 4; }
   memcpy(g_rel_old, r, 30);
   if (g_rel_wait >= 0) {
      if (relic_orb(g_rel_wait)) { g_rel_out = g_rel_wait; g_rel_wait = -1; }
      else if (--g_rel_left <= 0) g_rel_wait = -1;
   }
}
/* a relic just picked up (0-29), once; -2 a box still up should go (a state loaded, REWIND, out of play); -1 nothing new */
JNIEXPORT jint JNICALL J(relicGot)(JNIEnv *e, jclass c) { int v = g_rel_out; g_rel_out = -1; return v; }

JNIEXPORT void JNICALL J(runFrame)(JNIEnv *e, jclass c)
{
   if (!g_loaded) return;
   if (g_sp_req >= 0) { int id = g_sp_req; g_sp_req = -1; g_sp_last = g_rw_hold ? -1 : sp_begin(id); g_sp_seq++; }
   if (g_rw_hold) { W("a REWIND step (loading the state a moment back)"); g_rw_last = rw_step(); }    /* REWIND held: a state back, then this frame draws it (0.5) */
   McdFlag[0] &= ~8; McdFlag[1] &= ~8;
   W("running a frame (the core and the 16:9 picture)"); retro_run(); crashlog_frame();
   W("running a frame: RetroAchievements (xg_ra_frame)"); xg_ra_frame();
   W("running a frame: the 16:9 picture's checks (sotn_ws_tick)"); g_sotn_w = sotn_ws_tick();
   if (g_sp_pos < g_sp_len && !g_rw_hold) {
      if (sp_u32(A_GENGINE) == 2) g_sp_pos = g_sp_len = 0;   /* 0.40: START in the middle of a motion: the rest of it isn't for the menu's cursor */
      else g_sp_pos++;
   }
   relic_tick();
   W("keeping a REWIND state (rw_take)");
   rw_take();
   W("between frames");
}
/* 0.9: cast a spell by its motion (0-7, the game's SpellIds); answered by spellState */
JNIEXPORT void JNICALL J(castSpell)(JNIEnv *e, jclass c, jint id) { g_sp_req = id; }
/* (sequence << 8) | (last answer & 0xFF), and bit 30 while a motion plays */
JNIEXPORT jint JNICALL J(spellState)(JNIEnv *e, jclass c)
{
   return (g_sp_pos < g_sp_len ? 1 << 30 : 0) | ((g_sp_seq & 0xFFFF) << 8) | (g_sp_last & 0xFF);
}

/* RetroAchievements' view of the game's memory (ra.c reads it only inside xg_ra_frame, on this thread) */
const uint8_t *xg_mem_ram(void) { return g_loaded ? (const uint8_t *)retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM) : NULL; }
const uint8_t *xg_mem_scratch(void) { return g_loaded ? g_scratch : NULL; }

JNIEXPORT jdouble JNICALL J(fps)(JNIEnv *e, jclass c) { return g_av.timing.fps > 1 ? g_av.timing.fps : 59.94; }
JNIEXPORT jdouble JNICALL J(sampleRate)(JNIEnv *e, jclass c) { return g_av.timing.sample_rate > 1 ? g_av.timing.sample_rate : 44100; }
/* the shape of the frame on screen: a wide one's from its own numbers, else the core's (see Widescreen above) */
JNIEXPORT jfloat JNICALL J(aspect)(JNIEnv *e, jclass c)
{
   if (g_ws_frame_wide)                    /* in play 256 columns and 240 rows are 4:3; it's cut to its drawn rows (0.8) */
      return (float)g_fb_w / g_ws_frame_wide * 4.0f / 3.0f * (float)g_fb_full_h / (float)(g_fb_h ? g_fb_h : 240);
   return g_av.geometry.aspect_ratio > 0 ? g_av.geometry.aspect_ratio : 4.0f / 3.0f;
}

/* Copies the newest frame into a direct ByteBuffer if it changed since lastSeq.
 * Returns packed (w << 16 | h), or 0 if nothing new. */
JNIEXPORT jint JNICALL J(copyFrame)(JNIEnv *e, jclass c, jobject buf, jint lastSeq, jintArray seqOut)
{
   uint16_t *dst = (*e)->GetDirectBufferAddress(e, buf);
   jlong cap = (*e)->GetDirectBufferCapacity(e, buf);
   jint r = 0, seq;
   if (!dst) return 0;
   pthread_mutex_lock(&g_fb_lock);
   seq = g_fb_seq;
   if (seq != lastSeq && g_fb_w && (jlong)g_fb_w * g_fb_h * 2 <= cap) {
      memcpy(dst, g_fb, (size_t)g_fb_w * g_fb_h * 2);
      r = (g_fb_w << 16) | g_fb_h;
   }
   pthread_mutex_unlock(&g_fb_lock);
   (*e)->SetIntArrayRegion(e, seqOut, 0, 1, &seq);
   return r;
}

JNIEXPORT jint JNICALL J(readAudio)(JNIEnv *e, jclass c, jshortArray out)
{
   jint max = (*e)->GetArrayLength(e, out) / 2, n = 0;
   jshort *o = (*e)->GetShortArrayElements(e, out, NULL);
   pthread_mutex_lock(&g_ar_lock);
   while (n < max && g_ar_r != g_ar_w) {
      o[n * 2] = g_ar[g_ar_r * 2]; o[n * 2 + 1] = g_ar[g_ar_r * 2 + 1];
      g_ar_r = (g_ar_r + 1) % AR_FRAMES; n++;
   }
   pthread_mutex_unlock(&g_ar_lock);
   (*e)->ReleaseShortArrayElements(e, out, o, 0);
   return n * 2;
}

JNIEXPORT jint JNICALL J(audioQueued)(JNIEnv *e, jclass c)
{
   int w = g_ar_w, r = g_ar_r;
   return (w - r + AR_FRAMES) % AR_FRAMES;
}

/* ---- input (ports 0 and 1) ---- */
JNIEXPORT void JNICALL J(setButtons)(JNIEnv *e, jclass c, jint port, jint mask) { if (port >= 0 && port < 2) g_btn[port] = (uint32_t)mask; }
JNIEXPORT void JNICALL J(setAxes)(JNIEnv *e, jclass c, jint port, jint lx, jint ly, jint rx, jint ry)
{
   if (port < 0 || port > 1) return;
   g_axis[port][0] = lx; g_axis[port][1] = ly; g_axis[port][2] = rx; g_axis[port][3] = ry;
}
JNIEXPORT void JNICALL J(setStickDpad)(JNIEnv *e, jclass c, jboolean on, jint thresh) { g_stick_dpad = on; g_stick_dpad_thresh = thresh; }

/* ---- RAM for Link, the disc's ID, the core's messages ----
 * Link reads and writes main RAM by its PS1 address (any of the three mirrors). */
static uint8_t *ram_ptr(uint32_t addr, uint32_t len)
{
   uint8_t *ram = retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
   uint32_t a;
   if (!ram || !g_loaded) return NULL;
   /* KUSEG / KSEG0 / KSEG1 mirrors of the 2MB main RAM */
   a = addr & 0x1FFFFFFF;
   if (a >= 0x00800000) return NULL;
   a &= 0x1FFFFF;
   if (a + len > 0x200000) return NULL;
   return ram + a;
}

JNIEXPORT jbyteArray JNICALL J(readRam)(JNIEnv *e, jclass c, jint addr, jint len)
{
   uint8_t *p; jbyteArray out;
   if (len <= 0 || len > 0x200000) return NULL;
   p = ram_ptr((uint32_t)addr, (uint32_t)len);
   if (!p) return NULL;
   out = (*e)->NewByteArray(e, len);
   if (!out) return NULL;
   pthread_mutex_lock(&g_ram_lock);        /* never in the middle of a state's loading (state_in, 0.40) */
   (*e)->SetByteArrayRegion(e, out, 0, len, (const jbyte *)p);
   pthread_mutex_unlock(&g_ram_lock);
   return out;
}

JNIEXPORT jboolean JNICALL J(writeRam)(JNIEnv *e, jclass c, jint addr, jbyteArray data)
{
   jint len = (*e)->GetArrayLength(e, data);
   uint8_t *p = ram_ptr((uint32_t)addr, (uint32_t)len);
   if (!p) return JNI_FALSE;
   pthread_mutex_lock(&g_ram_lock);
   (*e)->GetByteArrayRegion(e, data, 0, len, (jbyte *)p);
   pthread_mutex_unlock(&g_ram_lock);
   return JNI_TRUE;
}

JNIEXPORT jstring JNICALL J(gameId)(JNIEnv *e, jclass c) { return (*e)->NewStringUTF(e, CdromId); }
JNIEXPORT jstring JNICALL J(gameLabel)(JNIEnv *e, jclass c) { return (*e)->NewStringUTF(e, CdromLabel); }

/* the core's newest on-screen message, if it's newer than the one Java last saw (seq) */
JNIEXPORT jstring JNICALL J(pollMessage)(JNIEnv *e, jclass c, jintArray seqInOut)
{
   jint seq; (*e)->GetIntArrayRegion(e, seqInOut, 0, 1, &seq);
   if (seq == g_msg_seq) return NULL;
   seq = g_msg_seq; (*e)->SetIntArrayRegion(e, seqInOut, 0, 1, &seq);
   return (*e)->NewStringUTF(e, g_msg);
}

/* ---- memory card and save states ----
 * Save states are the core's own serialization; two saves at the same frame differ in one byte (a counter the core
 * bumps on every save). */
JNIEXPORT jboolean JNICALL J(saveMemcard)(JNIEnv *e, jclass c)
{
   void *sram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
   size_t sz = retro_get_memory_size(RETRO_MEMORY_SAVE_RAM);
   if (!g_loaded || !sram || sz != MCD_BYTES || !card_formatted(sram) || !g_srm_path[0]) return JNI_FALSE;
   return save_file(g_srm_path, sram, sz) ? JNI_TRUE : JNI_FALSE;
}

/* cheap change detector so Java only writes the card when it changed */
JNIEXPORT jlong JNICALL J(memcardHash)(JNIEnv *e, jclass c)
{
   const uint8_t *p = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
   size_t sz = retro_get_memory_size(RETRO_MEMORY_SAVE_RAM), i;
   uint64_t h = 1469598103934665603ULL;
   if (!g_loaded || !p) return 0;
   for (i = 0; i < sz; i++) { h ^= p[i]; h *= 1099511628211ULL; }
   return (jlong)h;
}

JNIEXPORT jboolean JNICALL J(saveState)(JNIEnv *e, jclass c, jstring jpath)
{
   char path[600]; size_t sz; void *buf; jboolean ok = JNI_FALSE;
   if (!g_loaded) return JNI_FALSE;
   jstr(e, jpath, path, sizeof(path));
   sz = retro_serialize_size();
   if (!sz || !(buf = malloc(sz))) return JNI_FALSE;
   W("saving a state");
   if (retro_serialize(buf, sz) && save_file(path, buf, sz)) ok = JNI_TRUE;
   free(buf);
   W("between frames");
   if (ok) xg_ra_state_saved(path);   /* RetroAchievements' progress beside it, "<state>.ra" */
   return ok;
}

/* The state as bytes, so a save can be written to disk off the emulator thread (the safety save while playing):
 * serializing takes a few ms, writing 4 MB to storage much longer. NULL if there is no game or no memory. */
JNIEXPORT jbyteArray JNICALL J(stateBytes)(JNIEnv *e, jclass c)
{
   size_t sz; void *buf; jbyteArray out = NULL;
   if (!g_loaded) return NULL;
   sz = retro_serialize_size();
   if (!sz || !(buf = malloc(sz))) return NULL;
   W("copying a state (safety save)");
   if (retro_serialize(buf, sz) && (out = (*e)->NewByteArray(e, (jsize)sz)) != NULL)
      (*e)->SetByteArrayRegion(e, out, 0, (jsize)sz, (const jbyte *)buf);
   free(buf);
   W("between frames");
   return out;
}

/* loads a state (and, if it was saved on the other disc, the core switches to it); the analog installer switches the
 * pad to analog again afterwards */
JNIEXPORT jboolean JNICALL J(loadState)(JNIEnv *e, jclass c, jstring jpath)
{
   char path[600]; size_t sz; void *buf; FILE *f; long fl; jboolean ok = JNI_FALSE;
   if (!g_loaded) return JNI_FALSE;
   jstr(e, jpath, path, sizeof(path));
   f = fopen(path, "rb");
   if (!f) return JNI_FALSE;
   fseek(f, 0, SEEK_END); fl = ftell(f); fseek(f, 0, SEEK_SET);
   sz = retro_serialize_size();
   if (fl > 0 && (size_t)fl <= sz + 4096 && (buf = calloc(1, sz > (size_t)fl ? sz : (size_t)fl))) {
      W("loading a state");
      if (fread(buf, 1, fl, f) == (size_t)fl && state_in(buf, fl)) { ok = JNI_TRUE; sotn_ws_reset(); rw_clear(); g_sp_len = g_sp_pos = 0; relic_resync(); }
      free(buf);
   }
   fclose(f);
   if (ok) { W("loading a state: RetroAchievements' progress"); xg_ra_state_loaded(path); }   /* its RetroAchievements progress, or every count starts again */
   W("between frames");
   return ok;
}

/* ---- reset and GameShark codes (mods) ---- */
JNIEXPORT void JNICALL J(reset)(JNIEnv *e, jclass c) { if (g_loaded) { W("resetting the game"); retro_reset(); sotn_ws_reset(); rw_clear(); xg_ra_reset(); g_sp_len = g_sp_pos = 0; relic_resync(); } }

JNIEXPORT void JNICALL J(setCheat)(JNIEnv *e, jclass c, jint index, jboolean enabled, jstring code)
{
   char buf[2048];
   if (!g_loaded) return;
   jstr(e, code, buf, sizeof(buf));
   retro_cheat_set((unsigned)index, enabled, buf);
   if (index + 1 > g_cheats_set) g_cheats_set = index + 1;
}
JNIEXPORT void JNICALL J(clearCheats)(JNIEnv *e, jclass c) { if (g_loaded) retro_cheat_reset(); g_cheats_set = 0; }

/* ---- analog mode, card status, the live memory card ---- */
/* Puts port 1 in DualShock analog mode (on) or digital mode. Xenogears never switches the pad itself.
 * (The app lets the analog installer do this; tests/drive.c calls it directly.) */
JNIEXPORT void JNICALL J(setAnalogMode)(JNIEnv *e, jclass c, jboolean on)
{
   int r;
   if (!g_loaded) return;
   r = padToggleAnalog(0);
   if ((r != 0) != (on != 0)) padToggleAnalog(0);
}

JNIEXPORT jint JNICALL J(cardStatus)(JNIEnv *e, jclass c) { return g_card_status; }

/* the live memory card (card 1) while a game is loaded */
JNIEXPORT jbyteArray JNICALL J(readMemcard)(JNIEnv *e, jclass c)
{
   void *sram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
   jbyteArray out;
   if (!g_loaded || !sram || retro_get_memory_size(RETRO_MEMORY_SAVE_RAM) != MCD_BYTES) return NULL;
   out = (*e)->NewByteArray(e, MCD_BYTES);
   (*e)->SetByteArrayRegion(e, out, 0, MCD_BYTES, (const jbyte *)sram);
   return out;
}

JNIEXPORT jboolean JNICALL J(writeMemcard)(JNIEnv *e, jclass c, jbyteArray data)
{
   void *sram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
   if (!g_loaded || !sram || retro_get_memory_size(RETRO_MEMORY_SAVE_RAM) != MCD_BYTES ||
       !data || (*e)->GetArrayLength(e, data) != MCD_BYTES) return JNI_FALSE;
   jbyte *card = (*e)->GetByteArrayElements(e, data, NULL);
   if (!card) return JNI_FALSE;
   int ok = replace_card(g_srm_path, sram, (const uint8_t *)card);
   (*e)->ReleaseByteArrayElements(e, data, card, JNI_ABORT);
   return ok ? JNI_TRUE : JNI_FALSE;
}

/* ---- unloading: save the card, then unload the disc ---- */
JNIEXPORT void JNICALL J(unload)(JNIEnv *e, jclass c)
{
   if (!g_loaded) return;
   J(saveMemcard)(e, c);
   xg_ra_live(0);
   W("unloading the disc");
   unload_game();
   g_loaded = 0;
   W("idle, no disc");
   rw_free();
   g_scratch = NULL;
   dual_ws_set(NULL);
   g_ws_frame_wide = 0; g_sotn_w = 0;
}
