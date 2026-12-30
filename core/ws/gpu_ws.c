/* Xenogears Dual (0.37): pcsx_rearmed's gpulib with widescreen's 2D squash (see dual_ws.h).
 *
 * plugins/gpulib/gpu.c is compiled here as it is (this file replaces it in the build lists), with one function
 * swapped: GPUdmaChain, the DMA linked-list walker, which is the one place that sees each packet's RAM address and
 * so can tell the game's 2D from its 3D. The copy below is c881679's GPUdmaChain plus the marked lines; with the
 * squash off (the default) it does exactly what the original does. Nothing in third_party is edited. */
#define GPUdmaChain GPUdmaChain_pcsx_rearmed     /* the original, compiled but no longer called */
#include "gpu.c"
#undef GPUdmaChain

#include "dual_ws.h"
#include "sotn_ws.h"     /* SotN Dual 0.4: the 16:9 picture's chain hooks (marked "sotn" below) */

static uint32_t sotn_resume = 0xffffffffu;   /* where a walk the core split stopped: not a new list */
/* 0.5, REWIND (app/jni/psxlink.c): VRAM and the display mode, to find the frame buffers in a save state */
const uint16_t *sotn_gpu_vram(void) { return (const uint16_t *)gpu.vram; }
uint32_t sotn_gpu_status(void) { return gpu.status; }
int sotn_gpu_dispx(void) { return gpu.screen.src_x; }   /* the display start's x: which frame is on screen */
int sotn_gpu_dispy(void) { return gpu.screen.src_y; }
uint32_t sotn_gpu_ex(int i) { return gpu.ex_regs[i & 7]; }   /* 0.7: GP0 E1-E6 as last set (to put back after our own) */
static struct dual_ws_cfg ws;            /* set by the frontend before each frame (same thread as the walker) */
static uint32_t ws_buf[512];             /* one packet after the squash; a sprite grows from 3-4 words to 9 */
#define WS_MAX_IN 160
static uint32_t ws_resume = 0xffffffffu; /* where a split walk stopped, and whether it was in the 2D by then */
static int ws_resume_ui;

/* HUD to the edges (cfg.anchor_*): a first pass over the anchored part of the list measures every primitive's box and
 * groups the touching ones; the squash pass then uses, for each primitive in turn, the pivot of its group. */
#define WS_MAX_BOX 1024
static struct { int16_t x0, x1, y0, y1; uint8_t skip, kind, win, gg; } ws_box_[WS_MAX_BOX];  /* skip: 1 no part of any group, WS_KEEP drawn as it is; win: a window's frame;
                                                                                             gg: 1 the battle gauge's palettes, 2 untextured (a fill, a line) */
static uint8_t ws_gwin[WS_MAX_BOX];      /* per group (at its root): it has a window's frame in it */
#define WS_KEEP 2
#define WS_FULL 0x7fff                   /* a pivot that means: not narrowed */
enum { WS_OTHER, WS_RING, WS_ROW, WS_FACE };  /* kinds: only boxes of a kind make groups. The command ring, the HP row, a face in it */
static int ws_cockpit, ws_results;       /* the list has a Gear's cockpit / the results screen's text */
static int16_t ws_bpiv[WS_MAX_BOX];      /* per box: the pivot it narrows toward (0 left edge, 160 centre, 320 right edge) */
static int ws_nbox, ws_boxi, ws_in_anchor;
static int ws_piv = 160;                 /* the pivot of the primitive being written */
static uint16_t ws_par[WS_MAX_BOX];
#ifdef DUAL_WS_DUMP
static uint32_t ws_id[WS_MAX_BOX][3];
#endif

static void ws_box_add(int x0, int x1, int y0, int y1, int skip)
{
   if (ws_nbox < WS_MAX_BOX) {
      ws_box_[ws_nbox].x0 = x0; ws_box_[ws_nbox].x1 = x1; ws_box_[ws_nbox].y0 = y0; ws_box_[ws_nbox].y1 = y1;
      ws_box_[ws_nbox].skip = skip; ws_box_[ws_nbox].kind = WS_OTHER; ws_box_[ws_nbox].win = 0; ws_box_[ws_nbox].gg = 0;
   }
   ws_nbox++;
}

static int ws_find(int i)
{
   while (ws_par[i] != i) { ws_par[i] = ws_par[ws_par[i]]; i = ws_par[i]; }
   return i;
}

/* A group of a few boxes may be on the move: the battle's gauge swings in from the middle of the screen to the left edge at
 * the start of every turn. Its pivot goes with it, from the centre (its middle at 115) to the edge (45), so it doesn't jump
 * when it would cross from one to the other. A bigger group (the command ring, a name box) goes straight to the edge. */
#define WS_FEW 8
static int ws_swing(int mid)
{
   int t, s;
   if (mid >= 115) return ws.pivot;
   if (mid <= 45) return 0;
   t = (mid - 45) * 4096 / 70;
   s = ((t * t) >> 12) * (3 * 4096 - 2 * t) >> 12;                         /* smooth at both ends */
   return (ws.pivot * s) >> 12;
}

/* A Gear fight's cockpit, told by its palettes (none of them is used by a fight on foot, but the digits' one on the results
 * screen). The reticle (7f00) and the scales beside it (7c86 between the frames) drift across the scene: they are in no
 * group, or they would join whatever they pass to one group and move it, and stay round in the middle. The frames at the
 * top and bottom (7c86), the dark boxes (7c46), their small text (7c89, 5 pixels high) and the fuel digits are drawn at
 * their full width, as in 4:3: they reach the screen's edges, and letters 2 pixels wide don't lose one of them. */
static int ws_cockpit_piece(uint32_t clut, uint32_t page, int y0, int y1)
{
   if (clut == 0x7f00 && page == 0x00af) { ws_cockpit = 1; return 1; }
   if (clut == 0x7c86) { ws_cockpit = 1; return y1 <= 31 || y0 >= 186 ? WS_KEEP : 1; }
   if (clut == 0x7c46 && page == 0x004f) return WS_KEEP;
   if (clut == 0x7c89 && page == 0x002f) return WS_KEEP;
   if (clut == 0x7c89 && page == 0x000f) {
      if (y0 >= 186) return WS_KEEP;                                       /* the fuel digits */
      ws_results = 1;
   }
   return 0;
}

/* what a battle's HUD piece is part of (clut and page 0: not textured). The HP row: faces 24 pixels square at y 8 (x 112 alone; 48 and
 * 176; or 16, 112 and 208), the numbers, Time, AP and fuel bars right of each. The ring with its command names: top left. */
static int ws_kind(uint32_t clut, uint32_t page, int x0, int x1, int y0, int y1)
{
   if (y1 <= 46) {
      if (x1 - x0 == 24 && y0 == 8 && y1 == 32) return page == 0x008f ? WS_FACE : clut ? WS_OTHER : WS_ROW;   /* the face, and the shade over it */
      if (page == 0x008f || clut == 0x7c88 || clut == 0x7c47 || clut == 0x7c48 || clut == 0x7c49) return WS_ROW;
      if (!clut && y0 >= 24 && y1 - y0 <= 6 && x1 - x0 <= 64) return WS_ROW;                                  /* a bar's filling */
   }
   if ((clut == 0x7c4b || clut == 0x7c8a) && x1 <= 110 && y1 <= 100) return WS_RING;
   return WS_OTHER;
}

