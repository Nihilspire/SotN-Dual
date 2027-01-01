/*
 * Symphony of the Night Dual (0.28): the backdrops carried on to the wide picture's edges.
 *
 * The game lays its skies, seas, clouds, far trees and shelves only as far as its own 256 columns need them. So at 16:9 many of them
 * stopped at column 0 or 255, and a flat strip stood beside them. As a frame's display list begins, before any of it is drawn, this looks the
 * list through in RAM and makes the pieces that are missing. sotn_ws.c puts each in its place in the list, into the wide copy only and there
 * only into the strip beside the game's own columns: those, and VRAM, stay as they are. (But where the game lets a row begin a step inside its
 * picture, as it does for a frame when the camera runs, or with columns that have nothing in them, the wide copy has that closed too.)
 *
 *   row()     Most backdrops are one piece laid again and again. Two or more pieces of a slot that differ in nothing but where they stand, at
 *             even steps, with no gap, right across the picture: the step says where the next one goes, at either end. So with a picture and
 *             its mirror image by turns (Cerberus' wall of fire).
 *   again()   Others stand at uneven steps, but the whole pattern comes again after so many columns: the trees at the Entrance's windows, the thin
 *             falls and the hanging columns in the caverns. What stands a pattern further on says what is missing.
 * What isn't laid so is worked out as the game does it, from the tables and numbers it has in RAM (sotn-decomp src/st):
 *   sky()     the Outer Walls' sky, clouds, land and rain, which end at columns 0 and 255 (no1/unk_36490.c, rno1/e_weather.c);
 *   shelves() the far bookshelves at the Libraries' windows: all sixteen are worked out, those outside the picture hidden (lib/e_library_bg.c),
 *             and shadows() of the tall ones before them;
 *   clouds()  the ones in perspective: Royal Chapel, Castle Keep, Final Stage (e_clouds.h, e_clouds_keep.h, st0/3AB08.c);
 *   caverns() the caverns' far wall, their water and the line it ends with, which the game cuts itself 16 columns beside its picture, and the falls
 *             before everything in one of the rooms; the water in Scylla's rooms too (0.36), an area of their own with the caverns' code in it;
 *   slope()   the plain dark slope behind the chapels' towers, and windows(), the tall ones nearest to us in the chapels' nave;
 *   walkway() the stones before the walkways outside those towers, which end with the tiles behind them (0.41; the tiles: sotn_ws.c, tower_doors);
 *   forest()  the pines he runs through as the game begins: a tree is made inside the wide picture, and gone before it is out of it.
 * A tile layer that ends with the game's picture is side_layer's (sotn_ws.c).
 * Test: tests/effects_pass/ep_backs.py. Addresses: SLUS-00067 (USA).
 */
#include <string.h>
#include <stdlib.h>
#include "psxcommon.h"
#include "r3000a.h"
#include "gte_divider.h"
#include "sotn_ws.h"

#define A_CLUTIDS  0x8003C104u
#define A_TILEMAP  0x80073084u
#define A_ENTITIES 0x800733D8u
#define ENTITY     0xBC
#define A_PRIMS    0x80086FECu        /* g_PrimBuf */
#define PRIM       0x34
#define A_STAGE    0x800974A0u
#define A_TIMER    0x8003C8C4u        /* g_GameTimer */
#define A_SHAKE    0x8006C39Cu        /* how far the screen's shake has everything moved in this frame, right and down: the game adds it as it makes the packets */
#define A_WENT     0x801375ACu        /* the room's scroll x and y before the camera moved in this frame, then what was added to the things' x and y for it */
#define OT_SIZE    0x800              /* the ordering table's 0x200 slots, 0x474 into the buffer; RenderTilemap's sprites 0x117F4 to 0x13FF4 */
#define TILES_AT   (0x117F4 - 0x474)
#define TILES_END  (0x13FF4 - 0x474)
#define FRONT      0x1EE              /* from here on the HUD and what lies over everything: no backdrop */

static uint8_t *R(uint32_t a) { return (uint8_t *)psxRegs.ptrs.psxM + (a & 0x1FFFFF); }
static uint32_t r32(uint32_t a) { uint32_t v; memcpy(&v, R(a), 4); return v; }
static uint16_t r16(uint32_t a) { uint16_t v; memcpy(&v, R(a), 2); return v; }
static int rs16(uint32_t a) { return (int16_t)r16(a); }
static int r8(uint32_t a) { return *R(a); }
/* How far the camera went in this frame, right or down. The things lay their pieces first, then it moves, and the things with it: RAM is that much ahead of the
 * list. Pieces with 2 in their drawMode are then moved too, before the list is made of them: those lie where the room's scroll now says. While the game stands still,
 * at a door say, the numbers are left from before and don't agree: then nothing was moved. */
static int went(int down)
{
  uint32_t s = rs16(A_TILEMAP + 0x0A + 4 * down) - r32(A_WENT + 4 * down);
  return s == 0 - r32(A_WENT + 8 + 4 * down) && s + 0x7FFF < 0xFFFF ? (int32_t)s : 0;
}
/* the room's scroll as the things had it, laying their pieces */
static int scroll(int down) { return rs16(A_TILEMAP + 0x0A + 4 * down) - went(down); }
/* the screen's shake: 6 pixels at most. What can't be one, while the game is being loaded say, is none */
static int shake(int down)
{
  uint32_t s = r32(A_SHAKE + 4 * down);
  return s + 64 <= 128 ? (int32_t)s : 0;
}

/* ---- what is to be added ---- */
#define ADDS  160
#define WORDS 6144
static struct sotn_back adds[ADDS];
static int add_seq[ADDS], nadds, nwords, m, shake_x, shake_y;
static int left, right;                /* the strips are -m to left - 1 and right to 256 + m - 1: 0 and 256, but the shake takes the game's own picture up to 3 columns out of them */
static uint32_t words[WORDS], stage;
/* the packet a slot begins with, the one that comes after the slot, and their places in the list. A slot with nothing in it isn't in the list: both are what comes
 * after it */
static struct place { uint32_t at; int seq; } starts[0x200], ends[0x200];
static int in_slot;                    /* where what is added now lies */

/* n words more to be drawn before the packet `at`, the seq-th of the list, into the picture's columns lo to hi - 1 */
static void add(int seq, uint32_t at, int lo, int hi, const uint32_t *w, int n)
{
  int i;
  if (n <= 0 || lo >= hi || nadds >= ADDS || nwords + n > WORDS)
    return;
  for (i = nadds++; i > 0 && add_seq[i - 1] > seq; i--) {
    adds[i] = adds[i - 1];
    add_seq[i] = add_seq[i - 1];
  }
  add_seq[i] = seq;
  adds[i].at = at;
  adds[i].lo = lo;
  adds[i].hi = hi;
  adds[i].slot = in_slot;
  adds[i].w = words + nwords;
  adds[i].n = n;
  memcpy(words + nwords, w, n * 4);
  nwords += n;
}
/* before all the game has in a slot, or after it */
static void add_by(const struct place *p, int slot, int lo, int hi, const uint32_t *w, int n)
{
  in_slot = slot;
  if (p[slot].seq >= 0)
    add(p[slot].seq, p[slot].at, lo, hi, w, n);
}
#define add_first(slot, ...) add_by(starts, slot, __VA_ARGS__)
#define add_last(slot, ...)  add_by(ends, slot, __VA_ARGS__)

