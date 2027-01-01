/*
 * Symphony of the Night Dual (0.4): the game drawn 16:9.
 *
 * The renderer's wide pass (psx_gpu_wide.c) draws every primitive a second time into a wider copy of the frame,
 * so whatever the game draws past its 256 columns shows. This module, fed each display list and packet by the DMA
 * chain walker (core/ws/gpu_ws.c), adds what the game never draws there:
 *   - the room's tiles past the 17 columns RenderTilemap draws (sotn-decomp src/dra/4CE2C.c, copied rule for rule),
 *     for the foreground and every shown back layer, each in its own ordering-table slot so they sit at the same
 *     depth as the game's tiles; past the room's edge, the foreground of the next room on the stage's room list;
 *     past the end of a picture that stands still or scrolls slower than the room, that picture mirrored (0.28);
 *   - the skies, seas, clouds and other backdrops that end with the game's 256 columns (0.28, sotn_back.c);
 *   - the HUD (ordering-table slot 0x1F0, DrawHud) moved to the wide picture's left edge.
 * The side tiles go only into the wide copy (VRAM stays exactly the game's), right after the slot's DR_MODE, so
 * they use the same texture page and window the game set for that slot.
 *
 * Pop-in: the stage overlay's entity spawn edges (camera -64 / +320, st/create_entity.h) and despawn checks
 * (-64..320 and -128..384, st/st_update.h) are moved out by the wide margin while the setting is on, so enemies
 * appear and go away out of sight. Found by their instruction shapes (tests/scripts/sotn_edges.py: every playable
 * stage and boss overlay has the same three spawn pairs and three despawn checks), patched in RAM and the
 * recompiler told; found in either form after a state load. Only between two rooms, never in the middle of one
 * (0.27: popin_tick says why), so a new width, or the setting off, waits for the next room there.
 *
 * On only in play (g_GameState 2) with the 256-wide 15-bit display; the title, menus, the map, movies and the
 * loading screen stay 4:3; the last picture, shown while the next area loads, stays wide (0.24: held_piece). Addresses: SLUS-00067 (USA), from sotn-decomp config/symbols.us.txt.
 */
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
#include "psxcommon.h"
#include "r3000a.h"
#include "psxmem.h"
#include "sotn_ws.h"

extern char CdromId[10];

#define A_TILEMAP    0x80073084u
#define A_BGLAYERS   0x800730D8u
#define A_CLUTIDS    0x8003C104u
#define A_CAMX       0x8006C39Cu
#define A_CAMY       0x8006C3A0u
#define A_GPUBUF     0x8003CB08u
#define GPUBUF_SIZE  0x177F4u
#define GPUBUF_OT    0x474u
#define A_GAMESTATE  0x8003C734u
#define A_GAMESTEP   0x80073060u          /* g_GameStep: in state 2, 0 to 2 an area begins, 3 is play and 4 to 10 the way into another stage */
#define A_ENGSTEP    0x8003C9A4u          /* g_GameEngineStep: in play, 0 the area's first room is made, 1 he can move, 3 he goes through a door */
#define A_MENUSTEP   0x800978F8u          /* g_MenuStep: in engine step 3, 0 to 2 the picture fades out, 3 the next room is made */
#define A_NODRAW1    0x8003C0F8u          /* D_8003C0EC[3]: RenderTilemap skipped */
#define A_NODRAW2    0x800973ECu          /* D_800973EC: the menu is shown, RenderTilemap skipped */
#define A_ROOMS      0x8003C784u          /* g_api.rooms (RoomHeader[]) */
#define A_LAYERS     0x8003C794u          /* g_api.tileLayers (RoomDef[]: fg, bg LayerDef*) */
#define A_STAGE      0x800974A0u
#define OVL_START    0x80180000u
#define OVL_END      0x80200000u
#define HUD_SLOT     0x1F0
/* 0.8: the popups' boxes are a step under the HUD (sotn-decomp st/popup.h, weapon/w_021.c: box 0x1EE, its ends 0x1EF,
 * letters 0x1F0; Richter's HUD uses 0x1EE-0x1F0 too), so all three move together, or the letters left their box */
#define HUD_FIRST    0x1EE

#define LAYER_SHOW       0x1
#define LAYER_TPAGE_ID   0x60
#define LAYER_SEMI_TRANS 0x80
#define LAYER_TPAGE_ALT  0x100
#define LAYER_CLUT_ALT   0x200
#define LAYER_WRAP_BG    0x1000

int sotn_ws_chain;
static int cfg_w, cfg_popin;            /* from the app */
static int cfg_framed;                  /* 0.6: rooms framed as on the DS (the camera stops at the room's edge), not the next rooms */
static int border_l, border_r;          /* 0.6, framed: this frame's borders, screen x < border_l and >= border_r */
static int shown_w, shown_m;            /* the renderer's wide width now, and its margin each side */
static int want_frames;

/* ---- RAM ---- */
static int ptr_ok(uint32_t p) { return (p & 0xFFE00000u) == 0x80000000u; }
static uint8_t *R(uint32_t a) { return (uint8_t *)psxRegs.ptrs.psxM + (a & 0x1FFFFF); }
static uint32_t r32(uint32_t a) { uint32_t v; memcpy(&v, R(a), 4); return v; }
static uint16_t r16(uint32_t a) { uint16_t v; memcpy(&v, R(a), 2); return v; }
static int32_t rs32(uint32_t a) { return (int32_t)r32(a); }
static int16_t rs16(uint32_t a) { return (int16_t)r16(a); }
static uint8_t r8(uint32_t a) { return *R(a); }

static int is_sotn(void) { return !strncmp(CdromId, "SLUS00067", 9); }

/* ---- the side tiles: built at the start of each frame's list, sent per ordering-table slot ---- */
#define MAXT 3072
static struct tile { uint16_t slot, tpage; uint32_t w[3]; int flip; } tiles[MAXT];
static uint16_t order_idx[MAXT];
static uint16_t slot_first[0x201];      /* tiles of slot s: order_idx[slot_first[s] .. slot_first[s+1]) */
static uint32_t slot_e1[0x200];         /* the E1 word of the DR_MODE RenderTilemap put in slot s */
static int ntiles;
static int in_frame, pend_slot = -1, pend_dr, held_on;
static int hud_moved, hud_dx;           /* the list is in the status display's slots; how far what comes now is moved */
#define HUD_UNSET 1
static int hud_at = HUD_UNSET;          /* where the display stands in this frame: -shown_m, or up to 0 under a talk's window */
static int veiled;                      /* the packet before this one went into VRAM only */
static int cur_stage, cur_slot;         /* the slot of the list that what comes is in, -1 none yet */
static int passed;                      /* the side tiles of the slots before this one are sent */
static uint32_t ot_base;
static uint32_t cur_left, cur_top;      /* the room, in screens */
static uint32_t rooms, layers, cur_tiledef;
static const struct sotn_back *back;    /* 0.28: what the backdrops lack beside the game's columns, in the list's order */
static int back_n, back_at;

static void add_tile(int order, int tpbase, int semi, int clut_alt, int x, int y, uint32_t td, int tile, int flip)
{
  uint32_t pg = r32(td), gx = r32(td + 4), cl = r32(td + 8);
  int page, slot;
  uint8_t g;
  uint16_t clut;
  struct tile *t;
  if (ntiles >= MAXT || !ptr_ok(pg) || !ptr_ok(gx) || !ptr_ok(cl))
    return;
  page = r8(pg + tile);
  g = r8(gx + tile);
  clut = r16(A_CLUTIDS + 2 * (r8(cl + tile) + (clut_alt ? 0x100 : 0)));
  slot = order + page;
  if (slot < 0 || slot >= 0x200 || page >= 24)
    return;
  t = &tiles[ntiles++];
  t->slot = slot;
  t->tpage = page + 8 + tpbase;
  slot_e1[slot] = 0xE1000000u | (t->tpage & 0x9FF);
  t->w[0] = (uint32_t)(0x7D | (semi ? 2 : 0)) << 24 | 0x808080;     /* SPRT_16, raw texture (setShadeTex) */
  t->w[1] = (uint32_t)(uint16_t)y << 16 | (uint16_t)x;
  t->w[2] = (uint32_t)clut << 16 | (uint32_t)(g & 0xF0) << 8 | (uint8_t)(g << 4);
  t->flip = flip;
}

/* The ends of the room the camera stands in, and its left one on the map (0.36). At some doors a script makes the room a screen or two shorter from
 * behind as he goes out, to set it right on the map: the red ones at the back of both Outer Walls, the ways out of the chapels' towers and of the Clock Tower.
 * While the picture fades out the bounds then leave out the very screen the camera stands in, and the border went over up to half of the game's own picture. So
 * the last ones it stood within count, until it stands within new ones: the next room's. */
static struct { int x, w; uint32_t left; } room;
static void room_ends(void)
{
  int sx = rs16(A_TILEMAP + 0x0A), x = rs32(A_TILEMAP + 0x3C), w = rs32(A_TILEMAP + 0x44), in = x <= sx && sx + 256 <= w;
  if (!in && room.x <= sx && sx + 256 <= room.w)
    return;
  room.x = x < sx ? x : sx;             /* within none (a state loaded at such a door): no border goes over the game's picture */
  room.w = w > sx + 256 ? w : sx + 256;
  room.left = r32(A_TILEMAP + 0x2C);
}

/* the foreground tile at stage tile (gx, gy) from the room there, if it isn't this room; 0 = none. Only a room drawn
 * with this room's tile set: a room with its own (a save room, a few special rooms) loads its graphics over the
 * stage's, so the rooms around it can't be drawn while it is on screen, nor it from them. tilesetId 0xFF marks the
 * stage's exits (entries that load another stage), not rooms. */
static int next_room_tile(int gx, int gy, uint32_t *td)
{
  int cx, cy, k;
  if (gx < 0 || gy < 0 || !ptr_ok(rooms) || !ptr_ok(layers))
    return 0;
  cx = gx >> 4; cy = gy >> 4;
  for (k = 0; k < 256; k++) {
    uint32_t a = rooms + 8 * k, def, lay;
    int l = r8(a), t = r8(a + 1), r = r8(a + 2), b = r8(a + 3), id = r8(a + 4), w;
    if (l == 0x40)
      break;
    if (id == 0xFF || r8(a + 5) == 0xFF || cx < l || cx > r || cy < t || cy > b)
      continue;
    if ((uint32_t)l == cur_left && (uint32_t)t == cur_top)
      return 0;
    def = r32(layers + 8 * id);
    if (!ptr_ok(def))
      return 0;
    lay = r32(def);
    *td = r32(def + 4);
    if (!ptr_ok(lay) || !ptr_ok(*td) || *td != cur_tiledef)
      return 0;
    w = (r - l + 1) * 16;
    return r16(lay + 2 * ((gy - t * 16) * w + gx - l * 16));
  }
  return 0;
}

