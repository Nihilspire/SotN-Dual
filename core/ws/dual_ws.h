/* Xenogears Dual's additions to the core (0.37): widescreen's 2D squash and a movie detector.
 *
 * The game draws its 3D 4/3 wider into its normal 320-pixel frame (a camera patch the frontend installs in RAM),
 * and the frontend shows that frame stretched to 16:9. 2D drawn at its normal width would then come out a third
 * too wide, so the core draws the 2D part of each frame narrowed toward a pivot: x' = pivot + (x - pivot) * k / 4096.
 *
 * Which packets are 2D, told by the frontend each frame (dual_ws_set, before retro_run):
 *   - in the 3D scene's own list (root[0] or root[1], the game's two buffers), everything after the ordering-table
 *     tag start[0] / start[1] (Xenogears links its HUD, text boxes, compass and minimap after its 3D);
 *   - every other list (menus, shops, result screens draw their own).
 * Left alone even there: anything drawn while the draw area (E3/E4) reaches outside the displayed columns (the game
 * clearing or building texture memory off screen: narrowing that broke the battle's combo triangle), primitives
 * covering the whole width or height (fades, full-screen pictures) and anything sampling a 15-bit texture (a captured
 * screen: transitions). Sprites (SPRT), which the PS1 can't scale, are redrawn as textured quads (POLY_FT4) with the
 * same texels.
 *
 * With on = 0 (the default, and what every frontend that never calls dual_ws_set gets) the core is unchanged.
 */
#ifndef DUAL_WS_H
#define DUAL_WS_H
#include <stdint.h>

struct dual_ws_cfg {
   uint32_t on;          /* 0: draw everything as the game sends it */
   uint32_t root[2];     /* RAM addresses (low 21 bits used) of the 3D scene list's two roots */
   uint32_t start[2];    /* per root: the OT tag after which that list is 2D */
   int32_t k;            /* x scale for the 2D, /4096 (3072 = 3/4) */
   int32_t pivot;        /* screen x the 2D narrows toward (160 = centre) */
   uint32_t track;       /* also watch the 3D list for a full-screen picture (dual_ws_picture), whether or not on */
   uint32_t anchor_from[2], anchor_to[2]; /* RAM addresses: the 2D after node anchor_from[i] and before anchor_to[i] (0 = to the end) is
                          * HUD, moved out to the screen's edges as whole groups of touching primitives. 0 = none */
   uint32_t anchor_rule; /* 1: a battle's HUD (left and right; a Gear's cockpit, told by its palettes, keeps its full width), 2: a corner
                          * element at the bottom right (compass, minimap) */
   uint32_t sky;         /* the world map (0.55): its sky, the first packets of the 3D list, is drawn at its 4:3 width (gpu_ws.c wsky_measure) */
};

/* gpulib (core/ws/gpu_ws.c): takes a copy; NULL turns it off */
void dual_ws_set(const struct dual_ws_cfg *c);
/* the last frame that drew the 3D list drew a picture covering the screen there (a room whose background is a still
 * picture, such as the story's map: flat textured rectangles from edge to edge and next to nothing else). Such a
 * picture is 4:3 art and has no camera to widen, so the frontend shows those frames at 4:3. Needs cfg.track. */
int dual_ws_picture(void);
/* core/ws/dual_core.c: the cycle the MDEC's last output DMA was scheduled at; a change means a movie is decoding */
uint32_t dual_mdec_cycle(void);

#endif
