/*
 * Symphony of the Night Dual (0.37): the pictures that the game has for a 4:3 screen only, carried on to the sides of a wide one.
 *
 * The title, the main menu (file select, name entry), the prologue's text, Game Over and the epilogue are one still picture each, with letters and
 * figures on it, and the game has no more of it than a 4:3 screen shows. As the display list of such a scene begins, this reads it in RAM and makes
 * both sides out of the pieces that the picture is laid with:
 *   - the pieces of the picture itself (known by their palettes: SCENES) go on past the edge turned round, as in a mirror, and get somewhat darker
 *     toward the outside;
 *   - what reaches past the edge, a figure that walks out, is drawn as far as it goes;
 *   - what lies over all of it (a fade, a flash, the plain colour under it) goes on as it is;
 *   - letters end inside, so none come into the sides.
 * The START menu is windows: a shaded field with a white line round it. Those that are as broad as the picture grow to the new one, at every step of
 * opening and closing, and what is written in them stays where it is (menu).
 * Game Over begins with the last picture of play, whose columns fall away one by one. The game keeps only its own 256 of them: here the last wide
 * picture falls, in the same way (fall).
 * The films have no more picture either: beside them stands the border of the narrow rooms, out of the game's own graphics (film), or black.
 *
 * The picture itself stays the core's, to the dot, but for the few that a side covers. The sides are kept apart, a pair for each of the game's two picture
 * buffers, and psxlink.c gets the two put together (sotn_sides_frame). RAM and VRAM are only read.
 *
 * Addresses: SLUS-00067 (USA), from sotn-decomp. Test: tests/scripts/sotn_sides_test.py.
 */
#include <string.h>
#include <stdlib.h>
#include "psxcommon.h"
#include "r3000a.h"
#include "sotn_ws.h"

extern char CdromId[10];

#define A_GPUBUF    0x8003CB08u         /* g_GpuBuffers: two, each with its drawing environment 4 in and its ordering table 0x474 in */
#define GPUBUF_SIZE 0x177F4u
#define GPUBUF_OT   0x474u
#define A_GAMESTATE 0x8003C734u         /* g_GameState: 0 the logo's film, 1 title, 2 play, 3 Game Over, 4 Now Loading, 5 film, 7 the prologue's text, 8 main menu, 9 ending */
#define A_ENGSTEP   0x8003C9A4u         /* g_GameEngineStep: in the ending 1 is a film and 3 the epilogue */
#define PLAY_ROWS   207                 /* psxlink.c: play is shown from row 20 on, these many, and so wide (cfg) that they fill the screen */
#define ROWS        240
#define SIDE        160                 /* columns a side, at most, in the picture's own */
#define WIDEST      512                 /* the picture's own columns, at most */
#define HOLD        10                  /* so many frames the last picture stays, at most, until the first one of a new scene has its sides */
#define OURS        0x8000              /* a dot of a side's picture that is laid over the core's */

static uint8_t *R(uint32_t a) { return (uint8_t *)psxRegs.ptrs.psxM + (a & 0x1FFFFF); }
static uint32_t r32(uint32_t a) { uint32_t v; memcpy(&v, R(a), 4); return v; }
static int rs16(uint32_t a) { int16_t v; memcpy(&v, R(a), 2); return v; }
static int r8(uint32_t a) { return *R(a); }
static int s11(uint32_t v) { return (int32_t)(v << 21) >> 21; }

/* ---- the scenes ---- */
static const struct scene {
  int8_t state, engine;                 /* engine -1: any */
  int16_t w;                            /* the picture's own columns */
  uint16_t clut[2];                     /* the palettes of the pieces that go on past the edge. At least one of these has 256 colours: only then is it the scene */
  uint8_t reach;                        /* so many columns from the edge inward are used, then it turns round again: what lies further in has its place there only */
  uint8_t far;                          /* how bright the outside is, of 256 */
  uint8_t end;                          /* the picture ends before this row */
  uint8_t ol, or;                       /* the game leaves so many of its own columns bare at the left and right edge: they are the sides' */
} SCENES[] = {
  { 1, -1, 512, { 0x3C60, 0x3CA2 }, 128, 150, 240, 0, 0 },     /* the title: the stone, and the shadows on it */
  { 8, -1, 364, { 0x3C50, 0x3C50 },  50, 180, 240, 0, 0 },     /* the main menu: the wall, as far as the shield that hangs on it; at the right the game has 20 columns more */
  { 7, -1, 512, { 0x3C10, 0x3C10 }, 128, 200, 240, 1, 1 },     /* the prologue's text: the bridge, the castle and the sky as they go by */
  { 3, -1, 256, { 0x3C00, 0x3C00 }, 128, 210, 240, 0, 0 },     /* Game Over: the desert */
  { 9,  3, 256, { 0x3C20, 0x3C10 }, 127, 230, 224, 0, 1 },     /* the epilogue: the bay, and the rock they stand on */
};

