/*
 * Symphony of the Night Dual (0.4): a wider copy of the frame, for psx_gpu. FF7 Decomp's wide pass
 * (Final Fantasy VII\ff7-decomp\core\psx_gpu_wide.c, by way of Parasite Eve Dual's copy) with its layout changed for
 * SotN's frames: two 256-wide buffers side by side (VRAM x 0-255 and 256-511, rows 0-255) instead of FF7's 320-wide
 * buffers one above the other. Included by psx_gpu_if.c after psx_gpu_parse.c (it uses their static helpers).
 *
 * While on, every primitive drawn inside one of the two frames is drawn twice: into VRAM exactly as the game asks, so
 * VRAM, textures and all, stays as on a PS1; and into wide_buf, where frame f's picture is wide_w columns from
 * x = f * 512, with the game's 256 columns in its middle (wide_m columns either side). A drawing area or fill that
 * reaches the frame's left or right edge reaches the wide frame's edge instead, so what the game draws past its
 * 256 columns (and VRAM clips away) lands in the sides. An untextured rectangle over the frame's whole width (fades,
 * flashes) is stretched to the wide edges; 0.8: one that reaches either edge reaches the wide edge (0.28: which ones, wide_rect_ends). Textures
 * always come from VRAM. VRAM uploads into a frame are copied across moved (wide_sync); a copy of a whole frame to the other copies the wide
 * frame (wide_copy).
 *
 * wv_dx moves what is drawn from now on, in the command stream's order (wide_view): sotn_ws.c sets it to -wide_m
 * for the HUD's ordering-table slot, so the HUD sits at the wide picture's left edge, and back to 0 after it.
 */

#define WIDE_FRAMES_W 512        /* the two frames' columns in VRAM */
#define WIDE_FRAMES_H 256

#define WT_VRAM 1
#define WT_WIDE 2

static u16 *wide_mem, *wide_buf;
static int wide_w, wide_m;
static int wide_was;             /* 0.37: the last width there was: the pictures stay in wide_buf once it's off */
extern const u16 *sotn_border_px;        /* sotn_sides.c: the borders out of the game's graphics */
#define BORDER_W 80                      /* sotn_ws.h */
static int wv_s, wv_l, wv_r, wv_dx, wv_t = WT_VRAM | WT_WIDE;
static int wv_lo, wv_hi;         /* 0.28: what is drawn touches only the picture's columns wv_lo to wv_hi - 1 (the game's own are 0 to 255); both 0: any */
static int wv_shake;             /* 0.28: how far to the right the game shakes its picture in this frame: what reaches an edge but for that reaches it */
static int wv_held;              /* 0.24: the whole kept picture is in the wide frame already (held_draw), what comes now goes to VRAM only */
static int wide_nosync;
static u32 wide_saved_mask, wide_saved_dirty[3];

/* gpulib (patched by core/ws/patch_core.py): the picture to show, and how sotn_ws.c reaches this renderer */
extern uint16_t *gpulib_sotn_wide_vram;
extern void (*gpulib_sotn_wide_set)(int w, int m);
extern void (*gpulib_sotn_wide_view)(const int16_t *v);
extern int (*gpulib_sotn_wide_copy)(int sx, int sy, int dx, int dy, int w, int h);

/* frame f's shift: VRAM column x of the frame goes to wide column x + wide_shift(f) */
static int wide_shift(int f) { return f * 512 + wide_m - f * 256; }

static void wide_save_dirty(psx_gpu_struct *psx_gpu)
{
  wide_saved_dirty[0] = psx_gpu->dirty_textures_4bpp_mask;
  wide_saved_dirty[1] = psx_gpu->dirty_textures_8bpp_mask;
  wide_saved_dirty[2] = psx_gpu->dirty_textures_8bpp_alternate_mask;
}

/* drawing into wide_buf touches no VRAM: whatever it marked as changed in the texture caches is put back */
static void wide_restore_dirty(psx_gpu_struct *psx_gpu)
{
  psx_gpu->dirty_textures_4bpp_mask = wide_saved_dirty[0];
  psx_gpu->dirty_textures_8bpp_mask = wide_saved_dirty[1];
  psx_gpu->dirty_textures_8bpp_alternate_mask = wide_saved_dirty[2];
}

/* switch to wide_buf with the drawing area moved and stretched; 0 if this area isn't inside one frame. Sets wv_s
 * (the shift for this primitive), wv_l and wv_r (the wide frame's columns). */
static int wide_enable(psx_gpu_struct *psx_gpu)
{
  s32 x1 = psx_gpu->saved_viewport_start_x, x2 = psx_gpu->saved_viewport_end_x;
  int f, fl;
  if (!wide_w || wv_held || !(wv_t & WT_WIDE) || x2 >= WIDE_FRAMES_W || x1 > x2
      || psx_gpu->saved_viewport_end_y >= WIDE_FRAMES_H)
    return 0;
  f = x1 >= 256;
  fl = f * 256;
  if (x2 >= fl + 256)
    return 0;                       /* an area across both frames: not a frame's drawing */
  wv_l = f * 512;
  wv_r = wv_l + wide_w;
  wv_s = wide_shift(f) + wv_dx;
  x1 = x1 <= fl ? wv_l : x1 + wv_s;
  x2 = x2 >= fl + 255 ? wv_r - 1 : x2 + wv_s;
  if (x1 < wv_l)
    x1 = wv_l;
  if (x2 > wv_r - 1)
    x2 = wv_r - 1;
  if (wv_lo < wv_hi) {
    if (x1 < wv_l + wide_m + wv_lo)
      x1 = wv_l + wide_m + wv_lo;
    if (x2 > wv_l + wide_m + wv_hi - 1)
      x2 = wv_l + wide_m + wv_hi - 1;
  }
  if (x1 > x2)
    return 0;
  psx_gpu->vram_out_ptr = wide_buf;
  psx_gpu->viewport_start_x = x1;
  psx_gpu->viewport_end_x = x2;
  wide_saved_mask = psx_gpu->viewport_mask;
  psx_gpu->viewport_mask = 0xFFFFFFFF;   /* the coarse cull is against VRAM's area: drawn, then clipped */
  wide_save_dirty(psx_gpu);
  return 1;
}