/* The ways out of the chapels' towers (0.40). Outside such a door the walkway's wall is painted up to the edge of a screen and no further, columns 16 and 47 of the room's 64: a PS1's
 * camera gets two dots past it at the most. A wide picture reaches further and had sky there for as long as he stood near the door. So the wall goes on as its pattern does, which comes
 * again after two tiles; over those two dots as well, or they would stand between the two pieces as a slit (in the wide copy only, like every side tile).
 * These tiles are the wall's inner side, seen through its windows. The stones before them are a thing of their own, and walkway() in sotn_back.c lets those go on (0.41).
 * A door: the stage, the room's left and top on the map, which end of the wall it is (1 the right one), the first of the wall's six rows.
 * tests/playthrough/ends.py finds such places in the rooms' own tables: these ten and no other. */
static const struct { uint8_t stage, left, top, right, row; } tower_doors[] = {
  { 0x06, 13, 12, 0, 53 }, { 0x06, 13, 12, 1, 37 }, { 0x06, 18, 11, 0, 53 }, { 0x06, 18, 11, 1, 37 }, { 0x06, 26, 10, 0, 53 },
  { 0x26, 34, 50, 1, 5 }, { 0x26, 42, 49, 0, 21 }, { 0x26, 42, 49, 1, 5 }, { 0x26, 47, 42, 0, 117 }, { 0x26, 47, 42, 1, 101 }
};
/* the tile the front layer lacks at (tx, ty), where it has none itself; 0 = it lacks none */
static int tower_wall(uint32_t layout, int tw, int tx, int ty)
{
  int k, right = tx > 47, end = (right ? 768 : 256) - rs16(A_TILEMAP + 0x0A);      /* where the wall ends in the picture */
  if ((cur_stage & ~0x20) != 0x06 || !shown_m || tw != 64 || tx < 0 || tx > 63 || (tx > 15 && !right) || (right ? end < 256 - SOTN_WALL_IN : end > SOTN_WALL_IN))
    return 0;
  for (k = 0; k < (int)(sizeof tower_doors / sizeof *tower_doors); k++)
    if (tower_doors[k].stage == cur_stage && tower_doors[k].left == cur_left && tower_doors[k].top == cur_top
        && tower_doors[k].right == right && ty >= tower_doors[k].row && ty < tower_doors[k].row + 6)
      return r16(layout + 2 * (ty * tw + (right ? 46 : 16) + (tx & 1)));
  return 0;
}

/* One layer's tiles in the margins, as RenderTilemap would draw them if it drew more columns. ends (0.28): the layer doesn't go with the room, so it
 * can end with the game's picture (the Castle Entrance's sky is one screen, always the same): then it goes on mirrored, which shows no seam. Whether it ends there
 * is judged without the screen's shake, or a jolt would take it out of the strip for that frame. from, to: its columns of tiles, all of them or those that were painted. */
static void side_layer(uint32_t layout, uint32_t td, int order, uint32_t flags, int sx, int sy,
  int tw, int th, int camx, int camy, int fg, int ends, int from, int to)
{
  int subx = sx & 15, suby = sy & 15, stx = sx >> 4, sty = sy >> 4, i, j, m = shown_m;
  int wrap = !fg && (flags & LAYER_WRAP_BG), semi = !!(flags & LAYER_SEMI_TRANS);
  int tpbase = (semi ? flags & LAYER_TPAGE_ID : 0) + (flags & LAYER_TPAGE_ALT ? 0x80 : 0);
  int clut_alt = !!(flags & LAYER_CLUT_ALT);
  int jl = -((m + 15) / 16 + 1), jr = 16 + (m + 15) / 16 + 1;
  if (!ptr_ok(layout) || !ptr_ok(td) || tw <= 0 || th <= 0)
    return;
  if (wrap) {
    stx &= 15;
    sty &= 15;
  }
  for (i = 0; i < 16; i++) {
    int y = camy - suby + 16 * i, ty = sty + i;
    if (wrap)
      ty &= 15;
    if (ty < 0)
      continue;
    if (ty >= th)
      break;
    for (j = jl; j <= jr; j++) {
      int x = camx - subx + 16 * j, tx = stx + j, tile = 0, flip = 0;
      uint32_t t_td = td;
      if (x + 16 <= -m || x >= 256 + m)
        continue;
      if (wrap)
        tx &= 15;
      if (tx >= from && tx < to) {
        tile = r16(layout + 2 * (ty * tw + tx));
        if (fg && !tile)
          tile = tower_wall(layout, tw, tx, ty);
        else if (j >= 0 && j <= 16)
          continue;                                 /* drawn by the game (its 17 columns, inside the room) */
      } else if (fg && !cfg_framed)
        tile = next_room_tile((int)cur_left * 16 + tx, (int)cur_top * 16 + ty, &t_td);
      else if (ends && !wrap && (tx < from ? x - camx - 16 * (tx - from) <= 0 : x - camx - 16 * (tx - to) >= 256)) {
        flip = tx < from ? 2 * from - 1 - tx : 2 * to - 1 - tx;
        if (flip >= from && flip < to)
          tile = r16(layout + 2 * (ty * tw + flip));
        flip = 1;
      }
      if (tile)
        add_tile(order, tpbase, semi, clut_alt, x, y, t_td, tile, flip);
    }
  }
}

/* a layer has nothing in its columns of tiles l to r - 1 */
static int unpainted(uint32_t layout, int tw, int th, int l, int r)
{
  int x, y;
  if (!ptr_ok(layout))
    return 0;
  for (y = 0; y < th; y++)
    for (x = l; x < r; x++)
      if (r16(layout + 2 * (y * tw + x)))
        return 0;
  return 1;
}

static void build_side_tiles(int shows)
{
  int camx = rs32(A_CAMX), camy = rs32(A_CAMY), k, s, tw, th, how, ends, from, to;
  uint32_t f;
  uint16_t count[0x201];
  ntiles = 0;
  memset(slot_first, 0, sizeof slot_first);
  if (!shows)
    return;
  rooms = r32(A_ROOMS);
  layers = r32(A_LAYERS);
  cur_left = room.left;
  cur_top = r32(A_TILEMAP + 0x30);
  cur_tiledef = r32(A_TILEMAP + 4);
  f = r32(A_TILEMAP + 0x1C);
  if ((f & LAYER_SHOW) && rs32(A_TILEMAP + 0x28) <= 0)
    side_layer(r32(A_TILEMAP), r32(A_TILEMAP + 4), rs32(A_TILEMAP + 0x18), f, rs16(A_TILEMAP + 0x0A),
      rs16(A_TILEMAP + 0x0E), rs32(A_TILEMAP + 0x20) * 16, rs32(A_TILEMAP + 0x24) * 16, camx, camy, 1, 0, 0, rs32(A_TILEMAP + 0x20) * 16);
  for (k = 0; k < 16; k++) {
    uint32_t b = A_BGLAYERS + 0x30 * k;
    f = r32(b + 0x1C);
    if (!(f & LAYER_SHOW) || rs32(b + 0x28) > 0)
      continue;
    tw = rs32(b + 0x20) * 16;
    th = rs32(b + 0x24) * 16;
    how = rs32(b + 0x2C);                           /* how it scrolls. 0: not at all, 1: with the room, 3 to 7: half as fast */
    ends = how != 1 && rs32(A_TILEMAP + 0x20) > 1;  /* in a room of one screen it can be the walls (the Clock Tower's) */
    from = 0;
    to = tw;
    if (ends && how && !(f & LAYER_WRAP_BG)) {      /* what the game ever shows of it: the forest at the chapels' towers was painted no further */
      int l = (rs16(b + 0x0A) - rs16(A_TILEMAP + 0x0A) / 2 + 8) >> 4, r = l + rs32(A_TILEMAP + 0x20) * 8 + 8;
      if (l > 0 && l < tw && unpainted(r32(b), tw, th, 0, l))
        from = l;
      if (r > from && r < tw && unpainted(r32(b), tw, th, r, tw))
        to = r;
    }
    side_layer(r32(b), r32(b + 4), rs32(b + 0x18), f, rs16(b + 0x0A), rs16(b + 0x0E), tw, th, camx, camy, 0, ends, from, to);
  }
  /* by slot, keeping the order they were made in */
  memset(count, 0, sizeof count);
  for (k = 0; k < ntiles; k++)
    count[tiles[k].slot]++;
  for (s = 0, k = 0; s < 0x200; s++) {
    slot_first[s] = k;
    k += count[s];
    count[s] = slot_first[s];
  }
  slot_first[0x200] = k;
  for (k = 0; k < ntiles; k++)
    order_idx[count[tiles[k].slot]++] = k;
}

/* ---- 0.21, the lighting effects: what each thing drawn is, and the room's water ----
 * The app's shader (GameFx.java) needs to know
 * what a pixel is; the game's own display list says it: RenderTilemap's sprites come from the frame buffer's sprite16
 * array, everything else in the list is an entity's (sotn-decomp include/game.h GpuBuffer). A layer is "wall" when it
 * moves with the room and "far" when it scrolls by itself. Told to the renderer in order (view 4), which marks pixels.
 * 0.23: a wall drawn over the player is "front" (the stone of a third of the rooms, at 0xA0): a shadow never falls on it from
 * behind. Until then it counted as the first wall there is, so in rooms with nothing but it and a backdrop he and everyone
 * else stood "behind every wall" and were far.
 * A thing behind a wall and seen through it (the trees at the Castle Entrance's windows) is "back": lit as a figure, but it throws no
 * shadow, or it would fall on the window's bars in front of it. The number that rises from a hurt Alucard is text.
 * And what is drawn see-through is no kind of its own any more: a pixel stays what it is behind it, and the light laid over it
 * is kept beside its kind (the renderer sees both, psx_gpu_wide.c cls_commit), with a mark when that is no lamp's: mist, a
 * waterfall, a shaft of light, a white fade. Until then a hurt Alucard, whom the game draws with a glow over him, and the wall
 * in a candle's faint halo were lamps. */
enum { K_FAR, K_WALL, K_FRONT, K_SPRITE, K_BACK, K_FLAT = 6, K_KEEP = 7 };
enum { M_SOLID_TOO = 1, M_GLOW = 2, M_SEE = 4, M_LAMP = 8 };   /* how it is drawn: see-through (4); a picture, whose own colours may be solid (1); a small glow, a lamp's if it has a colour (2) or whatever it has (8) */
#define A_PLAYER_Z 0x800733FCu                             /* g_Entities[0].zPriority: 0x94, or 0x5C in a doorway or a warp */
#define LAMP_Z     0x88                                    /* a room's lamps and candles are drawn well behind him (0x60, 0x70, 0x80), some with a white halo; what he swings, smoke and water by him or in front */
#define NEAR_Z     0x38                                    /* doors, cages, clocks, lamps and Granfaloon begin here; skies, clouds and the far creatures are lower */
#define SPR16_FIRST 0x117F4u
#define SPR16_END   0x13FF4u
static int fx_cfg, fx_list, fx_cur, fx_slot, fx_low, fx_top, fx_me; /* fx_low: entities in slots below this stand behind every wall, below fx_top behind one of them; fx_me: where the player stands */
static uint32_t fx_e1, fx_buf;
static int fx_gx, fx_gy;                                    /* from a thing's place in the list to its place on the grid */
static uint8_t *fx_grid;
static uint8_t layer_kind[0x200];
static uint16_t fx_pal[64];                                 /* the palettes of the wall tiles drawn so far this frame (fx_stone) */
static int fx_pals;
static struct fx_meta { int32_t h[16]; uint8_t grid[SOTN_FX_ROWS * SOTN_FX_COLS * 4]; } fx_meta[2];
static void view(int kind, int value);
static void view5(int a, int b, int c, int d, int e);