/* a piece of the HP row goes with its face, to the left or right edge or staying in the middle: whole members, whatever
 * the numbers' lengths and whatever opens over the row. No face (the row isn't up yet): the middle. */
static int ws_row_pivot(int x)
{
   int i, face = -1;
   for (i = 0; i < ws_nbox && i < WS_MAX_BOX; i++)
      if (ws_box_[i].kind == WS_FACE && ws_box_[i].x0 <= x + 1 && ws_box_[i].x0 > face) face = ws_box_[i].x0;
   return face < 0 || face > 150 ? (face < 0 ? ws.pivot : 320) : face < 80 ? 0 : ws.pivot;
}

/* groups of touching boxes (within a pixel) -> an anchor for each box. A group as wide as a text box or a menu stays in the middle; a
 * small one (a target cursor, a number) does too, as it sits at a 3D spot. */
static void ws_group(int rule)
{
   int i, j, n = ws_nbox < WS_MAX_BOX ? ws_nbox : 0;
   if (!n) for (i = 0; i < WS_MAX_BOX; i++) ws_bpiv[i] = (int16_t)ws.pivot;   /* nothing measured, or more than fits: nothing moves */
   for (i = 0; i < n; i++) { ws_par[i] = (uint16_t)i; ws_bpiv[i] = (int16_t)(ws_box_[i].skip == WS_KEEP ? WS_FULL : ws.pivot); }
   if (ws_results && !ws_cockpit) return;                                   /* a fight's results: one table, its columns stay together */
   for (i = 0; i < n; i++) {                                                 /* (the pass over the HP row reads kinds only) */
      int kind = ws_box_[i].kind, g = kind == WS_RING ? 4 : 1;               /* the ring's top arrow stands 3 pixels off it */
      if (ws_box_[i].skip) continue;
      if (kind >= WS_ROW) { ws_bpiv[i] = (int16_t)ws_row_pivot(ws_box_[i].x0); ws_box_[i].skip = 1; continue; }
      for (j = 0; j < i; j++) {
         if (ws_box_[j].skip || ws_box_[j].kind != kind) continue;
         if (ws_box_[i].x0 - g <= ws_box_[j].x1 && ws_box_[j].x0 - g <= ws_box_[i].x1 &&
             ws_box_[i].y0 - g <= ws_box_[j].y1 && ws_box_[j].y0 - g <= ws_box_[i].y1)
            ws_par[ws_find(i)] = (uint16_t)ws_find(j);
      }
   }
   for (i = 0; i < n; i++) {
      int r = ws_find(i), x0, x1, y0, y1, w, mid, count = 0, win = 0, piv = ws.pivot;
      if (ws_box_[i].skip || r != i) continue;                              /* once per group, at its root */
      x0 = 32767; x1 = -32768; y0 = 32767; y1 = -32768;
      for (j = 0; j < n; j++)
         if (!ws_box_[j].skip && ws_find(j) == r) {
            count++; win |= ws_box_[j].win;
            if (ws_box_[j].x0 < x0) x0 = ws_box_[j].x0;
            if (ws_box_[j].x1 > x1) x1 = ws_box_[j].x1;
            if (ws_box_[j].y0 < y0) y0 = ws_box_[j].y0;
            if (ws_box_[j].y1 > y1) y1 = ws_box_[j].y1;
         }
      w = x1 - x0; mid = (x0 + x1) / 2; ws_gwin[r] = (uint8_t)win;
      if (win && (y1 - y0 > 48 || y1 > 84)) continue;                       /* windows stay in the middle, but the name box at the top */
      if (rule == 1 && w < 190 && (w >= 40 || y1 - y0 >= 60)) {             /* battle HUD */
         if (count <= WS_FEW) piv = ws_swing(mid);                          /* the gauge, on its way in */
         else if (mid < 110 && x0 < 110) piv = 0;
         if (mid > 210 && x1 > 210) piv = 320;
      } else if (rule == 2 && w < 190 && x0 >= 190 && y0 >= 100 && w >= 40) /* compass, minimap */
         piv = 320;
      if (piv != ws.pivot) for (j = 0; j < n; j++) if (!ws_box_[j].skip && ws_find(j) == r) ws_bpiv[j] = (int16_t)piv;
   }
   /* the battle's gauge has a place of its own, and a window opening over it (in 4:3 the two overlap) doesn't move it. Only the
    * gauge: its palettes (7c48, 7c49, 7fc0) and its untextured fill and level line, those only when not in a window's group. Until
    * 0.46 anything in the strip went: the left edge of a text box at the left (Ramsus's, in the fight after Margie's rescue) stayed
    * at the screen's edge while its box went to the middle. */
   if (rule == 1)
      for (i = 0; i < n; i++)
         if (!ws_box_[i].skip && ws_box_[i].gg && ws_box_[i].x0 >= 8 && ws_box_[i].x1 <= 26 && ws_box_[i].y0 >= 88 && ws_box_[i].y1 <= 212 &&
             (ws_box_[i].gg == 1 || !ws_gwin[ws_find(i)])) ws_bpiv[i] = 0;
}

/* the pivot for the next primitive of the anchored part */
static int ws_next_pivot(void)
{
   int i;
   if (!ws_in_anchor) return ws.pivot;
   i = ws_boxi++;
   if (i >= ws_nbox || i >= WS_MAX_BOX) return ws.pivot;
   return ws_bpiv[i];
}

/* picture watch (cfg.track): the 3D list's polygons, and the columns covered by full-height flat textured rectangles */
static int pic_polys, pic_cov, pic_seen, pic_last;
#ifdef DUAL_WS_DUMP
static int ws_frame;                     /* test build: frames, for the logs */
#endif

void dual_ws_set(const struct dual_ws_cfg *c)
{
#ifdef DUAL_WS_DUMP
   ws_frame++;
#endif
   if (pic_seen) pic_last = pic_cov >= 300 && pic_polys <= 24;      /* this frame walked the 3D list: was it a picture? */
   pic_seen = pic_polys = pic_cov = 0;
   if (c) { ws = *c; if (!ws.track) pic_last = 0; }                 /* left the field: forget its picture */
   else { ws.on = 0; ws.track = 0; pic_last = 0; }
}

int dual_ws_picture(void)
{
   return pic_last;
}

static int ws_x(int x, int offx)
{
   int sx = x + offx;
   if (ws_piv == WS_FULL) return x;
   return ws_piv + (((sx - ws_piv) * ws.k) >> 12) - offx;
}

static uint32_t ws_xy(uint32_t w, int offx)
{
   int x = (int16_t)(w & 0xffff); x = (x << 21) >> 21;                  /* 11-bit signed */
   return (w & 0xffff0000u) | ((uint32_t)ws_x(x, offx) & 0xffff);
}