/* the next living thing after e with this update function that has primitives (e 0: the first), or 0 */
static uint32_t next_thing(uint32_t e, uint32_t code)
{
  for (e = e ? e + ENTITY : A_ENTITIES + ENTITY * 64; e < A_ENTITIES + ENTITY * 256; e += ENTITY)
    if (r32(e + 0x28) == code && (r32(e + 0x34) & 0x800000) && r32(e + 0x64) < 0x600)
      return e;
  return 0;
}
static uint32_t thing(uint32_t code) { return next_thing(0, code); }

/* a new x for a packet's corner */
static uint32_t at_x(uint32_t xy, int x) { return (xy & 0xFFFF0000u) | (uint16_t)x; }
/* a corner of something the game's numbers give, and one of a primitive's (its x and y at p) */
static uint32_t point(int x, int y) { return (uint32_t)(uint16_t)(y + shake_y) << 16 | (uint16_t)(x + shake_x); }
static uint32_t corner(uint32_t p) { return point(rs16(p), rs16(p + 2)); }

/* ---- the rows ---- */
#define PIECES 256
#define MORE   64
static struct piece {
  uint32_t at, next;                   /* the packet, and the one after it */
  int seq, len, step, x[4];            /* step: words from one corner's place to the next; x: top left, top right, bottom left, bottom right */
  uint32_t key[12];                    /* all it is but its x's */
} pieces[PIECES];
static int npieces;

/* a textured quad or sprite, or a plain quad. Bytes the console doesn't look at hold anything, and so does the colour of a raw texture. */
static int parse(struct piece *p, uint32_t at, int len, uint32_t e1)
{
  uint32_t w[12];
  int i, c, tex, gouraud;
  if (len < 4 || len > 12)
    return 0;
  for (i = 0; i < len; i++)
    w[i] = r32(at + 4 + 4 * i);
  c = w[0] >> 24;
  tex = c >> 2 & 1;
  gouraud = c >> 4 & 1;
  memset(p->key, 0, sizeof p->key);
  p->key[0] = c;
  p->len = len;
  if (c >> 2 == 0x64 >> 2 && len == 4) {
    p->step = 0;
    p->x[0] = p->x[2] = (int16_t)w[1];
    p->x[1] = p->x[3] = (int16_t)w[1] + (w[3] & 0x3FF);
    p->key[1] = w[1] >> 16;
    p->key[2] = w[2];
    p->key[3] = w[3];
    p->key[4] = c & 1 ? 0 : w[0] & 0xFFFFFF;
    p->key[11] = e1;
    return 1;
  }
  p->step = 1 + tex + gouraud;
  if (c >> 5 != 1 || !(c & 8) || len != 4 * p->step + !gouraud)
    return 0;
  for (i = 0; i < 4; i++) {
    uint32_t xy = w[1 + i * p->step];
    p->x[i] = (int16_t)xy;
    p->key[1 + i] = xy >> 16 | (tex ? w[2 + i * p->step] << 16 : 0);
    if (!(tex && (c & 1)) && (gouraud || !i))
      p->key[5 + i] = w[i * p->step] & 0xFFFFFF;
  }
  if (tex) {
    p->key[9] = w[2] >> 16;
    p->key[10] = w[2 + p->step] >> 16;
  } else
    p->key[11] = e1;
  return 1;
}

/* pieces alike but for where they stand, in the list's order: if they run right across the picture at even steps, what comes next at each end.
 * turns: every second one is alike. That is only Cerberus' fire, and with open rooms the wide edge can lie outside his cave: it doesn't burn there */
static void row(struct piece *const *q, int n, int turns)
{
  int rtl = q[0]->x[0] > q[n - 1]->x[0], joined = 1, i, c, side, k, step = went(0), l, r;
  const struct piece *L = q[rtl ? n - 1 : 0], *E = q[rtl ? 0 : n - 1];
  int far[4];                                      /* from the first to the last, corner by corner: in perspective the near edge has longer steps than the far one */
  for (c = 0; c < 4; c++)
    far[c] = E->x[c] - L->x[c];
  if (far[0] <= 0 || far[2] <= 0 || L->x[1] <= L->x[0] || L->x[3] <= L->x[2])
    return;
  for (i = 0; i < n; i++) {
    const struct piece *p = q[rtl ? n - 1 - i : i], *o = i ? q[rtl ? n - i : i - 1] : NULL;
    for (c = 0; c < 4; c++)
      if (abs((p->x[c] - L->x[c]) * (n - 1) - far[c] * i) > n - 1)      /* more than a column off */
        return;
    joined &= !o || (p->x[0] == o->x[1] && p->x[2] == o->x[3]);
  }
  if (!joined && (turns || far[0] > (L->x[1] - L->x[0]) * (n - 1) || far[2] > (L->x[3] - L->x[2]) * (n - 1)))
    return;                                        /* gaps: lamps, pillars, spikes; what stands further on is there already, or is not */
  l = L->x[0] > L->x[2] ? L->x[0] : L->x[2];
  r = E->x[1] < E->x[3] ? E->x[1] : E->x[3];
  if (l > shake_x + (step < 0 ? -step : 0) || r < 255 + shake_x - (step > 0 ? step : 0))      /* some rows are moved with the camera once they are laid */
    return;
  for (side = 0; side < 2; side++) {
    static uint32_t w[MORE * 12];
    const struct piece *e = side ? E : L, *odd = !turns ? e : q[e == q[0] ? 1 : n - 2];
    int last = e == q[n - 1], prev[4], x[4], in = 0;
    memcpy(prev, e->x, sizeof prev);
    for (k = 1; k <= MORE; k++) {
      uint32_t *o = w + (last ? k - 1 : MORE - k) * 12;
      for (c = 0; c < 4; c++) {
        int t = (2 * far[c] * k + n - 1) / (2 * (n - 1));
        x[c] = side ? e->x[c] + t : e->x[c] - t;
      }
      if (joined) {
        x[side ? 0 : 1] = prev[side ? 1 : 0];
        x[side ? 2 : 3] = prev[side ? 3 : 2];
      }
      if (side ? (x[0] < x[2] ? x[0] : x[2]) >= 256 + m : (x[1] > x[3] ? x[1] : x[3]) <= -m)
        break;
      if (k == 1)                                  /* how far into the picture it goes on: where pieces lap over each other, their edges can have nothing in them */
        in = side ? x[0] < x[2] ? x[0] : x[2] : x[1] > x[3] ? x[1] : x[3];
      for (i = 0; i < e->len; i++)
        o[i] = r32((k & 1 ? odd : e)->at + 4 + 4 * i);
      if (!e->step)
        o[1] = at_x(o[1], x[0]);
      else
        for (c = 0; c < 4; c++)
          o[1 + c * e->step] = at_x(o[1 + c * e->step], x[c]);
      memcpy(prev, x, sizeof prev);
    }
    if (--k > 0) {                                 /* close up: a packet can be shorter than 12 words */
      uint32_t *o = w + (last ? 0 : MORE - k) * 12;
      int lo = side ? in < 256 ? in : 256 : -m, hi = side ? 256 + m : in > 0 ? in : 0, room = -rs16(A_TILEMAP + 0x0A);
      if (turns && lo < room)
        lo = room;
      room += r32(A_TILEMAP + 0x20) * 256;
      if (turns && hi > room)
        hi = room;
      for (i = 1; i < k; i++)
        memmove(o + i * e->len, o + i * 12, e->len * 4);
      add(e->seq + last, last ? e->next : e->at, lo, hi, o, k * e->len);
    }
  }
}

