/* Symphony of the Night Dual (0.4): the 16:9 picture. See sotn_ws.c. */
#ifndef SOTN_WS_H
#define SOTN_WS_H
#include <stdint.h>

/* psxlink.c (exported by core/psxlink-version-script) */
void sotn_ws_config(int width, int popin);     /* width 0 = off, else 342 (16:9); popin: spawn and despawn at the wide edges */
int sotn_ws_tick(void);                         /* after each frame: the width shown now (0 = 4:3) */
void sotn_ws_reset(void);                       /* after a state load or reset */
void sotn_ws_frame(int framed);                 /* 0.6: 1 = rooms framed as on the DS (camera stops at the edge), 0 = the next rooms */
void sotn_ws_loaded(void);                      /* after a rewind step: the picture stays wide */
int sotn_ws_info(char *out, int n);             /* a line for the diagnostics report */
const uint16_t *sotn_gpu_vram(void);            /* 0.5, REWIND: VRAM (1024 x 512 halfwords) and the GPU status */
uint32_t sotn_gpu_status(void);
int sotn_gpu_dispx(void);
uint32_t sotn_gpu_ex(int i);
void sotn_ws_borders(int gilded);               /* 0.7: framed rooms' borders black (0) or the HUD's gilded frame (1) */
void gpulib_sotn_wide_keep(int phase, int swap); /* the wide frames over a rewind step's load */
int sotn_ws_playing(void);                      /* 0.5, REWIND: in play (g_GameState 2) */

/* 0.21, the lighting effects (app: GameFx.java): the frame on screen, what each of its pixels is and where the room's water
 * lies. SOTN_FX_* kinds; head[16]: see sotn_ws_fx. */
#define SOTN_FX_COLS 32
#define SOTN_FX_ROWS 16
void sotn_ws_fx_on(int on);
const uint8_t *sotn_ws_fx(int32_t head[16], const uint8_t **grid);

/* gpulib (core/ws/gpu_ws.c and the patched gpu.c, vout_pl.c) */
extern int sotn_ws_chain;                       /* the chain hooks below want each display list */
void sotn_ws_list(uint32_t addr);
void sotn_ws_packet(uint32_t addr, const uint32_t *words, int len);
int sotn_ws_display_width(void);                /* the wide frame's width while it is shown, else 0 */

/* 0.28: the backdrops the game ends at its own 256 columns (sotn_back.c): what to add beside them */
struct sotn_back {
  uint32_t at;                                  /* before the list's packet at this place in RAM */
  int16_t lo, hi;                               /* into the picture's columns lo to hi - 1 (the game's own are 0 to 255) */
  int16_t slot;                                 /* the ordering table's slot it belongs to: that says what it is to the light */
  const uint32_t *w;                            /* n words of drawing commands */
  int n;
};
int sotn_back_list(uint32_t ot, int margin, const struct sotn_back **out);

/* the patched gpulib (core/ws/patch_core.py) */
extern uint16_t *gpulib_sotn_wide_vram;
int gpulib_sotn_ws_set(int w);
void gpulib_sotn_ws_view(const int16_t *v);
int gpulib_sotn_ws_prims(const uint32_t *words, int n);
uint32_t gpulib_sotn_ws_status(void);
void gpulib_sotn_ws_sync(void);
const uint8_t *gpulib_sotn_wide_class(int f, int *id);
#endif