/* the draw area (E3/E4) lies inside the displayed columns: drawing for the screen. Anything else (a game clearing or
 * building texture memory off screen, often with the draw area opened to all of VRAM) is left exactly as it is. */
static int ws_fb(uint32_t e3, uint32_t e4)
{
   int x0 = e3 & 0x3ff, x1 = e4 & 0x3ff;
   return x0 >= gpu.screen.src_x && x1 < gpu.screen.src_x + gpu.screen.hres;
}

/* a packet of the 3D list, for the picture watch: count polygons, and the columns of 4:3 screen a full-height
 * textured rectangle covers (a picture is drawn as one to a few such rectangles, edge to edge) */
static void ws_pic(const uint32_t *in, int len, const uint32_t *ex)
{
   int pos = 0, offx = ((int)(ex[5] & 0x7ff) << 21) >> 21;
   pic_seen = 1;
   while (pos < len) {
      int cmd = LE32TOH(in[pos]) >> 24, n = 1 + cmd_lengths[cmd];
      if (cmd >= 0x48 && cmd < 0x60 && (cmd & 0x08)) break;                 /* a polyline: length unknown */
      if (cmd >= 0x20 && cmd < 0x40) {
         pic_polys++;
         if ((cmd & 0x0c) == 0x0c && pos + n <= len) {                      /* textured quad */
            int k, gour = cmd & 0x10, idx = 1, xs[4], ys[4];
            for (k = 0; k < 4; k++) {
               uint32_t w;
               if (gour && k) idx++;
               w = LE32TOH(in[pos + idx]);
               xs[k] = (int16_t)(w & 0xffff); xs[k] = ((xs[k] << 21) >> 21) + offx;
               ys[k] = (int16_t)(w >> 16); ys[k] = (ys[k] << 21) >> 21;
               idx += 2;                                                    /* the vertex and its texture word */
            }
            if (xs[0] == xs[2] && xs[1] == xs[3] && ys[0] == ys[1] && ys[2] == ys[3]) {
               int x0 = xs[0] < xs[1] ? xs[0] : xs[1], x1 = xs[0] < xs[1] ? xs[1] : xs[0];
               int y0 = ys[0] < ys[2] ? ys[0] : ys[2], y1 = ys[0] < ys[2] ? ys[2] : ys[0];
               if (y0 <= 16 && y1 - y0 >= 200) {
                  if (x0 < 0) x0 = 0;
                  if (x1 > 320) x1 = 320;
                  if (x1 > x0) pic_cov += x1 - x0;
               }
            }
         }
      }
      pos += n;
   }
}

/* Picture backdrops (0.55). A few scenes show a still picture as a plane in the 3D: a 4:3 image (320x240 or 640x480) cut into a
 * grid of 2x2 or 4x4 equal tiles, each a textured quad facing the camera, so an upright rectangle on screen (the Bledavik overlook,
 * room 73; the sepia story pictures, room 81). The narrowed camera makes it 3/4 as wide, like everything else, and as it is little
 * wider than the 4:3 view it stops short of the wide frame's edges. sky_measure finds such a grid in each field frame's 3D list
 * (all of it: a picture may come in layers with the 3D between, the Solaris broadcast's sky first and its buildings near the end);
 * the walk then stretches those tiles only, about the middle, just enough to reach both edges (at most back to their 4:3 width:
 * the grid has to cover the 4:3 view to count). A list longer than the scan stretches nothing, rather than one layer. */
#define SKY_MAX 64                       /* tiles in a picture, at most */
#define SKY_SCAN 16384                   /* packets of the 3D list looked through (all of it: the Solaris broadcast's second layer,
                                          * the buildings in front of the ships, comes near its end) */
static uint32_t sky_node[SKY_MAX];       /* the packets holding the tiles, in list order */
static int sky_n, sky_j, sky_k;          /* how many, the next one to stretch, the stretch (Q12; 0 none) */
static int sky_w, sky_h;                 /* the tiles' size */
static int16_t sky_tx[SKY_MAX], sky_ty[SKY_MAX];   /* each tile's top left */
static int sky_tiles;
static int sky_all;                      /* sky_node holds the world map's sky (wsky_measure): every polygon in them is stretched */
#ifdef DUAL_WS_DUMP
#include <unistd.h>
static int sky_x0, sky_x1, sky_y0, sky_y1;
#endif

/* a textured quad drawn as an upright rectangle 32 pixels or more each way: 1, and its box */
static int sky_tile(const uint32_t *in, int pos, int len, int offx, int *b)
{
   int cmd = LE32TOH(in[pos]) >> 24, idx = 1, i, seen = 0, xs[4], ys[4];
   if ((cmd & 0xec) != 0x2c || pos + 1 + cmd_lengths[cmd] > len) return 0;  /* textured quads: 0x2c-0x2f, 0x3c-0x3f */
   for (i = 0; i < 4; i++) {
      uint32_t w;
      if ((cmd & 0x10) && i) idx++;                                         /* a shaded one's colour word */
      w = LE32TOH(in[pos + idx]);
      xs[i] = (((int)(int16_t)(w & 0xffff)) << 21 >> 21) + offx; ys[i] = ((int)(int16_t)(w >> 16)) << 21 >> 21;
      idx += 2;                                                             /* the vertex and its texture word */
   }
   b[0] = b[1] = xs[0]; b[2] = b[3] = ys[0];
   for (i = 1; i < 4; i++) {
      if (xs[i] < b[0]) b[0] = xs[i]; if (xs[i] > b[1]) b[1] = xs[i];
      if (ys[i] < b[2]) b[2] = ys[i]; if (ys[i] > b[3]) b[3] = ys[i];
   }
   if (b[1] - b[0] < 32 || b[3] - b[2] < 32) return 0;
   for (i = 0; i < 4; i++) {                    /* each vertex a different corner of the box, within 2 px (a plane tilted a pixel) */
      int r = xs[i] - b[0] > b[1] - xs[i], d = ys[i] - b[2] > b[3] - ys[i];
      if ((r ? b[1] - xs[i] : xs[i] - b[0]) > 2 || (d ? b[3] - ys[i] : ys[i] - b[2]) > 2) return 0;
      seen |= 1 << (r * 2 + d);
   }
   return seen == 0xf;
}

/* the same size as the first tile, within 4 px each way (the Solaris broadcast's tiles are 123 to 125 px) */
static int sky_same(const int *b)
{
   return abs(b[1] - b[0] - sky_w) <= 4 && abs(b[3] - b[2] - sky_h) <= 4;
}

/* how many different values (within 4) the tiles' left or top edges take: the grid's columns or rows */
static int sky_lines(const int16_t *v)
{
   int i, j, n = 0;
   for (i = 0; i < sky_tiles; i++) {
      for (j = 0; j < i; j++) if (abs(v[i] - v[j]) <= 4) break;
      if (j == i) n++;
   }
   return n;
}