/* the same picture at the same height, but other columns of it: its mirror image, say */
static int turned(const struct piece *a, const struct piece *b)
{
  int i, u = 0;
  for (i = 0; i < 12; i++) {
    uint32_t d = a->key[i] ^ b->key[i], at_u = i >= 1 && i <= 4 ? 0x00FF0000u : 0;
    if (d & ~at_u)
      return 0;
    u |= !!d;
  }
  return u && a->step && (a->key[0] & 4);
}

/* a piece once more, d columns further on, into the picture's columns lo to hi - 1, drawn before the packet `at` */
static void copy(const struct piece *p, int d, int lo, int hi, int seq, uint32_t at)
{
  uint32_t w[12];
  int i;
  for (i = 0; i < p->len; i++)
    w[i] = r32(p->at + 4 + 4 * i);
  for (i = 0; i < (p->step ? 4 : 1); i++)
    w[1 + i * p->step] = at_x(w[1 + i * p->step], p->x[i] + d);
  add(seq, at, lo, hi, w, p->len);
}

/* the slot's quads out of this page make a pattern that comes again every so many columns. They lie over each other, from right to left or the other way: what comes
 * further on lies under all the game has there, or over it. */
static void again(int columns, uint32_t page)
{
  const struct piece *L = pieces, *E = pieces + npieces - 1;
  int side, i, j, d;
  for (side = 0; side < 2; side++)
    for (i = 0, d = side ? columns : -columns; i < npieces; i++) {
      const struct piece *p = &pieces[i];
      int l = (p->x[0] < p->x[1] ? p->x[0] : p->x[1]) + d, r = (p->x[0] < p->x[1] ? p->x[1] : p->x[0]) + d;
      if ((p->key[0] & ~2u) != 0x3D || p->key[10] != page || (side ? l >= 256 + m || r <= 256 : l >= 0 || r <= -m))
        continue;
      for (j = 0; j < npieces; j++)
        if (pieces[j].x[0] == p->x[0] + d && !memcmp(pieces[j].key, p->key, sizeof p->key))
          break;
      if (j < npieces)                             /* the game has it */
        continue;
      if (side == (L->x[0] > E->x[0]))
        copy(p, d, side ? right : -m, side ? 256 + m : left, L->seq, L->at);
      else
        copy(p, d, side ? right : -m, side ? 256 + m : left, E->seq + 1, E->next);
    }
}

/* The castle's wall beside the gate, as he comes to it for the first time: 71 columns of it, the battlements 16 apart. The widest pictures see past its end. */
static void gate(void)
{
  int i;
  for (i = 0; i < npieces; i++) {
    const struct piece *p = &pieces[i];
    if (p->x[1] - p->x[0] == 71 && p->key[10] == 0x0F && p->x[1] - shake_x >= 256)
      copy(p, 64, p->x[1], 256 + m, p->seq + 1, p->next);
  }
}

/* The stones of the wall outside the doors of the chapels' towers (0.41; sotn-decomp st/e_castle_walls.h, EntityCastleWall1): a picture before the walkway, its windows holes in it, laid in two pieces from the
 * tower outwards. The second is the first without its first 16 columns, so the wall comes again every 64: it goes on with the second once more. x[1] is a piece's outer end, whichever way it goes. */
static void walkway(void)
{
  int i;
  for (i = 0; i < npieces; i++) {
    const struct piece *p = &pieces[i];
    int d = p->x[1] - p->x[0], end = p->x[1] - shake_x;
    if (abs(d) == 64 && p->key[10] == 0x0F && p->key[1] >> 24 == 67 && p->key[3] >> 24 == 163         /* its page, its rows there */
      && (d < 0 ? end <= SOTN_WALL_IN : end >= 256 - SOTN_WALL_IN))
      copy(p, d, d < 0 ? -m : p->x[1], d < 0 ? p->x[1] : 256 + m, p->seq + 1, p->next);
  }
}

static void rows(int slot)
{
  static uint8_t done[PIECES];
  struct piece *q[PIECES];
  int i, j, n;
  in_slot = slot;
  if ((stage == 0x06 || stage == 0x26) && slot == 0xA0)
    walkway();
  if ((stage == 0x07 || stage == 0x27 || stage == 0x41) && slot >= 0x5C && slot <= 0x5E && npieces
    && thing(stage == 0x07 ? 0x801B32A8u : stage == 0x27 ? 0x801B0F50u : 0x801B8A74u))
    again(slot == 0x5C ? 208 : slot == 0x5D ? 160 : 128, 0x0F);          /* Castle Entrance: two rows of trees and one of bushes behind the windows */
  if (stage == 0x41 && slot == 0x40)
    gate();
  if ((stage == 0x09 || stage == 0x29) && (slot == 0x1A || slot == 0x1C) && npieces)
    again(256, slot == 0x1A ? 0x6E : 0x0E);        /* Underground Caverns: the thin falls and the hanging columns before the far wall */
  memset(done, 0, npieces);
  for (i = 0; i < npieces; i++) {
    if (done[i])
      continue;
    q[0] = &pieces[i];
    for (j = i + 1, n = 1; j < npieces; j++)
      if (!done[j] && !memcmp(pieces[i].key, pieces[j].key, sizeof pieces[i].key)) {
        done[j] = 1;
        q[n++] = &pieces[j];
      }
    if (n > 1)
      row(q, n, 0);
  }
  for (i = 0; i + 2 < npieces; i += n > 2 ? n : 1) {
    for (n = 0; n < 2; n++)
      q[n] = &pieces[i + n];
    if (!turned(q[0], q[1]))
      continue;
    for (; i + n < npieces && !memcmp(pieces[i + n].key, q[n - 2]->key, sizeof q[0]->key); n++)
      q[n] = &pieces[i + n];
    if (n > 2)
      row(q, n, 1);
  }
  npieces = 0;
}

/* ---- the things that draw a backdrop in a way of their own ---- */

static uint32_t first_prim(uint32_t e) { return A_PRIMS + PRIM * r32(e + 0x64); }
static uint32_t next_prim(uint32_t p) { p = r32(p); return p >= A_PRIMS && p < A_PRIMS + PRIM * 0x600 ? p : 0; }
#define HIDDEN(p) (r16((p) + 0x32) & 8)
#define WITH_CAMERA 0x08000000        /* a thing's flag: it stands in the room, and moves in the picture as the camera does */
static uint32_t palette(int id) { return (uint32_t)r16(A_CLUTIDS + 2 * id) << 16; }