/* what a tile is to the light: 0 air, 1 solid, 2 water, 3 water in its lower half, 4 in its upper half (the inverted
 * castle), 5 spikes. dra CheckCollision (sotn-decomp dra/collider.c). */
static int tile_kind(uint32_t td, int tile)
{
  uint32_t col = r32(td + 12);
  int c;
  if (!tile || !ptr_ok(col))
    return 0;
  c = r8(col + tile);
  if (!(c & 0x80))
    return (c & 3) != 0;
  switch (c & 0x7F) {
  case 0x6D: return 2;
  case 0x79: return 3;
  case 0x6A: return 4;
  case 0x74: case 0x75: case 0x76: case 0x77: return 5;
  case 0x69: case 0x6B: case 0x6C: case 0x78: case 0x7A: case 0x7B: return 0;
  default: return 1;
  }
}

/* is the water at tile (x, y) a fall: a run of at most 8 tiles with air beside it? Falls stay as the game draws them. */
static int fx_fall(uint32_t fg, uint32_t td, int tw, int x, int y)
{
  int a = x, b = x, k, ka = 1, kb = 1;
  while (a >= 0 && x - a <= 8 && (ka = tile_kind(td, r16(fg + 2 * (y * tw + a)))) >= 2 && ka <= 4) a--;
  while (b < tw && b - x <= 8 && (kb = tile_kind(td, r16(fg + 2 * (y * tw + b)))) >= 2 && kb <= 4) b++;
  k = b - a - 1;
  return k <= 8 && ((a >= 0 && ka == 0) || (b < tw && kb == 0));
}

/* does the water go over an edge there: air beside the tile and a fall under it (down: 1, upside down -1)? The bend is drawn as a slope, and the light's surface went on over it into the air. Two
 * places in the long river room of the caverns and their twins in the reversed ones. 0.36 */
static int fx_edge(uint32_t fg, uint32_t td, int tw, int th, int x, int y, int down)
{
  uint32_t a = fg + 2 * (y * tw + x);
  int k;
  if (!(x > 0 && !tile_kind(td, r16(a - 2))) && !(x + 1 < tw && !tile_kind(td, r16(a + 2))))
    return 0;
  if (y + down < 0 || y + down >= th)
    return 0;
  k = tile_kind(td, r16(a + 2 * down * tw));
  return k >= 2 && k <= 4 && fx_fall(fg, td, tw, x, y + down);
}

static void fx_layer(int order, int kind)
{
  int s;
  if (kind == K_WALL && order > fx_me)
    kind = K_FRONT;
  for (s = order; s < order + 24; s++)
    if (s >= 0 && s < 0x200)
      layer_kind[s] = kind;
  if (kind == K_WALL && order < fx_low)
    fx_low = order;
  if (kind == K_WALL && order > fx_top)
    fx_top = order;
}

static void fx_begin(int b)
{
  struct fx_meta *m = &fx_meta[b];
  uint32_t fg = r32(A_TILEMAP), td = r32(A_TILEMAP + 4), f;
  int sx = rs16(A_TILEMAP + 0x0A), sy = rs16(A_TILEMAP + 0x0E), camx = rs32(A_CAMX), camy = rs32(A_CAMY);
  int tw = rs32(A_TILEMAP + 0x20) * 16, th = rs32(A_TILEMAP + 0x24) * 16, i, j, k, y;
  int inv = (r32(0x800974A0u) & 0x20) != 0, oy = ((int32_t)(sotn_gpu_ex(5) << 10)) >> 21, wet = 0;
  int j0 = -((shown_m + 15) / 16 + 1);
  /* 0.36: one pool in each of the two caverns is drawn half a tile lower than the tiles he swims in (all the others begin a row under theirs). There the topmost tiles count as half full, or the
   * light's surface lay over the game's as a second one */
  int low = cur_stage == 0x09 ? cur_left == 8 && cur_top == 42 : cur_stage == 0x29 && cur_left == 55 && cur_top == 21;
  memset(m, 0, sizeof *m);
  fx_list = rs32(A_GAMESTATE) == 2 && !r32(A_NODRAW1) && !r32(A_NODRAW2);
  if (!fx_list) {
    view(5, -1);
    return;
  }
  memset(layer_kind, K_WALL, sizeof layer_kind);
  fx_pals = 0;
  fx_low = NEAR_Z;
  fx_top = 0;
  fx_me = r16(A_PLAYER_Z);
  if (fx_me < NEAR_Z || fx_me > 0x1C0)
    fx_me = 0x94;
  for (k = 0; k < 16; k++) {
    uint32_t a = A_BGLAYERS + 0x30 * k;
    f = r32(a + 0x1C);
    if ((f & LAYER_SHOW) && rs32(a + 0x28) <= 0)     /* a wall goes with the room: that is its way of scrolling (1), not only its place. 0.36: until then a sky was one too in a room of one screen, and at many rooms' left end */
      fx_layer(rs32(a + 0x18), rs32(a + 0x2C) == 1 && rs16(a + 0x0A) == sx && rs16(a + 0x0E) == sy && !(f & LAYER_WRAP_BG) ? K_WALL : K_FAR);
  }
  if ((r32(A_TILEMAP + 0x1C) & LAYER_SHOW) && rs32(A_TILEMAP + 0x28) <= 0)
    fx_layer(rs32(A_TILEMAP + 0x18), K_WALL);
  if (ptr_ok(fg) && ptr_ok(td) && tw > 0 && th > 0)
    for (i = 0; i < SOTN_FX_ROWS; i++)
      for (j = 0; j < SOTN_FX_COLS; j++) {
        uint8_t *g = m->grid + (i * SOTN_FX_COLS + j) * 4;
        int tx = (sx >> 4) + j0 + j, ty = (sy >> 4) + i, d = 255, own;
        if (tx < 0 || tx >= tw || ty < 0 || ty >= th)
          continue;
        own = r16(fg + 2 * (ty * tw + tx));
        k = tile_kind(td, own ? own : tower_wall(fg, tw, tx, ty));
        if (k >= 2 && k <= 4 && (fx_fall(fg, td, tw, tx, ty) || fx_edge(fg, td, tw, th, tx, ty, inv ? -1 : 1)))
          k = 0;
        if (k >= 2 && k <= 4) {
          /* how far to the surface, in half tiles, from this tile's top (inverted: its bottom) plus one; 255: rock over it */
          int n = 1, step = inv ? 1 : -1, half = inv ? 4 : 3, t = k;
          wet = 1;
          for (y = ty; ; ) {
            if (t == half) { d = n - 1; break; }
            y += step;
            if (y < 0 || y >= th || n > 200) break;          /* the room's edge: no surface in this room */
            t = tile_kind(td, r16(fg + 2 * (y * tw + tx)));
            if (t >= 2 && t <= 4 && fx_fall(fg, td, tw, tx, y)) t = 0;
            if (t == 0) { d = n - low; break; }
            if (t == 1 || t == 5) break;
            n += 2;
          }
          if (d > 254) d = 255;
          if (!d && k == 2) k = half;                        /* only with low */
        }
        g[0] = k * 32;
        g[1] = d;
        g[3] = 255;
      }
  m->h[3] = shown_m + camx - (sx & 15) + 16 * j0;            /* the grid's corner in the picture */
  m->h[4] = oy + camy - (sy & 15);
  fx_gx = shown_m - m->h[3];
  fx_gy = oy - m->h[4];
  fx_grid = m->grid;
  m->h[5] = sx - camx - shown_m;                             /* the room's place at the picture's corner */
  m->h[6] = sy - camy - oy;
  m->h[7] = (int32_t)r32(0x800974A0u);
  m->h[8] = (int32_t)(cur_left << 8 | cur_top);
  m->h[9] = inv;
  m->h[10] = wet;
  m->h[11] = fx_low;                                         /* for the tests */
  m->h[12] = fx_top;
  m->h[13] = r32(A_ENGSTEP) == 3;                            /* 0.36: he goes through a door, and the game darkens the room's colours: the lamps' light has to go with them */
  fx_cur = 0;
  fx_slot = 0;
  fx_e1 = 0;
  /* which half of the frames the list draws: the offset PutDrawEnv has just set. 0.23: until then the renderer took the drawing area at the first
   * label, and an enemy that first draws into a corner of VRAM (Ghost Dancer) left every second frame without any */
  view5(5, b, 1 + ((((int32_t)(sotn_gpu_ex(5) << 21)) >> 21) >= 256), 0, 0);
}

static void fx_kind_as(int k, int mode)
{
  if (fx_list && (k | mode << 8) != fx_cur) {
    fx_cur = k | mode << 8;
    view5(4, k, mode, 0, 0);
  }
}
static void fx_kind(int k) { fx_kind_as(k, 0); }

/* the number that rises from a hurt or healed Alucard and "GUARD" (sotn-decomp dra/7879C.c EntityNumberMovesToHpMeter, EntityGuardText):
 * solid pictures from the letters on page 0x1A, u 0x20-0x7F, v 0x40-0x7F. The numbers over enemies are in the HUD's slots. */
#define NUMBER_SLOT 0x1B8
static int fx_letters(const uint32_t *w, int cmd, int len)
{
  int at = cmd & 0x10 ? 5 : 4;
  return cmd < 0x40 && (cmd & 6) == 4 && at < len && (w[at] >> 16 & 0x1F) == 0x1A
    && (w[2] & 0xFF) >= 0x20 && (w[2] & 0xFF) < 0x80 && (w[2] >> 8 & 0xFF) >= 0x40 && (w[2] >> 8 & 0xFF) < 0x80;
}

/* 0.23: a copy of the screen, bent or shaken, drawn back over it: the ripple of Summon Spirit, Tetra Spirit and Richter's bible crash. It is
 * whatever is under it, or the wall round the spirit counts as a figure: a square without light, with a shadow under its edges. Known by its
 * page: 15-bit (the game's art is 4 and 8), and either inside the two shown pictures or drawn in front of everything: further back such a page
 * is a thing the game has put together out of sight (Ghost Dancer, Cerberus' backdrop, the picture while it loads). The two spells first cover
 * the square with a plain black panel (sotn-decomp dra/84B88.c EntitySummonSpirit, slot 0x1C0), which must not count either. */
#define COPY_Z 0x140
static int fx_copy(uint32_t c, int page)
{
  return c >> 24 & 4 ? (page >> 7 & 3) == 2 && (!(page & 0x18) || fx_slot >= COPY_Z) : fx_slot >= COPY_Z && !(c & 0xFFFFFF);
}