/* one of the game's two picture buffers: its sides */
static struct side {
  int made, known;                      /* known: it is one of the SCENES or the START menu; any other only has what lies over all of it, if that isn't black */
  int x, y, w, row, rows, m;            /* where the buffer lies in VRAM; the picture's columns; the rows of its 240 that are shown; columns a side */
  int over;                             /* some of our dots may lie in the picture's own columns */
  int lines;                            /* the START menu: a white dot is one of a window's line */
  uint16_t px[ROWS][SIDE + WIDEST + SIDE];                      /* 15 bits and OURS; [SIDE] is the picture's first column */
} side[2];

static int cfg;                         /* sotn_ws_config: the columns play is shown with; 0: no sides */
static int borders;                     /* sotn_ws_borders: 0 black, 1 the bronze line, 2 out of the game's graphics */
static int was_play, filled, held;      /* the picture on the screen is a wide one of play; or one that fills the screen anyhow; so many frames it has been kept */
int sotn_sides_on;                      /* gpu_ws.c: hand over each display list */
const uint16_t *sotn_border_px;         /* psx_gpu_wide.c: the border out of the game's graphics, BORDER_W to a row, the first column nearest to the picture */
static const uint16_t *line_px;         /* the bronze line, for films (in play the renderer draws it out of VRAM) */

/* columns a side for a picture of w columns and so many rows: as broad as play is on the same screen */
static int margin(int w, int rows)
{
  int m = ((w * rows * cfg + 128 * PLAY_ROWS) / (256 * PLAY_ROWS) - w + 1) >> 1;
  return m > SIDE ? SIDE : m;
}

/* ---- a list's pieces ---- */
struct piece {
  int cmd, x0, x1, y0, y1, u0, u1, v0, v1, clut;                /* columns x0 to x1 - 1, rows y0 to y1 - 1 */
  uint32_t e1;                                                  /* its page, how it is seen through, and whether it is dithered */
  uint32_t col[4];                                              /* the colours of its corners: upper left, upper right, lower left, lower right */
};

/* how many words a drawing command has; 0: one that isn't followed here, nor what comes after it in its packet */
static int words(int c)
{
  int v = c & 8 ? 4 : 3;
  if (c >= 0x20 && c < 0x40)
    return 1 + v * (c & 4 ? 2 : 1) + (c & 0x10 ? v - 1 : 0);
  if (c >= 0x40 && c < 0x60)
    return c & 8 ? 0 : c & 0x10 ? 4 : 3;
  if (c >= 0x60 && c < 0x80)
    return 2 + (c & 4 ? 1 : 0) + (c & 0x18 ? 0 : 1);
  if (c >= 0x80 && c < 0xE0)
    return c < 0xA0 ? 4 : 0;
  return c == 2 ? 3 : 1;
}

/* an upright piece: rectangle or four-cornered. 0: another thing. e1: the page and drawing mode in force, which a textured polygon changes */
static int piece(const uint32_t *w, uint32_t *e1, struct piece *p)
{
  int c = w[0] >> 24, tex = c & 4, i;
  p->cmd = c;
  if (c >= 0x60 && c < 0x80) {
    int s = c >> 3 & 3, pw = s == 1 ? 1 : s == 2 ? 8 : 16, ph = pw;
    if (!s) {
      uint32_t wh = w[tex ? 3 : 2];
      pw = wh & 0x3FF;
      ph = wh >> 16 & 0x1FF;
    }
    p->x0 = s11(w[1]);
    p->y0 = s11(w[1] >> 16);
    p->x1 = p->x0 + pw;
    p->y1 = p->y0 + ph;
    p->u0 = tex ? w[2] & 255 : 0;
    p->v0 = tex ? w[2] >> 8 & 255 : 0;
    p->u1 = p->u0 + pw;
    p->v1 = p->v0 + ph;
    p->clut = tex ? w[2] >> 16 : 0;
    for (i = 0; i < 4; i++)
      p->col[i] = w[0] & 0xFFFFFF;
  } else if (c >= 0x20 && c < 0x40 && c & 8) {
    int step = 1 + (tex ? 1 : 0) + (c & 0x10 ? 1 : 0), x[4], y[4], u[4], v[4], l, t;
    for (i = 0; i < 4; i++) {
      uint32_t xy = w[1 + i * step], uv = tex ? w[2 + i * step] : 0;
      x[i] = s11(xy);
      y[i] = s11(xy >> 16);
      u[i] = uv & 255;
      v[i] = uv >> 8 & 255;
    }
    if (tex)
      *e1 = (*e1 & ~0x9FFu) | (w[2 + step] >> 16 & 0x9FF);
    if (x[0] != x[2] || x[1] != x[3] || y[0] != y[1] || y[2] != y[3])
      return 0;
    l = x[0] > x[1];
    t = y[0] > y[2] ? 2 : 0;
    p->x0 = x[l];
    p->x1 = x[!l];
    p->y0 = y[t];
    p->y1 = y[2 - t];
    p->u0 = u[t + l];
    p->u1 = u[t + !l];
    p->v0 = v[t + l];
    p->v1 = v[2 - t + l];
    p->clut = tex ? w[2] >> 16 : 0;
    for (i = 0; i < 4; i++) {
      int k = (i & 2 ? 2 - t : t) + (i & 1 ? !l : l);
      p->col[i] = (c & 0x10 ? w[k * step] : w[0]) & 0xFFFFFF;
    }
  } else
    return 0;
  p->e1 = *e1;
  return p->x1 > p->x0 && p->y1 > p->y0;
}