/* one of its primitives as the game sends it: 12 words, a textured quad */
static void gt4(uint32_t *o, int cmd, uint32_t p)
{
  int i;
  for (i = 0; i < 4; i++, p += 12) {
    o[3 * i] = r32(p + 4) & 0xFFFFFF;
    o[3 * i + 1] = corner(p + 8);
    o[3 * i + 2] = r16(p + 12);
  }
  p -= 4 * 12;
  o[0] |= (uint32_t)cmd << 24;
  o[2] |= palette(r16(p + 14) & 0x3FF);
  o[5] |= (uint32_t)r16(p + 26) << 16;
}
static void set_x(uint32_t *o, int x0, int x1, int x2, int x3)
{
  o[1] = at_x(o[1], x0);
  o[4] = at_x(o[4], x1);
  o[7] = at_x(o[7], x2);
  o[10] = at_x(o[10], x3);
}
static void set_u(uint32_t *o, int l, int r)
{
  int i;
  for (i = 0; i < 4; i++)
    o[3 * i + 2] = (o[3 * i + 2] & ~0xFFu) | (i & 1 ? r : l);
}

/* The Outer Walls. The sky's primitives: 0 the gradient, 1 the band under it (not on a clear night), 2 and 3 the land, 4 the moon, then thirteen
 * rows of cloud, three pieces each, each row moved to and fro on its own. In the reverse castle the clouds are whole and row() sees to them. */
#define A_REGION  0x80180ED4u          /* where the sky is open, by the thing's params: from x on, and a window of 32 columns */
#define A_WEATHER 0x80180EECu          /* 0 rain, 1 a clear night, 2 fog */
#define A_WAVE    0x801D635Cu
static void sky_part(int lo, int hi, const uint32_t *p, int band, int cloudy)
{
  uint32_t w[13 * 4 * 12];
  int i, n, x;
  if (lo >= hi)
    return;
  gt4(w, 0x3D, p[0]);
  set_x(w, lo, hi, lo, hi);
  x = hi < 128 ? w[2] & 0xFF : (w[5] & 0xFF) - 1;  /* it goes from top to bottom, and is the same all along: its first or its last column */
  set_u(w, x, x);
  if (band) {
    uint32_t *o = w + 12;
    for (i = 0; i < 4; i++) {
      o[2 * i] = r32(p[1] + 4 + 12 * i) & 0xFFFFFF;
      o[2 * i + 1] = at_x(corner(p[1] + 8 + 12 * i), i & 1 ? hi : lo);
    }
    o[0] |= 0x38000000u;
  }
  add_first(0x40, lo, hi, w, band ? 20 : 12);
  for (n = 0, x = ((lo - shake_x) & ~127) + shake_x; x < hi; x += 128, n += 12) {
    gt4(w + n, 0x3D, p[2]);
    set_x(w + n, x, x + 128, x, x + 128);
    set_u(w + n, 0, 0x7F);
  }
  add_first(0x42, lo, hi, w, n);
  for (n = i = 0; cloudy && i < 13; i++) {
    int a = rs16(A_WAVE + 2 * i) + shake_x, b = rs16(A_WAVE + 2 * i + 2) + shake_x;
    for (x = 0x6F + 2 * 127; x >= -0x10 - 127; x -= 127)
      if (x - 8 < hi && x + 128 + 8 > lo && n + 12 <= (int)(sizeof w / 4)) {
        gt4(w + n, 0x3D, p[5 + i]);
        set_x(w + n, a + x, a + x + 128, b + x, b + x + 128);
        set_u(w + n, 0x80, 0xFF);
        n += 12;
      }
  }
  add_first(0x46, lo, hi, w, n);
}

/* the rain: 128 lines, every fourth one drawn in a frame, hidden where the picture ends */
static void rain(int lo, int hi)
{
  uint32_t w[32 * 4], e = thing(0x801B7188u), p;
  int i, n = 0, turn = r32(A_TIMER) & 3;
  if (!e || lo >= hi)
    return;
  for (i = 0, p = first_prim(e); p && i < 128; p = next_prim(p), i++) {
    int x0 = rs16(p + 8) + shake_x, x1 = rs16(p + 0x14) + shake_x;
    if ((i & 3) == turn && HIDDEN(p) && (x0 > x1 ? x0 : x1) >= lo && (x0 < x1 ? x0 : x1) < hi && n + 4 <= 32 * 4) {
      w[n++] = (r32(p + 4) & 0xFFFFFF) | 0x50000000u;
      w[n++] = corner(p + 8);
      w[n++] = r32(p + 0x10) & 0xFFFFFF;
      w[n++] = corner(p + 0x14);
    }
  }
  add_first(0x48, lo, hi, w, n);
}

static void sky(void)
{
  int inv = stage == 0x21, i, weather, x0, x1, sx = scroll(0), sy = scroll(1), id;
  uint32_t e = thing(inv ? 0x801A68ACu : 0x801B6490u), p[18];
  if (!e)
    return;
  for (i = 0, p[0] = first_prim(e); i < 4; i++)    /* in fog there are no more than these five */
    if (!(p[i + 1] = next_prim(p[i])))
      return;
  if (inv) {
    sky_part(-m, left, p, !HIDDEN(p[1]), 0);
    sky_part(right - 1, 256 + m, p, !HIDDEN(p[1]), 0);
    return;
  }
  id = r16(e + 0x30);
  weather = r32(A_WEATHER);
  if (id > 5)
    return;
  for (i = 4; i < 17 && weather != 2; i++)
    if (!(p[i + 1] = next_prim(p[i])))
      return;
  x0 = rs16(A_REGION + 4 * id) - sx + shake_x;
  x1 = rs16(A_REGION + 4 * id + 2) - sx + shake_x;
  if (id == 4) {
    x0 += (sy < 0x260 ? 0x50 : 0) + (sy < 0x80 ? 0x10 : 0);
    if (sy > 0x190)
      x1 = 0x7000;
  }
  if (id == 2 && sy > 0x1B0) {
    x0 -= 0x210;
    x1 = 0x7000;
  }
  for (i = 0; i < 2; i++) {                        /* the strip on the left, on the right: the open part, or the window */
    int from = i ? right - 1 : -m, to = i ? 256 + m : left, lo = x0 > from ? x0 : from, hi = to;
    if (lo >= hi) {
      lo = x1 > from ? x1 : from;
      hi = x1 + 32 < to ? x1 + 32 : to;
    }
    sky_part(lo, hi, p, weather != 1, weather != 2);
    if (!weather)
      rain(lo, hi);
  }
}

/* The Libraries' far shelves, four rows of four: what the game has hidden beside its picture. */
static void shelves(uint32_t code)
{
  uint32_t e = thing(code), p, w[2][16 * 12];
  int n[2] = { 0, 0 }, i;
  if (!e)
    return;
  for (i = 0, p = first_prim(e); p && i < 16; p = next_prim(p), i++) {
    int l = rs16(p + 8), r = rs16(p + 0x14), side = l >= 256;
    if (!HIDDEN(p) || r <= l || (side ? l + shake_x >= 256 + m : r > 0 || r + shake_x <= -m) || rs16(p + 0x22) <= 0 || rs16(p + 0x0A) > 0x100)
      continue;
    gt4(w[side] + n[side], 0x3C, p);
    n[side] += 12;
  }
  add_first(0x20, -m, left, w[0], n[0]);
  add_first(0x20, right, 256 + m, w[1], n[1]);
}

/* The clouds in perspective: layers above or below, eight rows of pieces 256 wide into the distance, which kind of piece where in a table
 * of 8 x 8 that repeats. The game goes along each row to either side until a piece's far edge is out of its picture. */