static void wide_disable(psx_gpu_struct *psx_gpu)
{
  psx_gpu->vram_out_ptr = psx_gpu->vram_ptr;
  psx_gpu->viewport_start_x = psx_gpu->saved_viewport_start_x;
  psx_gpu->viewport_end_x = psx_gpu->saved_viewport_end_x;
  psx_gpu->viewport_mask = wide_saved_mask;
  wide_restore_dirty(psx_gpu);
}

/* a rectangle (vertices TL TR BL BR, relative to the drawing offset ox) over its frame's whole width, but for the shake */
static int wide_full_rect(const vertex_struct *v, int ox)
{
  int a = v[0].x + ox, b = v[1].x + ox, fl = ox >= 256 ? 256 : 0, s = wv_shake;
  return v[0].x == v[2].x && v[1].x == v[3].x && v[0].y == v[1].y && v[2].y == v[3].y &&
    ((a <= fl && b >= fl + 256) || (b <= fl && a >= fl + 256) || (a - s <= fl && b - s >= fl + 256) || (b - s <= fl && a - s >= fl + 256));
}

static void do_triangle_w(psx_gpu_struct *psx_gpu, vertex_struct *vertexes, u32 cmd)
{
  vertex_struct wv[3] __attribute__((aligned(16)));
  memcpy(wv, vertexes, sizeof(wv));
  if (wv_t & WT_VRAM)
    do_triangle(psx_gpu, vertexes, cmd);
  if (!wide_enable(psx_gpu))
    return;
  wv[0].x += wv_s;
  wv[1].x += wv_s;
  wv[2].x += wv_s;
  do_triangle(psx_gpu, wv, cmd);
  wide_disable(psx_gpu);
}

static void do_quad_w(psx_gpu_struct *psx_gpu, vertex_struct *vertexes, u32 cmd, int may_stretch)
{
  vertex_struct wv[4] __attribute__((aligned(16)));
  int i, stretch, fl;
  memcpy(wv, vertexes, sizeof(wv));
  if (wv_t & WT_VRAM)
    do_quad(psx_gpu, vertexes, cmd);
  if (!wide_enable(psx_gpu))
    return;
  stretch = may_stretch && wide_full_rect(wv, psx_gpu->offset_x);
  fl = psx_gpu->offset_x >= 256 ? 256 : 0;
  for (i = 0; i < 4; i++)
    wv[i].x += !stretch ? wv_s : wv[i].x + psx_gpu->offset_x < fl + 128 ? wv_l - fl - abs(wv_shake) : wv_l - fl + 2 * wide_m + abs(wv_shake);
  do_quad(psx_gpu, wv, cmd);
  wide_disable(psx_gpu);
}

/* An untextured rectangle, columns x to r - 1 and rows y to b - 1 of its frame, c its first word: which of the wide picture's edges it goes on to, 1 the
 * left, 2 the right. Since 0.8 every one that came to an edge of the game's picture did. 0.28, by what they are:
 *   the Underground Caverns' water (the two castles' colours): none. sotn_back.c lays what is missing: it knows where a pool ends;
 *   drops, sparks, blood, single shadows (narrow, but for black ones that hide something: the clock room's): they end where they end. They had
 *     become streaks at the edge;
 *   the whole width: both. A flash of the game's can end at column 254. So does the long shadow in the Libraries, and while the camera moves it
 *     stands as many columns off as the camera went: a notch at the edge of the game's picture, which would be in the middle of a wide one;
 *   see-through and not as high as the picture: a light round something (Doppleganger 10 as he dies), no flash. It ends where it ends.
 * One that comes to an edge but for the screen's shake comes to it. */
static int wide_rect_ends(int x, int r, int y, int b, u32 c)
{
  u32 colour = c & 0xFFFFFF, veil = c >> 25 & 1;
  int s = wv_shake;
  if (veil && (colour == 0x201000 || colour == 0x180810))
    return 0;
  if (r <= 0 || x >= 256 || (r - x < 32 && (veil || colour || r - x < 8)))
    return 0;
  if ((x <= 0 && r >= 255) || (x <= s && r >= 255 + s) || (r - x == 255 && x > -32 && x < 32))
    return 3;
  if (veil && (y > 20 || b < 227))
    return 0;
  return (x <= 0 || x <= s) | (r >= 256 || r >= 256 + s) << 1;
}

/* a sprite at absolute (x, y); a second time into wide_buf */
static void sprite_w(psx_gpu_struct *psx_gpu, s32 x, s32 y, u32 u, u32 v, s32 w, s32 h,
  u32 cmd, u32 color)
{
  if (!wide_enable(psx_gpu))
    return;
  render_sprite(psx_gpu, x + wv_s, y, u, v, &w, &h, cmd, color);
  wide_disable(psx_gpu);
}

static void textured_sprite_w(psx_gpu_struct *psx_gpu, const u32 *list,
  s32 width, s32 height, u32 *cpu_cycles_sum, u32 *cpu_cycles)
{
  s32 x = sign_extend_11bit(list[1] + psx_gpu->offset_x);
  s32 y = sign_extend_11bit((list[1] >> 16) + psx_gpu->offset_y);
  s32 w2 = width, h2 = height;
  u8 v = (list[2] >> 8) & 0xff;
  u8 u = list[2] & 0xff;

  set_clut(psx_gpu, list[2] >> 16);

  if (wv_t & WT_VRAM)
    render_sprite(psx_gpu, x, y, u, v, &width, &height, list[0] >> 24, list[0]);
  gput_sum(*cpu_cycles_sum, *cpu_cycles, gput_sprite(width, height));
  sprite_w(psx_gpu, x, y, u, v, w2, h2, list[0] >> 24, list[0]);
}

/* a line (absolute vertices) into VRAM, then into wide_buf */
static void line_w(psx_gpu_struct *psx_gpu, vertex_struct *vertexes, u32 cmd, u32 color)
{
  vertex_struct wv[2] __attribute__((aligned(16)));
  memcpy(wv, vertexes, sizeof(wv));
  if (wv_t & WT_VRAM)
    render_line(psx_gpu, vertexes, cmd, color, 0);
  if (!wide_enable(psx_gpu))
    return;
  wv[0].x += wv_s;
  wv[1].x += wv_s;
  render_line(psx_gpu, wv, cmd, color, 0);
  wide_disable(psx_gpu);
}