/* ---- drawing, as the console does ---- */
static const int8_t DITHER[4][4] = { { -4, 0, -3, 1 }, { 2, -2, 3, -1 }, { -3, 1, -4, 0 }, { 3, -1, 2, -2 } };
#define NONE -32768
#define WORK 2000000                    /* so many dots for one list, at most: the game's own need 200000. One that isn't whole (a state from the middle of the game's work) could lead in circles */
static int work;

/* the piece into columns from to to - 1 of s: own says which of its columns stands at each of them (NONE: none). ours: only over dots that are ours already */
static void lay(struct side *s, const struct piece *p, int from, int to, const int16_t *own, int ours)
{
  const uint16_t *vram = sotn_gpu_vram(), *pal = vram + (p->clut >> 6 & 511) * 1024, *row = vram;
  int w = p->x1 - p->x0, h = p->y1 - p->y0, tex = p->cmd & 4, raw = p->cmd & 1, x, y, k;
  int px = (p->e1 & 15) * 64, py = (p->e1 >> 4 & 1) * 256, pc = (p->clut & 63) * 16, depth = p->e1 >> 7 & 3, how = p->e1 >> 5 & 3;
  int dither = p->e1 & 0x200 && p->cmd < 0x60 && (tex ? !raw : p->cmd & 0x10);
  int y0 = p->y0 > s->row ? p->y0 : s->row, y1 = p->y1 < s->row + s->rows ? p->y1 : s->row + s->rows;
  uint8_t u[SIDE + WIDEST + SIDE];
  if (y1 <= y0 || (work += (to - from) * (y1 - y0)) > WORK)
    return;
  for (x = 0; tex && x < to - from; x++)
    u[x] = own[x] == NONE ? 0 : p->u0 + (own[x] - p->x0) * (p->u1 - p->u0) / w;
  for (y = y0; y < y1; y++) {
    uint16_t *d = s->px[y] + SIDE + from;
    int l[3], r[3];
    for (k = 0; k < 3; k++) {
      int c0 = p->col[0] >> 8 * k & 255, c1 = p->col[1] >> 8 * k & 255, c2 = p->col[2] >> 8 * k & 255, c3 = p->col[3] >> 8 * k & 255;
      l[k] = c0 + (c2 - c0) * (y - p->y0) / h;
      r[k] = c1 + (c3 - c1) * (y - p->y0) / h;
    }
    if (tex)
      row = vram + (py + ((p->v0 + (y - p->y0) * (p->v1 - p->v0) / h) & 255)) * 1024;
    for (x = 0; x < to - from; x++) {
      int blend = p->cmd & 2, t = 0, o = 0;
      if (own[x] == NONE || (ours && !(d[x] & OURS)))
        continue;
      if (tex) {
        if (depth == 0)
          t = pal[pc + (row[(px + (u[x] >> 2)) & 1023] >> (u[x] & 3) * 4 & 15)];
        else if (depth == 1)
          t = pal[(pc + (row[(px + (u[x] >> 1)) & 1023] >> (u[x] & 1) * 8 & 255)) & 1023];
        else
          t = row[(px + u[x]) & 1023];
        if (!t)
          continue;
        blend = blend && t & 0x8000;
      }
      for (k = 0; k < 3; k++) {
        int v = l[k] == r[k] ? l[k] : l[k] + (r[k] - l[k]) * (own[x] - p->x0) / w, b = d[x] >> 5 * k & 31;
        if (tex)
          v = raw ? (t >> 5 * k & 31) * 8 : (t >> 5 * k & 31) * v >> 4;
        if (dither)
          v += DITHER[y & 3][(from + x) & 3];
        v = v < 0 ? 0 : v > 255 ? 31 : v >> 3;
        if (blend)
          v = how == 0 ? (b + v) >> 1 : how == 1 ? b + v : how == 2 ? b - v : b + (v >> 2);
        o |= (v < 0 ? 0 : v > 31 ? 31 : v) << 5 * k;
      }
      d[x] = o | OURS;
    }
  }
}