static const struct cloud {
  uint8_t stage, layers;
  int16_t screen, ahead, depth, near;  /* how far off the screen is, the row straight ahead, how deep a row of pieces is, where the first begins */
  uint32_t code, table, uv;            /* the thing's update function, its layers (their kinds, how high, their slot), each kind's place in the page */
  int32_t light, fade[3];              /* a piece's red, green and blue: this less so much for each step into the distance, 20.12 */
} cloud[] = {
  { 0x06, 3, 256, 160, 0x100, 0x1C0, 0x801D8AE8u, 0x80182544u, 0x8018242Cu, 0x80000, { 0xA0, 0xB0, 0x80 } },      /* Royal Chapel */
  { 0x19, 3, 256, 160, 0x100, 0x1C0, 0x801B2D14u, 0x80181A04u, 0x801818ECu, 0x80000, { 0xA0, 0xB0, 0x80 } },      /* its tower with the Hippogryph */
  { 0x26, 3, 256, 96, 0x100, 0x1C0, 0x801C6FE4u, 0x80181CF0u, 0x80181BD8u, 0x80000, { 0xA0, 0xB0, 0x80 } },       /* Anti-Chapel */
  { 0x3B, 3, 256, 96, 0x100, 0x1C0, 0x8019F2F8u, 0x801813F4u, 0x801812DCu, 0x80000, { 0xA0, 0xB0, 0x80 } },       /* its tower with Medusa */
  { 0x0B, 2, 320, 160, 0xE0, 0x240, 0x801BABF8u, 0x80181CE4u, 0x80181BFCu, 0xF0000, { 0x1DB, 0x200, 0x192 } },    /* Castle Keep */
  { 0x2B, 2, 320, 160, 0xE0, 0x240, 0x801AF858u, 0x8018169Cu, 0x801815B4u, 0xF0000, { 0x1DB, 0x200, 0x192 } },    /* Reverse Keep */
  { 0x1F, 2, 256, 160, 0x100, 0x1C0, 0x801BAB08u, 0x8018216Cu, 0x80182084u, 0xF0000, { 0x1A0, 0x1C0, 0x160 } },   /* Final Stage: Bloodlines */
};
/* the GTE's: a point v off the middle o, by the quotient q */
static int seen(int o, int v, uint32_t q)
{
  int64_t s = (((int64_t)o << 16) + (int64_t)v * q) >> 16;
  return s < -1024 ? -1024 : s > 1023 ? 1023 : (int)s;
}
static uint32_t cloud_colour(const struct cloud *c, int d)
{
  return (uint8_t)((c->light - c->fade[0] * d) >> 12) | (uint8_t)((c->light - c->fade[1] * d) >> 12) << 8
    | (uint32_t)(uint8_t)((c->light - c->fade[2] * d) >> 12) << 16;
}
/* the pieces of a layer that reach into the columns lo to hi - 1 and that the game leaves out (all: those it draws, for the test) */
static int cloud_layer(const struct cloud *c, uint32_t e, int layer, int lo, int hi, int all, uint32_t *w, int max)
{
  uint32_t t = c->table + 8 * layer, kinds = r32(t), p = first_prim(e);
  int high = rs16(t + 4), sy = scroll(1), go = r16(e + 0x8A + 8 * layer), n = 0, r, k, i, x[4];
  int px = (rs16(e + 2) + (r32(e + 0x34) & WITH_CAMERA ? went(0) : 0) + rs16(e + 0x86 + 8 * layer)) % 0x800, thin = c->light != 0x80000, turn = 0;
  if (c->stage == 0x0B || c->stage == 0x2B)
    high += (0x340 - sy) >> 3;
  if (c->stage == 0x1F)
    high += 0x40 - sy / 4;
  if (thin)                                        /* two palettes, frame by frame: the one its pieces have now */
    for (i = 0; p && i < 0x70; p = next_prim(p), i++)
      if (!HIDDEN(p) && r16(p + 14) >= 0x48 && r16(p + 14) <= 0x4B) {
        turn = r16(p + 14) & 1;
        break;
      }
  for (r = 0; r < 8; r++) {
    int d = r * c->depth - go % c->depth;
    uint32_t q0 = DIVIDE(c->screen, d + c->near), q1 = DIVIDE(c->screen, d + c->near + c->depth);
    int y0 = seen(c->ahead, high, q0), y1 = seen(c->ahead, high, q1);
    if (y1 < 0)
      continue;
    for (k = -16; k < 16; k++) {
      int kind = r8(kinds + (r + go / c->depth) % 8 * 8 + (k & 7)), at = px + 256 * k, own, a, b;
      uint32_t uv = c->uv + 8 * kind, *o = w + n;
      if (!kind || kind > 8 || n + 12 > max)
        continue;
      for (i = 0; i < 4; i++)
        x[i] = seen(128, i & 1 ? at + 128 : at - 128, i & 2 ? q1 : q0);
      own = x[3] >= 0 && x[2] <= 256;
      a = (x[0] < x[2] ? x[0] : x[2]) + shake_x;
      b = (x[1] > x[3] ? x[1] : x[3]) + shake_x;
      if (own != all || a >= hi || b <= lo)
        continue;
      for (i = 0; i < 4; i++) {
        o[3 * i] = cloud_colour(c, i & 2 ? d + c->depth : d);
        o[3 * i + 1] = point(x[i], i & 2 ? y1 : y0);
        o[3 * i + 2] = r16(uv + 2 * i);
      }
      o[0] |= thin ? 0x3E000000u : 0x3C000000u;
      o[2] |= palette(thin ? turn + (kind < 5 ? 0x4A : 0x48) : r16(first_prim(e) + 14) & 0x3FF);
      o[5] |= 0x000F0000u;
      n += 12;
    }
  }
  return n;
}
static void clouds(const struct cloud *c, uint32_t e)
{
  static uint32_t w[128 * 12];
  int i, slot;
  for (i = 0; i < c->layers; i++) {
    if (c->ahead == 96 && i == 2 && r16(e + 0x30))
      break;
    slot = r16(c->table + 8 * i + 6);
    if (slot >= FRONT || r32(c->table + 8 * i) >> 21 != 0x80000000u >> 21)
      break;
    add_first(slot, -m, left, w, cloud_layer(c, e, i, -m, left, 0, w, sizeof w / 4));
    add_first(slot, right, 256 + m, w, cloud_layer(c, e, i, right, 256 + m, 0, w, sizeof w / 4));
  }
}

/* The Underground Caverns and the Reverse Caverns. Their far wall, the water and the line it ends with are rectangles in the room, out of tables. The game lays what
 * lies between 16 columns before its picture and 16 after it; these lay any columns, from to to - 1 (as the game counts: before the screen's shake, and before the
 * camera's step, which moves the water and its line but not the others). */