/* a fill: each frame's part the same in wide_buf, moved, reaching the wide edges where it reaches the frame's */
static void fill_w(psx_gpu_struct *psx_gpu, u32 x, u32 y, u32 w, u32 h, u32 color)
{
  int f;
  x &= ~0xF;
  w = (w + 0xF) & ~0xF;
  if (!wide_w || !w || !h || y >= WIDE_FRAMES_H)
    return;
  if (y + h > WIDE_FRAMES_H)
    h = WIDE_FRAMES_H - y;
  for (f = 0; f < 2; f++) {
    u32 fl = f * 256, a = x > fl ? x : fl, b = x + w < fl + 256 ? x + w : fl + 256, x1, x2;
    if (a >= b)
      continue;
    x1 = a == fl ? (u32)f * 512 : a + wide_shift(f);
    x2 = b == fl + 256 ? (u32)(f * 512 + wide_w) : b + wide_shift(f);
    wide_save_dirty(psx_gpu);
    psx_gpu->vram_out_ptr = wide_buf;
    do_fill(psx_gpu, x1, y, x2 - x1, h, color);
    psx_gpu->vram_out_ptr = psx_gpu->vram_ptr;
    wide_restore_dirty(psx_gpu);
  }
}

/* VRAM inside a frame changed by a copy or an upload: the same pixels into wide_buf, moved */
static void wide_sync(int x, int y, int w, int h)
{
  int r, f, y2 = y + h;
  if (!wide_w || wide_nosync || y >= WIDE_FRAMES_H)
    return;
  if (y2 > WIDE_FRAMES_H)
    y2 = WIDE_FRAMES_H;
  for (f = 0; f < 2; f++) {
    int fl = f * 256, a = x > fl ? x : fl, b = x + w < fl + 256 ? x + w : fl + 256;
    if (a >= b)
      continue;
    for (r = y; r < y2; r++)
      memcpy(wide_buf + r * 1024 + a + wide_shift(f), egpu.vram_ptr + r * 1024 + a, (b - a) * 2);
  }
}

/* 0.24: while the next area or a boss's arena loads, for one to three seconds, the game
 * shows its last picture: it copies frame A to VRAM (0, 256) and draws that back as sixteen triangles round the middle
 * (sotn-decomp dra/game_handlers.c, Play_LoadStageChr). Only its own 256 columns came back, with the HUD at its 4:3 place, so the
 * sides went black, the borders vanished and the HUD jumped inward. Now the wide frame is kept beside each such copy and drawn in
 * the triangles' place (wide_view 6); VRAM gets the triangles as ever. The last HELD are kept, each known by the copy in VRAM it
 * goes with (but its last column, which the triangles leave black): REWIND and states go back into a load, and bring back VRAM only. */
#define HELD 4
#define HELD_H 240
static struct wide_held { u16 *wide, *copy; int w; } held[HELD];
static int held_at;

/* the one that goes with what VRAM (0, 256) holds now, at this width; NULL: none */
static struct wide_held *held_find(void)
{
  int i, r;
  for (i = 0; i < HELD; i++) {
    struct wide_held *h = &held[(held_at + HELD - 1 - i) % HELD];      /* the newest first */
    if (!h->wide || h->w != wide_w)
      continue;
    for (r = 0; r < HELD_H; r++)
      if (memcmp(h->copy + r * 256, egpu.vram_ptr + (256 + r) * 1024, 255 * 2))
        break;
    if (r == HELD_H)
      return h;
  }
  return NULL;
}

/* frame f has just been copied to VRAM (0, 256) */
static void held_take(int f)
{
  struct wide_held *h = held_find();       /* REWIND goes over the same copy again */
  int r;
  if (!h) {
    h = &held[held_at];
    if (!h->wide) {
      h->wide = malloc((512 + 256) * HELD_H * 2);
      if (!h->wide)
        return;
      h->copy = h->wide + 512 * HELD_H;
    }
    held_at = (held_at + 1) % HELD;
  }
  for (r = 0; r < HELD_H; r++) {
    memcpy(h->wide + r * 512, wide_buf + r * 1024 + f * 512, wide_w * 2);
    memcpy(h->copy + r * 256, egpu.vram_ptr + (256 + r) * 1024, 256 * 2);
  }
  h->w = wide_w;
}

/* the kept picture into the frame being drawn, the rows of its drawing area; 0: there is none, and the triangles are drawn as they are */
static int held_draw(void)
{
  const struct wide_held *h = held_find();
  int r, f = egpu.viewport_start_x >= 256;
  if (!h)
    return 0;
  for (r = egpu.viewport_start_y < 0 ? 0 : egpu.viewport_start_y; r <= egpu.viewport_end_y && r < HELD_H; r++)
    memcpy(wide_buf + r * 1024 + f * 512, h->wide + r * 512, wide_w * 2);
  return 1;
}

/* a VRAM copy of a whole frame's rows to the other frame: the same wide rows. 0 = not one. */
static int wide_copy(int sx, int sy, int dx, int dy, int w, int h)
{
  int r;
  if (wide_w && wide_m && (sx == 0 || sx == 256) && sy == 0 && dx == 0 && dy == 256 && w == 256 && h >= HELD_H)
    held_take(sx >> 8);
  if (!wide_w || (sx != 0 && sx != 256) || (dx != 0 && dx != 256) || w != 256
      || sy + h > WIDE_FRAMES_H || dy + h > WIDE_FRAMES_H)
    return 0;
  for (r = 0; r < h; r++)
    memmove(wide_buf + (dy + r) * 1024 + dx * 2, wide_buf + (sy + r) * 1024 + sx * 2, wide_w * 2);
  return 1;
}

/* 0.21, the lighting effects (GameFx.java): what every pixel of a wide frame is, for the frame's shader. sotn_ws.c says in the
 * command stream's order what kind of thing is drawn from now on (wide_view 4); at each change the pixels that changed
 * since the last one get the kind drawn until now. Bit 15 of a pixel (not shown) is set once it has been looked at, so a
 * pixel drawn again in the colour it had counts too. Only while the effects are on (wide_view 5 starts each frame).
 * A pixel's byte: its kind in the low three bits; in the upper four how much light has been laid over it (0-15, its
 * strongest colour), and 8 when most of that is no lamp's (mist, a white fade); 8 with no light laid over it: colours like a flame's
 * that are none (sotn_ws.c fx_dull, 0.36). Of a see-through picture the console
 * blends only the pixels whose texel says so, and that bit is what it writes as bit 15: a candle's flame is solid, its
 * halo isn't, though both are one sprite (0.23). */