/* 0.23: stone that moves (the lift in the Outer Wall's floor, a block that hides a way): the stage's own pictures (page 0x0E or 0x0F; the tiles are
 * on 8 to 0x0D, figures from 0x10 up) in a palette its wall tiles use, or in a copy of one, the same 16 colours (the Colosseum, Castle Center). It is
 * wall like the stone round it: as a figure it got less light and showed as a square, just where the game hides something. */
static const uint16_t *fx_colours(const uint16_t *vram, int clut) { return vram + (clut >> 6 & 511) * 1024 + (clut & 63) * 16; }
static int fx_stone(int clut, int page)
{
  const uint16_t *vram = sotn_gpu_vram();
  int i;
  if ((page & 0x1E) != 0x0E)
    return 0;
  for (i = 0; i < fx_pals; i++)
    if (fx_pal[i] == clut || (vram && !(page & 0x180) && !memcmp(fx_colours(vram, clut), fx_colours(vram, fx_pal[i]), 32)))
      return 1;
  return 0;
}
/* 0.36: solid colours like a flame's that are none: the Axe Knight's orange boots and plume and his axe, and the golden Stone Skull. They count as lamps no more, or each one tints the wall
 * round it. Known by their palettes, whose colours are the same wherever the stage has put them. */
#define DULL 8                                              /* added to a figure's kind; to GameFx it is one with no light laid over it whose bit for "no lamp's" is set */
static int fx_dull(int clut, int page)
{
  const uint16_t *vram = sotn_gpu_vram();
  const uint8_t *c;
  uint32_t h = 2166136261u;
  int i;
  if (!vram || page & 0x180)
    return 0;
  c = (const uint8_t *)fx_colours(vram, clut);
  for (i = 0; i < 32; i++)
    h = (h ^ c[i]) * 16777619u;
  return h == 0xE9CD4C0Bu || h == 0x9696A326u || h == 0xB1A684A9u || h == 0x41719CF2u;
}

/* and where it lies among stone (at least two in five of the tiles it touches are solid) the game's own tiles have a hole, which the light would take
 * for a wall further back, with a shadow round it: what the stone covers for the most part is solid too. 1 when it lies so: no shadow falls on it then,
 * or a line would flicker over it each time it has moved a tile further. */
static int fx_fill(int x, int y, int w, int h)
{
  int i, j, n = 0, s = 0, i0, i1, j0, j1;
  x += fx_gx;
  y += fx_gy;
  j0 = x < 0 ? 0 : x >> 4;
  i0 = y < 0 ? 0 : y >> 4;
  j1 = (x + w - 1) >> 4 < SOTN_FX_COLS ? (x + w - 1) >> 4 : SOTN_FX_COLS - 1;
  i1 = (y + h - 1) >> 4 < SOTN_FX_ROWS ? (y + h - 1) >> 4 : SOTN_FX_ROWS - 1;
  for (i = i0; i <= i1; i++)
    for (j = j0; j <= j1; j++, n++)
      s += fx_grid[(i * SOTN_FX_COLS + j) * 4] == 32;
  if (!n || s * 5 < n * 2)
    return 0;
  for (i = i0; i <= i1; i++)
    for (j = j0; j <= j1; j++) {
      uint8_t *g = fx_grid + (i * SOTN_FX_COLS + j) * 4;
      int l = x > j * 16 ? x : j * 16, r = x + w < j * 16 + 16 ? x + w : j * 16 + 16;
      int u = y > i * 16 ? y : i * 16, d = y + h < i * 16 + 16 ? y + h : i * 16 + 16;
      if ((r - l) * (d - u) > 128 && !g[0])
        g[0] = 32;
    }
  return 1;
}

static void fx_packet(uint32_t addr, const uint32_t *w, int len)
{
  uint32_t a = (addr & 0x1FFFFF) - fx_buf;
  int cmd, semi, abr, k, mode = 0, bx = 0, by = 0, bw = 0, bh = 0, page = fx_e1;
  if (!fx_list)
    return;
  if (a - GPUBUF_OT < 0x800)                                 /* an ordering-table entry: the slot what follows is in (most hold no words) */
    fx_slot = (a - GPUBUF_OT) >> 2;
  if (len < 1)
    return;
  cmd = w[0] >> 24;
  if (cmd == 0xE1) fx_e1 = w[0];
  if (cmd < 0x20 || cmd >= 0x80)
    return;
  if (a >= SPR16_FIRST && a < SPR16_END) {
    k = layer_kind[fx_slot & 0x1FF];
    if (k != K_FAR && len > 2) {
      int i = 0, clut = w[2] >> 16 & 0x7FFF;
      while (i < fx_pals && fx_pal[i] != clut)
        i++;
      if (i == fx_pals && i < (int)(sizeof fx_pal / sizeof *fx_pal))
        fx_pal[fx_pals++] = clut;
    }
    fx_kind(k);
    return;
  }
  semi = cmd & 2;
  if (cmd < 0x40 && (cmd & 4)) {                             /* a textured polygon has its own page, so its own blending */
    int at = cmd & 0x10 ? 5 : 4;
    if (at < len)
      page = w[at] >> 16;
  }
  abr = page >> 5 & 3;
  if (cmd < 0x40) {                                          /* its place and size */
    int step = 1 + !!(cmd & 4) + !!(cmd & 0x10), n = cmd & 8 ? 4 : 3, i, x0 = 9999, x1 = -9999, y0 = 9999, y1 = -9999;
    for (i = 0; i < n && 1 + i * step < len; i++) {
      int x = (int16_t)w[1 + i * step], y = (int16_t)(w[1 + i * step] >> 16);
      if (x < x0) x0 = x;
      if (x > x1) x1 = x;
      if (y < y0) y0 = y;
      if (y > y1) y1 = y;
    }
    bx = x0;
    by = y0;
    bw = x1 - x0;
    bh = y1 - y0;
  } else if (cmd >= 0x60 && cmd < 0x68 && len > 2 + !!(cmd & 4)) {
    uint32_t s = w[2 + !!(cmd & 4)];
    bx = (int16_t)w[1];
    by = (int16_t)(w[1] >> 16);
    bw = s & 0x3FF;
    bh = s >> 16 & 0x1FF;
  }
  if (semi && !(cmd & 4) && bw >= 128 && bh >= 128) {        /* a plain one over much of the screen: a fade or a flash */
    k = K_KEEP;
    mode = M_SEE;
  }
  else if (fx_slot >= HUD_FIRST || (fx_slot == NUMBER_SLOT && fx_letters(w, cmd, len)))
    k = K_FLAT;
  else if (!semi && fx_copy(w[0], page))
    k = K_KEEP;
  else {
    k = fx_slot < fx_low ? K_FAR : fx_slot < fx_top ? K_BACK : K_SPRITE;
    if (semi)                                                /* a glow over 96 pixels: mist, a waterfall, a shaft of light: no lamp */
      mode = M_SEE | ((abr == 1 || abr == 3) && bw < 96 && bh < 96 ? fx_slot < LAMP_Z ? M_GLOW | M_LAMP : M_GLOW : 0) | (cmd & 4 ? M_SOLID_TOO : 0);
    else if (k == K_SPRITE && (cmd & 4) && len > 2 && fx_stone(w[2] >> 16 & 0x7FFF, page))
      k = fx_fill(bx, by, bw, bh) || fx_slot > fx_me ? K_FRONT : K_WALL;
    else if (k != K_FAR && (cmd & 4) && len > 2 && fx_dull(w[2] >> 16 & 0x7FFF, page))
      k |= DULL;
  }
  fx_kind_as(k, mode);
}

void sotn_ws_fx_on(int on)
{
  if (fx_cfg && !on) {
    fx_list = 0;
    if (shown_w)
      view(5, -1);
  }
  fx_cfg = !!on;
}

/* the frame on screen: its pixels' kinds (1024 a row), head and grid (what each tile is: kind * 32, the way to the
 * surface); NULL when it isn't play. */
const uint8_t *sotn_ws_fx(int32_t head[16], const uint8_t **grid)
{
  const uint8_t *c;
  int id;
  if (!fx_cfg || !shown_w)
    return NULL;
  view(4, -1);
  gpulib_sotn_ws_sync();
  c = gpulib_sotn_wide_class(sotn_gpu_dispx() >= 256, &id);
  if (!c || id < 0 || id > 1)
    return NULL;
  memcpy(head, fx_meta[id].h, sizeof fx_meta[id].h);
  *grid = fx_meta[id].grid;
  return c;
}

static void view5(int a, int b, int c, int d, int e)
{
  int16_t v[5] = { (int16_t)a, (int16_t)b, (int16_t)c, (int16_t)d, (int16_t)e };
  gpulib_sotn_ws_view(v);
}
static void view(int kind, int value) { view5(kind, value, 0, 0, 0); }

/* A tile mirrored, 23 words at most: a sprite can't be, so quads. Their far end may not lie at 0 less one, or 255 and one: what is there is done apart. */
static int flipped(uint32_t *o, const struct tile *t)
{
  uint32_t xy = t->w[1], clut = t->w[2] & 0xFFFF0000u, c = 0x2D808080u | (t->w[0] & 0x02000000u);
  int x = (int16_t)xy, y = (int16_t)(xy >> 16), u = t->w[2] & 0xFF, v = t->w[2] >> 8 & 0xFF, n = 0, a = 0, b;
  o[n++] = 0xE1000000u | (t->tpage & 0x9FF);
  o[n++] = c + 0x38000000u;                         /* the last column: a sprite, 1 wide */
  o[n++] = (uint32_t)(uint16_t)y << 16 | (uint16_t)(x + 15);
  o[n++] = t->w[2];
  o[n++] = 16u << 16 | 1;
  while (a < 16) {
    int v0 = v + a, v1;
    b = v + 16 > 255 && a < 15 ? 15 : 16;
    v1 = v + b > 255 ? 255 : v + b;
    o[n++] = c;
    o[n++] = (uint32_t)(uint16_t)(y + a) << 16 | (uint16_t)x;
    o[n++] = clut | (uint32_t)v0 << 8 | (uint32_t)(u + 15);
    o[n++] = (uint32_t)(uint16_t)(y + a) << 16 | (uint16_t)(x + 15);
    o[n++] = (uint32_t)(t->tpage & 0x9FF) << 16 | (uint32_t)v0 << 8 | (uint32_t)u;
    o[n++] = (uint32_t)(uint16_t)(y + b) << 16 | (uint16_t)x;
    o[n++] = (uint32_t)v1 << 8 | (uint32_t)(u + 15);
    o[n++] = (uint32_t)(uint16_t)(y + b) << 16 | (uint16_t)(x + 15);
    o[n++] = (uint32_t)v1 << 8 | (uint32_t)u;
    a = b;
  }
  return n;
}