#define CUT 16
#define OWN(l, r) ((l) <= 256 + CUT && (r) > -CUT)         /* the game lays something of it */
#define A_TICKS 0x8003C998u
static const struct cave {
  uint8_t stage, slot;                             /* the water's; the line it ends with is in the next one */
  uint32_t wall, walls, brick, line, lines, foam, water, pools, tint, fall, falls;    /* each one's update function (0: there is none), its table; where its picture is in the page, its colour */
} cave[] = {
  { 0x09, 0x9D, 0x801C1844u, 0x8018133Cu, 0x80181140u, 0x801C12B0u, 0x80181150u, 0x8018112Cu, 0x801C15F8u, 0x8018124Cu, 0x201000, 0x801C3FB0u, 0x80181570u },
  { 0x29, 0x9D, 0x801C5364u, 0x80181280u, 0x80181084u, 0x801C4DD0u, 0x80181094u, 0x80181070u, 0x801C5118u, 0x80181190u, 0x180810, 0x801C7A3Cu, 0x801814BCu },
  { 0x1B, 0x9B, 0, 0, 0, 0x8019D1D4u, 0x80180830u, 0x8018080Cu, 0x8019D51Cu, 0x8018092Cu, 0x201000, 0, 0 },       /* Scylla */
};
/* a textured quad, 12 words: all but its x's and u's */
static void quad(uint32_t *o, uint32_t cmd, uint32_t rgb, int y0, int y1, int v0, int v1, int pal, uint32_t page)
{
  int i;
  for (i = 0; i < 4; i++) {
    o[3 * i] = rgb;
    o[3 * i + 1] = point(0, i & 2 ? y1 : y0);
    o[3 * i + 2] = (uint32_t)(i & 2 ? v1 : v0) << 8;
  }
  o[0] |= cmd << 24;
  o[2] |= palette(pal);
  o[5] |= page << 16;
}
/* that quad again and again from x on: the picture is 126 columns wide, begins at u, and its column `at` comes first */
static int lay(uint32_t *w, int most, const uint32_t *o, int u, int at, int x, int to)
{
  int n, wide;
  at %= 126;
  if (at < 0)
    at += 126;
  for (n = 0; x < to && n + 12 <= most; x += wide, at = 0, n += 12) {
    wide = to - x < 126 - at ? to - x : 126 - at;
    memcpy(w + n, o, 12 * 4);
    set_x(w + n, x + shake_x, x + wide + shake_x, x + shake_x, x + wide + shake_x);
    set_u(w + n, u + at, u + at + wide);
  }
  return n;
}
static int wall(const struct cave *c, uint32_t e, int from, int to, uint32_t *w, int most)
{
  int inv = c->stage == 0x29, sx = scroll(0), sy = scroll(1), low = 224, n = 0, i;
  int top = inv ? 99 - (sy + 256 - (int32_t)r32(A_TILEMAP + 0x48)) / 4 : 88 - sy / 4;    /* it goes by a quarter as fast as the room, and is 70 rows high */
  uint32_t rgb = 0x808080, t = r32(A_TICKS), p = first_prim(e), o[12];
  if (!inv && !HIDDEN(p))                          /* a glimmer, as the game's own piece has it: at a door the clock it goes by runs on, and the wall stands still (0.36) */
    rgb = r32(p + 4) & 0xFFFFFF;
  else if (!inv && (t & 0x80))
    rgb += 0x010001 * (t & 0x40 ? 0x3F - (t & 0x3F) : t & 0x3F);
  for (i = 0; i < r8(e + 0x31); i++) {
    uint32_t q = c->walls + 8 * (r8(e + 0x30) + i);
    int l = rs16(q + 2 * inv) - sx, r = rs16(q + 2 - 2 * inv) - sx, y = rs16(q + 4 + 2 * inv) - sy, b = rs16(q + 6 - 2 * inv) - sy, high, v;
    if (b <= 0 || y > low)
      continue;
    if (b > low)
      b = low;
    if (OWN(l, r))                                 /* the game's own slip: each one it lays lets the next ones lie lower */
      low += 70;
    if (b <= top)
      continue;
    if (y < 0) y = 0;
    if (y < top) y = top;
    v = inv ? y - top : (y - top) % 70;
    high = v > 70 ? 0 : 70 - v;
    if (!inv && high > b - y)
      high = b - y;
    v = r8(c->brick + 1) + (inv ? high : v);
    quad(o, 0x3C, rgb, y, y + high, v, inv ? v - high : v + high, 0x85, 0x0F);
    if (l < from) l = from;
    if (r > to) r = to;
    n += lay(w + n, most - n, o, r8(c->brick), (sx - CUT) / 4 + l, l, r);
  }
  return n;
}
static int line(const struct cave *c, uint32_t e, int from, int to, uint32_t *w, int most)
{
  int sx = scroll(0), sy = scroll(1), gx = went(0), gy = went(1), run = rs16(e + 0x82), n = 0, pass, i;
  uint32_t uv = c->foam + 4 * rs16(e + 0x56), o[12];
  for (pass = 0; pass < 2; pass++)                 /* one number counts for all that flow, each in its turn: first back to what it was before this frame */
    for (i = 0; i < r8(e + 0x31); i++) {
      uint32_t q = c->lines + 10 * (r8(e + 0x30) + i);
      int l = rs16(q) - sx, r = l + rs16(q + 2), y = rs16(q + 4) - sy, flow = rs16(q + 8), x, at;
      if (y < -4 || y > 224)
        continue;
      if (OWN(l, r))
        run = (int16_t)(run + (pass ? flow : -flow));
      if (!pass)
        continue;
      x = l > -CUT ? l : -CUT;                     /* where the game's begins */
      at = (uint32_t)(x + sx - (flow ? run : 0)) % 126;
      if (l < from) l = from;
      if (r > to) r = to;
      quad(o, 0x3F, 0, y - gy, y - gy + 1, r8(uv + 1), r8(uv + 1) + 1, 0x5E, 0x0F);
      n += lay(w + n, most - n, o, r8(uv), at + l - x, l - gx, r - gx);
    }
  return n;
}
static int water(const struct cave *c, uint32_t e, int from, int to, uint32_t *w, int most)
{
  int inv = c->stage == 0x29, sx = scroll(0), sy = scroll(1), gx = went(0), gy = went(1), n = 0, i, wide;
  for (i = 0; i < r8(e + 0x31); i++) {
    uint32_t q = c->pools + 8 * (r8(e + 0x30) + i);
    int l = rs16(q) - sx, r = l + rs16(q + 2), y = rs16(q + 4 + 2 * inv) - sy, b = rs16(q + 6 - 2 * inv) - sy;
    if (b <= -16 || y > 240)
      continue;
    if (y < -16) y = -16;
    if (b > 240) b = 240;
    if (b > y + 255) b = y + 255;
    if (l < from) l = from;
    if (r > to) r = to;
    for (; l < r && b > y && n + 3 <= most; l += wide) {
      wide = r - l < 255 ? r - l : 255;
      w[n++] = 0x62000000u | c->tint;
      w[n++] = point(l - gx, y - gy);
      w[n++] = (uint32_t)(b - y) << 16 | wide;
    }
  }
  return n;
}
/* the falls before everything in room 15, 27 wide, from the picture's top to its bottom; the table has where each stands, and how far down its picture begins. They
 * go by faster than the room, 5 to 4. own: those the game lays; else the others, as far as they touch the columns lo to hi - 1 */