/* i columns past an edge: how far inside that is, going to and fro between the edge and reach */
static int fold(int i, int reach)
{
  i %= 2 * reach;
  return i < reach ? i : 2 * reach - 1 - i;
}

/* one piece into both sides of s, and over our dots between them. A textured one has its place, and as a part of the picture (mirrored) goes on from its outer
 * end; a plain one goes on if it covers the picture's outermost column */
static void put_piece(struct side *s, const struct scene *c, const struct piece *p, int mirrored)
{
  int16_t own[SIDE + WIDEST];
  int which, ol = c ? c->ol : 0, or = c ? c->or : 0, i;
  for (which = 0; which < 2; which++) {
    int from = which ? s->w - or : -s->m, to = which ? s->w + s->m : ol, edge = which ? s->w - or - 1 : ol, any = 0;
    int reaches = p->x0 <= edge && p->x1 > edge;
    for (i = 0; i < to - from; i++) {
      int at = from + i, x = at;
      if (!(p->cmd & 4))
        x = !reaches ? NONE : at < p->x0 ? p->x0 : at >= p->x1 ? p->x1 - 1 : at;
      else if (mirrored && reaches && at < p->x0 && !which)
        x = p->x0 + fold(p->x0 - 1 - at, c->reach);
      else if (mirrored && reaches && at >= p->x1 && which)
        x = p->x1 - 1 - fold(at - p->x1, c->reach);
      own[i] = x < p->x0 || x >= p->x1 ? NONE : x;
      any |= own[i] != NONE;
    }
    if (any)
      lay(s, p, from, to, own, 0);
  }
  if (s->over && !(p->cmd & 4)) {
    for (i = 0; i < s->w; i++)
      own[i] = i >= p->x0 && i < p->x1 ? i : NONE;
    lay(s, p, 0, s->w, own, 1);
  }
}

/* darker toward the outside, evenly spread over neighbouring dots where 5 bits a colour can't say it */
static void darken(struct side *s, int far)
{
  static const uint8_t EVEN[4][4] = { { 0, 8, 2, 10 }, { 12, 4, 14, 6 }, { 3, 11, 1, 9 }, { 15, 7, 13, 5 } };
  int which, i, y, k;
  for (i = 0; i < s->m; i++) {                               /* i columns out from the edge */
    int t = (i + 1) * 256 / s->m, f = 256 - ((256 - far) * (t * t * (768 - 2 * t) >> 16) >> 8);
    for (which = 0; which < 2; which++) {
      int at = which ? s->w + i : -1 - i;
      for (y = s->row; y < s->row + s->rows; y++) {
        uint16_t *d = &s->px[y][SIDE + at];
        int o = 0;
        for (k = 0; k < 15; k += 5)
          o |= ((*d >> k & 31) * f + EVEN[y & 3][at & 3] * 16) >> 8 << k;
        *d = o | OURS;
      }
    }
  }
}

/* ---- the START menu ---- */
#define MENU_W 364                      /* the menus are drawn 384 columns broad, and so many are on the screen */
#define PAGE_W 360                      /* a window that takes the whole picture has the first ones, */
#define LINE   (0x7FFF | OURS)
#define EDGE   4                        /* and ends so far from both edges of a wide one: as much as is black above and below */

/* The next window of the list, which comes with those behind first. What it has inside covers what we laid there for those. One as broad as the picture (its middle stays
 * at the page's while it opens or closes) grows by its share: the field, and the line round it. */