static void send_slot(int s)
{
  static uint32_t buf[MAXT * 4 + 32];
  int k, n = 0;
  for (k = slot_first[s]; k < slot_first[s + 1]; k++) {
    const struct tile *t = &tiles[order_idx[k]];
    if (n > MAXT * 4)
      break;
    if (t->flip) {
      n += flipped(buf + n, t);
      continue;
    }
    buf[n++] = 0xE1000000u | (t->tpage & 0x9FF);
    buf[n++] = t->w[0];
    buf[n++] = t->w[1];
    buf[n++] = t->w[2];
  }
  if (!n)
    return;
  if (fx_cfg) fx_kind(layer_kind[s]);
  view(1, 2);                                       /* only into the wide frame */
  gpulib_sotn_ws_prims(buf, n);
  view(1, 3);
}

/* A slot the game has nothing in isn't in its list, so its place is passed unseen. The side tiles that belong there come as the next one begins (0.36; until then they
 * didn't come at all: a tile out of a page that nothing else on the screen is from was missing beside the game's picture, and came in at its edge). to: all before this slot. */
static void send_skipped(int to)
{
  for (; passed < to; passed++)
    if (slot_first[passed + 1] > slot_first[passed])
      send_slot(passed);
}

/* 0.28: a backdrop's missing piece, at its depth, into its strip of the wide frame only; to the light it is what the game's own pieces there are */
static void send_back(const struct sotn_back *b)
{
  if (fx_cfg) {
    int s = fx_slot;
    fx_slot = b->slot;
    fx_packet(0, b->w, b->n < 12 ? b->n : 12);
    fx_slot = s;
  }
  view5(1, 2, b->lo, b->hi, 0);
  gpulib_sotn_ws_prims(b->w, b->n);
  view(1, 3);
}

/* The status display is moved to the wide picture's left edge, and Dracula's life bar in the prologue to the right one (0.36: until then it went left with the rest of
 * Richter's display, into the fight, and showed at the edge before that, where the game has it wait 48 columns further out): the only thing from page 0x1B
 * on that side (sotn-decomp dra/5F60C.c, DrawRichterHud). */
static void hud_to(int dx)
{
  if (dx != hud_dx)
    view(0, dx);
  hud_dx = dx;
}
static int boss_bar(const uint32_t *w, int len)
{
  return len >= 12 && (w[0] >> 26) == 0x3C >> 2 && (w[5] >> 16 & 0x1F) == 0x1B && (int16_t)w[1] >= 200;
}

/* Is there a talk's window over the status display (0.36)? It has the PS1's place, columns 4 to 247, so beside it the left end of a display at the wide
 * picture's edge showed. While there is one the display goes under it, to its PS1 place, and back afterwards. The window is the plain quad in the slots above it. */
static int talk_window(void)
{
  uint32_t a = ot_base + 4 * (HUD_SLOT + 1), tag;
  int i;
  for (i = 0; i < 400; i++, a = tag & 0x1FFFFF) {
    tag = r32(a);
    if (tag >> 24 >= 8 && (r8(a + 7) & 0xFC) == 0x38) {
      int l = rs16(a + 8), t = rs16(a + 10), r = rs16(a + 16), b = rs16(a + 26);
      if (l > 0 && l < 32 && r > 224 && r < 256 && t < 51 && b > 19)
        return 1;
    }
    if (tag & 0x800000)
      break;
  }
  return 0;
}

/* The flash of a spell or a blow that holds the game for some frames (g_GameEngineStep 5) is a list of one plain rectangle, while all that was drawn before stays in RAM as it was
 * (0.36: tiles and backdrops were laid over it beside the game's columns). Is there no more than one thing in this list? */
static int one_thing(uint32_t a)
{
  uint32_t tag;
  int i, n = 0;
  for (i = 0; i < 4096; i++, a = tag & 0x1FFFFF) {
    tag = r32(a);
    if (tag >> 24 && r8(a + 7) < 0xE0 && ++n > 1)
      return 0;
    if (tag & 0x800000)
      break;
  }
  return 1;
}

/* Two things that go over the picture's whole height and are meant to go on to its edges (0.36); plain quads, w[1] w[3] w[5] w[7] their corners.
 *   The dark the prologue begins with opens to both sides of Richter (sotn-decomp st/st0/title_card.c): one side of each half stands at the picture's edge, column 0 or 256, all the
 *     time. The other goes on past it, so in a wide picture the half would turn round and cover the strip it has just opened. The wide copy gets its own half, to its own edge.
 *   The light that spreads from the switch in the Catacombs' spike room (st/cat/e_spike_room_light_switch.c) stops once it is out of the game's picture: the rest of the strip stayed dark
 *     for nine frames. It goes on as bright as it is there. Two more things lie in its slot and are left as they are: the switch's own gleam, which gets darker upward and downward, and
 *     the light once it has filled the room, one quad over the whole picture, which the renderer stretches like any other. */
static void to_edges(const uint32_t *w, int len)
{
  uint32_t o[8];
  int l, r;
  if (len < 8 || w[0] >> 26 != 0x38 >> 2 || !(cur_stage == 0x1F ? cur_slot == 0xB0 : cur_stage == 0x03 && cur_slot == 0xD1))
    return;
  memcpy(o, w, sizeof o);
  l = (int16_t)w[1];
  r = (int16_t)w[3];
  if (cur_stage == 0x1F) {
    if ((l && r != 256) || (w[0] ^ w[2]) & 0xFFFFFF)          /* the two that fade from the one to the other are right as they are */
      return;
    if (!l) l = -shown_m;
    if (r == 256) r += shown_m;
  } else {
    if ((w[0] ^ w[4]) & 0xFFFFFF || (!l && r == 256) || (r < 0 ? r <= -shown_m : r < 256 || r >= 256 + shown_m))
      return;
    l = r;
    r = r < 0 ? -shown_m : 256 + shown_m;
    o[0] = (w[0] & 0xFF000000u) | (w[2] & 0xFFFFFF);
    o[4] = w[6];
  }
  o[1] = (w[1] & 0xFFFF0000u) | (uint16_t)l;
  o[3] = (w[3] & 0xFFFF0000u) | (uint16_t)r;
  o[5] = (w[5] & 0xFFFF0000u) | (uint16_t)l;
  o[7] = (w[7] & 0xFFFF0000u) | (uint16_t)r;
  view(1, 2);
  gpulib_sotn_ws_prims(o, 8);
  veiled = cur_stage == 0x1F;
  view(1, veiled ? 1 : 3);
}

void sotn_ws_list(uint32_t addr)
{
  static int shaken;
  int b, framebuf = 0;
  in_frame = 0;
  pend_slot = -1;
  hud_to(0);
  hud_moved = 0;
  if (veiled)
    view(1, 3);
  veiled = 0;
  if (held_on) {
    view(6, 0);
    held_on = 0;
  }
  if (!shown_w)
    return;
  b = rs32(A_CAMX);
  if (b < -64 || b > 64)                            /* no shake (sotn_back.c shake) */
    b = 0;
  if (b || shaken)
    view(7, b);
  shaken = b;
  fx_list = 0;
  for (b = 0; b < 2; b++)
    if ((addr & 0x1FFFFF) == ((A_GPUBUF + b * GPUBUF_SIZE + GPUBUF_OT) & 0x1FFFFF)) {
      in_frame = 1;
      ot_base = addr & 0x1FFFFF;
      fx_buf = ot_base - GPUBUF_OT;
      framebuf = b;
    }
  if (in_frame) {
    int play = rs32(A_GAMESTATE) == 2, shows = play && !r32(A_NODRAW1) && !r32(A_NODRAW2) && !one_thing(addr & 0x1FFFFF);
    cur_stage = r32(A_STAGE);
    cur_slot = -1;
    passed = 0;
    if (play)
      room_ends();
    build_side_tiles(shows);
    back_n = back_at = 0;
    if (shown_m > 0 && shows && r32(A_GAMESTEP) <= 4)
      back_n = sotn_back_list(addr, shown_m, &back);
    b = play && talk_window() ? 0 : -shown_m;
    if (hud_at == HUD_UNSET || abs(b - hud_at) <= 3)
      hud_at = b;
    else
      hud_at += b > hud_at ? 3 : -3;
    if (fx_cfg) fx_begin(framebuf);
    /* framed (0.6): what lies outside the camera's bounds (g_Tilemap x .. width) is covered: a room narrower than the
     * wide view, or a boss's locked arena, gets borders */
    border_l = -shown_m;
    border_r = 256 + shown_m;
    if (cfg_framed && play) {
      int sx = rs16(A_TILEMAP + 0x0A);              /* scrollX.i.hi: the camera in the room */
      if (room.x - sx > border_l) border_l = room.x - sx;
      if (room.w - sx < border_r) border_r = room.w - sx;
    }
  }
}

/* the borders, into the wide frame only, under the HUD: black, or (0.7, an option)
 * the HUD's own gilded frame round each one. That art is the game's, in VRAM already in play: F_GAME.BIN's
 * block 29 at (992, 256) (texture page 0x1F, u 128 on), its bronze palette at (48, 247) (CLUT 0x3DC3), the same pieces
 * the map's frame uses: corner 32 x 32 at (65, 65), top edge 16 x 8 at (81, 100), side edge 8 x 8 at (65, 98). Checked
 * by a hash of those rows and the palette in VRAM each frame (nothing of it is kept here); black if they don't match.
 * Each border is framed as a panel: a band on its side by the room, on top and below, and the corner's filigree at the
 * two corners by the room. Drawn as textured quads (a sprite can't be mirrored); the texture page and window are put
 * back after, as the HUD expects them. */
static int cfg_borders;                            /* 0 black, 1 this frame, 2 the borders out of the game's graphics (0.37), or this frame while there are none */
void sotn_ws_borders(int kind)
{
  cfg_borders = kind < 0 || kind > 2 ? 0 : kind;
  sotn_sides_borders(cfg_borders);
}
#define HUD_ART_HASH 0x5D6F53C1u
#define ART_U 128                                  /* block 29's x 0 in page 0x1F */
#define ART_CLUT 0x3DC3u
#define ART_TPAGE 0x1Fu

static int art_ok(void)
{
  const uint8_t *v = (const uint8_t *)sotn_gpu_vram();
  uint32_t h = 2166136261u;
  int r, b;
  if (!v)
    return 0;
  for (r = 64; r < 106; r++)
    for (b = 0; b < 64; b++)
      h = (h ^ v[(256 + r) * 2048 + 992 * 2 + b]) * 16777619u;
  for (b = 0; b < 32; b++)
    h = (h ^ v[247 * 2048 + 96 + b]) * 16777619u;
  return h == HUD_ART_HASH;
}