/* how many different places (within 4 each way) the tiles are at: a picture drawn twice over (two layers:
 * the Solaris broadcast) has each place twice */
static int sky_places(void)
{
   int i, j, n = 0;
   for (i = 0; i < sky_tiles; i++) {
      for (j = 0; j < i; j++) if (abs(sky_tx[i] - sky_tx[j]) <= 4 && abs(sky_ty[i] - sky_ty[j]) <= 4) break;
      if (j == i) n++;
   }
   return n;
}

/* the 3D list from its root, before it is drawn: a full grid of equal tiles, 2 or more each way, covering the 4:3 view? A sky
 * box's one or two big quads (the sand clouds of room 63, the blue of 190 and 473) aren't stretched: they mostly fill the frame.
 * The grid may be drawn more than once over (layers): then every place has the same number of tiles. */
static void sky_measure(uint32_t *rambase, uint32_t addr, uint32_t stop)
{
   int count, used = 0, x0 = 32767, x1 = -32768, y0 = 32767, y1 = -32768, offx = ((int)(gpu.ex_regs[5] & 0x7ff) << 21) >> 21;
   int cols, rows, places, ended = 0;
   sky_n = sky_j = sky_k = sky_tiles = sky_all = 0;
   for (count = 0; count < 262144 && used < SKY_SCAN; count++) {            /* (most of an OT is empty tags) */
      uint32_t *list = rambase + (addr & 0x1fffff) / 4, node = addr & 0x1fffff;
      int len = LE32TOH(list[0]) >> 24, pos = 0, got = 0, b[4];
      if ((addr & 0x800000) || (count && node == (stop & 0x1fffff))) { ended = 1; break; }   /* the 2D from here */
      if (len) used++;
      while (pos < len) {
         int cmd = LE32TOH(list[1 + pos]) >> 24;
         if (cmd == 0xe5) offx = ((int)(LE32TOH(list[1 + pos]) & 0x7ff) << 21) >> 21;
         if (cmd >= 0x48 && cmd < 0x60 && (cmd & 0x08)) break;             /* a polyline: length unknown */
         if (sky_tile(list + 1, pos, len, offx, b)) {
            if (!sky_n && !got) { sky_w = b[1] - b[0]; sky_h = b[3] - b[2]; }
            if (sky_same(b)) {
               if (sky_tiles == SKY_MAX) { sky_n = 0; return; }
               sky_tx[sky_tiles] = (int16_t)b[0]; sky_ty[sky_tiles++] = (int16_t)b[2];
               got = 1;
               if (b[0] < x0) x0 = b[0]; if (b[1] > x1) x1 = b[1];
               if (b[2] < y0) y0 = b[2]; if (b[3] > y1) y1 = b[3];
            }
         }
         pos += 1 + cmd_lengths[cmd];
      }
      if (got) { if (sky_n == SKY_MAX) { sky_n = 0; return; } sky_node[sky_n++] = node; }
      addr = LE32TOH(list[0]) & 0xffffff;
   }
   /* a full grid (every column in every row, each place as often), with no gaps, covering the 4:3 view (x 40..280 here) */
   cols = sky_lines(sky_tx); rows = sky_lines(sky_ty); places = sky_places();
   if (ended && sky_n && cols >= 2 && rows >= 2 && cols * rows == places && sky_tiles % places == 0 && x0 <= 42 && x1 >= 278 && y0 <= 16 &&
       y1 >= 200 && places * sky_w * sky_h * 10 >= (x1 - x0) * (y1 - y0) * 9) {
      int k0 = x0 < 160 ? 160 * 4096 / (160 - x0) : 4096, k1 = x1 > 160 ? 160 * 4096 / (x1 - 160) : 4096;
      sky_k = k0 > k1 ? k0 : k1;
      if (sky_k > 4096 * 4 / 3) sky_k = 4096 * 4 / 3;
      if (sky_k <= 4096) sky_k = 0;
#ifdef DUAL_WS_DUMP
      sky_x0 = x0; sky_x1 = x1; sky_y0 = y0; sky_y1 = y1;
#endif
   }
   if (!sky_k) sky_n = 0;
#ifdef DUAL_WS_DUMP
   {  /* test build: one line a frame with a picture in $WSSKY.<pid> (frame, stretch, tiles, tile size, the grid's box) */
      static FILE *f; static int tried;
      if (!tried) {
         char p[300];
         tried = 1;
         if (getenv("WSSKY") && strlen(getenv("WSSKY")) < 280) { sprintf(p, "%s.%d", getenv("WSSKY"), (int)getpid()); f = fopen(p, "w"); }
      }
      if (f && sky_k) { fprintf(f, "%d k%d n%d %dx%d x%d..%d y%d..%d\n", ws_frame, sky_k, sky_n, sky_w, sky_h, sky_x0, sky_x1, sky_y0, sky_y1); fflush(f); }
   }
#endif
}

/* a packet of the 3D list holding tiles of the picture -> out, the tiles stretched; returns the words written */
static int sky_stretch(const uint32_t *in, int len, uint32_t *out, int offx)
{
   int pos = 0, i, b[4];
   for (i = 0; i < len; i++) out[i] = in[i];
   while (pos < len) {
      int cmd = LE32TOH(in[pos]) >> 24;
      if (cmd == 0xe5) offx = ((int)(LE32TOH(in[pos]) & 0x7ff) << 21) >> 21;
      if (cmd >= 0x48 && cmd < 0x60 && (cmd & 0x08)) break;
      if (sky_tile(in, pos, len, offx, b) && sky_same(b)) {
         int idx = 1, v;
         for (v = 0; v < 4; v++) {
            uint32_t w;
            int x;
            if ((cmd & 0x10) && v) idx++;
            w = LE32TOH(in[pos + idx]);
            x = (((int)(int16_t)(w & 0xffff)) << 21 >> 21) + offx;
            x = 160 + (((x - 160) * sky_k) >> 12) - offx;
            if (x < -1024) x = -1024; if (x > 1023) x = 1023;
            out[pos + idx] = HTOLE32((w & 0xffff0000u) | ((uint32_t)x & 0xffff));
            idx += 2;
         }
      }
      pos += 1 + cmd_lengths[cmd];
   }
   return len;
}

/* The world map's sky (0.55). It is drawn first: a few big untextured quads (the sky's colours from the top down to below the
 * horizon) and a haze strip of thin textured quads along the horizon. The game projects them with the camera, narrowed like all the
 * 3D, and makes them only a little wider than its 4:3 view (x -25..343 at the horizon), so the wide frame ran past their ends: black
 * corners above the sea. wsky_measure takes the packets at the head of the 3D list while they hold only
 * such pieces (and settings) and has them drawn 4/3 as wide about the middle: as the game drew them in 4:3, which reaches the wide
 * frame's edges. The colours change only from top to bottom, so nothing looks stretched. Anything else first (land, the sea, the camera
 * looking down) ends it there. */