#define CLS_KEEP 7
#define CLS_FLAT 6
static u8 *wide_cls;                       /* laid out as wide_buf: 1024 a row, frame B at 512 */
static u16 *wide_snap;
static int cls_f = -2, cls_cur, cls_b, cls_at, cls_id[2] = { -1, -1 };   /* cls_f -2: no frame begun, -1: begun, nothing drawn yet; cls_at: which of the two, plus one */

static void cls_commit(int next)
{
  int x, y, k = cls_cur & 0xFF, mode = cls_cur >> 8;
  if (cls_f == -2 || !wide_cls)
    return;
  if (cls_f == -1 && next < 0) {             /* 0.23: a list with nothing in it: the game shows a plain fill (every second frame while a spell begins), and there is nothing to light */
    x = cls_at > 1;
    cls_id[x] = cls_b;
    for (y = 0; y < WIDE_FRAMES_H; y++)
      memset(wide_cls + y * 1024 + x * 512, CLS_FLAT, 512);
    return;
  }
  if (cls_f == -1) {
    cls_f = cls_at > 1;
    cls_id[cls_f] = cls_b;
    for (y = 0; y < WIDE_FRAMES_H; y++) {
      u16 *p = wide_buf + y * 1024 + cls_f * 512, *s = wide_snap + y * 1024 + cls_f * 512;
      memset(wide_cls + y * 1024 + cls_f * 512, 0, 512);
      for (x = 0; x < wide_w; x++)
        s[x] = p[x] |= 0x8000;
    }
    cls_cur = next;
    return;
  }
  for (y = 0; y < 240; y++) {
    u16 *p = wide_buf + y * 1024 + cls_f * 512, *s = wide_snap + y * 1024 + cls_f * 512;
    u8 *c = wide_cls + y * 1024 + cls_f * 512;
    if (mode) {                              /* see-through: 1 it may have solid pixels, of kind k; 2 what it adds is a lamp's light if it has a colour, 8 in any case */
      for (x = 0; x < wide_w; x++) {
        int a = p[x], b = s[x], r, g, v, m, lamp;
        if (a == b)
          continue;
        s[x] = p[x] = a | 0x8000;
        if ((mode & 1) && !(a & 0x8000))
          c[x] = k;
        else if ((c[x] & 7) != CLS_FLAT) {
          r = (a & 31) - (b & 31);
          g = (a >> 5 & 31) - (b >> 5 & 31);
          v = (a >> 10 & 31) - (b >> 10 & 31);
          m = r > g ? r : g;
          if (v > m) m = v;
          if (m > 0) {
            /* without a colour (his sword's white arc, smoke, the merman's water) it is no lamp's either: over golden stone the arc looks
             * like fire. A channel at its full may have got more than it shows, so it doesn't count; white all over says nothing */
            lamp = (mode & 8) || ((mode & 2) && ((a & 0x7FFF) == 0x7FFF || ((a & 31) < 31 && r * 2 < m) || ((a >> 5 & 31) < 31 && g * 2 < m) || ((a >> 10 & 31) < 31 && v * 2 < m)));
            r = (m + 1) >> 1;
            v = c[x] >> 4;
            g = r > v ? (lamp ? 0 : 8) : c[x] & 8;          /* whose the most of it is */
            v += r;
            c[x] = (c[x] & 7) | g | (v > 15 ? 15 : v) << 4;
          }
        }
      }
      continue;
    }
    for (x = 0; x < wide_w; x++) {
      u8 m = p[x] != s[x] && k != CLS_KEEP ? 0xFF : 0;
      c[x] = (c[x] & ~m) | (k & m);
      s[x] = p[x] |= 0x8000;
    }
  }
  if (next >= 0)
    cls_cur = next;
}

/* the kinds of frame f (0 or 1), 1024 a row, and which list drew it; NULL: not known. The renderer must be idle. */
const uint8_t *gpulib_sotn_wide_class(int f, int *id)
{
  *id = cls_id[f & 1];
  return wide_w && wide_cls && cls_id[f & 1] >= 0 ? wide_cls + (f & 1) * 512 : NULL;
}

/* in the command stream's order: v[0] 0 = move what is drawn from now on by v[1] columns (the HUD: -wide_m);
 * 1 = draw from now on into VRAM and wide_buf (v[1] = 3), or only wide_buf (2: what sotn_ws.c adds), there only into the columns v[2] to
 * v[3] - 1 (0.28; both 0: any);
 * 3 = VRAM uploads into the frames are copied (v[1] = 1) or not (0);
 * 4 = what is drawn from now on is of kind v[1] (-1: as before, but take stock), v[2] how it is seen through (0: solid;
 * cls_commit's mode); 5 = a frame's list v[1] begins, -1 = none, into frame v[2] - 1;
 * 6 = the pieces of the picture the game shows while it loads come next (v[1] = 1), or are over (0): held_take;
 * 7 = the game shakes its picture v[1] columns to the right in this frame (0.28);
 * 8 = the borders out of the game's graphics, left of the picture's column v[1] and from v[2] on (0.37) */