static int falls(const struct cave *c, uint32_t e, int own, int lo, int hi, uint32_t *w, int most)
{
  int sx = scroll(0) * 5 / 4, sy = scroll(1) * 5 / 4 % 32, n = 0, i, x;
  for (i = 0; i < 32 && (x = rs16(c->falls + 4 * i)) != 0x7FFF; i++) {
    int at = sy + rs16(c->falls + 4 * i + 2), y, high;
    x -= sx;
    if (own != (x >= -27 && x < 256) || x + shake_x >= hi || x + 27 + shake_x <= lo)
      continue;
    for (y = 0; y < 232 && n + 12 <= most; y += high, at = 0, n += 12) {
      int v = c->stage == 0x29 ? 0x63 - at : 4 + at;
      high = 96 - at < 232 - y ? 96 - at : 232 - y;
      quad(w + n, 0x3F, 0, y, y + high, v, c->stage == 0x29 ? v - high : v + high, 0x90 + (r32(e + 0x84) & 15), 0x6F);
      set_x(w + n, x + shake_x, x + 27 + shake_x, x + shake_x, x + 27 + shake_x);
      set_u(w + n, 0x82, 0x9D);
    }
  }
  return n;
}
static void caverns(const struct cave *c)
{
  static uint32_t w[1 + 48 * 12];
  const int most = 48 * 12;
  uint32_t e;
  int side, n, gx = went(0);
  for (side = 0; side < 2; side++) {
    int lo = side ? right : -m, hi = side ? 256 + m : left, from = side ? 256 + CUT : -m - shake_x, to = side ? 256 + m - shake_x : -CUT;
    for (e = 0; c->wall && (e = next_thing(e, c->wall)); )      /* over the game's in the strip: near the room's left end that begins with columns of another picture */
      add_last(0x18, lo, hi, w, wall(c, e, side ? right - shake_x : from, side ? to : left - shake_x, w, most));
    if (side)
      to += gx;
    else
      from += gx;
    for (e = 0; (e = next_thing(e, c->line)); )
      add_first(c->slot + 1, lo, hi, w, line(c, e, from, to, w, most));
    for (e = 0; (e = next_thing(e, c->water)); ) {
      w[0] = 0xE1000000u;
      n = water(c, e, from, to, w + 1, most);
      add_first(c->slot, lo, hi, w, n ? n + 1 : 0);
    }
    for (e = 0; c->fall && (e = next_thing(e, c->fall)); )
      add_first(0xC0, lo, hi, w, falls(c, e, 0, lo, hi, w, most));
  }
}

/* A plain three-cornered shape with a side along the picture's edge, from its corner apex on: its two other sides go on. */
static void slope(uint32_t code, int apex)
{
  uint32_t e = thing(code), p, c, w[5];
  int x, y, i, d;
  if (!e || !(p = first_prim(e)) || HIDDEN(p))
    return;
  x = rs16(p + 8 + 12 * apex);
  y = rs16(p + 10 + 12 * apex);
  w[0] = (r32(p + 4) & 0xFFFFFF) | 0x28000000u;
  for (i = 0; i < 2; i++) {
    c = p + 8 + 12 * (i ? 2 : 1 - apex);
    d = rs16(c) - x;
    if (rs16(c) != (apex ? 0 : 256) || !d)
      return;
    w[1 + 2 * i] = corner(c);
    w[2 + 2 * i] = point(rs16(c) + (apex ? -m : m) + 8 * (apex ? -1 : 1), y + (rs16(c + 2) - y) * (abs(d) + m + 8) / abs(d));
  }
  add_first(0x5E, apex ? -m : right, apex ? left : 256 + m, w, 5);
}

/* The nave: six windows a side, the nearest first. The game cuts that one into eight and the next two into four, lest their picture bends, and lays only what touches
 * its own picture. The cuts' heights are to within a row: it has them from the room in perspective. */
#define PARTS(i) ((i) % 6 ? 4 : 8)
static int window(uint32_t p, int turn, int parts, uint32_t *w)      /* turn: those on the right, the same picture turned round */
{
  int i, c;
  for (i = 0; i < parts; i++, w += 12) {
    gt4(w, turn ? 0x3E : 0x3C, p);
    if (turn)
      w[5] |= 0x200000;
    for (c = 0; c < 4; c++) {
      uint32_t top = p + 10 + 12 * (c & 1);
      int k = i + (c >> 1), y = rs16(top), v = k * 8 / parts;
      w[3 * c + 1] = point(rs16(top - 2), y + ((2 * (rs16(top + 24) - y) * k + parts - 1) >> (parts == 8 ? 4 : 3)));
      w[3 * c + 2] = (w[3 * c + 2] & ~0xFF00u) | (1 + 22 * v - (v > 2 ? (v - 2) / 2 : 0)) << 8;
    }
  }
  return parts * 12;
}
static void windows(uint32_t code)
{
  uint32_t e = thing(code), p, w[8 * 12];
  int i;
  if (!e)
    return;
  for (i = 0, p = first_prim(e); p && i < 12; p = next_prim(p), i++) {
    int l = rs16(p + 8), r = rs16(p + 20);
    if (HIDDEN(p) && (r < 0 || l > 256) && r + shake_x > -m && l + shake_x < 256 + m)
      add_first(0x56, r < 0 ? -m : right, r < 0 ? left : 256 + m, w, window(p, i < 6, PARTS(i), w));
  }
}

/* The forest before the castle, as he comes to it for the first time: three rows of pines, each with a list of where they stand, how low and in which of two palettes.
 * The game makes a tree when its middle has come up to column 288, and has done with its crown or its trunk once that is out on the left. For good: when he walks back
 * the trees don't. So here too: those that were out of the wide picture as he turned stay away, the others go behind the game's own as they come up to it. */