/* a polygon's box (x with the draw offset): 1, or 0 if it isn't a polygon or runs past the packet */
static int ws_poly_box(const uint32_t *in, int pos, int len, int offx, int *b)
{
   int cmd = LE32TOH(in[pos]) >> 24, idx = 1, i, nv = (cmd & 8) ? 4 : 3;
   if (cmd < 0x20 || cmd >= 0x40 || pos + 1 + cmd_lengths[cmd] > len) return 0;
   for (i = 0; i < nv; i++) {
      uint32_t w;
      int x, y;
      if ((cmd & 0x10) && i) idx++;                                         /* a shaded one's colour word */
      w = LE32TOH(in[pos + idx]);
      x = (((int)(int16_t)(w & 0xffff)) << 21 >> 21) + offx; y = ((int)(int16_t)(w >> 16)) << 21 >> 21;
      if (!i) { b[0] = b[1] = x; b[2] = b[3] = y; }
      if (x < b[0]) b[0] = x; if (x > b[1]) b[1] = x; if (y < b[2]) b[2] = y; if (y > b[3]) b[3] = y;
      idx += (cmd & 4) ? 2 : 1;                                             /* the vertex, and its texture word */
   }
   return 1;
}

/* a packet at the head of the world map's 3D list: 1 a big untextured quad of the sky in it, 0 only settings and haze, -1 anything else */
static int wsky_packet(const uint32_t *in, int len, int *offx)
{
   int pos = 0, big = 0, b[4];
   while (pos < len) {
      int cmd = LE32TOH(in[pos]) >> 24;
      if (cmd >= 0xe1 && cmd <= 0xe6) { if (cmd == 0xe5) *offx = ((int)(LE32TOH(in[pos]) & 0x7ff) << 21) >> 21; }
      else if (cmd == 0x00 || cmd == 0x01) ;                                          /* no-ops, cache flush (after the haze's E2) */
      else if (!ws_poly_box(in, pos, len, *offx, b) || !(cmd & 8)) return -1;
      else if ((cmd & 4) == 0) { if (b[1] - b[0] < 200) return -1; big = 1; }        /* the sky's colours: wider than most of the view */
      else if (b[3] - b[2] > 32 || b[1] - b[0] < 64) return -1;                       /* haze: long and thin */
      pos += 1 + cmd_lengths[cmd];
   }
   return big;
}

static void wsky_measure(uint32_t *rambase, uint32_t addr, uint32_t stop)
{
   int count, big = 0, offx = ((int)(gpu.ex_regs[5] & 0x7ff) << 21) >> 21;
   sky_n = sky_j = sky_k = sky_all = 0;
   for (count = 0; (addr & 0x800000) == 0 && count < 65536; count++) {    /* (most of an OT is empty tags) */
      uint32_t *list = rambase + (addr & 0x1fffff) / 4, node = addr & 0x1fffff;
      int len = LE32TOH(list[0]) >> 24, r;
      if (count && node == (stop & 0x1fffff)) break;                       /* the 2D from here */
      if (len) {
         if (len > WS_MAX_IN || (r = wsky_packet(list + 1, len, &offx)) < 0 || sky_n == SKY_MAX) break;
         big |= r; sky_node[sky_n++] = node;
      }
      addr = LE32TOH(list[0]) & 0xffffff;
   }
   if (big) { sky_k = 4096 * 4 / 3; sky_all = 1; }
   else sky_n = 0;
#ifdef DUAL_WS_DUMP
   {  /* test build: one line a frame with the world map's sky in $WSSKY.<pid>.w (frame, packets) */
      static FILE *f; static int tried;
      if (!tried) {
         char p[300];
         tried = 1;
         if (getenv("WSSKY") && strlen(getenv("WSSKY")) < 280) { sprintf(p, "%s.%d.w", getenv("WSSKY"), (int)getpid()); f = fopen(p, "w"); }
      }
      if (f && sky_k) { fprintf(f, "%d n%d\n", ws_frame, sky_n); fflush(f); }
   }
#endif
}

/* a packet of the world map's sky -> out, every polygon 4/3 as wide about the middle; returns the words written */
static int sky_stretch_all(const uint32_t *in, int len, uint32_t *out, int offx)
{
   int pos = 0, i;
   for (i = 0; i < len; i++) out[i] = in[i];
   while (pos < len) {
      int cmd = LE32TOH(in[pos]) >> 24, idx = 1, v, nv = (cmd & 8) ? 4 : 3;
      if (cmd == 0xe5) offx = ((int)(LE32TOH(in[pos]) & 0x7ff) << 21) >> 21;
      if (pos + 1 + cmd_lengths[cmd] > len) break;
      if (cmd >= 0x20 && cmd < 0x40) {
         for (v = 0; v < nv; v++) {
            uint32_t w;
            int x;
            if ((cmd & 0x10) && v) idx++;
            w = LE32TOH(in[pos + idx]);
            x = (((int)(int16_t)(w & 0xffff)) << 21 >> 21) + offx;
            x = 160 + (((x - 160) * sky_k) >> 12) - offx;
            if (x < -1024) x = -1024; if (x > 1023) x = 1023;
            out[pos + idx] = HTOLE32((w & 0xffff0000u) | ((uint32_t)x & 0xffff));
            idx += (cmd & 4) ? 2 : 1;
         }
      }
      pos += 1 + cmd_lengths[cmd];
   }
   return len;
}

/* the registers a run of packets leaves, for the measuring pass (the real pass reads the core's own) */
struct ws_st { uint32_t e1, e3, e4; int offx; };

/* the box of a line packet's two points (words p1 and p2, the colour word between them for a shaded one) */
static void ws_line_box(const uint32_t *in, int pos, int p1, int p2, int offx)
{
   uint32_t a = LE32TOH(in[pos + p1]), b = LE32TOH(in[pos + p2]);
   int ax = (int16_t)(a & 0xffff), bx = (int16_t)(b & 0xffff), ay = (int16_t)(a >> 16), by = (int16_t)(b >> 16);
   ax = ((ax << 21) >> 21) + offx; bx = ((bx << 21) >> 21) + offx; ay = (ay << 21) >> 21; by = (by << 21) >> 21;
   ws_box_add(ax < bx ? ax : bx, ax < bx ? bx : ax, ay < by ? ay : by, ay < by ? by : ay, 0);
   if (ws_nbox > 0 && ws_nbox <= WS_MAX_BOX) ws_box_[ws_nbox - 1].gg = 2;
}
#define WS_GAUGE_CLUT(c) ((c) == 0x7c48 || (c) == 0x7c49 || (c) == 0x7fc0)

/* one packet of len words -> out, 2D narrowed; returns the words written. Anything it doesn't know is copied.
 * st = NULL writes; otherwise the packet is only measured (out is scratch) and st carries the registers on. */