static void window(struct side *s, const struct piece *p)
{
  int wide = p->x1 - p->x0, more = (s->m - EDGE) * wide / PAGE_W, a = p->x0 - more, b = p->x1 + (s->m - EDGE + MENU_W - PAGE_W) * wide / PAGE_W, x, y, which;
  for (y = s->row; y < s->row + s->rows; y++)
    for (x = p->x0 > 0 ? p->x0 : 0; y >= p->y0 && y < p->y1 && x < p->x1 && x < s->w; x++)
      s->px[y][SIDE + x] = 0;
  if (p->x0 + p->x1 != PAGE_W || wide > PAGE_W || more < 1)  /* (broader than the page: only in a list that isn't whole) */
    return;
  for (which = 0; which < 2; which++) {
    int from = which ? p->x1 - 1 : a, to = which ? b : p->x0 + 1;
    int16_t own[SIDE + WIDEST];
    for (x = from; x < to; x++)
      own[x - from] = x < p->x0 ? p->x0 : x < p->x1 ? x : p->x1 - 1;
    lay(s, p, from, to, own, 0);
    for (y = s->row; y < s->row + s->rows; y++)
      for (x = from; y >= p->y0 && y < p->y1 && x < to; x++)
        if (x == a || x == b - 1 || y == p->y0 || y == p->y1 - 1)
          s->px[y][SIDE + x] = LINE;
  }
  s->over = s->lines = 1;
}

/* ---- the list once through ---- */
static int columns;                     /* Game Over: so many columns of the last picture of play are in it, */
static int16_t top[256], end[256];      /* each from row top to row end - 1: it gets a little longer or shorter on its way */

/* pass 0: what the picture is laid with, or the START menu's windows; 1: what is plain and lies over it. Answers how many windows there were, or pieces of the
 * picture in 256 colours: the last list of play is still drawn as Game Over begins, and a room's tiles (16 colours) can have the same palette's number */
static int walk(struct side *s, const struct scene *c, int start, uint32_t ot, uint32_t e1, int pass)
{
  uint32_t a = ot & 0x1FFFFC;
  int count, found = 0;
  columns = 0;
  for (count = 0; count < 6000; count++) {
    uint32_t tag = r32(a), w[256];
    int len = tag >> 24, at = 0, n;
    if (a + 4 + len * 4 > 0x200000)
      break;
    memcpy(w, R(a + 4), len * 4);
    while (at < len && (n = words(w[at] >> 24)) && at + n <= len) {
      const uint32_t *q = w + at;
      struct piece p;
      at += n;
      if (q[0] >> 24 == 0xE1)
        e1 = q[0];
      else if (q[0] >> 24 >= 0x20 && q[0] >> 24 < 0x80 && piece(q, &e1, &p)) {
        int page = p.e1 & 0x1FF, of = c && p.cmd & 4 && (p.clut == c->clut[0] || p.clut == c->clut[1]);
        if (p.cmd == 0x3D && p.x1 - p.x0 == 1 && page >= 0x10C && page < 0x110 && p.x0 >= 0 && p.x0 < 256) {
          top[p.x0] = p.y0;
          end[p.x0] = p.y1;
          columns++;
        } else if (start && pass == 0 && p.cmd == 0x39)
          window(s, &p), found++;
        else if (c && pass == 0 && p.cmd & 4)
          put_piece(s, c, &p, of), found += of && (page >> 7 & 3) == 1;
        else if (pass == 1 && !(p.cmd & 4) && (!start || p.cmd & 2))
          put_piece(s, c, &p, 0);
      }
    }
    if (tag & 0x800000)
      break;
    a = tag & 0x1FFFFC;
  }
  return found;
}

/* ---- Game Over: the last picture of play ---- */
static uint16_t last_px[ROWS][512];
static int last_w;
#define KEPT_X 768                      /* where the game keeps its own 256 columns of it in VRAM, at row 0 */

/* is that wide picture (line dots to a row) the one the game keeps? Asked away from the letters and the life bar, which the port has moved; a step of
 * colour more or less is the dither's */
static int same_picture(const uint16_t *px, int line, int w, const uint16_t *vram)
{
  int x, y, k, same = 0, all = 0;
  for (y = 60; y < 180; y += 5)
    for (x = 4; x < 252; x += 3, all++) {
      unsigned a = px[y * line + (w - 256) / 2 + x], b = vram[y * 1024 + KEPT_X + x];
      for (k = 0; k < 15; k += 5)
        if (abs((int)(a >> k & 31) - (int)(b >> k & 31)) > 1)
          break;
      same += k == 15;
    }
  return same * 10 > all * 9;
}

static void keep_last(const uint16_t *vram)
{
  int f, w, y;
  if (last_w && same_picture(last_px[0], 512, last_w, vram))
    return;
  last_w = 0;
  for (f = 0; f < 2; f++) {
    const uint16_t *p = gpulib_sotn_wide_last(f, &w);
    if (p && w > 256 && same_picture(p, 1024, w, vram)) {
      for (y = 0; y < ROWS; y++)
        memcpy(last_px[y], p + y * 1024, 512 * 2);
      last_w = w;
      return;
    }
  }
}

/* The columns, each as far down as the game has it. One beside the game's own goes with the one it would be in a mirror. Among the game's own only what the port had
 * moved is ours: the life bar. No wide picture (a state loaded here): the game's goes on as in a mirror. */