#define A_PINES 0x801817D4u            /* row by row how fast it goes by, from +8 its size, from +0x10 its light; at +0x14 the palettes, from +0x18 the lists */
#define PINES_FROM 288
static int pine_at(uint32_t p, int trunk) { return (rs16(p + 8) + rs16(p + 20)) / 2 - trunk; }
static uint32_t pine(uint32_t e, int trunk, int x)          /* the game's own at x, within a column or two; x 9999: the last one on the right */
{
  uint32_t p, last = 0;
  int i;
  for (i = 0, p = first_prim(e); p && i < 64; p = next_prim(p), i++)
    if (!HIDDEN(p) && r16(p + 26) == (trunk ? 0x0F : 0x0E)) {
      if (abs(pine_at(p, trunk) - x) <= 2)
        return p;
      if (x == 9999 && (!last || pine_at(p, trunk) > pine_at(last, trunk)))
        last = p;
    }
  return last;
}
/* side 0: those gone on the left, 1: those still to come on the right, 2: those the game has (for the test) */
static int pines(uint32_t e, int trunk, int side, uint32_t *w, int most)
{
  int row = r16(e + 0x30), made = r16(e + 0x7C), size = r16(A_PINES + 8 + 2 * row), half = trunk ? size >> 6 : size * 20 >> 8, n = 0, i, k, x, off, back = 0;
  uint32_t list = r32(A_PINES + 0x18 + 4 * row), last = pine(e, 0, 9999), p;
  if (row > 2 || !made)
    return 0;
  off = -(scroll(0) * r16(A_PINES + 2 * row) >> 8);
  if (last) {                                      /* the last one made says it to the column, and how far he has walked back */
    off = pine_at(last, 0) - r16(list + 4 * (made - 1));
    back = pine_at(last, 0) > PINES_FROM ? pine_at(last, 0) - PINES_FROM : 0;
    /* the first ones are made as if the camera stood at the forest's near end; if it doesn't, they don't stand as the list says */
    for (k = 0, p = first_prim(e); p && k < 64; p = next_prim(p), k++)
      if (!HIDDEN(p) && r16(p + 26) == 0x0E) {
        for (i = made - 1; i >= 0 && r16(list + 4 * i) + off > pine_at(p, 0) + 2; i--)
          ;
        if (i < 0 || r16(list + 4 * i) + off < pine_at(p, 0) - 2)
          return 0;
      }
  }
  for (i = 0; i < 256 && n + 12 <= most && (x = r16(list + 4 * i)) != 0xFFFF; i++) {
    int l = x + off - half + trunk, r = x + off + half + trunk, low = 0x9C - ((0x2C - r8(list + 4 * i + 2)) * size >> 8);
    if (side == 1 ? i < made || l + shake_x >= 256 + m : i >= made)
      continue;
    if (side == 0 ? r + shake_x <= -m || r - back <= -m || l >= 0 || pine(e, trunk, x + off) : side == 2 && !pine(e, trunk, x + off))
      continue;
    quad(w + n, 0x3C, 0x010101u * r8(A_PINES + 0x10 + row), trunk ? 0x6C : low - (size * 80 >> 8), trunk ? 0x9C : low, trunk ? 0xC8 : 0x80, trunk ? 0xF8 : 0xD0,
      r16(A_PINES + 0x14 + 2 * r8(list + 4 * i + 3)), trunk ? 0x0F : 0x0E);
    set_x(w + n, l + shake_x, r + shake_x, l + shake_x, r + shake_x);
    set_u(w + n, trunk ? 0xB0 : 0x80, trunk ? 0xB8 : 0xA8);
    n += 12;
  }
  return n;
}
static void forest(void)
{
  uint32_t e, w[8 * 12];
  int trunk, side;
  for (e = 0; (e = next_thing(e, 0x801BCE08u)); )
    for (trunk = 0; trunk < 2; trunk++)
      for (side = 0; side < 2 && r16(e + 0x30) < 3; side++)
        add_first(0x3F - 2 * r16(e + 0x30) - trunk, side ? right : -m, side ? 256 + m : left, w, pines(e, trunk, side, w, 8 * 12));
}

/* The shadows of the Libraries' tall shelves: 24 wide, one every 56 columns. The long one over them is the renderer's (wide_rect_ends). */
#define SHADOWS 0x60
static uint32_t plain_at;              /* what follows the first of them in the list: there the console is set to draw them see-through */
static int plain_seq;
static void shadows(uint32_t code)
{
  uint32_t e = thing(code), p, small = 0, w[3 * 4];
  int l = 9999, r = -9999, i, n, x;
  if (!e || !plain_seq)
    return;
  for (i = 0, p = first_prim(e); p && i < 16; p = next_prim(p), i++) {
    if (HIDDEN(p) || r8(p + 12) != 24)
      continue;
    small = p;
    x = rs16(p + 8);
    if (x < l) l = x;
    if (x > r) r = x;
  }
  for (i = 0; small && i < 2; i++) {
    for (n = 0, x = i ? r + 56 : l - 56; (i ? x + shake_x < 256 + m : x + shake_x + 24 > -m) && n < 3 * 4; x += i ? 56 : -56) {
      w[n++] = 0x62000000u;
      w[n++] = point(x, rs16(small + 10));
      w[n++] = (uint32_t)r8(small + 13) << 16 | 24;
    }
    in_slot = SHADOWS;
    add(plain_seq, plain_at, i ? right : -m, i ? 256 + m : left, w, n);
  }
}

/* The frame's list begins at ot, slot 0 of its ordering table; the picture is margin columns wider on each side. What is missing there, in the list's
 * order; it stays until the next call. */
int sotn_back_list(uint32_t ot, int margin, const struct sotn_back **out)
{
  uint32_t a = ot & 0x1FFFFF, next, base = a, e1 = 0, high = 0;
  const struct cloud *c = NULL;
  int seq, slot = -1, i, placed = 0;
  *out = adds;
  nadds = nwords = npieces = plain_seq = 0;
  m = margin;
  shake_x = shake(0);
  shake_y = shake(1);
  left = shake_x > 0 ? shake_x : 0;
  right = shake_x < 0 ? 256 + shake_x : 256;
  stage = r32(A_STAGE);
  memset(starts, 0xFF, sizeof starts);
  memset(ends, 0xFF, sizeof ends);
  for (i = 0; i < (int)(sizeof cloud / sizeof *cloud); i++)
    if (cloud[i].stage == stage && (high = thing(cloud[i].code)))
      c = &cloud[i];
  for (seq = 0; seq < 20000; seq++, a = next & 0x1FFFFF) {
    uint32_t tag = r32(a), off = a - base;
    next = tag & 0xFFFFFF;
    if (off < OT_SIZE && !(off & 3)) {
      const struct place here = { a, seq };
      rows(slot);
      if (slot >= 0)
        ends[slot] = here;
      slot = off >> 2;
      for (; placed < slot && placed < FRONT; placed++)
        starts[placed] = ends[placed] = here;
      if (slot >= FRONT)
        break;
      starts[slot].at = next & 0x1FFFFF;
      starts[slot].seq = seq + 1;
      placed = slot + 1;
    } else if (tag >> 24 && r8(a + 7) == 0xE1) {
      e1 = r32(a + 4);
    } else if (off - TILES_AT >= TILES_END - TILES_AT && slot >= 0) {
      struct piece *p = &pieces[npieces];
      if (slot == SHADOWS && !plain_seq && tag >> 24 == 3 && r8(a + 7) >> 2 == 0x60 >> 2) {
        plain_at = next & 0x1FFFFF;
        plain_seq = seq + 1;
      }
      int cloudy = c && (slot == 0x18 || slot == 0x1C) && (r8(a + 7) & 0xFD) == 0x3C;       /* clouds() sees to those: three at even steps are chance */
      if (npieces < PIECES && !cloudy && parse(p, a, tag >> 24, e1)) {
        p->at = a;
        p->next = next & 0x1FFFFF;
        p->seq = seq;
        npieces++;
      }
    }
    if (next & 0x800000)
      break;
  }
  rows(slot);
  switch (stage) {
  case 0x01: case 0x21:                /* Outer Wall, Reverse Outer Wall */
    sky();
    break;
  case 0x02:                           /* Long Library */
    shelves(0x801AFA80u);
    shadows(0x801AF7B8u);
    break;
  case 0x22:                           /* Forbidden Library */
    shelves(0x801A1704u);
    shadows(0x801A1440u);
    break;
  case 0x06:                           /* Royal Chapel */
    slope(0x801C220Cu, 0);
    windows(0x801D97D0u);
    break;
  case 0x26:                           /* Anti-Chapel */
    slope(0x801B240Cu, 1);
    windows(0x801B2C28u);
    break;
  case 0x09:                           /* Underground Caverns */
    caverns(&cave[0]);
    break;
  case 0x29:                           /* Reverse Caverns */
    caverns(&cave[1]);
    break;
  case 0x1B:                           /* Scylla's rooms */
    caverns(&cave[2]);
    break;
  case 0x41:                           /* Castle Entrance, the first visit */
    forest();
    break;
  }
  if (c)
    clouds(c, high);
  return nadds;
}
