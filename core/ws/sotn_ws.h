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
int sotn_gpu_dispy(void);
uint32_t sotn_gpu_ex(int i);
void sotn_ws_borders(int kind);                 /* 0.7: framed rooms' borders: 0 black, 1 the HUD's bronze line round them, 2 (0.37) out of the game's graphics */
void gpulib_sotn_wide_keep(int phase, int swap); /* the wide frames over a rewind step's load */
int sotn_ws_playing(void);                      /* 0.5, REWIND: in play (g_GameState 2) */

/* 0.21, the lighting effects (app: GameFx.java): the frame on screen, what each of its pixels is and where the room's water
 * lies. SOTN_FX_* kinds; head[16]: see sotn_ws_fx. */
#define SOTN_FX_COLS 32
#define SOTN_FX_ROWS 16
void sotn_ws_fx_on(int on);
const uint8_t *sotn_ws_fx(int32_t head[16], const uint8_t **grid);

/* 0.37, the pictures the game has for 4:3 only (title, menus, Game Over, films) carried on to a wide screen's sides: sotn_sides.c */
#define BORDER_W 80                             /* a border's picture is so many columns broad and 240 rows high */
int sotn_sides_frame(const uint16_t *src, int pitch, int w, int h, uint16_t *dst, int *dim);     /* psxlink.c: each frame that isn't a wide one of play, */
void sotn_sides_wide(void);                     /* and word of one that is */
void sotn_sides_art(int which, const uint16_t *px);     /* a border's picture: 1 the bronze line, 2 the game's graphics; NULL none */
void sotn_sides_config(int width);              /* sotn_ws.c: what it is told itself */
void sotn_sides_borders(int kind);
void sotn_sides_loaded(void);
int sotn_sides_info(int *m);
extern int sotn_sides_on;                       /* gpu_ws.c: it wants each display list */
void sotn_sides_list(uint32_t addr);
extern const uint16_t *sotn_border_px;          /* psx_gpu_wide.c: the border out of the game's graphics; NULL: there is none */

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
/* 0.41: the wall outside the chapels' towers goes on where it ends beside the game's own picture, or at most so many columns inside it. At the doors the game's camera gets 2 past the end; further in
 * the end is there on a PS1 too, and stays (sotn_ws.c, tower_doors; sotn_back.c, walkway) */
#define SOTN_WALL_IN 8

/* the patched gpulib (core/ws/patch_core.py) */
extern uint16_t *gpulib_sotn_wide_vram;
int gpulib_sotn_ws_set(int w);
void gpulib_sotn_ws_view(const int16_t *v);
int gpulib_sotn_ws_prims(const uint32_t *words, int n);
uint32_t gpulib_sotn_ws_status(void);
void gpulib_sotn_ws_sync(void);
const uint8_t *gpulib_sotn_wide_class(int f, int *id);
const uint16_t *gpulib_sotn_wide_last(int f, int *w);   /* 0.37: the last wide picture of frame f, 1024 dots to a row, though it's no longer shown */
#endif