static int ws_xform(const uint32_t *in, int len, uint32_t *out, const uint32_t *ex, struct ws_st *st)
{
   int pos = 0, o = 0;
   uint32_t e1 = st ? st->e1 : ex[1];                                   /* draw mode, for a sprite's texture page */
   uint32_t e3 = st ? st->e3 : ex[3], e4 = st ? st->e4 : ex[4];         /* draw area */
   int offx = st ? st->offx : ((int)(ex[5] & 0x7ff) << 21) >> 21;
   int fb = ws_fb(e3, e4);
   while (pos < len) {
      uint32_t w0 = LE32TOH(in[pos]);
      int cmd = w0 >> 24, i;
      int n = 1 + cmd_lengths[cmd];
      if (cmd == 0xe1) e1 = w0;
      if (cmd == 0xe3) { e3 = w0; fb = ws_fb(e3, e4); }
      if (cmd == 0xe4) { e4 = w0; fb = ws_fb(e3, e4); }
      if (cmd == 0xe5) offx = ((int)(w0 & 0x7ff) << 21) >> 21;
      if (!fb && cmd >= 0x20 && cmd < 0x80 && !(cmd >= 0x48 && cmd < 0x60 && (cmd & 0x08)) && pos + n <= len) {
         if (cmd >= 0x24 && cmd < 0x40 && (cmd & 4))                    /* off screen: as it is (but keep the page) */
            e1 = (e1 & ~0x1ffu) | ((LE32TOH(in[pos + ((cmd & 0x10) ? 5 : 4)]) >> 16) & 0x1ff);
         for (i = 0; i < n; i++) out[o++] = in[pos++];
         continue;
      }
      if (cmd >= 0x24 && cmd < 0x40 && (cmd & 4) && pos + n <= len)    /* a textured polygon sets the texture page */
         e1 = (e1 & ~0x1ffu) | ((LE32TOH(in[pos + ((cmd & 0x10) ? 5 : 4)]) >> 16) & 0x1ff);
      if (cmd >= 0x48 && cmd < 0x60 && (cmd & 0x08)) {                  /* polyline (the save menu's card blocks, 0.45) */
         int step = (cmd & 0x10) ? 2 : 1, end = -1, k, sk, minx = 9999, maxx = -9999, miny = 9999, maxy = -9999;
         for (k = pos + 2 + step; k < len; k += step)                   /* its end mark, found as gpulib finds it */
            if ((LE32TOH(in[k]) & 0xf000f000u) == 0x50005000u) { end = k; break; }
         if (end < 0) { while (pos < len) out[o++] = in[pos++]; break; } /* not all in this packet: as it is */
         if (!fb) { while (pos <= end) out[o++] = in[pos++]; continue; }/* off screen: as it is */
         for (k = pos + 1; k < end; k += step) {                        /* the points: words 1, 2, 3... or 1, 3, 5... */
            int x = (int16_t)(LE32TOH(in[k]) & 0xffff), y = (int16_t)(LE32TOH(in[k]) >> 16);
            x = ((x << 21) >> 21) + offx; y = (y << 21) >> 21;
            if (x < minx) minx = x; if (x > maxx) maxx = x;
            if (y < miny) miny = y; if (y > maxy) maxy = y;
         }
         sk = (minx <= 0 && maxx >= 319) || maxy - miny >= 200;         /* the whole width or height, as for polygons */
         if (st) { ws_box_add(minx, maxx, miny, maxy, sk); if (ws_nbox > 0 && ws_nbox <= WS_MAX_BOX) ws_box_[ws_nbox - 1].gg = 2; }
         else ws_piv = ws_next_pivot();
         for (k = pos; k <= end; k++)
            out[o + k - pos] = (!sk && k > pos && k < end && (k - pos - 1) % step == 0) ? HTOLE32(ws_xy(LE32TOH(in[k]), offx)) : in[k];
         o += end - pos + 1; pos = end + 1; continue;
      }
      if (pos + n > len || (cmd >= 0xa0 && cmd < 0xe0)) {
         while (pos < len) out[o++] = in[pos++];                        /* uploads: as they are */
         break;
      }
      if (cmd >= 0x20 && cmd < 0x40) {                                  /* polygon */
         int gour = cmd & 0x10, quad = cmd & 0x08, tex = cmd & 0x04;
         int nv = quad ? 4 : 3, idx = 1, minx = 9999, maxx = -9999, miny = 9999, maxy = -9999, skip = 0;
         if (tex && ((LE32TOH(in[pos + (gour ? 5 : 4)]) >> 23) & 3) == 2)
            skip = 1;                                                   /* 15-bit texture: a captured screen */
         for (i = 0; i < nv; i++) {
            int x, y;
            if (gour && i) idx++;
            x = (int16_t)(LE32TOH(in[pos + idx]) & 0xffff); x = (x << 21) >> 21;
            y = (int16_t)(LE32TOH(in[pos + idx]) >> 16); y = (y << 21) >> 21;
            if (x < minx) minx = x; if (x > maxx) maxx = x;
            if (y < miny) miny = y; if (y > maxy) maxy = y;
            idx++; if (tex) idx++;
         }
         if (st) ws_box_add(minx + offx, maxx + offx, miny, maxy, 0);
#ifdef DUAL_WS_DUMP
         if (st && ws_nbox <= WS_MAX_BOX) {
            ws_id[ws_nbox - 1][0] = tex ? LE32TOH(in[pos + 2]) >> 16 : 0; ws_id[ws_nbox - 1][1] = tex ? (LE32TOH(in[pos + (gour ? 5 : 4)]) >> 16) & 0x1ff : 0;
            ws_id[ws_nbox - 1][2] = tex ? LE32TOH(in[pos + 2]) & 0xffff : cmd;
         }
#endif
         else ws_piv = ws_next_pivot();
         if (minx + offx <= 0 && maxx + offx >= 319) skip = 1;           /* the whole width: a fade */
         if (maxy - miny >= 200) skip = 1;                               /* the whole height: a full-screen picture */
         if (st && ws_nbox > 0 && ws_nbox <= WS_MAX_BOX && skip) ws_box_[ws_nbox - 1].skip = 1;
         if (st && ws.anchor_rule == 1 && tex && ws_nbox > 0 && ws_nbox <= WS_MAX_BOX && !skip) {
            uint32_t clut = LE32TOH(in[pos + 2]) >> 16;
            uint32_t page = (LE32TOH(in[pos + (gour ? 5 : 4)]) >> 16) & 0x1ff;
            ws_box_[ws_nbox - 1].skip = ws_cockpit_piece(clut, page, miny, maxy);
            ws_box_[ws_nbox - 1].kind = ws_kind(clut, page, minx + offx, maxx + offx, miny, maxy);
            ws_box_[ws_nbox - 1].win = clut == 0x7c45;
            ws_box_[ws_nbox - 1].gg = WS_GAUGE_CLUT(clut);
         } else if (st && ws.anchor_rule == 1 && ws_nbox > 0 && ws_nbox <= WS_MAX_BOX && !skip) {
            ws_box_[ws_nbox - 1].kind = ws_kind(0, 0, minx + offx, maxx + offx, miny, maxy);
            if (!tex) ws_box_[ws_nbox - 1].gg = 2;
         }
         for (i = 0; i < n; i++) out[o + i] = in[pos + i];
         if (!skip) {
            idx = 1;
            for (i = 0; i < nv; i++) {
               if (gour && i) idx++;
               out[o + idx] = HTOLE32(ws_xy(LE32TOH(in[pos + idx]), offx));
               idx++; if (tex) idx++;
            }
         }
         o += n; pos += n; continue;
      }
      if (cmd >= 0x40 && cmd < 0x48) {                                  /* flat line */
         if (st) ws_line_box(in, pos, 1, 2, offx); else ws_piv = ws_next_pivot();
         out[o] = in[pos];
         out[o + 1] = HTOLE32(ws_xy(LE32TOH(in[pos + 1]), offx));
         out[o + 2] = HTOLE32(ws_xy(LE32TOH(in[pos + 2]), offx));
         o += 3; pos += 3; continue;
      }
      if (cmd >= 0x50 && cmd < 0x58) {                                  /* gouraud line */
         if (st) ws_line_box(in, pos, 1, 3, offx); else ws_piv = ws_next_pivot();
         out[o] = in[pos]; out[o + 1] = HTOLE32(ws_xy(LE32TOH(in[pos + 1]), offx));
         out[o + 2] = in[pos + 2]; out[o + 3] = HTOLE32(ws_xy(LE32TOH(in[pos + 3]), offx));
         o += 4; pos += 4; continue;
      }
      if (cmd >= 0x60 && cmd < 0x80) {                                  /* rectangle: TILE or SPRT */
         int tex = cmd & 0x04, size = (cmd >> 3) & 3;
         uint32_t xy = LE32TOH(in[pos + 1]), uvc = tex ? LE32TOH(in[pos + 2]) : 0, wh;
         int x = (int16_t)(xy & 0xffff), y = (int16_t)(xy >> 16), w, h, x0, x1;
         x = (x << 21) >> 21; y = (y << 21) >> 21;
         if (size == 0) { wh = LE32TOH(in[pos + (tex ? 3 : 2)]); w = wh & 0x3ff; h = (wh >> 16) & 0x1ff; }
         else w = h = size == 1 ? 1 : size == 2 ? 8 : 16;
         { int sk = (x + offx <= 0 && x + w + offx >= 320) || h >= 200 || (tex && ((e1 >> 7) & 3) == 2) || w == 0;
           if (st) { ws_box_add(x + offx, x + w + offx, y, y + h, sk); if (ws_nbox > 0 && ws_nbox <= WS_MAX_BOX) ws_box_[ws_nbox - 1].gg = !tex ? 2 : WS_GAUGE_CLUT(uvc >> 16); }
           else ws_piv = ws_next_pivot(); }
         if ((x + offx <= 0 && x + w + offx >= 320) || h >= 200 || (tex && ((e1 >> 7) & 3) == 2) || w == 0) {
            for (i = 0; i < n; i++) out[o + i] = in[pos + i];
            o += n; pos += n; continue;
         }
         x0 = ws_x(x, offx); x1 = ws_x(x + w, offx);
         if (x1 <= x0) x1 = x0 + 1;
         if (!tex) {                                                    /* TILE: narrower, as a variable-size TILE */
            out[o++] = HTOLE32(w0 & 0xe7ffffffu);
            out[o++] = HTOLE32(((uint32_t)(y & 0xffff) << 16) | (x0 & 0xffff));
            out[o++] = HTOLE32(((uint32_t)h << 16) | (uint32_t)(x1 - x0));
         } else {                                                       /* SPRT: a POLY_FT4 with the same texels */
            int u = uvc & 0xff, v = (uvc >> 8) & 0xff, u1 = u + w, v1 = v + h;
            uint32_t clut = uvc >> 16, tpage = e1 & 0x9ff, col = w0 & 0xffffff;
            int raw = (cmd & 1) || col == 0x808080;                     /* neutral colour: raw, so it doesn't dither */
            if (u1 > 255) u1 = 255;
            if (v1 > 255) v1 = 255;
            out[o++] = HTOLE32(((uint32_t)(0x2c | (cmd & 2) | (raw ? 1 : 0)) << 24) | col);
            out[o++] = HTOLE32(((uint32_t)(y & 0xffff) << 16) | (x0 & 0xffff));
            out[o++] = HTOLE32((clut << 16) | ((uint32_t)v << 8) | (uint32_t)u);
            out[o++] = HTOLE32(((uint32_t)(y & 0xffff) << 16) | (x1 & 0xffff));
            out[o++] = HTOLE32((tpage << 16) | ((uint32_t)v << 8) | (uint32_t)u1);
            out[o++] = HTOLE32(((uint32_t)((y + h) & 0xffff) << 16) | (x0 & 0xffff));
            out[o++] = HTOLE32(((uint32_t)v1 << 8) | (uint32_t)u);
            out[o++] = HTOLE32(((uint32_t)((y + h) & 0xffff) << 16) | (x1 & 0xffff));
            out[o++] = HTOLE32(((uint32_t)v1 << 8) | (uint32_t)u1);
         }
         pos += n; continue;
      }
      for (i = 0; i < n; i++) out[o + i] = in[pos + i];                 /* E-commands, fills, copies, nops */
      o += n; pos += n;
   }
   if (st) { st->e1 = e1; st->e3 = e3; st->e4 = e4; st->offx = offx; }
   return o;
}