/* a textured quad, w x h at (x, y), from block 29's (u, v); fx / fy mirror it */
static int quad(uint32_t *o, int x, int y, int w, int h, int u, int v, int fx, int fy)
{
  int u0 = ART_U + u, u1 = ART_U + u + w, v0 = v, v1 = v + h;
  if (w <= 0 || h <= 0)
    return 0;
  if (fx) { u0 = ART_U + u + w - 1; u1 = ART_U + u - 1; }
  if (fy) { v0 = v + h - 1; v1 = v - 1; }
  o[0] = 0x2D808080u;                              /* POLY_FT4, raw texture */
  o[1] = ((uint32_t)(uint16_t)y << 16) | (uint16_t)x;
  o[2] = (ART_CLUT << 16) | ((uint32_t)(v0 & 255) << 8) | (u0 & 255);
  o[3] = ((uint32_t)(uint16_t)y << 16) | (uint16_t)(x + w);
  o[4] = (ART_TPAGE << 16) | ((uint32_t)(v0 & 255) << 8) | (u1 & 255);
  o[5] = ((uint32_t)(uint16_t)(y + h) << 16) | (uint16_t)x;
  o[6] = ((uint32_t)(v1 & 255) << 8) | (u0 & 255);
  o[7] = ((uint32_t)(uint16_t)(y + h) << 16) | (uint16_t)(x + w);
  o[8] = ((uint32_t)(v1 & 255) << 8) | (u1 & 255);
  return 9;
}

/* one panel, x0 .. x1 and y0 .. y1 (the game's drawing area: it leaves rows black above and below), with the room on
 * the right (side 0: the left border) or on the left (1) */
static int panel(uint32_t *o, int x0, int x1, int y0, int y1, int side)
{
  int n = 0, w = x1 - x0, y, x, inner = side ? x0 : x1 - 8, k = w >= 32 && y1 - y0 >= 96 ? 32 : 0;
  if (w < 8 || y1 - y0 < 16)
    return 0;
  /* the band by the room: the side edge, mirrored on the left border (its outer line toward the room) */
  for (y = y0 + k; y < y1 - k; y += 8)
    n += quad(o + n, inner, y, 8, y + 8 > y1 - k ? y1 - k - y : 8, 65, 98, !side, 0);
  if (!k)
    return n;
  /* the corners by the room, the filigree turned into the panel */
  n += quad(o + n, side ? x0 : x1 - 32, y0, 32, 32, 65, 65, !side, 0);
  n += quad(o + n, side ? x0 : x1 - 32, y1 - 32, 32, 32, 65, 65, !side, 1);
  /* the bands along the top and the bottom, out to the screen's edge */
  for (x = side ? x0 + 32 : x1 - 32 - 16; side ? x < x1 : x + 16 > x0; x += side ? 16 : -16) {
    int a = x < x0 ? x0 : x, b = x + 16 > x1 ? x1 : x + 16;
    n += quad(o + n, a, y0, b - a, 8, 81 + (a - x), 100, 0, 0);
    n += quad(o + n, a, y1 - 8, b - a, 8, 81 + (a - x), 100, 0, 1);
  }
  return n;
}

static void send_borders(void)
{
  static uint32_t buf[600];
  int n = 0, m = shown_m, l = border_l > -m, r = border_r < 256 + m, gild;
  if (!l && !r)
    return;
  if (cfg_borders == 2 && sotn_border_px) {        /* 0.37: a picture made once from the disc's graphics (the app); the renderer lays it in */
    if (fx_cfg) fx_kind(K_FLAT);
    view5(8, border_l, border_r, 0, 0);
    return;
  }
  if (l) {
    int w = border_l + m;
    buf[n++] = 0x60000000u;
    buf[n++] = (uint16_t)(-m);
    buf[n++] = (256u << 16) | (uint16_t)(w > 512 ? 512 : w);
  }
  if (r) {
    int x = border_r < -m ? -m : border_r;
    buf[n++] = 0x60000000u;
    buf[n++] = (uint16_t)x;
    buf[n++] = (256u << 16) | (uint16_t)(256 + m - x);
  }
  gild = cfg_borders && art_ok();
  if (gild) {
    uint32_t e1 = sotn_gpu_ex(1), e2 = sotn_gpu_ex(2), e3 = sotn_gpu_ex(3), e4 = sotn_gpu_ex(4), e5 = sotn_gpu_ex(5);
    int oy = ((int32_t)(e5 << 10)) >> 21;          /* the drawing offset's y (11 bits, signed) */
    int y0 = (int)((e3 >> 10) & 0x3FF) - oy, y1 = (int)((e4 >> 10) & 0x3FF) + 1 - oy;
    if (y0 < 0) y0 = 0;
    if (y1 > 240) y1 = 240;
    buf[n++] = 0xE2000000u;                        /* no texture window */
    if (l) n += panel(buf + n, -m, border_l, y0, y1, 0);
    if (r) n += panel(buf + n, border_r < -m ? -m : border_r, 256 + m, y0, y1, 1);
    buf[n++] = 0xE1000000u | (e1 & 0x00FFFFFFu);   /* the game's page and window again */
    buf[n++] = 0xE2000000u | (e2 & 0x00FFFFFFu);
  }
  if (fx_cfg) fx_kind(K_FLAT);
  view(1, 2);
  gpulib_sotn_ws_prims(buf, n);
  view(1, 3);
}
/* 0.24: a piece of the picture the game shows while the next area loads: its last one, drawn back from the copy it made at VRAM (0, 256)
 * (sotn-decomp dra/game_handlers.c, Play_LoadStageChr: sixteen of them, first in the list and alone in it). The renderer puts the whole
 * wide picture in their place (psx_gpu_wide.c, held_take), borders and HUD and all; in play the same page holds the player's art and is
 * used for effects, hence the step. */
static int held_piece(const uint32_t *w, int len)
{
  uint32_t step;
  if (len < 12 || w[0] >> 26 != 0xF || (w[5] >> 16 & 0x1FF) != 0x110 || rs32(A_GAMESTATE) != 2)
    return 0;
  step = r32(A_GAMESTEP);
  return step >= 5 && step <= 10;
}

static void ws_packet(uint32_t addr, const uint32_t *w, int len);
void sotn_ws_packet(uint32_t addr, const uint32_t *w, int len)
{
  if (!in_frame)
    return;
  if (veiled)
    view(1, 3);
  veiled = 0;
  if (held_piece(w, len)) {
    if (!held_on)
      view(6, 1);
    held_on = 1;
    border_l = -shown_m;                          /* it has its borders already */
    border_r = 256 + shown_m;
    return;                                       /* and no labels: a frame with none is flat, for the light (cls_commit) */
  }
  if (held_on) {
    view(6, 0);
    held_on = 0;
  }
  while (back_at < back_n && (addr & 0x1FFFFF) == back[back_at].at) {
    int s = back[back_at].slot;
    if (pend_slot >= 0 && s > pend_slot) {
      send_slot(pend_slot);
      pend_slot = -1;
    }
    send_skipped(s);
    send_back(&back[back_at++]);
  }
  ws_packet(addr, w, len);
  if (fx_cfg) fx_packet(addr, w, len);            /* after: side tiles or borders sent just now are drawn before this one */
  to_edges(w, len);                               /* after: with the same label */
}
static void ws_packet(uint32_t addr, const uint32_t *w, int len)
{
  uint32_t off;
  if (!in_frame)
    return;
  off = (addr & 0x1FFFFF) - ot_base;
  if (pend_slot >= 0) {
    /* a slot holds the entities' primitives (added last, so first), then RenderTilemap's DR_MODE, then its tiles:
     * the side tiles go right after that DR_MODE, with its page and texture window; or, if there is none, before
     * the next slot */
    if (pend_dr || (off < 0x800 && !(off & 3))) {
      send_slot(pend_slot);
      pend_slot = -1;
    } else if (len == 2 && w[0] == slot_e1[pend_slot]) {
      pend_dr = 1;
      return;
    }
  }
  if (off >= 0x800 || (off & 3)) {
    if (hud_moved && len > 0)
      hud_to(boss_bar(w, len) ? shown_m : hud_at);
    return;
  }
  off >>= 2;
  send_skipped(off);
  cur_slot = off;
  passed = off + 1;
  if (off >= HUD_FIRST && off <= HUD_SLOT && !hud_moved) {
    send_borders();
    hud_moved = 1;
  } else if (off == HUD_SLOT + 1 && hud_moved) {
    hud_to(0);
    hud_moved = 0;
  }
  if (slot_first[off + 1] > slot_first[off]) {
    pend_slot = off;
    pend_dr = 0;
  }
}

int sotn_ws_display_width(void) { return shown_w; }

/* ---- pop-in: the stage overlay's spawn and despawn edges ---- */

static int popin_m, popin_water;          /* the margin the edges in the overlay hold, and the one its water was last set for */
static int popin_check;                   /* a state or a step of REWIND has come: look what they hold */

static int imm(uint32_t w) { return (int16_t)(w & 0xFFFF); }
static void poke(uint32_t a, uint32_t v)
{
  memcpy(R(a), &v, 4);
  if (psxCpu && psxCpu->Clear)
    psxCpu->Clear(a, 1);
}
static uint32_t with_imm(uint32_t w, int v) { return (w & 0xFFFF0000u) | (uint16_t)v; }
#define MARGIN_MAX 63                      /* why: at despawn_d */

/* ---- the merman room's water (0.13: strips of it came and went near the edges) ----
 * EntityTransparentWater (sotn-decomp st/e_transparent_water.h; Castle Entrance NO3 and NP3, and RNO3 inverted) lays a
 * row of 38-wide strips (37 inverted) by scrollX % 38: from x 304 leftward while x > 0 (inverted: from x <= 0 rightward
 * while x < 256). So the wide sides are covered or bare as the camera moves. Its code is moved out by m:
 *  normal (at A): addiu a3,a3,0x130 -> 0x130 + 2m and li a3,0x60 -> 0x60 + m (the counter now holds x + m), the
 *    three "move v0,a3" that give the strip its x -> "addiu v0,a3,-m", so the loop's "bgtz a3" stops at x <= -m;
 *  inverted (at A): "nop" (a load delay) -> "subu a3,a0,v0" taken from A+0xC, whose place becomes "addiu a3,a3,-K"
 *    (K a multiple of 37 >= m: the strips keep their place), and both "slti a3,256" -> 256 + m.
 * Found by these words only (one site in each of the three overlays, none in any other: tests/scripts/sotn_water_find.py);
 * m 0 writes the game's words back exactly. 16 prims: 12 at most are needed at m 43. */