static void fall(struct side *s)
{
  const uint16_t *vram = sotn_gpu_vram();
  int x, y, m;
  keep_last(vram);
  m = last_w ? (last_w - 256) / 2 : 0;
  for (x = -s->m; x < s->w + s->m; x++) {
    int in = x < 0 ? fold(-1 - x, 256) : x > 255 ? 255 - fold(x - 256, 256) : x, h = end[in] - top[in], wide = m && x >= -m && x < 256 + m;
    if (h < 1 || (x == in && !m))
      continue;
    for (y = top[in] > s->row ? top[in] : s->row; y < end[in] && y < s->row + s->rows; y++) {
      int at = (y - top[in]) * ROWS / h;
      unsigned game = vram[at * 1024 + KEPT_X + in] & 0x7FFF, v = wide ? last_px[at][x + m] & 0x7FFF : game;
      if (x != in || v != game)
        s->px[y][SIDE + x] = v | OURS;
    }
  }
  s->over = m > 0;
}

/* ---- a list begins ---- */
/* both sides (and one of the picture's own columns, which some leave bare: ol, or) in the plain colour under it all */
static void plain(struct side *s, unsigned under)
{
  int y, i;
  s->over = s->lines = 0;
  memset(s->px, 0, sizeof(s->px));
  for (y = s->row; y < s->row + s->rows; y++)
    for (i = 0; i < s->m + 1; i++)
      s->px[y][SIDE - s->m + i] = s->px[y][SIDE + s->w + s->m - 1 - i] = under | (i < s->m ? OURS : 0);
}

static void make(int b)
{
  struct side *s = &side[b];
  uint32_t buf = A_GPUBUF + b * GPUBUF_SIZE, env = buf + 4, e1;
  const struct scene *c = NULL;
  int state = r32(A_GAMESTATE), engine = r32(A_ENGSTEP), wide = rs16(env + 4), start = state == 2 && wide == 384, y, i, found;
  unsigned under = 0, any = 0;
  s->made = work = 0;
  if ((state == 2 && !start) || !sotn_gpu_vram())
    return;
  s->x = rs16(env + 8);
  s->y = rs16(env + 10);
  s->w = wide == 384 ? MENU_W : wide;
  s->row = rs16(env + 2) - s->y;
  s->rows = rs16(env + 6);
  if ((s->w != 256 && s->w != MENU_W && s->w != WIDEST) || s->row < 0 || s->rows < 200 || s->row + s->rows > ROWS)
    return;
  for (i = 0; i < (int)(sizeof(SCENES) / sizeof(SCENES[0])); i++)
    if (SCENES[i].state == state && (SCENES[i].engine < 0 || SCENES[i].engine == engine) && SCENES[i].w == s->w)
      c = &SCENES[i];
  if (c && s->row + s->rows > c->end)
    s->rows = c->end - s->row;
  s->m = margin(s->w, s->rows);
  if (s->m < 1)
    return;
  gpulib_sotn_ws_sync();                                     /* what was sent to VRAM before has arrived there */
  if (r8(env + 24))
    under = r8(env + 25) >> 3 | r8(env + 26) >> 3 << 5 | r8(env + 27) >> 3 << 10;            /* the plain colour the buffer is filled with first */
  e1 = (rs16(env + 20) & 0x9FF) | r8(env + 22) << 9;
  plain(s, under);
  found = walk(s, c, start, buf + GPUBUF_OT, e1, 0);
  if (!found && !start) {
    c = NULL;                                                /* its picture isn't there yet */
    plain(s, under);
  } else if (c)
    darken(s, c->far);
  walk(s, c, start, buf + GPUBUF_OT, e1, 1);
  if (columns == 256)
    fall(s);
  s->known = found > 0;
  for (y = s->row; y < s->row + s->rows && !s->known; y++)   /* no scene of ours: with nothing in its sides it stays as it is */
    for (i = 0; i < s->m; i++)
      any |= s->px[y][SIDE - s->m + i] | s->px[y][SIDE + s->w + i];
  s->made = s->known || any & 0x7FFF;
}

void sotn_sides_list(uint32_t addr)
{
  int b;
  for (b = 0; b < 2; b++)
    if (((addr ^ (A_GPUBUF + b * GPUBUF_SIZE + GPUBUF_OT)) & 0x1FFFFF) == 0)
      make(b);
}

/* ---- what the app says ---- */
void sotn_sides_config(int width)
{
  cfg = width > 256 ? width : 0;
  sotn_sides_on = cfg && !strncmp(CdromId, "SLUS00067", 9);
}