#ifdef DUAL_WS_DUMP
/* test build (tests/build_debug.sh): one line a frame in $WSDUMP, every HUD piece as clut.page.uv.size@x,y=pivot */
#include <stdio.h>
#include <stdlib.h>
static void ws_dump(void)
{
   static FILE *f; static int tried, i;
   if (!tried) { tried = 1; if (getenv("WSDUMP")) f = fopen(getenv("WSDUMP"), "w"); }
   if (!f) return;
   for (i = 0; i < ws_nbox && i < WS_MAX_BOX; i++)
      fprintf(f, "%04x.%03x.%x.%dx%d@%d,%d=%d ", ws_id[i][0], ws_id[i][1], ws_id[i][2], ws_box_[i].x1 - ws_box_[i].x0, ws_box_[i].y1 - ws_box_[i].y0, ws_box_[i].x0, ws_box_[i].y0, ws_bpiv[i]);
   fputc('\n', f); fflush(f);
}
#endif

/* the HUD part of the list, before it is drawn: measure it and choose each group's edge */
static uint32_t ws_dummy[512];
static void ws_measure(uint32_t *rambase, uint32_t addr, uint32_t to)
{
   struct ws_st st = { gpu.ex_regs[1], gpu.ex_regs[3], gpu.ex_regs[4], ((int)(gpu.ex_regs[5] & 0x7ff) << 21) >> 21 };
   int count;
   ws_nbox = ws_cockpit = ws_results = 0;
   for (count = 0; (addr & 0x800000) == 0 && count < 4096; count++) {
      uint32_t *list = rambase + (addr & 0x1fffff) / 4, node = addr & 0x1fffff;
      int len = LE32TOH(list[0]) >> 24;
      if (count && to && node == (to & 0x1fffff)) break;                 /* the next part */
      if (len > 0 && len <= WS_MAX_IN) ws_xform(list + 1, len, ws_dummy, gpu.ex_regs, &st);
      addr = LE32TOH(list[0]) & 0xffffff;
   }
   ws_boxi = 0;
   ws_group(ws.anchor_rule);
#ifdef DUAL_WS_DUMP
   ws_dump();
#endif
}