static int water_set(uint32_t a, int m)
{
  uint32_t w = r32(a);
  if (w == 0x24E7FFDAu && a >= OVL_START + 0x50 && a + 0x58 < OVL_END) {   /* normal: addiu a3,a3,-38 at A+0x50 */
    uint32_t A = a - 0x50, s = r32(A), l = r32(A + 4);
    int mm = imm(s) - 0x130, i;
    static const uint32_t mv[3] = { 0x4C, 0x5C, 0xA8 };
    if (s >> 16 != 0x24E7 || l >> 16 != 0x3407 || r32(A + 0xA4) != 0x1CE0FFEAu || mm < 0 || mm > 240 || (mm & 1)
        || (l & 0xFFFF) != 0x60u + mm / 2)
      return 0;
    mm /= 2;
    for (i = 0; i < 3; i++)
      if (r32(A + mv[i]) != (mm ? (0x24E20000u | (uint16_t)-mm) : 0x00E01021u))
        return 0;
    if (mm != m) {
      poke(A, with_imm(s, 0x130 + 2 * m));
      poke(A + 4, with_imm(l, 0x60 + m));
      for (i = 0; i < 3; i++)
        poke(A + mv[i], m ? (0x24E20000u | (uint16_t)-m) : 0x00E01021u);
    }
    return 1;
  }
  if (w == 0x24E70025u && a >= OVL_START + 0x60 && a + 0x24 < OVL_END) {    /* inverted: addiu a3,a3,37 at A+0x60 */
    uint32_t A = a - 0x60, s1 = r32(A + 0x30), s2 = r32(A + 0x80);
    int mm = imm(s1) - 256, k;
    if (r32(A) != 0x96030030u || r32(A + 8) != 0x10600002u || r32(A + 0x10) != 0x340700A0u
        || s1 >> 16 != 0x28E3 || s2 != (0x28E20000u | (s1 & 0xFFFF)) || mm < 0 || mm > 120)
      return 0;
    if (mm ? (r32(A + 4) != 0x00823823u || r32(A + 0xC) >> 16 != 0x24E7) : (r32(A + 4) != 0 || r32(A + 0xC) != 0x00823823u))
      return 0;
    if (mm != m) {
      k = (m + 36) / 37 * 37;
      poke(A + 4, m ? 0x00823823u : 0);
      poke(A + 0xC, m ? (0x24E70000u | (uint16_t)-k) : 0x00823823u);
      poke(A + 0x30, with_imm(s1, 256 + m));
      poke(A + 0x80, with_imm(s2, 256 + m));
    }
    return 1;
  }
  return 0;
}

/* ---- scenery the game puts in at a column of its own (0.28) ----
 * Two more things that go by a fixed column just outside the PS1's picture, so in the wide strips they came in at once. Each is
 * known by its words, and m 0 writes the game's back exactly.
 *  Houses behind the windows (Olrox's Quarters and his own room, Death Wing's Lair, the Nightmare; the only four on the disc):
 *    one each 256 columns, worked out in 3D each frame while its place is within 512 columns (addiu v0,v0,512 / andi v0,v0,0xffff /
 *    sltiu v0,v0,1025, a at the last). At 512 its wall begins at column 273. A house goes 5/9 of a column for one of the camera's,
 *    so 2m more put that outside the strip.
 *  The forest a new game begins in (stage 0x41) has three planters for its bushes, for the big trees in front and for the far
 *    ones, each with its own list and its own speed: s = camera * speed + 288 (352 for the big ones), and once that comes to the
 *    next tree's place it is put at 288 (368) + (s - its place). Now both lines stand m further out, and 16 more where a tree is wider
 *    than they allow for (the far ones came in 8 columns late on the PS1 too). The game adds what s is past the place where it should
 *    take it away: a step at most there, but as wide as the margin for what is planted late (a room that begins, a width just set),
 *    so with a margin the two change sides. */
static int scenery_set(uint32_t a, int m)
{
  uint32_t w = r32(a);
  if ((w & 0xFFFF0000u) == 0x2C420000u && a >= OVL_START + 8 && r32(a - 4) == 0x3042FFFFu && r32(a - 8) == 0x24420200u) {
    int mm = (int)(w & 0xFFFF) - 1025;
    if (mm < 0 || mm > 2 * MARGIN_MAX || (mm & 1))
      return 0;
    if (mm != 2 * m)
      poke(a, with_imm(w, 1025 + 2 * m));
    return 1;
  }
  if ((w >> 16 == 0x2453 || w >> 16 == 0x2454) && a + 0x54 < OVL_END) {      /* addiu s3 (s4), v0, 288 (352) */
    int big = w >> 16 == 0x2454, r = big ? 20 : 19, mm = imm(w) - (big ? 352 : 288), more = big ? 0 : 16;
    uint32_t b = a + (big ? 0x4C : 0x44), theirs = 0x00021023u | (uint32_t)r << 21, ours = 0x00401023u | (uint32_t)r << 16;   /* subu v0,s,v0; subu v0,v0,s */
    if (mm < 0 || mm > MARGIN_MAX + more || r32(a + 8) != (0x3002FFFFu | (uint32_t)r << 21) || r32(a + 12) != 0x0043102Bu
        || r32(b) != (mm ? ours : theirs) || r32(b + 4) != (0x24420000u | (uint32_t)((big ? 368 : 288) + mm)))
      return 0;
    if (m)
      m += more;
    if (mm != m) {
      poke(a, with_imm(w, (big ? 352 : 288) + m));
      poke(b, m ? ours : theirs);
      poke(b + 4, 0x24420000u | (uint32_t)((big ? 368 : 288) + m));
    }
    return 1;
  }
  return 0;
}

/* A despawn check, addiu r, s, D / andi r, r, 0xffff / sltiu r, r, 2D + 0x101 (the last at a): further than D outside the
 * game's picture a thing is taken away, or held still. Its D, or 0 if this is none.
 * The game has two (sotn-decomp st/st_update.h): D 64, and 128 for most enemies, some of which begin a step outside the edge
 * they are made at. With a margin both look alike: 128 is 64 with a margin of 64. So D itself has to say which it is, and a
 * margin stays under 64. Until 0.26 (since 0.4) 128 was taken for 64 and set to 64 + m, at 16:9 and back in 4:3 after it:
 * the Wargs of the first Castle Entrance begin 32 further out, so they were gone in the frame they were made in. */
#define DESPAWN_FAR 0x80
static int despawn_d(uint32_t a)
{
  uint32_t p, q, w;
  int D;
  if (a < OVL_START + 8 || a >= OVL_END)
    return 0;
  w = r32(a), q = r32(a - 4), p = r32(a - 8);
  D = imm(p);
  return w >> 26 == 0x0B && q >> 26 == 0x0C && (q & 0xFFFF) == 0xFFFF && p >> 26 == 0x09
      && D >= 0x40 && D <= DESPAWN_FAR + MARGIN_MAX && (int)(w & 0xFFFF) == 2 * D + 0x101 ? D : 0;
}

/* margin m (0 = the game's own edges, -1 as they are): every spawn pair and despawn check in the overlay set for it,
 * whichever margin they hold now (popin_m: what they hold after it); and for wm the merman room's water (0.13), the houses and the
 * first forest's planters (0.28) */
static int popin_set(int m, int wm)
{
  uint32_t a, n = 0;
  int held = -1;
  for (a = OVL_START; a < OVL_END; a += 4) {
    uint32_t w = r32(a);
    int op = w >> 26, v = imm(w), k;
    n += water_set(a, wm) + scenery_set(a, wm);
    /* spawn: addiu r, s, -(64 + m) and addiu r2, s, 320 + m, same source, within 8 instructions */
    if (op == 0x09 && v <= -0x40 && v >= -0x40 - 120) {
      int mm = -0x40 - v;
      for (k = -8; k <= 8; k++) {
        uint32_t b = a + 4 * k, x;
        if (!k || b < OVL_START || b >= OVL_END)
          continue;
        x = r32(b);
        if (x >> 26 == 0x09 && ((x >> 21) & 31) == ((w >> 21) & 31) && imm(x) == 0x140 + mm) {
          if (held < 0)
            held = mm;
          if (m >= 0 && mm != m) {
            poke(a, with_imm(w, -0x40 - m));
            poke(b, with_imm(x, 0x140 + m));
          }
          n++;
          break;
        }
      }
    }
    /* despawn: D 64 + m, or 128 + m. A 128 that an older version left at 64 + m in a state stands 11 instructions after a 64
     * one, as nothing else does (every overlay on the disc looked through): it is put right whatever m is, as it hangs on no list */
    if (op == 0x0B && (v = despawn_d(a)) != 0) {
      int near = despawn_d(a - 0x2C), far = v >= DESPAWN_FAR || (near && near < DESPAWN_FAR);
      int D = m >= 0 ? (far ? DESPAWN_FAR : 0x40) + m : far && v < DESPAWN_FAR ? v + 0x40 : v;
      if (D != v) {
        poke(a - 8, with_imm(r32(a - 8), D));
        poke(a, with_imm(w, 2 * D + 0x101));
      }
      n++;
    }
  }
  popin_m = m >= 0 ? m : held > 0 ? held : 0;
  return (int)n;
}

/* When the edges may move (0.27). The game makes a room's things from a list sorted by x, with one
 * pointer into it that goes along with the edges (sotn-decomp st/create_entity.h): on the way in it makes what lies between them,
 * then what the edge ahead passes. When he turns round, the pointer is looked for just outside the other edge. So an edge moved
 * in the middle of a room leaves out whatever lies between its old place and its new one, until he has been away and back.
 * Until 0.26 that happened behind 41 of the 99 ways into another area, whose code was looked through only once he could move
 * there, and in any room in which the width was changed. So they move only while no room is made: as an area begins (its code has
 * been read by then, and the game makes the first room two steps later), and at a door while the picture still fades out. In
 * between, and in a state or after a step of REWIND from another width, a room keeps the edges it was made with. The water and
 * the houses are drawn anew each frame and hang on no list, and a planter that is moved plants at once what it has passed: they
 * go with the picture at once. */
static void popin_tick(int m)
{
  uint32_t step = r32(A_GAMESTEP);
  int play = rs32(A_GAMESTATE) == 2, begins = play && step < 3;
  int door = play && step == 3 && r32(A_ENGSTEP) == 3 && r32(A_MENUSTEP) < 3;
  if (begins || (door && (popin_check || m != popin_m)))
    popin_set(m, m);
  else if (popin_check || m != popin_water)
    popin_set(-1, m);
  popin_water = m;
  popin_check = 0;
}

/* ---- framed rooms (0.6): the camera stops m short of each edge ----
 * dra's func_800F0CD8 (sotn-decomp dra/5087C.c, "block_25") keeps g_Tilemap.scrollX in x .. width - 256. Its clamp,
 * 0x800F105C..0x800F11EC (101 words), is replaced by our own (core/ws/sotn_cam.s): the same clamp with both bounds
 * moved in by m when the camera's bounds (x .. width) are at least 256 + 2m wide, else the game's own (a one-screen
 * room, a boss's arena: those get borders, below). Decided inside the game's code each time it runs, so a room change
 * is never a frame late. Put in only over the game's own words (checked by a hash: nothing of the game is kept here);
 * off is the same block with m = 0, which does exactly what the game's did, so it is never taken out.
 * 0.26: he stands where he does on the PS1 (until then he came into wide rooms m too far in, and hopped back after arriving
 * in an area): the block keeps how far our camera stands from the game's, in the low byte of scrollX's fraction, and works
 * the game's own clamp out with that (sotn_cam.s says how). A state saved by 0.6 to 0.25 brings that block back with it, so
 * it is known by its hash too and gets the new one. */