void sotn_sides_borders(int kind) { borders = kind; }

/* a border's picture, BORDER_W x 240 dots of 15 bits, the first column nearest to the game's picture; which: 1 the bronze line, 2 the one out of the game's
 * graphics. NULL: none. Kept twice, as the renderer may still be reading the one before */
void sotn_sides_art(int which, const uint16_t *px)
{
  static uint16_t kept[2][2][ROWS * BORDER_W];
  static int turn[2];
  int i, k = which == 2;
  uint16_t *d = kept[k][turn[k] ^= 1];
  if (px)
    for (i = 0; i < ROWS * BORDER_W; i++)
      d[i] = px[i] & 0x7FFF;
  if (k)
    sotn_border_px = px ? d : NULL;
  else
    line_px = px ? d : NULL;
}

/* another moment of the game is in RAM (a state, REWIND, a reset): the lists of both buffers are there too */
void sotn_sides_loaded(void)
{
  side[0].made = side[1].made = held = 0;
  sotn_sides_config(cfg);
  if (!sotn_sides_on || !psxRegs.ptrs.psxM)
    return;
  make(0);
  make(1);
}

static int film_on, film_white;         /* films: see film */

/* psxlink.c: this frame is a wide one of play */
void sotn_sides_wide(void)
{
  was_play = filled = 1;
  held = film_on = film_white = 0;
}

/* ---- the picture put together ---- */
static uint16_t c565(unsigned c) { return (c & 31) << 11 | (c & 0x3E0) << 1 | (c >> 10 & 31); }

/* one dot of the game's, z x z in what is shown */
static void dot(uint16_t *d, int line, int z, uint16_t c)
{
  d[0] = c;
  if (z == 2)
    d[1] = d[line] = d[line + 1] = c;
}

/* a window's line where the picture has twice the dots (HIGH-RES 3D): the game's is one of those thick, the upper or left half of its dot, and the other half is
 * what comes next. p: the dot of the line, d: where it goes */
static void thin(uint16_t *d, int line, const uint16_t *p)
{
  const uint16_t *q = p + SIDE + WIDEST + SIDE;
  d[0] = 0xFFDF;
  d[1] = p[1] & OURS ? c565(p[1]) : d[2];
  d[line] = q[0] & OURS ? c565(q[0]) : d[2 * line];
  d[line + 1] = q[0] != LINE ? d[line] : p[1] != LINE ? d[1] : q[1] & OURS ? c565(q[1]) : d[2 * line + 2];                /* (beside a corner q[1] is the other line) */
}

static void put(const uint16_t *src, int pitch, int z, const struct side *s, uint16_t *dst, int *dim)
{
  int line = (s->w + 2 * s->m) * z, x, y, k;
  for (y = 0; y < s->rows; y++) {
    const uint16_t *p = s->px[s->row + y] + SIDE - s->m;
    uint16_t *d = dst + y * z * line;
    for (k = 0; k < z; k++)
      memcpy(d + k * line + s->m * z, src + ((s->row + y) * z + k) * pitch, s->w * z * 2);
    for (x = 0; x < s->w + 2 * s->m; x++) {
      if (x == s->m + 2 && !s->over)                         /* (two of the picture's own at each end) */
        x = s->m + s->w - 2;
      if (p[x] & OURS)
        dot(d + x * z, line, z, c565(p[x]));
    }
  }
  for (y = 0; z == 2 && s->lines && y < s->rows - 1; y++)
    for (x = 0; x < s->w + 2 * s->m - 1; x++)
      if (s->px[s->row + y][SIDE - s->m + x] == LINE)
        thin(dst + (y * line + x) * 2, line, &s->px[s->row + y][SIDE - s->m + x]);
  dim[0] = line;
  dim[1] = s->rows * z;
  dim[2] = s->w * z;
}

/* A film, 320 x 240, with a border on both sides. It comes up softly, 200 ms after the film begins, and goes in the black after it. The logo at the start ends all
 * white: then the sides turn white too. src NULL: black */