long GPUdmaChain(uint32_t *rambase, uint32_t start_addr,
  uint32_t *progress_addr, int32_t *cycles_last_cmd)
{
  uint32_t addr, *list, ld_addr;
  int len, left, count, ld_count = 32;
  int cpu_cycles_sum = 0;
  int cpu_cycles_last = 0;
  int ws_ui = 0;                                                                    /* dual: 2D from here on */

  preload(rambase + (start_addr & 0x1fffff) / 4);

  if (unlikely(gpu.cmd_len > 0))
    flush_cmd_buffer(&gpu);

  log_io(&gpu, "gpu_dma_chain\n");
  addr = ld_addr = start_addr & 0xffffff;
  if (unlikely(sotn_ws_chain) && addr != sotn_resume)                              /* sotn */
    sotn_ws_list(addr);
  if (unlikely(sotn_sides_on) && addr != sotn_resume)                              /* sotn */
    sotn_sides_list(addr);
  if (unlikely(ws.on || ws.track)) {                                                /* dual */
    uint32_t s = start_addr & 0x1fffff;
    ws_ui = s != (ws.root[0] & 0x1fffff) && s != (ws.root[1] & 0x1fffff);
    if (addr == ws_resume) ws_ui = ws_resume_ui;      /* a walk the core split (slow list walking) goes on as it was */
    else {
      ws_in_anchor = 0;
      if (!ws_ui) {                                   /* a 3D list: a field's picture in it, or the world map's sky? (0.55) */
        uint32_t stop = s == (ws.root[0] & 0x1fffff) ? ws.start[0] : ws.start[1];
        sky_n = sky_k = 0;
        if (ws.on && ws.track) sky_measure(rambase, addr, stop);
        else if (ws.on && ws.sky) wsky_measure(rambase, addr, stop);
      }
    }
  }
  ws_resume = 0xffffffffu;
  for (count = 0; (addr & 0x800000) == 0; count++)
  {
    uint32_t *src;                                                                  /* dual */
    int slen;                                                                       /* dual */
    list = rambase + (addr & 0x1fffff) / 4;
    len = LE32TOH(list[0]) >> 24;
    addr = LE32TOH(list[0]) & 0xffffff;
    preload(rambase + (addr & 0x1fffff) / 4);

    cpu_cycles_sum += 10;
    if (len > 0)
      cpu_cycles_sum += 5 + len;

    log_io(&gpu, ".chain %08lx #%d+%d %u+%u\n",
      (long)(list - rambase) * 4, len, gpu.cmd_len, cpu_cycles_sum, cpu_cycles_last);
    if (unlikely(sotn_ws_chain))                                                    /* sotn */
      sotn_ws_packet((uint32_t)(list - rambase) * 4, list + 1, len);
    src = list + 1; slen = len;                                                     /* dual: */
    if (unlikely(ws.on || ws.track)) {
      uint32_t n = (uint32_t)(list - rambase) * 4;
      if (n == (ws.start[0] & 0x1fffff) || n == (ws.start[1] & 0x1fffff))
        ws_ui = 1;
      if (ws.on && ws.anchor_rule) {
        int k;
        for (k = 0; k < 2; k++) {
          if (ws.anchor_from[k] && n == (ws.anchor_from[k] & 0x1fffff)) { ws_in_anchor = 1; ws_measure(rambase, n | 0, ws.anchor_to[k]); }
          if (ws_in_anchor && ws.anchor_to[k] && n == (ws.anchor_to[k] & 0x1fffff)) ws_in_anchor = 0;
        }
      }
      if (ws.track && !ws_ui && len > 0 && len <= WS_MAX_IN)
        ws_pic(list + 1, len, gpu.ex_regs);
      if (ws.on && !ws_ui && sky_k && sky_j < sky_n && n == sky_node[sky_j]) {    /* a tile of the picture, or the sky: stretched */
        sky_j++;
        if (len > 0 && len <= WS_MAX_IN) {
          slen = (sky_all ? sky_stretch_all : sky_stretch)(list + 1, len, ws_buf, ((int)(gpu.ex_regs[5] & 0x7ff) << 21) >> 21);
          src = ws_buf;
        }
      }
      if (ws.on && ws_ui && len > 0 && len <= WS_MAX_IN) {
        slen = ws_xform(list + 1, len, ws_buf, gpu.ex_regs, NULL);
        src = ws_buf;
      }
    }                                                                               /* :dual */
    if (unlikely(gpu.cmd_len > 0)) {
      if (gpu.cmd_len + slen > ARRAY_SIZE(gpu.cmd_buffer)) {
        log_anomaly(&gpu, "cmd_buffer overflow, likely garbage commands\n");
        gpu.cmd_len = 0;
      }
      memcpy(gpu.cmd_buffer + gpu.cmd_len, src, slen * 4);
      gpu.cmd_len += slen;
      flush_cmd_buffer(&gpu);
      continue;
    }

    if (slen) {
      left = do_cmd_buffer(&gpu, src, slen, &cpu_cycles_sum, &cpu_cycles_last);
      if (left) {
        memcpy(gpu.cmd_buffer, src + slen - left, left * 4);
        gpu.cmd_len = left;
        log_anomaly(&gpu, "GPUdmaChain: %d/%d words left\n", left, slen);
      }
    }

    if (progress_addr) {
      // hack for bios boot logo race (must be not too fast or too slow)
      if (gpu.status & PSX_GPU_STATUS_DHEIGHT)
        cpu_cycles_sum += 5;
      if (cpu_cycles_sum > 512) {
        ws_resume = addr; ws_resume_ui = ws_ui;                                     /* dual */
        break;
      }
    }
    if (addr == ld_addr) {
      log_anomaly(&gpu, "GPUdmaChain: loop @ %08x, cnt=%u\n", addr, count);
      break;
    }
    if (count == ld_count) {
      ld_addr = addr;
      ld_count *= 2;
    }
  }

  sync_ecmds_status_bits(&gpu);

  //printf(" -> %d %d\n", cpu_cycles_sum, cpu_cycles_last);
  gpu.state.last_list.frame = *gpu.state.frame_count;
  gpu.state.last_list.hcnt = *gpu.state.hcnt;
  gpu.state.last_list.cycles = cpu_cycles_sum + cpu_cycles_last;
  gpu.state.last_list.addr = start_addr;

  if (progress_addr)
    *progress_addr = addr;
  sotn_resume = progress_addr && !(addr & 0x800000) ? addr : 0xffffffffu;         /* sotn */
  *cycles_last_cmd = cpu_cycles_last;
  return cpu_cycles_sum;
}