static void wide_view(const int16_t *v)
{
  if (!wide_w)
    return;
  flush_render_block_buffer(&egpu);
  switch (v[0]) {
  case 0:
    wv_dx = v[1];
    break;
  case 1:
    wv_t = v[1] & (WT_VRAM | WT_WIDE);
    wv_lo = v[2];
    wv_hi = v[3];
    break;
  case 3:
    wide_nosync = !v[1];
    break;
  case 4: {
    int k = v[1] < 0 ? -1 : v[1] | v[2] << 8;
    if (k < 0 || k != cls_cur || cls_f == -1)
      cls_commit(k);
    break;
  }
  case 5:
    cls_commit(-1);
    if (v[1] < 0) {
      cls_f = -2;
      cls_id[0] = cls_id[1] = -1;
      break;
    }
    if (!wide_cls) {
      wide_cls = calloc(1024, WIDE_FRAMES_H);
      wide_snap = calloc(1024 * WIDE_FRAMES_H, 2);
      if (!wide_cls || !wide_snap) {
        free(wide_cls);
        free(wide_snap);
        wide_cls = NULL;
        wide_snap = NULL;
        break;
      }
    }
    cls_f = -1;
    cls_cur = 0;
    cls_b = v[1];
    cls_at = v[2];
    break;
  case 6:
    wv_held = v[1] && held_draw();
    break;
  case 7:
    wv_shake = v[1];
    break;
  case 8: {                                  /* the border's first column is the one by the room, on both sides */
    const u16 *art = sotn_border_px;
    int x, y, f = egpu.viewport_start_x >= 256;
    for (y = egpu.viewport_start_y < 0 ? 0 : egpu.viewport_start_y; art && y <= egpu.viewport_end_y && y < 240; y++) {
      const u16 *a = art + y * BORDER_W;
      u16 *d = wide_buf + y * 1024 + f * 512 + wide_m;
      for (x = -wide_m; x < v[1] && x < 256 + wide_m; x++)
        d[x] = v[1] - 1 - x < BORDER_W ? a[v[1] - 1 - x] : 0;
      for (x = v[2] < -wide_m ? -wide_m : v[2]; x < 256 + wide_m; x++)
        d[x] = x - v[2] < BORDER_W ? a[x - v[2]] : 0;
    }
    break;
  }
  default:
    break;
  }
}

/* 0.5, REWIND (psxlink.c's rw_step): a state load copies VRAM into the wide frames' middles, which would bring the HUD
 * back to its 4:3 place over the picture. So the wide frames are kept over the load (phase 0 before it, 1 after), the
 * two swapped when the step swapped the game's frames. */
void gpulib_sotn_wide_keep(int phase, int swap)
{
  static u16 *keep;
  static u8 *keep_c;
  int r;
  if (wide_cls && (keep_c || (keep_c = malloc(1024 * WIDE_FRAMES_H)))) {   /* 0.21: and what the pixels are */
    if (phase == 0) {
      int a = cls_id[swap ? 1 : 0], b = cls_id[swap ? 0 : 1];
      flush_render_block_buffer(&egpu);
      cls_commit(-1);
      cls_f = -2;
      for (r = 0; r < WIDE_FRAMES_H; r++) {
        memcpy(keep_c + r * 1024, wide_cls + r * 1024 + (swap ? 512 : 0), 512);
        memcpy(keep_c + r * 1024 + 512, wide_cls + r * 1024 + (swap ? 0 : 512), 512);
      }
      cls_id[0] = a;
      cls_id[1] = b;
    } else
      memcpy(wide_cls, keep_c, 1024 * WIDE_FRAMES_H);
  }
  if (!wide_w)
    return;
  if (!keep && !(keep = malloc(1024 * WIDE_FRAMES_H * 2)))
    return;
  if (phase == 0) {
    flush_render_block_buffer(&egpu);
    for (r = 0; r < WIDE_FRAMES_H; r++) {
      memcpy(keep + r * 1024, wide_buf + r * 1024 + (swap ? 512 : 0), 512 * 2);
      memcpy(keep + r * 1024 + 512, wide_buf + r * 1024 + (swap ? 0 : 512), 512 * 2);
    }
  }
  else
    memcpy(wide_buf, keep, 1024 * WIDE_FRAMES_H * 2);
}

/* 0.37: frame f's last wide picture and its width, also after play, until there is a new one. The renderer must be idle. */
const uint16_t *gpulib_sotn_wide_last(int f, int *w)
{
  *w = wide_was;
  return wide_buf ? wide_buf + (f & 1) * 512 : NULL;
}

/* on (w > 0): wide_buf starts as the game's two frames, each in the middle of its wide frame, black around them */
static void wide_set(int w, int m)
{
  int y, f;
  flush_render_block_buffer(&egpu);
  cls_f = -2;
  cls_id[0] = cls_id[1] = -1;
  wv_held = 0;
  if (w <= 0 || m < 0 || 256 + 2 * m != w || w > 512) {
    wide_w = wide_m = 0;
    gpulib_sotn_wide_vram = NULL;
    return;
  }
  if (!wide_mem) {
    wide_mem = calloc(1024 * (512 + 32), 2);   /* 16 rows to spare above and below */
    if (!wide_mem)
      return;
    wide_buf = wide_mem + 1024 * 16;
  }
  wide_w = wide_was = w;
  wide_m = m;
  for (y = 0; y < 512; y++) {
    u16 *d = wide_buf + y * 1024;
    memset(d, 0, 1024 * 2);
    if (y < WIDE_FRAMES_H)
      for (f = 0; f < 2; f++)
        memcpy(d + f * 256 + wide_shift(f), egpu.vram_ptr + y * 1024 + f * 256, 256 * 2);
  }
  wv_dx = wv_lo = wv_hi = wv_shake = 0;
  wv_t = WT_VRAM | WT_WIDE;
  wide_nosync = 0;
  gpulib_sotn_wide_vram = wide_buf;
}