#define CAM_AT 0x800F105Cu
#define CAM_N 101
/* core/ws/sotn_cam.s, assembled by tests/scripts/sotn_cam_asm.sh */
#define CAM_MM_AT 51   /* ori t7, zero, MM */
#define CAM_LIM_AT 50  /* slti t0, t0, LIM */
static const uint32_t cam_block[CAM_N] = {
  0x3C018007, 0x3C078009, 0x8C2A30C0, 0x8C2B30C8, 0x8CE3740C, 0x8CE473F0,
  0x842E308E, 0x802F308C, 0x942233DA, 0x31C8007F, 0x11000009, 0x008A4026,
  0x01024025, 0x11000006, 0x01644023, 0x39080001, 0x384900FF, 0x01094025,
  0x15000002, 0x00000000, 0x00007825, 0x004F1021, 0x01434021, 0x0088482A,
  0x15200009, 0x01406025, 0x256CFF00, 0x01834021, 0x0104482A, 0x15200004,
  0x00000000, 0x00836023, 0x1000000D, 0x00601025, 0x1240000B, 0x8C2930A4,
  0x340D0001, 0x112D0008, 0x3C058013, 0x8CA575A4, 0x00886823, 0x01A54821,
  0x01A96826, 0x05A10002, 0x00000000, 0x00491021, 0x2408FF80, 0x15E80002,
  0x016A4023, 0x008C1023, 0x29080156, 0x340F002B, 0x014B4825, 0x3129007F,
  0x01094025, 0x1500000A, 0x01806825, 0x014F6821, 0x018D402A, 0x15000006,
  0x2569FF00, 0x012F4823, 0x012C402A, 0x15000002, 0x01206825, 0x01806825,
  0x01AC4023, 0xA42D308E, 0xA028308C, 0x00481023, 0x1000001E, 0xA42233DA,
  0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000,
  0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000,
  0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000,
  0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000,
  0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000,
};
#define CAM_ORIG_HASH 0xEAC61279u   /* FNV-1a of the game's 101 words there (only the hash is kept) */
#define CAM_OLD_HASH 0xA9E13ECDu    /* 0.6 to 0.25's block, its numbers (LIM in word 9, MM in word 12) left out */
/* branches into the block from outside: none */
static int cam_m = -1;                    /* the m the block holds, -1 not ours (the game's, or unknown) */

/* of the words there now; those of words a and b without their number (the low half), -1 none */
static uint32_t cam_hash(int a, int b_)
{
  uint32_t h = 2166136261u;
  int k, b;
  for (k = 0; k < CAM_N; k++) {
    uint32_t x = r32(CAM_AT + 4 * k);
    if (k == a || k == b_)
      x &= 0xFFFF0000u;
    for (b = 0; b < 4; b++)
      h = (h ^ ((x >> (8 * b)) & 255)) * 16777619u;
  }
  return h;
}

/* is our block there (whatever m)? then its m, else -1 */
static int cam_ours(void)
{
  int k;
  for (k = 0; k < CAM_N; k++) {
    uint32_t x = r32(CAM_AT + 4 * k), w = cam_block[k];
    if (k == CAM_MM_AT || k == CAM_LIM_AT)
      x &= 0xFFFF0000u, w &= 0xFFFF0000u;
    if (x != w)
      return -1;
  }
  return r32(CAM_AT + 4 * CAM_MM_AT) & 0xFFFF;
}

static void cam_tick(int m)
{
  int now = cam_ours(), k;
  cam_m = now;
  if (now == m)
    return;
  if (now < 0) {
    if (cam_hash(9, 12) == CAM_OLD_HASH) {
      if (r32(CAM_AT + 4 * 12) & 0xFFFF)    /* that camera stood m off and nothing says so: he goes where g_PlayerX says */
        poke(A_TILEMAP + 8, (r32(A_TILEMAP + 8) & 0xFFFF0000u) | 0x80);
    } else if (!m || cam_hash(-1, -1) != CAM_ORIG_HASH)
      return;                               /* off and the game's own code there; or not the words we know: left alone */
  }
  for (k = 0; k < CAM_N; k++) {
    uint32_t w = cam_block[k];
    if (k == CAM_MM_AT) w = (w & 0xFFFF0000u) | (uint16_t)m;
    if (k == CAM_LIM_AT) w = (w & 0xFFFF0000u) | (uint16_t)(256 + 2 * m);
    if (r32(CAM_AT + 4 * k) != w)
      poke(CAM_AT + 4 * k, w);
  }
  cam_m = m;
}

/* how far our camera stands from the game's, as the block left it */
static int cam_off(void)
{
  uint32_t s = r32(A_TILEMAP + 8);
  return (s >> 16) & 0x7F ? (int8_t)s : 0;
}

/* how far short of the edges the block's camera stops in the room he is in, by the block's own rule */
static int cam_margin(int m)
{
  int32_t x = rs32(A_TILEMAP + 0x3C), w = rs32(A_TILEMAP + 0x44);
  return w - x >= 256 + 2 * m && !((x | w) & 0x7F) ? m : 0;
}

/* In three stages (the Nightmare, Richter's, Dracula's) the game itself stops him 8 short of the screen's edges, which are the
 * room's there: dra's CheckWallRight and CheckWallLeft (sotn-decomp dra/6BF64.c). Our camera's screen ends m short of the
 * room, so he couldn't go as far as in 4:3 (0.26). Four numbers: 0xF8 twice, 9 and 8. */
static void edge_tick(int m)
{
  static const uint32_t at[4] = { 0x8010D078u, 0x8010D080u, 0x8010D330u, 0x8010D338u };   /* slti, li; slti, li */
  uint32_t s = r32(0x800974A0u), w0 = r32(at[0]);
  int now = imm(w0) - 0xF8, d = cam_off();
  m = cam_margin(m);
  if (d < 0) d = -d;
  if (d > m) m = d;                         /* the setting has just changed: for a frame more he stands where the last one had him */
  if (s != 0x12 && s != 0x18 && s != 0x38) m = 0;
  if (now == m || w0 >> 16 != 0x2842 || now < 0 || now > 128
      || r32(at[1]) != (0x34030000u | (0xF8 + now)) || r32(at[2]) != (0x28420000u | (uint16_t)(9 - now))
      || r32(at[3]) != (now ? 0x24030000u | (uint16_t)(8 - now) : 0x34030008u))
    return;                                 /* as wanted; or not the game's code */
  poke(at[0], 0x28420000u | (0xF8 + m));
  poke(at[1], 0x34030000u | (0xF8 + m));
  poke(at[2], 0x28420000u | (uint16_t)(9 - m));
  poke(at[3], m ? 0x24030000u | (uint16_t)(8 - m) : 0x34030008u);
}

/* A new game's first steps into the castle (0.26): the script that brings him through the gate (sotn-decomp
 * st/no3/e_outdoor_ents.c, EntityCastleDoorTransition) sets him 8 from the left edge of the screen, the room's there. Our
 * screen begins m further in. The only script that puts him on the screen by a number in a wide room and can be seen. */
static void gate_tick(int m)
{
  const uint32_t at = 0x801BC838u;          /* li v0, 8; lui at, 0x8007; sh v0, PLAYER.posX.i.hi */
  uint32_t w, want = m ? 0x24020000u | (uint16_t)(8 - m) : 0x34020008u;
  if (r32(0x800974A0u) != 0x41 || r32(at + 4) != 0x3C018007u || r32(at + 8) != 0xA42233DAu)
    return;
  w = r32(at);
  if (w != want && (w == 0x34020008u || w >> 16 == 0x2402))
    poke(at, want);
}

/* ---- each frame ---- */
void sotn_ws_frame(int framed) { cfg_framed = !!framed; }

void sotn_ws_config(int width, int popin)
{
  cfg_w = width >= 256 && width <= 512 ? width & ~1 : 0;
  cfg_popin = popin;
  sotn_sides_config(cfg_w);
}

/* 0.5, REWIND: in play, where the game draws both its frames each frame (VRAM x 0-511, y 0-255) */
int sotn_ws_playing(void) { return psxRegs.ptrs.psxM && is_sotn() && r32(A_GAMESTATE) == 2; }

/* a rewind step (0.5): the state is the same game a moment ago, so the wide picture stays on; the overlay is looked at again */
void sotn_ws_loaded(void)
{
  popin_check = 1;
  in_frame = back_n = back_at = 0;
  pend_slot = -1;
  room.w = 0;
  hud_at = HUD_UNSET;
  sotn_sides_loaded();
}

void sotn_ws_reset(void)
{
  popin_check = 1;                        /* a state may hold the edges moved, by another setting */
  in_frame = back_n = back_at = 0;
  pend_slot = -1;
  hud_moved = hud_dx = 0;
  hud_at = HUD_UNSET;
  room.w = 0;
  veiled = 0;
  held_on = 0;
  if (shown_w) {
    shown_w = shown_m = 0;
    sotn_ws_chain = 0;
    gpulib_sotn_ws_set(0);
  }
  want_frames = 0;
  sotn_sides_loaded();
}

int sotn_ws_tick(void)
{
  int want = 0, sotn = is_sotn();
  if (cfg_w && sotn) {
    uint32_t st = gpulib_sotn_ws_status();
    want = ((st >> 16) & 7) == 0 && !(st & ((1u << 21) | (1u << 19) | (1u << 23)))
      && rs32(A_GAMESTATE) == 2;
  }
  if (want && !shown_w) {
    if (++want_frames >= 2) {               /* the mode has held a moment */
      shown_w = cfg_w;                      /* before: the shown width is worked out again inside */
      shown_m = (cfg_w - 256) / 2;
      hud_moved = hud_dx = veiled = 0;
      hud_at = HUD_UNSET;
      if (!gpulib_sotn_ws_set(cfg_w)) {
        shown_w = shown_m = 0;
        gpulib_sotn_ws_set(0);
      }
      want_frames = 0;
    }
  } else if (!want && shown_w) {
    shown_w = shown_m = 0;
    gpulib_sotn_ws_set(0);
    want_frames = 0;
  } else
    want_frames = 0;
  sotn_ws_chain = shown_w != 0;
  if (sotn) {
    int m = cfg_framed && cfg_w ? (cfg_w - 256) / 2 : 0;   /* the setting, not what's shown: a pause (4:3 a moment) mustn't move the camera */
    cam_tick(m);
    edge_tick(m);
    gate_tick(m);
  }
  if (sotn && ((cfg_w && cfg_popin) || popin_m || popin_water || popin_check)) {
    int m = cfg_w && cfg_popin ? (cfg_w - 256) / 2 : 0;
    popin_tick(m < MARGIN_MAX ? m : MARGIN_MAX);              /* the app's widest is 342, so 43 */
  }
  return shown_w;
}

int sotn_ws_info(char *out, int n)
{
  int sm, si = sotn_sides_info(&sm);
  return snprintf(out, n, "wide: setting %d, shown %d, side tiles %d, backdrops %d, pop-in margin %d (%d edges), rooms %s, camera margin %d, borders %d, sides %d (%d)\n",
    cfg_w, shown_w, ntiles, shown_w ? back_n : 0, popin_m, is_sotn() ? popin_set(-1, popin_water) : 0, cfg_framed ? "framed" : "open", cam_m, cfg_borders, sm, si);
}