#define FILM_W 320
static int film(const uint16_t *src, int pitch, int z, uint16_t *dst, int *dim)
{
  enum { WAIT = 12, RISE = 20 };
  const uint16_t *art = borders == 2 && sotn_border_px ? sotn_border_px : borders ? line_px : NULL;
  int m = margin(FILM_W, ROWS), line, x, y, k, a = film_on - WAIT, white = 0;
  if (m > BORDER_W * 5 / 4)
    m = BORDER_W * 5 / 4;
  if (src && !r32(A_GAMESTATE))                              /* the logo's film: is it white at both edges? */
    for (y = 0, white = 1; y < ROWS * z && white; y += 2)
      white = (src[y * pitch] & src[y * pitch + FILM_W * z - 1] & 0xE71C) == 0xE71C;
  film_white += white ? film_white < 16 : -(film_white > 0);
  if (m < 1 || (!art && !film_white))
    return 0;
  line = (FILM_W + 2 * m) * z;
  a = a < 0 ? 0 : a < RISE ? a * 256 / RISE : 256;
  a = a * a * (768 - 2 * a) >> 16;                           /* how much of the border is there, of 256 */
  for (y = 0; y < ROWS; y++) {
    uint16_t *d = dst + y * z * line;
    for (k = 0; k < z; k++)
      if (src)
        memcpy(d + (k * line) + m * z, src + (y * z + k) * pitch, FILM_W * z * 2);
      else
        memset(d + (k * line) + m * z, 0, FILM_W * z * 2);
    for (x = 0; x < m; x++) {                                /* a column of the border is as broad as one of play: 5/4 of the film's */
      int j = x * 4 / 5, first = 5 - x * 4 % 5, c[3];
      unsigned p = art ? art[y * BORDER_W + j] : 0, q = art && j + 1 < BORDER_W ? art[y * BORDER_W + j + 1] : 0;
      uint16_t o;
      if (first > 4)
        first = 4;
      for (k = 0; k < 3; k++) {
        c[k] = ((int)(p >> 5 * k & 31) * first + (int)(q >> 5 * k & 31) * (4 - first)) * a >> 7;                         /* of 248 */
        c[k] = (c[k] * (16 - film_white) + 252 * film_white) >> 4;
      }
      o = (c[0] & 0xF8) << 8 | (c[1] & 0xFC) << 3 | c[2] >> 3;
      dot(d + (m - 1 - x) * z, line, z, o);
      dot(d + (m + FILM_W + x) * z, line, z, o);
    }
  }
  dim[0] = line;
  dim[1] = ROWS * z;
  dim[2] = FILM_W * z;
  return 1;
}

/* A frame that isn't a wide one of play: the core's picture (w x h, pitch dots to a row, 565) and its sides into dst. dim gets the size of that, and how many of
 * its columns make a 4:3 picture 240 rows high. 1 done; 0 there is nothing to add; -1 the picture before should stay for now */
int sotn_sides_frame(const uint16_t *src, int pitch, int w, int h, uint16_t *dst, int *dim)
{
  int z = h == 2 * ROWS ? 2 : 1, state, b, x, y, black = 1, pick = -1;
  if (!sotn_sides_on || !psxRegs.ptrs.psxM)
    return 0;
  state = r32(A_GAMESTATE);
  for (y = 0; y < h && black; y++)
    for (x = 0; x < w && black; x++)
      black = !src[y * pitch + x];
  if (w == FILM_W * z && h == ROWS * z && state != 2 && sotn_gpu_status() & 1 << 21) {         /* 24 bits a dot: a film, and not the white words on black before one */
    film_on += (film_on || !black) && film_on < 1000;
    was_play = held = 0;
    return filled = film(src, pitch, z, dst, dim);
  }
  for (b = 0; b < 2 && h == ROWS * z; b++)
    if (side[b].made && side[b].w * z == w && side[b].x == sotn_gpu_dispx() && side[b].y == sotn_gpu_dispy())
      pick = b;
  if (pick >= 0 && (side[pick].known || !was_play || held >= HOLD)) {
    put(src, pitch, z, &side[pick], dst, dim);
    if (black)                                               /* cleared since that list (one frame, as the START menu closes): then nothing is left beside it either */
      memset(dst, 0, (size_t)dim[0] * dim[1] * sizeof(*dst));
    film_on = film_white = was_play = held = 0;
    return filled = 1;
  }
  if (black && film_on && !film_white) {                     /* the black after a film: the border goes out in it (white sides turn black with the picture) */
    film_on = film_on > 34 ? 32 : film_on - 2;
    if (film_on > 12)
      return film(NULL, 0, 1, dst, dim);
  }
  film_on = film_white = 0;
  if (black || held >= HOLD || !(filled || state == 2)) {
    was_play = filled = held = 0;
    return 0;
  }
  held++;
  return -1;
}

/* for the diagnostics report: which buffers have sides (1, 2) and which borders are there (4 out of the game's graphics, 8 the line); m: columns a side */
int sotn_sides_info(int *m)
{
  int b, n = 0;
  *m = 0;
  for (b = 0; b < 2; b++)
    if (side[b].made) {
      n |= 1 << b;
      *m = side[b].m;
    }
  return n | (sotn_border_px ? 4 : 0) | (line_px ? 8 : 0);
}