/* gpu_parse with every primitive also drawn into wide_buf */
u32 gpu_parse_wide(psx_gpu_struct *psx_gpu, u32 *list, u32 size, u32 *ex_regs,
 s32 *cpu_cycles_sum_out, s32 *cpu_cycles_last, u32 *last_command)
{
  vertex_struct vertexes[4] __attribute__((aligned(16))) = {};
  u32 current_command = 0, command_length;
  u32 cpu_cycles_sum = 0, cpu_cycles = *cpu_cycles_last;
  u32 simplified_prim[4*4];

  u32 *list_start = list;
  u32 *list_end = list + (size / 4);

  psx_gpu->saved_viewport_start_x = psx_gpu->viewport_start_x;
  psx_gpu->saved_viewport_start_y = psx_gpu->viewport_start_y;
  psx_gpu->saved_viewport_end_x = psx_gpu->viewport_end_x;
  psx_gpu->saved_viewport_end_y = psx_gpu->viewport_end_y;

  for(; list < list_end; list += 1 + command_length)
  {
    s16 *list_s16 = (void *)list;
    current_command = *list >> 24;
    command_length = command_lengths[current_command];
    if (list + 1 + command_length > list_end) {
      current_command = (u32)-1;
      break;
    }

    switch(current_command)
    {
      case 0x00:
        break;

      case 0x02:
      {
        u32 x = list_s16[2] & 0x3FF;
        u32 y = list_s16[3] & 0x1FF;
        u32 width = list_s16[4] & 0x3FF;
        u32 height = list_s16[5] & 0x1FF;
        u32 color = list[0] & 0xFFFFFF;

        do_fill(psx_gpu, x, y, width, height, color);
        gput_sum(cpu_cycles_sum, cpu_cycles, gput_fill(width, height));
        fill_w(psx_gpu, x, y, width, height, color);
        break;
      }

      case 0x20 ... 0x23:
      {
        set_triangle_color(psx_gpu, list[0] & 0xFFFFFF);

        get_vertex_data_xy(0, 2);
        get_vertex_data_xy(1, 4);
        get_vertex_data_xy(2, 6);

        do_triangle_w(psx_gpu, vertexes, current_command);
        gput_sum(cpu_cycles_sum, cpu_cycles, gput_poly_base());
        break;
      }

      case 0x24 ... 0x27:
      {
        set_clut(psx_gpu, list_s16[5]);
        set_texture(psx_gpu, list_s16[9]);
        set_triangle_color(psx_gpu, list[0] & 0xFFFFFF);

        get_vertex_data_xy_uv(0, 2);
        get_vertex_data_xy_uv(1, 6);
        get_vertex_data_xy_uv(2, 10);

        do_triangle_w(psx_gpu, vertexes, current_command);
        gput_sum(cpu_cycles_sum, cpu_cycles, gput_poly_base_t());
        break;
      }

      case 0x28 ... 0x2B:
      {
        set_triangle_color(psx_gpu, list[0] & 0xFFFFFF);

        get_vertex_data_xy(0, 2);
        get_vertex_data_xy(1, 4);
        get_vertex_data_xy(2, 6);
        get_vertex_data_xy(3, 8);

        do_quad_w(psx_gpu, vertexes, current_command, 1);
        gput_sum(cpu_cycles_sum, cpu_cycles, gput_quad_base());
        break;
      }

      case 0x2C ... 0x2F:
      {
        u32 i, simplified_count;
        set_texture(psx_gpu, list[4] >> 16);
        if (!(psx_gpu->render_state_base & RENDER_STATE_DITHER) &&
            (simplified_count = prim_try_simplify_quad_t(simplified_prim, list)))
        {
          for (i = 0; i < simplified_count; i++) {
            const u32 *list_ = &simplified_prim[i * 4];
            textured_sprite_w(psx_gpu, list_, list_[3] & 0x3FF,
              (list_[3] >> 16) & 0x1FF, &cpu_cycles_sum, &cpu_cycles);
          }
          break;
        }

        set_clut(psx_gpu, list[2] >> 16);
        set_triangle_color(psx_gpu, list[0] & 0xFFFFFF);

        get_vertex_data_xy_uv(0, 2);
        get_vertex_data_xy_uv(1, 6);
        get_vertex_data_xy_uv(2, 10);
        get_vertex_data_xy_uv(3, 14);

        do_quad_w(psx_gpu, vertexes, current_command, 0);
        gput_sum(cpu_cycles_sum, cpu_cycles, gput_quad_base_t());
        break;
      }

      case 0x30 ... 0x33:
      {
        get_vertex_data_xy_rgb(0, 0);
        get_vertex_data_xy_rgb(1, 4);
        get_vertex_data_xy_rgb(2, 8);

        do_triangle_w(psx_gpu, vertexes, current_command);
        gput_sum(cpu_cycles_sum, cpu_cycles, gput_poly_base_g());
        break;
      }

      case 0x34 ... 0x37:
      {
        set_clut(psx_gpu, list_s16[5]);
        set_texture(psx_gpu, list_s16[11]);

        get_vertex_data_xy_uv_rgb(0, 0);
        get_vertex_data_xy_uv_rgb(1, 6);
        get_vertex_data_xy_uv_rgb(2, 12);

        do_triangle_w(psx_gpu, vertexes, current_command);
        gput_sum(cpu_cycles_sum, cpu_cycles, gput_poly_base_gt());
        break;
      }

      case 0x38 ... 0x3B:
      {
        get_vertex_data_xy_rgb(0, 0);
        get_vertex_data_xy_rgb(1, 4);
        get_vertex_data_xy_rgb(2, 8);
        get_vertex_data_xy_rgb(3, 12);

        do_quad_w(psx_gpu, vertexes, current_command, 1);
        gput_sum(cpu_cycles_sum, cpu_cycles, gput_quad_base_g());
        break;
      }

      case 0x3C ... 0x3F:
      {
        u32 i, simplified_count;
        set_texture(psx_gpu, list[5] >> 16);
        if (!(psx_gpu->render_state_base & RENDER_STATE_DITHER) &&
            (simplified_count = prim_try_simplify_quad_gt(simplified_prim, list)))
        {
          for (i = 0; i < simplified_count; i++) {
            const u32 *list_ = &simplified_prim[i * 4];
            textured_sprite_w(psx_gpu, list_, list_[3] & 0x3FF,
              (list_[3] >> 16) & 0x1FF, &cpu_cycles_sum, &cpu_cycles);
          }
          break;
        }

        set_clut(psx_gpu, list[2] >> 16);

        get_vertex_data_xy_uv_rgb(0, 0);
        get_vertex_data_xy_uv_rgb(1, 6);
        get_vertex_data_xy_uv_rgb(2, 12);
        get_vertex_data_xy_uv_rgb(3, 18);

        do_quad_w(psx_gpu, vertexes, current_command, 0);
        gput_sum(cpu_cycles_sum, cpu_cycles, gput_quad_base_gt());
        break;
      }

      case 0x40 ... 0x47:
      {
        vertexes[0].x = list_s16[2] + psx_gpu->offset_x;
        vertexes[0].y = list_s16[3] + psx_gpu->offset_y;
        vertexes[1].x = list_s16[4] + psx_gpu->offset_x;
        vertexes[1].y = list_s16[5] + psx_gpu->offset_y;

        line_w(psx_gpu, vertexes, current_command, list[0]);
        gput_sum(cpu_cycles_sum, cpu_cycles, gput_line(0));
        break;
      }

      case 0x48 ... 0x4F:
      {
        u32 num_vertexes = 1;
        u32 *list_position = &(list[2]);
        u32 xy = list[1];

        vertexes[1].x = (xy & 0xFFFF) + psx_gpu->offset_x;
        vertexes[1].y = (xy >> 16) + psx_gpu->offset_y;

        xy = *list_position;
        while(1)
        {
          vertexes[0] = vertexes[1];

          vertexes[1].x = (xy & 0xFFFF) + psx_gpu->offset_x;
          vertexes[1].y = (xy >> 16) + psx_gpu->offset_y;

          line_w(psx_gpu, vertexes, current_command, list[0]);
          gput_sum(cpu_cycles_sum, cpu_cycles, gput_line(0));

          list_position++;
          num_vertexes++;

          if(list_position >= list_end)
          {
            current_command = (u32)-1;
            goto breakloop;
          }

          xy = *list_position;
          if((xy & 0xF000F000) == 0x50005000)
            break;
        }

        command_length += (num_vertexes - 2);
        break;
      }

      case 0x50 ... 0x57:
      {
        vertexes[0].r = list[0] & 0xFF;
        vertexes[0].g = (list[0] >> 8) & 0xFF;
        vertexes[0].b = (list[0] >> 16) & 0xFF;
        vertexes[0].x = list_s16[2] + psx_gpu->offset_x;
        vertexes[0].y = list_s16[3] + psx_gpu->offset_y;

        vertexes[1].r = list[2] & 0xFF;
        vertexes[1].g = (list[2] >> 8) & 0xFF;
        vertexes[1].b = (list[2] >> 16) & 0xFF;
        vertexes[1].x = list_s16[6] + psx_gpu->offset_x;
        vertexes[1].y = list_s16[7] + psx_gpu->offset_y;

        line_w(psx_gpu, vertexes, current_command, 0);
        gput_sum(cpu_cycles_sum, cpu_cycles, gput_line(0));
        break;
      }

      case 0x58 ... 0x5F:
      {
        u32 num_vertexes = 1;
        u32 *list_position = &(list[2]);
        u32 color = list[0];
        u32 xy = list[1];

        vertexes[1].r = color & 0xFF;
        vertexes[1].g = (color >> 8) & 0xFF;
        vertexes[1].b = (color >> 16) & 0xFF;
        vertexes[1].x = (xy & 0xFFFF) + psx_gpu->offset_x;
        vertexes[1].y = (xy >> 16) + psx_gpu->offset_y;

        color = list_position[0];
        while(1)
        {
          xy = list_position[1];

          vertexes[0] = vertexes[1];

          vertexes[1].r = color & 0xFF;
          vertexes[1].g = (color >> 8) & 0xFF;
          vertexes[1].b = (color >> 16) & 0xFF;
          vertexes[1].x = (xy & 0xFFFF) + psx_gpu->offset_x;
          vertexes[1].y = (xy >> 16) + psx_gpu->offset_y;

          line_w(psx_gpu, vertexes, current_command, 0);
          gput_sum(cpu_cycles_sum, cpu_cycles, gput_line(0));

          list_position += 2;
          num_vertexes++;

          if(list_position >= list_end)
          {
            current_command = (u32)-1;
            goto breakloop;
          }

          color = list_position[0];
          if((color & 0xF000F000) == 0x50005000)
            break;
        }

        command_length += ((num_vertexes - 2) * 2);
        break;
      }

      case 0x60 ... 0x63:
      {
        s32 x = sign_extend_11bit(list_s16[2] + psx_gpu->offset_x);
        s32 y = sign_extend_11bit(list_s16[3] + psx_gpu->offset_y);
        s32 width = list_s16[4] & 0x3FF;
        s32 height = list_s16[5] & 0x1FF;
        s32 w2 = width, h2 = height;

        if (wv_t & WT_VRAM)
          render_sprite(psx_gpu, x, y, 0, 0, &width, &height,
             current_command, list[0]);
        gput_sum(cpu_cycles_sum, cpu_cycles, gput_sprite(width, height));
        {
          /* reaching the frame's left or right edge: to the wide edge on that side (0.8: SotN's room fade is two
           * 128-wide rectangles, so 'over the whole width' alone left the sides lit through the fade, a flash) */
          int fl = psx_gpu->saved_viewport_start_x >= 256 ? 256 : 0, l = x, r = x + w2;   /* the frame by its drawing area: a rect can start left of it */
          int ends = wide_rect_ends(l - fl, r - fl, y, y + h2, list[0]);
          if (ends & 1) l = (l < fl ? l : fl) - wide_m - wv_dx;
          if (ends & 2) r = (r > fl + 256 ? r : fl + 256) + wide_m - wv_dx;
          sprite_w(psx_gpu, l, y, 0, 0, r - l, h2, current_command, list[0]);
        }
        break;
      }

      case 0x64 ... 0x67:
        textured_sprite_w(psx_gpu, list, list[3] & 0x3FF, (list[3] >> 16) & 0x1FF,
          &cpu_cycles_sum, &cpu_cycles);
        break;

      case 0x68 ... 0x6B:
      {
        s32 x = sign_extend_11bit(list_s16[2] + psx_gpu->offset_x);
        s32 y = sign_extend_11bit(list_s16[3] + psx_gpu->offset_y);
        s32 width = 1, height = 1;

        if (wv_t & WT_VRAM)
          render_sprite(psx_gpu, x, y, 0, 0, &width, &height,
             current_command, list[0]);
        gput_sum(cpu_cycles_sum, cpu_cycles, gput_sprite(1, 1));
        sprite_w(psx_gpu, x, y, 0, 0, 1, 1, current_command, list[0]);
        break;
      }

      case 0x70 ... 0x73:
      {
        s32 x = sign_extend_11bit(list_s16[2] + psx_gpu->offset_x);
        s32 y = sign_extend_11bit(list_s16[3] + psx_gpu->offset_y);
        s32 width = 8, height = 8;

        if (wv_t & WT_VRAM)
          render_sprite(psx_gpu, x, y, 0, 0, &width, &height,
             current_command, list[0]);
        gput_sum(cpu_cycles_sum, cpu_cycles, gput_sprite(width, height));
        sprite_w(psx_gpu, x, y, 0, 0, 8, 8, current_command, list[0]);
        break;
      }

      case 0x74 ... 0x77:
        textured_sprite_w(psx_gpu, list, 8, 8, &cpu_cycles_sum, &cpu_cycles);
        break;

      case 0x78 ... 0x7B:
      {
        s32 x = sign_extend_11bit(list_s16[2] + psx_gpu->offset_x);
        s32 y = sign_extend_11bit(list_s16[3] + psx_gpu->offset_y);
        s32 width = 16, height = 16;

        if (wv_t & WT_VRAM)
          render_sprite(psx_gpu, x, y, 0, 0, &width, &height,
             current_command, list[0]);
        gput_sum(cpu_cycles_sum, cpu_cycles, gput_sprite(width, height));
        sprite_w(psx_gpu, x, y, 0, 0, 16, 16, current_command, list[0]);
        break;
      }

      case 0x7C ... 0x7F:
        textured_sprite_w(psx_gpu, list, 16, 16, &cpu_cycles_sum, &cpu_cycles);
        break;

      case 0x1F:                   //  irq?
      case 0x80 ... 0x9F:          //  vid -> vid
      case 0xA0 ... 0xBF:          //  sys -> vid
      case 0xC0 ... 0xDF:          //  vid -> sys
        goto breakloop;

      case 0xE1:
        set_texture(psx_gpu, list[0]);

        if ((psx_gpu->allow_dithering && (list[0] & (1 << 9)))
            || psx_gpu->force_dithering)
          psx_gpu->render_state_base |= RENDER_STATE_DITHER;
        else
          psx_gpu->render_state_base &= ~RENDER_STATE_DITHER;

        ex_regs[1] = list[0];
        break;

      case 0xE2:
      {
        u32 texture_window_settings = list[0];
        u32 tmp, x, y, w, h;

        if(texture_window_settings != psx_gpu->texture_window_settings)
        {
          tmp = (texture_window_settings & 0x1F) | 0x20;
          for(w = 8; (tmp & 1) == 0; tmp >>= 1, w <<= 1);

          tmp = ((texture_window_settings >> 5) & 0x1f) | 0x20;
          for (h = 8; (tmp & 1) == 0; tmp >>= 1, h <<= 1);

          tmp = 32 - (w >> 3);
          x = ((texture_window_settings >> 10) & tmp) << 3;

          tmp = 32 - (h >> 3);
          y = ((texture_window_settings >> 15) & tmp) << 3;

          flush_render_block_buffer(psx_gpu);

          psx_gpu->texture_window_settings = texture_window_settings;
          psx_gpu->texture_window_x = x;
          psx_gpu->texture_window_y = y;
          psx_gpu->texture_mask_width = w - 1;
          psx_gpu->texture_mask_height = h - 1;

          update_texture_ptr(psx_gpu);
        }
        ex_regs[2] = list[0];
        break;
      }

      case 0xE3:
      {
        s16 viewport_start_x = list[0] & 0x3FF;
        s16 viewport_start_y = (list[0] >> 10) & 0x1FF;

        if(viewport_start_x == psx_gpu->viewport_start_x &&
         viewport_start_y == psx_gpu->viewport_start_y)
        {
          break;
        }

        psx_gpu->viewport_start_x = viewport_start_x;
        psx_gpu->viewport_start_y = viewport_start_y;
        psx_gpu->saved_viewport_start_x = viewport_start_x;
        psx_gpu->saved_viewport_start_y = viewport_start_y;

#ifdef TEXTURE_CACHE_4BPP
        psx_gpu->viewport_mask =
         texture_region_mask(psx_gpu->viewport_start_x,
         psx_gpu->viewport_start_y, psx_gpu->viewport_end_x,
         psx_gpu->viewport_end_y);
#endif
        ex_regs[3] = list[0];
        break;
      }

      case 0xE4:
      {
        s16 viewport_end_x = list[0] & 0x3FF;
        s16 viewport_end_y = (list[0] >> 10) & 0x1FF;

        if(viewport_end_x == psx_gpu->viewport_end_x &&
         viewport_end_y == psx_gpu->viewport_end_y)
        {
          break;
        }

        psx_gpu->viewport_end_x = viewport_end_x;
        psx_gpu->viewport_end_y = viewport_end_y;
        psx_gpu->saved_viewport_end_x = viewport_end_x;
        psx_gpu->saved_viewport_end_y = viewport_end_y;

        // needed for multithreaded mode where the main thread will start
        // scanout if it sees no intersect with the latest draw area
        flush_render_block_buffer(psx_gpu);

#ifdef TEXTURE_CACHE_4BPP
        psx_gpu->viewport_mask =
         texture_region_mask(psx_gpu->viewport_start_x,
         psx_gpu->viewport_start_y, psx_gpu->viewport_end_x,
         psx_gpu->viewport_end_y);
#endif
        ex_regs[4] = list[0];
        break;
      }

      case 0xE5:
      {
        psx_gpu->offset_x = sign_extend_11bit(list[0]);
        psx_gpu->offset_y = sign_extend_11bit(list[0] >> 11);

        ex_regs[5] = list[0];
        break;
      }

      case 0xE6:
      {
        u32 mask_settings = list[0];
        u16 mask_msb = mask_settings << 15;

        if(list[0] & 0x2)
          psx_gpu->render_state_base |= RENDER_STATE_MASK_EVALUATE;
        else
          psx_gpu->render_state_base &= ~RENDER_STATE_MASK_EVALUATE;

        if(mask_msb != psx_gpu->mask_msb)
        {
          flush_render_block_buffer(psx_gpu);
          psx_gpu->mask_msb = mask_msb;
        }

        ex_regs[6] = list[0];
        break;
      }

      default:
        break;
    }
  }

breakloop:
  *cpu_cycles_sum_out += cpu_cycles_sum;
  *cpu_cycles_last = cpu_cycles;
  *last_command = current_command;
  return list - list_start;
}

// vim:ts=2:shiftwidth=2:expandtab
